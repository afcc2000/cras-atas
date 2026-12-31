"""Rotas `/api/v1/meetings/*` (RF-01..RF-10). Protegidas pelo token quando configurado (RNF-02).

Erros sempre no envelope `{"error": {"code", "message"}}` via `ApiError` (handler em `main.py`).
Nenhuma resposta expoe `audio_path`, caminhos locais, segredos ou stderr do FFmpeg.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import threading
import time
import unicodedata
import uuid
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Body, File, Form, Query, Request, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from cras_atas.config import Settings, get_settings
from cras_atas.db import (
    AiEpochChangedError,
    Database,
    DatabaseError,
    MinutesChangedError,
    MinutesNotReadyError,
    UnknownSpeakerError,
)
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.schemas import (
    ACTIVE_STATUSES,
    AI_HTTP_ERRORS,
    AIStatus,
    ASRProvider,
    ErrorCode,
    ExportFormat,
    MeetingDetailResponse,
    MeetingListResponse,
    MeetingSourceType,
    MeetingStatus,
    MeetingStatusOut,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesPatchResponse,
    MinutesProvider,
    MinutesRegenerateRequest,
    MinutesRegenerateResponse,
    ReprocessRequest,
    ReprocessResponse,
    SpeakersPatchRequest,
    SpeakersPatchResponse,
)
from cras_atas.services.ai.contracts import AiBusyError, AiCancelledError, ConnectorError
from cras_atas.services.ai.runtime import AiRuntime
from cras_atas.services.ai.settings import is_managed_by_env
from cras_atas.services.audio import AudioValidationError, save_uploaded_audio
from cras_atas.services.export import (
    render_minutes_json,
    render_minutes_markdown,
    render_transcript_json,
    render_transcript_markdown,
    safe_export_filename,
    safe_transcript_filename,
)
from cras_atas.services.worker import MeetingWorker

router = APIRouter(prefix="/api/v1/meetings", tags=["meetings"])
logger = logging.getLogger(f"{LOGGER_NAME}.api")

TITLE_MAX_LENGTH = 200
TITLE_FORM_MAX_LENGTH = 1000
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")

NOT_FOUND_MESSAGE = "Reuniao nao encontrada."
CONSENT_REQUIRED_MESSAGE = (
    "Confirme que todos os presentes foram avisados sobre a gravacao antes de enviar."
)
ALREADY_PROCESSING_MESSAGE = "Esta reuniao ja esta em processamento."
MINUTES_EDITED_MESSAGE = (
    "A ata tem edicoes manuais. Confirme a regeneracao para substituir as edicoes."
)
MINUTES_NOT_READY_MESSAGE = "A ata ainda nao esta pronta para esta reuniao."
# Regeneracao (plano 4.7): a reuniao excluida e conferida no banco no maximo a cada 0,2 s.
DELETION_POLL_SEC = 0.2


class ApiError(Exception):
    """Erro de negocio convertido no envelope padrao pelo handler de `main.py`."""

    def __init__(self, status_code: int, code: ErrorCode | str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = str(code)
        self.message = message


# --- Dependencias do app ------------------------------------------------------------------


def _settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


def _db(request: Request) -> Database:
    return request.app.state.db


def _worker(request: Request) -> MeetingWorker:
    return request.app.state.worker


def _ai_runtime(request: Request) -> AiRuntime | None:
    return getattr(request.app.state, "ai_runtime", None)


def _not_found() -> ApiError:
    return ApiError(404, ErrorCode.NOT_FOUND, NOT_FOUND_MESSAGE)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def clean_title(raw: str | None, now: datetime | None = None) -> str:
    """Titulo sem caracteres de controle, ate 200 chars; padrao `Reuniao de dd/mm/aaaa hh:mm`."""
    text = _WHITESPACE.sub(" ", _CONTROL_CHARS.sub(" ", raw or "")).strip()
    if not text:
        moment = now or datetime.now().astimezone()
        text = f"Reunião de {moment:%d/%m/%Y %H:%M}"
    return text[:TITLE_MAX_LENGTH].rstrip()


def content_disposition(filename: str) -> str:
    """`attachment` com fallback ASCII e `filename*` UTF-8 (RFC 6266/5987)."""
    ascii_name = (
        unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode("ascii")
    )
    ascii_name = re.sub(r"[^A-Za-z0-9._-]", "-", ascii_name).strip("-.") or "ata"
    if "." not in ascii_name:
        ascii_name = f"{ascii_name}.{filename.rsplit('.', 1)[-1]}"
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"


# --- Criacao e listagem ----------------------------------------------------------------------


@router.post("", status_code=201, response_model=MeetingSummaryOut)
async def create_meeting(
    request: Request,
    response: Response,
    audio: Annotated[UploadFile, File()],
    source_type: Annotated[MeetingSourceType, Form()],
    title: Annotated[str | None, Form(max_length=TITLE_FORM_MAX_LENGTH)] = None,
    consent_confirmed: Annotated[bool, Form()] = False,
    expected_speakers: Annotated[int | None, Form(ge=1, le=20)] = None,
    asr_provider: Annotated[ASRProvider | None, Form()] = None,
) -> MeetingSummaryOut:
    """RF-01/RF-02/RF-03: recebe o audio, registra a reuniao e enfileira o processamento.

    `asr_provider` e opcional (default `CRAS_ASR_PROVIDER`); valor invalido vira `400
    validation_error` antes de qualquer escrita em disco.
    """
    settings = _settings(request)
    resolved_provider = asr_provider or ASRProvider(settings.asr_provider)
    db = _db(request)
    worker = _worker(request)

    # SEC-07: gravacao presencial exige aviso previo confirmado, antes de tocar no disco.
    if source_type == MeetingSourceType.RECORDING and not consent_confirmed:
        raise ApiError(400, ErrorCode.CONSENT_REQUIRED, CONSENT_REQUIRED_MESSAGE)
    consent_confirmed_at = (
        datetime.now().astimezone().isoformat(timespec="seconds") if consent_confirmed else None
    )

    meeting_id = str(uuid.uuid4())
    try:
        audio_path, audio_mime, audio_bytes = await save_uploaded_audio(
            audio, meeting_id, settings.audio_root_dir, settings.max_upload_bytes
        )
    except AudioValidationError as exc:
        status = 413 if exc.code == ErrorCode.FILE_TOO_LARGE else 400
        log_event(logger, "upload_rejected", logging.WARNING, error_code=str(exc.code),
                  status_code=status)
        raise ApiError(status, exc.code, str(exc)) from None
    finally:
        await audio.close()

    try:
        meeting = await run_in_threadpool(
            db.create_meeting,
            meeting_id=meeting_id,
            title=clean_title(title),
            source_type=source_type,
            audio_path=str(audio_path),
            audio_mime=audio_mime,
            audio_bytes=audio_bytes,
            consent_confirmed_at=consent_confirmed_at,
            expected_speakers=expected_speakers,
            asr_provider=resolved_provider,
        )
    except Exception:
        worker.remove_audio_dir(meeting_id)
        raise

    worker.submit(meeting_id, ai_runtime=_ai_runtime(request))
    log_event(logger, "meeting_created", meeting_id=meeting_id, audio_bytes=audio_bytes,
              audio_mime=audio_mime, status=str(meeting.status),
              asr_provider=str(resolved_provider))
    _no_store(response)
    return meeting


@router.get("", response_model=MeetingListResponse)
def list_meetings(
    request: Request,
    response: Response,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MeetingListResponse:
    """RF-10: historico com busca por titulo/data, mais recentes primeiro."""
    _no_store(response)
    return _db(request).list_meetings(q=q, limit=limit, offset=offset)


# --- Detalhe e status ------------------------------------------------------------------------


@router.get("/{meeting_id}", response_model=MeetingDetailResponse)
def get_meeting(meeting_id: str, request: Request, response: Response) -> MeetingDetailResponse:
    detail = _db(request).get_meeting_detail(meeting_id)
    if detail is None:
        raise _not_found()
    _no_store(response)
    return detail


@router.get("/{meeting_id}/status", response_model=MeetingStatusOut)
def get_meeting_status(meeting_id: str, request: Request, response: Response) -> MeetingStatusOut:
    """RF-04: polling leve do progresso. RF-06: `eta` vem da memoria do worker, sem outra
    consulta ao banco."""
    status = _db(request).get_meeting_status(meeting_id)
    if status is None:
        raise _not_found()
    _no_store(response)
    return status.model_copy(update={"eta": _worker(request).eta_for(meeting_id, status.status)})


@router.post("/{meeting_id}/seen", status_code=204, response_class=Response)
def mark_meeting_seen(meeting_id: str, request: Request) -> Response:
    """RF-07: o resultado foi aberto. Idempotente; nao altera `updated_at`."""
    changed = _db(request).clear_result_unseen(meeting_id)
    if changed is None:
        raise _not_found()
    if changed:
        log_event(logger, "meeting_seen", meeting_id=meeting_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/{meeting_id}/reprocess", status_code=202, response_model=ReprocessResponse)
def reprocess_meeting(
    meeting_id: str,
    request: Request,
    response: Response,
    payload: Annotated[ReprocessRequest | None, Body()] = None,
) -> ReprocessResponse:
    """RF-04: reprocessa a partir do audio bruto preservado (`409` se ja em processamento).

    `asr_provider` ausente/`null` preserva o motor atual da reuniao; um valor troca o motor.
    """
    db = _db(request)
    worker = _worker(request)
    expected_speakers = payload.expected_speakers if payload is not None else None
    asr_provider = payload.asr_provider if payload is not None else None
    reset_expected_speakers = (
        payload.reset_expected_speakers if payload is not None else False
    )
    with worker.submission_lock:
        current = db.get_meeting_status(meeting_id)
        if current is None:
            raise _not_found()
        if current.status in ACTIVE_STATUSES or worker.is_active(meeting_id):
            raise ApiError(409, ErrorCode.ALREADY_PROCESSING, ALREADY_PROCESSING_MESSAGE)
        meeting = db.prepare_reprocess(
            meeting_id,
            expected_speakers,
            asr_provider=asr_provider,
            reset_expected_speakers=reset_expected_speakers,
        )
        if meeting is None:
            raise _not_found()
        worker.submit(meeting_id, ai_runtime=_ai_runtime(request))
    log_event(logger, "meeting_reprocess_requested", meeting_id=meeting_id,
              status=str(meeting.status), asr_provider=str(meeting.asr_provider))
    _no_store(response)
    return ReprocessResponse(id=meeting.id, status=MeetingStatus.RECEIVED)


# --- Edicao ----------------------------------------------------------------------------------


@router.patch("/{meeting_id}/speakers", response_model=SpeakersPatchResponse)
def rename_speakers(
    meeting_id: str, payload: SpeakersPatchRequest, request: Request, response: Response
) -> SpeakersPatchResponse:
    """RF-06: renomeacao global e transacional (segmentos + ata)."""
    try:
        result = _db(request).update_speakers_and_propagate(meeting_id, payload.speakers)
    except UnknownSpeakerError as exc:
        raise ApiError(400, ErrorCode.UNKNOWN_SPEAKER, str(exc)) from None
    except DatabaseError as exc:
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, str(exc)) from None
    if result is None:
        raise _not_found()
    log_event(logger, "speakers_renamed", meeting_id=meeting_id, count=len(payload.speakers))
    _no_store(response)
    return result


@router.patch("/{meeting_id}/minutes", response_model=MinutesPatchResponse)
def edit_minutes(
    meeting_id: str, payload: MinutesPatchRequest, request: Request, response: Response
) -> MinutesPatchResponse:
    """RF-08: edicao manual (`is_edited = true`)."""
    try:
        result = _db(request).update_minutes(meeting_id, payload)
    except MinutesNotReadyError as exc:
        raise ApiError(400, ErrorCode.MINUTES_NOT_READY, str(exc)) from None
    except UnknownSpeakerError as exc:
        raise ApiError(400, ErrorCode.UNKNOWN_SPEAKER, str(exc)) from None
    except DatabaseError as exc:
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, str(exc)) from None
    if result is None:
        raise _not_found()
    log_event(logger, "minutes_edited", meeting_id=meeting_id)
    _no_store(response)
    return result


@router.post("/{meeting_id}/minutes/regenerate", response_model=MinutesRegenerateResponse)
def regenerate_minutes(
    meeting_id: str,
    request: Request,
    response: Response,
    payload: Annotated[MinutesRegenerateRequest | None, Body()] = None,
) -> MinutesRegenerateResponse:
    """RF-08: gera a ata da transcricao existente, so com IA (D14); `409` sem IA ou se
    houver edicoes sem `force`.

    Plano 4.7 (B2): motor, checagens, impressao da ata e so entao a leitura dos dados que vao
    para o gerador. A gravacao confere a impressao (`409 minutes_changed`) e, com IA, o
    `epoch`. Falha com ata: ela fica (`kept`). Falha sem ata: so o motivo (`not_generated`)."""
    db = _db(request)
    worker = _worker(request)
    force = payload.force if payload is not None else False
    runtime = _ai_runtime(request)
    engine = worker.minutes_engine(runtime)
    connected = engine is not None
    _check_regenerable(db.get_meeting_detail(meeting_id), worker, meeting_id, force, connected)

    fingerprint = db.get_minutes_fingerprint(meeting_id)
    if fingerprint is None:
        raise _not_found()
    detail = _check_regenerable(
        db.get_meeting_detail(meeting_id), worker, meeting_id, force, connected
    )
    assert engine is not None  # noqa: S101 - sem motor, a checagem acima ja respondeu 409

    requested: MinutesProvider | None = None
    result: MinutesOut | AIStatus
    unavailable: str | None = None
    if engine.generator is None:
        assert engine.ai is not None and runtime is not None  # noqa: S101
        requested, epoch = engine.ai
        result, unavailable = _regenerate_with_ai(
            db, runtime, meeting_id, detail, requested, epoch, fingerprint
        )
    else:
        if is_managed_by_env(worker.settings):
            requested = MinutesProvider.OPENAI_COMPATIBLE
        try:
            generated = engine.generator.generate(
                detail.meeting, detail.speakers, detail.segments
            )
        except ConnectorError as exc:
            result = exc.code
        except Exception:
            _log_unexpected(meeting_id, requested)
            result = AIStatus.UNAVAILABLE
        else:
            result = _replace_minutes(db, meeting_id, generated, fingerprint)

    outcome: Literal["replaced", "kept", "not_generated"] = "replaced"
    ai_error: AIStatus | None = None
    minutes: MinutesOut | None = None
    if isinstance(result, MinutesOut):
        minutes = result
    else:
        ai_error = result
        if detail.minutes is not None:
            outcome, minutes = "kept", _kept_minutes(db, meeting_id, detail.minutes, fingerprint)
        else:
            outcome = "not_generated"
            _save_skip(db, meeting_id, requested, ai_error, fingerprint, unavailable)
    provider = minutes.provider if minutes is not None else requested
    log_event(logger, "minutes_regenerated", meeting_id=meeting_id,
              provider=str(provider) if provider else None, status=outcome,
              error_code=str(ai_error) if ai_error is not None else None)
    _no_store(response)
    return MinutesRegenerateResponse(
        minutes=minutes, outcome=outcome, ai_error=ai_error, model_unavailable=unavailable
    )


def _check_regenerable(
    detail: MeetingDetailResponse | None,
    worker: MeetingWorker,
    meeting_id: str,
    force: bool,
    connected: bool,
) -> MeetingDetailResponse:
    """Nesta ordem: `404`, `already_processing`, `minutes_not_ready`, `ai_not_connected` e
    `minutes_edited` sem `force`."""
    if detail is None:
        raise _not_found()
    if detail.meeting.status in ACTIVE_STATUSES or worker.is_active(meeting_id):
        raise ApiError(409, ErrorCode.ALREADY_PROCESSING, ALREADY_PROCESSING_MESSAGE)
    if detail.meeting.status != MeetingStatus.COMPLETED or not detail.segments:
        raise ApiError(409, ErrorCode.MINUTES_NOT_READY, MINUTES_NOT_READY_MESSAGE)
    if not connected:
        status_code, message = AI_HTTP_ERRORS[ErrorCode.AI_NOT_CONNECTED]
        raise ApiError(status_code, ErrorCode.AI_NOT_CONNECTED, message)
    if detail.minutes is not None and detail.minutes.is_edited and not force:
        raise ApiError(409, ErrorCode.MINUTES_EDITED, MINUTES_EDITED_MESSAGE)
    return detail


def _log_unexpected(meeting_id: str, provider: MinutesProvider | None) -> None:
    log_event(logger, "minutes_ai_unexpected_error", logging.WARNING, meeting_id=meeting_id,
              provider=str(provider) if provider else None,
              error_code=str(AIStatus.UNAVAILABLE))


def _save_skip(
    db: Database,
    meeting_id: str,
    requested: MinutesProvider | None,
    reason: AIStatus,
    fingerprint: str,
    skip_model: str | None,
) -> None:
    try:
        saved = db.set_minutes_skip(
            meeting_id, requested, reason, fingerprint, skip_model=skip_model
        )
    except MinutesChangedError:
        status_code, message = AI_HTTP_ERRORS[ErrorCode.MINUTES_CHANGED]
        raise ApiError(status_code, ErrorCode.MINUTES_CHANGED, message) from None
    if not saved:
        raise _not_found()


def _regenerate_with_ai(
    db: Database,
    runtime: AiRuntime,
    meeting_id: str,
    detail: MeetingDetailResponse,
    provider: MinutesProvider,
    epoch: int,
    fingerprint: str,
) -> tuple[MinutesOut | AIStatus, str | None]:
    """Uma chamada a IA, sem esperar a vaga. Devolve a ata gravada ou o codigo da falha, e o
    modelo indisponivel, se foi o motivo.
    Ocupada: `409 ai_busy`. Reuniao excluida: `404`, sem gravar nada."""
    try:
        generated = runtime.generate(
            provider=provider,
            epoch=epoch,
            meeting=detail.meeting,
            speakers=detail.speakers,
            segments=detail.segments,
            cancelled=_DeletionWatch(db, meeting_id),
            wait=False,
        )
    except AiBusyError:
        status_code, message = AI_HTTP_ERRORS[ErrorCode.AI_BUSY]
        raise ApiError(status_code, ErrorCode.AI_BUSY, message) from None
    except AiCancelledError:
        raise _not_found() from None
    except ConnectorError as exc:
        return exc.code, exc.model_unavailable
    except Exception:
        # Erro inesperado da IA nunca vira 500: segue a linha "Falhou". So codigos no log.
        _log_unexpected(meeting_id, provider)
        return AIStatus.UNAVAILABLE, None
    try:
        saved = _replace_minutes(db, meeting_id, generated, fingerprint, expected_ai_epoch=epoch)
    except AiEpochChangedError:
        return AIStatus.TURNED_OFF, None
    return saved, None


def _kept_minutes(
    db: Database, meeting_id: str, current: MinutesOut, fingerprint: str
) -> MinutesOut:
    """Linhas `kept` (falha numa reuniao com ata): nada e gravado, mas a resposta so traz a
    ata lida antes da chamada se a impressao ainda for a mesma. Reuniao excluida: `404`.
    Impressao diferente (edicao, renomeacao ou estado durante a chamada): `409 minutes_changed`,
    como nas outras linhas; a tela rele a ata em vez de guardar a versao velha."""
    now = db.get_minutes_fingerprint(meeting_id)
    if now is None:
        raise _not_found()
    if now != fingerprint:
        status_code, message = AI_HTTP_ERRORS[ErrorCode.MINUTES_CHANGED]
        raise ApiError(status_code, ErrorCode.MINUTES_CHANGED, message)
    return current


def _replace_minutes(
    db: Database,
    meeting_id: str,
    minutes: MinutesOut,
    fingerprint: str,
    *,
    expected_ai_epoch: int | None = None,
) -> MinutesOut:
    """Grava so se a ata, o estado e os nomes nao mudaram desde a impressao."""
    try:
        saved = db.replace_minutes(
            meeting_id,
            minutes,
            expected_fingerprint=fingerprint,
            expected_ai_epoch=expected_ai_epoch,
        )
    except MinutesChangedError:
        status_code, message = AI_HTTP_ERRORS[ErrorCode.MINUTES_CHANGED]
        raise ApiError(status_code, ErrorCode.MINUTES_CHANGED, message) from None
    if saved is None:
        raise _not_found()
    return saved


class _DeletionWatch:
    """`cancelled` da regeneracao: `True` quando a reuniao foi excluida.

    `cancel_meeting` so alcanca a chamada ja registrada; este teste cobre o intervalo antes do
    registro (o runtime o consulta antes de pegar a vaga). Le o banco no maximo a cada
    `DELETION_POLL_SEC`; depois de ver a exclusao, fica `True`. Erro de leitura: `False` (a
    gravacao reconfere a reuniao)."""

    def __init__(self, db: Database, meeting_id: str) -> None:
        self._db = db
        self._meeting_id = meeting_id
        self._lock = threading.Lock()
        self._gone = False
        self._next_read = 0.0

    def __call__(self) -> bool:
        with self._lock:
            if self._gone:
                return True
            now = time.monotonic()
            if now < self._next_read:
                return False
            self._next_read = now + DELETION_POLL_SEC
            try:
                self._gone = self._db.get_meeting_record(self._meeting_id) is None
            except (sqlite3.Error, DatabaseError):
                return False
            return self._gone


# --- Exportacao ------------------------------------------------------------------------------


@router.get("/{meeting_id}/export")
def export_minutes(
    meeting_id: str,
    request: Request,
    export_format: Annotated[ExportFormat, Query(alias="format")] = ExportFormat.MARKDOWN,
    include_transcript: bool = False,
) -> Response:
    """RF-09: Markdown limpo (ou JSON) com `Content-Disposition` sanitizado. Sem ata, exporta
    a transcricao (D14); sem ata e sem trechos, `404`."""
    detail = _db(request).get_meeting_detail(meeting_id)
    if detail is None:
        raise _not_found()
    if detail.minutes is None and not detail.segments:
        raise ApiError(404, ErrorCode.MINUTES_NOT_READY, MINUTES_NOT_READY_MESSAGE)

    as_json = export_format == ExportFormat.JSON
    ext = "json" if as_json else "md"
    media_type = "application/json" if as_json else "text/markdown; charset=utf-8"
    if detail.minutes is None:
        render = render_transcript_json if as_json else render_transcript_markdown
        body = render(detail.meeting, detail.speakers, detail.segments)
        filename = safe_transcript_filename(detail.meeting.title, ext)
    else:
        render_minutes = render_minutes_json if as_json else render_minutes_markdown
        body = render_minutes(
            detail.meeting,
            detail.speakers,
            detail.segments,
            detail.minutes,
            include_transcript=include_transcript,
        )
        filename = safe_export_filename(detail.meeting.title, ext)
    log_event(logger, "minutes_exported", meeting_id=meeting_id)
    return Response(
        content=body.encode("utf-8"),
        media_type=media_type,
        headers={
            "Content-Disposition": content_disposition(filename),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


# --- Exclusao definitiva (RF-10 / LGPD / SEC-05) ------------------------------------------


@router.delete("/{meeting_id}", status_code=204, response_class=Response)
def delete_meeting(meeting_id: str, request: Request) -> Response:
    """Cancela o job, apaga as linhas (cascata + `secure_delete`) e a pasta de audio."""
    db = _db(request)
    worker = _worker(request)
    if db.get_meeting_status(meeting_id) is None:
        raise _not_found()
    runtime = _ai_runtime(request)
    with worker.submission_lock:
        job_cancelled = worker.cancel(meeting_id)
        # Plano 4.7: a chamada de IA da reuniao e encerrada antes de apagar. A que ainda nao
        # se registrou ve a exclusao pelo `cancelled` (`_DeletionWatch`) ou pelo `_checkpoint`.
        if runtime is not None:
            runtime.cancel_meeting(meeting_id)
        deleted, _audio_path = db.delete_meeting_hard(meeting_id)
    if not deleted:
        raise _not_found()
    audio_removed = worker.remove_audio_dir(meeting_id, attempts=20)
    # Auditoria sem PII: apenas id tecnico e flags.
    log_event(
        logger,
        "meeting_deleted",
        meeting_id=meeting_id,
        status="deleted" if audio_removed else "deleted_audio_cleanup_pending",
        count=int(job_cancelled),
    )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
