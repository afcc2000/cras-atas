"""Rotas da ata com IA: so PC, ordem das respostas, aceite e estado (plano 4.6, B1).

Somente conectores falsos em memoria: nenhum CLI, processo, rede ou login de verdade.
Iscas (e-mail, caminho, chave) sao montadas em tempo de execucao com dominio `.invalid`.
"""

from __future__ import annotations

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

from cras_atas.auth import TOKEN_HEADER_NAME
from cras_atas.config import Settings
from cras_atas.db import AISettings, Database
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
from cras_atas.services.ai.runtime import AiRuntime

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
PROVIDER_KEYS = {"id", "availability", "status", "checked_at"}
STATE_KEYS = {"active_provider", "managed_by_env", "can_manage", "consent_version", "providers"}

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
    app = _app(tmp_path, access_token=token)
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
    assert _engine(pc) == ("openai_compatible", False)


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

    managed = _app(tmp_path / "env", minutes_provider="openai_compatible")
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
