"""Valida o cabecalho Host e a origem de pedidos que alteram dados no servidor real.

Sobe `cras_atas.main:app` (a mesma entrada do `scripts/start-local.ps1`) num processo uvicorn
em loopback, com dados sinteticos em `tmp_path`, e envia pedidos HTTP crus para controlar o
cabecalho `Host` (inclusive ausente ou malformado). Nenhum modelo e baixado: nenhum audio e
enviado e nenhuma reuniao e processada.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

START_TIMEOUT_SEC = 60.0
REQUEST_TIMEOUT_SEC = 10.0
SYNTHETIC_TOKEN = "f" * 64  # ficticio, so para os testes do modo com token
EXTERNAL_NAME = "nome-externo.example"


@dataclass(frozen=True)
class RawResponse:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> dict:
        return json.loads(self.body.decode("utf-8"))


@dataclass(frozen=True)
class LiveServer:
    port: int

    def request(
        self,
        method: str,
        path: str,
        *,
        host: str | None,
        headers: dict[str, str] | None = None,
        http_version: str = "HTTP/1.1",
    ) -> RawResponse:
        lines = [f"{method} {path} {http_version}"]
        if host is not None:
            lines.append(f"Host: {host}")
        for name, value in (headers or {}).items():
            lines.append(f"{name}: {value}")
        if method in {"POST", "PATCH", "DELETE", "PUT"}:
            lines.append("Content-Length: 0")
        lines.append("Connection: close")
        raw = ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1")
        with socket.create_connection(("127.0.0.1", self.port), REQUEST_TIMEOUT_SEC) as sock:
            sock.sendall(raw)
            chunks: list[bytes] = []
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
        return _parse_response(b"".join(chunks))


def _parse_response(data: bytes) -> RawResponse:
    head, _, body = data.partition(b"\r\n\r\n")
    status_line, *header_lines = head.decode("latin-1").split("\r\n")
    status = int(status_line.split(" ", 2)[1])
    headers: dict[str, str] = {}
    for line in header_lines:
        name, _, value = line.partition(":")
        headers[name.strip().lower()] = value.strip()
    if headers.get("transfer-encoding", "").lower() == "chunked":
        body = _dechunk(body)
    return RawResponse(status, headers, body)


def _dechunk(data: bytes) -> bytes:
    out = bytearray()
    while data:
        size_line, _, rest = data.partition(b"\r\n")
        size = int(size_line.split(b";")[0], 16)
        if size == 0:
            break
        out += rest[:size]
        data = rest[size + 2 :]
    return bytes(out)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(tmp_path: Path, extra_env: dict[str, str]) -> tuple[subprocess.Popen, int]:
    port = _free_port()
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("CRAS_")}
    env.update(
        {
            "CRAS_DATA_DIR": str(tmp_path / "synthetic-data"),
            "CRAS_MODELS_DIR": str(tmp_path / "synthetic-models"),
            "CRAS_LOG_LEVEL": "WARNING",
            **extra_env,
        }
    )
    process = subprocess.Popen(  # noqa: S603 - interpretador do proprio venv, argumentos fixos
        [
            sys.executable,
            "-m",
            "uvicorn",
            "cras_atas.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
            "--log-level",
            "warning",
        ],
        cwd=tmp_path,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + START_TIMEOUT_SEC
    live = LiveServer(port)
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("uvicorn encerrou antes de responder")
        try:
            if live.request("GET", "/api/v1/health", host=f"127.0.0.1:{port}").status == 200:
                return process, port
        except OSError:
            pass
        time.sleep(0.2)
    process.kill()
    process.wait(timeout=10)
    raise RuntimeError("uvicorn nao respondeu a tempo")


def _stop_server(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


@pytest.fixture
def local_server(tmp_path: Path) -> Iterator[LiveServer]:
    """Modo padrao: loopback, sem `CRAS_ACCESS_TOKEN`."""
    process, port = _start_server(tmp_path, {})
    try:
        yield LiveServer(port)
    finally:
        _stop_server(process)


@pytest.fixture
def token_server(tmp_path: Path) -> Iterator[LiveServer]:
    """Modo com token (o que `-ExposeLan` e `-ExposeTailscale` sempre configuram)."""
    process, port = _start_server(tmp_path, {"CRAS_ACCESS_TOKEN": SYNTHETIC_TOKEN})
    try:
        yield LiveServer(port)
    finally:
        _stop_server(process)


def _assert_rejected_host(response: RawResponse) -> None:
    assert response.status == 400, response
    assert response.json()["error"]["code"] == "validation_error"
    assert response.headers.get("cache-control") == "no-store"


# --- Sem token: so nomes de acesso local -------------------------------------------------------


def _legit_hosts(port: int) -> list[str]:
    return [
        "127.0.0.1",
        f"127.0.0.1:{port}",
        "localhost",
        f"localhost:{port}",
        f"LocalHost:{port}",
        "[::1]",
        f"[::1]:{port}",
    ]


def _bad_hosts(port: int) -> list[str]:
    return [
        EXTERNAL_NAME,
        f"{EXTERNAL_NAME}:{port}",
        f"127.0.0.1.{EXTERNAL_NAME}",
        f"localhost.{EXTERNAL_NAME}:{port}",
        f"127.0.0.1@{EXTERNAL_NAME}",
        "127.0.0.1:porta",
        f"127.0.0.1:{port}:{port}",
        "[::1",
        "::1",
        f"0.0.0.0:{port}",
        f"192.0.2.10:{port}",
        "",
    ]


@pytest.mark.parametrize("path", ["/api/v1/meetings", "/api/v1/health", "/"])
def test_without_token_unknown_or_malformed_host_is_rejected(
    local_server: LiveServer, path: str
) -> None:
    for host in _bad_hosts(local_server.port):
        response = local_server.request("GET", path, host=host)
        _assert_rejected_host(response)


def test_without_token_missing_host_is_rejected(local_server: LiveServer) -> None:
    # HTTP/1.0 permite pedido sem Host; o servidor HTTP repassa e a aplicacao deve recusar.
    for path in ("/api/v1/meetings", "/api/v1/health", "/"):
        response = local_server.request("GET", path, host=None, http_version="HTTP/1.0")
        _assert_rejected_host(response)


def test_without_token_local_names_keep_working(local_server: LiveServer) -> None:
    for host in _legit_hosts(local_server.port):
        listing = local_server.request("GET", "/api/v1/meetings", host=host)
        assert listing.status == 200, (host, listing)
        assert listing.json()["items"] == []
        assert local_server.request("GET", "/", host=host).status == 200, host
    # PWA: shell, service worker e manifesto pelo endereco local.
    for path in ("/", "/sw.js", "/manifest.webmanifest"):
        response = local_server.request("GET", path, host=f"127.0.0.1:{local_server.port}")
        assert response.status == 200, (path, response.status)


# --- Sem token: pedidos que alteram dados vindos de outra origem -------------------------------


def _seen_path() -> str:
    return f"/api/v1/meetings/{uuid.uuid4()}/seen"


def test_without_token_write_from_other_origin_is_rejected(local_server: LiveServer) -> None:
    host = f"127.0.0.1:{local_server.port}"
    for headers in (
        {"Origin": f"http://{EXTERNAL_NAME}"},
        {"Origin": "null"},
        {"Origin": "http://127.0.0.1:1"},
        {"Origin": f"http://{EXTERNAL_NAME}", "Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
    ):
        response = local_server.request("POST", _seen_path(), host=host, headers=headers)
        assert response.status == 403, (headers, response)
        assert response.json()["error"]["code"] == "unauthorized"
        assert response.headers.get("cache-control") == "no-store"


def test_without_token_same_origin_write_reaches_the_api(local_server: LiveServer) -> None:
    host = f"127.0.0.1:{local_server.port}"
    for headers in (
        {"Origin": f"http://{host}"},
        {"Origin": f"http://{host}", "Sec-Fetch-Site": "same-origin"},
        {"Sec-Fetch-Site": "none"},
        {},
    ):
        response = local_server.request("POST", _seen_path(), host=host, headers=headers)
        # Chega na rota: reuniao inexistente responde 404, nao 403.
        assert response.status == 404, (headers, response)
        assert response.json()["error"]["code"] == "not_found"


# --- Com token: modos de rede ja suportados continuam iguais -----------------------------------


@pytest.mark.parametrize(
    ("host", "extra"),
    [
        ("192.0.2.10:{port}", {}),  # -ExposeLan: IP da rede Wi-Fi
        ("pc-ficticio.example", {"X-Forwarded-Proto": "https"}),  # Tailscale
        ("127.0.0.1:{port}", {}),
    ],
)
def test_with_token_network_modes_keep_working(
    token_server: LiveServer, host: str, extra: dict[str, str]
) -> None:
    host = host.format(port=token_server.port)
    health = token_server.request("GET", "/api/v1/health", host=host, headers=extra)
    assert health.status == 200, health
    assert health.json()["auth_required"] is True
    anonymous = token_server.request("GET", "/api/v1/meetings", host=host, headers=extra)
    assert anonymous.status == 401, anonymous
    authorized = token_server.request(
        "GET", "/api/v1/meetings", host=host, headers={**extra, "X-Cras-Token": SYNTHETIC_TOKEN}
    )
    assert authorized.status == 200, authorized
    assert token_server.request("GET", "/", host=host, headers=extra).status == 200
