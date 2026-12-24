"""Valida o cabecalho Host e a origem de escritas (`LocalHostGuardMiddleware`).

Somente dados sinteticos; nenhum modelo e carregado.
"""

from __future__ import annotations

import secrets
import uuid
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketDenialResponse
from starlette.websockets import WebSocket, WebSocketDisconnect

from cras_atas import main as main_module
from cras_atas.auth import LocalHostGuardMiddleware
from cras_atas.config import Settings
from cras_atas.main import create_app

LOCAL_BASE = "http://127.0.0.1:8420"
LOOPBACK = ("127.0.0.1", 50000)
REMOTE = ("203.0.113.7", 50000)
CORS_ORIGIN = "https://painel-ficticio.example"
EXTERNAL_ORIGIN = "https://nome-externo.example"


def _settings(tmp_path: Path, access_token: str = "", cors_origins: str = "") -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "synthetic-data",
        models_dir=str(tmp_path / "synthetic-models"),
        access_token=access_token,
        cors_origins=cors_origins,
    )


def _app(
    tmp_path: Path, access_token: str = "", cors_origins: str = "", *, guard: bool = True
) -> FastAPI:
    app = create_app(
        _settings(tmp_path, access_token, cors_origins),
        configure_logging=False,
        frontend_dir=None,
        local_host_guard=guard,
    )
    app.state.db.init_db()  # sem lifespan: o worker nao sobe
    return app


def _seen_path() -> str:
    return f"/api/v1/meetings/{uuid.uuid4()}/seen"


def test_uvicorn_entrypoint_turns_the_guard_on(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []
    sentinel = FastAPI()

    def fake_create_app(*args: object, **kwargs: object) -> FastAPI:
        calls.append(kwargs)
        return sentinel

    monkeypatch.setattr(main_module, "_app", None)
    monkeypatch.setattr(main_module, "create_app", fake_create_app)
    assert main_module.app is sentinel
    assert calls == [{"local_host_guard": True}]


def test_guard_is_the_outermost_middleware(tmp_path: Path) -> None:
    app = _app(tmp_path, cors_origins=CORS_ORIGIN)
    assert app.user_middleware[0].cls is LocalHostGuardMiddleware


def test_without_token_local_hosts_pass_and_others_get_400(tmp_path: Path) -> None:
    app = _app(tmp_path)
    for base in (LOCAL_BASE, "http://localhost", "http://[::1]:8420"):
        assert TestClient(app, base_url=base).get("/api/v1/meetings").status_code == 200, base
    for base in ("http://testserver", "http://nome-externo.example:8420", "http://192.0.2.10"):
        response = TestClient(app, base_url=base).get("/api/v1/meetings")
        assert response.status_code == 400, base
        assert response.json()["error"]["code"] == "validation_error"
        assert response.headers["cache-control"] == "no-store"


def test_without_token_repeated_host_header_is_rejected() -> None:
    received: list[str] = []

    async def inner(scope: dict, receive: object, send: object) -> None:
        received.append(scope["path"])

    async def run() -> list[dict]:
        sent: list[dict] = []

        async def receive() -> dict:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: dict) -> None:
            sent.append(message)

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/meetings",
            "scheme": "http",
            "headers": [(b"host", b"127.0.0.1:8420"), (b"host", b"nome-externo.example")],
        }
        await LocalHostGuardMiddleware(inner)(scope, receive, send)
        return sent

    import anyio

    sent = anyio.run(run)
    assert received == []
    assert sent[0]["status"] == 400


def test_without_token_cors_allowlist_keeps_working(tmp_path: Path) -> None:
    client = TestClient(_app(tmp_path, cors_origins=CORS_ORIGIN), base_url=LOCAL_BASE)
    preflight = client.options(
        _seen_path(),
        headers={"Origin": CORS_ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == CORS_ORIGIN
    allowed = client.post(
        _seen_path(), headers={"Origin": CORS_ORIGIN, "Sec-Fetch-Site": "cross-site"}
    )
    assert allowed.status_code == 404  # chegou na rota
    denied = client.post(_seen_path(), headers={"Origin": EXTERNAL_ORIGIN})
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "unauthorized"


def test_without_token_reads_from_other_origin_are_not_blocked_by_the_guard(
    tmp_path: Path,
) -> None:
    # Leitura cruzada continua barrada pelo navegador (sem CORS); o guard so barra escrita.
    client = TestClient(_app(tmp_path), base_url=LOCAL_BASE)
    response = client.get("/api/v1/meetings", headers={"Origin": EXTERNAL_ORIGIN})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_without_token_websocket_checks_host_and_origin(tmp_path: Path) -> None:
    app = _app(tmp_path)

    @app.websocket("/ws-sintetico")
    async def ws_echo(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_text("ok")
        await websocket.close()

    # `websocket_connect` ignora `base_url`: a URL completa define o `Host`.
    client = TestClient(app)
    local_url = "ws://127.0.0.1:8420/ws-sintetico"
    for headers in ({"Origin": LOCAL_BASE}, {}):
        with client.websocket_connect(local_url, headers=headers) as ws:
            assert ws.receive_text() == "ok"
    for url, headers in (
        ("ws://nome-externo.example/ws-sintetico", {}),
        ("ws://testserver/ws-sintetico", {}),
        (local_url, {"Origin": EXTERNAL_ORIGIN}),
        (local_url, {"Origin": "null"}),
    ):
        with (
            pytest.raises((WebSocketDisconnect, WebSocketDenialResponse)),
            client.websocket_connect(url, headers=headers) as ws,
        ):
            ws.receive_text()


def test_with_token_guard_steps_aside_and_auth_still_applies(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=token)
    for base in ("http://192.0.2.10:8420", "https://pc-ficticio.example"):
        client = TestClient(app, base_url=base, client=REMOTE)
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/meetings").status_code == 401
        authorized = client.get("/api/v1/meetings", headers={"X-Cras-Token": token})
        assert authorized.status_code == 200


def test_with_token_qr_pairing_flow_still_works(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=token)
    pc = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK)
    issued = pc.post("/api/v1/auth/pair-ticket", json={"base_url": "http://192.0.2.10:8420"})
    assert issued.status_code == 200
    phone = TestClient(app, base_url="http://192.0.2.10:8420", client=REMOTE)
    paired = phone.post("/api/v1/auth/pair", json={"ticket": issued.json()["ticket"]})
    assert paired.status_code == 200
    assert phone.get("/api/v1/meetings").status_code == 200  # cookie de sessao


def test_factory_default_keeps_guard_off_for_test_clients(tmp_path: Path) -> None:
    response = TestClient(_app(tmp_path, guard=False)).get("/api/v1/meetings")
    assert response.status_code == 200
