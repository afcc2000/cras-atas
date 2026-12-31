"""Fila serializada de processamento (RF-04, RNF-01): um job por vez, sem GPU e sem PyAV.

Maquina de estados persistida no SQLite:
`received` -> `decoding` -> [`preparing_model`] -> `transcribing` -> `diarizing` ->
`generating_minutes` -> `completed` (ou `failed` com `error_code`/`error_message` legiveis).
`preparing_model` so aparece quando o motor `cohere_transcribe` precisa baixar os pesos.

Garantias (plan.md R4 / SEC-05):
- `ThreadPoolExecutor(max_workers=1)`: os modelos de ML nunca rodam em paralelo.
- `cancel()` e cooperativo: antes de CADA escrita no banco o worker confere se a reuniao foi
  cancelada ou excluida. Se foi, para sem gravar nada e remove sobras da pasta de audio, entao
  um `DELETE` LGPD durante o processamento nao deixa residuos.
- Decodificacao via `audio.decode_to_pcm16k_mono` (`imageio-ffmpeg`); `AudioDecodeError` vira
  `status="failed"` com `error_code="audio_decode_failed"`.
- ASR/diarizacao/ata sao criados sob demanda (lazy) na thread do worker; importar este modulo
  nao carrega `faster_whisper`, `sherpa_onnx`, `onnxruntime` nem `av`.
- Multi-provider (ADR-0006): o motor ASR de cada job vem de `meetings.asr_provider`. Fica no
  maximo 1 motor residente; ao alternar de provider o anterior recebe `close()` antes de o novo
  ser criado (RNF-01), e `shutdown()` fecha o motor ativo.
- Falhas de ASR (`ASRModelUnavailableError`/`ASRError`) viram `asr_model_unavailable`/
  `asr_failed` com mensagem estatica; o audio original e preservado para reprocessar com outro
  motor.
- Logs (SEC-06): somente ids, estagios, contagens e latencias; nunca texto, nomes ou tokens.
- ETA (RF-06, ADR-0011): relogio por reuniao ativa so em memoria. O tempo de processamento
  (`processing_ms`, gravado em `processing_jobs.duration_ms`) exclui `preparing_model`; os logs
  mantem tambem o total em `duration_ms`. `self._lock` nunca fica preso durante consulta ao banco.
- Ata com IA (plano 4.7, fatia B2): o motor e lido em `generating_minutes` a cada job, pelo
  `AiRuntime` passado em `submit`. Gerador injetado (testes) tem precedencia e a IA nao e usada.
  A espera e a chamada da IA ficam fora do relogio do job, como `preparing_model`.
- Ata so com IA (D14, ADR-0021): sem IA, ou quando ela falha, a reuniao conclui so com a
  transcricao e o motivo (`minutes_skip_reason`): a reuniao nunca falha por causa da IA.
"""

from __future__ import annotations

import contextlib
import logging
import shutil
import sqlite3
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import numpy as np

from cras_atas.config import DIARIZATION_MODEL_NAME
from cras_atas.db import AiEpochChangedError
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.schemas import (
    STAGE_PROGRESS,
    AIStatus,
    AlignedSegmentData,
    AlignedSpeakerData,
    ASRProvider,
    ErrorCode,
    JobStatus,
    MeetingEtaOut,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai.contracts import AI_PROVIDERS, AiCancelledError, ConnectorError
from cras_atas.services.ai.settings import is_managed_by_env
from cras_atas.services.alignment import align_transcript_and_diarization
from cras_atas.services.asr import ASRError, ASRModelUnavailableError, ASRProtocol, create_asr
from cras_atas.services.audio import TARGET_SAMPLE_RATE, AudioDecodeError, decode_to_pcm16k_mono
from cras_atas.services.diarization import DiarizationError
from cras_atas.services.eta import MAX_SAMPLES, MIN_SAMPLE_DURATION_SEC, MIN_SAMPLES, compute_eta

if TYPE_CHECKING:
    from cras_atas.config import Settings
    from cras_atas.db import Database
    from cras_atas.services.ai.runtime import AiRuntime
    from cras_atas.services.diarization import DiarizerProtocol
    from cras_atas.services.minutes import MinutesGeneratorProtocol

AudioDecoder = Callable[[Path], tuple[np.ndarray, float]]
ASRFactory = Callable[[ASRProvider, "Settings"], ASRProtocol]

AUDIO_DECODE_FAILED = AudioDecodeError.code
AUDIO_DECODE_FAILED_MESSAGE = (
    "Nao foi possivel decodificar o audio. Verifique o arquivo e tente reprocessar."
)
DIARIZATION_FAILED_MESSAGE = (
    "Falha na identificacao de falantes. Confira os modelos (scripts/download-models.ps1) "
    "e tente reprocessar."
)
PROCESSING_FAILED_MESSAGE = "Falha inesperada no processamento. Tente reprocessar."
ASR_MODEL_UNAVAILABLE_MESSAGE = (
    "O modo alternativo de transcrição não está disponível neste PC. "
    "Processe de novo no modo padrão."
)
ASR_FAILED_MESSAGE = (
    "Não foi possível transcrever este áudio no modo alternativo. "
    "Processe de novo no modo padrão ou tente o modo alternativo outra vez."
)
NO_SPEECH_DETECTED_MESSAGE = (
    "Nenhuma fala detectada neste áudio. Verifique o microfone, o volume da gravação "
    "ou se o arquivo contém vozes e tente reprocessar ou enviar outro áudio."
)

logger = logging.getLogger(f"{LOGGER_NAME}.worker")

# Motivo de nao haver ata quando nao existe motor de IA (D14).
AI_NOT_CONNECTED: Literal["ai_not_connected"] = "ai_not_connected"


@dataclass(frozen=True)
class MinutesEngine:
    """Quem gera a ata: um gerador (`.env` ou injetado) ou a IA da conta, `(provedor, epoch)`."""

    generator: MinutesGeneratorProtocol | None = None
    ai: tuple[MinutesProvider, int] | None = None


class _StopProcessing(Exception):
    """Reuniao cancelada/excluida ou worker em desligamento: parar sem gravar."""


@dataclass
class _JobClock:
    """Relogio em memoria de um job em execucao (RF-06). Protegido por `MeetingWorker._lock`."""

    started: float
    ratios: tuple[float, ...]
    duration_sec: float | None
    paused_sec: float = 0.0
    paused_since: float | None = None

    def paused_total(self, now: float) -> float:
        open_interval = now - self.paused_since if self.paused_since is not None else 0.0
        return self.paused_sec + max(0.0, open_interval)

    def processing_sec(self, now: float) -> float:
        """Tempo desde o inicio do job sem as pausas (`preparing_model` e a IA)."""
        return max(0.0, now - self.started - self.paused_total(now))


def _is_uuid(value: str) -> bool:
    try:
        return str(uuid.UUID(value)) == value.lower()
    except (ValueError, TypeError, AttributeError):
        return False


def speakers_for_generation(speakers: list[AlignedSpeakerData]) -> list[SpeakerOut]:
    """Falantes recem-alinhados no formato consumido pelo gerador de ata (F4)."""
    return [
        SpeakerOut(
            id=sp.speaker_key,
            speaker_key=sp.speaker_key,
            default_label=sp.default_label,
            display_name=sp.default_label,
            segment_count=sp.segment_count,
            talk_time_sec=sp.talk_time_sec,
        )
        for sp in speakers
    ]


def segments_for_generation(
    segments: list[AlignedSegmentData], speakers: list[AlignedSpeakerData]
) -> list[SegmentOut]:
    """Segmentos com os mesmos ids que serao persistidos (evidencias da ata continuam validas)."""
    labels = {sp.speaker_key: sp.default_label for sp in speakers}
    return [
        SegmentOut(
            id=seg.id,
            seq_index=seg.seq_index,
            start_sec=seg.start_sec,
            end_sec=seg.end_sec,
            speaker_key=seg.speaker_key,
            speaker_name=labels.get(seg.speaker_key, seg.speaker_key),
            text=seg.text,
            confidence=seg.confidence,
        )
        for seg in segments
    ]


class MeetingWorker:
    """Executa o pipeline de uma reuniao por vez numa unica thread dedicada."""

    def __init__(
        self,
        settings: Settings,
        db: Database,
        *,
        asr: ASRProtocol | None = None,
        diarizer: DiarizerProtocol | None = None,
        minutes_generator: MinutesGeneratorProtocol | None = None,
        decoder: AudioDecoder | None = None,
        asr_factory: ASRFactory | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.settings = settings
        # Fonte de tempo monotonica (injetavel em testes do ETA).
        self._now: Callable[[], float] = clock or time.perf_counter
        self.db = db
        # ASR injetado (testes/fakes) atende todos os jobs, qualquer que seja o provider.
        self._injected_asr = asr
        self._asr_factory = asr_factory
        self._active_asr_provider: ASRProvider | None = None
        self._active_asr: ASRProtocol | None = None
        self._diarizer = diarizer
        self._minutes_generator = minutes_generator
        # Gerador injetado (testes) tem precedencia: a IA nunca e chamada (plano 4.7).
        self._injected_minutes_generator = minutes_generator
        self._decoder: AudioDecoder = decoder or decode_to_pcm16k_mono
        # RLock: `Future.cancel()` dispara o done-callback (`_forget`) na mesma thread que
        # ja segura o lock em `cancel()`.
        self._lock = threading.RLock()
        self._ml_lock = threading.Lock()
        self._executor: ThreadPoolExecutor | None = None
        self._futures: dict[str, Future[None]] = {}
        self._cancelled: set[str] = set()
        self._job_clocks: dict[str, _JobClock] = {}
        self._stopping = False
        # Serializa "checar estado + preparar + enfileirar" nas rotas (evita reprocess duplo).
        self.submission_lock = threading.Lock()

    # --- Ciclo de vida -----------------------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(
                    max_workers=1, thread_name_prefix="cras-meeting-worker"
                )
                self._stopping = False

    def shutdown(self, wait: bool = True) -> None:
        """Descarta jobs na fila e pede ao job atual que pare no proximo ponto seguro.

        Reunioes interrompidas ficam em estado ativo e viram `failed (server_restarted)` no
        proximo startup (`recover_interrupted_jobs`), prontas para reprocessamento.
        """
        with self._lock:
            executor = self._executor
            self._executor = None
            self._stopping = True
        if executor is not None:
            executor.shutdown(wait=wait, cancel_futures=True)
        with self._lock:
            self._futures.clear()
            self._cancelled.clear()
        with self._ml_lock:
            engine = self._active_asr
            self._active_asr = None
            self._active_asr_provider = None
            self._close_engine(engine)

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._executor is not None

    @property
    def queue_depth(self) -> int:
        """Jobs aguardando ou em execucao (exposto em `/api/v1/health`)."""
        with self._lock:
            return sum(1 for future in self._futures.values() if not future.done())

    def is_active(self, meeting_id: str) -> bool:
        with self._lock:
            future = self._futures.get(meeting_id)
            return future is not None and not future.done()

    def eta_for(self, meeting_id: str, status: MeetingStatus) -> MeetingEtaOut | None:
        """Estimativa de termino (RF-06) so com dados em memoria: nenhuma consulta ao banco.

        `received` vira `queued` mesmo sem relogio; outro estado ativo sem relogio (corrida no
        fim do job) devolve `None`; estado terminal devolve `None`."""
        status = MeetingStatus(status)
        if status == MeetingStatus.RECEIVED:
            return compute_eta(status, (), None, 0.0)
        with self._lock:
            job_clock = self._job_clocks.get(meeting_id)
            if job_clock is None:
                return None
            ratios = job_clock.ratios
            duration_sec = job_clock.duration_sec
            elapsed = job_clock.processing_sec(self._now())
        return compute_eta(status, ratios, duration_sec, elapsed)

    def _start_clock(self, meeting_id: str, started: float, record: dict[str, Any],
                     ratios: list[float]) -> None:
        duration = record.get("duration_sec")
        job_clock = _JobClock(
            started=started,
            ratios=tuple(ratios),
            duration_sec=float(duration) if duration is not None else None,
        )
        with self._lock:
            self._job_clocks[meeting_id] = job_clock

    def _set_paused(self, meeting_id: str, active: bool) -> None:
        """Abre/fecha uma pausa do relogio: `preparing_model` e a IA nao contam no tempo do job
        nem nas amostras do ETA."""
        with self._lock:
            job_clock = self._job_clocks.get(meeting_id)
            if job_clock is None:
                return
            now = self._now()
            if active and job_clock.paused_since is None:
                job_clock.paused_since = now
            elif not active and job_clock.paused_since is not None:
                job_clock.paused_sec += max(0.0, now - job_clock.paused_since)
                job_clock.paused_since = None

    def _set_clock_duration(self, meeting_id: str, duration_sec: float) -> None:
        with self._lock:
            job_clock = self._job_clocks.get(meeting_id)
            if job_clock is not None:
                job_clock.duration_sec = duration_sec

    def _elapsed_ms(self, meeting_id: str, started: float) -> tuple[int, int]:
        """`(total_ms, processing_ms)`: processamento = total sem as pausas do relogio."""
        with self._lock:
            now = self._now()
            job_clock = self._job_clocks.get(meeting_id)
            paused = job_clock.paused_total(now) if job_clock is not None else 0.0
        total = max(0.0, now - started)
        return int(total * 1000), int(max(0.0, total - paused) * 1000)

    def wait_idle(self, timeout: float = 30.0) -> bool:
        """Espera a fila esvaziar (uso em testes e no desligamento)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.queue_depth == 0:
                return True
            time.sleep(0.01)
        return self.queue_depth == 0

    # --- Fila --------------------------------------------------------------------------------

    def submit(self, meeting_id: str, *, ai_runtime: AiRuntime | None = None) -> bool:
        """Enfileira a reuniao. Retorna `False` se ela ja esta na fila/em execucao.

        `ai_runtime` (o do app) deixa o job consultar a IA em `generating_minutes`. Sem ele, a
        ata e a de hoje e nenhum conector e chamado."""
        with self._lock:
            if self._executor is None:
                raise RuntimeError("MeetingWorker nao iniciado.")
            current = self._futures.get(meeting_id)
            if current is not None and not current.done():
                return False
            self._cancelled.discard(meeting_id)
            future = self._executor.submit(self._process, meeting_id, ai_runtime)
            self._futures[meeting_id] = future
            depth = sum(1 for f in self._futures.values() if not f.done())
        future.add_done_callback(lambda _f, mid=meeting_id: self._forget(mid, _f))
        log_event(logger, "meeting_queued", meeting_id=meeting_id, queue_depth=depth)
        return True

    def cancel(self, meeting_id: str) -> bool:
        """Cancelamento seguro: remove da fila ou sinaliza o job em execucao.

        Retorna `True` se havia job pendente/em execucao para a reuniao.
        """
        with self._lock:
            future = self._futures.get(meeting_id)
            if future is None or future.done():
                return False
            if future.cancel():
                # Ainda na fila: nunca vai rodar.
                self._futures.pop(meeting_id, None)
            else:
                # Em execucao: o job para no proximo ponto seguro, antes de gravar.
                self._cancelled.add(meeting_id)
        log_event(logger, "meeting_cancel_requested", meeting_id=meeting_id)
        return True

    def _release(self, meeting_id: str) -> None:
        """Libera a reuniao antes de gravar o status terminal.

        Assim que o cliente ve `completed`/`failed`, `is_active()` ja e `False` e
        reprocess/regenerate nao recebem 409 espurio enquanto o job fecha `finish_job`/log.
        Um novo `submit()` so roda depois deste job (`max_workers=1`).
        """
        with self._lock:
            self._futures.pop(meeting_id, None)

    def _forget(self, meeting_id: str, future: Future[None]) -> None:
        with self._lock:
            if self._futures.get(meeting_id) is future:
                self._futures.pop(meeting_id, None)

    # --- Dependencias de ML (lazy, na thread do worker) ------------------------------------

    def _get_asr(self, provider: ASRProvider) -> ASRProtocol:
        """Motor do `provider`, mantendo no maximo 1 residente (`close()` no anterior)."""
        with self._ml_lock:
            if self._injected_asr is not None:
                return self._injected_asr
            if self._active_asr is not None and self._active_asr_provider == provider:
                return self._active_asr
            previous = self._active_asr
            self._active_asr = None
            self._active_asr_provider = None
            self._close_engine(previous)
            factory = self._asr_factory or create_asr
            engine = factory(provider, self.settings)
            self._active_asr = engine
            self._active_asr_provider = provider
            return engine

    @staticmethod
    def _close_engine(engine: ASRProtocol | None) -> None:
        """Libera a memoria do motor ASR; falha ao fechar nunca derruba o worker."""
        close = getattr(engine, "close", None)
        if callable(close):
            with contextlib.suppress(Exception):
                close()

    def _get_diarizer(self) -> DiarizerProtocol:
        with self._ml_lock:
            if self._diarizer is None:
                from cras_atas.services.diarization import SherpaOnnxDiarizer

                self._diarizer = SherpaOnnxDiarizer.from_settings(self.settings)
            return self._diarizer

    @property
    def minutes_generator(self) -> MinutesGeneratorProtocol:
        """Gerador de ata compartilhado com `POST /minutes/regenerate`."""
        with self._ml_lock:
            if self._minutes_generator is None:
                from cras_atas.services.minutes import create_minutes_generator

                self._minutes_generator = create_minutes_generator(self.settings)
            return self._minutes_generator

    def minutes_engine(self, ai_runtime: AiRuntime | None) -> MinutesEngine | None:
        """Motor da ata, ou `None` sem IA (D14). Gerador injetado vence; depois o `.env`;
        depois a IA da conta. Erro ao ler o motor: `None` (qualquer duvida, sem ata)."""
        if self._injected_minutes_generator is not None:
            return MinutesEngine(generator=self._injected_minutes_generator)
        if is_managed_by_env(self.settings):
            if not self.settings.is_llm_usable():
                return None
            return MinutesEngine(generator=self.minutes_generator)
        if ai_runtime is None:
            return None
        try:
            provider, epoch = ai_runtime.active()
        except Exception:
            log_event(logger, "minutes_engine_unreadable", logging.WARNING,
                      error_code="engine_read_failed")
            return None
        if provider.value not in AI_PROVIDERS:
            return None
        return MinutesEngine(ai=(provider, epoch))

    # --- Pipeline ----------------------------------------------------------------------------

    def _should_stop(self, meeting_id: str) -> bool:
        with self._lock:
            return self._stopping or meeting_id in self._cancelled

    def _checkpoint(self, meeting_id: str) -> None:
        """Ponto seguro: aborta se cancelada, excluida ou em desligamento."""
        if self._should_stop(meeting_id) or self.db.get_meeting_record(meeting_id) is None:
            raise _StopProcessing

    def _advance(
        self, meeting_id: str, status: MeetingStatus, duration_sec: float | None = None
    ) -> None:
        self._checkpoint(meeting_id)
        progress = STAGE_PROGRESS[status]
        if not self.db.update_meeting_status(
            meeting_id, status, progress, duration_sec=duration_sec
        ):
            raise _StopProcessing
        if duration_sec is not None:
            self._set_clock_duration(meeting_id, duration_sec)
        log_event(
            logger,
            "meeting_stage",
            meeting_id=meeting_id,
            stage=str(status),
            progress_pct=progress,
        )

    def _process(self, meeting_id: str, ai_runtime: AiRuntime | None = None) -> None:
        started = self._now()
        job_id: str | None = None
        asr_fields: dict[str, str | None] = {"asr_provider": None, "asr_model": None}
        try:
            self._checkpoint(meeting_id)
            record = self.db.get_meeting_record(meeting_id)
            if record is None:
                raise _StopProcessing
            provider = ASRProvider(record.get("asr_provider") or self.settings.asr_provider)
            asr_model = self.settings.effective_asr_model(provider)
            asr_fields = {"asr_provider": str(provider), "asr_model": asr_model}
            job_id = self.db.create_job(
                meeting_id, asr_model=asr_model, diarization_model=DIARIZATION_MODEL_NAME
            )
            # Amostras lidas uma vez por job, fora do `self._lock` (consulta ao banco).
            # O ETA e so dado de interface: falha nessa leitura nao derruba o job, que segue
            # em `learning` (sem numero) e registra um aviso so com ids e modelo.
            try:
                ratios = self.db.recent_processing_ratios(
                    asr_model, limit=MAX_SAMPLES, min_duration_sec=MIN_SAMPLE_DURATION_SEC
                )
            except sqlite3.Error:
                ratios = []
                log_event(logger, "processing_eta_samples_unavailable", logging.WARNING,
                          meeting_id=meeting_id, job_id=job_id, asr_model=asr_model)
            self._start_clock(meeting_id, started, record, ratios)
            if len(ratios) < MIN_SAMPLES:
                log_event(logger, "processing_eta_learning", meeting_id=meeting_id,
                          job_id=job_id, asr_model=asr_model)
            self._run_pipeline(meeting_id, record, job_id, started, provider, ai_runtime)
        except _StopProcessing:
            self._handle_stop(meeting_id, job_id, started)
        except AudioDecodeError:
            self._fail(meeting_id, job_id, started, AUDIO_DECODE_FAILED,
                       AUDIO_DECODE_FAILED_MESSAGE, exc_info=False, **asr_fields)
        except ASRModelUnavailableError:
            # Pesos ausentes/invalidos: falha esperada, sem traceback; audio preservado.
            self._fail(meeting_id, job_id, started, ErrorCode.ASR_MODEL_UNAVAILABLE,
                       ASR_MODEL_UNAVAILABLE_MESSAGE, exc_info=False, **asr_fields)
        except ASRError:
            # Antes do `except Exception`: `ASRError` herda de `RuntimeError`.
            self._fail(meeting_id, job_id, started, ErrorCode.ASR_FAILED, ASR_FAILED_MESSAGE,
                       exc_info=True, **asr_fields)
        except Exception as exc:
            # Inclui `sqlite3.IntegrityError` (FK) quando a reuniao some entre a checagem e a
            # escrita: `_fail` reconfere a existencia e descarta o job sem gravar nada.
            message = PROCESSING_FAILED_MESSAGE
            if isinstance(exc, DiarizationError):
                message = DIARIZATION_FAILED_MESSAGE
            self._fail(meeting_id, job_id, started, ErrorCode.PROCESSING_FAILED, message,
                       exc_info=True, **asr_fields)
        finally:
            with self._lock:
                self._cancelled.discard(meeting_id)
                self._job_clocks.pop(meeting_id, None)

    def _needs_model_preparation(self, provider: ASRProvider) -> bool:
        """`preparing_model` so quando o Cohere vai baixar pesos (spec-kit `emitted_when`)."""
        return (
            self._injected_asr is None
            and provider == ASRProvider.COHERE_TRANSCRIBE
            and not self.settings.is_cohere_ready()
            and self.settings.cohere_auto_download
        )

    def _run_pipeline(
        self,
        meeting_id: str,
        record: dict[str, Any],
        job_id: str,
        started: float,
        provider: ASRProvider,
        ai_runtime: AiRuntime | None = None,
    ) -> None:
        self._advance(meeting_id, MeetingStatus.DECODING)
        samples, duration_sec = self._decoder(Path(record["audio_path"]))
        asr_model = self.settings.effective_asr_model(provider)

        if self._needs_model_preparation(provider):
            self._advance(
                meeting_id, MeetingStatus.PREPARING_MODEL, duration_sec=round(duration_sec, 3)
            )
            # O download do modelo nao entra no tempo do job nem nas amostras do ETA.
            self._set_paused(meeting_id, True)
            try:
                engine = self._get_asr(provider)
                prepare = getattr(engine, "prepare", None)
                if callable(prepare):
                    prepare()
            finally:
                self._set_paused(meeting_id, False)

        self._advance(meeting_id, MeetingStatus.TRANSCRIBING, duration_sec=round(duration_sec, 3))
        asr_segments = self._get_asr(provider).transcribe(samples, TARGET_SAMPLE_RATE)
        if not any(segment.text and segment.text.strip() for segment in asr_segments):
            self._checkpoint(meeting_id)
            if not self.db.clear_pipeline_result(meeting_id):
                raise _StopProcessing
            self._fail(
                meeting_id,
                job_id,
                started,
                ErrorCode.NO_SPEECH_DETECTED,
                NO_SPEECH_DETECTED_MESSAGE,
                exc_info=False,
                asr_provider=str(provider),
                asr_model=asr_model,
            )
            return

        self._advance(meeting_id, MeetingStatus.DIARIZING)
        turns = self._get_diarizer().diarize(
            samples, TARGET_SAMPLE_RATE, expected_speakers=record.get("expected_speakers")
        )
        speakers, segments = align_transcript_and_diarization(asr_segments, turns)

        engine = self.minutes_engine(ai_runtime)
        minutes: MinutesOut | None = None
        ai_epoch: int | None = None
        requested: MinutesProvider | None = None
        reason: AIStatus | Literal["ai_not_connected"] | None = AI_NOT_CONNECTED
        unavailable: str | None = None
        if engine is not None:
            self._advance(meeting_id, MeetingStatus.GENERATING_MINUTES)
            detail = self.db.get_meeting_detail(meeting_id)
            if detail is None:
                raise _StopProcessing
            minutes, ai_epoch, requested, reason, unavailable = self._generate_minutes(
                meeting_id,
                detail.meeting,
                speakers_for_generation(speakers),
                segments_for_generation(segments, speakers),
                engine,
                ai_runtime,
            )

        self._checkpoint(meeting_id)
        try:
            saved = self.db.save_pipeline_result(
                meeting_id,
                speakers,
                segments,
                minutes,
                expected_ai_epoch=ai_epoch,
                requested_provider=requested,
                skip_reason=reason,
                skip_model=unavailable,
            )
        except AiEpochChangedError:
            # IA desligada ou trocada antes da gravacao: fica so a transcricao.
            minutes, reason, unavailable = None, AIStatus.TURNED_OFF, None
            self._checkpoint(meeting_id)
            saved = self.db.save_pipeline_result(
                meeting_id, speakers, segments, None,
                requested_provider=requested, skip_reason=reason,
            )
        if not saved:
            raise _StopProcessing
        if minutes is None:
            log_event(logger, "minutes_skipped", logging.WARNING, meeting_id=meeting_id,
                      provider=str(requested) if requested else None, error_code=str(reason),
                      model_unavailable=unavailable is not None)
        self._release(meeting_id)
        self._advance(meeting_id, MeetingStatus.COMPLETED)
        duration_ms, processing_ms = self._elapsed_ms(meeting_id, started)
        self.db.finish_job(job_id, JobStatus.COMPLETED, processing_ms)
        log_event(
            logger,
            "meeting_processed",
            meeting_id=meeting_id,
            job_id=job_id,
            status=str(MeetingStatus.COMPLETED),
            duration_ms=duration_ms,
            processing_ms=processing_ms,
            duration_sec=round(duration_sec, 3),
            segment_count=len(segments),
            speaker_count=len(speakers),
            provider=str(minutes.provider) if minutes is not None else None,
            asr_provider=str(provider),
            asr_model=asr_model,
        )

    def _generate_minutes(
        self,
        meeting_id: str,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
        engine: MinutesEngine,
        ai_runtime: AiRuntime | None,
    ) -> tuple[
        MinutesOut | None, int | None, MinutesProvider | None, AIStatus | None, str | None
    ]:
        """`(ata, epoch a conferir na gravacao, provedor pedido, motivo de nao haver ata,
        modelo indisponivel)`.

        Plano 4.7: com a IA da conta, o relogio pausa e `generate(wait=True)` e chamado uma
        vez. `AiCancelledError` passa pelo `_checkpoint`: reuniao cancelada ou excluida, ou
        worker parando, nao grava nada."""
        epoch: int | None = None
        requested: MinutesProvider | None = None
        if engine.ai is not None:
            requested, epoch = engine.ai
        elif is_managed_by_env(self.settings):
            requested = MinutesProvider.OPENAI_COMPATIBLE
        reason: AIStatus
        unavailable: str | None = None
        if engine.ai is not None:
            self._set_paused(meeting_id, True)
        try:
            if engine.generator is not None:
                minutes = engine.generator.generate(meeting, speakers, segments)
            else:
                assert ai_runtime is not None and requested is not None  # noqa: S101
                minutes = ai_runtime.generate(
                    provider=requested,
                    epoch=epoch,
                    meeting=meeting,
                    speakers=speakers,
                    segments=segments,
                    cancelled=lambda: self._should_stop(meeting_id),
                    wait=True,
                )
            return minutes, epoch, requested, None, None
        except ConnectorError as exc:
            reason = exc.code
            unavailable = exc.model_unavailable
        except AiCancelledError:
            self._checkpoint(meeting_id)
            # Parada pedida pelo runtime (app encerrando), nao pela reuniao.
            reason = AIStatus.UNKNOWN
        except Exception:
            # Erro inesperado nunca derruba a reuniao. Sem `exc_info`: so codigos no log.
            reason = AIStatus.UNAVAILABLE
        finally:
            if engine.ai is not None:
                self._set_paused(meeting_id, False)
        return None, None, requested, reason, unavailable

    def _handle_stop(self, meeting_id: str, job_id: str | None, started: float) -> None:
        duration_ms, processing_ms = self._elapsed_ms(meeting_id, started)
        if self.db.get_meeting_record(meeting_id) is None:
            # Excluida durante o processamento: garante que nao sobrou audio no disco.
            self.remove_audio_dir(meeting_id)
            log_event(logger, "meeting_job_discarded", meeting_id=meeting_id,
                      status=str(JobStatus.CANCELLED), duration_ms=duration_ms)
            return
        if job_id is not None and not self._should_stop_for_shutdown():
            with contextlib.suppress(sqlite3.Error):
                self.db.finish_job(job_id, JobStatus.CANCELLED, processing_ms)
        log_event(logger, "meeting_job_stopped", meeting_id=meeting_id,
                  status=str(JobStatus.CANCELLED), duration_ms=duration_ms)

    def _should_stop_for_shutdown(self) -> bool:
        with self._lock:
            return self._stopping

    def _fail(
        self,
        meeting_id: str,
        job_id: str | None,
        started: float,
        error_code: str,
        message: str,
        *,
        exc_info: bool,
        asr_provider: str | None = None,
        asr_model: str | None = None,
    ) -> None:
        duration_ms, processing_ms = self._elapsed_ms(meeting_id, started)
        if self._should_stop(meeting_id):
            self._handle_stop(meeting_id, job_id, started)
            return
        record = self.db.get_meeting_record(meeting_id)
        if record is None:
            self._handle_stop(meeting_id, job_id, started)
            return
        progress = int(record.get("progress_pct") or 0)
        self._release(meeting_id)
        updated = self.db.update_meeting_status(
            meeting_id, MeetingStatus.FAILED, progress,
            error_code=str(error_code), error_message=message,
        )
        if job_id is not None:
            with contextlib.suppress(sqlite3.Error):
                self.db.finish_job(job_id, JobStatus.FAILED, processing_ms)
        if not updated:
            self.remove_audio_dir(meeting_id)
        log_event(
            logger,
            "meeting_failed",
            logging.WARNING,
            exc_info=exc_info,
            meeting_id=meeting_id,
            job_id=job_id,
            status=str(MeetingStatus.FAILED),
            error_code=str(error_code),
            duration_ms=duration_ms,
            processing_ms=processing_ms,
            asr_provider=asr_provider,
            asr_model=asr_model,
        )

    # --- Limpeza LGPD ------------------------------------------------------------------------

    def remove_audio_dir(self, meeting_id: str, attempts: int = 1) -> bool:
        """Remove `<audio_root>/<meeting_id>/` (somente ids UUID). `True` se nao sobrou nada."""
        if not _is_uuid(meeting_id):
            return False
        target = self.settings.audio_root_dir / meeting_id.lower()
        for attempt in range(max(1, attempts)):
            if not target.exists():
                return True
            with contextlib.suppress(OSError):
                shutil.rmtree(target)
            if not target.exists():
                return True
            if attempt + 1 < attempts:
                time.sleep(0.1)
        return not target.exists()
