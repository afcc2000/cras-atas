"""Rotas da ata com IA: so PC, ordem das respostas, aceite e estado (plano 4.6, B1).

Somente conectores falsos em memoria: nenhum CLI, processo, rede ou login de verdade.
Iscas (e-mail, caminho, chave) sao montadas em tempo de execucao com dominio `.invalid`.
"""

from __future__ import annotations

import contextlib
import json
import logging
import secrets
import sqlite3
import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from cras_atas.auth import TOKEN_HEADER_NAME
from cras_atas.config import Settings
from cras_atas.db import AISettings, Database
from cras_atas.logging_utils import FIELDS_ATTR, JsonFormatter
from cras_atas.main import create_app
from cras_atas.schemas import (
    AIStatus,
    MeetingSourceType,
    MeetingStatus,
    MeetingSummaryOut,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_PROVIDERS,
    NOT_EVALUATED,
    PROVIDER_PROFILES,
    READY,
    AiCancelledError,
    MinutesPrompt,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import AiRuntime, RemoteActionLimiter

LOCAL_BASE = "http://127.0.0.1:8420"
LOOPBACK = ("127.0.0.1", 50000)
REMOTE = ("203.0.113.7", 50000)
PHONE_BASE = "https://pc.example"
PC_HEADER = {"X-Cras-Local": "1"}

READY_PROFILES = {
    "claude": ProviderProfile(READY, None, None, None),
    "chatgpt": ProviderProfile(READY, None, None, None),
}
GOOD_ANSWER = {
    "summary": "O grupo testou a conexão do aplicativo.",
    "topics_and_decisions": [],
    "action_items": [],
}
PROVIDER_KEYS = {"id", "availability", "status", "checked_at", "consent_version", "can_login"}
PROVIDER_KEYS |= {"model", "model_options", "model_managed_by_env", "model_unavailable"}
STATE_KEYS = {
    "active_provider",
    "managed_by_env",
    "can_manage",
    "consent_version",
    "providers",
    "manage_blocked_reason",
    "consent_at",
    "consent_origin",
}

EMAIL_BAIT = "isca.conta" + "@" + "exemplo.invalid"
PATH_BAIT = "C:" + "\\Users\\isca\\AppData\\segredo.json"
KEY_BAIT = "sk-" + "isca" * 6
BAITS = (EMAIL_BAIT, PATH_BAIT, KEY_BAIT, "isca")


class FakeConnector:
    """Duble do `MinutesConnector`; pode segurar a chamada ate ser liberado ou cancelado."""

    def __init__(
        self,
        provider: str,
        *,
        answer: object = None,
        error: BaseException | None = None,
        check_result: AIStatus | BaseException = AIStatus.CONNECTED,
    ) -> None:
        self.provider = provider
        self.answer = GOOD_ANSWER if answer is None else answer
        self.error = error
        self.check_result = check_result
        self.block = False
        self.calls = 0
        self.checks = 0
        self.started = threading.Event()
        self.release = threading.Event()

    def check(self) -> AIStatus:
        self.checks += 1
        if isinstance(self.check_result, BaseException):
            raise self.check_result
        return self.check_result

    def complete(self, prompt: MinutesPrompt, *, deadline: float, cancelled) -> str:
        self.calls += 1
        self.started.set()
        if self.block:
            while not self.release.wait(0.01):
                if cancelled():
                    raise AiCancelledError
        if self.error is not None:
            raise self.error
        if isinstance(self.answer, str):
            return self.answer
        return json.dumps(self.answer, ensure_ascii=False)


def _settings(tmp_path: Path, **kwargs: Any) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "synthetic-data",
        models_dir=str(tmp_path / "synthetic-models"),
        **kwargs,
    )


def _app(
    tmp_path: Path,
    *,
    access_token: str = "",
    profiles: Any = READY_PROFILES,
    connectors: dict[str, FakeConnector] | None = None,
    **settings_kwargs: Any,
) -> FastAPI:
    settings = _settings(tmp_path, access_token=access_token, **settings_kwargs)
    if connectors is None:
        connectors = {p: FakeConnector(p) for p in AI_PROVIDERS}
    app = create_app(
        settings,
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=connectors,  # type: ignore[arg-type]
        ai_profiles=profiles,
    )
    app.state.db.init_db()  # sem lifespan: nada de worker rodando nestes testes
    app.state.fakes = connectors
    return app


def _pc(app: FastAPI, *, header: bool = True) -> TestClient:
    return TestClient(
        app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER if header else None
    )


def _phone(app: FastAPI, access_token: str | None = None) -> TestClient:
    client = TestClient(app, base_url=PHONE_BASE, client=REMOTE)
    if access_token:
        assert client.post("/api/v1/auth/pair", json={"token": access_token}).status_code == 200
    return client


def _db(app: FastAPI) -> Database:
    return app.state.db


def _consent(provider: str = "claude", **overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "provider": provider,
        "consent_version": AI_CONSENT_VERSION,
        "consent_accepted": True,
        "training_setting_checked": True,
    }
    body.update(overrides)
    return body


def _code(response: Any) -> str:
    return response.json()["error"]["code"]


def _assert_no_bait(text: str) -> None:
    for bait in BAITS:
        assert bait not in text


# --- CA-ATA-02: estado legivel, so codigos -----------------------------------------------------


def test_check_and_test_return_only_codes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    bait = f"{EMAIL_BAIT} {PATH_BAIT} {KEY_BAIT}"
    connectors = {
        "claude": FakeConnector("claude", check_result=RuntimeError(bait)),
        "chatgpt": FakeConnector("chatgpt", answer=f'{{"summary": "{bait}"}}'),
    }
    app = _app(tmp_path, connectors=connectors)
    pc = _pc(app)

    checked = pc.post("/api/v1/ai/claude/check")
    assert checked.status_code == 200
    assert set(checked.json()) == PROVIDER_KEYS
    assert checked.json()["id"] == "claude"
    assert checked.json()["status"] == "unavailable"
    assert checked.json()["availability"] == "ready"

    connectors["claude"].check_result = AIStatus.NOT_LOGGED_IN
    assert pc.post("/api/v1/ai/claude/check").json()["status"] == "not_logged_in"

    tested = pc.post("/api/v1/ai/chatgpt/test")
    assert tested.status_code == 200  # falha do teste e 200 com o codigo
    assert set(tested.json()) == PROVIDER_KEYS
    assert tested.json()["status"] == "invalid_output"

    state = pc.get("/api/v1/ai")
    assert set(state.json()) == STATE_KEYS
    assert [p["id"] for p in state.json()["providers"]] == list(AI_PROVIDERS)
    statuses = {p["id"]: p["status"] for p in state.json()["providers"]}
    assert statuses == {"claude": "not_logged_in", "chatgpt": "unknown"}
    for provider in state.json()["providers"]:
        assert set(provider) == PROVIDER_KEYS
        assert provider["status"] in {s.value for s in AIStatus}

    for response in (checked, tested, state):
        _assert_no_bait(response.text)
    _assert_no_bait(caplog.text)
    saved = _db(app).get_ai_provider_statuses()
    _assert_no_bait(json.dumps({k: [v.status, v.checked_at] for k, v in saved.items()}))


def test_check_and_test_survive_status_db_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(tmp_path)
    app.state.fakes["claude"].check_result = AIStatus.NOT_LOGGED_IN
    db_text = "disk I/O error " + PATH_BAIT

    def broken(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError(db_text)

    monkeypatch.setattr(_db(app), "save_ai_provider_status", broken)
    monkeypatch.setattr(_db(app), "get_ai_provider_statuses", broken)
    pc = _pc(app)
    checked = pc.post("/api/v1/ai/claude/check")
    tested = pc.post("/api/v1/ai/chatgpt/test")
    assert (checked.status_code, checked.json()["status"]) == (200, "not_logged_in")
    assert (tested.status_code, tested.json()["status"]) == (200, "connected")
    for response in (checked, tested):
        assert set(response.json()) == PROVIDER_KEYS
        assert response.json()["checked_at"]
        _assert_no_bait(response.text)


def test_test_needs_30_seconds_and_free_slot(tmp_path: Path) -> None:
    app = _app(tmp_path)
    pc = _pc(app)
    assert pc.post("/api/v1/ai/claude/test").json()["status"] == "connected"
    too_soon = pc.post("/api/v1/ai/chatgpt/test")
    assert too_soon.status_code == 429
    assert _code(too_soon) == "ai_test_too_soon"


def test_busy_slot_answers_409_on_check_and_test(tmp_path: Path) -> None:
    app = _app(tmp_path)
    runtime: AiRuntime = app.state.ai_runtime
    fake: FakeConnector = app.state.fakes["claude"]
    fake.block = True
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = MeetingSummaryOut(
        id="reuniao-ficticia",
        title="Reunião fictícia",
        source_type=MeetingSourceType.UPLOAD,
        audio_mime="audio/wav",
        audio_bytes=0,
        status=MeetingStatus.GENERATING_MINUTES,
        progress_pct=80,
        stage_label="Gerando ata",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    holder = threading.Thread(
        target=lambda: runtime.generate(
            provider="claude",
            epoch=epoch,
            meeting=meeting,
            speakers=[
                SpeakerOut(
                    id="falante-1",
                    speaker_key="SPEAKER_00",
                    default_label="Falante 1",
                    display_name="Falante 1",
                    segment_count=1,
                    talk_time_sec=3.0,
                )
            ],
            segments=[
                SegmentOut(
                    id="trecho-1",
                    seq_index=0,
                    start_sec=0.0,
                    end_sec=3.0,
                    speaker_key="SPEAKER_00",
                    speaker_name="Falante 1",
                    text="Vamos testar a conexão do aplicativo.",
                    confidence=0.9,
                )
            ],
            cancelled=lambda: False,
            wait=False,
        ),
        daemon=True,
    )
    holder.start()
    try:
        assert fake.started.wait(5)
        pc = _pc(app)
        for path in ("/api/v1/ai/claude/check", "/api/v1/ai/claude/test"):
            response = pc.post(path)
            assert response.status_code == 409, path
            assert _code(response) == "ai_busy"
    finally:
        fake.release.set()
        holder.join(5)
    assert not holder.is_alive()


# --- CA-ATA-04 e CA-ATA-10: ligar exige ready, aceite e conferencia do treino ------------------


@pytest.mark.parametrize("provider", AI_PROVIDERS)
@pytest.mark.parametrize(
    "missing",
    [
        {"consent_accepted": False},
        {"training_setting_checked": False},
        {"consent_accepted": None},
        {"training_setting_checked": None},
        {"consent_version": "2025-01"},
        {"consent_version": ""},
        {"consent_version": None},
    ],
    ids=[
        "sem_aceite",
        "sem_conferencia",
        "aceite_ausente",
        "conferencia_ausente",
        "versao_antiga",
        "versao_vazia",
        "versao_ausente",
    ],
)
def test_turn_on_requires_consent_and_training_check(
    tmp_path: Path, provider: str, missing: dict[str, Any]
) -> None:
    app = _app(tmp_path)
    pc = _pc(app)
    body = _consent(provider)
    for key, value in missing.items():
        if value is None:
            body.pop(key)
        else:
            body[key] = value

    refused = pc.put("/api/v1/ai/active", json=body)
    assert refused.status_code == 409
    assert _code(refused) == "ai_consent_required"
    assert _db(app).get_ai_settings() == AISettings()  # banco igual

    accepted = pc.put("/api/v1/ai/active", json=_consent(provider))
    assert accepted.status_code == 200
    assert accepted.json()["active_provider"] == provider
    saved = _db(app).get_ai_settings()
    assert saved.active_provider == provider
    assert saved.consent_version == AI_CONSENT_VERSION
    assert saved.training_checked_at
    assert accepted.json() == pc.get("/api/v1/ai").json()  # PUT devolve o corpo do GET


def test_not_evaluated_provider_cannot_be_turned_on(tmp_path: Path) -> None:
    app = _app(tmp_path, profiles=PROVIDER_PROFILES)  # perfis reais do codigo
    pc = _pc(app)
    for provider in AI_PROVIDERS:
        assert PROVIDER_PROFILES[provider].availability == NOT_EVALUATED
        turned_on = pc.put("/api/v1/ai/active", json=_consent(provider))
        assert turned_on.status_code == 409
        assert _code(turned_on) == "ai_not_available"
        tested = pc.post(f"/api/v1/ai/{provider}/test")
        assert tested.status_code == 409
        assert _code(tested) == "ai_not_available"
        checked = pc.post(f"/api/v1/ai/{provider}/check")  # check e aceito
        assert checked.status_code == 200
        assert checked.json()["availability"] == "not_evaluated"
    assert _db(app).get_ai_settings() == AISettings()
    assert all(fake.calls == 0 for fake in app.state.fakes.values())
    state = pc.get("/api/v1/ai").json()
    assert state["active_provider"] is None
    assert {p["availability"] for p in state["providers"]} == {"not_evaluated"}


def test_old_consent_version_turns_ai_off(tmp_path: Path) -> None:
    app = _app(tmp_path)
    _db(app).turn_on_ai("claude", "2025-01")
    pc = _pc(app)

    state = pc.get("/api/v1/ai").json()
    assert state["active_provider"] is None
    assert state["consent_version"] == AI_CONSENT_VERSION
    health = pc.get("/api/v1/health").json()
    assert (health["minutes_provider"], health["external_llm_active"]) == (
        "local_extractive",
        False,
    )
    assert app.state.ai_runtime.active()[0].value == "local_extractive"
    assert _db(app).get_ai_settings().consent_version == "2025-01"  # leitura nao reescreve

    old = pc.put("/api/v1/ai/active", json=_consent("claude", consent_version="2025-01"))
    assert _code(old) == "ai_consent_required"
    renewed = pc.put("/api/v1/ai/active", json=_consent("claude"))
    assert renewed.json()["active_provider"] == "claude"


# --- CA-ATA-11 e regra 5: so no PC, ordem das respostas ------------------------------------------

MANAGE_ACTIONS: list[tuple[str, str, dict[str, Any] | None]] = [
    ("POST", "/api/v1/ai/claude/check", None),
    ("POST", "/api/v1/ai/chatgpt/check", None),
    ("POST", "/api/v1/ai/claude/test", None),
    ("PUT", "/api/v1/ai/active", _consent("claude")),
    ("PUT", "/api/v1/ai/claude/model", {"model": None}),
]

NOT_PC: list[tuple[str, str, tuple[str, int], dict[str, str]]] = [
    ("sem_cabecalho", LOCAL_BASE, LOOPBACK, {}),
    ("cabecalho_0", LOCAL_BASE, LOOPBACK, {"X-Cras-Local": "0"}),
    ("cabecalho_true", LOCAL_BASE, LOOPBACK, {"X-Cras-Local": "true"}),
    ("cabecalho_vazio", LOCAL_BASE, LOOPBACK, {"X-Cras-Local": ""}),
    ("cliente_remoto", LOCAL_BASE, REMOTE, PC_HEADER),
    ("celular", PHONE_BASE, REMOTE, PC_HEADER),
    ("host_falso", "http://rebind.example:8420", LOOPBACK, PC_HEADER),
    ("origem_externa", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Origin": "https://malicioso.example"}),
    ("origem_null", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Origin": "null"}),
    ("outra_porta", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Origin": "http://127.0.0.1:5173"}),
    ("x_forwarded_for", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "X-Forwarded-For": "203.0.113.9"}),
    ("x_forwarded_host", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "X-Forwarded-Host": "pc.example"}),
    ("x_forwarded_proto", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "X-Forwarded-Proto": "https"}),
    ("forwarded", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Forwarded": "for=203.0.113.9"}),
    ("cross_site", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Sec-Fetch-Site": "cross-site"}),
    ("same_site", LOCAL_BASE, LOOPBACK, {**PC_HEADER, "Sec-Fetch-Site": "same-site"}),
]


@pytest.mark.parametrize("access_token", ["", "pareado"], ids=["sem_pareamento", "pareado"])
def test_manage_actions_are_pc_only(tmp_path: Path, access_token: str) -> None:
    token = secrets.token_hex(32) if access_token else ""
    app = _app(tmp_path, access_token=token)
    auth = {TOKEN_HEADER_NAME: token} if token else {}
    for name, base_url, client_addr, headers in NOT_PC:
        client = TestClient(app, base_url=base_url, client=client_addr)
        for method, path, body in MANAGE_ACTIONS:
            response = client.request(method, path, json=body, headers={**headers, **auth})
            assert response.status_code == 403, (name, path, response.text)
            assert _code(response) == "ai_pc_only"

    assert _db(app).get_ai_settings() == AISettings()
    assert _db(app).get_ai_provider_statuses() == {}
    assert all(f.calls == 0 and f.checks == 0 for f in app.state.fakes.values())

    # Controle positivo: PC direto, com o cabecalho e a propria origem.
    pc = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK)
    same_origin = {**PC_HEADER, **auth, "Origin": LOCAL_BASE, "Sec-Fetch-Site": "same-origin"}
    assert pc.post("/api/v1/ai/claude/check", headers=same_origin).status_code == 200
    turned_on = pc.put("/api/v1/ai/active", json=_consent("claude"), headers=same_origin)
    assert turned_on.status_code == 200


def test_paired_phone_reads_and_turns_off_but_cannot_manage(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=token, ai_remote_control=False)
    pc = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    assert pc.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
    assert pc.get("/api/v1/ai").json()["can_manage"] is True

    phone = _phone(app, token)
    state = phone.get("/api/v1/ai", headers=PC_HEADER)
    assert state.status_code == 200
    assert state.json()["can_manage"] is False
    assert state.json()["active_provider"] == "claude"
    assert _code(phone.post("/api/v1/ai/claude/check", headers=PC_HEADER)) == "ai_pc_only"

    epoch = _db(app).get_ai_settings().epoch
    off = phone.delete("/api/v1/ai/active")
    assert off.status_code == 200
    assert off.json()["active_provider"] is None
    assert off.json() == phone.get("/api/v1/ai").json()  # DELETE devolve o corpo do GET
    assert _db(app).get_ai_settings().epoch == epoch + 1
    again = phone.delete("/api/v1/ai/active")  # idempotente
    assert again.status_code == 200
    assert _db(app).get_ai_settings().epoch == epoch + 1


def test_get_can_manage_ignores_header_but_needs_direct_pc(tmp_path: Path) -> None:
    app = _app(tmp_path)
    assert _pc(app, header=False).get("/api/v1/ai").json()["can_manage"] is True
    proxied = _pc(app).get("/api/v1/ai", headers={"X-Forwarded-For": "203.0.113.9"})
    assert proxied.json()["can_manage"] is False
    assert _phone(app).get("/api/v1/ai").json()["can_manage"] is False


def test_ai_routes_need_session_when_pairing_is_on(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=token)
    calls = [
        ("GET", "/api/v1/ai", None),
        ("DELETE", "/api/v1/ai/active", None),
        *MANAGE_ACTIONS,
        ("POST", "/api/v1/ai/gemini/check", None),  # 401 antes do 400
        ("PUT", "/api/v1/ai/active", {"provider": "gemini"}),
    ]
    for client in (_pc(app), _phone(app)):
        for method, path, body in calls:
            response = client.request(method, path, json=body)
            assert response.status_code == 401, (method, path)
            assert _code(response) == "unauthorized"
    assert _db(app).get_ai_settings() == AISettings()
    assert all(f.calls == 0 and f.checks == 0 for f in app.state.fakes.values())


def test_response_order_after_auth(tmp_path: Path) -> None:
    app = _app(tmp_path)
    not_pc = _pc(app, header=False)
    pc = _pc(app)

    # 403 antes do 400: provedor e corpo invalidos fora do PC.
    assert _code(not_pc.post("/api/v1/ai/gemini/check")) == "ai_pc_only"
    assert _code(not_pc.post("/api/v1/ai/gemini/test")) == "ai_pc_only"
    garbage = not_pc.put("/api/v1/ai/active", content=b"{nao e json")
    assert _code(garbage) == "ai_pc_only"

    # 400 no PC, sem ecoar o valor enviado.
    invalid = [
        pc.post("/api/v1/ai/gemini/check"),
        pc.post("/api/v1/ai/gemini/test"),
        pc.put("/api/v1/ai/active", content=b"{nao e json"),
        pc.put("/api/v1/ai/active", content=b""),
        pc.put("/api/v1/ai/active", json=[]),
        pc.put("/api/v1/ai/active", json={"provider": EMAIL_BAIT}),
        pc.put("/api/v1/ai/active", json={**_consent(), "extra": PATH_BAIT}),
        pc.put("/api/v1/ai/active", json={**_consent(), "consent_accepted": KEY_BAIT}),
        pc.put("/api/v1/ai/active", json={**_consent(), "consent_version": "9" * 40}),
        pc.put("/api/v1/ai/active", content=b" " * 5000),
        pc.put("/api/v1/ai/active", content=b"[" * 4000),  # aninhado: RecursionError
        pc.put("/api/v1/ai/active", content=b'{"provider":' + b"{" * 4000),
    ]
    for response in invalid:
        assert response.status_code == 400, response.text
        assert _code(response) == "validation_error"
        _assert_no_bait(response.text)

    # Corpo valido: not_available antes de consent_required.
    not_ready = _app(tmp_path / "nao-pronto", profiles=PROVIDER_PROFILES)
    response = _pc(not_ready).put("/api/v1/ai/active", json={"provider": "claude"})
    assert _code(response) == "ai_not_available"
    response = pc.put("/api/v1/ai/active", json={"provider": "claude"})
    assert _code(response) == "ai_consent_required"
    assert _db(app).get_ai_settings() == AISettings()


def test_managed_by_env_comes_after_400_and_before_availability(tmp_path: Path) -> None:
    app = _app(tmp_path, profiles=PROVIDER_PROFILES, minutes_provider="openai_compatible")
    pc = _pc(app)
    assert _code(pc.put("/api/v1/ai/active", json={"provider": "gemini"})) == "validation_error"
    managed = pc.put("/api/v1/ai/active", json={"provider": "claude"})
    assert managed.status_code == 409
    assert _code(managed) == "ai_managed_by_env"
    state = pc.get("/api/v1/ai").json()
    assert state["managed_by_env"] is True
    assert state["active_provider"] is None
    assert pc.delete("/api/v1/ai/active").status_code == 200


@pytest.mark.parametrize("field", ["consent_accepted", "training_setting_checked"])
@pytest.mark.parametrize("value", ["yes", "on", "true", "True", "1", 1, 0, 1.0, [], {}])
def test_consent_flags_accept_only_json_booleans(
    tmp_path: Path, field: str, value: object
) -> None:
    app = _app(tmp_path)
    response = _pc(app).put("/api/v1/ai/active", json=_consent(**{field: value}))
    assert response.status_code == 400, response.text
    assert _code(response) == "validation_error"
    assert _db(app).get_ai_settings() == AISettings()  # banco igual
    assert app.state.ai_runtime.active()[0].value == "local_extractive"


def test_env_provider_is_managed_even_without_external_llm(tmp_path: Path) -> None:
    # Decisao do Maestro pela spec: basta CRAS_MINUTES_PROVIDER=openai_compatible.
    app = _app(
        tmp_path,
        minutes_provider="openai_compatible",
        allow_external_llm=False,
        llm_base_url="https://llm.example/v1",
    )
    pc = _pc(app)
    state = pc.get("/api/v1/ai").json()
    assert state["managed_by_env"] is True
    assert state["active_provider"] is None
    for provider in AI_PROVIDERS:
        refused = pc.put("/api/v1/ai/active", json=_consent(provider))
        assert refused.status_code == 409
        assert _code(refused) == "ai_managed_by_env"
    assert _db(app).get_ai_settings() == AISettings()
    # D14: LLM externo bloqueado nao serve de motor.
    assert _engine(pc) == ("local_extractive", False)


# --- health reflete o motor efetivo ---------------------------------------------------------------


def _engine(client: TestClient) -> tuple[str, bool]:
    payload = client.get("/api/v1/health").json()
    return payload["minutes_provider"], payload["external_llm_active"]


def test_health_reflects_active_engine(tmp_path: Path) -> None:
    app = _app(tmp_path)
    pc = _pc(app)
    assert _engine(pc) == ("local_extractive", False)
    assert pc.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
    assert _engine(pc) == ("claude", True)
    assert pc.put("/api/v1/ai/active", json=_consent("chatgpt")).status_code == 200
    assert _engine(pc) == ("chatgpt", True)
    assert pc.delete("/api/v1/ai/active").status_code == 200
    assert _engine(pc) == ("local_extractive", False)

    managed = _app(
        tmp_path / "env", minutes_provider="openai_compatible", llm_model="modelo-ficticio"
    )
    _db(managed).turn_on_ai("claude", AI_CONSENT_VERSION)
    assert _engine(_pc(managed)) == ("openai_compatible", False)


def test_turn_off_from_route_ends_running_call(tmp_path: Path) -> None:
    app = _app(tmp_path)
    runtime: AiRuntime = app.state.ai_runtime
    fake: FakeConnector = app.state.fakes["claude"]
    fake.block = True
    pc = _pc(app)
    assert pc.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
    running = threading.Thread(target=lambda: runtime.test("claude"), daemon=True)
    running.start()
    try:
        assert fake.started.wait(5)
        assert _phone(app).delete("/api/v1/ai/active").status_code == 200
        running.join(5)
        assert not running.is_alive()
    finally:
        fake.release.set()
    assert fake.calls == 1


# --- Emenda G3 (X2): CA-ATA-15, CA-ATA-16, CA-ATA-18 e CA-ATA-19 -----------------------------


def _exp_consent(provider: str = "claude", **overrides: Any) -> dict[str, Any]:
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    return _consent(provider, consent_version=AI_EXPERIMENTAL_CONSENT_VERSION, **overrides)


def test_flag_off_keeps_providers_locked_even_with_saved_consent(tmp_path: Path) -> None:
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    app = _app(tmp_path, profiles=None, ai_experimental=False)
    pc = _pc(app)

    for provider in AI_PROVIDERS:
        for saved_version in (AI_EXPERIMENTAL_CONSENT_VERSION, AI_CONSENT_VERSION):
            _db(app).turn_on_ai(provider, saved_version)  # type: ignore[arg-type]
            state = pc.get("/api/v1/ai").json()
            assert state["active_provider"] is None
            assert state["consent_version"] == AI_CONSENT_VERSION
            assert {p["availability"] for p in state["providers"]} == {"not_evaluated"}
            assert {p["consent_version"] for p in state["providers"]} == {AI_CONSENT_VERSION}
            assert _engine(pc) == ("local_extractive", False)
            assert app.state.ai_runtime.active()[0].value == "local_extractive"

            for body in (_exp_consent(provider), _consent(provider)):
                turned_on = pc.put("/api/v1/ai/active", json=body)
                assert turned_on.status_code == 409
                assert _code(turned_on) == "ai_not_available"

            tested = pc.post(f"/api/v1/ai/{provider}/test")
            assert tested.status_code == 409
            assert _code(tested) == "ai_not_available"

    assert all(fake.calls == 0 for fake in app.state.fakes.values())


def test_flag_promotes_to_experimental_never_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import cras_atas.services.ai.contracts as contracts_mod
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    app = _app(tmp_path / "exp", profiles=None, ai_experimental=True)
    pc = _pc(app)
    state = pc.get("/api/v1/ai").json()
    assert state["consent_version"] == AI_CONSENT_VERSION
    assert {p["availability"] for p in state["providers"]} == {"experimental"}
    assert "ready" not in {p["availability"] for p in state["providers"]}
    assert {p["consent_version"] for p in state["providers"]} == {AI_EXPERIMENTAL_CONSENT_VERSION}

    # Modelo sobrescrito: so o provedor afetado volta a not_evaluated e motor local.
    model_app = _app(
        tmp_path / "model",
        profiles=None,
        ai_experimental=True,
        ai_claude_model="claude-custom",
    )
    _db(model_app).turn_on_ai("claude", AI_EXPERIMENTAL_CONSENT_VERSION)
    model_pc = _pc(model_app)
    model_state = model_pc.get("/api/v1/ai").json()
    by_id = {p["id"]: p for p in model_state["providers"]}
    assert by_id["claude"]["availability"] == "not_evaluated"
    assert by_id["claude"]["consent_version"] == AI_CONSENT_VERSION
    assert by_id["chatgpt"]["availability"] == "experimental"
    assert by_id["chatgpt"]["consent_version"] == AI_EXPERIMENTAL_CONSENT_VERSION
    assert model_state["active_provider"] is None
    assert _engine(model_pc) == ("local_extractive", False)
    assert _code(model_pc.put("/api/v1/ai/active", json=_exp_consent("claude"))) == (
        "ai_not_available"
    )
    assert _code(model_pc.post("/api/v1/ai/claude/test")) == "ai_not_available"
    assert all(fake.calls == 0 for fake in model_app.state.fakes.values())

    # Hash de ata.md alterado: os dois voltam a not_evaluated, mesmo com consentimento salvo.
    bad_instruction = tmp_path / "ata-alterada.md"
    bad_instruction.write_text("instrucao alterada\n", encoding="utf-8")
    _db(app).turn_on_ai("claude", AI_EXPERIMENTAL_CONSENT_VERSION)
    monkeypatch.setattr(contracts_mod, "EXPERIMENTAL_INSTRUCTION_PATH", bad_instruction)
    bad_state = pc.get("/api/v1/ai").json()
    assert bad_state["active_provider"] is None
    assert {p["availability"] for p in bad_state["providers"]} == {"not_evaluated"}
    assert {p["consent_version"] for p in bad_state["providers"]} == {AI_CONSENT_VERSION}
    assert _engine(pc) == ("local_extractive", False)
    for provider in AI_PROVIDERS:
        assert _code(pc.put("/api/v1/ai/active", json=_exp_consent(provider))) == (
            "ai_not_available"
        )
        assert _code(pc.post(f"/api/v1/ai/{provider}/test")) == "ai_not_available"
    assert all(fake.calls == 0 for fake in app.state.fakes.values())


@pytest.mark.parametrize("provider", AI_PROVIDERS)
@pytest.mark.parametrize(
    "missing",
    [
        {"consent_accepted": False},
        {"training_setting_checked": False},
        {"consent_accepted": None},
        {"training_setting_checked": None},
        {"consent_version": AI_CONSENT_VERSION},
        {"consent_version": "2025-01"},
        {"consent_version": ""},
        {"consent_version": None},
    ],
    ids=[
        "sem_aceite",
        "sem_conferencia",
        "aceite_ausente",
        "conferencia_ausente",
        "versao_normal",
        "versao_antiga",
        "versao_vazia",
        "versao_ausente",
    ],
)
def test_experimental_turn_on_needs_experimental_consent(
    tmp_path: Path, provider: str, missing: dict[str, Any]
) -> None:
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    app = _app(tmp_path / "exp", profiles=None, ai_experimental=True)
    pc = _pc(app)
    body = _exp_consent(provider)
    for key, value in missing.items():
        if value is None:
            body.pop(key)
        else:
            body[key] = value

    refused = pc.put("/api/v1/ai/active", json=body)
    assert refused.status_code == 409
    assert _code(refused) == "ai_consent_required"
    assert _db(app).get_ai_settings() == AISettings()

    # Aceite 2026-12 ja salvo nao liga o estado experimental.
    _db(app).turn_on_ai(provider, AI_CONSENT_VERSION)  # type: ignore[arg-type]
    assert pc.get("/api/v1/ai").json()["active_provider"] is None
    assert _engine(pc) == ("local_extractive", False)

    accepted = pc.put("/api/v1/ai/active", json=_exp_consent(provider))
    assert accepted.status_code == 200
    assert accepted.json()["active_provider"] == provider
    assert _engine(pc) == (provider, True)
    assert _db(app).get_ai_settings().consent_version == AI_EXPERIMENTAL_CONSENT_VERSION
    tested = pc.post(f"/api/v1/ai/{provider}/test")
    assert (tested.status_code, tested.json()["status"]) == (200, "connected")
    assert tested.json()["availability"] == "experimental"
    assert tested.json()["consent_version"] == AI_EXPERIMENTAL_CONSENT_VERSION

    # E o aceite 2026-12-exp nao serve para ready.
    ready_app = _app(tmp_path / "ready", profiles=READY_PROFILES)
    _db(ready_app).turn_on_ai(provider, AI_EXPERIMENTAL_CONSENT_VERSION)  # type: ignore[arg-type]
    ready_pc = _pc(ready_app)
    assert ready_pc.get("/api/v1/ai").json()["active_provider"] is None
    assert _engine(ready_pc) == ("local_extractive", False)
    cross = ready_pc.put("/api/v1/ai/active", json=_exp_consent(provider))
    assert cross.status_code == 409
    assert _code(cross) == "ai_consent_required"


@pytest.mark.parametrize("provider", AI_PROVIDERS)
@pytest.mark.parametrize("saved", ["absent", "old", "other", "no_acceptance", "no_training"])
def test_experimental_post_requires_saved_consent_for_provider(
    tmp_path: Path, provider: str, saved: str
) -> None:
    app = _app(tmp_path, profiles=None, ai_experimental=True)
    pc = _pc(app)
    db = _db(app)
    if saved != "absent":
        target = next(p for p in AI_PROVIDERS if p != provider) if saved == "other" else provider
        consent = _exp_consent(target)
        if saved == "old":
            db.turn_on_ai(provider, AI_CONSENT_VERSION)
        else:
            assert pc.put("/api/v1/ai/active", json=consent).status_code == 200
        with db.connect() as conn:
            if saved == "no_acceptance":
                conn.execute("UPDATE ai_settings SET consent_at = NULL")
            if saved == "no_training":
                conn.execute("UPDATE ai_settings SET training_checked_at = NULL")

    endpoint = f"/api/v1/ai/{provider}/test"
    result = pc.post(endpoint)
    assert result.status_code == 409
    assert _code(result) == "ai_consent_required"
    assert all(fake.calls == fake.checks == 0 for fake in app.state.fakes.values())

    assert pc.put("/api/v1/ai/active", json=_exp_consent(provider)).status_code == 200
    result = pc.post(endpoint)
    assert (result.status_code, result.json()["status"]) == (200, "connected")
    assert app.state.fakes[provider].calls == 1


def test_paired_phone_cannot_manage_experimental(tmp_path: Path) -> None:
    from tests.conftest import FakeASR, FakeDiarizer
    from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    token = secrets.token_hex(32)
    settings = _settings(
        tmp_path, access_token=token, ai_experimental=True, ai_remote_control=False
    )
    fakes = {p: FakeConnector(p) for p in AI_PROVIDERS}
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=None,
    )
    wav = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0).read_bytes()

    with TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc:
        assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
        phone = _phone(app, token)

        # Celular nao liga, nao verifica e nao testa no estado experimental.
        for method, path, body in (
            ("PUT", "/api/v1/ai/active", _exp_consent("claude")),
            ("POST", "/api/v1/ai/claude/check", None),
            ("POST", "/api/v1/ai/claude/test", None),
            ("POST", "/api/v1/ai/chatgpt/check", None),
            ("POST", "/api/v1/ai/chatgpt/test", None),
        ):
            denied = phone.request(method, path, json=body, headers=PC_HEADER)
            assert denied.status_code == 403, (method, path, denied.text)
            assert _code(denied) == "ai_pc_only"
        assert _db(app).get_ai_settings() == AISettings()
        assert all(f.calls == 0 and f.checks == 0 for f in fakes.values())

        # PC liga com 2026-12-exp; celular ve o estado e gera ata usando a escolha do PC.
        assert pc.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
        phone_state = phone.get("/api/v1/ai").json()
        assert phone_state["can_manage"] is False
        assert phone_state["active_provider"] == "claude"
        assert {p["availability"] for p in phone_state["providers"]} == {"experimental"}
        assert {p["consent_version"] for p in phone_state["providers"]} == {
            AI_EXPERIMENTAL_CONSENT_VERSION
        }

        uploaded = phone.post(
            "/api/v1/meetings",
            data={"source_type": "upload"},
            files={"audio": ("tom.wav", wav, "audio/wav")},
        )
        assert uploaded.status_code == 201, uploaded.text
        meeting_id = uploaded.json()["id"]
        for _ in range(500):
            st = phone.get(f"/api/v1/meetings/{meeting_id}/status").json()["status"]
            if st in ("completed", "failed"):
                break
            threading.Event().wait(0.02)
        detail = phone.get(f"/api/v1/meetings/{meeting_id}").json()
        assert detail["meeting"]["status"] == "completed"
        assert detail["minutes"]["provider"] == "claude"
        assert detail["minutes"]["provider_experimental"] is True
        assert fakes["claude"].calls == 1

        # Celular pode desligar.
        off = phone.delete("/api/v1/ai/active")
        assert off.status_code == 200
        assert off.json()["active_provider"] is None


def test_flag_off_after_use_keeps_data_and_goes_local(tmp_path: Path) -> None:
    from tests.conftest import FakeASR, FakeDiarizer
    from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

    wav = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0).read_bytes()
    data_dir = tmp_path / "shared-data"
    models_dir = str(tmp_path / "shared-models")

    # 1. Usa o teste experimental e grava estado, status e ata marcada.
    settings_on = Settings(
        _env_file=None, data_dir=data_dir, models_dir=models_dir, ai_experimental=True
    )
    fakes_on = {p: FakeConnector(p) for p in AI_PROVIDERS}
    app_on = create_app(
        settings_on,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes_on,  # type: ignore[arg-type]
        ai_profiles=None,
    )
    with TestClient(app_on, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc_on:
        assert pc_on.post("/api/v1/ai/claude/check").status_code == 200
        assert pc_on.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
        created = pc_on.post(
            "/api/v1/meetings",
            data={"source_type": "upload"},
            files={"audio": ("tom.wav", wav, "audio/wav")},
        )
        first_id = created.json()["id"]
        for _ in range(500):
            if pc_on.get(f"/api/v1/meetings/{first_id}/status").json()["status"] == "completed":
                break
            threading.Event().wait(0.02)
        first_minutes = pc_on.get(f"/api/v1/meetings/{first_id}").json()["minutes"]
        assert first_minutes["provider"] == "claude"
        assert first_minutes["provider_experimental"] is True

    saved_settings_before = app_on.state.db.get_ai_settings()
    saved_statuses_before = app_on.state.db.get_ai_provider_statuses()
    with app_on.state.db.connect() as conn:
        first_row_before = dict(
            conn.execute("SELECT * FROM minutes WHERE meeting_id = ?", (first_id,)).fetchone()
        )
    assert first_row_before["provider_experimental"] == 1

    # 2. Reinicia com a flag desligada sobre o mesmo banco.
    settings_off = Settings(
        _env_file=None, data_dir=data_dir, models_dir=models_dir, ai_experimental=False
    )
    fakes_off = {p: FakeConnector(p) for p in AI_PROVIDERS}
    app_off = create_app(
        settings_off,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes_off,  # type: ignore[arg-type]
        ai_profiles=None,
    )
    with TestClient(app_off, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc_off:
        state_off = pc_off.get("/api/v1/ai").json()
        assert state_off["active_provider"] is None
        assert {p["availability"] for p in state_off["providers"]} == {"not_evaluated"}
        assert _engine(pc_off) == ("local_extractive", False)

        created_off = pc_off.post(
            "/api/v1/meetings",
            data={"source_type": "upload"},
            files={"audio": ("tom.wav", wav, "audio/wav")},
        )
        second_id = created_off.json()["id"]
        for _ in range(500):
            if pc_off.get(f"/api/v1/meetings/{second_id}/status").json()["status"] == "completed":
                break
            threading.Event().wait(0.02)
        second = pc_off.get(f"/api/v1/meetings/{second_id}").json()
        assert second["meeting"]["status"] == "completed"
        assert second["minutes"] is None
        assert second["minutes_skip_reason"] == "ai_not_connected"
        assert second["minutes_requested_provider"] is None

        # A ata antiga continua abrindo com a marca experimental intacta.
        still_there = pc_off.get(f"/api/v1/meetings/{first_id}").json()["minutes"]
        assert still_there == first_minutes

    assert all(f.calls == 0 and f.checks == 0 for f in fakes_off.values())
    assert app_off.state.db.get_ai_settings() == saved_settings_before
    assert app_off.state.db.get_ai_provider_statuses() == saved_statuses_before
    with app_off.state.db.connect() as conn:
        first_row_after = dict(
            conn.execute("SELECT * FROM minutes WHERE meeting_id = ?", (first_id,)).fetchone()
        )
    assert first_row_after == first_row_before


def test_other_cli_version_makes_zero_model_calls(tmp_path: Path) -> None:
    from tests.conftest import FakeASR, FakeDiarizer
    from tests.fixtures.fake_ai_cli import FakeCli
    from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

    from cras_atas.services.ai.connector import CliConnector

    wav = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0).read_bytes()
    answer = {
        "summary": "O grupo combinou adiar a entrega.",
        "topics_and_decisions": [],
        "action_items": [],
    }
    claude_ok = json.dumps(
        {"type": "result", "subtype": "success", "is_error": False, "structured_output": answer}
    )
    codex_ok = [
        json.dumps({"type": "thread.started", "thread_id": "t-1"}),
        json.dumps({"type": "turn.started"}),
        json.dumps(
            {
                "type": "item.completed",
                "item": {"id": "i1", "type": "agent_message", "text": json.dumps(answer)},
            }
        ),
        json.dumps({"type": "turn.completed", "usage": {}}),
    ]
    exact_versions = {"claude": "2.1.332 (Claude Code)\n", "chatgpt": "codex-cli 0.180.0\n"}
    blocked_versions = {
        "claude": [
            {"stdout": "2.1.300 (Claude Code)\n"},  # dentro da faixa do codigo, fora da exata
            {"stdout": "2.1.331 (Claude Code)\n"},
            {"stdout": "2.1.333 (Claude Code)\n"},
            {"stdout": "2.1.332-beta.1\n"},
            {"stdout": "2.1.332.1\n"},
            {"stdout": ""},
            {"stdout": "2.1.332\n", "exit": 1},
        ],
        "chatgpt": [
            {"stdout": "codex-cli 0.180.1\n"},
            {"stdout": "codex-cli 0.180.0-beta.1\n"},
            {"stdout": "codex-cli 0.180.0.1\n"},
            {"stdout": "sem numero\n"},
            {"stdout": "0.180.0\n", "exit": 1},
        ],
    }

    for provider in AI_PROVIDERS:
        base = tmp_path / provider
        status_spec = (
            {"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})}
            if provider == "claude"
            else {"stderr": "Logged in using ChatGPT\n"}
        )
        call_spec: dict[str, object] = (
            {"stdout": claude_ok} if provider == "claude" else {"lines": codex_ok}
        )
        fake = FakeCli(
            base / "cli",
            version={"stdout": exact_versions[provider]},
            status=status_spec,
            call=call_spec,
        )
        connector = CliConnector(
            provider, command_prefix=fake.prefix(), work_parent=base / "work"
        )
        settings = Settings(
            _env_file=None,
            data_dir=base / "data",
            models_dir=str(base / "models"),
            ai_experimental=True,
        )
        app = create_app(
            settings,
            asr=FakeASR(),
            diarizer=FakeDiarizer(),
            configure_logging=False,
            frontend_dir=None,
            ai_connectors={provider: connector},
            ai_profiles=None,
        )
        with TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc:
            assert pc.put("/api/v1/ai/active", json=_exp_consent(provider)).status_code == 200

            # 1a geracao com versao exata: funciona e marca experimental.
            first_id = pc.post(
                "/api/v1/meetings",
                data={"source_type": "upload"},
                files={"audio": ("tom.wav", wav, "audio/wav")},
            ).json()["id"]
            for _ in range(500):
                if pc.get(f"/api/v1/meetings/{first_id}/status").json()["status"] == "completed":
                    break
                threading.Event().wait(0.02)
            first_min = pc.get(f"/api/v1/meetings/{first_id}").json()["minutes"]
            assert first_min["provider"] == provider
            assert first_min["provider_experimental"] is True
            calls_with_exact = [r for r in fake.records() if r["kind"] == "call"]
            assert len(calls_with_exact) == 1

            # Edita a 1a ata para provar que regenerar com versao trocada a mantem.
            edited = pc.patch(
                f"/api/v1/meetings/{first_id}/minutes",
                json={"summary": "Edicao manual protegida."},
            )
            assert edited.status_code == 200

            # CLI atualizado/trocado depois de habilitar: zero chamadas novas ao modelo.
            for idx, bad_version in enumerate(blocked_versions[provider]):
                fake.set(version=bad_version, status=status_spec, call=call_spec)
                checked = pc.post(f"/api/v1/ai/{provider}/check")
                assert checked.status_code == 200
                assert checked.json()["status"] == "cli_unsupported"

                if idx == 0:
                    tested = pc.post(f"/api/v1/ai/{provider}/test")
                    assert tested.status_code == 200
                    assert tested.json()["status"] == "cli_unsupported"

                regen = pc.post(
                    f"/api/v1/meetings/{first_id}/minutes/regenerate", json={"force": True}
                )
                assert regen.status_code == 200
                assert regen.json()["outcome"] == "kept"
                assert regen.json()["ai_error"] == "cli_unsupported"
                assert regen.json()["minutes"]["summary"] == "Edicao manual protegida."
                assert regen.json()["minutes"]["provider_experimental"] is True

                second_id = pc.post(
                    "/api/v1/meetings",
                    data={"source_type": "upload"},
                    files={"audio": ("tom.wav", wav, "audio/wav")},
                ).json()["id"]
                for _ in range(500):
                    if (
                        pc.get(f"/api/v1/meetings/{second_id}/status").json()["status"]
                        == "completed"
                    ):
                        break
                    threading.Event().wait(0.02)
                second = pc.get(f"/api/v1/meetings/{second_id}").json()
                assert second["minutes"] is None
                assert second["minutes_requested_provider"] == provider
                assert second["minutes_skip_reason"] == "cli_unsupported"

                assert len([r for r in fake.records() if r["kind"] == "call"]) == 1


# --- D11 (fatia R1): controle pelo celular pareado, CA-ATA-20 a CA-ATA-26 ------------------------

REMOTE_BASE = "https://pc.invalid"
PHONE_ORIGIN = {**PC_HEADER, "Origin": REMOTE_BASE, "Sec-Fetch-Site": "same-origin"}


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _paired(
    app: FastAPI, token: str, *, base_url: str = REMOTE_BASE, headers: Any = None
) -> TestClient:
    """Celular com sessao pareada; `headers` substitui os cabecalhos normais do navegador."""
    client = TestClient(app, base_url=base_url, client=REMOTE)
    if token:
        assert client.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    client.headers.update(PHONE_ORIGIN if headers is None else headers)
    return client


def _remote_app(tmp_path: Path, **kwargs: Any) -> tuple[FastAPI, str]:
    token = kwargs.pop("access_token", secrets.token_hex(32))
    return _app(tmp_path, access_token=token, **kwargs), token


def _assert_untouched(app: FastAPI) -> None:
    assert _db(app).get_ai_settings() == AISettings()
    assert _db(app).get_ai_provider_statuses() == {}
    assert all(f.calls == 0 and f.checks == 0 for f in app.state.fakes.values())


@pytest.mark.parametrize(
    "flag",
    [{"ai_remote_control": False}, {"ai_remote_control": "talvez"}],
    ids=["false", "invalido"],
)
def test_remote_control_closed_when_disabled(tmp_path: Path, flag: dict[str, Any]) -> None:
    token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=token, **flag)
    phone = _paired(app, token)
    for method, path, body in MANAGE_ACTIONS:
        response = phone.request(method, path, json=body)
        assert (response.status_code, _code(response)) == (403, "ai_pc_only"), path
    state = phone.get("/api/v1/ai").json()
    assert state["can_manage"] is False
    assert state["manage_blocked_reason"] == "remote_disabled"
    _assert_untouched(app)


@pytest.mark.parametrize("provider", AI_PROVIDERS)
def test_paired_https_phone_manages_like_pc(tmp_path: Path, provider: str) -> None:
    app, token = _remote_app(tmp_path)
    phone = _paired(app, token)

    state = phone.get("/api/v1/ai").json()
    assert (state["can_manage"], state["manage_blocked_reason"]) == (True, None)
    assert (state["consent_at"], state["consent_origin"]) == (None, None)

    checked = phone.post(f"/api/v1/ai/{provider}/check")
    assert (checked.status_code, checked.json()["status"]) == (200, "connected")
    turned_on = phone.put("/api/v1/ai/active", json=_consent(provider))
    assert turned_on.status_code == 200, turned_on.text
    body = turned_on.json()
    assert set(body) == STATE_KEYS
    assert body["active_provider"] == provider
    assert body["consent_origin"] == "paired"
    assert body["consent_at"] == _db(app).get_ai_settings().consent_at
    assert _db(app).get_ai_settings().consent_origin == "paired"
    tested = phone.post(f"/api/v1/ai/{provider}/test")
    assert (tested.status_code, tested.json()["status"]) == (200, "connected")

    off = phone.delete("/api/v1/ai/active")
    assert off.status_code == 200
    assert off.json()["active_provider"] is None
    assert (off.json()["consent_at"], off.json()["consent_origin"]) == (None, None)


def test_consent_origin_shows_pc_and_old_rows(tmp_path: Path) -> None:
    app, token = _remote_app(tmp_path)
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    body = pc.put("/api/v1/ai/active", json=_consent("claude")).json()
    assert (body["consent_origin"], body["manage_blocked_reason"]) == ("pc", None)
    with _db(app).connect() as conn:
        conn.execute("UPDATE ai_settings SET consent_origin = NULL")
    assert _paired(app, token).get("/api/v1/ai").json()["consent_origin"] == "pc"


def test_state_read_failure_hides_consent_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(tmp_path)
    pc = _pc(app)
    assert pc.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200

    def broken() -> None:
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(_db(app), "get_ai_settings", broken)
    state = pc.get("/api/v1/ai").json()
    assert (state["consent_at"], state["consent_origin"]) == (None, None)


# nome, ajustes, base, cabecalhos a mais (None remove), motivo no GET
REFUSALS: list[tuple[str, dict[str, Any], str, dict[str, str | None], str | None]] = [
    ("desativado", {"ai_remote_control": False}, REMOTE_BASE, {}, "remote_disabled"),
    ("sem_token", {"access_token": ""}, REMOTE_BASE, {}, "pairing_required"),
    ("funnel", {}, REMOTE_BASE, {"Tailscale-Funnel-Request": "?1"}, "public_access"),
    (
        "http_com_proto_forjado",
        {},
        "http://pc.invalid",
        {"X-Forwarded-Proto": "https"},
        "https_required",
    ),
    ("origem_outra", {}, REMOTE_BASE, {"Origin": "https://outro.invalid"}, "cross_origin"),
    (
        "origem_do_cors",
        {"cors_origins": "https://app.invalid"},
        REMOTE_BASE,
        {"Origin": "https://app.invalid"},
        "cross_origin",
    ),
    ("origem_null", {}, REMOTE_BASE, {"Origin": "null"}, "cross_origin"),
    ("origem_http", {}, REMOTE_BASE, {"Origin": "http://pc.invalid"}, "cross_origin"),
    ("origem_ausente", {}, REMOTE_BASE, {"Origin": None}, None),
    ("cross_site", {}, REMOTE_BASE, {"Sec-Fetch-Site": "cross-site"}, "cross_origin"),
    ("same_site", {}, REMOTE_BASE, {"Sec-Fetch-Site": "same-site"}, "cross_origin"),
    ("sem_cabecalho", {}, REMOTE_BASE, {"X-Cras-Local": None}, None),
]


@pytest.mark.parametrize(
    ("kwargs", "base_url", "extra", "reason"),
    [case[1:] for case in REFUSALS],
    ids=[case[0] for case in REFUSALS],
)
def test_remote_control_refuses_each_missing_condition(
    tmp_path: Path,
    kwargs: dict[str, Any],
    base_url: str,
    extra: dict[str, str | None],
    reason: str | None,
) -> None:
    app, token = _remote_app(tmp_path, **kwargs)
    merged = {**PHONE_ORIGIN, **extra}
    headers = {key: value for key, value in merged.items() if value is not None}
    phone = _paired(app, token, base_url=base_url, headers=headers)

    for method, path, body in MANAGE_ACTIONS:
        response = phone.request(method, path, json=body)
        assert (response.status_code, _code(response)) == (403, "ai_pc_only"), path
    state = phone.get("/api/v1/ai").json()
    assert state["manage_blocked_reason"] == reason
    assert state["can_manage"] is (reason is None)
    _assert_untouched(app)


def test_remote_control_needs_session(tmp_path: Path) -> None:
    app, _token = _remote_app(tmp_path)
    phone = _paired(app, "")
    for method, path, body in [("GET", "/api/v1/ai", None), *MANAGE_ACTIONS]:
        response = phone.request(method, path, json=body)
        assert (response.status_code, _code(response)) == (401, "unauthorized"), path
    _assert_untouched(app)


def test_forged_forwarded_proto_from_lan_is_ignored(tmp_path: Path) -> None:
    app, token = _remote_app(tmp_path)
    proxied = ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1,::1")
    forged = {**PHONE_ORIGIN, "X-Forwarded-Proto": "https"}
    lan = _paired(proxied, token, base_url="http://pc.invalid", headers=forged)  # type: ignore[arg-type]
    for method, path, body in MANAGE_ACTIONS:
        assert lan.request(method, path, json=body).status_code == 403, path
    assert lan.get("/api/v1/ai").json()["manage_blocked_reason"] == "https_required"
    _assert_untouched(app)

    # Controle positivo: o mesmo pedido vindo do proxy local vale.
    serve = TestClient(proxied, base_url="http://pc.invalid", client=LOOPBACK)
    via_serve = {**forged, "X-Forwarded-For": "203.0.113.10", TOKEN_HEADER_NAME: token}
    assert serve.post("/api/v1/ai/claude/check", headers=via_serve).status_code == 200


def test_remote_consent_is_per_provider(tmp_path: Path) -> None:
    app, token = _remote_app(tmp_path, profiles=None, ai_experimental=True)
    phone = _paired(app, token)
    refused_bodies = [
        {"provider": "claude"},
        {**_exp_consent("claude"), "training_setting_checked": False},
        _consent("claude"),  # versao do outro estado
    ]
    for body in refused_bodies:
        response = phone.put("/api/v1/ai/active", json=body)
        assert (response.status_code, _code(response)) == (409, "ai_consent_required")
    assert _db(app).get_ai_settings() == AISettings()

    assert phone.put("/api/v1/ai/active", json=_exp_consent("claude")).status_code == 200
    other = phone.post("/api/v1/ai/chatgpt/test")
    assert (other.status_code, _code(other)) == (409, "ai_consent_required")
    assert app.state.fakes["chatgpt"].calls == 0


def test_remote_actions_are_rate_limited(tmp_path: Path) -> None:
    app, token = _remote_app(tmp_path)
    clock = _Clock()
    runtime: AiRuntime = app.state.ai_runtime
    runtime.remote_limiter = RemoteActionLimiter(clock=clock)
    first, second = _paired(app, token), _paired(app, token)
    fake: FakeConnector = app.state.fakes["claude"]
    url = "/api/v1/ai/claude/check"

    for index in range(10):  # somam os aparelhos
        assert (first if index % 2 else second).post(url).status_code == 200
    for method, path, body in MANAGE_ACTIONS:
        limited = first.request(method, path, json=body)
        assert (limited.status_code, _code(limited)) == (429, "rate_limited"), path
        assert limited.headers["Retry-After"] == "60"
    assert fake.checks == 10
    assert fake.calls == 0
    assert _db(app).get_ai_settings() == AISettings()
    # Ordem: 403 antes do 429, 429 antes do 400.
    assert _code(first.post(url, headers={"X-Cras-Local": "0"})) == "ai_pc_only"
    assert first.post("/api/v1/ai/gemini/check").status_code == 429

    assert first.delete("/api/v1/ai/active").status_code == 200
    assert first.get("/api/v1/ai").json()["can_manage"] is True
    pc = _pc(app)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    for _ in range(12):
        assert pc.post(url).status_code == 200

    clock.now += 30
    assert first.post(url).headers["Retry-After"] == "30"
    clock.now += 30
    for _ in range(10):  # as recusas nao entraram na janela
        assert first.post(url).status_code == 200
    assert first.post(url).status_code == 429


def test_remote_turn_off_token_change_and_flag_off(tmp_path: Path) -> None:
    from tests.unit.test_ai_minutes_flow import _seed_completed

    app, token = _remote_app(tmp_path)
    runtime: AiRuntime = app.state.ai_runtime
    fake: FakeConnector = app.state.fakes["claude"]
    phone = _paired(app, token)
    assert phone.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200

    fake.block = True
    result: list[Any] = []
    running = threading.Thread(
        target=lambda: result.append(runtime.test("claude")), daemon=True
    )
    running.start()
    try:
        assert fake.started.wait(5)
        assert phone.delete("/api/v1/ai/active").status_code == 200
        running.join(5)
    finally:
        fake.release.set()
    assert not running.is_alive()
    assert result[0].status == AIStatus.TURNED_OFF
    fake.block = False
    assert phone.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
    saved = _db(app).get_ai_settings()

    # Token novo: o cookie antigo nao vale em nenhuma rota de IA.
    rotated, _new = _remote_app(tmp_path)
    old = TestClient(rotated, base_url=REMOTE_BASE, client=REMOTE, headers=PHONE_ORIGIN)
    old.cookies = phone.cookies
    for method, path, body in [
        ("GET", "/api/v1/ai", None),
        ("DELETE", "/api/v1/ai/active", None),
        *MANAGE_ACTIONS,
    ]:
        assert old.request(method, path, json=body).status_code == 401, path
    assert _db(rotated).get_ai_settings() == saved

    # Flag desligada: ve, gera e desliga; nada apagado.
    closed, token_closed = _remote_app(tmp_path, ai_remote_control=False)
    meeting_id = _seed_completed(closed, closed.state.settings)
    phone_closed = _paired(closed, token_closed)
    state = phone_closed.get("/api/v1/ai").json()
    assert (state["active_provider"], state["can_manage"]) == ("claude", False)
    assert state["consent_origin"] == "paired"
    regenerated = phone_closed.post(f"/api/v1/meetings/{meeting_id}/minutes/regenerate")
    assert regenerated.status_code == 200, regenerated.text
    assert closed.state.fakes["claude"].calls == 1
    assert phone_closed.delete("/api/v1/ai/active").status_code == 200
    assert _db(closed).get_meeting_detail(meeting_id) is not None


def test_concurrent_turn_off_logs_one_event_for_one_transition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = _app(tmp_path)
    clients = [_pc(app), _pc(app)]
    assert clients[0].put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
    db = app.state.ai_runtime._db
    epoch = db.get_ai_settings().epoch
    read = db.get_ai_settings
    together = threading.Barrier(2)

    def read_together() -> AISettings:
        row = read()  # os dois pedidos veem o mesmo estado antes de seguir
        with contextlib.suppress(threading.BrokenBarrierError):
            together.wait(timeout=5)
        return row

    monkeypatch.setattr(db, "get_ai_settings", read_together)
    records: list[logging.LogRecord] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    target = logging.getLogger("cras_atas.ai")
    handler, previous = Capture(), target.level
    target.addHandler(handler)
    target.setLevel(logging.DEBUG)
    codes: list[int] = []
    threads = [
        threading.Thread(
            target=lambda c=client: codes.append(c.delete("/api/v1/ai/active").status_code)
        )
        for client in clients
    ]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
    finally:
        target.removeHandler(handler)
        target.setLevel(previous)

    assert codes == [200, 200]
    assert read().epoch == epoch + 1
    events = [getattr(r, FIELDS_ATTR) for r in records if r.getMessage() == "ai_disabled"]
    assert events == [{"provider": "claude", "origin": "pc"}]


def test_remote_events_log_origin_without_secrets(tmp_path: Path) -> None:
    app, token = _remote_app(tmp_path)
    records: list[logging.LogRecord] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    target = logging.getLogger("cras_atas.ai")
    handler, previous = Capture(), target.level
    target.addHandler(handler)
    target.setLevel(logging.DEBUG)
    try:
        phone = _paired(app, token)
        pc = _pc(app)
        assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
        assert phone.post("/api/v1/ai/claude/check").status_code == 200
        assert phone.put("/api/v1/ai/active", json=_consent("claude")).status_code == 200
        assert phone.delete("/api/v1/ai/active").status_code == 200
        assert phone.delete("/api/v1/ai/active").status_code == 200  # nada a desligar
        assert pc.put("/api/v1/ai/active", json=_consent("chatgpt")).status_code == 200
        assert pc.delete("/api/v1/ai/active").status_code == 200
    finally:
        target.removeHandler(handler)
        target.setLevel(previous)

    events = [
        (r.getMessage(), getattr(r, FIELDS_ATTR))
        for r in records
        if r.getMessage() in {"ai_check_finished", "ai_enabled", "ai_disabled"}
    ]
    assert events == [
        ("ai_check_finished", {"provider": "claude", "status": "connected", "origin": "paired"}),
        ("ai_enabled", {"provider": "claude", "origin": "paired"}),
        ("ai_disabled", {"provider": "claude", "origin": "paired"}),
        ("ai_enabled", {"provider": "chatgpt", "origin": "pc"}),
        ("ai_disabled", {"provider": "chatgpt", "origin": "pc"}),
    ]
    formatted = "\n".join(JsonFormatter().format(r) for r in records)
    assert '"origin": "paired"' in formatted or '"origin":"paired"' in formatted
    cookies = list(phone.cookies.values())
    assert cookies
    for bait in (token, *cookies, REMOTE[0], "pc.invalid", "https://"):
        assert bait not in formatted
