"""Contratos do estudo (plano, seções 4.1 a 4.3 e 4.10): S1."""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import contracts

PACKAGE = "scripts.diarization_eval"
PACKAGE_DIR = Path(contracts.__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parents[1]
FAKE_SHA = "ab" * 32


def make_spec(**changes: Any) -> contracts.RunSpec:
    values: dict[str, Any] = {
        "stage": "E5",
        "candidate": "A",
        "variant": "A055",
        "param": "0.55",
        "recording": "med-3a",
        "repetition": 2,
        "threads": 8,
        "expected_speakers": 3,
        "wav_sha256": "11" * 32,
        "model_sha256": "22" * 32,
        "engine_code_sha256": "33" * 32,
    }
    values.update(changes)
    return contracts.RunSpec(**values)


def test_exit_codes_match_the_plan() -> None:
    assert {code.name: int(code) for code in contracts.ExitCode} == {
        "OK": 0,
        "FAILURE": 1,
        "USAGE": 2,
        "INTEGRITY": 3,
        "WINDOW": 4,
        "STOPPED": 5,
    }
    assert contracts.UsageError("x").exit_code == 2
    assert contracts.IntegrityError("x").exit_code == 3
    assert contracts.WindowError("x").exit_code == 4
    assert contracts.StopRequested("x").exit_code == 5


def test_run_key_is_sha256_of_canonical_json() -> None:
    spec = make_spec()
    canonical = (
        '{"candidate":"A","engine_code_sha256":"' + "33" * 32 + '","expected_speakers":3,'
        '"model_sha256":"' + "22" * 32 + '","param":"0.55","recording":"med-3a",'
        '"repetition":2,"stage":"E5","threads":8,"variant":"A055",'
        '"wav_sha256":"' + "11" * 32 + '"}'
    )
    assert contracts.canonical_json(spec.to_dict()) == canonical.encode("utf-8")
    assert spec.key() == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert make_spec().key() == spec.key()


@pytest.mark.parametrize(
    "change",
    [
        {"stage": "E4", "repetition": 1},
        {"variant": "Acal"},
        {"variant": "Acal", "param": "0.60"},
        {"recording": "med-3b"},
        {"repetition": 3},
        {"threads": 1},
        {"wav_sha256": "44" * 32},
        {"model_sha256": "44" * 32},
        {"engine_code_sha256": "44" * 32},
    ],
)
def test_run_key_changes_with_every_field(change: dict[str, Any]) -> None:
    assert make_spec(**change).key() != make_spec().key()


@pytest.mark.parametrize(
    "change",
    [
        {"stage": "E9"},
        {"candidate": "D"},
        {"variant": "Bcal"},
        {"variant": "A055", "param": "0.60"},
        {"param": "0.5"},
        {"param": "0,55"},
        {"recording": "med-9"},
        {"repetition": 0},
        {"repetition": 4},
        {"threads": 0},
        {"expected_speakers": 4},
        {"wav_sha256": "XYZ"},
        {"model_sha256": "AB" * 32},
    ],
)
def test_run_spec_rejects_bad_values(change: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        make_spec(**change)


def test_calibration_run_accepts_every_candidate() -> None:
    for candidate in contracts.CANDIDATES:
        spec = make_spec(
            stage="E4",
            candidate=candidate,
            variant="cal",
            param="0.34",
            recording="cal-4",
            repetition=1,
            expected_speakers=4,
        )
        assert spec.variant == "cal"


def test_run_result_round_trip_and_rounding() -> None:
    spec = make_spec()
    result = contracts.RunResult(
        spec=spec,
        key=spec.key(),
        status="ok",
        reason="",
        turns=[[0.123456, 1.987654, "0"], [2.0, 3.5, "1"]],
        t_load_s=0.5,
        t_proc_s=12.25,
        memory=contracts.Memory(
            base_audio=100, after_model=200, peak_working_set=300, peak_pagefile=400
        ),
        cpu_idle_before=92.5,
        ac_power=True,
        power_plan="equilibrado",
        first_of_session=False,
        versions={"sherpa_onnx": "2.0.4"},
        started_at_utc="2026-12-24T10:00:00Z",
        window="J2",
        dry_run=False,
    )
    assert result.turns[0] == [0.1235, 1.9877, "0"]
    data = result.to_dict()
    assert data["key"] == spec.key()
    assert contracts.RunResult.from_dict(data) == result


def test_run_result_rejects_wrong_key_and_bad_status() -> None:
    spec = make_spec()
    base: dict[str, Any] = {
        "spec": spec,
        "key": spec.key(),
        "status": "ok",
        "reason": "",
        "turns": [],
        "t_load_s": None,
        "t_proc_s": None,
        "memory": contracts.Memory(),
        "cpu_idle_before": None,
        "ac_power": None,
        "power_plan": None,
        "first_of_session": True,
        "versions": {},
        "started_at_utc": "2026-12-24T10:00:00Z",
        "window": None,
        "dry_run": True,
    }
    contracts.RunResult(**base)
    with pytest.raises(ValueError):
        contracts.RunResult(**{**base, "key": FAKE_SHA})
    with pytest.raises(ValueError):
        contracts.RunResult(**{**base, "status": "talvez"})
    with pytest.raises(ValueError):
        contracts.RunResult(**{**base, "status": "falhou", "reason": ""})
    with pytest.raises(ValueError):
        contracts.RunResult(**{**base, "turns": [[2.0, 1.0, "0"]]})


def test_engine_code_hash_ignores_line_endings(tmp_path: Path) -> None:
    lf = tmp_path / "lf"
    crlf = tmp_path / "crlf"
    for folder, newline in ((lf, "\n"), (crlf, "\r\n")):
        folder.mkdir()
        for name in contracts.ENGINE_CODE_FILES:
            text = f"# {name}{newline}x = 1{newline}"
            (folder / name).write_bytes(text.encode("utf-8"))
    assert contracts.ENGINE_CODE_FILES == ("engines.py", "worker.py", "contracts.py")
    digest = contracts.engine_code_sha256(lf)
    assert len(digest) == 64
    assert digest == contracts.engine_code_sha256(crlf)
    (lf / "worker.py").write_bytes(b"# worker.py\nx = 2\n")
    assert contracts.engine_code_sha256(lf) != digest
    (lf / "engines.py").unlink()
    with pytest.raises(FileNotFoundError):
        contracts.engine_code_sha256(lf)


def test_grids_follow_d5_and_extend_once() -> None:
    a_points = contracts.GRIDS["A"].points()
    assert a_points == [f"0.{n}" for n in range(30, 81, 5)]
    assert contracts.GRIDS["B"].points() == a_points
    assert contracts.GRIDS["C"].points() == [f"0.{n}" for n in range(30, 71, 4)]
    assert all(len(grid.points()) == 11 for grid in contracts.GRIDS.values())
    assert contracts.GRIDS["A"].default == "0.55"
    assert contracts.GRIDS["C"].default == "0.50"
    assert contracts.GRIDS["A"].extended("low") == ["0.15", "0.20", "0.25", *a_points]
    assert contracts.GRIDS["C"].extended("high")[-3:] == ["0.74", "0.78", "0.82"]
    with pytest.raises(ValueError):
        contracts.GRIDS["A"].extended("meio")
    assert contracts.format_param(0.3) == "0.30"
    assert contracts.THREADS == 8


def test_recordings_bands_and_voice_ids() -> None:
    assert contracts.CALIBRATION_RECORDINGS == ("cal-2", "cal-3", "cal-4", "cal-6")
    assert contracts.MEASUREMENT_RECORDINGS == (
        "med-2a",
        "med-2b",
        "med-3a",
        "med-3b",
        "med-4a",
        "med-4b",
        "med-5",
        "med-6",
        "med-8",
    )
    assert contracts.RECORDING_SPEAKERS["med-6b"] == 6
    assert contracts.RECORDING_SPEAKERS["ram-60"] == 8
    assert contracts.RECORDING_SPEAKERS["estresse-10"] == 10
    assert contracts.RECORDING_SPEAKERS["ensaio-2"] == 2
    assert contracts.BANDS == ("2", "3", "4", "5-8")
    assert [contracts.band_for(n) for n in (2, 3, 4, 5, 6, 8, 10)] == [
        "2",
        "3",
        "4",
        "5-8",
        "5-8",
        "5-8",
        None,
    ]
    assert contracts.voice_id(1) == "V01"
    assert contracts.voice_id(12) == "V12"
    with pytest.raises(ValueError):
        contracts.voice_id(0)


def _run_result(**changes: Any) -> contracts.RunResult:
    spec = make_spec()
    values: dict[str, Any] = {
        "spec": spec,
        "key": spec.key(),
        "status": "ok",
        "reason": "",
        "turns": [[0.0, 1.0, "0"], [1.0, 2.0, "1"]],
        "t_load_s": None,
        "t_proc_s": None,
        "memory": contracts.Memory(),
        "cpu_idle_before": None,
        "ac_power": None,
        "power_plan": None,
        "first_of_session": True,
        "versions": {},
        "started_at_utc": "2026-12-24T10:00:00Z",
        "window": None,
        "dry_run": True,
    }
    values.update(changes)
    return contracts.RunResult(**values)


def test_word_labels_belong_to_each_run() -> None:
    """Plano 4.10: na E5, um rótulo por palavra em cada execução, não no documento."""
    result = _run_result(word_labels=[0, 1, 1])
    data = result.to_dict()
    assert data["word_labels"] == [0, 1, 1]
    assert contracts.RunResult.from_dict(data) == result
    assert _run_result().word_labels is None
    assert "word_labels" not in contracts.RUN_RESULT_FIELDS  # opcional fora da E5
    assert _run_result(turns=[], word_labels=[None, None]).word_labels == [None, None]
    with pytest.raises(ValueError, match="inteiros ou nulo"):
        _run_result(word_labels=["V01"])
    with pytest.raises(ValueError, match="inteiros ou nulo"):
        _run_result(word_labels=[True])
    with pytest.raises(ValueError, match="nulo"):
        _run_result(word_labels=[0, None])  # há turnos: nenhum rótulo nulo
    with pytest.raises(ValueError, match="nulo"):
        _run_result(turns=[], word_labels=[0])  # sem turno: todos nulos

    head = {"schema": 1, "inputs": {"runs": FAKE_SHA}, "stage": "E5", "candidate": "A"}
    plain = _run_result().to_dict()
    contracts.validate_result("execucoes", {**head, "runs": [plain]})
    contracts.validate_result("execucoes", {**head, "runs": [data]})
    for labels in (["V01"], [0, None]):
        broken = {**head, "runs": [{**data, "word_labels": labels}]}
        with pytest.raises(ValueError, match=r"runs\[0\]\.word_labels"):
            contracts.validate_result("execucoes", broken)


def test_run_without_labels_serializes_to_valid_executions() -> None:
    """Plano 4.10: execução fora da E5 sai de `to_dict()` e valida sem ajuste à mão."""
    head = {"schema": 1, "inputs": {"runs": FAKE_SHA}, "stage": "E4", "candidate": "A"}
    result = _run_result()
    plain = result.to_dict()
    assert "word_labels" not in plain
    contracts.validate_result("execucoes", {**head, "runs": [plain]})
    assert contracts.RunResult.from_dict(plain) == result
    explicit = {**plain, "word_labels": None}
    contracts.validate_result("execucoes", {**head, "runs": [explicit]})
    assert contracts.RunResult.from_dict(explicit) == result


def test_zero_length_turns_leave_word_labels_null() -> None:
    """Emenda 2 e 4.6 a 4.8: trecho de duração zero fica em `turns`, mas não atribui falante."""
    head = {"schema": 1, "inputs": {"runs": FAKE_SHA}, "stage": "E5", "candidate": "A"}
    only_zero = [[1.0, 1.0, "V01"], [2.5, 2.5, "V02"]]
    result = _run_result(turns=only_zero, word_labels=[None, None])
    assert result.turns == only_zero
    assert result.word_labels == [None, None]
    contracts.validate_result("execucoes", {**head, "runs": [result.to_dict()]})
    with pytest.raises(ValueError, match="nulo"):
        _run_result(turns=only_zero, word_labels=[0, 1])
    broken = {**result.to_dict(), "word_labels": [0, 1]}
    with pytest.raises(ValueError, match=r"runs\[0\]\.word_labels"):
        contracts.validate_result("execucoes", {**head, "runs": [broken]})

    mixed = [[1.0, 1.0, "V01"], [1.0, 2.0, "V02"]]
    labelled = _run_result(turns=mixed, word_labels=[0, 0])
    contracts.validate_result("execucoes", {**head, "runs": [labelled.to_dict()]})
    with pytest.raises(ValueError, match="nulo"):
        _run_result(turns=mixed, word_labels=[None, None])
    broken = {**labelled.to_dict(), "word_labels": [None, None]}
    with pytest.raises(ValueError, match=r"runs\[0\]\.word_labels"):
        contracts.validate_result("execucoes", {**head, "runs": [broken]})


def test_ground_truth_needs_turns() -> None:
    document = _valid_documents()["gabaritos"]
    del document["turns"]
    with pytest.raises(ValueError, match="turns"):
        contracts.validate_result("gabaritos", document)


def test_messages_have_no_broken_accents() -> None:
    folder = Path(contracts.__file__).parent
    for path in sorted(folder.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "\u00c3" not in text, path.name


def _valid_documents() -> dict[str, dict[str, Any]]:
    head = {"schema": 1, "inputs": {"assets.json": FAKE_SHA}}
    return {
        "manifesto": {
            **head,
            "assets": [
                {
                    "id": "B-embedding",
                    "candidate": "B",
                    "url": "https://example.invalid/b.onnx",
                    "bytes": 10,
                    "installed_bytes": 10,
                    "installed_files": 1,
                    "sha256": FAKE_SHA,
                    "author_hash": False,
                    "license": "CC-BY-4.0",
                }
            ],
            "voices": [{"id": "V01", "source": "piper", "license": "CC0", "position": 1}],
            "recordings": [
                {
                    "id": "med-2a",
                    "set": "medicao",
                    "voices": ["V01", "V02"],
                    "duration": 360.0,
                    "overlap": 0.08,
                    "supertonic_share": 0.0,
                    "wav_sha256": FAKE_SHA,
                    "rttm_sha256": FAKE_SHA,
                    "turns_sha256": FAKE_SHA,
                    "script_sha256": FAKE_SHA,
                }
            ],
        },
        "calibracao": {
            **head,
            "candidates": {
                "A": {
                    "default": "0.55",
                    "grid": ["0.50", "0.55"],
                    "curve": [{"param": "0.55", "der": {"cal-2": 10.0}, "macro": 10.0}],
                    "extended": False,
                    "chosen": "0.55",
                    "reason": "menor DER macro",
                }
            },
        },
        "execucoes": {**head, "stage": "E5", "candidate": "A", "runs": []},
        "palavras": {
            **head,
            "recording": "med-2a",
            "words": [{"start": 0.0, "end": 0.4, "text": "bom", "segment": 0}],
        },
        "gabaritos": {
            **head,
            "recording": "med-2a",
            "wav_sha256": FAKE_SHA,
            "script_sha256": FAKE_SHA,
            "turns": [{"voice": "V01", "start": 0.0, "end": 1.0}],
        },
        "declaracoes": {
            **head,
            "candidates": {
                candidate: {
                    fact: {
                        "value": True,
                        "evidence": ["fonte fictícia"],
                        "filled_by": "Dev-1",
                        "checked_by": None,
                        "date": "2026-12-24",
                    }
                    for fact in ("commercial_license", "no_account_or_token", "no_new_telemetry")
                }
                for candidate in contracts.CANDIDATES
            },
        },
        "vozes": {
            **head,
            "voices": [{"id": "voz-a", "speaker_id": "V01", "wer": 0.0,
                        "f0_hz": 180.0, "accepted": True, "reason": None}],
            "pairs": [{"a": "voz-a", "b": "voz-b", "auc": 0.95}],
        },
        "pontuacao": {**head, "runs": [], "summary": {}},
        "conferencia": {
            **head,
            "items": [
                {"item": "der", "official": 1.0, "checked": 1.0, "difference": 0.0, "ok": True}
            ],
        },
        "regua": {**head, "gates": [], "recommendation": "manter a stack atual", "highlights": []},
    }


def test_result_schemas_require_version_and_fields() -> None:
    documents = _valid_documents()
    assert set(documents) == set(contracts.RESULT_SCHEMAS)
    for kind, document in documents.items():
        contracts.validate_result(kind, document)
    with pytest.raises(ValueError, match="schema"):
        contracts.validate_result("palavras", {**documents["palavras"], "schema": 2})
    with pytest.raises(ValueError, match="inputs"):
        without_inputs = {k: v for k, v in documents["regua"].items() if k != "inputs"}
        contracts.validate_result("regua", without_inputs)
    broken = _valid_documents()["manifesto"]
    del broken["assets"][0]["author_hash"]
    with pytest.raises(ValueError, match="author_hash"):
        contracts.validate_result("manifesto", broken)
    with pytest.raises(ValueError):
        contracts.validate_result("desconhecido", {})


def test_text_hash_ignores_line_endings() -> None:
    assert contracts.text_sha256("linha 1\nlinha 2\n") == contracts.text_sha256(
        "linha 1\r\nlinha 2\r\n"
    )


def test_amended_contract_schemas_and_fields() -> None:
    assert {"installed_bytes", "installed_files"} <= set(contracts.MANIFEST_ASSET_FIELDS)
    assert "source" in contracts.MANIFEST_VOICE_FIELDS
    assert {"duration", "overlap", "turns_sha256"} <= set(contracts.MANIFEST_RECORDING_FIELDS)
    assert {"attempt", "failure_kind", "provider", "network_attempts", "windows_build"} <= set(
        contracts.RUN_RESULT_FIELDS
    )
    assert {"declaracoes", "vozes", "gabaritos"} <= set(contracts.RESULT_SCHEMAS)
    contracts.validate_result(
        "gabaritos",
        {
            "schema": 1,
            "inputs": {"script": FAKE_SHA, "wav": FAKE_SHA},
            "recording": "med-2a",
            "wav_sha256": FAKE_SHA,
            "script_sha256": FAKE_SHA,
            "turns": [{"voice": "V01", "start": 0.0, "end": 1.0}],
        },
    )
    run = _run_result(word_labels=[None, None, None], turns=[]).to_dict()
    executions = {
        "schema": 1,
        "inputs": {"runs": FAKE_SHA},
        "stage": "E5",
        "candidate": "A",
        "runs": [run],
    }
    contracts.validate_result("execucoes", executions)
    with pytest.raises(ValueError, match="inteiros ou nulo"):
        broken = {**executions, "runs": [{**run, "word_labels": ["V01"]}]}
        contracts.validate_result("execucoes", broken)
    manifest = _valid_documents()["manifesto"]
    manifest["recordings"][0]["set"] = "desconhecido"
    with pytest.raises(ValueError, match="set desconhecido"):
        contracts.validate_result("manifesto", manifest)


def test_every_command_is_registered() -> None:
    expected = {
        "prepare",
        "rehearsal",
        "voices",
        "corpus",
        "words",
        "calibrate",
        "measure",
        "ram",
        "extras",
        "status",
        "publish",
        "score",
        "crosscheck",
        "gates",
        "report",
        "check-isolation",
        "clean",
    }
    assert set(cli.COMMANDS) == expected
    parser = cli.build_parser()
    subparsers = next(
        action for action in parser._actions if isinstance(action, cli.argparse._SubParsersAction)
    )
    assert set(subparsers.choices) == expected
    for name, command in cli.COMMANDS.items():
        assert command.module.startswith(PACKAGE + ".")
        assert command.function == "cmd_" + name.replace("-", "_")
        assert command.slice in {"S1", "S2", "S3", "S4", "S5", "S6", "S7"}


def test_main_imports_commands_only_when_used() -> None:
    tree = ast.parse((PACKAGE_DIR / "__main__.py").read_text(encoding="utf-8"))
    top_level: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            top_level.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            top_level.add(node.module + ":" + ",".join(alias.name for alias in node.names))
    local = {name for name in top_level if "diarization_eval" in name or name.startswith(".")}
    assert local <= {"scripts.diarization_eval:contracts"}
    code = (
        "import sys, scripts.diarization_eval.__main__ as m; "
        "print(sorted(k for k in sys.modules if k.startswith('scripts.diarization_eval')))"
    )
    loaded = subprocess.run(  # noqa: S603 - o próprio Python, sem shell
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert ast.literal_eval(loaded.strip()) == [
        "scripts.diarization_eval",
        "scripts.diarization_eval.__main__",
        "scripts.diarization_eval.contracts",
    ]


def test_command_from_a_later_slice_says_so(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = dataclasses.replace(
        cli.COMMANDS["rehearsal"], module=PACKAGE + ".modulo_que_nao_existe"
    )
    monkeypatch.setitem(cli.COMMANDS, "rehearsal", command)
    assert cli.main(["rehearsal"]) == 2
    err = capsys.readouterr().err
    assert "rehearsal" in err
    assert command.slice in err


@pytest.mark.parametrize("command", ["words", "calibrate", "measure", "ram", "extras"])
def test_heavy_commands_need_window_and_until(command: str) -> None:
    extra = ["--repetition", "1"] if command == "measure" else []
    with pytest.raises(SystemExit) as stopped:
        cli.build_parser().parse_args([command, *extra])
    assert stopped.value.code == 2
    args = cli.build_parser().parse_args(
        [command, "--window", "J1", "--until", "2026-12-26T18:00", "--retry-failed", *extra]
    )
    assert args.window == "J1"
    assert args.retry_failed is True


def test_measure_repetition_is_one_to_three() -> None:
    parser = cli.build_parser()
    base = ["measure", "--window", "J2", "--until", "2026-12-26T18:00"]
    assert parser.parse_args([*base, "--repetition", "3"]).repetition == 3
    for bad in ([], ["--repetition", "0"], ["--repetition", "4"]):
        with pytest.raises(SystemExit):
            parser.parse_args([*base, *bad])


def test_options_of_the_plan_are_parsed() -> None:
    parser = cli.build_parser()
    assert parser.parse_args(["prepare"]).verify_remote is None
    assert parser.parse_args(["prepare", "--verify-remote", "B"]).verify_remote == "B"
    assert parser.parse_args(["report", "--check"]).check is True
    assert parser.parse_args(["clean"]).apply is False
    assert parser.parse_args(["clean", "--apply"]).apply is True
    args = parser.parse_args(["check-isolation", "--base", "origin/x", "--slice", "S1"])
    assert (args.base, args.slice) == ("origin/x", "S1")
    with pytest.raises(SystemExit):
        parser.parse_args(["check-isolation"])


def test_cache_variable_is_required(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(contracts.CACHE_ENV)
    assert cli.main(["clean"]) == 2
    assert contracts.CACHE_ENV in capsys.readouterr().err


def test_cache_gets_marker_and_subfolders(study_cache: Path) -> None:
    cache = contracts.open_cache()
    assert cache.root == study_cache.resolve()
    assert (study_cache / contracts.CACHE_MARKER).is_file()
    assert contracts.CACHE_SUBDIRS == (
        "downloads",
        "models",
        "voices",
        "utterances",
        "wav",
        "runs",
        "rehearsal",
        "scoring-venv",
        "uv",
    )
    for name in contracts.CACHE_SUBDIRS:
        assert (study_cache / name).is_dir()
        assert cache.sub(name) == study_cache.resolve() / name
    assert contracts.open_cache().root == cache.root


def test_cache_refuses_relative_path_and_foreign_folder(tmp_path: Path) -> None:
    with pytest.raises(contracts.UsageError):
        contracts.open_cache("pasta-relativa")
    foreign = tmp_path / "pasta-de-outra-coisa"
    foreign.mkdir()
    (foreign / "documento.txt").write_text("x", encoding="utf-8")
    with pytest.raises(contracts.UsageError, match=contracts.CACHE_MARKER):
        contracts.open_cache(str(foreign))
    assert not (foreign / contracts.CACHE_MARKER).exists()


def test_app_models_root_matches_the_app(app_models: Path) -> None:
    from cras_atas.config import shared_models_root

    assert contracts.app_models_root() == shared_models_root() == app_models


def test_offline_environment_after_e0() -> None:
    assert contracts.OFFLINE_ENV == {"HF_HUB_OFFLINE": "1", "ORT_DISABLE_TELEMETRY": "1"}


def test_declarations_need_value_and_source() -> None:
    """CA-DIAR-08: fato declarado sem valor ou sem fonte é recusado."""
    valid = _valid_documents()["declaracoes"]
    contracts.validate_result("declaracoes", valid)
    for candidate, facts in valid["candidates"].items():
        for fact, declared in facts.items():
            for field in ("value", "evidence", "filled_by", "checked_by", "date"):
                broken = _valid_documents()["declaracoes"]
                broken["candidates"][candidate][fact] = {
                    key: value for key, value in declared.items() if key != field
                }
                expected = rf"candidates\.{candidate}\.{fact} sem o campo {field}"
                with pytest.raises(ValueError, match=expected):
                    contracts.validate_result("declaracoes", broken)
            broken = _valid_documents()["declaracoes"]
            del broken["candidates"][candidate][fact]
            with pytest.raises(ValueError, match=f"sem o campo {fact}"):
                contracts.validate_result("declaracoes", broken)
