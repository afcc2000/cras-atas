"""Gerador deterministico de audio sintetico (zero voz humana real, zero binario versionado).

- `generate_synthetic_meeting_wav`: reuniao ficticia PT-BR com 2 falantes e 4 turnos. No Windows usa
  SAPI (`System.Speech`, voz `Microsoft Maria Desktop`); no Linux, `espeak-ng -v pt-br`. Os turnos
  do Falante 2 recebem deslocamento de pitch/formantes com filtros core do FFmpeg empacotado no
  `imageio-ffmpeg` (`asetrate`/`aresample`/`atempo`). Saida: WAV PCM 16 kHz mono 16-bit.
- `generate_tone_wav`: tom estereo deterministico (NumPy + `wave`, sem TTS) para testes rapidos.
- `generate_encoded_audio`: recodifica um WAV em `.mp3`, `.m4a`, `.webm` ou `.ogg` no `tmp_path`.

Todos os subprocessos usam `shell=False`, lista fixa de argumentos, `-nostdin` e `timeout`.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
SILENCE_BETWEEN_TURNS_SEC = 0.8
LEADING_SILENCE_SEC = 0.3
SAPI_VOICE = "Microsoft Maria Desktop"
SAPI_CULTURE = "pt-BR"
VOICE_SHIFT_FILTER = "asetrate=16000*0.76,aresample=16000,atempo=1.315"
TTS_TIMEOUT_SEC = 180
FFMPEG_TIMEOUT_SEC = 120
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


@dataclass(frozen=True)
class ScriptTurn:
    speaker: int
    text: str


# Roteiro ficticio (sem nomes, CPFs, enderecos ou qualquer dado pessoal).
MEETING_SCRIPT: tuple[ScriptTurn, ...] = (
    ScriptTurn(
        1,
        "Bom dia a todos. Vamos começar a reunião da equipe do Cras. O primeiro assunto é o "
        "orçamento da oficina de artesanato para o próximo mês.",
    ),
    ScriptTurn(
        2,
        "Obrigada. Eu revisei o orçamento ontem e acredito que precisamos de mais recursos "
        "para comprar materiais. Também sugiro atualizar o cronograma das visitas.",
    ),
    ScriptTurn(
        1,
        "Concordo. Então fica decidido que vamos aprovar o orçamento da oficina. A equipe "
        "técnica vai entregar o relatório na próxima sexta-feira.",
    ),
    ScriptTurn(
        2,
        "Perfeito. Eu fico responsável por enviar o cronograma atualizado para todos até "
        "quarta-feira. Obrigada pela participação de todos.",
    ),
)
# Palavras do roteiro usadas para conferir que a transcricao e PT-BR coerente.
SCRIPT_KEYWORDS: tuple[str, ...] = (
    "reunião",
    "orçamento",
    "oficina",
    "artesanato",
    "materiais",
    "cronograma",
    "relatório",
    "equipe",
    "sexta-feira",
    "quarta-feira",
    "obrigada",
)

# Codecs usados para gerar cada formato contratado a partir de um WAV.
FORMAT_CODEC_ARGS: dict[str, tuple[str, list[str]]] = {
    "wav": (".wav", ["-c:a", "pcm_s16le"]),
    "mp3": (".mp3", ["-c:a", "libmp3lame", "-b:a", "64k"]),
    "m4a_aac": (".m4a", ["-c:a", "aac", "-b:a", "64k"]),
    "webm_opus": (".webm", ["-c:a", "libopus", "-b:a", "48k"]),
    "ogg_vorbis": (".ogg", ["-c:a", "libvorbis", "-q:a", "3"]),
    "ogg_opus": (".ogg", ["-c:a", "libopus", "-b:a", "48k"]),
}

_SAPI_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voices = @(
        $synth.GetInstalledVoices() | Where-Object { $_.Enabled } | ForEach-Object { $_.VoiceInfo }
    )
    $voice = $voices | Where-Object { $_.Name -eq $env:CRAS_TTS_VOICE } | Select-Object -First 1
    if (-not $voice) {
        $voice = $voices |
            Where-Object { $_.Culture.Name -eq $env:CRAS_TTS_CULTURE } |
            Select-Object -First 1
    }
    if (-not $voice) { exit 3 }
    $synth.SelectVoice($voice.Name)
    $synth.Rate = 0
    $bits = [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen
    $mono = [System.Speech.AudioFormat.AudioChannel]::Mono
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, $bits, $mono)
    $count = [int]$env:CRAS_TTS_COUNT
    for ($i = 0; $i -lt $count; $i++) {
        $out = [Environment]::GetEnvironmentVariable('CRAS_TTS_OUT_' + $i)
        $synth.SetOutputToWaveFile($out, $format)
        $synth.Speak([Environment]::GetEnvironmentVariable('CRAS_TTS_TEXT_' + $i))
    }
    $synth.SetOutputToNull()
}
finally {
    $synth.Dispose()
}
exit 0
"""


class SyntheticAudioUnavailableError(RuntimeError):
    """Nenhum TTS PT-BR disponivel neste host (o teste deve fazer `pytest.skip`)."""


@dataclass(frozen=True)
class TurnTiming:
    speaker: int
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class SyntheticMeeting:
    path: Path
    duration_sec: float
    turns: tuple[TurnTiming, ...]


def ffmpeg_exe() -> str:
    import imageio_ffmpeg

    return str(imageio_ffmpeg.get_ffmpeg_exe())


def _run(args: list[str], timeout_sec: float, env: dict[str, str] | None = None) -> None:
    result = subprocess.run(  # noqa: S603 - executaveis fixos (FFmpeg do imageio-ffmpeg/TTS), argumentos fixos sem shell e caminhos em tmp
        args,
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout_sec,
        check=False,
        env=env,
        creationflags=_CREATION_FLAGS,
    )
    if result.returncode != 0:
        tool = Path(args[0]).name
        raise RuntimeError(f"{tool} terminou com codigo {result.returncode}")


def _abs(path: Path) -> str:
    return str(Path(path).resolve())


def generate_encoded_audio(src_wav: Path, output_path: Path, codec_args: list[str]) -> Path:
    """Recodifica `src_wav` (ex.: `.mp3`, `.m4a`, `.webm`, `.ogg`) via `imageio-ffmpeg`."""
    if not all(isinstance(arg, str) for arg in codec_args):
        raise TypeError("codec_args deve ser uma lista de strings.")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    args = [ffmpeg_exe(), "-nostdin", "-v", "error", "-y", "-i", _abs(src_wav), "-vn"]
    args += list(codec_args)
    args.append(_abs(output_path))
    _run(args, FFMPEG_TIMEOUT_SEC)
    return output_path


def generate_tone_wav(
    output_path: Path,
    duration_sec: float = 2.0,
    sample_rate: int = 44100,
    channels: int = 2,
) -> Path:
    """Tom deterministico (440 Hz / 660 Hz) em WAV PCM 16-bit, sem TTS."""
    frames = round(duration_sec * sample_rate)
    t = np.arange(frames, dtype=np.float64) / sample_rate
    left = 0.4 * np.sin(2 * np.pi * 440.0 * t)
    columns = [left] if channels == 1 else [left, 0.4 * np.sin(2 * np.pi * 660.0 * t)]
    data = np.stack(columns, axis=1)
    pcm = np.clip(data * 32767.0, -32768, 32767).astype("<i2")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as wav:
        wav.setnchannels(len(columns))
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return output_path


def _sapi_synthesize(texts: list[str], outputs: list[Path]) -> None:
    powershell = shutil.which("powershell.exe") or shutil.which("powershell")
    if not powershell:
        raise SyntheticAudioUnavailableError("PowerShell indisponivel para SAPI.")
    env = dict(os.environ)
    env["CRAS_TTS_VOICE"] = SAPI_VOICE
    env["CRAS_TTS_CULTURE"] = SAPI_CULTURE
    env["CRAS_TTS_COUNT"] = str(len(texts))
    for index, (text, out) in enumerate(zip(texts, outputs, strict=True)):
        env[f"CRAS_TTS_TEXT_{index}"] = text
        env[f"CRAS_TTS_OUT_{index}"] = _abs(out)
    encoded = base64.b64encode(_SAPI_SCRIPT.encode("utf-16-le")).decode("ascii")
    args = [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    try:
        _run(args, TTS_TIMEOUT_SEC, env=env)
    except RuntimeError as exc:
        raise SyntheticAudioUnavailableError(f"SAPI PT-BR indisponivel ({exc}).") from None


def _espeak_synthesize(texts: list[str], outputs: list[Path]) -> None:
    espeak = shutil.which("espeak-ng")
    if not espeak:
        raise SyntheticAudioUnavailableError("espeak-ng indisponivel.")
    for text, out in zip(texts, outputs, strict=True):
        try:
            _run([espeak, "-v", "pt-br", "-s", "150", "-w", _abs(out), text], TTS_TIMEOUT_SEC)
        except RuntimeError as exc:
            raise SyntheticAudioUnavailableError(f"espeak-ng falhou ({exc}).") from None


def _synthesize(texts: list[str], outputs: list[Path]) -> None:
    if sys.platform == "win32":
        _sapi_synthesize(texts, outputs)
    else:
        _espeak_synthesize(texts, outputs)


def _normalize_turn(raw_wav: Path, output_wav: Path, shift_voice: bool) -> None:
    args = [ffmpeg_exe(), "-nostdin", "-v", "error", "-y", "-i", _abs(raw_wav)]
    if shift_voice:
        args += ["-af", VOICE_SHIFT_FILTER]
    args += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", _abs(output_wav)]
    _run(args, FFMPEG_TIMEOUT_SEC)


def _read_pcm16_mono(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != SAMPLE_RATE:
            raise RuntimeError("Turno sintetico fora do formato PCM 16 kHz mono 16-bit.")
        return np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").copy()


def synthesize_meeting(output_path: Path) -> SyntheticMeeting:
    """Gera a reuniao sintetica e devolve caminho, duracao e intervalos de cada turno."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="cras-synth-", dir=output_path.parent))
    try:
        raw = [work_dir / f"turn{i}_raw.wav" for i in range(len(MEETING_SCRIPT))]
        _synthesize([turn.text for turn in MEETING_SCRIPT], raw)
        silence = np.zeros(int(SILENCE_BETWEEN_TURNS_SEC * SAMPLE_RATE), dtype="<i2")
        chunks = [np.zeros(int(LEADING_SILENCE_SEC * SAMPLE_RATE), dtype="<i2")]
        cursor = LEADING_SILENCE_SEC
        timings: list[TurnTiming] = []
        for index, turn in enumerate(MEETING_SCRIPT):
            normalized = work_dir / f"turn{index}.wav"
            _normalize_turn(raw[index], normalized, shift_voice=turn.speaker == 2)
            pcm = _read_pcm16_mono(normalized)
            if pcm.size == 0:
                raise SyntheticAudioUnavailableError("TTS gerou turno vazio.")
            duration = pcm.size / SAMPLE_RATE
            timings.append(TurnTiming(turn.speaker, cursor, cursor + duration, turn.text))
            chunks.extend([pcm, silence])
            cursor += duration + SILENCE_BETWEEN_TURNS_SEC
        audio = np.concatenate(chunks)
        with wave.open(str(output_path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(SAMPLE_RATE)
            wav.writeframes(audio.tobytes())
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return SyntheticMeeting(output_path, audio.size / SAMPLE_RATE, tuple(timings))


def generate_synthetic_meeting_wav(output_path: Path) -> Path:
    """Contrato do plan.md: WAV PCM 16 kHz mono 16-bit com a reuniao sintetica PT-BR."""
    return synthesize_meeting(output_path).path
