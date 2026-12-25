"""Resolucao, download e validacao SHA-256 dos modelos publicos (sem HF_TOKEN, sem PyAV).

URLs e SHA-256 identicos aos fixados em `scripts/download-models.ps1`. Downloads usam somente
HTTPS, gravam `.part` no mesmo diretorio e so entao fazem `os.replace` atomico (seguro com
varios worktrees usando o mesmo cache compartilhado).

Motor Cohere (ADR-0006): manifesto imutavel de 15 arquivos fixado no commit
`COHERE_REPO_COMMIT` do bundle ONNX publico (Apache 2.0). Cada ativo tem SHA-256 duplo: o arquivo
baixado (`asset_sha256`) e o arquivo final restaurado (`expected_sha256`); os pesos `.bsgz`
(`byte-shuffle-gzip-v1`) sao restaurados em NumPy puro, sem `torch`.

CLI:
    uv run python -m cras_atas.services.models download --models-dir <dir> --whisper-model tiny
    uv run python -m cras_atas.services.models download --skip-diarization --skip-whisper \
        --include-cohere
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import uuid
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cras_atas.config import (
    COHERE_MODEL_DIRNAME,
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

# --- Cohere Transcribe 2.0 nano (bundle ONNX publico, Apache 2.0, sem HF_TOKEN) -------------------
COHERE_REPO_COMMIT = "0f160e8363f4febc59b4d8524a12239995f25b5f"
COHERE_BASE_URL = (
    "https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/"
    f"{COHERE_REPO_COMMIT}"
)
COHERE_BSGZ_BLOCK_BYTES = 1024 * 1024
COHERE_ENCODING_RAW = "raw"
COHERE_ENCODING_BSGZ = "byte-shuffle-gzip-v1"

Downloader = Callable[[str, Path], None]


class ModelError(RuntimeError):
    """Modelo ausente, download falho ou SHA-256 divergente."""


@dataclass(frozen=True)
class CohereAssetSpec:
    """Um arquivo do bundle Cohere: ativo baixado (`asset_*`) -> arquivo final (`expected_*`)."""

    target_rel: str
    asset_rel: str
    encoding: str
    expected_bytes: int
    expected_sha256: str
    asset_bytes: int
    asset_sha256: str


def _raw_asset(rel: str, size: int, sha256: str) -> CohereAssetSpec:
    return CohereAssetSpec(rel, rel, COHERE_ENCODING_RAW, size, sha256, size, sha256)


def _bsgz_asset(
    rel: str, asset_bytes: int, asset_sha256: str, expected_bytes: int, expected_sha256: str
) -> CohereAssetSpec:
    return CohereAssetSpec(
        rel,
        f"{rel}.bsgz",
        COHERE_ENCODING_BSGZ,
        expected_bytes,
        expected_sha256,
        asset_bytes,
        asset_sha256,
    )


COHERE_MODEL_MANIFEST: tuple[CohereAssetSpec, ...] = (
    _raw_asset(
        "config.json",
        11722,
        "116dbc63cec3d0e1b0400ae0cc97e834b6e8367229179e69c83798c566786a4f",
    ),
    _raw_asset(
        "processor_config.json",
        1187,
        "c6b8badb39b4621af0348edf9c2fca088ff178d8b6e664933c5023ced493b773",
    ),
    _raw_asset(
        "LICENSE",
        11358,
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    ),
    _raw_asset(
        "NOTICE.md",
        1047,
        "04a97d8d67c65624225f57f43a505157ec20eb997070364bc628c118c76ce374",
    ),
    _raw_asset(
        "frontend.f32",
        133184,
        "9146ac7cbdcc9daa9d28e4ef7ee9959b44a6990a30e8af2698ead4ab49176f9f",
    ),
    _raw_asset(
        "tokenizer.json",
        1816684,
        "e1d0e811976d86979b8d4320d26b52c626b45588b1d9bb39846613bdb054fee5",
    ),
    _raw_asset(
        "encoder/model_with_timestamps.onnx",
        525031,
        "0978b13c8fc9389338e8df61bd10f8ad18176c97977ab37df6d9a14f233e28fb",
    ),
    _bsgz_asset(
        "encoder/model.onnx.data",
        205877976,
        "c1bbe19608d61f0296c2c3e54b7423e68ead2a347bef7350dd688d5f434d4ea9",
        339908608,
        "1d7d711fcf022efc109bc9bc76b683fb4dba174cc4af4b61cfe3155ff1b0b8f1",
    ),
    _raw_asset(
        "cache_init/model.onnx",
        11955,
        "a890b3b7f34edc7a721852155380418f3cc95c8f88204c07a4005aa8756b7888",
    ),
    _bsgz_asset(
        "cache_init/model.onnx.data",
        4206269,
        "95a43b7152f665fe9616e9fa5886bed9f3ed9b69bb99b214d4b811c4d2213cc6",
        4874240,
        "dd3593f02f13bdce47c0c2be0ec510dc55cc22c811b76e6c7292ec7f773187ab",
    ),
    _raw_asset(
        "decoder/model.onnx",
        235381,
        "29a52b7c228dce41c68e9ca404449d29de05280aa237fe48c3ce655a6de3a8fa",
    ),
    _bsgz_asset(
        "decoder/model.onnx.data",
        70880047,
        "eedfd7c657c4ac80c3d81348776754c6d99d62d7480e07b7f0394064800c6225",
        142659584,
        "71b41f9a8fc277cb8a7b84960341ade869e37b64f9707d37a914aab3163d3ae6",
    ),
    _raw_asset(
        "alignment/model.onnx",
        53866384,
        "e8d96f56a20f784674850d326ff3db525b3e8671661a8d279c4c01b3529797a7",
    ),
    _raw_asset(
        "alignment_tokenizer/tokenizer.json",
        1639617,
        "f8cc0473d6eddf38289a2084c3a12bbf211911ff95819fe5f3ee43c113bb1587",
    ),
    _raw_asset(
        "alignment_tokenizer/tokenizer_config.json",
        269,
        "0c661b8af99274bf302673793b8e85ae90050d330a8be42cf121f61c64c75f68",
    ),
)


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


def restore_byte_shuffle_gzip(
    source: Path,
    destination: Path,
    expected_bytes: int,
    expected_sha256: str,
    block_bytes: int = COHERE_BSGZ_BLOCK_BYTES,
) -> None:
    """Restaura um ativo `byte-shuffle-gzip-v1` validando tamanho exato e SHA-256 final.

    Cada bloco de `block_bytes` foi gravado com os bytes transpostos em 4 planos (byte 0 de todos
    os floats, depois byte 1...); a restauracao desfaz a transposicao bloco a bloco.
    """
    if block_bytes <= 0 or expected_bytes < 0:
        raise ModelError("Parametros de restauracao invalidos.")
    digest = hashlib.sha256()
    remaining = int(expected_bytes)
    try:
        with gzip.open(source, "rb") as stream, open(destination, "wb") as output:
            while remaining > 0:
                count = min(remaining, block_bytes)
                block = stream.read(count)
                if len(block) != count:
                    raise ModelError("Arquivo compactado truncado.")
                aligned = (count // 4) * 4
                restored = (
                    np.frombuffer(block[:aligned], dtype=np.uint8).reshape(4, -1).T.tobytes()
                    + block[aligned:]
                )
                output.write(restored)
                digest.update(restored)
                remaining -= count
            if stream.read(1) != b"":
                raise ModelError("Arquivo compactado excede o tamanho esperado.")
    except (OSError, EOFError, zlib.error):
        # gzip invalido/corrompido: mensagem estatica, sem caminhos locais.
        raise ModelError("Arquivo compactado corrompido.") from None
    if destination.stat().st_size != expected_bytes:
        raise ModelError("Tamanho invalido apos restaurar o arquivo compactado.")
    if digest.hexdigest() != expected_sha256.lower():
        raise ModelError("SHA-256 invalido apos restaurar o arquivo compactado.")


def _cohere_target(root: Path, rel: str) -> Path:
    """Destino seguro de `rel` dentro de `root` (rejeita absoluto, drive, `..` e fuga)."""
    rel_path = Path(rel)
    if not rel.strip() or rel_path.is_absolute() or rel_path.anchor or ".." in rel_path.parts:
        raise ModelError("Caminho invalido no manifesto Cohere.")
    target = root / rel_path
    resolved_root = root.resolve()
    resolved = target.resolve()
    if resolved == resolved_root or not resolved.is_relative_to(resolved_root):
        raise ModelError("Caminho invalido no manifesto Cohere.")
    return target


def _cohere_cached(target: Path, spec: CohereAssetSpec) -> bool:
    try:
        if not target.is_file() or target.stat().st_size != spec.expected_bytes:
            return False
    except OSError:
        return False
    return _matches(target, spec.expected_sha256)


def _download_cohere_asset(
    spec: CohereAssetSpec, destination: Path, downloader: Downloader
) -> None:
    """Baixa o ativo e exige tamanho + `asset_sha256` exatos (remove o arquivo se invalido)."""
    url = f"{COHERE_BASE_URL}/{spec.asset_rel}"
    try:
        downloader(url, destination)
    except ModelError:
        raise
    except OSError as exc:
        raise ModelError(f"Falha ao baixar {spec.asset_rel}: {type(exc).__name__}") from None
    try:
        size_ok = destination.stat().st_size == spec.asset_bytes
    except OSError:
        size_ok = False
    if not size_ok or not _matches(destination, spec.asset_sha256):
        with contextlib.suppress(OSError):
            destination.unlink()
        raise ModelError(f"Tamanho ou SHA-256 invalido para {spec.asset_rel}")


def _install_cohere_asset(target: Path, spec: CohereAssetSpec, downloader: Downloader) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = _part_path(target)
    work_dir: Path | None = None
    try:
        if spec.encoding == COHERE_ENCODING_RAW:
            _download_cohere_asset(spec, part, downloader)
        elif spec.encoding == COHERE_ENCODING_BSGZ:
            work_dir = Path(tempfile.mkdtemp(prefix=".bsgz-", dir=target.parent))
            packed = work_dir / "asset.bsgz"
            _download_cohere_asset(spec, packed, downloader)
            restore_byte_shuffle_gzip(packed, part, spec.expected_bytes, spec.expected_sha256)
        else:
            raise ModelError(f"Codificacao nao suportada: {spec.encoding}")
        if not _cohere_cached(part, spec):
            raise ModelError(f"Tamanho ou SHA-256 invalido para {spec.target_rel}")
        _atomic_place(part, target, spec.expected_sha256)
    finally:
        with contextlib.suppress(OSError):
            part.unlink(missing_ok=True)
        if work_dir is not None:
            shutil.rmtree(work_dir, ignore_errors=True)


def ensure_cohere_model(
    models_dir: Path,
    downloader: Downloader | None = None,
    manifest: Sequence[CohereAssetSpec] = COHERE_MODEL_MANIFEST,
) -> Path:
    """Garante os arquivos do Cohere em `<models_dir>/cohere-transcribe-2.0-nano`.

    Idempotente: arquivos ja validos (tamanho + SHA-256 final) nao geram trafego de rede.
    Todos os caminhos do manifesto sao validados antes do primeiro download.
    """
    cohere_dir = Path(models_dir) / COHERE_MODEL_DIRNAME
    cohere_dir.mkdir(parents=True, exist_ok=True)
    planned: list[tuple[Path, CohereAssetSpec]] = []
    for spec in manifest:
        # `asset_rel` vira parte da URL: tambem precisa ser relativo e sem `..`.
        _cohere_target(cohere_dir, spec.asset_rel)
        planned.append((_cohere_target(cohere_dir, spec.target_rel), spec))
    fetch = downloader or _https_download
    for target, spec in planned:
        if _cohere_cached(target, spec):
            continue
        _install_cohere_asset(target, spec, fetch)
    return cohere_dir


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
    download.add_argument("--skip-diarization", action="store_true")
    download.add_argument(
        "--include-cohere",
        action="store_true",
        help="Baixa e valida o Cohere Transcribe 2.0 nano (~340 MB).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    models_dir = Path(args.models_dir).expanduser() if args.models_dir else shared_models_root()
    try:
        if not args.skip_diarization:
            segmentation, embedding = ensure_diarization_models(models_dir)
            print(f"[models] OK: {segmentation}")
            print(f"[models] OK: {embedding}")
        if not args.skip_whisper:
            print(f"[models] OK: {ensure_whisper_model(args.whisper_model, models_dir)}")
        if args.include_cohere:
            print(
                "[models] Cohere Transcribe 2.0 nano: verificando/baixando (~340 MB)...",
                flush=True,
            )
            print(f"[models] OK: {ensure_cohere_model(models_dir)}")
    except ModelError as exc:
        print(f"[models] ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
