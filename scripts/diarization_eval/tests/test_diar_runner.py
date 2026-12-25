"""Fila: trava, parada, retomada, janela e ensaio, com o worker real e motor falso.

Os motores, modelos e gravações falsos daqui também servem aos outros testes da S3: nenhum
modelo, voz ou áudio real. Os "modelos" são bytes curtos e o WAV é uma rampa. O worker roda
de verdade, num processo à parte, com o motor gravado em `tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import wave
from argparse import Namespace
from contextlib import nullcontext
from pathlib import Path

import pytest
from scripts.diarization_eval import (
    contracts,
    integrity,
    pc_state,
    publish,
    rehearsal,
    runner,
    words,
)

ENGINE = '''
import os
import time


class Engine:
    def prepare(self):
        pass

    def load(self):
        pass

    def diarize(self, samples):
        mode = os.environ.get("FAKE_ENGINE", "ok")
        if mode == "fail":
            raise RuntimeError("motor falso quebrou")
        if mode == "hang":
            time.sleep(60)
        return [[0.0, 0.5, "0"], [0.5, 1.0, "1"]]

    def providers(self):
        return ("cpu",)


def build(job):
    return Engine()
'''
FACTORY = "diar_fake_engine:build"


def install_engine(tmp_path: Path, monkeypatch) -> str:
    folder = tmp_path / "motor-falso"
    folder.mkdir(exist_ok=True)
    (folder / "diar_fake_engine.py").write_text(ENGINE, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(folder))
    return FACTORY


def fake_assets() -> list[integrity.Asset]:
    def digest(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def asset(name, candidate, filename, *, blob=False, **extra):
        data = name.encode()
        git_blob = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324
        return integrity.Asset(
            id=name,
            candidate=candidate,
            url=f"https://exemplo.invalid/{filename}",
            bytes=len(data),
            sha256=None if blob else digest(data),
            license="teste",
            author_hash=None,
            kind="file",
            area="models",
            inner=(),
            git_blob=git_blob if blob else None,
            app_cache_path=None,
            **extra,
        )

    inner = b"segmentacao"
    segmentation = integrity.Asset(
        id="A-segmentation",
        candidate="A",
        url="https://exemplo.invalid/seg.tar.bz2",
        bytes=1,
        sha256=digest(b"x"),
        license="teste",
        author_hash=None,
        kind="archive",
        area="models",
        inner=(integrity.InnerFile(path="pasta/model.int8.onnx", bytes=len(inner),
                                   sha256=digest(inner)),),
        git_blob=None,
        app_cache_path=None,
    )
    return [
        segmentation,
        asset("A-embedding", "A", "small.onnx"),
        asset("B-embedding", "B", "large.onnx"),
        asset("C-model", "C", "model.int8.onnx"),
        asset("C-preprocessor", "C", "preprocessor_core.onnx"),
        asset("C-constants", "C", "constants.npz"),
        asset("C-diarize", "C", "diarize.py", blob=True),
    ]


def write_models(cache: contracts.StudyCache, assets: list[integrity.Asset]) -> None:
    for asset in assets:
        path = integrity.asset_path(cache, asset)
        data = asset.id.encode()
        if asset.kind == "archive":
            path, data = path / asset.inner[0].path, b"segmentacao"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def write_wav(path: Path, seconds: float = 1.0) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = int(16_000 * seconds)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16_000)
        wav.writeframes(struct.pack(f"<{frames}h", *(n % 100 for n in range(frames))))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def recording_entry(name: str, wav_sha256: str, duration: float = 1.0) -> dict:
    fields = dict.fromkeys(contracts.MANIFEST_RECORDING_FIELDS, "0" * 64)
    fields |= {"id": name, "set": "medicao", "voices": [], "duration": duration}
    fields |= {"overlap": 0.0, "supertonic_share": 0.0, "wav_sha256": wav_sha256}
    return fields


def write_manifest(path: Path, recordings: list[dict]) -> Path:
    document = {"schema": 1, "inputs": {}, "assets": [], "voices": [], "recordings": recordings}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def pc_ready(*_args, **_kwargs) -> pc_state.PcState:
    return pc_state.PcState(ac_power=True, power_plan="Equilibrado", cpu_idle_before=97.0)


def runner_options(factory: str) -> dict:
    return {
        "factory": factory,
        "pc_check": pc_ready,
        "keep_awake": nullcontext,
        "sleep": lambda _seconds: None,
    }


def study(monkeypatch, recordings=("med-2a",)):
    """Pasta do estudo com modelos e WAVs falsos, e o manifesto que os fixa."""
    assets = fake_assets()
    monkeypatch.setattr(integrity, "load_assets", lambda *_args: assets)
    cache = contracts.open_cache()
    write_models(cache, assets)
    entries = [
        recording_entry(name, write_wav(cache.sub("wav") / f"{name}.wav")) for name in recordings
    ]
    manifest = write_manifest(cache.root.parent / "resultados" / "manifesto.json", entries)
    return cache, manifest


TASKS = [
    runner.Task("E5", "A", "A055", "0.55", "med-2a"),
    runner.Task("E5", "B", "Bcal", "0.55", "med-2a"),
]


@pytest.fixture
def factory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    return install_engine(tmp_path, monkeypatch)


def _runner(cache, manifest: Path, factory: str, **extra) -> runner.Runner:
    return runner.Runner(
        cache=cache,
        run_dir=cache.sub("runs"),
        wav_dir=cache.sub("wav"),
        manifest_path=manifest,
        **runner_options(factory),
        **extra,
    )


def _saved(cache) -> list[contracts.RunResult]:
    return runner.load_results(cache.sub("runs"))


def test_nothing_runs_without_verified_assets(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch)
    queue = _runner(cache, manifest, factory)

    model = cache.sub("models") / "B-embedding" / "large.onnx"
    good = model.read_bytes()
    model.write_bytes(b"trocado")
    with pytest.raises(contracts.IntegrityError):
        queue.run(TASKS)
    model.write_bytes(good)

    wav = cache.sub("wav") / "med-2a.wav"
    wav.write_bytes(wav.read_bytes() + b"\0\0")
    with pytest.raises(contracts.IntegrityError):
        queue.run(TASKS)

    assert _saved(cache) == [] and queue.worker_pids == []


def test_c_files_go_to_one_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    cache, manifest = study(monkeypatch)

    models = runner.verify_models(cache, "C", manifest_path=manifest)

    assert len({path.parent for path in models.files.values()}) == 1
    assert sorted(path.name for path in models.files.values()) == [
        "constants.npz",
        "diarize.py",
        "model.int8.onnx",
        "preprocessor_core.onnx",
    ]
    assert models.git_blob == integrity.git_blob_sha1(models.files["C-diarize"])


def test_resume_skips_finished_runs(monkeypatch: pytest.MonkeyPatch, factory: str) -> None:
    cache, manifest = study(monkeypatch)

    first = _runner(cache, manifest, factory).run(TASKS[:1])
    second = _runner(cache, manifest, factory).run(TASKS)

    assert [item.status for item in first + second] == ["ok", "ok"], first + second
    assert [item.spec.candidate for item in second] == ["B"]
    assert len(_saved(cache)) == 2
    assert first[0].turns == [[0.0, 0.5, "0"], [0.5, 1.0, "1"]]
    assert first[0].cpu_idle_before == 97.0 and first[0].first_of_session
    assert _runner(cache, manifest, factory).run(TASKS) == []


def test_retry_keeps_every_attempt(monkeypatch: pytest.MonkeyPatch, factory: str) -> None:
    cache, manifest = study(monkeypatch)
    monkeypatch.setenv("FAKE_ENGINE", "fail")
    failed = _runner(cache, manifest, factory).run(TASKS[:1])
    assert (failed[0].status, failed[0].failure_kind, failed[0].attempt) == ("falhou", "error", 1)

    monkeypatch.setenv("FAKE_ENGINE", "ok")
    assert _runner(cache, manifest, factory).run(TASKS[:1]) == []
    retried = _runner(cache, manifest, factory, retry_failed=True).run(TASKS[:1])

    assert (retried[0].status, retried[0].attempt) == ("ok", 2)
    assert sorted(item.status for item in _saved(cache)) == ["falhou", "ok"]


def test_stop_discards_the_partial_run(monkeypatch: pytest.MonkeyPatch, factory: str) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    starts = []

    def stop_on_second() -> None:
        starts.append(1)
        if len(starts) == 2:
            stop.touch()

    class Hanging(runner.Runner):
        def _call_worker(self, job):
            if starts:
                monkeypatch.setenv("FAKE_ENGINE", "hang")
            return super()._call_worker(job)

    queue = Hanging(
        cache=cache,
        run_dir=cache.sub("runs"),
        wav_dir=cache.sub("wav"),
        manifest_path=manifest,
        on_started=stop_on_second,
        **runner_options(factory),
    )
    with pytest.raises(contracts.StopRequested), runner.study_lock(cache):
        queue.run(TASKS)

    assert [item.spec.candidate for item in _saved(cache)] == ["A"]
    assert not (cache.sub("runs") / "em-curso").exists()
    assert not (cache.root / contracts.LOCK_FILENAME).exists()


def test_stop_ends_the_real_worker(monkeypatch: pytest.MonkeyPatch, factory: str) -> None:
    cache, manifest = study(monkeypatch)
    monkeypatch.setenv("FAKE_ENGINE", "hang")
    queue = _runner(cache, manifest, factory, on_started=(cache.root / "STOP").touch)

    with pytest.raises(contracts.StopRequested):
        queue.run(TASKS)

    assert queue.worker_pids
    assert not any(runner.process_alive(pid) for pid in queue.worker_pids)
    assert _saved(cache) == []


def test_stop_created_before_the_lock_starts_nothing_and_the_same_command_resumes(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    stop.touch()
    queue = _runner(cache, manifest, factory)

    with pytest.raises(contracts.StopRequested), runner.study_lock(cache):
        queue.run(TASKS)

    assert queue.worker_pids == [] and _saved(cache) == []
    assert not stop.exists()  # parada atendida: o arquivo é consumido
    assert not (cache.root / contracts.LOCK_FILENAME).exists()
    with runner.study_lock(cache):
        assert [item.status for item in queue.run(TASKS)] == ["ok", "ok"]


def test_resume_after_a_stop_in_the_middle_of_a_run(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    monkeypatch.setenv("FAKE_ENGINE", "hang")
    stopped = _runner(cache, manifest, factory, on_started=stop.touch)

    with pytest.raises(contracts.StopRequested), runner.study_lock(cache):
        stopped.run(TASKS)

    assert not stop.exists() and _saved(cache) == []
    assert stopped.worker_pids
    assert not any(runner.process_alive(pid) for pid in stopped.worker_pids)
    monkeypatch.setenv("FAKE_ENGINE", "ok")
    with runner.study_lock(cache):
        assert [item.status for item in _runner(cache, manifest, factory).run(TASKS)] == ["ok"] * 2


@pytest.mark.parametrize("command", ["calibrate", "measure", "ram", "extras", "words", "rehearsal"])
def test_stop_created_while_a_command_starts_is_honored(
    command: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    started: list[str] = []

    def startup(*_args, **_kwargs):
        stop.touch()  # o pedido chega entre a subida do comando e a trava
        return cache, runner.Window.parse("J1", "2999-01-01T00:00:00")

    monkeypatch.setattr(contracts, "RESULTS_DIR", manifest.parent)
    monkeypatch.setattr(runner, "open_window", startup)
    monkeypatch.setattr(contracts, "open_cache", lambda *_a, **_k: startup()[0])
    monkeypatch.setattr(runner, "chosen_params", lambda _dir: dict.fromkeys("ABC", "0.55"))
    monkeypatch.setattr(runner, "_study_runner", lambda *_a: _runner(cache, manifest, "x:y"))
    monkeypatch.setattr(runner.Runner, "run", lambda *_a: started.append("fila") or [])
    monkeypatch.setattr(runner, "calibrate", lambda *_a: started.append("grade") or 0)
    monkeypatch.setattr(runner, "measurement_recordings", lambda _m: started.append("asr") or ())
    monkeypatch.setattr(rehearsal, "default_tools", lambda: None)
    monkeypatch.setattr(rehearsal, "rehearse", lambda *_a: started.append("ensaio"))
    commands = {
        "calibrate": runner.cmd_calibrate,
        "measure": runner.cmd_measure,
        "ram": runner.cmd_ram,
        "extras": runner.cmd_extras,
        "words": words.cmd_words,
        "rehearsal": rehearsal.cmd_rehearsal,
    }
    monkeypatch.setattr(runner, "extra_tasks", lambda *_a: [])
    monkeypatch.setattr(runner, "measure_tasks", lambda *_a: [])

    with pytest.raises(contracts.StopRequested) as stopped:
        commands[command](Namespace(repetition=1, retry_failed=False))

    assert stopped.value.exit_code == contracts.ExitCode.STOPPED
    assert started == [] and not stop.exists()
    assert not (cache.root / contracts.LOCK_FILENAME).exists()


def test_publish_keeps_a_pending_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    stop.touch()
    monkeypatch.setattr(contracts, "RESULTS_DIR", manifest.parent)

    assert publish.cmd_publish(Namespace()) == 0

    assert stop.exists()


def test_lock_release_leaves_another_runners_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    cache, _ = study(monkeypatch)
    lock = cache.root / contracts.LOCK_FILENAME
    with runner.study_lock(cache):
        lock.write_text("1")  # o ensaio soltou a trava e outro runner a pegou

    assert lock.read_text() == "1"


def test_stop_during_calibration_scoring_is_honored(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch, contracts.CALIBRATION_RECORDINGS)
    monkeypatch.setattr(
        contracts,
        "GRIDS",
        {name: contracts.Grid(50, 50, 5, 50) for name in contracts.CANDIDATES},
    )
    queue = _runner(cache, manifest, factory)

    def score_and_ask_to_stop(_cache) -> dict:
        (cache.root / contracts.STOP_FILENAME).touch()
        return {}

    with pytest.raises(contracts.StopRequested):
        runner.calibrate(queue, manifest.parent, score=score_and_ask_to_stop)


def test_stop_during_transcription_discards_the_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cache, manifest = study(monkeypatch)
    stop = cache.root / contracts.STOP_FILENAME
    window = runner.Window.parse("J1", "2999-01-01T00:00:00")
    monkeypatch.setattr(contracts, "RESULTS_DIR", manifest.parent)
    monkeypatch.setattr(runner, "open_window", lambda _args: (cache, window))
    monkeypatch.setattr(runner, "measurement_recordings", lambda _manifest: ("med-2a",))
    monkeypatch.setattr(pc_state, "check", pc_ready)
    monkeypatch.setattr(words, "create_transcriber", lambda: lambda _s: stop.touch() or [])

    with pytest.raises(contracts.StopRequested):
        words.cmd_words(Namespace())

    assert not (manifest.parent / "palavras").exists() and not stop.exists()


def test_lock_keeps_runners_apart(monkeypatch: pytest.MonkeyPatch) -> None:
    cache, _ = study(monkeypatch)
    lock = cache.root / contracts.LOCK_FILENAME
    lock.write_text(str(os.getpid()))
    with pytest.raises(contracts.UsageError), runner.study_lock(cache):
        pass

    dead = subprocess.Popen([shutil.which("git"), "--version"], stdout=subprocess.DEVNULL)  # noqa: S603
    dead.wait()
    lock.write_text(str(dead.pid))
    with runner.study_lock(cache):
        assert lock.read_text() == str(os.getpid())
    assert not lock.exists()


def test_run_does_not_start_past_the_window(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch)
    window = runner.Window.parse("J1", "2000-01-01T00:00:00")

    with pytest.raises(contracts.WindowError):
        _runner(cache, manifest, factory, window=window).run(TASKS)

    assert _saved(cache) == []
    assert runner.forecast_s(100, []) == 95
    assert runner.forecast_s(100, [0.1, 1.0]) == 160


@pytest.mark.parametrize(
    "command",
    [
        words.cmd_words,
        runner.cmd_calibrate,
        runner.cmd_measure,
        runner.cmd_ram,
        runner.cmd_extras,
    ],
)
def test_heavy_stages_need_window_and_rehearsal(command) -> None:
    def args(until: str) -> Namespace:
        return Namespace(window="J1", until=until, retry_failed=False, repetition=1)

    with pytest.raises(contracts.WindowError):
        command(args("2000-01-01T00:00:00"))
    with pytest.raises(contracts.UsageError, match="rehearsal"):
        command(args("2999-01-01T00:00:00"))


def test_measure_needs_committed_calibration(tmp_path: Path) -> None:
    results = tmp_path / "repo"
    results.mkdir()
    git = shutil.which("git")

    def run(*arguments: str) -> None:
        identity = ["-c", "user.name=teste", "-c", "user.email=teste@exemplo.invalid"]
        command = [git, *identity, "-c", "commit.gpgsign=false", *arguments]
        subprocess.run(command, cwd=results, check=True, capture_output=True)  # noqa: S603

    entry = dict.fromkeys(contracts.CALIBRATION_FIELDS, "0.55")
    entry["curve"] = []
    path = results / "calibracao.json"
    document = {
        "schema": 1,
        "inputs": {},
        "candidates": dict.fromkeys(contracts.CANDIDATES, entry),
    }
    run("init", "-q")
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(contracts.UsageError, match="commitado"):
        runner.chosen_params(results)

    run("add", "calibracao.json")
    run("commit", "-qm", "calibracao")
    assert runner.chosen_params(results) == {"A": "0.55", "B": "0.55", "C": "0.55"}

    path.write_text(json.dumps(document, indent=1), encoding="utf-8")
    with pytest.raises(contracts.UsageError, match="commitado"):
        runner.chosen_params(results)


def test_stage_queues_follow_the_plan() -> None:
    manifest = {"recordings": [{"id": name} for name in ("med-6b", "ram-120", "estresse-10")]}
    chosen = {"A": "0.55", "B": "0.60", "C": "0.46"}

    first = runner.measure_tasks(manifest, chosen, 1)
    second = runner.measure_tasks(manifest, chosen, 2)
    assert len(first) == 9 * 3 and {t.variant for t in first} == {"A055", "Bcal", "Ccal"}
    assert [t.variant for t in first[:3]] == ["A055", "Bcal", "Ccal"]
    assert [t.variant for t in second[:3]] == ["Bcal", "Ccal", "A055"]
    assert first[-1].recording == "med-6b"
    assert len(runner.measure_tasks(manifest, {**chosen, "A": "0.60"}, 1)) == 9 * 4
    assert [t.recording for t in runner.ram_tasks(chosen)] == ["ram-60"] * 3

    extras = runner.extra_tasks(manifest, chosen)
    assert {t.candidate for t in extras if t.threads == 1} == {"A", "B", "C"}
    assert {t.recording for t in extras if t.threads == 1} == {"med-6b"}
    informed = [t for t in extras if t.threads == 8 and t.recording.startswith("med-")]
    assert len(informed) == 18 and {t.candidate for t in informed} == {"A", "B"}


def test_calibration_extends_the_grid_once(
    monkeypatch: pytest.MonkeyPatch, factory: str
) -> None:
    cache, manifest = study(monkeypatch, contracts.CALIBRATION_RECORDINGS)
    monkeypatch.setattr(
        contracts,
        "GRIDS",
        {name: contracts.Grid(50, 50, 5, 50) for name in contracts.CANDIDATES},
    )
    answers = [{"A": ["0.45"]}, {}]
    queue = _runner(cache, manifest, factory)

    runner.calibrate(queue, manifest.parent, score=lambda _cache: answers.pop(0))

    saved = _saved(cache)
    assert len(saved) == 3 * 4 + 4 and {item.spec.variant for item in saved} == {"cal"}
    assert (manifest.parent / "execucoes" / "E4-A.json").is_file()
