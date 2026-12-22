"""`GET /api/v1/meetings/{id}/audio`: audio da reuniao para o player, com `Range` (RF-09).

Contrato em `intent/confianca-e-ergonomia-ui/plan.md` §4.3:

- Atras do middleware de sessao (`cras_session` ou `X-Cras-Token`); nada de token na URL.
- `200` completo, `206` para um unico intervalo `bytes=`, `416` fora do arquivo. Sintaxe
  invalida, outra unidade, varios intervalos ou `If-Range` presente: `Range` ignorado (`200`).
- `404` com o envelope padrao para reuniao inexistente, sem audio, arquivo ausente ou caminho
  fora de `audio_root_dir/<id>`. Nunca revela o caminho.
- Sem `ETag`, `Last-Modified` ou nome de arquivo; `no-store`, `nosniff` e CORP `same-origin`.
- Resposta ASGI propria (`AudioBlockResponse`): blocos de 256 KiB, cada um com abrir,
  posicionar, ler e fechar numa thread. Nenhum handle fica aberto durante `await send(...)`,
  entao a exclusao definitiva (LGPD) apaga a pasta mesmo no Windows durante a reproducao.
  A resposta escuta `http.disconnect` e para de ler quando o cliente fecha.
- Log: `meeting_audio_opened` so quando `200`/`206` comeca no byte 0 e
  `meeting_audio_unavailable` no `404` por arquivo ausente ou fora da pasta. Nunca caminho,
  nome de arquivo, token ou o cabecalho `Range`.
"""

from __future__ import annotations

import logging
import os
import re
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path

import anyio
from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.types import Receive, Scope, Send

from cras_atas.config import Settings, get_settings
from cras_atas.db import Database
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.routes.meetings import NOT_FOUND_MESSAGE, ApiError
from cras_atas.schemas import ErrorCode

router = APIRouter(prefix="/api/v1/meetings", tags=["meetings"])
logger = logging.getLogger(f"{LOGGER_NAME}.audio")

BLOCK_SIZE = 256 * 1024
FALLBACK_MIME = "application/octet-stream"
# Um unico intervalo `bytes=a-b`, `bytes=a-` ou `bytes=-n`, com `1*DIGIT` de qualquer tamanho
# (RFC 9110). So digitos ASCII: `\d` aceitaria outros sistemas numericos.
_RANGE_RE = re.compile(r"bytes=([0-9]*)-([0-9]*)", re.IGNORECASE | re.ASCII)
_MIME_RE = re.compile(r"^[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*$", re.IGNORECASE)


@dataclass(frozen=True)
class ByteRange:
    """Intervalo fechado `[start, end]` ja validado contra o tamanho do arquivo."""

    start: int
    end: int


class RangeNotSatisfiable(Exception):
    """`Range` valido, mas fora do arquivo (`416`)."""


def _digits_key(digits: str) -> tuple[int, str]:
    """Chave de ordem de um numero decimal sem converte-lo: sem zeros a esquerda, mais digitos
    e maior; com o mesmo tamanho, a ordem do texto e a numerica."""
    significant = digits.lstrip("0") or "0"
    return len(significant), significant


def _bounded_int(digits: str, limit: int) -> int:
    """`min(int(digits), limit)` sem `int()` de numero gigante, que levanta `ValueError` acima
    de 4.300 digitos e viraria `500`. So converte quando cabe em `limit`."""
    significant = digits.lstrip("0") or "0"
    if len(significant) > len(str(limit)):
        return limit
    return min(int(significant), limit)


def parse_range(header: str | None, size: int) -> ByteRange | None:
    """`None` = responder o arquivo inteiro (`200`). Levanta `RangeNotSatisfiable` (`416`).

    O tamanho do numero nao invalida o intervalo: `a` alem do fim e `416`, `b` alem do fim e
    cortado e `-n` com `n > N` devolve o arquivo inteiro, sem converter numeros gigantes.
    """
    if header is None:
        return None
    match = _RANGE_RE.fullmatch(header.strip())
    if match is None:
        return None  # outra unidade, varios intervalos ou sintaxe invalida
    first, last = match.group(1), match.group(2)
    if not first and not last:
        return None
    if not first:  # sufixo `bytes=-n`
        suffix = _bounded_int(last, size)
        if suffix == 0:  # `bytes=-0` ou arquivo vazio
            raise RangeNotSatisfiable
        return ByteRange(size - suffix, size - 1)
    if last and _digits_key(last) < _digits_key(first):
        return None  # `b < a`: sintaxe invalida, ignora
    start = _bounded_int(first, size)
    if start >= size:
        raise RangeNotSatisfiable
    end = _bounded_int(last, size - 1) if last else size - 1
    return ByteRange(start, end)


def _read_block(path: Path, offset: int, size: int) -> bytes:
    """Abre, posiciona, le e fecha. Roda numa thread; `b""` se o arquivo sumiu ou encolheu."""
    try:
        with path.open("rb") as handle:
            handle.seek(offset)
            return handle.read(size)
    except OSError:
        return b""


class AudioBlockResponse(Response):
    """Envia `[start, start + length)` em blocos sem manter o arquivo aberto entre eles."""

    def __init__(
        self,
        path: Path,
        start: int,
        length: int,
        *,
        status_code: int,
        headers: dict[str, str],
        media_type: str,
    ) -> None:
        self.path = path
        self.start = start
        self.length = length
        self.status_code = status_code
        self.media_type = media_type
        self.background = None
        self.body = b""
        self.init_headers({**headers, "Content-Length": str(length)})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async with anyio.create_task_group() as task_group:

            async def watch_disconnect() -> None:
                while (await receive())["type"] != "http.disconnect":
                    pass
                task_group.cancel_scope.cancel()

            task_group.start_soon(watch_disconnect)
            await self._send_blocks(send)
            task_group.cancel_scope.cancel()

    async def _send_blocks(self, send: Send) -> None:
        await send(
            {"type": "http.response.start", "status": self.status_code, "headers": self.raw_headers}
        )
        if self.length == 0:
            await send({"type": "http.response.body", "body": b"", "more_body": False})
            return
        offset = self.start
        remaining = self.length
        while remaining > 0:
            block = await run_in_threadpool(
                _read_block, self.path, offset, min(BLOCK_SIZE, remaining)
            )
            if not block:
                # Arquivo apagado (exclusao definitiva) ou truncado no meio: encerra sem o
                # ultimo corpo. O servidor registra so uma linha generica, sem caminho nem id.
                return
            offset += len(block)
            remaining -= len(block)
            await send(
                {"type": "http.response.body", "body": block, "more_body": remaining > 0}
            )


def _settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


def _db(request: Request) -> Database:
    return request.app.state.db


def _not_found() -> ApiError:
    return ApiError(404, ErrorCode.NOT_FOUND, NOT_FOUND_MESSAGE)


def _unavailable(meeting_id: str) -> ApiError:
    log_event(logger, "meeting_audio_unavailable", meeting_id=meeting_id)
    return _not_found()


def _is_uuid(value: str) -> bool:
    """So a forma canonica `8-4-4-4-12` (o nome da pasta); nada de `{}`, `urn:` ou sem hifen."""
    try:
        return str(uuid.UUID(value)) == value.lower()
    except ValueError:
        return False


def _audio_headers(audio_mime: str) -> dict[str, str]:
    return {
        # `fullmatch`: com `match`, o `$` aceitaria um `\n` no fim (`"audio/webm\n"`).
        "Content-Type": audio_mime if _MIME_RE.fullmatch(audio_mime or "") else FALLBACK_MIME,
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Disposition": "inline",
    }


def _resolve_audio(settings: Settings, meeting_id: str, audio_path: str) -> tuple[Path, int]:
    """Caminho confinado a `audio_root_dir/<id>` e tamanho atual. `OSError`/`ValueError` = 404."""
    root = (settings.audio_root_dir / meeting_id.lower()).resolve()
    resolved = Path(audio_path).resolve()
    if resolved == root or not resolved.is_relative_to(root):
        raise ValueError("fora da pasta da reuniao")
    info = os.stat(resolved)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("nao e arquivo")
    return resolved, info.st_size


@router.get("/{meeting_id}/audio", response_class=Response)
def get_meeting_audio(meeting_id: str, request: Request) -> Response:
    """Audio original da reuniao, inteiro (`200`) ou um intervalo (`206`)."""
    if not _is_uuid(meeting_id):
        raise _not_found()
    record = _db(request).get_meeting_record(meeting_id)
    if record is None or not record.get("audio_path"):
        raise _not_found()
    try:
        path, size = _resolve_audio(_settings(request), meeting_id, str(record["audio_path"]))
    except (OSError, ValueError):
        raise _unavailable(meeting_id) from None

    headers = _audio_headers(str(record.get("audio_mime") or ""))
    range_header = request.headers.get("range")
    if request.headers.get("if-range") is not None:
        range_header = None  # sem validadores (`ETag`/`Last-Modified`): sempre o arquivo todo
    try:
        byte_range = parse_range(range_header, size)
    except RangeNotSatisfiable:
        return Response(
            status_code=416,
            headers={**headers, "Content-Range": f"bytes */{size}", "Content-Length": "0"},
        )

    if byte_range is None:
        status_code, start, length = 200, 0, size
    else:
        status_code, start = 206, byte_range.start
        length = byte_range.end - byte_range.start + 1
        headers["Content-Range"] = f"bytes {byte_range.start}-{byte_range.end}/{size}"
    if start == 0:
        log_event(logger, "meeting_audio_opened", meeting_id=meeting_id, status_code=status_code)
    return AudioBlockResponse(
        path,
        start,
        length,
        status_code=status_code,
        headers=headers,
        media_type=headers["Content-Type"],
    )
