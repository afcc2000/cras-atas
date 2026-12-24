"""Limpeza conservadora e simulada por padrão da pasta de trabalho."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from scripts.diarization_eval import contracts


def remove_entry(path: Path) -> None:
    if path.is_symlink() or _is_junction(path):
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _is_junction(path: Path) -> bool:
    return bool(getattr(path, "is_junction", lambda: False)())


def _snapshot_app_models(root: Path) -> dict[str, tuple[int, int, str]]:
    import hashlib

    result: dict[str, tuple[int, int, str]] = {}
    if not root.exists():
        return result
    for parent, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if not _is_junction(Path(parent) / name) and not (Path(parent) / name).is_symlink()]
        for name in files:
            path = Path(parent) / name
            if path.is_symlink():
                continue
            data = path.read_bytes()
            result[str(path.relative_to(root))] = (len(data), path.stat().st_mtime_ns, hashlib.sha256(data).hexdigest())
    return result


def _walk_bytes(root: Path) -> tuple[int, list[str]]:
    total, links = 0, []
    if not root.exists():
        return 0, links
    for parent, dirs, files in os.walk(root, followlinks=False):
        kept = []
        for name in dirs:
            path = Path(parent) / name
            if path.is_symlink() or _is_junction(path):
                links.append(str(path.relative_to(root)))
            else:
                kept.append(name)
        dirs[:] = kept
        for name in files:
            path = Path(parent) / name
            if path.is_symlink():
                links.append(str(path.relative_to(root)))
            else:
                try:
                    total += path.stat().st_size
                except OSError:
                    pass
    return total, links


def clean(*, apply: bool = False) -> int:
    cache = contracts.open_cache(create=False)
    if cache.root.joinpath(contracts.LOCK_FILENAME).exists():
        raise contracts.UsageError("runner.lock está presente; a pasta não pode ser limpa agora")
    if not cache.marker.is_file():
        raise contracts.UsageError(f"marcador {contracts.CACHE_MARKER} ausente")
    reason = contracts.refusal_reason(cache.root)
    if reason:
        raise contracts.UsageError(f"pasta recusada: {reason}")
    app_root = contracts.app_models_root().resolve()
    before = _snapshot_app_models(app_root)
    print("Limpeza real" if apply else "Simulação de limpeza; use --apply para apagar:")
    total = 0
    for name in contracts.CACHE_SUBDIRS:
        path = cache.sub(name)
        size, links = _walk_bytes(path)
        total += size
        print(f"{name}: {size} bytes" + (f"; links ignorados: {len(links)}" if links else ""))
        if apply:
            remove_entry(path)
    print(f"Total: {total} bytes")
    after = _snapshot_app_models(app_root)
    if before != after:
        raise contracts.IntegrityError("o cache de modelos do app mudou durante a limpeza")
    return 0


def cmd_clean(args: object) -> int:
    try:
        return clean(apply=bool(args.apply))
    except contracts.UsageError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return int(exc.exit_code)

