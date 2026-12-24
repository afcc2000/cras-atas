"""ASR PT-BR com `faster-whisper` (CTranslate2 CPU `int8`), desacoplado de PyAV (ADR-0002 rev. 2).

`faster_whisper/__init__.py` importa `faster_whisper.audio`, que executa `import av` no topo do
modulo. PyAV e bloqueado pelo Smart App Control e foi excluido do `uv.lock`; por isso
`install_faster_whisper_audio_adapter()` registra, ANTES do primeiro import de `faster_whisper`,
um modulo minimo em `sys.modules["faster_whisper.audio"]` com o mesmo contrato publico
(`decode_audio` via `imageio-ffmpeg` e `pad_or_trim` em NumPy puro). O pipeline sempre entrega
`np.ndarray` `float32` 16 kHz mono, entao `decode_audio` nem e chamado no caminho principal.

Multi-provider (ADR-0006): `create_asr(provider, settings)` devolve `FasterWhisperASR` (padrao)
ou `CohereTranscribeASR` (`asr_cohere.py`, importado sob demanda). Falhas de ASR usam
`ASRError`/`ASRModelUnavailableError`, com `code` de `ErrorCode` e mensagens sem caminhos locais.
"""

from __future__ import annotations

import contextlib
import math
import os
import shutil
import sys
import tempfile
import threading
import types
import uuid
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING, Any, BinaryIO, Protocol, runtime_checkable

import numpy as np

from cras_atas.schemas import ASRProvider, ErrorCode, RawASRSegment, WordTimestamp
from cras_atas.services.audio import (
    TARGET_SAMPLE_RATE,
    AudioDecodeError,
    decode_to_pcm16k_mono,
    decode_to_pcm_stereo,
)
from cras_atas.services.onnx_telemetry import disable_onnx_telemetry

if TYPE_CHECKING:
    from cras_atas.config import Settings

ADAPTER_MODULE_NAME = "faster_whisper.audio"
ADAPTER_MARKER = "__cras_atas_adapter__"
ASR_LANGUAGE = "pt"
_ADAPTER_LOCK = threading.Lock()


class ASRError(RuntimeError):
    """Falha de transcricao (mensagem estatica em portugues, sem caminhos locais)."""

    code: str = ErrorCode.ASR_FAILED


class ASRModelUnavailableError(ASRError):
    """Pesos do motor ASR ausentes/invalidos e download desabilitado ou falho."""

    code: str = ErrorCode.ASR_MODEL_UNAVAILABLE


def pad_or_trim(array: np.ndarray, length: int = 3000, *, axis: int = -1) -> np.ndarray:
    """Pad/trim das features Mel (mesmo contrato de `faster_whisper.audio.pad_or_trim`)."""
    if array.shape[axis] > length:
        array = array.take(indices=range(length), axis=axis)
    if array.shape[axis] < length:
        pad_widths = [(0, 0)] * array.ndim
        pad_widths[axis] = (0, length - array.shape[axis])
        array = np.pad(array, pad_widths)
    return array


def _decode_path(
    path: Path, sampling_rate: int, split_stereo: bool
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    if split_stereo:
        return decode_to_pcm_stereo(path, sample_rate=sampling_rate)
    samples, _duration = decode_to_pcm16k_mono(path, sample_rate=sampling_rate)
    return samples


def decode_audio(
    input_file: str | os.PathLike[str] | BinaryIO,
    sampling_rate: int = TARGET_SAMPLE_RATE,
    split_stereo: bool = False,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Substituto de `faster_whisper.audio.decode_audio` via `imageio-ffmpeg` (sem PyAV)."""
    if isinstance(input_file, str | os.PathLike):
        return _decode_path(Path(input_file), sampling_rate, split_stereo)
    if not hasattr(input_file, "read"):
        raise TypeError("decode_audio espera um caminho ou um arquivo binario.")
    # Objeto arquivo: copia para um diretorio temporario privado (nome UUID) e decodifica.
    work_dir = Path(tempfile.mkdtemp(prefix="cras-asr-"))
    try:
        temp_path = work_dir / f"{uuid.uuid4()}.bin"
        with open(temp_path, "xb") as fh:
            shutil.copyfileobj(input_file, fh, length=1024 * 1024)
        return _decode_path(temp_path, sampling_rate, split_stereo)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _build_adapter_module() -> types.ModuleType:
    module = types.ModuleType(ADAPTER_MODULE_NAME)
    module.__doc__ = "Adaptador Cras Atas: decode via imageio-ffmpeg, sem PyAV."
    module.decode_audio = decode_audio  # type: ignore[attr-defined]
    module.pad_or_trim = pad_or_trim  # type: ignore[attr-defined]
    setattr(module, ADAPTER_MARKER, True)
    return module


def install_faster_whisper_audio_adapter() -> None:
    """Registra o adaptador `faster_whisper.audio` (idempotente; nunca importa `av`)."""
    with _ADAPTER_LOCK:
        if ADAPTER_MODULE_NAME in sys.modules:
            return
        module = _build_adapter_module()
        sys.modules[ADAPTER_MODULE_NAME] = module
        package = sys.modules.get("faster_whisper")
        if package is not None:
            with contextlib.suppress(AttributeError, TypeError):
                package.audio = module  # type: ignore[attr-defined]


def is_audio_adapter_installed() -> bool:
    module = sys.modules.get(ADAPTER_MODULE_NAME)
    return bool(module is not None and getattr(module, ADAPTER_MARKER, False))


@runtime_checkable
class ASRProtocol(Protocol):
    def transcribe(
        self, samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE
    ) -> list[RawASRSegment]: ...


def _clamp_probability(value: Any) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number):
        return None
    return min(1.0, max(0.0, number))


def _segment_confidence(avg_logprob: Any) -> float | None:
    if avg_logprob is None:
        return None
    try:
        return _clamp_probability(math.exp(float(avg_logprob)))
    except (TypeError, ValueError, OverflowError):
        return None


def _non_negative(value: Any) -> float:
    return max(0.0, float(value))


def convert_whisper_segments(segments: Iterable[Any]) -> list[RawASRSegment]:
    """Converte segmentos do `faster-whisper` em DTOs; descarta texto vazio."""
    converted: list[RawASRSegment] = []
    for seg in segments:
        text = str(getattr(seg, "text", "") or "").strip()
        if not text:
            continue
        start = _non_negative(seg.start)
        end = max(start, _non_negative(seg.end))
        words: list[WordTimestamp] = []
        for word in getattr(seg, "words", None) or []:
            token = str(getattr(word, "word", "") or "")
            if not token.strip():
                continue
            w_start = _non_negative(word.start)
            words.append(
                WordTimestamp(
                    start=w_start,
                    end=max(w_start, _non_negative(word.end)),
                    word=token,
                    probability=_clamp_probability(getattr(word, "probability", None)),
                )
            )
        converted.append(
            RawASRSegment(
                start=start,
                end=end,
                text=text,
                words=words,
                confidence=_segment_confidence(getattr(seg, "avg_logprob", None)),
            )
        )
    return converted


class FasterWhisperASR:
    """ASR local em CPU. O modelo e carregado sob demanda (lazy) e reutilizado."""

    def __init__(
        self,
        model_size: str = "small",
        *,
        compute_type: str = "int8",
        cpu_threads: int = 0,
        whisper_cache_dir: Path | None = None,
        language: str = ASR_LANGUAGE,
    ) -> None:
        self.model_size = model_size
        self.compute_type = compute_type
        self.cpu_threads = max(0, int(cpu_threads))
        self.whisper_cache_dir = Path(whisper_cache_dir) if whisper_cache_dir else None
        self.language = language
        self._model: Any = None
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, settings: Settings) -> FasterWhisperASR:
        return cls(
            settings.whisper_model,
            compute_type=settings.whisper_compute_type,
            cpu_threads=settings.effective_cpu_threads,
            whisper_cache_dir=settings.whisper_cache_dir(),
        )

    def _create_model(self, *, local_files_only: bool) -> Any:
        disable_onnx_telemetry()  # o VAD (`vad_filter`) abre uma sessao ORT
        install_faster_whisper_audio_adapter()
        from faster_whisper import WhisperModel

        download_root = str(self.whisper_cache_dir) if self.whisper_cache_dir else None
        return WhisperModel(
            self.model_size,
            device="cpu",
            compute_type=self.compute_type,
            cpu_threads=self.cpu_threads,
            download_root=download_root,
            local_files_only=local_files_only,
            use_auth_token=False,  # modelos publicos: nunca envia HF_TOKEN
        )

    def _load_model(self) -> Any:
        with self._lock:
            if self._model is None:
                if self.whisper_cache_dir is not None:
                    self.whisper_cache_dir.mkdir(parents=True, exist_ok=True)
                try:
                    # Cache local primeiro (offline); so baixa se o modelo ainda nao existir.
                    self._model = self._create_model(local_files_only=True)
                except (OSError, ValueError, RuntimeError):
                    self._model = self._create_model(local_files_only=False)
            return self._model

    def transcribe(
        self, samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE
    ) -> list[RawASRSegment]:
        if sample_rate != TARGET_SAMPLE_RATE:
            raise ValueError("FasterWhisperASR espera audio 16 kHz mono.")
        audio = np.ascontiguousarray(np.asarray(samples, dtype=np.float32).reshape(-1))
        if audio.size == 0:
            raise AudioDecodeError("Audio vazio para transcricao.")
        model = self._load_model()
        segments, _info = model.transcribe(
            audio,
            language=self.language,
            vad_filter=True,
            word_timestamps=True,
        )
        return convert_whisper_segments(segments)

    def close(self) -> None:
        """Libera o modelo CTranslate2 (recarregado sob demanda no proximo `transcribe`)."""
        with self._lock:
            self._model = None


def create_asr(provider: ASRProvider | str, settings: Settings) -> ASRProtocol:
    """Factory multi-provider. `ValueError` para provedor desconhecido."""
    resolved = ASRProvider(provider)
    if resolved == ASRProvider.FASTER_WHISPER:
        return FasterWhisperASR.from_settings(settings)
    if resolved == ASRProvider.COHERE_TRANSCRIBE:
        from cras_atas.services.asr_cohere import CohereTranscribeASR

        return CohereTranscribeASR.from_settings(settings)
    raise ValueError(f"Provedor ASR nao suportado: {provider}")
