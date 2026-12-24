"""Síntese por voz e alocação de vozes nas gravações (plano 4.5, etapa E1).

`synthesize` devolve a fala em 16 kHz mono e guarda o WAV por voz e texto no cache do estudo:
o que está em cache é a referência. Piper e Supertonic rodam pelo `sherpa-onnx` do app; Maria
e Daniel pelo Windows PowerShell 5.1, com o texto entregue por arquivo UTF-8.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
VOICES_PATH = HERE.parents[1] / "tests" / "fixtures" / "diarization_eval" / "vozes.json"
SAMPLE_RATE = 16_000
SUPERTONIC_SEED = 2026
TTS_TIMEOUT_SEC = 120
WINDOWS_SCRIPTS = {"sapi": "tts_sapi.ps1", "onecore": "tts_onecore.ps1"}
SUPERTONIC_FILES = {
    "duration_predictor": "duration_predictor.int8.onnx",
    "text_encoder": "text_encoder.int8.onnx",
    "vector_estimator": "vector_estimator.int8.onnx",
    "vocoder": "vocoder.int8.onnx",
    "tts_json": "tts.json",
    "unicode_indexer": "unicode_indexer.bin",
    "voice_style": "voice.bin",
}

# Alocação fixa do plano: posições na ordem de entrada (1 = primeira voz aceita).
MEASUREMENT = {
    "med-2a": (1, 2),
    "med-2b": (3, 4),
    "med-3a": (1, 3, 5),
    "med-3b": (2, 4, 6),
    "med-4a": (1, 2, 3, 4),
    "med-4b": (3, 4, 5, 6),
    "med-5": (1, 2, 3, 4, 5),
    "med-6": (1, 2, 3, 4, 5, 6),
}
FULL_BAND = {"med-8": tuple(range(1, 9)), "ram-60": tuple(range(1, 9))}
# Com 6 ou 7 aceitas: med-6b usa as vozes de med-6, com outro roteiro.
REDUCED_BAND = {"med-6b": tuple(range(1, 7)), "ram-60": tuple(range(1, 7))}
CALIBRATION_OWN_VOICES = {
    "cal-2": (9, 10),
    "cal-3": (11, 12, 13),
    "cal-4": (9, 11, 12, 14),
    "cal-6": (9, 10, 11, 12, 13, 14),
}
CALIBRATION_REPEATED = {
    "cal-2": (5, 6),
    "cal-3": (1, 4, 6),
    "cal-4": (2, 3, 5, 6),
    "cal-6": (1, 2, 3, 4, 5, 6),
}

Engine = Callable[[dict, str, Path], tuple[np.ndarray, int]]


def load_voices(path: Path = VOICES_PATH) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["voices"]


def package_files(voice: dict) -> list[str]:
    """Arquivos que a voz usa dentro da pasta do pacote (vazio para as vozes do Windows)."""
    if voice["engine"] == "piper":
        return [voice["model"], "tokens.txt", "espeak-ng-data"]
    if voice["engine"] == "supertonic":
        return list(SUPERTONIC_FILES.values())
    return []


def allocation(accepted: list[str]) -> dict:
    """Vozes de cada gravação a partir das aceitas na checagem, na ordem de entrada."""
    if len(accepted) < 6:
        raise ValueError(f"só {len(accepted)} vozes distintas (mínimo 6): parar e avisar o Maestro")
    reduced = len(accepted) < 8
    own_voices = len(accepted) >= 14
    positions = dict(MEASUREMENT)
    positions.update(REDUCED_BAND if reduced else FULL_BAND)
    if len(accepted) >= 10:
        positions["estresse-10"] = tuple(range(1, 11))
    positions.update(CALIBRATION_OWN_VOICES if own_voices else CALIBRATION_REPEATED)
    return {
        "band": "5-6" if reduced else "5-8",
        "voice_ids": {voice: f"V{index:02d}" for index, voice in enumerate(accepted, 1)},
        "recordings": {
            name: [accepted[position - 1] for position in chosen]
            for name, chosen in positions.items()
        },
        # Posições das vozes que ganham variação de tom (ids V01T e V02T); a S5 aplica o filtro.
        "pitch_variants": {"ram-60": [1, 2]} if reduced else {},
        "calibration_repeats_measurement": not own_voices,
    }


def synthesize(
    voice_id: str,
    text: str,
    *,
    cache_dir: Path | None = None,
    engine: Engine | None = None,
    resample: Callable[[np.ndarray, int], np.ndarray] | None = None,
) -> tuple[np.ndarray, str]:
    """Amostras float32 em 16 kHz mono e o SHA-256 do WAV em cache."""
    voice = next((item for item in load_voices() if item["id"] == voice_id), None)
    if voice is None:
        raise ValueError(f"voz desconhecida: {voice_id}")
    if cache_dir is None:
        if not os.environ.get("DIAR_EVAL_CACHE"):
            raise ValueError("defina DIAR_EVAL_CACHE com a pasta do estudo, fora do repositório")
        cache_dir = Path(os.environ["DIAR_EVAL_CACHE"])
    cache_dir = Path(cache_dir).resolve()
    folder = cache_dir / "utterances" / voice_id
    path = folder / f"{_cache_key(voice, text)}.wav"
    if not path.is_file():
        folder.mkdir(parents=True, exist_ok=True)
        samples, rate = (engine or _default_engine)(voice, text, cache_dir)
        samples = np.asarray(samples, dtype=np.float32)
        if rate != SAMPLE_RATE:
            samples = (resample or _resample)(samples, rate)
        if not len(samples):
            raise RuntimeError(f"a voz {voice_id} não gerou áudio")
        _write_wav(path, samples)
    samples, _ = _read_wav(path)
    return samples, hashlib.sha256(path.read_bytes()).hexdigest()


def _cache_key(voice: dict, text: str) -> str:
    relevant = {key: voice.get(key) for key in ("engine", "name", "package", "model", "sid")}
    payload = {"voice": relevant, "text": text, "seed": SUPERTONIC_SEED, "rate": SAMPLE_RATE}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _write_wav(path: Path, samples: np.ndarray) -> None:
    pcm = np.clip(np.round(samples * 32768.0), -32768, 32767).astype("<i2")
    part = path.with_name(path.name + ".part")
    with wave.open(str(part), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())
    os.replace(part, path)


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise RuntimeError("esperado WAV PCM de 16 bits")
        channels, rate = wav.getnchannels(), wav.getframerate()
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
    samples = pcm.astype(np.float32) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, rate


def _resample(samples: np.ndarray, rate: int) -> np.ndarray:
    import imageio_ffmpeg

    raw = ["-f", "f32le", "-ac", "1", "-ar"]
    args = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", *raw, str(rate), "-i", "pipe:0"]
    args += [*raw, str(SAMPLE_RATE), "pipe:1"]
    result = subprocess.run(  # noqa: S603 - FFmpeg do imageio-ffmpeg, argumentos fixos, sem shell
        args,
        input=samples.astype("<f4").tobytes(),
        capture_output=True,
        shell=False,
        timeout=TTS_TIMEOUT_SEC,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg terminou com código {result.returncode}")
    return np.frombuffer(result.stdout, dtype="<f4").astype(np.float32)


def _default_engine(voice: dict, text: str, cache_dir: Path) -> tuple[np.ndarray, int]:
    if voice["engine"] in WINDOWS_SCRIPTS:
        return _windows_engine(voice, text, cache_dir)
    return _sherpa_engine(voice, text, cache_dir)


def _windows_engine(voice: dict, text: str, cache_dir: Path) -> tuple[np.ndarray, int]:
    script = HERE / WINDOWS_SCRIPTS[voice["engine"]]
    with tempfile.TemporaryDirectory(dir=cache_dir / "utterances") as temporary:
        text_path = Path(temporary) / "text.txt"
        output_path = Path(temporary) / "speech.wav"
        text_path.write_bytes(text.encode("utf-8"))
        args = [shutil.which("powershell.exe") or "powershell.exe"]
        args += ["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]
        args += [str(script), "-TextPath", str(text_path), "-OutputPath", str(output_path)]
        args += ["-VoiceName", voice["name"]]
        result = subprocess.run(  # noqa: S603 - script do repositório, sem shell; o texto vai em arquivo
            args,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            shell=False,
            timeout=TTS_TIMEOUT_SEC,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0 or not output_path.is_file():
            # A saída de erro pode trazer caminho local, por isso fica de fora.
            raise RuntimeError(f"voz {voice['id']}: PowerShell saiu com {result.returncode}")
        return _read_wav(output_path)


def _sherpa_engine(voice: dict, text: str, cache_dir: Path) -> tuple[np.ndarray, int]:
    import sherpa_onnx

    folder = cache_dir / "voices" / voice["package"]
    if not all((folder / name).exists() for name in package_files(voice)):
        raise FileNotFoundError(
            f"arquivos da voz {voice['id']} não estão em voices/{voice['package']} no cache"
        )
    model = voice.get("model", "")
    tts = _load_tts(voice["engine"], str(folder), model)
    if voice["engine"] == "piper":
        audio = tts.generate(text, sid=0, speed=1.0)
    else:
        generation = sherpa_onnx.GenerationConfig()
        generation.sid = voice["sid"]
        # `extra` devolve uma cópia: atribuir o dicionário inteiro, nunca item a item.
        generation.extra = {"lang": "pt", "seed": str(SUPERTONIC_SEED)}
        audio = tts.generate(text, generation)
    return np.asarray(audio.samples, dtype=np.float32), audio.sample_rate


@lru_cache(maxsize=8)
def _load_tts(engine: str, folder: str, model: str):
    import sherpa_onnx

    base = Path(folder)
    if engine == "piper":
        family = {
            "vits": sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(base / model),
                lexicon="",
                tokens=str(base / "tokens.txt"),
                data_dir=str(base / "espeak-ng-data"),
                noise_scale=0.0,
                noise_scale_w=0.0,
            )
        }
    else:
        files = {key: str(base / name) for key, name in SUPERTONIC_FILES.items()}
        family = {"supertonic": sherpa_onnx.OfflineTtsSupertonicModelConfig(**files)}
    # Uma thread: a mesma voz e o mesmo texto precisam repetir o mesmo áudio.
    config = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(**family, num_threads=1, provider="cpu")
    )
    if not config.validate():
        raise RuntimeError("configuração de voz recusada pelo sherpa-onnx")
    return sherpa_onnx.OfflineTts(config)
