"""Escolha do modelo da ata (M2 da #263; ADR-0022). CLI falso, dados fictícios, sem rede.

Cobre RF-01, RF-03..05, RF-07..10, RF-12 e RF-13.
"""

from __future__ import annotations

import json
import logging
import secrets
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer
from tests.fixtures.fake_ai_cli import FakeCli
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav
from tests.unit.test_ai_only_minutes import _llm, _seed
from tests.unit.test_ai_routes import (
    LOCAL_BASE,
    LOOPBACK,
    PC_HEADER,
    PHONE_ORIGIN,
    REMOTE_BASE,
    _Clock,
    _paired,
)

from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.logging_utils import FIELDS_ATTR
from cras_atas.main import create_app
from cras_atas.services.ai.connector import CliConnector, child_env, codex_call_args
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_EXPERIMENTAL_CONSENT_VERSION,
    AI_PROVIDERS,
    EXPERIMENTAL_INSTRUCTION_PATH,
    AIAvailability,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import RemoteActionLimiter

API = "/api/v1/meetings"
MODEL_URL = "/api/v1/ai/claude/model"
FALLBACK_VAR = "CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK"
VERSIONS = {"claude": "2.1.332 (Claude Code)\n", "chatgpt": "codex-cli 0.180.0\n"}
ANSWER = {
    "summary": "O grupo combinou adiar a entrega.",
    "topics_and_decisions": [],
    "action_items": [],
}
READY = {
    p: ProviderProfile(AIAvailability.READY, (2, 1, 0), (2, 2, 0), None) for p in AI_PROVIDERS
}
PLAN_TEXT = "Claude Opus is not available with the Claude Pro plan."
ISSUE_TEXT = (
    "API Error: 404 There's an issue with the selected model (modelo-x). "
    "It may not exist or you may not have access to it."
)


def _claude_ok(*models: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "structured_output": ANSWER,
    }
    if models:
        payload["modelUsage"] = {name: {"inputTokens": 1} for name in models}
    return {"stdout": json.dumps(payload)}


def _claude_error(text: str) -> dict[str, Any]:
    payload = {"type": "result", "subtype": "success", "is_error": True, "result": text}
    return {"stdout": json.dumps(payload), "exit": 1}


def _codex_ok() -> dict[str, Any]:
    message = {"id": "i1", "type": "agent_message", "text": json.dumps(ANSWER)}
    events = [
        {"type": "thread.started", "thread_id": "t-1"},
        {"type": "turn.started"},
        {"type": "item.completed", "item": message},
        {"type": "turn.completed", "usage": {}},
    ]
    return {"lines": [json.dumps(event) for event in events]}


def _fake(base: Path, provider: str, call: dict[str, Any] | None = None) -> FakeCli:
    if provider == "claude":
        status = {"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})}
        call = call or _claude_ok()
    else:
        status = {"stderr": "Logged in using ChatGPT\n"}
        call = call or _codex_ok()
    return FakeCli(
        base / f"cli-{provider}",
        version={"stdout": VERSIONS[provider]},
        status=status,
        call=call,
    )


def _settings(base: Path, **kwargs: Any) -> Settings:
    kwargs.setdefault("ai_experimental", True)
    return Settings(
        _env_file=None, data_dir=base / "data", models_dir=str(base / "models"), **kwargs
    )


@contextmanager
def _running(
    base: Path,
    fakes: dict[str, FakeCli],
    *,
    provider: str | None = "claude",
    profiles: Any = None,
    **settings_kwargs: Any,
) -> Iterator[tuple[TestClient, Database]]:
    """App com o conector real sobre o CLI falso; `provider` ja ligado."""
    settings = _settings(base, **settings_kwargs)
    connectors = {
        name: CliConnector(name, command_prefix=fake.prefix(), work_parent=base / "work")
        for name, fake in fakes.items()
    }
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=connectors,  # type: ignore[arg-type]
        ai_profiles=profiles,
    )
    with TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc:
        if provider is not None:
            version = AI_EXPERIMENTAL_CONSENT_VERSION if profiles is None else AI_CONSENT_VERSION
            app.state.ai_runtime.turn_on(provider, version)
        yield pc, app.state.db


def _calls(fake: FakeCli) -> list[dict[str, Any]]:
    return [entry for entry in fake.records() if entry["kind"] == "call"]


def _choose(pc: TestClient, model: str | None) -> None:
    response = pc.put(MODEL_URL, json={"model": model})
    assert response.status_code == 200, response.text


def _regenerate(pc: TestClient, meeting_id: str) -> dict[str, Any]:
    response = pc.post(f"{API}/{meeting_id}/minutes/regenerate", json={"force": True})
    assert response.status_code == 200, response.text
    return response.json()


def _minutes(pc: TestClient, meeting_id: str) -> dict[str, Any]:
    return pc.get(f"{API}/{meeting_id}").json()["minutes"]


def _wait(pc: TestClient, meeting_id: str) -> None:
    for _ in range(1000):
        if pc.get(f"{API}/{meeting_id}/status").json()["status"] in ("completed", "failed"):
            return
        threading.Event().wait(0.02)
    raise AssertionError("o processamento nao terminou")


def _upload(pc: TestClient, base: Path) -> str:
    wav = generate_tone_wav(base / "tom.wav", duration_sec=1.0).read_bytes()
    response = pc.post(
        API, data={"source_type": "upload"}, files={"audio": ("tom.wav", wav, "audio/wav")}
    )
    meeting_id = response.json()["id"]
    _wait(pc, meeting_id)
    return meeting_id


def _new_meeting(db: Database, base: Path) -> str:
    return _seed(db, _settings(base))[0]


def test_default_choice_sends_no_model_flag(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude")
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _regenerate(pc, meeting_id)
        minutes = _minutes(pc, meeting_id)

    (call,) = _calls(fake)
    assert "--model" not in call["argv"]
    assert FALLBACK_VAR not in call["env"]
    assert (minutes["model_requested"], minutes["model_reported"]) == ("default", None)


def test_chosen_alias_sends_model_and_disables_fallback(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude")
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _regenerate(pc, meeting_id)
        _choose(pc, "sonnet")
        _regenerate(pc, meeting_id)

    default, chosen = _calls(fake)
    assert chosen["argv"][-2:] == ["--model", "sonnet"]
    assert len(chosen["argv"]) == len(default["argv"]) + 2
    assert chosen["env"][FALLBACK_VAR] == "1"


def test_choice_survives_restart_and_applies_to_next(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude")
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        old = _new_meeting(db, tmp_path)
        _regenerate(pc, old)
        before = _minutes(pc, old)
        _choose(pc, "opus")
        assert _minutes(pc, old) == before

    with _running(tmp_path, {"claude": fake}, provider=None) as (pc, db):
        claude = next(p for p in pc.get("/api/v1/ai").json()["providers"] if p["id"] == "claude")
        assert claude["model"] == "opus"
        assert claude["model_options"] == ["opus", "sonnet", "haiku"]
        assert claude["model_managed_by_env"] is False
        uploaded = _upload(pc, tmp_path)  # processamento
        empty = _new_meeting(db, tmp_path)
        _regenerate(pc, empty)  # gerar
        _regenerate(pc, empty)  # gerar de novo
        assert pc.post("/api/v1/ai/claude/test").status_code == 200
        assert _minutes(pc, uploaded)["model_requested"] == "opus"
        assert _minutes(pc, old) == before

    calls = _calls(fake)
    assert len(calls) == 5
    assert all(call["argv"][-2:] == ["--model", "opus"] for call in calls[1:])


def test_put_model_refusals_in_order_without_echo(tmp_path: Path) -> None:
    bait = "isca-" + "segredo" * 3
    fakes = {name: _fake(tmp_path, name) for name in AI_PROVIDERS}
    with _running(tmp_path / "a", fakes, provider=None) as (pc, db):
        cases: list[tuple[str, dict[str, Any], int, str]] = [
            (MODEL_URL, {"content": b"nao e json"}, 400, "validation_error"),
            (MODEL_URL, {"json": {}}, 400, "validation_error"),
            (MODEL_URL, {"json": {"model": 1}}, 400, "validation_error"),
            (MODEL_URL, {"json": {"model": "opus", bait: 1}}, 400, "validation_error"),
            (MODEL_URL, {"content": b"x" * 5000}, 400, "validation_error"),
            ("/api/v1/ai/chatgpt/model", {"json": {"model": bait}}, 409, "ai_not_available"),
            (MODEL_URL, {"json": {"model": bait}}, 400, "ai_model_invalid"),
            (MODEL_URL, {"json": {"model": "claude-opus-4"}}, 400, "ai_model_invalid"),
        ]
        for url, kwargs, status, code in cases:
            response = pc.put(url, **kwargs)
            assert (response.status_code, response.json()["error"]["code"]) == (status, code)
            assert "isca" not in response.text
        assert db.get_ai_model_choice("claude") is None
        assert pc.put("/api/v1/ai/chatgpt/model", json={"model": None}).status_code == 200

    # `.env` preenchido vem antes da disponibilidade e da lista; corpo ruim vem antes dele.
    with _running(tmp_path / "b", fakes, provider=None, ai_claude_model=bait) as (pc, db):
        response = pc.put(MODEL_URL, json={})
        assert response.status_code == 400
        for model in ("opus", bait, None):
            response = pc.put(MODEL_URL, json={"model": model})
            assert (response.status_code, response.json()["error"]["code"]) == (
                409,
                "ai_managed_by_env",
            )
            assert "isca" not in response.text


@pytest.mark.parametrize(
    ("choice", "used", "expected"),
    [
        ("sonnet", ["claude-sonnet-9"], ("sonnet", "claude-sonnet-9")),
        ("sonnet", ["claude-haiku-9", "claude-sonnet-9"], ("sonnet", "claude-sonnet-9")),
        (None, ["claude-opus-9"], ("default", "claude-opus-9")),
        (None, ["claude-haiku-9", "claude-opus-9"], ("default", None)),
    ],
    ids=["apelido", "apelido_com_auxiliar", "padrao_um", "padrao_dois"],
)
def test_minutes_record_requested_and_reported(
    tmp_path: Path, choice: str | None, used: list[str], expected: tuple[str, str | None]
) -> None:
    fake = _fake(tmp_path, "claude", _claude_ok(*used))
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _choose(pc, choice)
        _regenerate(pc, meeting_id)
        minutes = _minutes(pc, meeting_id)

    assert (minutes["model_requested"], minutes["model_reported"]) == expected


def test_external_generator_records_requested_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = json.dumps(ANSWER)

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    original = httpx.Client

    def client_factory(*args: Any, **kwargs: Any) -> httpx.Client:
        return original(transport=httpx.MockTransport(answer))

    monkeypatch.setattr("cras_atas.services.minutes.httpx.Client", client_factory)
    settings = _llm(tmp_path)
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
    )
    with TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER) as pc:
        meeting_id = _seed(app.state.db, settings)[0]
        _regenerate(pc, meeting_id)
        minutes = _minutes(pc, meeting_id)

    assert (minutes["model_requested"], minutes["model_reported"]) == ("modelo-ficticio", None)


@pytest.mark.parametrize(
    ("call", "choice", "env_model", "signal"),
    [
        (_claude_error(PLAN_TEXT), "opus", "", "opus"),
        ({"stderr": PLAN_TEXT, "exit": 1}, None, "", "default"),
        (_claude_error(ISSUE_TEXT), "haiku", "", "haiku"),
        (_claude_ok(), "modelo-antigo", "", "modelo-antigo"),
        (_claude_ok(), None, "--nao e um modelo", "env"),
        (_claude_error(PLAN_TEXT), None, "claude-ficticio-9", "env"),
    ],
    ids=["plano", "plano_stderr", "404", "salvo_fora_da_lista", "env_invalido", "env_recusado"],
)
def test_model_unavailable_signals(
    tmp_path: Path, call: dict[str, Any], choice: str | None, env_model: str, signal: str
) -> None:
    fake = _fake(tmp_path, "claude", call)
    # Com o `.env` preenchido o perfil experimental nao vale: usa o perfil avaliado ficticio.
    kwargs: dict[str, Any] = (
        {"profiles": READY, "ai_claude_model": env_model} if env_model else {}
    )
    with _running(tmp_path, {"claude": fake}, **kwargs) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        if choice is not None:
            db.set_ai_model_choice("claude", choice)
        statuses = db.get_ai_provider_statuses()

        regenerated = _regenerate(pc, meeting_id)
        assert regenerated["ai_error"] == "unavailable"
        assert regenerated["model_unavailable"] == signal
        detail = pc.get(f"{API}/{meeting_id}").json()
        assert detail["segments"] and detail["minutes"] is None
        assert detail["model_unavailable"] == signal

        tested = pc.post("/api/v1/ai/claude/test")
        assert tested.status_code == 200, tested.text
        body = tested.json()
        assert (body["status"], body["model_unavailable"]) == ("unavailable", signal)
        assert body["checked_at"]
        assert db.get_ai_provider_statuses() == statuses
        uploaded = _upload(pc, tmp_path)
        detail = pc.get(f"{API}/{uploaded}").json()
        assert detail["segments"] and detail["minutes"] is None
        assert detail["model_unavailable"] == signal
        assert db.get_ai_provider_statuses() == statuses
        if env_model:
            assert env_model not in json.dumps([regenerated, detail, body])

    if signal in ("modelo-antigo",) or env_model.startswith("--"):
        assert _calls(fake) == []


def test_unavailable_model_keeps_previous_minutes(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude")
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _regenerate(pc, meeting_id)
        before = _minutes(pc, meeting_id)
        fake.set(**{**fake.scenario, "call": _claude_error(PLAN_TEXT)})
        kept = _regenerate(pc, meeting_id)
        assert kept["model_unavailable"] == "default"
        assert _minutes(pc, meeting_id) == before


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Not logged in · Please run /login", "not_logged_in"),
        ("Claude AI usage limit reached|1767225600", "usage_limit"),
        ("API Error: Connection error.", "network"),
    ],
)
def test_login_limit_network_keep_their_codes(tmp_path: Path, text: str, code: str) -> None:
    fake = _fake(tmp_path, "claude", _claude_error(text))
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _choose(pc, "opus")
        regenerated = _regenerate(pc, meeting_id)

    assert (regenerated["ai_error"], regenerated["model_unavailable"]) == (code, None)


def test_other_family_answer_is_discarded_once(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude", _claude_ok("claude-haiku-9"))
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _choose(pc, "opus")
        regenerated = _regenerate(pc, meeting_id)
        assert regenerated["model_unavailable"] == "opus"
        assert _minutes(pc, meeting_id) is None
        assert db.get_ai_model_choice("claude") == "opus"

    assert len(_calls(fake)) == 1


def test_put_model_permission_matrix(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    body = {"model": "opus"}

    def app_for(name: str, **kwargs: Any) -> Any:
        kwargs.setdefault("access_token", token)
        app = create_app(
            _settings(tmp_path / name, **kwargs),
            configure_logging=False,
            frontend_dir=None,
        )
        app.state.db.init_db()
        return app

    def refused(client: TestClient) -> None:
        response = client.put(MODEL_URL, json=body)
        assert (response.status_code, response.json()["error"]["code"]) == (403, "ai_pc_only")

    app = app_for("aberto", ai_remote_control=True)
    pc = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK, headers=PC_HEADER)
    assert pc.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    assert pc.put(MODEL_URL, json=body).status_code == 200
    bare = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK)
    assert bare.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
    refused(bare)
    refused(_paired(app, token, base_url="http://pc.invalid", headers=PC_HEADER))
    refused(_paired(app, token, headers={**PHONE_ORIGIN, "Origin": "https://outro.invalid"}))
    refused(_paired(app, token, headers={**PHONE_ORIGIN, "Tailscale-Funnel-Request": "?1"}))
    assert app.state.db.get_ai_model_choice("claude") == "opus"

    refused(_paired(app_for("desligado", ai_remote_control=False), token))
    refused(_paired(app_for("sem_token", ai_remote_control=True, access_token=""), ""))

    app.state.ai_runtime.remote_limiter = RemoteActionLimiter(clock=_Clock())
    phone = _paired(app, token, base_url=REMOTE_BASE)
    for _ in range(10):
        assert phone.put(MODEL_URL, json={"model": "haiku"}).status_code == 200
    limited = phone.put(MODEL_URL, content=b"nao e json")
    assert (limited.status_code, limited.json()["error"]["code"]) == (429, "rate_limited")


def test_meeting_routes_refuse_model_field(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "claude")
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        regenerate = pc.post(f"{API}/{meeting_id}/minutes/regenerate", json={"model": "opus"})
        patched = pc.patch(f"{API}/{meeting_id}/minutes", json={"model": "opus"})
        assert regenerate.status_code == 400, regenerate.text
        assert patched.status_code == 400, patched.text

    assert _calls(fake) == []


def test_env_model_wins_and_put_is_refused(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    env_model = "claude-ficticio-9"
    fake = _fake(tmp_path, "claude")
    with _running(
        tmp_path / "ready",
        {"claude": fake},
        profiles=READY,
        ai_claude_model=env_model,
    ) as (pc, db):
        db.set_ai_model_choice("claude", "opus")
        meeting_id = _new_meeting(db, tmp_path / "ready")
        _regenerate(pc, meeting_id)
        state = pc.get("/api/v1/ai")
        claude = next(p for p in state.json()["providers"] if p["id"] == "claude")
        assert (claude["model_options"], claude["model_managed_by_env"]) == ([], True)
        refused = pc.put(MODEL_URL, json={"model": "sonnet"})
        assert refused.status_code == 409
        assert env_model not in state.text + refused.text
        assert _minutes(pc, meeting_id)["model_requested"] == env_model

    assert _calls(fake)[0]["argv"][-2:] == ["--model", env_model]
    assert env_model not in caplog.text

    experimental = _fake(tmp_path / "exp", "claude")
    with _running(
        tmp_path / "exp", {"claude": experimental}, provider=None, ai_claude_model=env_model
    ) as (pc, db):
        db.turn_on_ai("claude", AI_EXPERIMENTAL_CONSENT_VERSION)
        state = pc.get("/api/v1/ai").json()
        assert state["active_provider"] is None
        assert pc.post("/api/v1/ai/claude/test").json()["error"]["code"] == "ai_not_available"

    assert _calls(experimental) == []


def test_chatgpt_argv_and_env_unchanged_with_choice_row(tmp_path: Path) -> None:
    fake = _fake(tmp_path, "chatgpt")
    with _running(tmp_path, {"chatgpt": fake}, provider="chatgpt") as (pc, db):
        db.set_ai_model_choice("chatgpt", "opus")
        meeting_id = _new_meeting(db, tmp_path)
        _regenerate(pc, meeting_id)
        minutes = _minutes(pc, meeting_id)
        refused = pc.put("/api/v1/ai/chatgpt/model", json={"model": "opus"})
        assert (refused.status_code, refused.json()["error"]["code"]) == (409, "ai_not_available")

    (call,) = _calls(fake)
    argv = call["argv"]
    schema = Path(argv[argv.index("--output-schema") + 1])
    instruction = EXPERIMENTAL_INSTRUCTION_PATH
    assert argv == codex_call_args(schema_path=schema, instruction_path=instruction, model=None)
    expected = child_env("chatgpt")
    seen = {key.upper(): value for key, value in call["env"].items()}
    assert FALLBACK_VAR not in seen
    assert {key.upper() for key in expected} <= set(seen)
    assert (minutes["model_requested"], minutes["model_reported"]) == ("default", None)


def test_logs_have_no_model_name(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    fake = _fake(tmp_path, "claude", _claude_ok("claude-sonnet-9"))
    with _running(tmp_path, {"claude": fake}) as (pc, db):
        meeting_id = _new_meeting(db, tmp_path)
        _choose(pc, "sonnet")
        _regenerate(pc, meeting_id)
        fake.set(**{**fake.scenario, "call": _claude_error(PLAN_TEXT)})
        uploaded = _upload(pc, tmp_path)
        assert pc.get(f"{API}/{uploaded}").json()["model_unavailable"] == "sonnet"

    records = [r for r in caplog.records if r.name.startswith("cras_atas")]
    logged = [f"{r.getMessage()} {getattr(r, FIELDS_ATTR, {})}" for r in records]
    changed = [line for line in logged if line.startswith("ai_model_changed")]
    assert len(changed) == 1 and "'model_source': 'app'" in changed[0]
    assert any("minutes_skipped" in line and "'model_unavailable': True" in line for line in logged)
    for line in logged:
        assert "sonnet" not in line and "claude-" not in line
