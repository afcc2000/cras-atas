"""Login do ChatGPT pelo app (D12, plano 8.4, fatia L1), so com o CLI falso.

Nenhum teste usa rede, conta ou CLI real. Iscas (link, codigo) sao montadas em tempo de
execucao com dominio `.invalid`.
"""

from __future__ import annotations

import io
import json
import logging
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.fixtures.fake_ai_cli import FakeCli, ProcessWatch
from tests.unit.test_ai_routes import (
    PHONE_ORIGIN,
    FakeConnector,
    _app,
    _Clock,
    _code,
    _consent,
    _db,
    _exp_consent,
    _paired,
    _pc,
)
from tests.unit.test_ai_runtime import _generate, _wait_until

from cras_atas.db import AISettings, Database
from cras_atas.logging_utils import FIELDS_ATTR, JsonFormatter
from cras_atas.schemas import AIStatus
from cras_atas.services.ai import runtime as runtime_module
from cras_atas.services.ai.codex_login import OFFICIAL_URL, CodexLogin
from cras_atas.services.ai.connector import CliConnector
from cras_atas.services.ai.runtime import AiRuntime, _Call

URL = "/api/v1/ai/chatgpt/login"
CODE = "ABCD-" + "1234"
NOT_LOGGED = {"stderr": "Not logged in\n", "exit": 1}
LOGGED = {"stdout": "Logged in using ChatGPT\n"}
API_KEY = {"stdout": "Logged in using an API key\n"}
FOUR_METHODS = {"initialize", "initialized", "account/login/start", "account/login/cancel"}
LOGIN_KEYS = {"state", "login_id", "verification_url", "user_code", "expires_at", "error_code"}


def _codex_call(*events: dict[str, Any]) -> dict[str, Any]:
    start = ({"type": "thread.started", "thread_id": "t-1"}, {"type": "turn.started"})
    return {"lines": [json.dumps(event) for event in (*start, *events)]}


ANSWER = json.dumps({"summary": "Ok.", "topics_and_decisions": [], "action_items": []})
GOOD_CALL = _codex_call(
    {"type": "item.completed", "item": {"id": "i1", "type": "agent_message", "text": ANSWER}},
    {"type": "turn.completed", "usage": {}},
)
LIMITED_CALL = _codex_call(
    {"type": "turn.failed", "error": {"message": "You've hit your usage limit."}}
)


def _fake(tmp_path: Path, *, status: dict[str, Any] = NOT_LOGGED, **app_server: Any) -> FakeCli:
    spec = {"url": OFFICIAL_URL, "code": CODE, **app_server}
    return FakeCli(
        tmp_path / "fake",
        version={"stdout": "codex-cli 0.180.0\n"},
        status=status,
        app_server=spec,
    )


def _login_app(
    tmp_path: Path, fake: FakeCli, **kwargs: Any
) -> tuple[FastAPI, FakeConnector]:
    claude = FakeConnector("claude")
    chatgpt = CliConnector(
        "chatgpt", command_prefix=fake.prefix(), work_parent=tmp_path / "work"
    )
    kwargs.setdefault("ai_experimental", True)
    app = _app(
        tmp_path,
        profiles=None,
        connectors={"claude": claude, "chatgpt": chatgpt},  # type: ignore[dict-item]
        **kwargs,
    )
    return app, claude


def _runtime(app: FastAPI) -> AiRuntime:
    return app.state.ai_runtime


def _wait_state(client: TestClient, state: str) -> dict[str, Any]:
    end = time.monotonic() + 15
    while True:
        body = client.get(URL).json()
        if body["state"] == state or time.monotonic() > end:
            assert body["state"] == state, body
            return body
        time.sleep(0.02)


def _methods(fake: FakeCli) -> list[str]:
    return [str(e["method"]) for e in fake.records() if e["kind"] == "method"]


def _processes(fake: FakeCli) -> int:
    return fake.kinds().count("app_server")


def test_pc_and_phone_get_official_link_and_code(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    token = "t" * 64
    app, _ = _login_app(tmp_path, fake, access_token=token, ai_remote_control=True)
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    phone = _paired(app, token)
    try:
        assert pc.get(URL).json() == dict.fromkeys(LOGIN_KEYS) | {"state": "idle"}
        started = phone.post(URL)
        assert started.status_code == 200, started.text
        assert started.headers["Cache-Control"] == "no-store"
        body = started.json()
        assert set(body) == LOGIN_KEYS
        assert (body["state"], body["error_code"]) == ("pending", None)
        assert (body["verification_url"], body["user_code"]) == (OFFICIAL_URL, CODE)
        assert body["login_id"] not in (None, "login-do-codex")
        assert body["expires_at"]
        for client in (pc, phone):
            seen = client.get(URL)
            assert seen.headers["Cache-Control"] == "no-store"
            assert seen.json() == body
        canceled = phone.delete(URL)
        assert canceled.headers["Cache-Control"] == "no-store"
        assert canceled.json()["state"] == "canceled"
        assert (canceled.json()["verification_url"], canceled.json()["user_code"]) == (None, None)
        assert phone.delete(URL).json()["state"] == "canceled"  # repetivel
    finally:
        _runtime(app).shutdown()


def test_success_marks_connected_and_stays_off(tmp_path: Path) -> None:
    fake = _fake(tmp_path, completed=True, delay=0.3)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert pc.post(URL).json()["state"] == "pending"
        done = _wait_state(pc, "succeeded")
        assert (done["verification_url"], done["user_code"], done["error_code"]) == (None,) * 3
        state = pc.get("/api/v1/ai").json()
        chatgpt = state["providers"][1]
        assert (chatgpt["status"], chatgpt["can_login"]) == ("connected", True)
        assert state["active_provider"] is None
        fake.set(**{**fake.scenario, "status": LOGGED})
        assert pc.post("/api/v1/ai/chatgpt/check").json()["status"] == "connected"
        assert _code(pc.post(URL)) == "ai_already_connected"
    finally:
        _runtime(app).shutdown()


@pytest.mark.parametrize(
    ("completed", "message", "expected"),
    [
        (False, "network error: connection refused", "network"),
        (False, "access denied", "login_unavailable"),
        (None, "device code login is not enabled", "login_unavailable"),
    ],
)
def test_codex_errors_become_codes(
    tmp_path: Path, completed: bool | None, message: str, expected: str
) -> None:
    fake = _fake(tmp_path, completed=completed, error=message)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert pc.post(URL).status_code == 200
        body = _wait_state(pc, "failed")
        assert body["error_code"] == expected
        assert message not in json.dumps(body)
    finally:
        _runtime(app).shutdown()


@pytest.mark.parametrize(
    ("status", "version", "expected"),
    [(NOT_LOGGED, "codex-cli 0.179.0\n", "cli_unsupported")],
)
def test_preflight_failure_starts_no_process(
    tmp_path: Path, status: dict[str, Any], version: str, expected: str
) -> None:
    fake = _fake(tmp_path, status=status)
    fake.set(**{**fake.scenario, "version": {"stdout": version}})
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    body = pc.post(URL).json()
    assert (body["state"], body["error_code"], body["login_id"]) == ("failed", expected, None)
    assert _processes(fake) == 0
    assert pc.get(URL).json()["state"] == "idle"


def test_login_refusals_start_no_process(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    token = "t" * 64
    app, _ = _login_app(tmp_path, fake, access_token=token, ai_remote_control=True)
    runtime = _runtime(app)
    clock = _Clock()
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    phone = _paired(app, token)

    anonymous = _paired(app, "")
    assert anonymous.post(URL).status_code == 401
    assert _code(phone.post(URL, headers={"X-Cras-Local": "0"})) == "ai_pc_only"
    assert _code(pc.post(URL, headers={"X-Cras-Local": "0"})) == "ai_pc_only"

    # 429 antes do resto, e o POST do celular conta no limite.
    runtime.remote_limiter._clock = clock
    for _ in range(10):
        assert runtime.remote_limiter.acquire() == 0
    assert _code(phone.post(URL)) == "rate_limited"
    clock.now += 60

    app.state.settings.minutes_provider = "openai_compatible"
    assert _code(pc.post(URL)) == "ai_managed_by_env"
    app.state.settings.minutes_provider = "local_extractive"

    for status in (AIStatus.CONNECTED, AIStatus.AUTH_METHOD_MISMATCH):
        _db(app).save_ai_provider_status("chatgpt", status)
        assert _code(phone.post(URL)) == "ai_already_connected"
    assert fake.kinds() == []

    _db(app).save_ai_provider_status("chatgpt", AIStatus.UNKNOWN)
    assert runtime._slot.acquire(blocking=False)
    try:
        assert _code(pc.post(URL)) == "ai_busy"
    finally:
        runtime._slot.release()
    assert pc.get(URL).json()["state"] == "idle"

    for status in (LOGGED, API_KEY):
        fake.set(**{**fake.scenario, "status": status})
        _db(app).save_ai_provider_status("chatgpt", AIStatus.UNKNOWN)
        assert _code(pc.post(URL)) == "ai_already_connected"
    assert _processes(fake) == 0

    fake.set(**{**fake.scenario, "status": NOT_LOGGED})
    _db(app).save_ai_provider_status("chatgpt", AIStatus.UNKNOWN)
    try:
        assert pc.post(URL).json()["state"] == "pending"
        assert runtime._slot.acquire(blocking=False)  # a vaga nao fica presa
        runtime._slot.release()
        assert _code(phone.post(URL)) == "ai_login_in_progress"
        assert _processes(fake) == 1
    finally:
        runtime.shutdown()


def test_login_not_available_without_usable_profile(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake, ai_experimental=False)
    assert _code(_pc(app).post(URL)) == "ai_not_available"
    assert fake.kinds() == []


def test_check_keeps_session_expired(tmp_path: Path) -> None:
    fake = _fake(tmp_path, status=LOGGED)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    _db(app).save_ai_provider_status("chatgpt", AIStatus.SESSION_EXPIRED)
    assert pc.post("/api/v1/ai/chatgpt/check").json()["status"] == "session_expired"
    saved = _db(app).get_ai_provider_statuses()["chatgpt"]
    assert saved.status == AIStatus.SESSION_EXPIRED
    try:  # com sessao expirada, o login segue mesmo o status dizendo conectado
        assert pc.post(URL).json()["state"] == "pending"
    finally:
        _runtime(app).shutdown()


def test_starting_login_turns_chatgpt_off_and_forgets_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake(tmp_path)
    app, claude = _login_app(tmp_path, fake)
    pc = _pc(app)
    locked: list[bool] = []
    real_log = runtime_module.log_event

    def watching_log(logger: Any, event: str, **fields: Any) -> None:
        if event == "ai_disabled" and fields.get("provider") == "chatgpt":
            locked.append(_runtime(app)._choice.locked())
        real_log(logger, event, **fields)

    monkeypatch.setattr(runtime_module, "log_event", watching_log)
    try:
        # Claude ligado nao e tocado.
        assert pc.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
        kept = _db(app).get_ai_settings()
        assert pc.post(URL).json()["state"] == "pending"
        assert _db(app).get_ai_settings() == kept
        assert pc.delete(URL).json()["state"] == "canceled"

        assert pc.put("/api/v1/ai/active", json=_exp_consent("chatgpt")).status_code == 200
        epoch = _db(app).get_ai_settings().epoch
        assert pc.post(URL).json()["state"] == "pending"
        row = _db(app).get_ai_settings()
        assert row == AISettings(epoch=epoch + 1, updated_at=row.updated_at)
        assert _runtime(app).active()[0].value == "local_extractive"
        assert claude.calls == 0
        assert locked == [True]
        # `DELETE /ai/active` nao cancela o login.
        assert pc.delete("/api/v1/ai/active").status_code == 200
        assert pc.get(URL).json()["state"] == "pending"
    finally:
        _runtime(app).shutdown()


def _broken(*_args: Any, **_kwargs: Any) -> Any:
    raise sqlite3.OperationalError("database is locked")


def _put(client: TestClient, provider: str) -> Any:
    return client.put("/api/v1/ai/active", json=_exp_consent(provider))


def _events(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    real_log = runtime_module.log_event

    def spy(logger: Any, event: str, **fields: Any) -> None:
        seen.append(event)
        real_log(logger, event, **fields)

    monkeypatch.setattr(runtime_module, "log_event", spy)
    return seen


def test_put_is_refused_while_login_is_pending(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    login = _runtime(app).login

    def refused() -> None:
        before = _db(app).get_ai_settings()
        response = _put(pc, "chatgpt")
        assert (response.status_code, _code(response)) == (409, "ai_login_in_progress")
        assert _db(app).get_ai_settings() == before

    try:
        login_id = login.reserve()  # so a reserva, antes do codigo
        assert login_id is not None
        refused()
        assert _put(pc, "claude").status_code == 200
        login.release(login_id)

        assert pc.post(URL).json()["user_code"] == CODE  # codigo na tela
        refused()
        assert _put(pc, "claude").status_code == 200
        assert pc.delete(URL).json()["state"] == "canceled"
        assert _put(pc, "chatgpt").status_code == 200

        fake.set(**{**fake.scenario, "app_server": {
            "url": OFFICIAL_URL, "code": CODE, "completed": True, "delay": 1.0}})
        assert pc.post(URL).json()["state"] == "pending"
        refused()
        _wait_state(pc, "succeeded")
        assert _put(pc, "chatgpt").status_code == 200
    finally:
        _runtime(app).shutdown()


@pytest.mark.parametrize("end", ["succeeded", "canceled"])
def test_no_consent_survives_restart_after_login(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end: str
) -> None:
    extra = {"completed": True, "delay": 1.5} if end == "succeeded" else {}
    fake = _fake(tmp_path, **extra)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert _put(pc, "chatgpt").status_code == 200
        assert pc.post(URL).json()["state"] == "pending"
        _put(pc, "chatgpt")  # alguem tenta ligar durante o login
        with monkeypatch.context() as patch:
            patch.setattr(_db(app), "disable_ai", _broken)  # nenhuma limpeza grava
            if end == "canceled":
                pc.delete(URL)
            _wait_state(pc, end)
        row = Database(_db(app).db_path).get_ai_settings()  # reinicio
        assert (row.active_provider, row.consent_version, row.consent_at) == (None,) * 3
    finally:
        _runtime(app).shutdown()


def test_login_does_not_start_if_consent_cannot_be_erased(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert _put(pc, "chatgpt").status_code == 200
        with monkeypatch.context() as patch:
            patch.setattr(_db(app), "disable_ai", _broken)
            with pytest.raises(sqlite3.OperationalError):
                _runtime(app).start_login("pc")
        assert _processes(fake) == 0
        assert _runtime(app).login.snapshot().state == "idle"
    finally:
        _runtime(app).shutdown()


def test_login_end_does_not_touch_the_choice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake(tmp_path, completed=True, delay=1.5)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    disabled: list[bool] = []
    real_disable = _db(app).disable_ai

    def spy(forget_consent: bool = False) -> tuple[str | None, int]:
        disabled.append(forget_consent)
        return real_disable(forget_consent)

    try:
        assert pc.post(URL).json()["state"] == "pending"
        events = _events(monkeypatch)
        monkeypatch.setattr(_db(app), "disable_ai", spy)
        _put(pc, "chatgpt")  # recusado: nao ha o que limpar no fim
        _wait_state(pc, "succeeded")
        assert disabled == []
        assert "ai_disabled" not in events
        assert _put(pc, "chatgpt").status_code == 200
        fake.set(**{**fake.scenario, "status": LOGGED})
        assert pc.post("/api/v1/ai/chatgpt/test").json()["status"] != "turned_off"
        assert _db(app).get_ai_settings().active_provider == "chatgpt"
    finally:
        _runtime(app).shutdown()


class _PausedChoice:
    """Trava da escolha que roda `before` ou `after` uma vez, fora dela: a ordem e exata.

    `skip`: quantas entradas passam direto antes do `before`.
    """

    def __init__(
        self,
        before: Callable[[], None] | None = None,
        after: Callable[[], None] | None = None,
        skip: int = 0,
    ) -> None:
        self._lock = threading.Lock()
        self._before, self._after, self._skip = before, after, skip

    def __enter__(self) -> None:
        if self._skip:
            self._skip -= 1
        else:
            action, self._before = self._before, None
            if action is not None:
                action()
        self._lock.acquire()

    def __exit__(self, *_exc: object) -> None:
        self._lock.release()
        action, self._after = self._after, None
        if action is not None:
            action()


@pytest.mark.parametrize("point", ["preflight", "before_lock", "before_process"])
def test_canceled_login_never_erases_a_newer_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, point: str
) -> None:
    """Cancelar, aceitar de novo e so entao retomar o `POST` antigo, em cada ponto dele."""
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    confirmed: list[AISettings] = []
    assert _put(pc, "chatgpt").status_code == 200
    events = _events(monkeypatch)

    def cancel_and_accept() -> None:
        assert other.delete(URL).json()["state"] == "canceled"
        assert _put(other, "chatgpt").status_code == 200
        confirmed.append(_db(app).get_ai_settings())
        events.clear()

    real_preflight, real_start = runtime._preflight_login, runtime.login.start

    def preflight(*args: Any) -> Any:
        result = real_preflight(*args)
        if point == "preflight":
            cancel_and_accept()
        else:
            monkeypatch.setattr(runtime, "_choice", _PausedChoice(before=cancel_and_accept))
        return result

    def start(*args: Any) -> Any:
        cancel_and_accept()
        return real_start(*args)

    if point == "before_process":
        monkeypatch.setattr(runtime.login, "start", start)
    else:
        monkeypatch.setattr(runtime, "_preflight_login", preflight)
    try:
        assert pc.post(URL).json()["state"] == "canceled"
        assert [_db(app).get_ai_settings()] == confirmed
        assert confirmed[0].active_provider == "chatgpt"
        assert events == []  # nem `ai_disabled` nem `ai_login_started` do pedido cancelado
        assert _processes(fake) == 0
        assert Database(_db(app).db_path).get_ai_settings() == confirmed[0]  # reinicio
    finally:
        runtime.shutdown()


def test_late_login_request_respects_the_login_that_just_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`POST` com `session_expired` salvo; antes da reserva, outro login conclui e ha aceite."""
    fake = _fake(tmp_path, status=LOGGED, completed=True)
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    _db(app).save_ai_provider_status("chatgpt", AIStatus.SESSION_EXPIRED)
    confirmed: list[AISettings] = []

    def another_login() -> None:
        assert other.post(URL).status_code == 200
        _wait_state(other, "succeeded")
        assert _put(other, "chatgpt").status_code == 200
        confirmed.append(_db(app).get_ai_settings())

    monkeypatch.setattr(runtime, "_choice", _PausedChoice(before=another_login))
    try:
        assert _code(pc.post(URL)) == "ai_already_connected"
        assert [_db(app).get_ai_settings()] == confirmed
        assert _processes(fake) == 1
        assert pc.get(URL).json()["state"] == "succeeded"
    finally:
        runtime.shutdown()


@pytest.mark.parametrize("old", ["turn_off", "turn_on"])
def test_old_choice_does_not_stop_calls_of_a_newer_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, old: str
) -> None:
    app, _ = _login_app(tmp_path, _fake(tmp_path))
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    assert _put(pc, "chatgpt").status_code == 200
    before, newer = _Call("generate", provider="chatgpt"), _Call("generate", provider="chatgpt")
    runtime._register(before)

    def accept_and_generate() -> None:
        assert _put(other, "chatgpt").status_code == 200
        runtime._register(newer)

    monkeypatch.setattr(runtime, "_choice", _PausedChoice(after=accept_and_generate))
    response = pc.delete("/api/v1/ai/active") if old == "turn_off" else _put(pc, "claude")
    assert response.status_code == 200
    assert (before.reason, newer.reason) == ("turned_off", None)
    assert _db(app).get_ai_settings().active_provider == "chatgpt"


def _saved(app: FastAPI) -> AIStatus:
    return _db(app).get_ai_provider_statuses()["chatgpt"].status


def test_consent_is_never_written_while_a_login_is_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O `PUT` viu que nao ha login; antes de ele gravar, chega um `POST` de login."""
    app, _ = _login_app(tmp_path, _fake(tmp_path))
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    during_write: list[str] = []
    answers: list[str] = []
    blocked = threading.Event()
    post = threading.Thread(target=lambda: answers.append(other.post(URL).json()["state"]))
    real_turn_on = _db(app).turn_on_ai

    def turn_on_ai(*args: Any, **kwargs: Any) -> int:
        post.start()
        _wait_until(lambda: blocked.is_set() or runtime.login.snapshot().state == "pending")
        epoch = real_turn_on(*args, **kwargs)
        during_write.append(runtime.login.snapshot().state)
        return epoch

    monkeypatch.setattr(_db(app), "turn_on_ai", turn_on_ai)
    # A 1a entrada na trava e do `PUT`; a do `POST` avisa que ele ficou esperando.
    monkeypatch.setattr(runtime, "_choice", _PausedChoice(before=blocked.set, skip=1))
    try:
        assert _put(pc, "chatgpt").status_code == 200
        post.join(15)
        assert during_write == ["idle"]
        assert answers == ["pending"]
        row = _db(app).get_ai_settings()  # o login que comecou depois apagou o aceite
        assert (row.active_provider, row.consent_version, row.consent_at) == (None,) * 3
    finally:
        runtime.shutdown()


def test_canceled_preflight_does_not_undo_a_login_that_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A leu `auth_method_mismatch` e foi cancelado; B concluiu e ha aceite novo; A retoma."""
    fake = _fake(tmp_path, status=API_KEY, completed=True)
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    confirmed: list[AISettings] = []
    real_preflight = runtime._preflight_login

    def preflight(*args: Any) -> Any:
        monkeypatch.setattr(runtime, "_preflight_login", real_preflight)
        result = real_preflight(*args)
        assert other.delete(URL).json()["state"] == "canceled"
        fake.set(**{**fake.scenario, "status": NOT_LOGGED})
        assert other.post(URL).status_code == 200
        _wait_state(other, "succeeded")
        assert _put(other, "chatgpt").status_code == 200
        confirmed.append(_db(app).get_ai_settings())
        return result

    monkeypatch.setattr(runtime, "_preflight_login", preflight)
    try:
        response = pc.post(URL)
        assert _saved(app) == AIStatus.CONNECTED
        assert (response.status_code, response.json()["state"]) == (200, "succeeded")
        assert [_db(app).get_ai_settings()] == confirmed
        assert _processes(fake) == 1
    finally:
        runtime.shutdown()


@pytest.mark.parametrize("point", ["after_cli", "before_write"])
def test_old_check_does_not_undo_a_login_that_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, point: str
) -> None:
    """O **Verificar** leu a conta com o login pendente e so grava depois de ele concluir."""
    gate = tmp_path / "conclui"
    status = NOT_LOGGED if point == "after_cli" else LOGGED
    fake = _fake(tmp_path, status=status, completed=True, gate=str(gate))
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    if point == "before_write":
        _db(app).save_ai_provider_status("chatgpt", AIStatus.SESSION_EXPIRED)
    real_check, real_record = CliConnector.check, runtime._record

    def finish_login() -> None:
        gate.touch()
        _wait_state(other, "succeeded")
        assert _saved(app) == AIStatus.CONNECTED

    def check(connector: CliConnector) -> AIStatus:
        code = real_check(connector)
        finish_login()
        return code

    def record(*args: Any, **kwargs: Any) -> Any:
        finish_login()
        return real_record(*args, **kwargs)

    try:
        assert pc.post(URL).json()["state"] == "pending"
        if point == "after_cli":
            monkeypatch.setattr(CliConnector, "check", check)
        else:
            monkeypatch.setattr(runtime, "_record", record)
        body = pc.post("/api/v1/ai/chatgpt/check").json()
        assert _saved(app) == AIStatus.CONNECTED
        assert body["status"] == "connected"  # a resposta mostra o estado que vale
    finally:
        runtime.shutdown()


def _after_preflight(
    monkeypatch: pytest.MonkeyPatch, runtime: AiRuntime, action: Callable[[], None]
) -> None:
    """Roda `action` entre a 1a verificacao do login e a decisao; as seguintes sao normais."""
    real_preflight = runtime._preflight_login

    def preflight(*args: Any) -> Any:
        monkeypatch.setattr(runtime, "_preflight_login", real_preflight)
        result = real_preflight(*args)
        action()
        return result

    monkeypatch.setattr(runtime, "_preflight_login", preflight)


@pytest.mark.parametrize(
    "first",
    [{"status": LOGGED}, {"status": API_KEY}, {"version": {"stdout": "codex-cli 0.179.0\n"}}],
    ids=["connected", "auth_method_mismatch", "cli_unsupported"],
)
def test_login_answer_follows_a_newer_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first: dict[str, Any]
) -> None:
    """A verificacao do login leu `first`; antes de ela decidir, **Verificar** leu a saida."""
    fake = _fake(tmp_path)
    logged_out = fake.scenario
    fake.set(**{**logged_out, **first})
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)

    def newer_check() -> None:
        fake.set(**logged_out)
        assert other.post("/api/v1/ai/chatgpt/check").json()["status"] == "not_logged_in"

    _after_preflight(monkeypatch, runtime, newer_check)
    try:
        response = pc.post(URL)
        assert (response.status_code, response.json().get("state")) == (200, "pending")
        assert _saved(app) == AIStatus.NOT_LOGGED_IN
        assert _processes(fake) == 1
    finally:
        runtime.shutdown()


def test_old_logged_out_read_does_not_erase_a_valid_consent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A verificacao leu a saida; antes de ela decidir, **Testar** achou a conta de novo."""
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    assert _put(pc, "chatgpt").status_code == 200
    accepted = _db(app).get_ai_settings()

    def account_is_back() -> None:
        fake.set(**{**fake.scenario, "status": LOGGED, "call": LIMITED_CALL})
        assert other.post("/api/v1/ai/chatgpt/test").json()["status"] == "usage_limit"

    _after_preflight(monkeypatch, runtime, account_is_back)
    try:
        response = pc.post(URL)
        assert (response.status_code, _db(app).get_ai_settings()) == (409, accepted)
        assert _code(response) == "ai_already_connected"
        assert _processes(fake) == 0
    finally:
        runtime.shutdown()


def test_login_answer_follows_its_own_read_when_the_saved_one_is_older(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """**Testar** gravou `connected`, a conta saiu, e so entao o login leu `not_logged_in`."""
    fake = _fake(tmp_path, status=LOGGED)
    fake.set(**{**fake.scenario, "call": GOOD_CALL})
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    assert _put(pc, "chatgpt").status_code == 200
    _db(app).save_ai_provider_status("chatgpt", AIStatus.SESSION_EXPIRED)
    real_acquire = runtime._acquire

    def acquire(call: _Call, *args: Any, **kwargs: Any) -> None:
        if call.kind == "login":
            assert other.post("/api/v1/ai/chatgpt/test").json()["status"] == "connected"
            fake.set(**{**fake.scenario, "status": NOT_LOGGED})
        real_acquire(call, *args, **kwargs)

    monkeypatch.setattr(runtime, "_acquire", acquire)
    try:
        response = pc.post(URL)
        assert (response.status_code, response.json().get("state")) == (200, "pending")
        assert _saved(app) == AIStatus.NOT_LOGGED_IN  # senao o proximo `POST` seria recusado
        assert _db(app).get_ai_settings().consent_version is None
        assert _processes(fake) == 1
    finally:
        runtime.shutdown()


def test_login_gives_up_when_every_check_is_outdated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sem leitura atual nao ha resposta sobre a conta: `ai_busy`, com o aceite intacto."""
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    assert _put(pc, "chatgpt").status_code == 200
    accepted = _db(app).get_ai_settings()
    real_preflight = runtime._preflight_login
    checks: list[str] = []

    def preflight(*args: Any) -> Any:
        result = real_preflight(*args)
        checks.append(other.post("/api/v1/ai/chatgpt/check").json()["status"])
        return result

    try:
        with monkeypatch.context() as patch:
            patch.setattr(runtime, "_preflight_login", preflight)
            response = pc.post(URL)
        assert (response.status_code, _db(app).get_ai_settings()) == (409, accepted)
        assert _code(response) == "ai_busy"
        assert checks == ["not_logged_in"] * 3
        assert _processes(fake) == 0
        assert pc.get(URL).json()["state"] == "idle"
        assert pc.post(URL).json()["state"] == "pending"  # a reserva foi solta
    finally:
        runtime.shutdown()


@pytest.mark.parametrize(
    ("window", "use"),
    [("before_preflight", "test"), ("before_preflight", "generate"), ("after_preflight", "test")],
)
def test_login_respects_a_use_that_proved_the_session_valid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, window: str, use: str
) -> None:
    """O `POST` leu `session_expired`; antes de ele decidir, um uso de verdade da certo."""
    fake = _fake(tmp_path, status=LOGGED)
    fake.set(**{**fake.scenario, "call": GOOD_CALL})
    app, _ = _login_app(tmp_path, fake)
    pc, other = _pc(app), _pc(app)
    runtime = _runtime(app)
    assert _put(pc, "chatgpt").status_code == 200
    accepted = _db(app).get_ai_settings()
    _db(app).save_ai_provider_status("chatgpt", AIStatus.SESSION_EXPIRED)
    real_acquire, real_preflight = runtime._acquire, runtime._preflight_login

    def use_session() -> None:
        if use == "test":
            body = other.post("/api/v1/ai/chatgpt/test").json()
            assert body["status"] == "connected", body
        else:
            _generate(runtime, runtime.active()[1], provider="chatgpt")
        assert _saved(app) == AIStatus.CONNECTED

    def acquire(call: _Call, *args: Any, **kwargs: Any) -> None:
        if call.kind == "login":
            use_session()
        real_acquire(call, *args, **kwargs)

    def preflight(*args: Any) -> Any:
        result = real_preflight(*args)
        use_session()
        return result

    if window == "before_preflight":
        monkeypatch.setattr(runtime, "_acquire", acquire)
    else:
        monkeypatch.setattr(runtime, "_preflight_login", preflight)
    try:
        response = pc.post(URL)
        assert (response.status_code, _db(app).get_ai_settings()) == (409, accepted)
        assert _code(response) == "ai_already_connected"
        assert _saved(app) == AIStatus.CONNECTED
        assert _processes(fake) == 0
    finally:
        runtime.shutdown()


def test_login_that_cannot_open_its_thread_does_not_stay_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    runtime = _runtime(app)
    real_start = threading.Thread.start

    def no_thread(thread: threading.Thread) -> None:
        if thread.name == "ai-login":
            raise RuntimeError("can't start new thread")
        real_start(thread)

    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", no_thread)
        with pytest.raises(RuntimeError):
            runtime.start_login("pc")
    assert runtime.login.snapshot().state == "idle"
    assert _put(_pc(app), "chatgpt").status_code == 200
    assert _processes(fake) == 0
    runtime.shutdown()


def test_expires_at_counts_from_the_start_of_the_login(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)

    class Late(_Clock):
        """O codigo so chega 20 s depois do inicio."""

        calls = 0

        def __call__(self) -> float:
            self.calls += 1
            return self.now if self.calls == 1 else self.now + 20

    _runtime(app).login = CodexLogin(clock=Late())
    try:
        before = datetime.now().astimezone()
        body = _pc(app).post(URL).json()
        left = (datetime.fromisoformat(body["expires_at"]) - before).total_seconds()
        assert 878 <= left <= 882
    finally:
        _runtime(app).shutdown()


def test_claude_has_no_login(tmp_path: Path) -> None:
    """Com `CRAS_AI_CLAUDE_LOGIN` desligado, que e o padrao (D13)."""
    fake = _fake(tmp_path)
    app, claude = _login_app(tmp_path, fake)
    pc = _pc(app)
    url = "/api/v1/ai/claude/login"
    assert _code(pc.post(url)) == "ai_login_disabled"
    code = pc.post(f"{url}/code", json={"login_id": "x", "code": "a#b"})
    assert (code.status_code, _code(code)) == (409, "ai_login_disabled")
    for method in ("GET", "DELETE"):
        response = pc.request(method, url)
        assert response.status_code == 200, method
        assert response.json() == dict.fromkeys(LOGIN_KEYS) | {"state": "idle"}
    providers = pc.get("/api/v1/ai").json()["providers"]
    assert [p["can_login"] for p in providers] == [False, True]
    assert pc.post("/api/v1/ai/claude/check").json()["can_login"] is False
    assert claude.calls == 0
    assert fake.kinds() == []


@pytest.mark.parametrize(
    ("url", "code"),
    [
        (OFFICIAL_URL + "/", CODE),
        (OFFICIAL_URL + "?x=1", CODE),
        ("https://auth.openai.invalid/codex/device", CODE),
        (None, CODE),
        (OFFICIAL_URL, "codigo com espaco"),
        (OFFICIAL_URL, "A" * 33),
    ],
)
def test_unofficial_link_is_refused(tmp_path: Path, url: str | None, code: str) -> None:
    fake = _fake(tmp_path, url=url, code=code)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        body = pc.post(URL).json()
        assert (body["state"], body["error_code"]) == ("failed", "unavailable")
        assert (body["verification_url"], body["user_code"]) == (None, None)
        assert pc.get(URL).json() == body
    finally:
        _runtime(app).shutdown()


def test_login_expires_after_15_minutes(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    clock = _Clock()
    _runtime(app).login = CodexLogin(clock=clock)
    pc = _pc(app)
    try:
        assert pc.post(URL).json()["state"] == "pending"
        clock.now += 899
        time.sleep(0.5)
        assert pc.get(URL).json()["state"] == "pending"
        clock.now += 1
        body = _wait_state(pc, "expired")
        assert (body["verification_url"], body["user_code"]) == (None, None)
        assert _methods(fake)[-1] == "account/login/cancel"
    finally:
        _runtime(app).shutdown()


def test_no_answer_in_30_seconds_fails(tmp_path: Path) -> None:
    fake = _fake(tmp_path, silent=True)
    app, _ = _login_app(tmp_path, fake)

    class Jumping(_Clock):
        def __call__(self) -> float:
            self.now += 1
            return self.now

    _runtime(app).login = CodexLogin(clock=Jumping())
    body = _pc(app).post(URL).json()
    assert (body["state"], body["error_code"]) == ("failed", "unavailable")


@pytest.mark.parametrize("how", ["cancel", "shutdown"])
def test_cancel_and_shutdown_leave_no_process(tmp_path: Path, how: str) -> None:
    fake = _fake(tmp_path, pid_file=str(tmp_path / "fake" / "pids.json"))
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    watch = None
    try:
        assert pc.post(URL).json()["state"] == "pending"
        pids = fake.pids()
        assert pids is not None
        watch = ProcessWatch(pids, fake.created())
        if how == "cancel":
            assert pc.delete(URL).json()["state"] == "canceled"
        else:
            _runtime(app).shutdown()
        assert watch.wait_dead(5) == []
        assert _methods(fake)[-1] == "account/login/cancel"
        assert list((tmp_path / "work").iterdir()) == []
    finally:
        _runtime(app).shutdown()
        if watch is not None:
            watch.close()


def test_no_secret_leaks_and_only_four_methods(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret = "ISCA-" + "9Z9Z9Z"
    codex_home = tmp_path / "codex-home"
    codex_home.mkdir()
    (codex_home / "auth.json").write_text('{"token":"isca"}', encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(codex_home))
    opened: list[str] = []
    real_open = io.open

    def spy(file: Any, *args: Any, **kwargs: Any) -> Any:
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(io, "open", spy)
    monkeypatch.setattr("builtins.open", spy)

    fake = _fake(tmp_path, code=secret, completed=True, delay=1.0)
    token = "t" * 64
    app, _ = _login_app(tmp_path, fake, access_token=token, ai_remote_control=True)
    records: list[logging.LogRecord] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    target = logging.getLogger("cras_atas")
    handler, previous = Capture(), target.level
    target.addHandler(handler)
    target.setLevel(logging.DEBUG)
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    # Quem nao controla (origem alheia) nunca ve link nem codigo.
    stranger = _paired(app, token, headers={**PHONE_ORIGIN, "Origin": "https://outro.invalid"})
    try:
        started = pc.post(URL).json()
        assert started["user_code"] == secret
        seen = stranger.get(URL).json()
        assert (seen["state"], seen["verification_url"], seen["user_code"]) == (
            "pending",
            None,
            None,
        )
        _wait_state(pc, "succeeded")
    finally:
        _runtime(app).shutdown()
        target.removeHandler(handler)
        target.setLevel(previous)

    events = [
        (r.getMessage(), dict(getattr(r, FIELDS_ATTR)))
        for r in records
        if r.getMessage().startswith("ai_login")
    ]
    assert [name for name, _ in events] == ["ai_login_started", "ai_login_finished"]
    assert events[0][1] == {"provider": "chatgpt", "origin": "pc"}
    finished = events[1][1]
    assert finished.pop("duration_ms") >= 0
    assert finished == {
        "provider": "chatgpt",
        "status": "succeeded",
        "error_code": None,
        "origin": "pc",
    }
    logs = "\n".join(JsonFormatter().format(r) for r in records)
    stored = b"".join(
        path.read_bytes() for path in (tmp_path / "synthetic-data").rglob("*") if path.is_file()
    )
    for bait in (secret, OFFICIAL_URL, started["login_id"], "login-do-codex"):
        assert bait not in logs
        assert bait.encode() not in stored
    assert secret not in repr(_runtime(app).login.__dict__)
    assert not [name for name in opened if name.endswith("auth.json")]
    assert set(_methods(fake)) <= FOUR_METHODS
    assert None not in [e.get("method") for e in fake.records() if e["kind"] == "method"]
    argv = next(e["argv"] for e in fake.records() if e["kind"] == "app_server")
    assert argv == [
        "app-server",
        "-c",
        "features.hooks=false",
        "-c",
        "features.apps=false",
        "-c",
        "mcp_servers={}",
    ]


@pytest.mark.parametrize("ending", ["succeeded", "canceled", "expired", "shutdown"])
def test_app_server_only_gets_the_four_methods(tmp_path: Path, ending: str) -> None:
    """Lista fechada (plano 8.4): a sequencia exata que chega ao `app-server`, em cada fim.

    O CLI falso tambem manda um pedido do servidor, que o app nao responde. Uma resposta
    apareceria aqui como metodo `None`.
    """
    fake = _fake(tmp_path, completed=True if ending == "succeeded" else None)
    app, _ = _login_app(tmp_path, fake)
    clock = _Clock()
    _runtime(app).login = CodexLogin(clock=clock)
    pc = _pc(app)
    try:
        assert pc.post(URL).status_code == 200
        if ending == "canceled":
            pc.delete(URL)
        elif ending == "shutdown":
            _runtime(app).shutdown()
        elif ending == "expired":
            clock.now += 900
        _wait_state(pc, "canceled" if ending == "shutdown" else ending)
    finally:
        _runtime(app).shutdown()

    sent = ["initialize", "initialized", "account/login/start"]
    if ending != "succeeded":
        sent.append("account/login/cancel")
    assert _methods(fake) == sent


def test_turn_on_consent_is_not_needed_to_log_in(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app, _ = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert pc.post(URL).json()["state"] == "pending"
        assert _db(app).get_ai_settings() == AISettings()
        assert pc.put("/api/v1/ai/active", json=_consent("chatgpt")).status_code == 409
    finally:
        _runtime(app).shutdown()
