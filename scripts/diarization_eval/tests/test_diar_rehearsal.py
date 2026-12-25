"""Ensaio com peças falsas e a fila real: os cinco passos, a parada e a retomada."""

from __future__ import annotations

import json
from functools import partial
from pathlib import Path

import pytest
import test_diar_runner as fakes
from scripts.diarization_eval import contracts, publish, rehearsal, runner


def test_rehearsal_runs_every_step(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache, _ = fakes.study(monkeypatch, ())
    factory = fakes.install_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path / "publicado")
    calls: list[str] = []
    logged: list[str] = []
    takes = iter(range(100))

    def speak(voice: str, text: str, _root: Path):
        calls.append("voz")
        return [next(takes) if voice == "daniel" else 0], 16_000

    def corpus(_cache, folder: Path) -> dict:
        calls.append("corpus")
        digest = fakes.write_wav(folder / "wav" / "ensaio-2.wav")
        return fakes.recording_entry("ensaio-2", digest)

    def clean() -> int:
        assert not (cache.root / contracts.LOCK_FILENAME).exists()  # `clean` recusa a trava
        calls.append("limpeza")
        return 0

    tools = rehearsal.Tools(
        speak=speak,
        corpus=corpus,
        transcribe=lambda _wav: calls.append("palavras") or [],
        score=lambda _cache, _folder: calls.append("pontua"),
        conclude=lambda _folder: calls.append("conclui"),
        clean=clean,
    )
    make_runner = partial(runner.Runner, **fakes.runner_options(factory))

    with runner.study_lock(cache):
        rehearsal.rehearse(cache, tools, make_runner, log=logged.append)

    assert calls == ["voz"] * 8 + ["corpus", "palavras", "pontua", "conclui", "limpeza"]
    assert [line[:3] for line in logged if line[0].isdigit()] == [
        "1/5", "2/5", "3/5", "4/5", "5/5",
    ]
    folder = cache.sub("rehearsal")
    summary = json.loads((folder / runner.REHEARSAL_DONE).read_text(encoding="utf-8"))
    assert summary["voices_repeat"] == {
        "maria": True, "daniel": False, "cadu": True, "supertonic-0": True,
    }
    results = runner.load_results(folder / "runs")
    assert len(results) == 3 + 6 + 1 and all(item.dry_run for item in results)
    assert all(item.status == "ok" for item in results)
    assert runner.load_results(cache.sub("runs")) == []
    with pytest.raises(contracts.UsageError):
        publish.publish(folder / "runs", tmp_path / "publicado", stages=("ensaio",))
    runner.require_rehearsal(cache)


def test_stop_asked_during_scoring_is_not_swallowed_by_the_deliberate_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache, _ = fakes.study(monkeypatch, ())
    factory = fakes.install_engine(tmp_path, monkeypatch)
    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path / "publicado")
    stop = cache.root / contracts.STOP_FILENAME

    def corpus(_cache, folder: Path) -> dict:
        digest = fakes.write_wav(folder / "wav" / "ensaio-2.wav")
        return fakes.recording_entry("ensaio-2", digest)

    tools = rehearsal.Tools(
        speak=lambda *_args: ([0], 16_000),
        corpus=corpus,
        transcribe=lambda _wav: [],
        score=lambda _cache, _folder: stop.touch(),
        conclude=lambda _folder: None,
        clean=lambda: pytest.fail("a parada pedida tinha de interromper o ensaio"),
    )
    make_runner = partial(runner.Runner, **fakes.runner_options(factory))

    with pytest.raises(contracts.StopRequested), runner.study_lock(cache):
        rehearsal.rehearse(cache, tools, make_runner, log=lambda _line: None)

    assert not stop.exists()
    assert not (cache.sub("rehearsal") / runner.REHEARSAL_DONE).exists()
