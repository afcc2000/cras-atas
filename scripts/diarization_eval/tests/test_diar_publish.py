"""Publicação de `execucoes/` e `palavras/`: limpa, pequena e sem dados do ensaio."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import test_diar_runner as fakes
from scripts.diarization_eval import contracts, labels, privacy, publish, runner, words


def make_result(stage: str = "E5", *, dry_run: bool = False, code: str | None = None, **change):
    spec = contracts.RunSpec(
        stage=stage,
        candidate="A",
        variant="A055",
        param="0.55",
        recording="med-2a",
        repetition=change.pop("repetition", 1),
        threads=8,
        expected_speakers=2,
        wav_sha256="a" * 64,
        model_sha256="b" * 64,
        engine_code_sha256=code or contracts.engine_code_sha256(),
    )
    values = {
        "status": "ok",
        "reason": "",
        "turns": [[0.0, 1.00004, "0"], [1.0, 2.0, "1"]],
        "t_load_s": 0.1,
        "t_proc_s": 0.2,
        "memory": contracts.Memory(1, 2, 3, 4),
        "cpu_idle_before": 97.0,
        "ac_power": True,
        "power_plan": "Equilibrado",
        "first_of_session": True,
        "versions": {"python": "3.11"},
        "started_at_utc": "2026-01-01T00:00:00+00:00",
        "window": "J1",
        "dry_run": dry_run,
    }
    return contracts.RunResult(spec=spec, key=spec.key(), **{**values, **change})


def _save(run_dir: Path, *results) -> None:
    saver = runner.Runner(cache=None, run_dir=run_dir, wav_dir=None, manifest_path=None)
    for result in results:
        saver._save(result)


def _results_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "publicado"
    fakes.write_manifest(folder / "manifesto.json", [])
    spoken = [
        {"start": 0.1, "end": 0.4, "text": " bom", "segment": 0},
        {"start": 1.2, "end": 1.8, "text": " dia", "segment": 0},
    ]
    words.write_words(folder, "med-2a", "a" * 64, spoken)
    return folder


def test_published_files_are_clean_and_small(tmp_path: Path) -> None:
    results_dir, run_dir = _results_dir(tmp_path), tmp_path / "runs"
    failed = make_result(
        status="falhou", reason="RuntimeError: quebrou", failure_kind="error", turns=[]
    )
    second = make_result(attempt=2)
    stale = make_result(repetition=2, code="c" * 64)
    _save(run_dir, failed, second, stale)

    written = publish.publish(run_dir, results_dir)

    assert [path.name for path in written] == ["E5-A.json"]
    document = json.loads(written[0].read_text(encoding="utf-8"))
    contracts.validate_result("execucoes", document)
    assert [item["attempt"] for item in document["runs"]] == [1, 2]  # todas, e só do código atual
    assert document["runs"][0]["word_labels"] == [None, None]
    assert document["runs"][1]["word_labels"] == [0, 1]
    assert set(document["inputs"]) == {"manifesto.json", "palavras/med-2a.json"}
    files = [*written, results_dir / "palavras" / "med-2a.json"]
    privacy.ensure_publishable(files)
    assert all(path.stat().st_size < privacy.MAX_BYTES for path in files)
    assert not list(results_dir.rglob("*.tmp"))
    assert labels.word_labels([(0.1, 0.4)], []) == [None]


def test_publish_refuses_private_or_rehearsal_data(tmp_path: Path) -> None:
    results_dir = _results_dir(tmp_path)

    _save(tmp_path / "ensaio", make_result("E6", dry_run=True))
    with pytest.raises(contracts.UsageError, match="ensaio"):
        publish.publish(tmp_path / "ensaio", results_dir)

    _save(tmp_path / "runs", make_result("E6", power_plan="C:\\pasta\\plano"))
    with pytest.raises(privacy.PrivacyError):
        publish.publish(tmp_path / "runs", results_dir)
    assert not list((results_dir / "execucoes").glob("*"))


def test_words_never_download_the_asr_model(app_models: Path) -> None:
    with pytest.raises(contracts.UsageError, match="não baixa"):
        words.create_transcriber()

    snapshot = app_models / "whisper" / words.WHISPER_REPO / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").write_bytes(b"falso")

    assert callable(words.create_transcriber())  # o modelo só carrega na primeira transcrição
