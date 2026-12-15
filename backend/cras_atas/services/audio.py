"""Validacao de upload e decodificacao de audio via `imageio-ffmpeg` (sem PyAV, ADR-0002 rev. 2).

Seguranca (plan.md R3):
- o arquivo e salvo sempre como `<audio_root>/<meeting_id>/<uuid4><ext_allowlist>`; o nome
  enviado pelo cliente nunca vai para o disco nem para a linha de comando do FFmpeg;
- o FFmpeg roda via `subprocess.run` com `shell=False`, lista fixa de argumentos, `-nostdin`,
  stdin fechado e `timeout` explicito (30 s no probe, 600 s na decodificacao completa);
- mensagens de erro nunca expoem caminhos completos, stderr do FFmpeg ou dados da reuniao.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from cras_atas.schemas import ErrorCode

if TYPE_CHECKING:
    from starlette.datastructures import UploadFile

ALLOWED_EXTENSIONS = frozenset({".m4a", ".mp3", ".wav", ".webm", ".ogg"})
AUDIO_MIME_TYPES: dict[str, str] = {
    ".m4a": "audio/mp4",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".webm": "audio/webm",
    ".ogg": "audio/ogg",
}
TARGET_SAMPLE_RATE = 16000
UPLOAD_CHUNK_BYTES = 1024 * 1024
PROBE_TIMEOUT_SEC = 30
DECODE_TIMEOUT_SEC = 600
_FLOAT32_BYTES = 4
# Evita abrir janela de console no Windows quando o backend roda sem terminal.
_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


class AudioValidationError(ValueError):
    """Upload rejeitado (`unsupported_format | file_too_large | empty_file | invalid_audio`)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class AudioDecodeError(RuntimeError):
    """Falha ao decodificar um audio ja aceito (marca o job como `audio_decode_failed`)."""

    code: str = "audio_decode_failed"

    def __init__(self, message: str = "Nao foi possivel decodificar o audio.") -> None:
        super().__init__(message)


def resolve_ffmpeg_exe() -> str:
    """Executavel FFmpeg do wheel `imageio-ffmpeg` (honra `IMAGEIO_FFMPEG_EXE`)."""
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except (ImportError, RuntimeError, OSError):
        raise AudioDecodeError(
            "FFmpeg indisponivel: reinstale as dependencias (uv sync) ou defina "
            "IMAGEIO_FFMPEG_EXE apontando para um ffmpeg.exe local."
        ) from None
    if not exe:
        raise AudioDecodeError("FFmpeg indisponivel.")
    return str(exe)


def audio_mime_for(extension: str) -> str:
    """MIME canonico de uma extensao da allowlist."""
    try:
        return AUDIO_MIME_TYPES[extension.lower()]
    except KeyError:
        raise AudioValidationError(
            ErrorCode.UNSUPPORTED_FORMAT, "Formato de audio nao suportado."
        ) from None


def _allowed_extension(filename: str | None) -> str:
    # Apenas o sufixo do nome do cliente e usado, e somente se estiver na allowlist.
    suffix = Path((filename or "").replace("\\", "/")).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise AudioValidationError(
            ErrorCode.UNSUPPORTED_FORMAT,
            "Formato de audio nao suportado. Use .m4a, .mp3, .wav, .webm ou .ogg.",
        )
    return suffix


def _validated_meeting_id(meeting_id: str) -> str:
    try:
        parsed = uuid.UUID(str(meeting_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("meeting_id invalido.") from None
    if str(parsed) != str(meeting_id).lower():
        raise ValueError("meeting_id invalido.")
    return str(parsed)


def _input_arg(audio_path: Path) -> str:
    # Caminho absoluto: nunca comeca com "-" e nao e confundido com opcao/protocolo do FFmpeg.
    return str(Path(audio_path).resolve())


def _run_ffmpeg(args: list[str], timeout_sec: float) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603 - executavel resolvido via imageio_ffmpeg, argumentos fixos sem shell e caminho UUID gerado pelo servidor
        args,
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout_sec,
        check=False,
        creationflags=_CREATION_FLAGS,
    )


def _pcm_from_stdout(stdout: bytes) -> np.ndarray:
    usable = len(stdout) - (len(stdout) % _FLOAT32_BYTES)
    return np.frombuffer(stdout[:usable], dtype=np.float32).copy()


def probe_audio_file(audio_path: Path, timeout_sec: int = PROBE_TIMEOUT_SEC) -> None:
    """Probe rapido (1 s de audio) para rejeitar arquivo corrompido antes de enfileirar."""
    path = Path(audio_path)
    if not path.is_file():
        raise AudioValidationError(ErrorCode.INVALID_AUDIO, "Arquivo de audio inexistente.")
    args = [
        resolve_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-i",
        _input_arg(path),
        "-t",
        "1",
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(TARGET_SAMPLE_RATE),
        "-f",
        "f32le",
        "pipe:1",
    ]
    try:
        result = _run_ffmpeg(args, timeout_sec)
    except subprocess.TimeoutExpired:
        raise AudioValidationError(
            ErrorCode.INVALID_AUDIO, "Tempo esgotado ao validar o audio."
        ) from None
    except OSError:
        raise AudioValidationError(
            ErrorCode.INVALID_AUDIO, "Nao foi possivel validar o audio."
        ) from None
    if result.returncode != 0 or len(result.stdout) < _FLOAT32_BYTES:
        raise AudioValidationError(
            ErrorCode.INVALID_AUDIO, "Arquivo de audio invalido ou corrompido."
        )


def _decode(
    audio_path: Path, sample_rate: int, channels: int, timeout_sec: float
) -> np.ndarray:
    path = Path(audio_path)
    if not path.is_file():
        raise AudioDecodeError("Arquivo de audio inexistente.")
    if sample_rate <= 0:
        raise ValueError("sample_rate deve ser positivo.")
    args = [
        resolve_ffmpeg_exe(),
        "-nostdin",
        "-v",
        "error",
        "-i",
        _input_arg(path),
        "-vn",
        "-ac",
        str(channels),
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "pipe:1",
    ]
    try:
        result = _run_ffmpeg(args, timeout_sec)
    except subprocess.TimeoutExpired:
        raise AudioDecodeError("Tempo esgotado ao decodificar o audio.") from None
    except OSError:
        raise AudioDecodeError("Nao foi possivel executar o FFmpeg.") from None
    if result.returncode != 0:
        raise AudioDecodeError("Arquivo de audio invalido ou corrompido.")
    samples = _pcm_from_stdout(result.stdout)
    if samples.size == 0:
        raise AudioDecodeError("O audio nao contem amostras decodificaveis.")
    return samples


def decode_to_pcm16k_mono(
    audio_path: Path,
    sample_rate: int = TARGET_SAMPLE_RATE,
    timeout_sec: int = DECODE_TIMEOUT_SEC,
) -> tuple[np.ndarray, float]:
    """Decodifica qualquer formato da allowlist para PCM mono `float32` e devolve a duracao."""
    samples = _decode(audio_path, sample_rate, 1, timeout_sec)
    return samples, float(samples.size) / float(sample_rate)


def decode_to_pcm_stereo(
    audio_path: Path,
    sample_rate: int = TARGET_SAMPLE_RATE,
    timeout_sec: int = DECODE_TIMEOUT_SEC,
) -> tuple[np.ndarray, np.ndarray]:
    """Canais esquerdo/direito `float32` (paridade com `split_stereo` do faster-whisper)."""
    interleaved = _decode(audio_path, sample_rate, 2, timeout_sec)
    usable = interleaved.size - (interleaved.size % 2)
    return interleaved[0:usable:2].copy(), interleaved[1:usable:2].copy()


def _remove_quietly(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.unlink(missing_ok=True)


def _remove_dir_if_empty(path: Path) -> None:
    with contextlib.suppress(OSError):
        path.rmdir()


async def save_uploaded_audio(
    upload_file: UploadFile,
    meeting_id: str,
    audio_root: Path,
    max_bytes: int,
) -> tuple[Path, str, int]:
    """Grava o upload por streaming (chunks de 1 MB) e valida o audio com probe FFmpeg.

    Retorna `(caminho_salvo, audio_mime, audio_bytes)`. Em qualquer falha o arquivo parcial e
    removido e `AudioValidationError` e levantada com `code` estavel para a API.
    """
    extension = _allowed_extension(upload_file.filename)
    safe_meeting_id = _validated_meeting_id(meeting_id)
    if max_bytes <= 0:
        raise ValueError("max_bytes deve ser positivo.")

    meeting_dir = Path(audio_root) / safe_meeting_id
    created_dir = not meeting_dir.exists()
    meeting_dir.mkdir(parents=True, exist_ok=True)
    target = meeting_dir / f"{uuid.uuid4()}{extension}"

    total = 0
    try:
        with open(target, "xb") as fh:
            while True:
                chunk = await upload_file.read(UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise AudioValidationError(
                        ErrorCode.FILE_TOO_LARGE,
                        f"Arquivo acima do limite de {max_bytes // (1024 * 1024)} MB.",
                    )
                fh.write(chunk)
            fh.flush()
            os.fsync(fh.fileno())
        if total == 0:
            raise AudioValidationError(ErrorCode.EMPTY_FILE, "Arquivo de audio vazio.")
        await asyncio.to_thread(probe_audio_file, target)
    except BaseException:
        _remove_quietly(target)
        if created_dir:
            _remove_dir_if_empty(meeting_dir)
        raise
    return target, audio_mime_for(extension), total
