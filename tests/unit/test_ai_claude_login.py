"""Login do Claude pelo app (D13, ADR-0020, plano 9, fatia C1), so com o CLI falso.

Nenhum teste usa rede, conta ou CLI real. Iscas (link, codigo) sao montadas em tempo de
execucao.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.fixtures.fake_ai_cli import FakeCli, ProcessWatch
from tests.unit.test_ai_login import URL as CHATGPT_URL
from tests.unit.test_ai_login import _fake as _codex_fake
from tests.unit.test_ai_minutes_flow import _seed_completed
from tests.unit.test_ai_routes import (
    PHONE_ORIGIN,
    FakeConnector,
    _app,
    _Clock,
    _code,
    _db,
    _exp_consent,
    _paired,
    _pc,
)
from tests.unit.test_ai_runtime import _wait_until

from cras_atas.db import AISettings
from cras_atas.logging_utils import JsonFormatter
from cras_atas.schemas import AIStatus
from cras_atas.services.ai import claude_login as claude_login_module
from cras_atas.services.ai import runtime as runtime_module
from cras_atas.services.ai.claude_login import ClaudeLogin, official_link, valid_code
from cras_atas.services.ai.connector import CliConnector
from cras_atas.services.ai.runtime import AiRuntime

URL = "/api/v1/ai/claude/login"
CODE_URL = f"{URL}/code"
TOKEN = "t" * 64
NOT_LOGGED = {"stdout": '{"authMethod": "none"}', "exit": 1}
LOGGED = {"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})}
REDIRECT = "https://platform.claude.com/oauth/code/callback"
STATE_BAIT = "estado-" + "isca-7Q7Q"
CODE = "codigo-" + "isca-4K4K#" + STATE_BAIT


def _link(
    base: str = "https://claude.com/cai/oauth/authorize",
    redirect: str = quote(REDIRECT, safe=""),
) -> str:
    return f"{base}?code=true&redirect_uri={redirect}&state={STATE_BAIT}"


LINK = _link()
REFUSED_LINKS = {
    "http": _link("http://claude.com/cai/oauth/authorize", redirect=REDIRECT),
    "other_host": _link("https://claude.invalid/cai/oauth/authorize"),
    "user": _link("https://dono" + chr(64) + "claude.com/cai/oauth/authorize"),
    "port": _link("https://claude.com:443/cai/oauth/authorize"),
    "path_of_other_host": _link("https://claude.ai/cai/oauth/authorize"),
    "fragment": LINK + "#x",
    "short_link": "https://claude.ai/o/abc123",
    "wrong_redirect": _link(redirect=quote("https://outro.invalid/callback", safe="")),
    "two_redirects": LINK + "&redirect_uri=" + quote(REDIRECT, safe=""),
    "too_long": LINK + "&x=" + "a" * 2048,
    "non_ascii": LINK + "&x=é",
    "with_text": "visit: " + LINK,
}


def _fake(tmp_path: Path, *, status: dict[str, Any] = NOT_LOGGED, **login: Any) -> FakeCli:
    spec = {"url": LINK, "exit": 0, "then_status": LOGGED, **login}
    return FakeCli(
        tmp_path / "fake",
        version={"stdout": "2.1.332 (Claude Code)\n"},
        status=status,
        claude_login=spec,
    )


def _login_app(
    tmp_path: Path, fake: FakeCli, *, chatgpt: Any = None, **kwargs: Any
) -> FastAPI:
    claude = CliConnector("claude", command_prefix=fake.prefix(), work_parent=tmp_path / "work")
    kwargs.setdefault("ai_experimental", True)
    kwargs.setdefault("ai_claude_login", True)
    return _app(
        tmp_path,
        profiles=None,
        connectors={"claude": claude, "chatgpt": chatgpt or FakeConnector("chatgpt")},  # type: ignore[dict-item]
        **kwargs,
    )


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


def _logins(fake: FakeCli) -> int:
    return fake.kinds().count("claude_login")


def _codes(fake: FakeCli) -> list[str]:
    return [str(e["line"]) for e in fake.records() if e["kind"] == "code"]


def _start(client: TestClient) -> str:
    body = client.post(URL).json()
    assert body["state"] == "pending", body
    return str(body["login_id"])


def _send(client: TestClient, login_id: str, code: str = CODE) -> Any:
    return client.post(CODE_URL, json={"login_id": login_id, "code": code})


# --- Link e codigo -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "link", [LINK, _link("https://claude.ai/oauth/authorize")], ids=["claude.com", "claude.ai"]
)
def test_official_link_is_returned(link: str) -> None:
    assert official_link(link) == link


@pytest.mark.parametrize("link", list(REFUSED_LINKS.values()), ids=list(REFUSED_LINKS))
def test_official_link_refuses_the_rest(link: str) -> None:
    assert official_link(link) is None


def test_official_link_refuses_a_url_that_does_not_parse() -> None:
    assert official_link("https://[claude.com/cai/oauth/authorize") is None


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (CODE, True),
        ("a#b", True),
        ('!"$~#{}', True),
        ("a" * 512 + "#" + "b" * 512, True),
        ("a" * 513 + "#b", False),
        ("a#" + "b" * 513, False),
        ("sem-cerquilha", False),
        ("a#b#c", False),
        ("#b", False),
        ("a#", False),
        ("a b#c", False),
        ("a#b\n", False),
        ("a#é", False),
    ],
)
def test_valid_code(code: str, expected: bool) -> None:
    assert valid_code(code) is expected


def test_login_object_repr_has_no_data() -> None:
    assert repr(ClaudeLogin()) == "ClaudeLogin()"


# --- Fluxo ---------------------------------------------------------------------------------


def test_option_off_has_no_button_and_starts_nothing(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app = _login_app(tmp_path, fake, ai_claude_login=False)
    pc = _pc(app)
    assert _code(pc.post(URL)) == "ai_login_disabled"
    assert _code(_send(pc, "x")) == "ai_login_disabled"
    providers = pc.get("/api/v1/ai").json()["providers"]
    assert [p["can_login"] for p in providers] == [False, True]
    assert fake.kinds() == []
    assert pc.post("/api/v1/ai/claude/check").json()["can_login"] is False
    assert _logins(fake) == 0


@pytest.mark.parametrize("who", ["pc", "phone"])
def test_pc_and_phone_login_with_code(tmp_path: Path, who: str) -> None:
    fake = _fake(tmp_path)
    if who == "pc":  # um neto segura a saida: o fim vem pelo codigo de saida
        fake.scenario["claude_login"]["pid_file"] = str(fake.pid_file)  # type: ignore[index]
        fake.scenario_path.write_text(json.dumps(fake.scenario), encoding="utf-8")
    app = _login_app(tmp_path, fake, access_token=TOKEN, ai_remote_control=True)
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": TOKEN}).status_code == 200
    client = pc if who == "pc" else _paired(app, TOKEN)
    try:
        providers = pc.get("/api/v1/ai").json()["providers"]
        assert [p["can_login"] for p in providers] == [True, True]
        started = client.post(URL)
        assert started.status_code == 200, started.text
        assert started.headers["Cache-Control"] == "no-store"
        body = started.json()
        assert (body["state"], body["verification_url"]) == ("pending", LINK)
        assert (body["user_code"], body["error_code"]) == (None, None)
        assert body["login_id"] and body["expires_at"]
        # Quem nao controla (origem alheia) nao ve o link.
        stranger = _paired(app, TOKEN, headers={**PHONE_ORIGIN, "Origin": "https://o.invalid"})
        assert stranger.get(URL).json()["verification_url"] is None
        assert _send(client, body["login_id"]).status_code == 200
        done = _wait_state(client, "succeeded")
        assert (done["verification_url"], done["error_code"]) == (None, None)
        assert _codes(fake) == [CODE + "\n"]
        assert client.post("/api/v1/ai/claude/check").json()["status"] == "connected"
        assert pc.get("/api/v1/ai").json()["active_provider"] is None  # segue desligado
        entry = next(e for e in fake.records() if e["kind"] == "claude_login")
        env = {k.upper(): v for k, v in entry["env"].items()}  # type: ignore[union-attr]
        assert env["BROWSER"].lower().endswith("\\system32\\where.exe")
        assert env["CLAUDE_CODE_FULL_SIGN_IN_LINK"] == "1"
        assert "CLAUDE_CONFIG_DIR" not in env
    finally:
        _runtime(app).shutdown()


def test_claude_login_refusals_start_no_process(tmp_path: Path) -> None:
    fake = _fake(tmp_path, hang_after_code=True)
    codex = _codex_fake(tmp_path / "codex")
    chatgpt = CliConnector(
        "chatgpt", command_prefix=codex.prefix(), work_parent=tmp_path / "codex-work"
    )
    app = _login_app(
        tmp_path, fake, chatgpt=chatgpt, access_token=TOKEN, ai_remote_control=True
    )
    runtime = _runtime(app)
    settings = app.state.settings
    clock = _Clock()
    runtime.remote_limiter._clock = clock
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": TOKEN}).status_code == 200
    phone = _paired(app, TOKEN)
    anonymous = _paired(app, "")
    try:
        for url in (URL, CODE_URL):
            assert anonymous.post(url).status_code == 401
            assert _code(phone.post(url, headers={"X-Cras-Local": "0"})) == "ai_pc_only"
            assert _code(pc.post(url, headers={"X-Cras-Local": "0"})) == "ai_pc_only"

        settings.ai_claude_login = False
        assert _code(pc.post(URL)) == "ai_login_disabled"
        settings.ai_claude_login = True
        settings.minutes_provider = "openai_compatible"
        assert _code(pc.post(URL)) == "ai_managed_by_env"
        settings.minutes_provider = "local_extractive"
        settings.ai_experimental = False  # perfil `not_evaluated`
        assert _code(pc.post(URL)) == "ai_not_available"
        settings.ai_experimental = True
        for status in (AIStatus.CONNECTED, AIStatus.AUTH_METHOD_MISMATCH):
            _db(app).save_ai_provider_status("claude", status)
            assert _code(pc.post(URL)) == "ai_already_connected"
        _db(app).save_ai_provider_status("claude", AIStatus.NOT_LOGGED_IN)
        assert _logins(fake) == 0
        assert _code(_send(pc, "nenhum")) == "ai_login_not_pending"

        login_id = _start(pc)
        assert _code(pc.post(URL)) == "ai_login_in_progress"
        assert _code(pc.post(CHATGPT_URL)) == "ai_login_in_progress"
        assert _logins(fake) == 1
        assert codex.kinds() == []
        assert _code(_send(pc, "outro-login")) == "ai_login_not_pending"
        assert _send(pc, login_id).status_code == 200
        assert _code(_send(pc, login_id)) == "ai_login_not_pending"  # repetido
        _wait_until(lambda: len(_codes(fake)) == 1)
        pc.delete(URL)

        assert pc.post(CHATGPT_URL).json()["state"] == "pending"
        assert _code(pc.post(URL)) == "ai_login_in_progress"
        assert _logins(fake) == 1
        pc.delete(CHATGPT_URL)

        clock.now += 60
        for _ in range(10):
            assert phone.delete(URL).status_code == 200  # DELETE nao conta
            assert runtime.remote_limiter.acquire() == 0
        assert _code(phone.post(URL)) == "rate_limited"
        assert _code(_send(phone, login_id)) == "rate_limited"
        assert _logins(fake) == 1
    finally:
        runtime.shutdown()


def test_code_link_and_token_never_leak(tmp_path: Path) -> None:
    fake = _fake(tmp_path, delay=0.5)
    app = _login_app(tmp_path, fake, access_token=TOKEN, ai_remote_control=True)
    records: list[logging.LogRecord] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    target = logging.getLogger("cras_atas")
    handler, previous = Capture(), target.level
    target.addHandler(handler)
    target.setLevel(logging.DEBUG)
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": TOKEN}).status_code == 200
    stranger = _paired(app, TOKEN, headers={**PHONE_ORIGIN, "Origin": "https://o.invalid"})
    answers: list[str] = []
    linked: list[str] = []  # respostas a quem gerencia com o login pendente: trazem o link
    try:
        meeting_id = _seed_completed(app, app.state.settings)
        login_id = _start(pc)
        answers.append(stranger.get(URL).text)
        answers.append(pc.post(URL).text)  # 409
        answers.append(_send(pc, login_id, CODE + " ").text)  # 422
        answers.append(pc.post(CODE_URL, content=CODE.encode()).text)  # 422
        answers.append(_send(pc, "outro").text)  # 409
        linked.append(_send(pc, login_id).text)
        answers.append(_send(pc, login_id).text)  # 409
        _wait_state(pc, "succeeded")
        answers.append(pc.get(URL).text)
        answers.append(pc.get("/api/v1/ai").text)
        for export_format in ("markdown", "json"):
            exported = pc.get(
                f"/api/v1/meetings/{meeting_id}/export",
                params={"format": export_format, "include_transcript": True},
            )
            assert exported.status_code == 200
            answers.append(exported.text)
    finally:
        _runtime(app).shutdown()
        target.removeHandler(handler)
        target.setLevel(previous)

    logged = "\n".join(JsonFormatter().format(record) + repr(record.__dict__) for record in records)
    assert "ai_login_started" in logged and "ai_login_finished" in logged
    baits = (CODE, CODE.split("#")[0], STATE_BAIT, LINK, login_id)
    for bait in baits:
        assert bait not in logged
    for bait in baits[:-1]:  # o `login_id` vai na resposta, so nela
        assert bait not in "\n".join(answers)
    assert CODE not in linked[0] and LINK in linked[0]
    files = [p for p in tmp_path.rglob("*") if p.is_file() and fake.folder not in p.parents]
    assert any(p.stat().st_size for p in files)
    for path in files:
        content = path.read_bytes()
        for bait in baits:
            assert bait.encode() not in content, path.name
    assert set(fake.kinds()) <= {"version", "status", "claude_login", "code"}
    for entry in fake.records():
        if entry["kind"] != "code":  # o codigo so chega pela entrada
            assert CODE not in json.dumps(entry)
    for module in (claude_login_module, runtime_module):
        source = Path(str(module.__file__)).read_text(encoding="utf-8").lower()
        assert ".credentials" not in source


@pytest.mark.parametrize("name", ["http", "other_host", "wrong_redirect", "too_long", "non_ascii"])
def test_unlisted_link_is_refused(tmp_path: Path, name: str) -> None:
    _assert_link_refused(tmp_path, REFUSED_LINKS[name])


@pytest.mark.parametrize("name", ["user", "port", "fragment", "short_link"])
def test_unlisted_link_is_refused_too(tmp_path: Path, name: str) -> None:
    _assert_link_refused(tmp_path, REFUSED_LINKS[name])


def _assert_link_refused(tmp_path: Path, link: str) -> None:
    fake = _fake(tmp_path, url=link)
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        response = pc.post(URL)
        body = response.json()
        assert (body["state"], body["error_code"]) == ("failed", "unavailable")
        assert body["verification_url"] is None
        assert STATE_BAIT not in response.text + pc.get(URL).text
    finally:
        _runtime(app).shutdown()


def test_bad_code_format_is_422_and_nothing_written(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        login_id = _start(pc)
        bad = [
            _send(pc, login_id, code)
            for code in ("sem-cerquilha", "a#b#c", "a b#c", "a#b\n", "a" * 513 + "#b")
        ]
        for content in (b"nao e json", b"[]", b'{"login_id": 1, "code": "a#b"}', b"[" * 5000):
            bad.append(pc.post(CODE_URL, content=content))
        for response in bad:
            assert response.status_code == 422, response.text
            assert _code(response) == "validation_error"
            assert "cerquilha" not in response.text
        assert _codes(fake) == []
        assert pc.get(URL).json()["state"] == "pending"
        assert _send(pc, login_id).status_code == 200
        _wait_state(pc, "succeeded")
        assert _codes(fake) == [CODE + "\n"]
    finally:
        _runtime(app).shutdown()


@pytest.mark.parametrize(
    ("login", "error"),
    [
        ({"exit": 1}, "code_rejected"),
        ({"exit": 0, "then_status": None}, "unavailable"),  # saiu com 0 sem conectar
    ],
)
def test_rejected_code_ends_with_code_rejected(
    tmp_path: Path, login: dict[str, Any], error: str
) -> None:
    fake = _fake(tmp_path, **login)
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        assert _send(pc, _start(pc)).status_code == 200
        body = _wait_state(pc, "failed")
        assert body["error_code"] == error
        assert _db(app).get_ai_provider_statuses() == {}
        assert _db(app).get_ai_settings() == AISettings()
    finally:
        _runtime(app).shutdown()


def test_login_expires_after_15_minutes(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app = _login_app(tmp_path, fake)
    clock = _Clock()
    _runtime(app).claude_login._clock = clock
    pc = _pc(app)
    try:
        login_id = _start(pc)
        clock.now += 899
        time.sleep(0.3)
        assert pc.get(URL).json()["state"] == "pending"
        clock.now += 1
        _wait_state(pc, "expired")
        assert _code(_send(pc, login_id)) == "ai_login_not_pending"
    finally:
        _runtime(app).shutdown()


def test_no_answer_after_code_fails(tmp_path: Path) -> None:
    fake = _fake(tmp_path, hang_after_code=True)
    app = _login_app(tmp_path, fake)
    clock = _Clock()
    _runtime(app).claude_login._clock = clock
    pc = _pc(app)
    try:
        assert _send(pc, _start(pc)).status_code == 200
        _wait_until(lambda: len(_codes(fake)) == 1)
        clock.now += 59
        time.sleep(0.3)
        assert pc.get(URL).json()["state"] == "pending"
        clock.now += 1
        assert _wait_state(pc, "failed")["error_code"] == "unavailable"
    finally:
        _runtime(app).shutdown()


def test_no_link_in_30_seconds_fails(tmp_path: Path) -> None:
    fake = _fake(tmp_path, url=None)
    app = _login_app(tmp_path, fake)
    times = iter([1000.0])
    _runtime(app).claude_login._clock = lambda: next(times, 1030.0)
    pc = _pc(app)
    try:
        body = pc.post(URL).json()
        assert (body["state"], body["error_code"]) == ("failed", "unavailable")
    finally:
        _runtime(app).shutdown()


@pytest.mark.parametrize(
    "stop",
    [
        lambda app, pc: pc.delete(URL).raise_for_status(),
        lambda app, pc: _runtime(app).shutdown(),
    ],
    ids=["cancel", "shutdown"],
)
def test_cancel_and_shutdown_leave_no_process(
    tmp_path: Path, stop: Callable[[FastAPI, TestClient], object]
) -> None:
    fake = _fake(tmp_path)
    fake.scenario["claude_login"]["pid_file"] = str(fake.pid_file)  # type: ignore[index]
    fake.scenario_path.write_text(json.dumps(fake.scenario), encoding="utf-8")
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    watch = None
    try:
        _start(pc)
        pids = fake.pids()
        assert pids is not None
        watch = ProcessWatch(pids, fake.created())
        stop(app, pc)
        assert watch.wait_dead(5) == []
        body = pc.get(URL).json()
        assert (body["state"], body["verification_url"]) == ("canceled", None)
        assert pc.delete(URL).json()["state"] == "canceled"
        assert _codes(fake) == []
    finally:
        _runtime(app).shutdown()
        if watch is not None:
            watch.close()


def test_start_turns_claude_off_and_check_keeps_session_expired(tmp_path: Path) -> None:
    fake = _fake(tmp_path, status=LOGGED, hang_after_code=True)
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    assert pc.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
    epoch = _db(app).get_ai_settings().epoch
    _db(app).save_ai_provider_status("claude", AIStatus.SESSION_EXPIRED)
    assert pc.post("/api/v1/ai/claude/check").json()["status"] == "session_expired"
    try:  # com sessao expirada, o login segue mesmo o CLI dizendo conectado
        _start(pc)
        row = _db(app).get_ai_settings()
        assert row == AISettings(epoch=epoch + 1, updated_at=row.updated_at)
        assert pc.post("/api/v1/ai/claude/check").json()["status"] == "session_expired"
        assert pc.delete("/api/v1/ai/active").status_code == 200
        assert pc.get(URL).json()["state"] == "pending"  # nao cancela o login
    finally:
        _runtime(app).shutdown()


def test_put_claude_is_refused_while_claude_login_is_pending(tmp_path: Path) -> None:
    fake = _fake(tmp_path)
    app = _login_app(tmp_path, fake)
    pc = _pc(app)
    try:
        _start(pc)
        before = _db(app).get_ai_settings()
        refused = pc.put("/api/v1/ai/active", json=_exp_consent("claude"))
        assert (refused.status_code, _code(refused)) == (409, "ai_login_in_progress")
        assert _db(app).get_ai_settings() == before
        assert pc.put("/api/v1/ai/active", json=_exp_consent("chatgpt")).status_code == 200
        assert pc.delete(URL).json()["state"] == "canceled"
        assert pc.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
    finally:
        _runtime(app).shutdown()
