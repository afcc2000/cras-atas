"""CA-ATA-21 (D11): celular pareado atraves de um Uvicorn real, como no `start-local.ps1`.

O Tailscale Serve e representado pelos cabecalhos `X-Forwarded-*` vindos do loopback. Nenhum
CLI, conta ou rede externa: so conectores em memoria e servidor em `127.0.0.1`.
"""

from __future__ import annotations

import secrets
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
import uvicorn
from tests.conftest import FakeASR, FakeDiarizer
from tests.unit.test_ai_routes import READY_PROFILES, FakeConnector

from cras_atas.auth import SESSION_COOKIE_NAME
from cras_atas.config import Settings
from cras_atas.main import create_app
from cras_atas.services.ai.contracts import AI_CONSENT_VERSION, AI_PROVIDERS


@contextmanager
def _serve(app: object) -> Iterator[str]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = uvicorn.Config(
        app,  # type: ignore[arg-type]
        host="127.0.0.1",
        port=port,
        forwarded_allow_ips="127.0.0.1,::1",
        access_log=False,
        log_level="warning",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 20
        while not server.started:
            assert time.monotonic() < deadline and thread.is_alive(), "uvicorn nao iniciou"
            time.sleep(0.02)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(20)
        assert not thread.is_alive(), "uvicorn nao encerrou"


@pytest.mark.parametrize("provider", AI_PROVIDERS)
def test_phone_through_real_uvicorn(tmp_path: Path, provider: str) -> None:
    token = secrets.token_hex(32)
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        access_token=token,
        ai_remote_control=True,
    )
    fakes = {p: FakeConnector(p) for p in AI_PROVIDERS}
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=READY_PROFILES,
    )
    browser = {
        "Host": "pc.invalid",
        "Origin": "https://pc.invalid",
        "Sec-Fetch-Site": "same-origin",
        "X-Cras-Local": "1",
    }
    serve = {"X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.10"}
    consent = {
        "provider": provider,
        "consent_version": AI_CONSENT_VERSION,
        "consent_accepted": True,
        "training_setting_checked": True,
    }
    with _serve(app) as base, httpx.Client(base_url=base, timeout=20, trust_env=False) as client:
        paired = client.post(
            "/api/v1/auth/pair", json={"token": token}, headers={**browser, **serve}
        )
        assert paired.status_code == 200, paired.text
        session = {"Cookie": f"{SESSION_COOKIE_NAME}={paired.cookies[SESSION_COOKIE_NAME]}"}
        client.cookies.clear()
        phone = {**browser, **serve, **session}

        # Sem o proxy dizer https, o mesmo celular e recusado.
        plain = {**browser, **session, "X-Forwarded-For": "203.0.113.10"}
        assert client.post(f"/api/v1/ai/{provider}/check", headers=plain).status_code == 403
        reason = client.get("/api/v1/ai", headers=plain).json()["manage_blocked_reason"]
        assert reason == "https_required"

        checked = client.post(f"/api/v1/ai/{provider}/check", headers=phone)
        assert (checked.status_code, checked.json()["status"]) == (200, "connected")
        turned_on = client.put("/api/v1/ai/active", json=consent, headers=phone)
        assert turned_on.status_code == 200, turned_on.text
        assert turned_on.json()["consent_origin"] == "paired"
        tested = client.post(f"/api/v1/ai/{provider}/test", headers=phone)
        assert (tested.status_code, tested.json()["status"]) == (200, "connected")
        off = client.delete("/api/v1/ai/active", headers=phone)
        assert (off.status_code, off.json()["active_provider"]) == (200, None)
    assert fakes[provider].calls == 1
