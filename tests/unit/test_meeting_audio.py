"""Onda 3 / B2 (RF-09, CA-46.1, CA-46.4): `GET /api/v1/meetings/{id}/audio` com `Range`.

Contrato em `intent/confianca-e-ergonomia-ui/plan.md` §4.3 e testes em §5.1. Somente bytes
sinteticos gerados aqui (nenhum audio real). Os testes de exclusao, desconexao e log sobem um
uvicorn real em `127.0.0.1` numa porta efemera, como em producao (`--no-access-log`).
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import socket
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import anyio
import httpx
import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient

import cras_atas.routes.meeting_audio as audio_module
from cras_atas.auth import SESSION_COOKIE_NAME, TOKEN_HEADER_NAME
from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.main import create_app
from cras_atas.routes.meeting_audio import BLOCK_SIZE, AudioBlockResponse
from cras_atas.schemas import MeetingSourceType

API = "/api/v1/meetings"
AUDIO_MIME = "audio/webm"
FIXED_HEADERS = {
    "content-type": AUDIO_MIME,
    "accept-ranges": "bytes",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "cross-origin-resource-policy": "same-origin",
    "content-disposition": "inline",
}
FORBIDDEN_HEADERS = ("etag", "last-modified")


def _pattern(size: int) -> bytes:
    """Bytes sinteticos nao repetitivos o bastante para detectar deslocamento errado."""
    block = bytes((i * 7 + i // 256) % 256 for i in range(4096))
    return (block * (size // len(block) + 1))[:size]


@dataclass
class AudioMeeting:
    meeting_id: str
    path: Path
    content: bytes


@pytest.fixture
def add_audio_meeting(
    db: Database, settings: Settings
) -> Callable[..., AudioMeeting]:
    def _add(
        content: bytes = b"",
        *,
        size: int | None = None,
        audio_path: str | None = None,
        file_name: str | None = None,
        meeting_id: str | None = None,
        audio_mime: str = AUDIO_MIME,
    ) -> AudioMeeting:
        meeting_id = meeting_id or str(uuid.uuid4())
        folder = settings.audio_root_dir / meeting_id
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (file_name or f"{uuid.uuid4()}.webm")
        if size is not None:
            with path.open("wb") as handle:
                handle.truncate(size)
        else:
            path.write_bytes(content)
        db.create_meeting(
            meeting_id=meeting_id,
            title="Reuniao sintetica de audio",
            source_type=MeetingSourceType.UPLOAD,
            audio_path=str(path) if audio_path is None else audio_path,
            audio_mime=audio_mime,
            audio_bytes=path.stat().st_size,
            consent_confirmed_at=None,
            expected_speakers=None,
        )
        return AudioMeeting(meeting_id, path, content)

    return _add


@pytest.fixture
def client(settings: Settings, db: Database) -> TestClient:
    return TestClient(create_app(settings, configure_logging=False, frontend_dir=None))


def _assert_fixed_headers(response: httpx.Response) -> None:
    for name, value in FIXED_HEADERS.items():
        assert response.headers.get(name) == value, (name, response.headers.get(name))
    for name in FORBIDDEN_HEADERS:
        assert name not in response.headers, name
    assert "filename" not in response.headers.get("content-disposition", "")


def _assert_not_found(response: httpx.Response, *secrets_: str) -> None:
    assert response.status_code == 404, response.text
    assert response.json() == {
        "error": {"code": "not_found", "message": "Reuniao nao encontrada."}
    }
    for value in secrets_:
        assert value not in response.text


# --- Captura de logs ------------------------------------------------------------------------


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)

    def texts(self) -> list[str]:
        out = []
        for record in self.records:
            fields = getattr(record, "cras_fields", {})
            out.append(
                f"{record.name} {record.levelname} {record.getMessage()} "
                f"{json.dumps(fields, default=str)} {record.exc_text or ''}"
            )
        return out

    def events(self, name: str) -> list[logging.LogRecord]:
        return [r for r in self.records if r.getMessage() == name]


@pytest.fixture
def log_capture() -> Iterator[_ListHandler]:
    handler = _ListHandler()
    loggers = [logging.getLogger(name) for name in ("cras_atas", "uvicorn", "uvicorn.error",
                                                    "uvicorn.access")]
    saved = [(lg, lg.level, lg.propagate) for lg in loggers]
    for lg in loggers:
        lg.setLevel(logging.INFO)
        lg.addHandler(handler)
        lg.propagate = False
    yield handler
    for lg, level, propagate in saved:
        lg.removeHandler(handler)
        lg.setLevel(level)
        lg.propagate = propagate


# --- uvicorn real em loopback ---------------------------------------------------------------


@dataclass
class LiveServer:
    base_url: str
    server: uvicorn.Server
    thread: threading.Thread


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def live_server() -> Iterator[Callable[[FastAPI], LiveServer]]:
    started: list[LiveServer] = []

    def _start(app: FastAPI) -> LiveServer:
        port = _free_port()
        config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="info",
                                log_config=None, access_log=False, lifespan="on")
        server = uvicorn.Server(config)
        thread = threading.Thread(target=server.run, name="b2-uvicorn", daemon=True)
        thread.start()
        deadline = time.monotonic() + 30
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "uvicorn nao iniciou"
            time.sleep(0.05)
        live = LiveServer(f"http://127.0.0.1:{port}", server, thread)
        started.append(live)
        return live

    yield _start
    for live in started:
        live.server.should_exit = True
        live.thread.join(timeout=30)
        assert not live.thread.is_alive(), "uvicorn nao encerrou"


def _wait_stable(read_count: Callable[[], int], timeout: float = 10.0) -> int:
    """Espera o contador parar de subir por 0,5 s (resposta encerrada ou parada)."""
    deadline = time.monotonic() + timeout
    last, since = read_count(), time.monotonic()
    while time.monotonic() < deadline:
        time.sleep(0.05)
        current = read_count()
        if current != last:
            last, since = current, time.monotonic()
        elif time.monotonic() - since >= 0.5:
            break
    return last


# --- RF-09 / CA-46.1: Range ------------------------------------------------------------------


def test_full_file_200_and_headers(client: TestClient, add_audio_meeting: Any) -> None:
    content = _pattern(BLOCK_SIZE * 2 + 123)  # 3 blocos, o ultimo parcial
    meeting = add_audio_meeting(content)
    response = client.get(f"{API}/{meeting.meeting_id}/audio")
    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-length"] == str(len(content))
    assert "content-range" not in response.headers
    _assert_fixed_headers(response)
    assert meeting.path.name not in str(response.headers)


def test_valid_ranges_206(client: TestClient, add_audio_meeting: Any) -> None:
    content = _pattern(BLOCK_SIZE + 5000)
    size = len(content)
    meeting = add_audio_meeting(content)
    url = f"{API}/{meeting.meeting_id}/audio"
    cases = {
        "bytes=0-0": (0, 0),
        "bytes=100-299": (100, 299),
        f"bytes={BLOCK_SIZE - 10}-{BLOCK_SIZE + 10}": (BLOCK_SIZE - 10, BLOCK_SIZE + 10),
        "bytes=4096-": (4096, size - 1),
        "bytes=-500": (size - 500, size - 1),
        f"bytes=-{size * 3}": (0, size - 1),
        f"bytes=1000-{size * 10}": (1000, size - 1),
        f"bytes={size - 1}-{size - 1}": (size - 1, size - 1),
        " BYTES=10-19 ": (10, 19),
        # O tamanho do numero nao invalida o intervalo (RFC 9110 `1*DIGIT`).
        "bytes=00000000000000000000-": (0, size - 1),
        "bytes=0-00000000000000000005": (0, 5),
        "bytes=0-" + "9" * 20: (0, size - 1),
        "bytes=-" + "9" * 20: (0, size - 1),
        # Acima do limite de 4.300 digitos do `int()`: segue a tabela, nunca `500`.
        "bytes=0-" + "9" * 5000: (0, size - 1),
        "bytes=-" + "9" * 5000: (0, size - 1),
        "bytes=" + "0" * 5000 + "7-" + "0" * 5000 + "9": (7, 9),
        "bytes=10-" + "0" * 4999 + "1" + "0" * 4: (10, 10_000),
    }
    for header, (start, end) in cases.items():
        response = client.get(url, headers={"Range": header})
        assert response.status_code == 206, header
        assert response.content == content[start:end + 1], header
        assert response.headers["content-range"] == f"bytes {start}-{end}/{size}", header
        assert response.headers["content-length"] == str(end - start + 1), header
        _assert_fixed_headers(response)


def test_range_outside_file_416(client: TestClient, add_audio_meeting: Any) -> None:
    content = _pattern(1000)
    meeting = add_audio_meeting(content)
    url = f"{API}/{meeting.meeting_id}/audio"
    huge = (
        "bytes=" + "9" * 20 + "-",
        "bytes=" + "9" * 5000 + "-",
        "bytes=" + "9" * 5000 + "-" + "9" * 5001,
        "bytes=" + "0" * 5000 + "1000-",
        "bytes=-" + "0" * 5000,
    )
    for header in ("bytes=1000-", "bytes=1000-2000", "bytes=5000-6000", "bytes=-0", *huge):
        response = client.get(url, headers={"Range": header})
        assert response.status_code == 416, header
        assert response.content == b"", header
        assert response.headers["content-range"] == "bytes */1000", header
        assert response.headers["content-length"] == "0", header
        _assert_fixed_headers(response)

    empty = add_audio_meeting(b"")
    empty_url = f"{API}/{empty.meeting_id}/audio"
    for header in ("bytes=0-", "bytes=0-0", "bytes=-1", "bytes=-" + "9" * 5000):
        response = client.get(empty_url, headers={"Range": header})
        assert response.status_code == 416, header
        assert response.headers["content-range"] == "bytes */0", header
        assert response.headers["content-length"] == "0", header
    whole = client.get(empty_url)
    assert whole.status_code == 200
    assert whole.content == b""
    assert whole.headers["content-length"] == "0"


def test_invalid_multi_or_if_range_returns_full_200(
    client: TestClient, add_audio_meeting: Any
) -> None:
    content = _pattern(3000)
    meeting = add_audio_meeting(content)
    url = f"{API}/{meeting.meeting_id}/audio"
    ignored = (
        "bytes=abc",
        "bytes=-",
        "bytes=10",
        "bytes=20-10",
        "bytes=0-1,5-9",
        "bytes=0-1, 5-9",
        "items=0-10",
        "bytes 0-10",
        "bytes=1-2-3",
        "bytes=" + "9" * 5000 + "-" + "9" * 4999,  # `b < a`, sem converter
        "bytes=" + "9" * 21 + "-" + "9" * 20,
        "",
    )
    for header in ignored:
        response = client.get(url, headers={"Range": header})
        assert response.status_code == 200, header
        assert response.content == content, header
        assert response.headers["content-length"] == str(len(content)), header
        assert "content-range" not in response.headers, header
        _assert_fixed_headers(response)

    # Digitos de outros sistemas numericos nao sao `DIGIT` (o cliente HTTP so envia ASCII).
    assert audio_module.parse_range("bytes=\u0661-\u0662", len(content)) is None
    assert audio_module.parse_range("bytes=-\u0665", len(content)) is None

    for if_range in ('"qualquer-etag"', "Wed, 21 Oct 2026 07:28:00 GMT"):
        response = client.get(url, headers={"Range": "bytes=0-9", "If-Range": if_range})
        assert response.status_code == 200, if_range
        assert response.content == content
        assert "content-range" not in response.headers


# --- RF-09: autenticacao e CORS --------------------------------------------------------------


def _protected_settings(tmp_path: Path, token: str, **extra: Any) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", models_dir=str(tmp_path / "m"),
                    access_token=token, **extra)


def test_audio_without_session_is_401(add_audio_meeting: Any, tmp_path: Path) -> None:
    token = secrets.token_urlsafe(32)
    content = _pattern(5000)
    meeting = add_audio_meeting(content)
    app = create_app(_protected_settings(tmp_path, token), configure_logging=False,
                     frontend_dir=None)
    anonymous = TestClient(app)
    url = f"{API}/{meeting.meeting_id}/audio"
    for headers in ({}, {"Range": "bytes=0-99"}, {TOKEN_HEADER_NAME: "token-ficticio-errado"}):
        response = anonymous.get(url, headers=headers)
        assert response.status_code == 401, headers
        assert response.json()["error"]["code"] == "unauthorized"
        assert content[:64] not in response.content
        assert "content-range" not in response.headers
    # Token na URL nao vale: a rota so aceita cookie ou cabecalho.
    assert anonymous.get(f"{url}?token={token}").status_code == 401
    assert anonymous.get(f"{url}?{TOKEN_HEADER_NAME}={token}").status_code == 401


def test_audio_works_with_cookie_and_with_header(add_audio_meeting: Any, tmp_path: Path) -> None:
    token = secrets.token_urlsafe(32)
    content = _pattern(5000)
    meeting = add_audio_meeting(content)
    app = create_app(_protected_settings(tmp_path, token), configure_logging=False,
                     frontend_dir=None)
    url = f"{API}/{meeting.meeting_id}/audio"

    with_header = TestClient(app)
    response = with_header.get(url, headers={TOKEN_HEADER_NAME: token, "Range": "bytes=10-19"})
    assert response.status_code == 206
    assert response.content == content[10:20]

    phone = TestClient(app)
    paired = phone.post("/api/v1/auth/pair", json={"token": token})
    assert paired.status_code == 200
    assert phone.cookies.get(SESSION_COOKIE_NAME)
    full = phone.get(url)
    assert full.status_code == 200
    assert full.content == content
    _assert_fixed_headers(full)


def test_audio_allows_only_listed_cors_origin(add_audio_meeting: Any, tmp_path: Path) -> None:
    token = secrets.token_urlsafe(32)
    content = _pattern(2000)
    meeting = add_audio_meeting(content)
    settings = _protected_settings(tmp_path, token, cors_origins="https://pwa.example")
    client = TestClient(create_app(settings, configure_logging=False, frontend_dir=None))
    url = f"{API}/{meeting.meeting_id}/audio"
    base = {TOKEN_HEADER_NAME: token, "Range": "bytes=0-99"}

    allowed = client.get(url, headers={**base, "Origin": "https://pwa.example"})
    assert allowed.status_code == 206
    assert allowed.headers.get("access-control-allow-origin") == "https://pwa.example"
    assert allowed.headers.get("access-control-allow-credentials") == "true"
    assert allowed.content == content[:100]

    denied = client.get(url, headers={**base, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers
    assert denied.headers.get("cross-origin-resource-policy") == "same-origin"


# --- RF-09 / CA-46.4: 404 sem revelar caminho ------------------------------------------------


def test_audio_404_when_missing_or_outside_folder(
    client: TestClient,
    add_audio_meeting: Any,
    settings: Settings,
    log_capture: _ListHandler,
) -> None:
    _assert_not_found(client.get(f"{API}/{uuid.uuid4()}/audio"))
    _assert_not_found(client.get(f"{API}/nao-e-uuid/audio"))
    _assert_not_found(client.get(f"{API}/%2E%2E/audio"))

    other = add_audio_meeting(_pattern(100))
    no_path = add_audio_meeting(_pattern(100), audio_path="")
    _assert_not_found(client.get(f"{API}/{no_path.meeting_id}/audio"))
    braced = "{" + other.meeting_id + "}"
    _assert_not_found(client.get(f"{API}/{braced}/audio"))

    missing = add_audio_meeting(_pattern(100))
    missing.path.unlink()
    unavailable: list[tuple[AudioMeeting, str]] = [(missing, "ausente")]

    # Arquivo de outra reuniao, arquivo fora da raiz de audio, `..` e a propria pasta.
    outside_file = settings.data_dir / "fora-da-pasta.webm"
    outside_file.write_bytes(_pattern(100))
    for audio_path in (
        str(other.path),
        str(outside_file),
        str(settings.audio_root_dir / "x" / ".." / other.meeting_id / other.path.name),
    ):
        meeting = add_audio_meeting(_pattern(100), audio_path=audio_path)
        unavailable.append((meeting, "fora"))
    folder_itself = add_audio_meeting(_pattern(100))
    unavailable.append(
        (add_audio_meeting(_pattern(100), audio_path=str(folder_itself.path.parent)), "pasta")
    )
    # Pasta irma com o mesmo prefixo do id: `startswith` no lugar de `is_relative_to` aceitaria.
    sibling_id = str(uuid.uuid4())
    sibling = settings.audio_root_dir / f"{sibling_id}-outra" / "arquivo.webm"
    sibling.parent.mkdir(parents=True)
    sibling.write_bytes(_pattern(100))
    unavailable.append(
        (add_audio_meeting(_pattern(100), meeting_id=sibling_id, audio_path=str(sibling)),
         "irma")
    )
    escape = add_audio_meeting(_pattern(100))
    escape_path = settings.audio_root_dir / escape.meeting_id / ".." / other.meeting_id
    unavailable.append(
        (add_audio_meeting(_pattern(100),
                           audio_path=str(escape_path / other.path.name)), "escape")
    )

    log_capture.records.clear()
    for meeting, _why in unavailable:
        record = Database(settings.db_path).get_meeting_record(meeting.meeting_id)
        assert record is not None
        response = client.get(f"{API}/{meeting.meeting_id}/audio", headers={"Range": "bytes=0-"})
        _assert_not_found(response, str(settings.data_dir), str(record["audio_path"]),
                          Path(str(record["audio_path"])).name)
        assert "content-range" not in response.headers
    events = log_capture.events("meeting_audio_unavailable")
    assert [r.cras_fields for r in events] == [  # type: ignore[attr-defined]
        {"meeting_id": meeting.meeting_id} for meeting, _ in unavailable
    ]
    joined = "\n".join(log_capture.texts())
    assert str(settings.data_dir) not in joined
    assert "webm" not in joined


def test_stored_mime_is_sanitized(client: TestClient, add_audio_meeting: Any) -> None:
    content = _pattern(1000)
    valid = add_audio_meeting(content, audio_mime="audio/mp4")
    response = client.get(f"{API}/{valid.meeting_id}/audio")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mp4"

    for stored in (
        "audio/webm\r\nX-Injetado: 1",
        "audio/webm\nX-Injetado: 1",
        "audio/webm; codecs=opus",
        "text/html<script>",
        "audio",
        "",
    ):
        meeting = add_audio_meeting(content, audio_mime=stored)
        url = f"{API}/{meeting.meeting_id}/audio"
        for header, status in ((None, 200), ("bytes=0-9", 206), ("bytes=5000-", 416)):
            headers = {"Range": header} if header else {}
            response = client.get(url, headers=headers)
            assert response.status_code == status, (stored, header)
            assert response.headers["content-type"] == "application/octet-stream", stored
            assert "x-injetado" not in response.headers, stored
            assert response.headers["x-content-type-options"] == "nosniff"


def test_stored_mime_with_trailing_newline_falls_back(
    client: TestClient, add_audio_meeting: Any
) -> None:
    """`$` com `re.match` aceita um `\\n` no fim: `"audio/webm\\n"` nao pode ir ao cabecalho."""
    stored = "audio/webm\n"
    assert audio_module._audio_headers(stored)["Content-Type"] == "application/octet-stream"
    content = _pattern(1000)
    meeting = add_audio_meeting(content, audio_mime=stored)
    url = f"{API}/{meeting.meeting_id}/audio"
    for header, status in ((None, 200), ("bytes=0-9", 206), ("bytes=5000-", 416)):
        response = client.get(url, headers={"Range": header} if header else {})
        assert response.status_code == status, header
        assert response.headers["content-type"] == "application/octet-stream", header
        assert response.headers["x-content-type-options"] == "nosniff"


# --- Nenhum handle aberto durante `send` -----------------------------------------------------


def test_no_file_handle_is_open_while_sending(tmp_path: Path) -> None:
    """Durante cada `await send(...)` o arquivo pode ser renomeado (no Windows, falharia com
    handle aberto) e no ultimo bloco ja foi apagado de vez: a resposta para sem erro."""
    path = tmp_path / "audio-sintetico.webm"
    content = _pattern(BLOCK_SIZE * 3 + 10)
    path.write_bytes(content)
    response = AudioBlockResponse(path, 0, len(content), status_code=200,
                                  headers={"Content-Type": AUDIO_MIME}, media_type=AUDIO_MIME)
    bodies: list[bytes] = []
    renames = 0

    async def receive() -> dict[str, Any]:
        await anyio.sleep_forever()
        return {"type": "http.disconnect"}  # pragma: no cover

    async def send(message: dict[str, Any]) -> None:
        nonlocal renames
        if message["type"] != "http.response.body":
            return
        bodies.append(message["body"])
        moved = path.with_suffix(".tmp")
        os.replace(path, moved)  # PermissionError no Windows se houvesse handle aberto
        os.replace(moved, path)
        renames += 1
        if len(bodies) == 2:
            path.unlink()  # exclusao definitiva no meio da leitura

    anyio.run(response, {"type": "http"}, receive, send)
    assert renames == 2
    assert b"".join(bodies) == content[: BLOCK_SIZE * 2]
    assert not path.exists()


# --- uvicorn real: log, exclusao durante a leitura e desconexao ------------------------------


def test_logs_have_no_path_token_or_per_range_event(
    add_audio_meeting: Any, tmp_path: Path, live_server: Any, log_capture: _ListHandler
) -> None:
    token = secrets.token_urlsafe(32)
    content = _pattern(BLOCK_SIZE * 2)
    meeting = add_audio_meeting(content)
    settings = _protected_settings(tmp_path, token)
    live = live_server(create_app(settings, configure_logging=False, frontend_dir=None))
    url = f"{live.base_url}{API}/{meeting.meeting_id}/audio"
    log_capture.records.clear()
    size = len(content)
    with httpx.Client(headers={TOKEN_HEADER_NAME: token}, timeout=30) as http:
        first = http.get(url, headers={"Range": "bytes=0-"})
        middle = http.get(url, headers={"Range": f"bytes={size // 2}-{size // 2 + 999}"})
        end = http.get(url, headers={"Range": "bytes=-100"})
    assert (first.status_code, middle.status_code, end.status_code) == (206, 206, 206)
    assert first.content == content
    assert middle.content == content[size // 2: size // 2 + 1000]
    assert end.content == content[-100:]

    opened = log_capture.events("meeting_audio_opened")
    assert [r.cras_fields for r in opened] == [  # type: ignore[attr-defined]
        {"meeting_id": meeting.meeting_id, "status_code": 206}
    ]
    texts = log_capture.texts()
    assert sum(meeting.meeting_id in text for text in texts) == 1, texts
    joined = "\n".join(texts)
    for forbidden in (token, str(meeting.path), meeting.path.name, str(tmp_path), "bytes=",
                      f"{size // 2}-", "Range", "range"):
        assert forbidden not in joined, forbidden
    assert not [r for r in log_capture.records if r.exc_info or r.levelno >= logging.ERROR]


def test_hard_delete_while_audio_is_being_read(
    add_audio_meeting: Any,
    settings: Settings,
    live_server: Any,
    log_capture: _ListHandler,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LGPD no Windows: `DELETE` com o player no meio do arquivo apaga a pasta de audio."""
    size = 40 * 1024 * 1024
    meeting = add_audio_meeting(size=size)
    folder = meeting.path.parent
    reads: list[int] = []
    original = audio_module._read_block

    def counting_read(path: Path, offset: int, length: int) -> bytes:
        block = original(path, offset, length)
        reads.append(len(block))
        return block

    monkeypatch.setattr(audio_module, "_read_block", counting_read)
    live = live_server(create_app(settings, configure_logging=False, frontend_dir=None))
    url = f"{live.base_url}{API}/{meeting.meeting_id}"

    with httpx.Client(timeout=30) as player, httpx.Client(timeout=60) as admin:
        with player.stream("GET", f"{url}/audio") as stream:
            assert stream.status_code == 200
            received = 0
            for chunk in stream.iter_raw():
                received += len(chunk)
                if received >= 2 * BLOCK_SIZE:
                    break  # o player pausa: conexao aberta, servidor esperando para enviar
            read_before_delete = _wait_stable(lambda: len(reads))
            # A resposta esta no meio do arquivo (contrapressao do TCP), nao terminou.
            assert 1 <= read_before_delete < size // BLOCK_SIZE, read_before_delete
            started = time.monotonic()
            deleted = admin.delete(url)
            elapsed = time.monotonic() - started
            assert deleted.status_code == 204, deleted.text
            assert not folder.exists()
            assert not meeting.path.exists()
        # O player fecha; a leitura seguinte (se houver) acha o arquivo apagado e para.
        assert sum(reads) < size
        assert admin.get(f"{url}/audio").status_code == 404
        assert admin.get(url).status_code == 404

    assert elapsed < 5, elapsed
    deleted_events = log_capture.events("meeting_deleted")
    assert [r.cras_fields["status"] for r in deleted_events] == ["deleted"]  # type: ignore[attr-defined]
    joined = "\n".join(log_capture.texts())
    assert "deleted_audio_cleanup_pending" not in joined
    assert "Traceback" not in joined
    assert "Exception in ASGI application" not in joined
    assert not [r for r in log_capture.records if r.exc_info]
    assert str(settings.data_dir) not in joined


def test_client_disconnect_stops_reading(
    add_audio_meeting: Any,
    settings: Settings,
    live_server: Any,
    log_capture: _ListHandler,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    size = 100 * 1024 * 1024
    total_blocks = size // BLOCK_SIZE
    meeting = add_audio_meeting(size=size)
    reads: list[int] = []
    lock = threading.Lock()
    original = audio_module._read_block

    def counting_read(path: Path, offset: int, length: int) -> bytes:
        with lock:
            reads.append(offset)
        return original(path, offset, length)

    monkeypatch.setattr(audio_module, "_read_block", counting_read)
    live = live_server(create_app(settings, configure_logging=False, frontend_dir=None))

    url = f"{live.base_url}{API}/{meeting.meeting_id}/audio"
    # Sair do `with` sem ler tudo fecha a conexao: o servidor recebe `http.disconnect`.
    with httpx.Client(timeout=30) as player, player.stream("GET", url) as stream:
        assert stream.status_code == 200
        assert stream.headers["content-length"] == str(size)
        next(stream.iter_raw())

    blocks_read = _wait_stable(lambda: len(reads))
    time.sleep(0.5)
    assert len(reads) == blocks_read
    assert blocks_read < total_blocks * 0.10, (blocks_read, total_blocks)
    joined = "\n".join(log_capture.texts())
    assert "Traceback" not in joined
    assert not [r for r in log_capture.records if r.exc_info]
    # O arquivo nao ficou preso: pode ser apagado logo em seguida.
    meeting.path.unlink()
    assert not meeting.path.exists()
