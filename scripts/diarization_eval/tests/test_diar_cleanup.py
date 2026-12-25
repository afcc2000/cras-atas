"""`clean` (plano 4.1 e 5.5): S1.

Tudo acontece em `tmp_path`: a pasta do estudo, a pasta do usuário e o cache de modelos do
app são falsos (conftest). Quando o alvo é o repositório ou a raiz do disco, o teste só
confere a recusa, que vem antes de qualquer leitura ou escrita.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import cleanup, contracts, runner


def make_dir_link(link: Path, target: Path) -> None:
    """Junção no Windows (não exige administrador); link simbólico nos outros sistemas."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def fill_app_models(app_models: Path) -> dict[Path, bytes]:
    files = {
        app_models / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx": b"seg",
        app_models / "nemo_en_titanet_small.onnx": b"titanet",
        app_models / "whisper" / "small" / "model.bin": b"whisper",
    }
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return files


def fill_cache() -> tuple[contracts.StudyCache, dict[Path, int]]:
    cache = contracts.open_cache()
    sizes = {
        cache.sub("models") / "B-embedding" / "nemo_en_titanet_large.onnx": 3000,
        cache.sub("models") / "A-embedding" / "nemo_en_titanet_small.onnx": 1000,
        cache.sub("voices") / "voice-cadu" / "pacote" / "modelo.onnx": 2000,
        cache.sub("downloads") / "voice-cadu.tar.bz2": 500,
        cache.sub("wav") / "med-2a.wav": 700,
        cache.sub("runs") / "E5" / "chave.json": 10,
        cache.sub("rehearsal") / "ensaio-2.wav": 20,
        cache.sub("scoring-venv") / "Lib" / "site-packages" / "x.py": 30,
        cache.sub("uv") / "wheels" / "x.whl": 40,
    }
    for path, size in sizes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"0" * size)
    return cache, sizes


def snapshot(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def test_dry_run_is_the_default(
    app_models: Path, study_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app_files = fill_app_models(app_models)
    cache, sizes = fill_cache()
    before = snapshot(study_cache)

    assert cli.main(["clean"]) == 0

    out = capsys.readouterr().out
    assert snapshot(study_cache) == before
    for name in contracts.CACHE_SUBDIRS:
        assert name in out
    assert "Simulação" in out
    assert "--apply" in out
    assert str(sum(sizes.values())) in out.replace(".", "").replace(" ", "")

    assert cli.main(["clean", "--apply"]) == 0

    for name in contracts.CACHE_SUBDIRS:
        assert not cache.sub(name).exists()
    assert (study_cache / contracts.CACHE_MARKER).is_file()
    assert all(path.read_bytes() == data for path, data in app_files.items())


@pytest.mark.parametrize(
    "target",
    ["app", "app-dentro", "app-acima", "home", "acima-da-home", "repo", "repo-dentro", "raiz"],
)
def test_refuses_app_models_repo_and_home(
    target: str,
    app_models: Path,
    fake_home: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fill_app_models(app_models)
    paths = {
        "app": app_models,
        "app-dentro": app_models / "whisper",
        "app-acima": app_models.parent,
        "home": fake_home,
        "acima-da-home": tmp_path,
        "repo": contracts.REPO_ROOT,
        "repo-dentro": contracts.REPO_ROOT / "scripts" / "diarization_eval",
        "raiz": Path(tmp_path.anchor),
    }
    path = paths[target]
    assert contracts.refusal_reason(path) is not None

    planted = path / "models" / "plantado.onnx"
    inside_tmp = path.is_relative_to(tmp_path)
    if inside_tmp:  # só planta marcador e arquivo onde o teste pode escrever
        planted.parent.mkdir(parents=True, exist_ok=True)
        planted.write_bytes(b"x")
        (path / contracts.CACHE_MARKER).write_text("", encoding="utf-8")
    before = snapshot(tmp_path)

    monkeypatch.setenv(contracts.CACHE_ENV, str(path))
    assert cli.main(["clean", "--apply"]) == contracts.ExitCode.USAGE

    assert "recus" in capsys.readouterr().err.lower()
    assert snapshot(tmp_path) == before
    if inside_tmp:
        assert planted.is_file()
    else:
        assert not (path / contracts.CACHE_MARKER).exists()


def test_allowed_folders(fake_home: Path, tmp_path: Path) -> None:
    assert contracts.refusal_reason(fake_home / "estudo-diar") is None
    assert contracts.refusal_reason(tmp_path / "outra-pasta") is None


def test_does_not_follow_links(
    app_models: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    app_files = fill_app_models(app_models)
    cache, _ = fill_cache()
    outside = tmp_path / "fora-do-estudo"
    (outside / "sub").mkdir(parents=True)
    (outside / "sub" / "manter.txt").write_bytes(b"m" * 123456)
    make_dir_link(cache.sub("models") / "C-model", outside)
    make_dir_link(cache.sub("runs") / "atalho-app", app_models)

    assert cli.main(["clean"]) == 0
    out = capsys.readouterr().out
    assert "link" in out
    assert "123456" not in out.replace(".", "").replace(" ", "")

    assert cli.main(["clean", "--apply"]) == 0

    assert (outside / "sub" / "manter.txt").read_bytes() == b"m" * 123456
    assert all(path.read_bytes() == data for path, data in app_files.items())
    assert not cache.sub("models").exists()
    assert not cache.sub("runs").exists()


def test_a_linked_subfolder_is_removed_as_a_link(app_models: Path, tmp_path: Path) -> None:
    fill_app_models(app_models)
    cache = contracts.open_cache()
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "manter.txt").write_bytes(b"m")
    cache.sub("voices").rmdir()
    make_dir_link(cache.sub("voices"), outside)

    assert cli.main(["clean", "--apply"]) == 0
    assert (outside / "manter.txt").read_bytes() == b"m"
    assert not cache.sub("voices").exists()


def test_change_in_app_models_fails_the_clean(
    app_models: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    files = fill_app_models(app_models)
    fill_cache()
    original = cleanup.remove_entry

    def remove_and_touch_app(path: Path) -> None:
        original(path)
        next(iter(files)).write_bytes(b"mudou")

    monkeypatch.setattr(cleanup, "remove_entry", remove_and_touch_app)
    assert cli.main(["clean", "--apply"]) == contracts.ExitCode.INTEGRITY
    assert "cache de modelos do app" in capsys.readouterr().err


def test_folder_without_marker_is_not_cleaned(
    study_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (study_cache / "models").mkdir(parents=True)
    (study_cache / "models" / "x.onnx").write_bytes(b"x")
    assert cli.main(["clean", "--apply"]) == 2
    assert contracts.CACHE_MARKER in capsys.readouterr().err
    assert (study_cache / "models" / "x.onnx").is_file()


def test_missing_cache_has_nothing_to_clean(
    study_cache: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["clean", "--apply"]) == 0
    assert "nada" in capsys.readouterr().out.lower()
    assert not study_cache.exists()


def test_runner_lock_blocks_the_clean(study_cache: Path) -> None:
    cache, _ = fill_cache()
    (cache.root / contracts.LOCK_FILENAME).write_text("1234", encoding="utf-8")
    assert cli.main(["clean", "--apply"]) == 2
    assert cache.sub("models").exists()


# --- `clean --apply` segura a trava do estudo enquanto apaga ---------------------------------


def lock_owner(cache: contracts.StudyCache) -> str | None:
    lock = cache.root / contracts.LOCK_FILENAME
    return lock.read_text(encoding="ascii") if lock.exists() else None


def watch_removals(monkeypatch: pytest.MonkeyPatch, probe) -> None:
    """Chama `probe` antes de cada remoção real."""
    original = cleanup.remove_entry

    def remove(path: Path) -> None:
        probe()
        original(path)

    monkeypatch.setattr(cleanup, "remove_entry", remove)


def test_a_runner_cannot_start_while_the_clean_removes(
    app_models: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache, _ = fill_cache()
    attempts: list[str] = []

    def start_a_runner() -> None:
        try:
            with runner.study_lock(cache):
                attempts.append("entrou")
        except contracts.UsageError:
            attempts.append("recusado")

    watch_removals(monkeypatch, start_a_runner)

    assert cli.main(["clean", "--apply"]) == 0
    assert attempts == ["recusado"] * len(contracts.CACHE_SUBDIRS)
    assert lock_owner(cache) is None


def test_lock_taken_after_the_check_stops_the_clean(
    study_cache: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cache, _ = fill_cache()
    before = snapshot(study_cache)
    original = contracts.refusal_reason

    def another_runner_starts(path: Path):  # depois de `clean` já ter olhado a trava
        (cache.root / contracts.LOCK_FILENAME).write_text(str(os.getpid()), encoding="ascii")
        return original(path)

    monkeypatch.setattr(contracts, "open_cache", lambda **_kwargs: cache)
    monkeypatch.setattr(contracts, "refusal_reason", another_runner_starts)

    assert cli.main(["clean", "--apply"]) == contracts.ExitCode.USAGE

    assert "runner.lock" in capsys.readouterr().err
    assert lock_owner(cache) == str(os.getpid())  # a trava do outro fica
    (cache.root / contracts.LOCK_FILENAME).unlink()
    assert snapshot(study_cache) == before


def test_lock_is_released_when_a_removal_fails(
    app_models: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache, _ = fill_cache()
    owners: list[str | None] = []

    def fail() -> None:
        owners.append(lock_owner(cache))
        raise OSError("arquivo em uso")

    watch_removals(monkeypatch, fail)

    with pytest.raises(OSError, match="arquivo em uso"):
        cleanup.clean(apply=True)

    assert owners == [str(os.getpid())]
    assert lock_owner(cache) is None


def test_clean_keeps_a_pending_stop(app_models: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache, _ = fill_cache()
    stop = cache.root / contracts.STOP_FILENAME
    stop.touch()
    owners: list[str | None] = []
    watch_removals(monkeypatch, lambda: owners.append(lock_owner(cache)))

    assert cli.main(["clean", "--apply"]) == 0

    assert owners == [str(os.getpid())] * len(contracts.CACHE_SUBDIRS)
    assert stop.exists()
    assert lock_owner(cache) is None


def test_simulation_does_not_take_the_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    cache, _ = fill_cache()
    monkeypatch.setattr(runner, "study_lock", lambda *_a, **_k: pytest.fail("pegou a trava"))
    stop = cache.root / contracts.STOP_FILENAME
    stop.touch()

    assert cli.main(["clean"]) == 0

    assert lock_owner(cache) is None
    assert stop.exists()
