"""Resolucao, download e validacao SHA-256 dos modelos publicos (sem HF_TOKEN, sem PyAV).

URLs e SHA-256 identicos aos fixados em `scripts/download-models.ps1`. Downloads usam somente
HTTPS, gravam `.part` no mesmo diretorio e so entao fazem `os.replace` atomico (seguro com
varios worktrees usando o mesmo cache compartilhado).

CLI:
    uv run python -m cras_atas.services.models download --models-dir <dir> --whisper-model tiny
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path

from cras_atas.config import (
    EMBEDDING_MODEL_FILENAME,
    SEGMENTATION_MODEL_DIRNAME,
    SEGMENTATION_MODEL_FILENAME,
    shared_models_root,
)

SEGMENTATION_ARCHIVE_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
    "speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
)
SEGMENTATION_ARCHIVE_SHA256 = "24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488"
SEGMENTATION_MODEL_SHA256 = "d582f4b4c6b48205de7e0643c57df0df5615a3c176189be3fc461e9d18827b5d"
# Atencao: "recongition" e a grafia da tag historica da release.
EMBEDDING_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
    "speaker-recongition-models/nemo_en_titanet_small.onnx"
)
EMBEDDING_SHA256 = "ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e"
WHISPER_SUBDIR = "whisper"
DOWNLOAD_TIMEOUT_SEC = 120
_CHUNK = 1024 * 1024

Downloader = Callable[[str, Path], None]


class ModelError(RuntimeError):
    """Modelo ausente, download falho ou SHA-256 divergente."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _matches(path: Path, expected_sha256: str) -> bool:
    try:
        return path.is_file() and sha256_file(path) == expected_sha256.lower()
    except OSError:
        return False


def _https_download(url: str, destination: Path) -> None:
    if not url.startswith("https://"):
        raise ModelError("Somente downloads HTTPS sao permitidos.")
    request = urllib.request.Request(url, headers={"User-Agent": "cras-atas-models"})  # noqa: S310 - URL https fixa (constante do modulo)
    with (
        urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SEC) as response,  # noqa: S310 - URL https fixa (constante do modulo)
        open(destination, "wb") as fh,
    ):
        shutil.copyfileobj(response, fh, length=_CHUNK)


def _part_path(target: Path) -> Path:
    return target.with_name(f"{target.name}.{uuid.uuid4().hex}.part")


def _verified_download(
    url: str, expected_sha256: str, destination: Path, downloader: Downloader
) -> None:
    try:
        downloader(url, destination)
    except ModelError:
        raise
    except OSError as exc:
        raise ModelError(f"Falha ao baixar {url}: {type(exc).__name__}") from None
    if not _matches(destination, expected_sha256):
        with contextlib.suppress(OSError):
            destination.unlink()
        raise ModelError(f"SHA-256 invalido para {url}")


def _atomic_place(part: Path, target: Path, expected_sha256: str) -> None:
    try:
        os.replace(part, target)
    except OSError:
        with contextlib.suppress(OSError):
            part.unlink()
        # Outro processo pode ter gravado o mesmo arquivo ao mesmo tempo: aceita se valido.
        if not _matches(target, expected_sha256):
            raise


def _extract_member(archive: Path, member_name: str, destination: Path) -> None:
    """Extrai UM membro regular do tar (nunca `extractall`: sem path traversal/links)."""
    with tarfile.open(archive, "r:bz2") as tar:
        try:
            member = tar.getmember(member_name)
        except KeyError:
            raise ModelError(f"Arquivo {member_name} ausente no pacote.") from None
        if not member.isfile():
            raise ModelError(f"Membro {member_name} nao e um arquivo regular.")
        source = tar.extractfile(member)
        if source is None:
            raise ModelError(f"Nao foi possivel ler {member_name}.")
        with source, open(destination, "wb") as fh:
            shutil.copyfileobj(source, fh, length=_CHUNK)


def ensure_segmentation_model(models_dir: Path, downloader: Downloader | None = None) -> Path:
    target = Path(models_dir) / SEGMENTATION_MODEL_DIRNAME / SEGMENTATION_MODEL_FILENAME
    if _matches(target, SEGMENTATION_MODEL_SHA256):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix=".extract-", dir=target.parent))
    try:
        archive = work_dir / "segmentation.tar.bz2"
        _verified_download(
            SEGMENTATION_ARCHIVE_URL,
            SEGMENTATION_ARCHIVE_SHA256,
            archive,
            downloader or _https_download,
        )
        part = _part_path(target)
        _extract_member(
            archive, f"{SEGMENTATION_MODEL_DIRNAME}/{SEGMENTATION_MODEL_FILENAME}", part
        )
        if not _matches(part, SEGMENTATION_MODEL_SHA256):
            raise ModelError(f"SHA-256 invalido para {SEGMENTATION_MODEL_FILENAME} extraido.")
        _atomic_place(part, target, SEGMENTATION_MODEL_SHA256)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
    return target


def ensure_embedding_model(models_dir: Path, downloader: Downloader | None = None) -> Path:
    target = Path(models_dir) / EMBEDDING_MODEL_FILENAME
    if _matches(target, EMBEDDING_SHA256):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    part = _part_path(target)
    try:
        _verified_download(EMBEDDING_URL, EMBEDDING_SHA256, part, downloader or _https_download)
        _atomic_place(part, target, EMBEDDING_SHA256)
    finally:
        with contextlib.suppress(OSError):
            part.unlink(missing_ok=True)
    return target


def ensure_diarization_models(
    models_dir: Path, downloader: Downloader | None = None
) -> tuple[Path, Path]:
    """Garante `(segmentacao, embedding)` validos por SHA-256, baixando se necessario."""
    return (
        ensure_segmentation_model(models_dir, downloader),
        ensure_embedding_model(models_dir, downloader),
    )


def ensure_whisper_model(model_name: str, models_dir: Path) -> Path:
    """Baixa/valida o modelo CTranslate2 do faster-whisper em `<models_dir>/whisper`."""
    from cras_atas.services.asr import install_faster_whisper_audio_adapter

    install_faster_whisper_audio_adapter()
    from faster_whisper.utils import download_model

    cache_dir = Path(models_dir) / WHISPER_SUBDIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    return Path(download_model(model_name, cache_dir=str(cache_dir), use_auth_token=False))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m cras_atas.services.models")
    sub = parser.add_subparsers(dest="command", required=True)
    download = sub.add_parser("download", help="Baixa e valida os modelos publicos.")
    download.add_argument("--models-dir", default="", help="Padrao: cache compartilhado.")
    download.add_argument(
        "--whisper-model",
        default="small",
        choices=["tiny", "base", "small", "medium", "large-v3-turbo"],
    )
    download.add_argument("--skip-whisper", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    models_dir = Path(args.models_dir).expanduser() if args.models_dir else shared_models_root()
    try:
        segmentation, embedding = ensure_diarization_models(models_dir)
        print(f"[models] OK: {segmentation}")
        print(f"[models] OK: {embedding}")
        if not args.skip_whisper:
            print(f"[models] OK: {ensure_whisper_model(args.whisper_model, models_dir)}")
    except ModelError as exc:
        print(f"[models] ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
