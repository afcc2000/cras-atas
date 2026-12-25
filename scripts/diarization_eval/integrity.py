"""Downloads fixos, conferidos antes de serem usados."""

from __future__ import annotations

import hashlib
import json
import os
import tarfile
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from scripts.diarization_eval import contracts

ASSETS_PATH = Path(__file__).with_name("assets.json")
MANIFEST_PATH = contracts.RESULTS_DIR / "manifesto.json"
USER_AGENT = "Mozilla/5.0 (compatible; AssetVerifier/1.0)"
Opener = Callable[[urllib.request.Request, float], object]


@dataclass(frozen=True)
class InnerFile:
    path: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class Asset:
    id: str
    candidate: str | list[str]
    url: str
    bytes: int
    sha256: str | None
    license: str
    author_hash: bool
    kind: str
    area: str
    inner: tuple[InnerFile, ...] = ()
    git_blob: str | None = None
    app_cache_path: str | None = None

    @property
    def filename(self) -> str:
        return Path(self.url.split("?", 1)[0]).name


def load_assets(path: Path | None = None) -> list[Asset]:
    raw = json.loads((path or ASSETS_PATH).read_text(encoding="utf-8"))
    result = []
    for item in raw:
        value = dict(item)
        value["inner"] = tuple(InnerFile(**entry) for entry in value.get("inner", ()))
        result.append(Asset(**value))
    return result


def asset_path(cache: contracts.StudyCache, asset: Asset) -> Path:
    if asset.area == "models":
        root = cache.sub("models")
    elif asset.area == "voices":
        root = cache.sub("voices")
    else:
        raise contracts.UsageError(f"área desconhecida: {asset.area}")
    if asset.kind == "archive":
        if asset.area == "voices":
            package = asset.filename.removesuffix(".tar.bz2")
            return root / package
        return root / asset.id
    return root / asset.id / asset.filename


def installed_size(path: Path) -> tuple[int, int]:
    """Bytes e arquivos instalados, contando cada caminho de arquivo uma vez."""
    files = [path] if path.is_file() else [child for child in path.rglob("*") if child.is_file()]
    unique = {child.resolve(): child for child in files}
    return sum(child.stat().st_size for child in unique.values()), len(unique)


def _digest(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return size, digest.hexdigest()


def _download(asset: Asset, target: Path, expected_hash: str | None, opener: Opener) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    request = urllib.request.Request(  # noqa: S310 - URLs are pinned in assets.json
        asset.url, headers={"User-Agent": USER_AGENT}
    )
    try:
        response = opener(request, 60)
        digest = hashlib.sha256()
        size = 0
        with part.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > asset.bytes:
                    raise contracts.IntegrityError(f"{asset.id}: tamanho maior que o esperado")
                digest.update(chunk)
                output.write(chunk)
        actual = digest.hexdigest()
        if size != asset.bytes:
            raise contracts.IntegrityError(f"{asset.id}: tamanho {size}, esperado {asset.bytes}")
        if expected_hash and actual != expected_hash:
            raise contracts.IntegrityError(f"{asset.id}: SHA-256 diferente")
        if asset.git_blob and git_blob_sha1(part) != asset.git_blob:
            raise contracts.IntegrityError(f"{asset.id}: blob git diferente")
        os.replace(part, target)
        return actual
    except Exception:
        part.unlink(missing_ok=True)
        raise


def open_url(request: urllib.request.Request, timeout: float) -> object:
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - asset URLs are pinned in assets.json


def git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    return hashlib.sha1(
        b"blob " + str(len(data)).encode("ascii") + b"\0" + data, usedforsecurity=False
    ).hexdigest()


def require_git_blob(path: Path, expected: str) -> None:
    if git_blob_sha1(path) != expected:
        raise contracts.IntegrityError(f"{path.name}: blob git diferente")


def safe_extract(archive: Path, destination: Path) -> None:
    if destination.exists():
        raise contracts.IntegrityError("a pasta de destino precisa ser nova")
    try:
        with tarfile.open(archive, "r:bz2") as tar:
            members = tar.getmembers()
            for member in members:
                name = PurePosixPath(member.name)
                if (
                    name.is_absolute()
                    or ".." in name.parts
                    or member.issym()
                    or member.islnk()
                    or not (member.isfile() or member.isdir())
                ):
                    raise contracts.IntegrityError(
                        "arquivo compactado contém caminho ou tipo recusado"
                    )
            destination.mkdir(parents=True)
            root = destination.resolve()
            for member in members:
                target = (destination / Path(*PurePosixPath(member.name).parts)).resolve()
                if target != root and root not in target.parents:
                    raise contracts.IntegrityError("arquivo compactado sai da pasta de destino")
            tar.extractall(destination, members=members, filter="data")
    except tarfile.TarError as exc:
        if destination.exists():
            import shutil

            shutil.rmtree(destination)
        raise contracts.IntegrityError("arquivo compactado inválido ou inseguro") from exc
    except Exception:
        if destination.exists():
            import shutil

            shutil.rmtree(destination)
        raise


def _flatten_voice_package(target: Path, package: str) -> None:
    """Remove a package-named root folder already represented by `target`."""
    nested = target / package
    if not nested.is_dir() or len(list(target.iterdir())) != 1:
        return
    children = list(nested.iterdir())
    if any((target / child.name).exists() for child in children):
        raise contracts.IntegrityError("pacote de voz tem caminhos duplicados")
    for child in children:
        os.replace(child, target / child.name)
    nested.rmdir()


def _keep_inner_files(target: Path, inner: tuple[InnerFile, ...]) -> None:
    """Keep only declared model files and the directories needed to reach them."""
    import shutil

    allowed = {PurePosixPath(item.path).as_posix() for item in inner}
    prefixes = {
        parent.as_posix()
        for item in inner
        for parent in PurePosixPath(item.path).parents
        if parent.as_posix() != "."
    }
    for path in sorted(target.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        relative = path.relative_to(target).as_posix()
        if path.is_dir():
            if relative not in prefixes:
                shutil.rmtree(path)
        elif relative not in allowed:
            path.unlink()


def _load_manifest(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise contracts.IntegrityError("manifesto.json inválido") from None
    if not isinstance(document, dict) or not isinstance(document.get("assets", []), list):
        raise contracts.IntegrityError("manifesto.json inválido")
    return document


def _manifest_hashes(path: Path) -> dict[str, str]:
    try:
        return {
            entry["id"]: entry["sha256"]
            for entry in _load_manifest(path).get("assets", [])
            if entry.get("sha256")
        }
    except (KeyError, TypeError, AttributeError):
        raise contracts.IntegrityError("manifesto.json inválido") from None


def _check_inner(asset: Asset, folder: Path) -> None:
    for inner in asset.inner:
        child = folder / inner.path
        if not child.is_file() or _digest(child) != (inner.bytes, inner.sha256):
            raise contracts.IntegrityError(f"{asset.id}: arquivo interno inválido")


def _install_archive(asset: Asset, archive: Path, target: Path) -> None:
    """Extrai numa pasta `.part` e só troca para o destino com tudo conferido.

    Interrupção (Ctrl+C, queda de energia) deixa no máximo a `.part`, que a próxima
    execução apaga e refaz; o destino ou existe completo, ou não existe.
    """
    import shutil

    staging = target.with_name(target.name + ".part")
    if staging.exists():
        shutil.rmtree(staging)
    try:
        safe_extract(archive, staging)
        if asset.area == "voices":
            _flatten_voice_package(staging, target.name)
        if asset.id == "A-segmentation":
            _keep_inner_files(staging, asset.inner)
        _check_inner(asset, staging)
        os.replace(staging, target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _copy_atomic(source: Path, target: Path) -> None:
    import shutil

    part = target.with_name(target.name + ".part")
    try:
        shutil.copyfile(source, part)
        os.replace(part, target)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def prepare(
    cache: contracts.StudyCache,
    assets: list[Asset],
    *,
    manifest_path: Path = MANIFEST_PATH,
    opener: Opener | None = None,
    app_models: Path | None = None,
) -> list[dict[str, object]]:
    opener = opener or open_url
    previous = _load_manifest(manifest_path)
    pinned = _manifest_hashes(manifest_path)
    records: list[dict[str, object]] = []
    for asset in assets:
        target = asset_path(cache, asset)
        expected = asset.sha256 or pinned.get(asset.id)
        if asset.sha256 is None and asset.id in pinned and expected is None:
            raise contracts.IntegrityError(f"{asset.id}: manifesto sem hash")
        archive = cache.sub("downloads") / asset.filename
        if asset.kind == "archive":
            if archive.exists():
                size, digest = _digest(archive)
                if size != asset.bytes or (expected and digest != expected):
                    raise contracts.IntegrityError(f"{asset.id}: arquivo baixado diferente")
            else:
                digest = _download(asset, archive, expected, opener)
            if not target.exists():
                _install_archive(asset, archive, target)
            try:
                _check_inner(asset, target)
            except contracts.IntegrityError:
                import shutil

                shutil.rmtree(target, ignore_errors=True)
                raise
        elif asset.app_cache_path:
            source = (app_models or contracts.app_models_root()) / asset.app_cache_path
            if not source.is_file():
                raise contracts.IntegrityError(f"{asset.id}: arquivo do cache do app ausente")
            size, digest = _digest(source)
            if size != asset.bytes or (expected and digest != expected):
                raise contracts.IntegrityError(f"{asset.id}: cache de modelos do app diferente")
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                if _digest(target) != (size, digest):
                    raise contracts.IntegrityError(f"{asset.id}: cópia existente diferente")
            else:
                _copy_atomic(source, target)
        else:
            if target.exists():
                size, digest = _digest(target)
                if size != asset.bytes or (expected and digest != expected):
                    raise contracts.IntegrityError(f"{asset.id}: arquivo existente diferente")
            else:
                digest = _download(asset, target, expected, opener)
            if asset.git_blob:
                require_git_blob(target, asset.git_blob)

        installed_bytes, installed_files = installed_size(target)
        record = {
            "id": asset.id,
            "candidate": asset.candidate,
            "url": asset.url,
            "bytes": asset.bytes,
            "installed_bytes": installed_bytes,
            "installed_files": installed_files,
            "sha256": digest,
            "author_hash": bool(asset.author_hash and (asset.sha256 or asset.git_blob)),
            "license": asset.license,
        }
        records.append(record)
        pinned[asset.id] = digest
    # Só `assets` e o hash de assets.json mudam; voices, recordings (X2) e o resto ficam.
    prepared = {record["id"]: record for record in records}
    kept = [
        prepared.pop(entry["id"], entry)
        for entry in previous.get("assets", [])
        if isinstance(entry, dict) and "id" in entry
    ]
    inputs = dict(previous.get("inputs") or {})
    inputs["assets.json"] = hashlib.sha256(ASSETS_PATH.read_bytes()).hexdigest()
    document = {
        **previous,
        "schema": 1,
        "inputs": inputs,
        "assets": kept + list(prepared.values()),
        "voices": previous.get("voices", []),
        "recordings": previous.get("recordings", []),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    tmp.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, manifest_path)
    return records


def verify_remote(
    cache: contracts.StudyCache,
    assets: list[Asset],
    candidate: str,
    *,
    manifest_path: Path = MANIFEST_PATH,
    opener: Opener | None = None,
) -> None:
    pinned = _manifest_hashes(manifest_path)
    selected = []
    for asset in assets:
        owners = [asset.candidate] if isinstance(asset.candidate, str) else asset.candidate
        if candidate in owners:
            selected.append(asset)
    if not selected or any(asset.id not in pinned for asset in selected):
        raise contracts.UsageError("hash fixado no manifesto é necessário antes da verificação")
    for asset in selected:
        temp = cache.sub("downloads") / (asset.filename + ".verify")
        digest = _download(asset, temp, pinned[asset.id], opener or open_url)
        temp.unlink(missing_ok=True)
        if digest != pinned[asset.id]:
            raise contracts.IntegrityError(f"{asset.id}: SHA-256 diferente")


def cmd_prepare(args: object) -> int:
    assets = load_assets()
    cache = contracts.open_cache()
    if args.verify_remote:
        verify_remote(cache, assets, args.verify_remote)
    else:
        prepare(cache, assets)
    return 0
