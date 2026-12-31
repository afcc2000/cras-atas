"""Q2: ciclo completo da ata com IA, com dublês, iscas e rede bloqueada.

Os únicos processos externos são o `FakeCli` (``tests/fixtures/fake_ai_cli.py``) via
``CliConnector(command_prefix=...)``; nenhum Claude, Codex, modelo, voz ou serviço real é
chamado. ASR, diarização e áudio são sintéticos. Os testes exercitam a API HTTP real
(``create_app`` + ``TestClient``), o worker, o banco SQLite e o log da aplicação.
"""

from __future__ import annotations

import json
import socket
import time
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer
from tests.fixtures.fake_ai_cli import FakeCli, ProcessWatch
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

from cras_atas.config import Settings
from cras_atas.main import create_app
from cras_atas.schemas import AIStatus
from cras_atas.services.ai.connector import CliConnector
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_PROVIDERS,
    NOT_EVALUATED,
    READY,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
)

API = "/api/v1/meetings"
AI = "/api/v1/ai"
PC_HEADERS = {"X-Cras-Local": "1"}
BASE_URL = "http://127.0.0.1:8420"
LOOPBACK = ("127.0.0.1", 50000)

READY_PROFILES: dict[str, ProviderProfile] = {
    "claude": ProviderProfile(READY, (2, 1, 259), (2, 2, 0), None),
    "chatgpt": ProviderProfile(READY, (0, 1, 0), None, None),
}
NOT_READY_PROFILES: dict[str, ProviderProfile] = {
    "claude": ProviderProfile(NOT_EVALUATED, None, None, None),
    "chatgpt": ProviderProfile(NOT_EVALUATED, None, None, None),
}
AI_SUMMARY = "O grupo combinou adiar a entrega."
AI_ANSWER = {
    "summary": AI_SUMMARY,
    "topics_and_decisions": [],
    "action_items": [],
}
TEST_ANSWER = {
    "summary": "A equipe testou a conexão do aplicativo.",
    "topics_and_decisions": [],
    "action_items": [],
}
EDITED_TEXT = "Texto editado à mão: ação de Falante 1 até sexta. ✓"
INVENTED = "O grupo decidiu comprar 777 cadeiras novas."
CONNECTOR_ERRORS = tuple(
    code
    for code in AIStatus
    if code not in (AIStatus.UNKNOWN, AIStatus.CONNECTED, AIStatus.TURNED_OFF)
)
PROVIDER_KEYS = {"id", "availability", "status", "checked_at", "consent_version", "can_login"}
PROVIDER_KEYS |= {"model", "model_options", "model_managed_by_env", "model_unavailable"}


# --- Dublês -----------------------------------------------------------------------------------


class ScriptedConnector:
    """Dublê em memória para a matriz de erros e o caminho editado."""

    def __init__(self, provider: str, *, answer: object = AI_ANSWER) -> None:
        self.provider = provider
        self.answer = answer
        self.error: BaseException | None = None
        self.calls = 0
        self.checks = 0

    def check(self) -> AIStatus:
        self.checks += 1
        return AIStatus.CONNECTED

    def complete(
        self,
        prompt: MinutesPrompt,
        *,
        deadline: float,
        cancelled: Any,
    ) -> str:
        del prompt, deadline, cancelled
        self.calls += 1
        if self.error is not None:
            raise self.error
        if isinstance(self.answer, str):
            return self.answer
        return json.dumps(self.answer, ensure_ascii=False)


def _claude_result(answer: object = AI_ANSWER, **fields: object) -> str:
    payload: dict[str, object] = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "structured_output": answer,
    }
    payload.update(fields)
    return json.dumps(payload)


def _codex_lines(answer: object = AI_ANSWER) -> list[str]:
    return [
        json.dumps({"type": "thread.started", "thread_id": "t-ficticio"}),
        json.dumps({"type": "turn.started"}),
        json.dumps({
            "type": "item.completed",
            "item": {
                "id": "i1",
                "type": "agent_message",
                "text": json.dumps(answer, ensure_ascii=False),
            },
        }),
        json.dumps({"type": "turn.completed", "usage": {}}),
    ]


def _fake_cli(
    tmp_path: Path,
    provider: str,
    *,
    answer: object = AI_ANSWER,
    status: dict[str, object] | None = None,
    call: dict[str, object] | None = None,
) -> FakeCli:
    if provider == "claude":
        version: dict[str, object] = {"stdout": "2.1.300 (Claude Code)\n"}
        default_status: dict[str, object] = {
            "stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})
        }
        default_call: dict[str, object] = {"stdout": _claude_result(answer)}
    else:
        version = {"stdout": "codex-cli 0.200.0\n"}
        default_status = {"stderr": "Logged in using ChatGPT\n"}
        default_call = {"lines": _codex_lines(answer)}
    folder = tmp_path / f"fake-{provider}-{uuid.uuid4().hex[:8]}"
    return FakeCli(
        folder,
        version=version,
        status=default_status if status is None else status,
        call=default_call if call is None else call,
    )


def _connector(
    tmp_path: Path,
    provider: str,
    fake: FakeCli,
    *,
    profile: ProviderProfile | None = None,
    work_parent: Path | None = None,
) -> CliConnector:
    return CliConnector(
        provider,
        command_prefix=fake.prefix(),
        profile=profile or READY_PROFILES[provider],
        work_parent=work_parent or tmp_path / "ai-work",
    )


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
    )


@contextmanager
def _app(
    settings: Settings,
    *,
    connectors: Mapping[str, Any] | None = None,
    profiles: Mapping[str, ProviderProfile] | None = None,
    configure_logging: bool = False,
    frontend_dir: Path | None = None,
) -> Iterator[tuple[TestClient, FastAPI]]:
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=configure_logging,
        frontend_dir=frontend_dir,
        ai_connectors=connectors,
        ai_profiles=profiles,
    )
    with TestClient(app, base_url=BASE_URL, client=LOOPBACK) as client:
        yield client, app


def _wav_bytes(tmp_path: Path) -> bytes:
    path = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0)
    return path.read_bytes()


def _upload(client: TestClient, wav: bytes) -> str:
    response = client.post(
        API,
        data={"source_type": "upload"},
        files={"audio": ("ficticio.wav", wav, "audio/wav")},
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _wait_terminal(client: TestClient, meeting_id: str, timeout: float = 25.0) -> str:
    deadline = time.monotonic() + timeout
    status = ""
    while time.monotonic() < deadline:
        status = client.get(f"{API}/{meeting_id}/status").json()["status"]
        if status in ("completed", "failed"):
            return status
        time.sleep(0.02)
    pytest.fail(f"status final não alcançado: {status}")


def _turn_on(client: TestClient, provider: str) -> None:
    response = client.put(
        f"{AI}/active",
        json={
            "provider": provider,
            "consent_version": AI_CONSENT_VERSION,
            "consent_accepted": True,
            "training_setting_checked": True,
        },
        headers=PC_HEADERS,
    )
    assert response.status_code == 200, response.text
    assert response.json()["active_provider"] == provider


def _call_records(fake: FakeCli) -> list[dict[str, object]]:
    return [entry for entry in fake.records() if entry["kind"] == "call"]


def _db_files(settings: Settings) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for path in (
        settings.db_path,
        settings.db_path.with_name(settings.db_path.name + "-wal"),
        settings.db_path.with_name(settings.db_path.name + "-shm"),
    ):
        if path.is_file():
            files[path.name] = path.read_bytes()
    return files


def _raw_minutes(settings: Settings, meeting_id: str) -> bytes | None:
    import sqlite3

    with sqlite3.connect(settings.db_path) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM minutes WHERE meeting_id = ?", (meeting_id,)
        ).fetchone()
    if row is None:
        return None
    return json.dumps(dict(row), ensure_ascii=False, sort_keys=True).encode("utf-8")


def _is_loopback(host: object) -> bool:
    return str(host) in {"127.0.0.1", "::1", "localhost"}


def _block_network(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Bloqueia rede externa; deixa passar só loopback (o portal do TestClient).

    Cobre ``socket.connect``/``connect_ex``/``create_connection`` e ``getaddrinfo``.
    Limite conhecido no Windows: o ``ProactorEventLoop`` conecta por ``ConnectEx`` sem
    passar por ``connect``/``connect_ex``, e UDP por ``sendto`` também fica fora desta
    trava. Os caminhos exercitados aqui são síncronos ou via CLI (subprocesso), então
    não abrem essas rotas.
    """
    attempts: list[object] = []
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_create = socket.create_connection
    original_getaddrinfo = socket.getaddrinfo

    def connect(sock: socket.socket, address: object) -> Any:
        if isinstance(address, tuple) and _is_loopback(address[0]):
            return original_connect(sock, address)
        attempts.append(address)
        raise OSError("rede bloqueada no teste: nenhuma chamada externa é permitida")

    def connect_ex(sock: socket.socket, address: object) -> int:
        if isinstance(address, tuple) and _is_loopback(address[0]):
            return original_connect_ex(sock, address)
        attempts.append(address)
        raise OSError("rede bloqueada no teste: nenhuma chamada externa é permitida")

    def create_connection(address: tuple[str, int], *args: object, **kwargs: object) -> Any:
        if _is_loopback(address[0]):
            return original_create(address, *args, **kwargs)
        attempts.append(address)
        raise OSError("rede bloqueada no teste: nenhuma chamada externa é permitida")

    def getaddrinfo(host: object, *args: object, **kwargs: object) -> Any:
        if host is None or _is_loopback(host):
            return original_getaddrinfo(host, *args, **kwargs)
        attempts.append(host)
        raise OSError("rede bloqueada no teste: nenhuma chamada externa é permitida")

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "create_connection", create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    return attempts


@pytest.fixture(autouse=True)
def network_attempts(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[object]]:
    """Rede externa bloqueada em todos os testes da Q2; loopback do TestClient passa."""
    attempts = _block_network(monkeypatch)
    yield attempts
    assert attempts == [], f"tentativa de rede externa: {attempts}"


# --- CA-ATA-01: instalação padrão, rede bloqueada, 0 chamadas --------------------------------


def test_default_install_works_with_network_blocked(
    tmp_path: Path, network_attempts: list[object]
) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    fakes = {provider: _fake_cli(tmp_path, provider) for provider in AI_PROVIDERS}
    connectors = {
        provider: _connector(tmp_path, provider, fakes[provider], profile=READY_PROFILES[provider])
        for provider in AI_PROVIDERS
    }
    # Sem ai_profiles: valem os perfis de fábrica (not_evaluated) e o banco nasce vazio.
    with _app(settings, connectors=connectors, profiles=None) as (client, _app_instance):
        state = client.get(AI).json()
        assert state["active_provider"] is None
        assert state["managed_by_env"] is False
        assert {item["availability"] for item in state["providers"]} == {"not_evaluated"}
        assert {item["status"] for item in state["providers"]} == {"unknown"}

        meeting_id = _upload(client, wav)
        assert _wait_terminal(client, meeting_id) == "completed"
        detail = client.get(f"{API}/{meeting_id}").json()
        # D14: sem IA nao ha ata; a transcricao abre e exporta.
        assert detail["minutes"] is None
        assert detail["minutes_skip_reason"] == "ai_not_connected"
        assert detail["minutes_requested_provider"] is None
        assert detail["segments"]

        exported = client.get(f"{API}/{meeting_id}/export?format=json")
        assert exported.status_code == 200
        assert exported.json()["minutes"] is None
        assert exported.json()["segments"]

    assert network_attempts == []
    assert all(fake.records() == [] for fake in fakes.values())


# --- CA-ATA-02: estado legível dos dois provedores -------------------------------------------


def test_status_flow_for_both_providers(tmp_path: Path) -> None:
    for provider in AI_PROVIDERS:
        base = tmp_path / provider
        settings = _settings(base)
        fake = _fake_cli(base, provider, answer=TEST_ANSWER)
        connector = _connector(base, provider, fake)
        with _app(settings, connectors={provider: connector}, profiles=READY_PROFILES) as (
            client,
            _app_instance,
        ):
            before = client.get(AI)
            assert before.status_code == 200
            state = before.json()
            assert set(state) == {
                "active_provider",
                "managed_by_env",
                "can_manage",
                "consent_version",
                "providers",
                "manage_blocked_reason",
                "consent_at",
                "consent_origin",
            }
            assert state["active_provider"] is None
            entry = next(item for item in state["providers"] if item["id"] == provider)
            assert set(entry) == PROVIDER_KEYS
            assert entry == {
                "id": provider,
                "availability": "ready",
                "status": "unknown",
                "checked_at": None,
                "consent_version": "2026-12",
                "can_login": provider == "chatgpt",
                "model": None,
                "model_options": [],
                "model_managed_by_env": False,
                "model_unavailable": None,
            }

            checked = client.post(f"{AI}/{provider}/check", headers=PC_HEADERS)
            assert checked.status_code == 200, checked.text
            assert set(checked.json()) == PROVIDER_KEYS
            assert checked.json()["id"] == provider
            assert checked.json()["availability"] == "ready"
            assert checked.json()["status"] == "connected"
            assert checked.json()["checked_at"]
            for raw in ("2.1.300", "codex-cli", "loggedIn", "authMethod", "ChatGPT"):
                assert raw not in checked.text
            assert [entry["kind"] for entry in fake.records()] == ["version", "status"]

            tested = client.post(f"{AI}/{provider}/test", headers=PC_HEADERS)
            assert tested.status_code == 200, tested.text
            assert set(tested.json()) == PROVIDER_KEYS
            assert tested.json()["id"] == provider
            assert tested.json()["status"] == "connected"
            assert tested.json()["checked_at"]
            assert len(_call_records(fake)) == 1
            for raw in ("2.1.300", "codex-cli", "loggedIn", "authMethod", "Isca"):
                assert raw not in tested.text

            after = client.get(AI).json()
            entry = next(item for item in after["providers"] if item["id"] == provider)
            assert entry["status"] == "connected"
            assert entry["checked_at"] is not None
            assert after["active_provider"] is None


# --- CA-ATA-03: desligar impede novas chamadas -----------------------------------------------


def test_turn_off_then_generate_is_local(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    fake = _fake_cli(tmp_path, "claude")
    connector = _connector(tmp_path, "claude", fake)
    with _app(settings, connectors={"claude": connector}, profiles=READY_PROFILES) as (
        client,
        _app_instance,
    ):
        _turn_on(client, "claude")
        first = _upload(client, wav)
        assert _wait_terminal(client, first) == "completed"
        detail = client.get(f"{API}/{first}").json()
        assert detail["minutes"]["provider"] == "claude"
        assert len(_call_records(fake)) == 1

        turned_off = client.delete(f"{AI}/active", headers=PC_HEADERS)
        assert turned_off.status_code == 200, turned_off.text
        assert turned_off.json()["active_provider"] is None

        second = _upload(client, wav)
        assert _wait_terminal(client, second) == "completed"
        without = client.get(f"{API}/{second}").json()
        assert without["minutes"] is None
        assert without["minutes_skip_reason"] == "ai_not_connected"
        assert without["minutes_requested_provider"] is None
        assert len(_call_records(fake)) == 1

        regenerated = client.post(f"{API}/{first}/minutes/regenerate", json={})
        assert regenerated.status_code == 409, regenerated.text
        assert regenerated.json()["error"]["code"] == "ai_not_connected"
        assert client.get(f"{API}/{first}").json()["minutes"] == detail["minutes"]
        assert len(_call_records(fake)) == 1


# --- CA-ATA-04: sem aceite, sem treino ou versão antiga nada é gravado -----------------------


def test_refused_consent_writes_nothing(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    fakes = {provider: _fake_cli(tmp_path, provider) for provider in AI_PROVIDERS}
    connectors = {
        provider: _connector(tmp_path, provider, fakes[provider]) for provider in AI_PROVIDERS
    }
    with _app(settings, connectors=connectors, profiles=READY_PROFILES) as (client, app):
        before = _db_files(settings)
        settings_before = app.state.db.get_ai_settings()
        valid = {
            "consent_version": AI_CONSENT_VERSION,
            "consent_accepted": True,
            "training_setting_checked": True,
        }
        invalid_bodies: list[dict[str, Any]] = [
            {key: value for key, value in valid.items() if key != "consent_accepted"},
            {key: value for key, value in valid.items() if key != "training_setting_checked"},
            {**valid, "consent_accepted": False},
            {**valid, "training_setting_checked": False},
            {**valid, "consent_version": "2025-01"},
            {**valid, "consent_version": ""},
        ]
        for provider in AI_PROVIDERS:
            for body in invalid_bodies:
                response = client.put(
                    f"{AI}/active",
                    json={"provider": provider, **body},
                    headers=PC_HEADERS,
                )
                assert response.status_code == 409, (provider, body, response.text)
                assert response.json()["error"]["code"] == "ai_consent_required"
                assert set(response.json()["error"]) == {"code", "message"}

        state = client.get(AI).json()
        assert state["active_provider"] is None
        assert {item["status"] for item in state["providers"]} == {"unknown"}
        assert app.state.db.get_ai_settings() == settings_before
        assert app.state.db.get_ai_provider_statuses() == {}
        assert _db_files(settings) == before

    assert all(fake.records() == [] for fake in fakes.values())


# --- CA-ATA-05: ciclo completo com motor certo e chaves de exportação iguais ----------------


def test_ai_minutes_full_cycle(tmp_path: Path) -> None:
    for provider in AI_PROVIDERS:
        base = tmp_path / provider
        settings = _settings(base)
        wav = _wav_bytes(base)
        fake = _fake_cli(base, provider)
        connector = _connector(base, provider, fake)
        with _app(settings, connectors={provider: connector}, profiles=READY_PROFILES) as (
            client,
            _app_instance,
        ):
            _turn_on(client, provider)
            meeting_id = _upload(client, wav)
            assert _wait_terminal(client, meeting_id) == "completed"

            detail = client.get(f"{API}/{meeting_id}").json()
            assert detail["meeting"]["status"] == "completed"
            minutes = detail["minutes"]
            assert minutes["provider"] == provider
            assert minutes["requested_provider"] is None
            assert minutes["fallback_reason"] is None
            assert minutes["is_edited"] is False
            assert minutes["summary"] == AI_SUMMARY
            assert minutes["topics_and_decisions"] == []
            assert minutes["action_items"] == []

            calls = _call_records(fake)
            assert len(calls) == 1
            stdin = str(calls[0]["stdin"])
            assert "Decidimos adiar a entrega." in stdin
            assert meeting_id not in stdin

            exported = client.get(f"{API}/{meeting_id}/export?format=json")
            assert exported.status_code == 200, exported.text
            payload = exported.json()
            assert set(payload) == {"meeting", "speakers", "minutes"}
            assert set(payload["minutes"]) == {
                "provider",
                "summary",
                "topics_and_decisions",
                "action_items",
                "is_edited",
                "updated_at",
            }
            assert payload["minutes"]["provider"] == provider
            assert payload["minutes"]["summary"] == AI_SUMMARY
            assert "requested_provider" not in exported.text
            assert "fallback_reason" not in exported.text


# --- CA-ATA-06: cada erro da IA deixa só a transcrição, uma única chamada --------------------


def test_meeting_completes_when_ai_fails(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    connector = ScriptedConnector("claude")
    with _app(
        settings, connectors={"claude": connector}, profiles=READY_PROFILES
    ) as (client, _app_instance):
        _turn_on(client, "claude")
        for code in CONNECTOR_ERRORS:
            connector.error = ConnectorError(code)
            before = connector.calls
            meeting_id = _upload(client, wav)
            assert _wait_terminal(client, meeting_id) == "completed", code
            detail = client.get(f"{API}/{meeting_id}").json()
            assert detail["meeting"]["status"] == "completed", code
            assert detail["minutes"] is None, code
            assert detail["minutes_requested_provider"] == "claude", code
            assert detail["minutes_skip_reason"] == code.value, code
            assert detail["segments"], code
            assert connector.calls == before + 1, code


# --- CA-ATA-07: falha da IA depois de editar mantém o texto byte a byte ----------------------


def test_edited_minutes_survive_ai_failure(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    connector = ScriptedConnector("claude")
    with _app(
        settings, connectors={"claude": connector}, profiles=READY_PROFILES
    ) as (client, _app_instance):
        _turn_on(client, "claude")
        meeting_id = _upload(client, wav)
        assert _wait_terminal(client, meeting_id) == "completed"
        assert client.get(f"{API}/{meeting_id}").json()["minutes"]["provider"] == "claude"

        edited = client.patch(
            f"{API}/{meeting_id}/minutes", json={"summary": EDITED_TEXT}
        )
        assert edited.status_code == 200, edited.text
        assert edited.json()["minutes"]["is_edited"] is True
        before_detail = client.get(f"{API}/{meeting_id}").json()["minutes"]
        before_bytes = json.dumps(before_detail, ensure_ascii=False, sort_keys=True).encode("utf-8")
        before_row = _raw_minutes(settings, meeting_id)
        assert before_row is not None
        connector.error = ConnectorError(AIStatus.TIMEOUT)
        calls_before = connector.calls

        without_force = client.post(f"{API}/{meeting_id}/minutes/regenerate", json={})
        assert without_force.status_code == 409, without_force.text
        assert without_force.json()["error"]["code"] == "minutes_edited"
        assert connector.calls == calls_before
        assert _raw_minutes(settings, meeting_id) == before_row

        forced = client.post(f"{API}/{meeting_id}/minutes/regenerate", json={"force": True})
        assert forced.status_code == 200, forced.text
        payload = forced.json()
        assert payload["outcome"] == "kept"
        assert payload["ai_error"] == "timeout"
        assert payload["minutes"]["provider"] == "claude"
        assert payload["minutes"]["is_edited"] is True
        assert payload["minutes"]["summary"] == EDITED_TEXT
        assert payload["minutes"]["summary"].encode("utf-8") == EDITED_TEXT.encode("utf-8")
        assert _raw_minutes(settings, meeting_id) == before_row
        assert connector.calls == calls_before + 1

        after_detail = client.get(f"{API}/{meeting_id}").json()["minutes"]
        assert after_detail == before_detail
        assert (
            json.dumps(after_detail, ensure_ascii=False, sort_keys=True).encode("utf-8")
            == before_bytes
        )


# --- CA-ATA-08: resposta inventada é recusada inteira e nunca aparece ------------------------


def test_invented_answer_is_never_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    invented = {
        "summary": AI_SUMMARY,
        "topics_and_decisions": [
            {"text": INVENTED, "evidence_segment_ids": ["s2"]},
        ],
        "action_items": [],
    }
    fake = _fake_cli(tmp_path, "claude", call={"stdout": _claude_result(invented)})
    connector = _connector(tmp_path, "claude", fake)
    responses: list[str] = []
    with _app(
        settings,
        connectors={"claude": connector},
        profiles=READY_PROFILES,
        configure_logging=True,
        frontend_dir=Path(__file__).resolve().parents[2] / "frontend",
    ) as (client, _app_instance):
        _turn_on(client, "claude")
        responses.append(client.get(AI).text)
        meeting_id = _upload(client, wav)
        responses.append(_wait_terminal(client, meeting_id))
        detail_response = client.get(f"{API}/{meeting_id}")
        responses.append(detail_response.text)
        assert detail_response.json()["minutes"] is None
        assert detail_response.json()["minutes_requested_provider"] == "claude"
        assert detail_response.json()["minutes_skip_reason"] == "invalid_output"
        responses.append(client.get(f"{API}/{meeting_id}/export?format=json").text)
        responses.append(client.get(f"{API}/{meeting_id}/export?format=markdown").text)
        assert client.get("/").status_code == 200
        responses.append(client.get("/").text)
        assert len(_call_records(fake)) == 1

    captured = capsys.readouterr()
    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    db_blob = b"".join(_db_files(settings).values())
    surfaces = [*responses, log_text, captured.out, captured.err]
    for surface in surfaces:
        assert INVENTED not in surface
        assert AI_SUMMARY not in surface
    for needle in (INVENTED.encode("utf-8"), AI_SUMMARY.encode("utf-8")):
        assert needle not in db_blob


# --- CA-ATA-10: só provedor ready pode ser ligado --------------------------------------------


def test_only_ready_provider_can_be_turned_on(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    fakes = {provider: _fake_cli(tmp_path, provider) for provider in AI_PROVIDERS}
    connectors = {
        provider: _connector(tmp_path, provider, fakes[provider]) for provider in AI_PROVIDERS
    }
    profiles = {**NOT_READY_PROFILES, "claude": READY_PROFILES["claude"]}
    with _app(settings, connectors=connectors, profiles=profiles) as (client, app):
        state = client.get(AI).json()
        availability = {item["id"]: item["availability"] for item in state["providers"]}
        assert availability == {"claude": "ready", "chatgpt": "not_evaluated"}
        assert state["active_provider"] is None

        valid_chatgpt = {
            "provider": "chatgpt",
            "consent_version": AI_CONSENT_VERSION,
            "consent_accepted": True,
            "training_setting_checked": True,
        }
        refused = client.put(f"{AI}/active", json=valid_chatgpt, headers=PC_HEADERS)
        assert refused.status_code == 409, refused.text
        assert refused.json()["error"]["code"] == "ai_not_available"
        refused_no_consent = client.put(
            f"{AI}/active",
            json={"provider": "chatgpt"},
            headers=PC_HEADERS,
        )
        assert refused_no_consent.status_code == 409, refused_no_consent.text
        assert refused_no_consent.json()["error"]["code"] == "ai_not_available"
        refused_test = client.post(f"{AI}/chatgpt/test", headers=PC_HEADERS)
        assert refused_test.status_code == 409, refused_test.text
        assert refused_test.json()["error"]["code"] == "ai_not_available"
        assert app.state.db.get_ai_settings().active_provider is None
        assert app.state.db.get_ai_settings().epoch == 0

        _turn_on(client, "claude")
        state = client.get(AI).json()
        assert state["active_provider"] == "claude"
        assert app.state.db.get_ai_settings().active_provider == "claude"
        assert all(fake.records() == [] for fake in fakes.values())


# --- CA-ATA-11: iscas ausentes de API, log, banco e página; ações só no PC; CSP -------------


def test_canaries_are_absent_from_api_log_db_and_page(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tag = uuid.uuid4().hex[:10]
    canaries = (
        f"ISCA-RESPOSTA-{tag}",
        f"ISCA-STDERR-{tag}",
        f"isca.{tag}@exemplo.invalid",
        "C:" + "\\Users\\isca\\AppData\\segredo.json",
        "sk-" + "ant-" + tag,
    )
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        llm_api_key=canaries[4],
    )
    wav = _wav_bytes(tmp_path)
    fake = _fake_cli(
        tmp_path,
        "claude",
        call={
            "stdout": _claude_result(is_error=True, result=" ".join(canaries[:3])),
            "stderr": f"{canaries[1]} {canaries[2]} {canaries[3]} {canaries[4]} usage limit",
            "exit": 1,
        },
    )
    connector = _connector(tmp_path, "claude", fake)
    chatgpt_fake = _fake_cli(
        tmp_path,
        "chatgpt",
        status={
            "stderr": f"not logged in {canaries[0]} {canaries[2]} {canaries[3]} {canaries[4]}\n",
            "exit": 1,
        },
    )
    chatgpt_connector = _connector(tmp_path, "chatgpt", chatgpt_fake)
    responses: list[str] = []
    with _app(
        settings,
        connectors={"claude": connector, "chatgpt": chatgpt_connector},
        profiles=READY_PROFILES,
        configure_logging=True,
        frontend_dir=Path(__file__).resolve().parents[2] / "frontend",
    ) as (client, app):
        page = client.get("/")
        assert page.status_code == 200
        csp = page.headers.get("content-security-policy", "")
        assert "script-src 'self'" in csp
        assert "object-src 'none'" in csp
        assert "frame-ancestors 'none'" in csp
        responses.append(page.text)
        responses.append(client.get(AI).text)
        checked = client.post(f"{AI}/claude/check", headers=PC_HEADERS)
        assert checked.status_code == 200, checked.text
        responses.append(checked.text)
        checked_chatgpt = client.post(f"{AI}/chatgpt/check", headers=PC_HEADERS)
        assert checked_chatgpt.status_code == 200, checked_chatgpt.text
        assert checked_chatgpt.json()["status"] == "not_logged_in"
        responses.append(checked_chatgpt.text)
        assert [entry["kind"] for entry in chatgpt_fake.records()] == ["version", "status"]
        _turn_on(client, "claude")
        responses.append(client.get(AI).text)
        meeting_id = _upload(client, wav)
        assert _wait_terminal(client, meeting_id) == "completed"
        detail = client.get(f"{API}/{meeting_id}")
        responses.append(detail.text)
        assert detail.json()["minutes"] is None
        assert detail.json()["minutes_requested_provider"] == "claude"
        assert detail.json()["minutes_skip_reason"] == "usage_limit"
        responses.append(client.get(f"{API}/{meeting_id}/export?format=json").text)
        responses.append(client.get(f"{API}/{meeting_id}/export?format=markdown").text)
        assert len(_call_records(fake)) == 1

        # Ações de conta fora do PC: matriz toda 403 ai_pc_only, sem chamar CLI nem gravar.
        records_before = {"claude": fake.records(), "chatgpt": chatgpt_fake.records()}
        settings_before = app.state.db.get_ai_settings()
        minutes_before = _raw_minutes(settings, meeting_id)
        matrix = [
            (BASE_URL, LOOPBACK, {}),
            (BASE_URL, LOOPBACK, {"X-Cras-Local": "0"}),
            (BASE_URL, ("203.0.113.7", 50000), PC_HEADERS),
            ("http://rebind.example:8420", LOOPBACK, PC_HEADERS),
            (BASE_URL, LOOPBACK, {**PC_HEADERS, "Origin": "https://malicioso.example"}),
            (BASE_URL, LOOPBACK, {**PC_HEADERS, "Origin": "null"}),
            (BASE_URL, LOOPBACK, {**PC_HEADERS, "X-Forwarded-For": "203.0.113.9"}),
            (BASE_URL, LOOPBACK, {**PC_HEADERS, "Sec-Fetch-Site": "cross-site"}),
        ]
        for base_url, client_addr, headers in matrix:
            outsider = TestClient(app, base_url=base_url, client=client_addr)
            for method, path, body in (
                ("POST", f"{AI}/claude/check", None),
                ("POST", f"{AI}/chatgpt/test", None),
                ("PUT", f"{AI}/active", {"provider": "claude"}),
            ):
                response = outsider.request(method, path, json=body, headers=headers)
                assert response.status_code == 403, (path, headers, response.text)
                assert response.json()["error"]["code"] == "ai_pc_only"
                responses.append(response.text)
        assert fake.records() == records_before["claude"]
        assert chatgpt_fake.records() == records_before["chatgpt"]
        assert app.state.db.get_ai_settings() == settings_before
        assert _raw_minutes(settings, meeting_id) == minutes_before

    captured = capsys.readouterr()
    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    db_blob = b"".join(_db_files(settings).values())
    for surface in [*responses, log_text, captured.out, captured.err]:
        for canary in canaries:
            assert canary not in surface, canary
    for canary in canaries:
        assert canary.encode("utf-8") not in db_blob, canary


# --- CA-ATA-12: processo real do CLI falso não deixa órfão -----------------------------------


def test_real_process_leaves_no_orphan(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    wav = _wav_bytes(tmp_path)
    ready_file = tmp_path / "call-ready"
    fake = _fake_cli(tmp_path, "claude")
    fake.set(
        version={"stdout": "2.1.300 (Claude Code)\n"},
        status={"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})},
        call={
            "pid_file": str(fake.pid_file),
            "ready_file": str(ready_file),
            "hang": True,
        },
    )
    work_root = tmp_path / "ai-work"
    connector = _connector(tmp_path, "claude", fake, work_parent=work_root)
    watch: ProcessWatch | None = None
    try:
        with _app(settings, connectors={"claude": connector}, profiles=READY_PROFILES) as (
            client,
            _app_instance,
        ):
            _turn_on(client, "claude")
            meeting_id = _upload(client, wav)
            deadline = time.monotonic() + 25.0
            while not ready_file.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert ready_file.exists(), "o CLI falso não chegou a iniciar a chamada"
            pids = fake.pids()
            assert pids is not None
            watch = ProcessWatch(pids, fake.created())
            assert watch.alive() == ["child", "grandchild"]

            turned_off = client.delete(f"{AI}/active", headers=PC_HEADERS)
            assert turned_off.status_code == 200, turned_off.text
            assert _wait_terminal(client, meeting_id) == "completed"
            detail = client.get(f"{API}/{meeting_id}").json()
            assert detail["minutes"] is None
            assert detail["minutes_requested_provider"] == "claude"
            assert detail["minutes_skip_reason"] == "turned_off"
            assert len(_call_records(fake)) == 1

            assert watch.wait_dead(8.0) == []
            watch.close()
            watch = None
            if work_root.exists():
                assert list(work_root.iterdir()) == []
    finally:
        if watch is not None:
            watch.close()


# --- Emenda G3 (X2): CA-ATA-17, ciclo experimental completo com CLI falso --------------------


def test_experimental_full_cycle(tmp_path: Path) -> None:
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    exact_versions = {"claude": "2.1.332 (Claude Code)\n", "chatgpt": "codex-cli 0.180.0\n"}
    other_versions = {"claude": "2.1.333 (Claude Code)\n", "chatgpt": "codex-cli 0.180.1\n"}

    for provider in AI_PROVIDERS:
        base = tmp_path / f"exp-{provider}"
        wav = _wav_bytes(base)
        settings = Settings(
            _env_file=None,
            data_dir=base / "data",
            models_dir=str(base / "models"),
            ai_experimental=True,
        )
        fake = _fake_cli(base, provider)
        fake.set(
            version={"stdout": exact_versions[provider]},
            status=fake.scenario["status"],
            call=fake.scenario["call"],
        )
        connector = CliConnector(
            provider,
            command_prefix=fake.prefix(),
            work_parent=base / "ai-work",
        )
        with _app(settings, connectors={provider: connector}, profiles=None) as (client, _app_inst):
            state = client.get(AI).json()
            assert state["consent_version"] == AI_CONSENT_VERSION
            entry = next(item for item in state["providers"] if item["id"] == provider)
            assert entry["availability"] == "experimental"
            assert entry["consent_version"] == AI_EXPERIMENTAL_CONSENT_VERSION

            checked = client.post(f"{AI}/{provider}/check", headers=PC_HEADERS)
            assert checked.status_code == 200, checked.text
            assert checked.json()["status"] == "connected"
            assert checked.json()["availability"] == "experimental"
            assert checked.json()["consent_version"] == AI_EXPERIMENTAL_CONSENT_VERSION

            # Aceite 2026-12 normal e recusado no estado experimental.
            wrong = client.put(
                f"{AI}/active",
                json={
                    "provider": provider,
                    "consent_version": AI_CONSENT_VERSION,
                    "consent_accepted": True,
                    "training_setting_checked": True,
                },
                headers=PC_HEADERS,
            )
            assert wrong.status_code == 409
            assert wrong.json()["error"]["code"] == "ai_consent_required"

            turned_on = client.put(
                f"{AI}/active",
                json={
                    "provider": provider,
                    "consent_version": AI_EXPERIMENTAL_CONSENT_VERSION,
                    "consent_accepted": True,
                    "training_setting_checked": True,
                },
                headers=PC_HEADERS,
            )
            assert turned_on.status_code == 200, turned_on.text
            assert turned_on.json()["active_provider"] == provider

            meeting_id = _upload(client, wav)
            assert _wait_terminal(client, meeting_id) == "completed"
            detail = client.get(f"{API}/{meeting_id}").json()
            minutes = detail["minutes"]
            assert minutes["provider"] == provider
            assert minutes["provider_experimental"] is True
            assert minutes["requested_provider"] is None
            assert minutes["fallback_reason"] is None
            assert minutes["summary"] == AI_SUMMARY
            assert len(_call_records(fake)) == 1

            exported = client.get(f"{API}/{meeting_id}/export?format=json")
            assert exported.status_code == 200, exported.text
            assert set(exported.json()["minutes"]) == {
                "provider",
                "summary",
                "topics_and_decisions",
                "action_items",
                "is_edited",
                "updated_at",
            }
            assert "provider_experimental" not in exported.text

            # Edita e o CLI muda de versao: regenerar com force mantem a edicao e faz 0 chamadas.
            patched = client.patch(
                f"{API}/{meeting_id}/minutes", json={"summary": EDITED_TEXT}
            )
            assert patched.status_code == 200
            assert patched.json()["minutes"]["provider_experimental"] is True
            before_row = _raw_minutes(settings, meeting_id)

            fake.set(
                version={"stdout": other_versions[provider]},
                status=fake.scenario["status"],
                call=fake.scenario["call"],
            )
            kept = client.post(
                f"{API}/{meeting_id}/minutes/regenerate", json={"force": True}
            )
            assert kept.status_code == 200, kept.text
            assert kept.json()["outcome"] == "kept"
            assert kept.json()["ai_error"] == "cli_unsupported"
            assert kept.json()["minutes"]["summary"] == EDITED_TEXT
            assert kept.json()["minutes"]["provider_experimental"] is True
            assert _raw_minutes(settings, meeting_id) == before_row
            assert len(_call_records(fake)) == 1
