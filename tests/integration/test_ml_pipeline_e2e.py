"""AC-06: pipeline ML real (sem PyAV) sobre reuniao sintetica PT-BR com 2 falantes.

Roda apenas com `-m ml_e2e` (modelos publicos baixados por `scripts/download-models.ps1`):

    $env:CRAS_TEST_WHISPER_MODEL='tiny'
    uv run pytest tests/integration/test_ml_pipeline_e2e.py -m ml_e2e -v

O audio e gerado por TTS local (SAPI pt-BR no Windows, espeak-ng no Linux) e recodificado em
`.webm`/Opus pelo FFmpeg do `imageio-ffmpeg`; nenhum audio real e usado ou versionado.
"""

from __future__ import annotations

import os
import sys
import time
import unicodedata
from pathlib import Path

import pytest
from tests.fixtures.generate_synthetic_meeting import (
    FORMAT_CODEC_ARGS,
    SCRIPT_KEYWORDS,
    SyntheticAudioUnavailableError,
    generate_encoded_audio,
    synthesize_meeting,
)

from cras_atas.config import shared_models_root
from cras_atas.services.alignment import align_transcript_and_diarization
from cras_atas.services.asr import FasterWhisperASR, is_audio_adapter_installed
from cras_atas.services.audio import decode_to_pcm16k_mono, probe_audio_file
from cras_atas.services.diarization import SherpaOnnxDiarizer
from cras_atas.services.models import ensure_diarization_models

pytestmark = pytest.mark.ml_e2e

# Lidas na importacao: o fixture autouse `_isolated_env` do conftest remove `CRAS_*` do ambiente.
WHISPER_MODEL = os.environ.get("CRAS_TEST_WHISPER_MODEL", "tiny").strip() or "tiny"
MODELS_DIR = Path(os.environ.get("CRAS_MODELS_DIR", "").strip() or shared_models_root())
MIN_KEYWORDS = 4


@pytest.fixture(autouse=True)
def _only_when_selected(request: pytest.FixtureRequest) -> None:
    if "ml_e2e" not in (request.config.getoption("-m") or ""):
        pytest.skip("Teste ML real: rode com -m ml_e2e (modelos baixados).")


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _dominant_speaker(segments: list, start: float, end: float) -> str | None:
    overlap: dict[str, float] = {}
    for seg in segments:
        shared = min(end, seg.end_sec) - max(start, seg.start_sec)
        if shared > 0:
            overlap[seg.speaker_key] = overlap.get(seg.speaker_key, 0.0) + shared
    return max(overlap, key=lambda key: overlap[key]) if overlap else None


def test_real_ml_pipeline_on_synthetic_ptbr_meeting(tmp_path: Path) -> None:
    timings: dict[str, float] = {}
    started = time.perf_counter()
    segmentation_model, embedding_model = ensure_diarization_models(MODELS_DIR)
    timings["models"] = time.perf_counter() - started

    started = time.perf_counter()
    try:
        meeting = synthesize_meeting(tmp_path / "reuniao_sintetica.wav")
    except SyntheticAudioUnavailableError as exc:
        pytest.skip(f"TTS PT-BR indisponivel neste host: {exc}")
    ext, codec_args = FORMAT_CODEC_ARGS["webm_opus"]
    encoded = generate_encoded_audio(meeting.path, tmp_path / f"reuniao_sintetica{ext}", codec_args)
    timings["synth"] = time.perf_counter() - started
    assert len(meeting.turns) == 4

    started = time.perf_counter()
    probe_audio_file(encoded)
    samples, duration = decode_to_pcm16k_mono(encoded)
    timings["decode"] = time.perf_counter() - started
    assert samples.dtype.name == "float32"
    assert samples.ndim == 1
    assert duration == pytest.approx(meeting.duration_sec, abs=0.5)

    started = time.perf_counter()
    asr = FasterWhisperASR(WHISPER_MODEL, whisper_cache_dir=MODELS_DIR / "whisper")
    asr_segments = asr.transcribe(samples, 16000)
    timings["asr"] = time.perf_counter() - started

    started = time.perf_counter()
    diarizer = SherpaOnnxDiarizer(segmentation_model, embedding_model)
    turns = diarizer.diarize(samples, 16000)
    timings["diarization"] = time.perf_counter() - started

    speakers, segments = align_transcript_and_diarization(asr_segments, turns)
    transcript = " ".join(seg.text for seg in segments)
    print(f"\n[ml_e2e] whisper={WHISPER_MODEL} duracao={duration:.1f}s tempos={timings}")
    for seg in segments:
        print(f"[ml_e2e] {seg.start_sec:7.2f}-{seg.end_sec:7.2f} {seg.speaker_key}: {seg.text}")

    # Sem PyAV em nenhum ponto do pipeline (Smart App Control bloqueia a DLL do av).
    assert "av" not in sys.modules
    assert is_audio_adapter_installed()

    # Transcricao PT-BR coerente com o roteiro sintetico.
    folded = _fold(transcript)
    hits = [kw for kw in SCRIPT_KEYWORDS if _fold(kw) in folded]
    assert len(hits) >= MIN_KEYWORDS, f"palavras do roteiro reconhecidas: {hits}"

    # >= 2 falantes com chaves estaveis.
    keys = {seg.speaker_key for seg in segments}
    assert {"SPEAKER_01", "SPEAKER_02"} <= keys
    assert len(speakers) >= 2
    assert len({turn.speaker for turn in turns}) >= 2

    # Timestamps validos e crescentes.
    assert segments
    assert all(seg.start_sec < seg.end_sec for seg in segments)
    starts = [seg.start_sec for seg in segments]
    assert starts == sorted(starts)
    assert [seg.seq_index for seg in segments] == list(range(len(segments)))
    assert segments[-1].end_sec <= duration + 0.5

    # Falantes alternam como no roteiro (1, 2, 1, 2).
    dominant = [_dominant_speaker(segments, t.start, t.end) for t in meeting.turns]
    assert None not in dominant, dominant
    assert dominant[0] == dominant[2], dominant
    assert dominant[1] == dominant[3], dominant
    assert dominant[0] != dominant[1], dominant
