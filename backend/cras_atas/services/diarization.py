"""Diarizacao local com `sherpa-onnx` `OfflineSpeakerDiarization` (ONNX Runtime CPU, sem HF_TOKEN).

Modelos (ADR-0002): segmentacao `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx` e
embedding `nemo_en_titanet_small.onnx`, ambos baixados de GitHub Releases publicos para o cache
compartilhado por `scripts/download-models.ps1` ou `cras_atas.services.models`.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

import numpy as np

from cras_atas.schemas import RawDiarizationTurn
from cras_atas.services.audio import TARGET_SAMPLE_RATE

if TYPE_CHECKING:
    from cras_atas.config import Settings

DEFAULT_THRESHOLD = 0.55
DEFAULT_MIN_DURATION_ON = 0.3
DEFAULT_MIN_DURATION_OFF = 0.5
MAX_EXPECTED_SPEAKERS = 20
_AUTO_CLUSTERS = -1


class DiarizationError(RuntimeError):
    """Modelos ausentes/invalidos ou falha do runtime de diarizacao."""


@runtime_checkable
class DiarizerProtocol(Protocol):
    def diarize(
        self,
        samples: np.ndarray,
        sample_rate: int = TARGET_SAMPLE_RATE,
        expected_speakers: int | None = None,
    ) -> list[RawDiarizationTurn]: ...


def num_clusters_for(expected_speakers: int | None) -> int:
    """`expected_speakers` valido (1..20) fixa o numero de clusters; senao, automatico (-1)."""
    if expected_speakers is None:
        return _AUTO_CLUSTERS
    value = int(expected_speakers)
    if value < 1 or value > MAX_EXPECTED_SPEAKERS:
        raise ValueError(f"expected_speakers deve estar entre 1 e {MAX_EXPECTED_SPEAKERS}.")
    return value


class SherpaOnnxDiarizer:
    """Adaptador `sherpa-onnx`. Instancias do runtime sao cacheadas por numero de clusters."""

    def __init__(
        self,
        segmentation_model: Path,
        embedding_model: Path,
        *,
        threshold: float = DEFAULT_THRESHOLD,
        min_duration_on: float = DEFAULT_MIN_DURATION_ON,
        min_duration_off: float = DEFAULT_MIN_DURATION_OFF,
        num_threads: int = 1,
    ) -> None:
        self.segmentation_model = Path(segmentation_model)
        self.embedding_model = Path(embedding_model)
        self.threshold = float(threshold)
        self.min_duration_on = float(min_duration_on)
        self.min_duration_off = float(min_duration_off)
        self.num_threads = max(1, int(num_threads))
        self._runtimes: dict[int, Any] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, settings: Settings) -> SherpaOnnxDiarizer:
        return cls(
            settings.segmentation_model_path(),
            settings.embedding_model_path(),
            threshold=settings.diarization_threshold,
            min_duration_on=settings.diarization_min_on,
            min_duration_off=settings.diarization_min_off,
            num_threads=settings.effective_cpu_threads,
        )

    def _check_models(self) -> None:
        for path in (self.segmentation_model, self.embedding_model):
            if not path.is_file() or path.stat().st_size == 0:
                raise DiarizationError(
                    f"Modelo de diarizacao ausente: {path.name}. "
                    "Rode scripts/download-models.ps1."
                )

    def build_config(self, num_clusters: int) -> Any:
        import sherpa_onnx

        return sherpa_onnx.OfflineSpeakerDiarizationConfig(
            segmentation=sherpa_onnx.OfflineSpeakerSegmentationModelConfig(
                pyannote=sherpa_onnx.OfflineSpeakerSegmentationPyannoteModelConfig(
                    model=str(self.segmentation_model)
                ),
                num_threads=self.num_threads,
                provider="cpu",
            ),
            embedding=sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(self.embedding_model),
                num_threads=self.num_threads,
                provider="cpu",
            ),
            clustering=sherpa_onnx.FastClusteringConfig(
                num_clusters=num_clusters, threshold=self.threshold
            ),
            min_duration_on=self.min_duration_on,
            min_duration_off=self.min_duration_off,
        )

    def _runtime(self, num_clusters: int) -> Any:
        with self._lock:
            runtime = self._runtimes.get(num_clusters)
            if runtime is None:
                self._check_models()
                import sherpa_onnx

                config = self.build_config(num_clusters)
                if not config.validate():
                    raise DiarizationError("Configuracao de diarizacao invalida.")
                runtime = sherpa_onnx.OfflineSpeakerDiarization(config)
                self._runtimes[num_clusters] = runtime
            return runtime

    def diarize(
        self,
        samples: np.ndarray,
        sample_rate: int = TARGET_SAMPLE_RATE,
        expected_speakers: int | None = None,
    ) -> list[RawDiarizationTurn]:
        runtime = self._runtime(num_clusters_for(expected_speakers))
        if sample_rate != runtime.sample_rate:
            raise ValueError(f"Diarizacao espera audio {runtime.sample_rate} Hz mono.")
        audio = np.ascontiguousarray(np.asarray(samples, dtype=np.float32).reshape(-1))
        if audio.size == 0:
            return []
        result = runtime.process(audio)
        turns: list[RawDiarizationTurn] = []
        for seg in result.sort_by_start_time():
            start = max(0.0, float(seg.start))
            end = max(start, float(seg.end))
            if end <= start:
                continue
            turns.append(RawDiarizationTurn(start=start, end=end, speaker=int(seg.speaker)))
        return turns
