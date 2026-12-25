"""Schemas Pydantic v2 compartilhados por todas as fatias (contrato do plan.md, secao 3).

- Modelos `*Out` / `*Request` / `*Response` da API `/api/v1`.
- DTOs internos do pipeline de ML: `WordTimestamp`, `RawASRSegment`, `RawDiarizationTurn`,
  `AlignedSegmentData`, `AlignedSpeakerData`.
- Nenhum modelo de saida expoe caminho fisico de audio (`audio_path`) nem segredos.
"""

from __future__ import annotations

import re
import uuid
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from cras_atas.config import normalize_origin

EMPTY_SECTION_PLACEHOLDER = "Nenhuma registrada na transcrição"
DEFAULT_OWNER_LABEL = "A definir"
SPEAKER_KEY_PATTERN = r"^SPEAKER_\d{2,}$"

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class MeetingSourceType(StrEnum):
    RECORDING = "recording"
    UPLOAD = "upload"


class ASRProvider(StrEnum):
    FASTER_WHISPER = "faster_whisper"
    COHERE_TRANSCRIBE = "cohere_transcribe"


class MeetingStatus(StrEnum):
    RECEIVED = "received"
    DECODING = "decoding"
    PREPARING_MODEL = "preparing_model"
    TRANSCRIBING = "transcribing"
    DIARIZING = "diarizing"
    GENERATING_MINUTES = "generating_minutes"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MinutesProvider(StrEnum):
    LOCAL_EXTRACTIVE = "local_extractive"
    OPENAI_COMPATIBLE = "openai_compatible"


class ExportFormat(StrEnum):
    MARKDOWN = "markdown"
    JSON = "json"


class ErrorCode(StrEnum):
    UNAUTHORIZED = "unauthorized"
    RATE_LIMITED = "rate_limited"
    NOT_FOUND = "not_found"
    VALIDATION_ERROR = "validation_error"
    CONSENT_REQUIRED = "consent_required"
    UNSUPPORTED_FORMAT = "unsupported_format"
    FILE_TOO_LARGE = "file_too_large"
    EMPTY_FILE = "empty_file"
    INVALID_AUDIO = "invalid_audio"
    ALREADY_PROCESSING = "already_processing"
    MINUTES_EDITED = "minutes_edited"
    MINUTES_NOT_READY = "minutes_not_ready"
    UNKNOWN_SPEAKER = "unknown_speaker"
    SERVER_RESTARTED = "server_restarted"
    PROCESSING_FAILED = "processing_failed"
    INTERNAL_ERROR = "internal_error"
    ASR_MODEL_UNAVAILABLE = "asr_model_unavailable"
    ASR_FAILED = "asr_failed"
    NO_SPEECH_DETECTED = "no_speech_detected"


ACTIVE_STATUSES: frozenset[MeetingStatus] = frozenset(
    {
        MeetingStatus.RECEIVED,
        MeetingStatus.DECODING,
        MeetingStatus.PREPARING_MODEL,
        MeetingStatus.TRANSCRIBING,
        MeetingStatus.DIARIZING,
        MeetingStatus.GENERATING_MINUTES,
    }
)

STAGE_LABELS: dict[MeetingStatus, str] = {
    MeetingStatus.RECEIVED: "Áudio recebido",
    MeetingStatus.DECODING: "Preparando o áudio",
    MeetingStatus.PREPARING_MODEL: "Preparando modelo de transcrição",
    MeetingStatus.TRANSCRIBING: "Transcrevendo a fala",
    MeetingStatus.DIARIZING: "Identificando os falantes",
    MeetingStatus.GENERATING_MINUTES: "Gerando a ata",
    MeetingStatus.COMPLETED: "Concluída",
    MeetingStatus.FAILED: "Falhou",
}

STAGE_PROGRESS: dict[MeetingStatus, int] = {
    MeetingStatus.RECEIVED: 5,
    MeetingStatus.DECODING: 15,
    MeetingStatus.PREPARING_MODEL: 25,
    MeetingStatus.TRANSCRIBING: 45,
    MeetingStatus.DIARIZING: 75,
    MeetingStatus.GENERATING_MINUTES: 90,
    MeetingStatus.COMPLETED: 100,
}


def stage_label(status: MeetingStatus | str) -> str:
    try:
        return STAGE_LABELS[MeetingStatus(status)]
    except ValueError:
        return str(status)


def _clean_text(value: str) -> str:
    return _CONTROL_CHARS.sub("", value).strip()


SpeakerKey = Annotated[str, StringConstraints(pattern=SPEAKER_KEY_PATTERN)]
SegmentIds = Annotated[list[str], Field(default_factory=list, max_length=500)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=False)


# --- DTOs internos do pipeline (F3) -------------------------------------------------


class WordTimestamp(_Model):
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    word: str
    probability: float | None = Field(default=None, ge=0.0, le=1.0)


class RawASRSegment(_Model):
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    text: str
    words: list[WordTimestamp] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class RawDiarizationTurn(_Model):
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    speaker: int = Field(ge=0)


class AlignedSegmentData(_Model):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    seq_index: int = Field(ge=0)
    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(ge=0.0)
    speaker_key: SpeakerKey
    text: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class AlignedSpeakerData(_Model):
    speaker_key: SpeakerKey
    default_label: str
    segment_count: int = Field(default=0, ge=0)
    talk_time_sec: float = Field(default=0.0, ge=0.0)


# --- Saidas da API --------------------------------------------------------------------


class SpeakerOut(_Model):
    id: str
    speaker_key: str
    default_label: str
    display_name: str
    segment_count: int
    talk_time_sec: float


class SegmentOut(_Model):
    id: str
    seq_index: int
    start_sec: float
    end_sec: float
    speaker_key: str
    speaker_name: str
    text: str
    confidence: float | None = None


class TopicDecisionItem(_Model):
    text: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    evidence_segment_ids: SegmentIds

    @field_validator("text")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("texto vazio")
        return cleaned


class ActionItem(_Model):
    action: Annotated[str, StringConstraints(min_length=1, max_length=2000)]
    owner_speaker_key: SpeakerKey | None = None
    owner_label: Annotated[str, StringConstraints(max_length=80)] = DEFAULT_OWNER_LABEL
    due_context: Annotated[str, StringConstraints(max_length=500)] | None = None
    evidence_segment_ids: SegmentIds

    @field_validator("action")
    @classmethod
    def _strip_action(cls, value: str) -> str:
        cleaned = _clean_text(value)
        if not cleaned:
            raise ValueError("acao vazia")
        return cleaned

    @field_validator("owner_label")
    @classmethod
    def _owner_default(cls, value: str) -> str:
        return _clean_text(value) or DEFAULT_OWNER_LABEL


class MinutesOut(_Model):
    provider: MinutesProvider
    summary: Annotated[str, StringConstraints(max_length=20000)] = ""
    topics_and_decisions: list[TopicDecisionItem] = Field(default_factory=list, max_length=200)
    action_items: list[ActionItem] = Field(default_factory=list, max_length=200)
    is_edited: bool = False
    updated_at: str | None = None


class MeetingSummaryOut(_Model):
    id: str
    title: str
    source_type: MeetingSourceType
    audio_mime: str
    audio_bytes: int
    duration_sec: float | None = None
    expected_speakers: int | None = None
    consent_confirmed_at: str | None = None
    status: MeetingStatus
    progress_pct: int
    stage_label: str
    error_code: str | None = None
    error_message: str | None = None
    created_at: str
    updated_at: str
    asr_provider: ASRProvider = ASRProvider.FASTER_WHISPER
    # RF-07: resultado terminal ainda não aberto. Estado de interface, não dado da reunião:
    # fica fora da exportação JSON e do contexto enviado ao LLM.
    result_unseen: bool = False


class MeetingListResponse(_Model):
    items: list[MeetingSummaryOut]
    total: int
    limit: int
    offset: int


class MeetingDetailResponse(_Model):
    meeting: MeetingSummaryOut
    speakers: list[SpeakerOut]
    segments: list[SegmentOut]
    minutes: MinutesOut | None = None


class EtaState(StrEnum):
    """Estado da estimativa de término (RF-06)."""

    QUEUED = "queued"
    PREPARING_MODEL = "preparing_model"
    MEASURING = "measuring"
    LEARNING = "learning"
    ESTIMATED = "estimated"
    OVERRUN = "overrun"


class MeetingEtaOut(_Model):
    state: EtaState
    remaining_sec: int | None = None  # só em ESTIMATED, sempre >= 1


class MeetingStatusOut(_Model):
    id: str
    status: MeetingStatus
    progress_pct: int
    stage_label: str
    error_code: str | None = None
    error_message: str | None = None
    updated_at: str
    eta: MeetingEtaOut | None = None


# --- Requisicoes / respostas de escrita ---------------------------------------------------

ExpectedSpeakers = Annotated[int, Field(ge=1, le=20)]


class ReprocessRequest(_Model):
    expected_speakers: ExpectedSpeakers | None = None
    asr_provider: ASRProvider | None = None
    reset_expected_speakers: bool = False


class ReprocessResponse(_Model):
    id: str
    status: MeetingStatus


class SpeakerUpdateItem(_Model):
    speaker_key: SpeakerKey
    display_name: str

    @field_validator("display_name")
    @classmethod
    def _valid_name(cls, value: str) -> str:
        cleaned = " ".join(_clean_text(value).split())
        if not 1 <= len(cleaned) <= 80:
            raise ValueError("display_name deve ter de 1 a 80 caracteres")
        return cleaned


class SpeakersPatchRequest(_Model):
    speakers: list[SpeakerUpdateItem] = Field(min_length=1, max_length=50)

    @field_validator("speakers")
    @classmethod
    def _unique_keys(cls, value: list[SpeakerUpdateItem]) -> list[SpeakerUpdateItem]:
        keys = [item.speaker_key for item in value]
        if len(keys) != len(set(keys)):
            raise ValueError("speaker_key duplicado")
        return value


class SpeakersPatchResponse(_Model):
    speakers: list[SpeakerOut]
    minutes: MinutesOut | None = None


class MinutesPatchRequest(_Model):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    summary: Annotated[str, StringConstraints(max_length=20000)] | None = None
    topics_and_decisions: list[TopicDecisionItem] | None = Field(default=None, max_length=200)
    action_items: list[ActionItem] | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(_clean_text(value).split())
        if not cleaned:
            raise ValueError("titulo vazio")
        return cleaned

    @property
    def touches_minutes(self) -> bool:
        return any(
            v is not None for v in (self.summary, self.topics_and_decisions, self.action_items)
        )


class MinutesPatchResponse(_Model):
    meeting: MeetingSummaryOut
    minutes: MinutesOut | None = None


class MinutesRegenerateRequest(_Model):
    force: bool = False


class MinutesRegenerateResponse(_Model):
    minutes: MinutesOut


class PairRequest(_Model):
    """Exatamente um: `token` (codigo manual) ou `ticket` efemero `v1.<exp>.<nonce>.<sig>`."""

    token: Annotated[str, StringConstraints(min_length=1, max_length=512)] | None = None
    ticket: Annotated[str, StringConstraints(min_length=1, max_length=512)] | None = None

    @model_validator(mode="after")
    def _exactly_one_credential(self) -> PairRequest:
        if bool(self.token) == bool(self.ticket):
            raise ValueError("Informe exatamente um campo: token ou ticket.")
        return self


class PairTicketRequest(_Model):
    """Corpo opcional de `POST /auth/pair-ticket`: origem que o celular deve abrir."""

    base_url: Annotated[str, StringConstraints(max_length=512)] = ""

    @field_validator("base_url")
    @classmethod
    def _normalize_base_url(cls, value: str) -> str:
        return normalize_origin(value) if value.strip() else ""


class PairTicketResponse(_Model):
    ticket: str
    expires_in_sec: int = Field(ge=1)
    qr_size: int = Field(ge=21)
    qr_svg_path: str


class PairResponse(_Model):
    paired: bool = True


class ASRProviderStatusOut(_Model):
    id: ASRProvider
    label: str
    model: str
    ready: bool
    is_default: bool
    download_size_mb: int | None = None


class HealthResponse(_Model):
    status: Literal["ok", "degraded"]
    version: str
    auth_required: bool
    asr_model: str
    diarization_ready: bool
    minutes_provider: MinutesProvider
    external_llm_active: bool
    queue_depth: int = Field(ge=0)
    disk_free_mb: int = Field(ge=0)
    asr_provider: ASRProvider
    asr_providers: list[ASRProviderStatusOut]


class ErrorDetail(_Model):
    code: str
    message: str


class ErrorResponse(_Model):
    error: ErrorDetail


def error_payload(code: ErrorCode | str, message: str) -> dict[str, dict[str, str]]:
    """Envelope padrao `{"error": {"code", "message"}}`."""
    return ErrorResponse(error=ErrorDetail(code=str(code), message=message)).model_dump()
