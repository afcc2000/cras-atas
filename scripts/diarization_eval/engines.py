"""Motores A, B e C (plano 4.7). Os pacotes pesados só entram quando o motor é usado.

Cada motor tem três passos: `prepare()` (imports, fora do relógio), `load()` (cria os
objetos do modelo, é o `t_load_s`) e `diarize(amostras)` (é o `t_proc_s`).
"""

from __future__ import annotations

import importlib.util
import sys
import types
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from scripts.diarization_eval import contracts, integrity

MIN_DURATION_ON = 0.3
MIN_DURATION_OFF = 0.5
SAMPLE_RATE = 16_000
CPU_NAMES = ("cpu", "CPUExecutionProvider")
NEMOTRON_MODULE = "diar_eval_nemotron"
NEMOTRON_MODEL = "model.int8.onnx"

# Arquivos de cada candidato, pelos ids de `assets.json`. B usa a segmentação de A.
MODEL_ASSETS = {
    "A": ("A-segmentation", "A-embedding"),
    "B": ("A-segmentation", "B-embedding"),
    "C": ("C-model", "C-preprocessor", "C-constants", "C-diarize"),
}


def speaker_count_given_to_engine(
    stage: str, candidate: str, recording: str, threads: int
) -> int | None:
    """O número de vozes só é informado na E7, em A e B, nas `med-*` com 8 threads (4.3)."""
    informed = (
        stage == "E7"
        and candidate in ("A", "B")
        and recording.startswith("med-")
        and threads == contracts.THREADS
    )
    return contracts.RECORDING_SPEAKERS[recording] if informed else None


class SherpaEngine:
    """A e B: o `SherpaOnnxDiarizer` do app, sem alteração."""

    def __init__(
        self,
        segmentation: Path,
        embedding: Path,
        *,
        threshold: float,
        threads: int,
        speakers: int | None,
    ) -> None:
        self._arguments = (segmentation, embedding)
        self._options = {
            "threshold": threshold,
            "min_duration_on": MIN_DURATION_ON,
            "min_duration_off": MIN_DURATION_OFF,
            "num_threads": threads,
        }
        self._speakers = speakers

    def prepare(self) -> None:
        import sherpa_onnx  # noqa: F401

        from cras_atas.services import diarization

        self._module = diarization

    def load(self) -> None:
        self._engine = self._module.SherpaOnnxDiarizer(*self._arguments, **self._options)
        # O app cria o motor só no primeiro uso; aqui ele é forçado, para cair no t_load_s.
        self._engine._runtime(self._module.num_clusters_for(self._speakers))

    def diarize(self, samples: Any) -> list[list[Any]]:
        turns = self._engine.diarize(samples, SAMPLE_RATE, expected_speakers=self._speakers)
        return [[turn.start, turn.end, str(turn.speaker)] for turn in turns]

    def providers(self) -> Sequence[str]:
        return ("cpu",)  # o app fixa provider="cpu" nas duas sessões


class NemotronEngine:
    """C: o `diarize.py` do export, só importado se o blob git bater (4.4)."""

    def __init__(self, folder: Path, *, threshold: float, threads: int, git_blob: str) -> None:
        self._folder = folder
        self._threshold = threshold
        self._threads = threads
        self._git_blob = git_blob

    def prepare(self) -> None:
        source = self._folder / "diarize.py"
        integrity.require_git_blob(source, self._git_blob)
        # O `diarize.py` importa `soundfile` no topo, mas só o usa na própria CLI. O áudio
        # vai em memória, então entra um stub vazio no lugar.
        sys.modules["soundfile"] = types.ModuleType("soundfile")
        spec = importlib.util.spec_from_file_location(NEMOTRON_MODULE, source)
        module = importlib.util.module_from_spec(spec)
        sys.modules[NEMOTRON_MODULE] = module
        spec.loader.exec_module(module)
        self._module = module

    def load(self) -> None:
        self._engine = self._module.OnnxDiarizer(
            self._folder, threads=self._threads, model_filename=NEMOTRON_MODEL
        )

    def diarize(self, samples: Any) -> list[list[Any]]:
        probabilities = self._engine.diarize(samples, SAMPLE_RATE)
        segments = self._module.extract_speaker_dict(probabilities, self._threshold)
        return [[s["Start"], s["End"], str(s["Speaker"])] for s in segments]

    def providers(self) -> Sequence[str]:
        sessions = (self._engine.preprocessor_core, self._engine.model)
        return tuple(name for session in sessions for name in session.get_providers())


def provider_name(providers: Sequence[str]) -> str:
    """`cpu` se todas as sessões usam só CPU; senão, os nomes achados."""
    others = sorted({name for name in providers if name not in CPU_NAMES})
    return ",".join(others) if others else "cpu"


def build_engine(job: dict[str, Any]) -> SherpaEngine | NemotronEngine:
    """Motor do pedido que o runner gravou para o worker."""
    spec = contracts.RunSpec(**job["spec"])
    files = {name: Path(path) for name, path in job["files"].items()}
    if spec.candidate == "C":
        return NemotronEngine(
            files["C-diarize"].parent,
            threshold=float(spec.param),
            threads=spec.threads,
            git_blob=job["git_blob"],
        )
    embedding = "A-embedding" if spec.candidate == "A" else "B-embedding"
    return SherpaEngine(
        files["A-segmentation"],
        files[embedding],
        threshold=float(spec.param),
        threads=spec.threads,
        speakers=speaker_count_given_to_engine(
            spec.stage, spec.candidate, spec.recording, spec.threads
        ),
    )
