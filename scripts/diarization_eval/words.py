"""E3: palavras congeladas, com o ASR do app (whisper `small`, offline; plano 4.7)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.diarization_eval import contracts, integrity, pc_state, publish, runner, worker

WHISPER_MODEL = "small"
WHISPER_REPO = "models--Systran--faster-whisper-small"


def require_whisper(models_root: Path) -> None:
    """O modelo é lido no cache do app. Se não estiver lá, parar; nunca baixar."""
    found = (models_root / "whisper" / WHISPER_REPO / "snapshots").glob("*/model.bin")
    if not any(found):
        raise contracts.UsageError(
            "O whisper `small` não está no cache de modelos do app. O estudo não baixa: "
            "avise o Maestro."
        )


def create_transcriber() -> Callable[[Any], list]:
    os.environ.update(contracts.OFFLINE_ENV)  # antes de importar o huggingface_hub
    models_root = contracts.app_models_root()
    require_whisper(models_root)
    from cras_atas.config import Settings
    from cras_atas.services.asr import ASRProvider, create_asr

    settings = Settings(
        _env_file=None,
        models_dir=str(models_root),
        whisper_model=WHISPER_MODEL,
        whisper_compute_type="int8",
    )
    engine = create_asr(ASRProvider.FASTER_WHISPER, settings)
    return lambda samples: engine.transcribe(samples, 16_000)


def words_of(segments: Sequence[Any]) -> list[dict]:
    return [
        {
            "start": round(word.start, 3),
            "end": round(word.end, 3),
            "text": word.word,
            "segment": index,
        }
        for index, segment in enumerate(segments)
        for word in segment.words
    ]


def write_words(results_dir: Path, recording: str, wav_sha256: str, words: list[dict]) -> Path:
    document = {
        "schema": contracts.SCHEMA_VERSION,
        "inputs": {f"{recording}.wav": wav_sha256},
        "recording": recording,
        "words": words,
    }
    contracts.validate_result("palavras", document)
    path = results_dir / "palavras" / f"{recording}.json"
    publish.write_publishable(path, document)
    return path


def _already_done(results_dir: Path, recording: str, wav_sha256: str) -> bool:
    path = results_dir / "palavras" / f"{recording}.json"
    if not path.is_file():
        return False
    document = json.loads(path.read_text(encoding="utf-8"))
    return document.get("inputs", {}).get(f"{recording}.wav") == wav_sha256


def cmd_words(args: Any) -> int:
    cache, window = runner.open_window(args)
    manifest_path = contracts.RESULTS_DIR / "manifesto.json"
    manifest = integrity._load_manifest(manifest_path)
    with runner.study_lock(cache), pc_state.keep_awake():
        transcribe = None
        for recording in runner.measurement_recordings(manifest):
            audio = runner.verify_audio(cache.sub("wav"), recording, manifest_path)
            if _already_done(contracts.RESULTS_DIR, recording, audio.sha256):
                continue
            runner.check_stop(cache)
            try:
                pc_state.check(require_idle=False)  # tomada; a E3 não mede tempo
            except pc_state.PcNotReadyError as error:
                raise contracts.WindowError(str(error)) from error
            window.require_time(runner.forecast_s(audio.duration, ()), datetime.now(UTC))
            transcribe = transcribe or create_transcriber()
            words = words_of(transcribe(worker.read_wav(audio.path)))
            runner.check_stop(cache)  # pedida durante a transcrição: descarta a parcial
            write_words(contracts.RESULTS_DIR, recording, audio.sha256, words)
            print(f"{recording}: {len(words)} palavras")
    return 0
