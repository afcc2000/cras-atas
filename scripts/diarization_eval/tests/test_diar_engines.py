"""Motores e worker com sherpa, `diarize.py` e áudio falsos (plano 4.3, 4.4 e 4.7)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import ClassVar

import numpy as np
import pytest
import test_diar_runner as fakes
from scripts.diarization_eval import contracts, engines, integrity, worker

from cras_atas.services import diarization

DIARIZE = '''
import numpy as np
import soundfile as sf

SEEN = []


class OnnxDiarizer:
    def __init__(self, onnx_dir, threads=None, model_filename="model.int8.onnx"):
        self.options = (threads, model_filename)
        self.preprocessor_core = self.model = self

    def diarize(self, waveform, sample_rate=16000):
        SEEN.append((waveform.copy(), sample_rate))
        return np.zeros((1, 10, 2))

    def get_providers(self):
        return ["CPUExecutionProvider"]


def extract_speaker_dict(probs, threshold=0.5):
    return [{"Start": 0.0, "End": threshold, "Speaker": 1}]
'''


class FakeSherpa:
    created: ClassVar[list] = []

    def __init__(self, segmentation, embedding, **options):
        self.options = options
        self.calls: list = []
        self.clusters: list = []
        FakeSherpa.created.append(self)

    def _runtime(self, clusters):
        self.clusters.append(clusters)

    def diarize(self, samples, sample_rate, expected_speakers=None):
        self.calls.append((samples.copy(), sample_rate, expected_speakers))
        return []


@pytest.fixture
def fake_engines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    FakeSherpa.created = []
    monkeypatch.setattr(diarization, "SherpaOnnxDiarizer", FakeSherpa)
    monkeypatch.setitem(sys.modules, "soundfile", None)  # importar `soundfile` de verdade falha
    monkeypatch.setitem(sys.modules, engines.NEMOTRON_MODULE, None)
    folder = tmp_path / "c"
    folder.mkdir()
    (folder / "diarize.py").write_text(DIARIZE, encoding="utf-8")
    fakes.write_wav(tmp_path / "audio.wav")
    return folder


def _job(tmp_path: Path, candidate: str, recording: str = "med-2a", stage: str = "E5") -> dict:
    spec = contracts.RunSpec(
        stage=stage,
        candidate=candidate,
        variant={"A": "A055", "B": "Bcal", "C": "Ccal"}[candidate],
        param="0.55",
        recording=recording,
        repetition=1,
        threads=8,
        expected_speakers=contracts.RECORDING_SPEAKERS[recording],
        wav_sha256="0" * 64,
        model_sha256="0" * 64,
        engine_code_sha256="0" * 64,
    )
    files = {name: str(tmp_path / "c" / name) for name in engines.MODEL_ASSETS[candidate]}
    files["C-diarize"] = str(tmp_path / "c" / "diarize.py")
    diarize = tmp_path / "c" / "diarize.py"
    return {
        "spec": spec.to_dict(),
        "files": files,
        "git_blob": integrity.git_blob_sha1(diarize) if diarize.is_file() else None,
        "wav": str(tmp_path / "audio.wav"),
    }


def test_engines_get_the_same_input(tmp_path: Path, fake_engines: Path) -> None:
    answers = [worker.execute(_job(tmp_path, name)) for name in contracts.CANDIDATES]

    assert [answer["status"] for answer in answers] == ["ok"] * 3, answers
    seen = [(samples, rate) for fake in FakeSherpa.created for samples, rate, _ in fake.calls]
    seen += sys.modules[engines.NEMOTRON_MODULE].SEEN
    assert len(seen) == 3
    for samples, rate in seen:
        assert rate == 16_000 and samples.dtype == np.float32
        np.testing.assert_array_equal(samples, seen[0][0])
    for fake in FakeSherpa.created:
        assert fake.options == {
            "threshold": 0.55,
            "min_duration_on": 0.3,
            "min_duration_off": 0.5,
            "num_threads": 8,
        }
    assert answers[2]["turns"] == [[0.0, 0.55, "1"]]


def test_speaker_count_is_given_only_in_e7(tmp_path: Path, fake_engines: Path) -> None:
    given = engines.speaker_count_given_to_engine
    assert given("E7", "A", "med-8", 8) == 8
    assert given("E7", "B", "med-2a", 8) == 2
    assert given("E7", "C", "med-8", 8) is None
    assert given("E7", "A", "med-8", 1) is None
    assert given("E7", "A", "ram-120", 8) is None
    assert given("E7", "B", "estresse-10", 8) is None
    for stage in ("E4", "E5", "E6", "ensaio"):
        assert all(given(stage, c, "med-8", 8) is None for c in contracts.CANDIDATES)

    for stage, expected in (("E5", None), ("E7", 2)):
        FakeSherpa.created = []
        worker.execute(_job(tmp_path, "A", stage=stage))
        fake = FakeSherpa.created[0]
        assert fake.calls[0][2] == expected
        assert fake.clusters == [diarization.num_clusters_for(expected)]


def test_c_runs_without_soundfile(tmp_path: Path, fake_engines: Path) -> None:
    job = _job(tmp_path, "C")

    wrong = worker.execute({**job, "git_blob": "0" * 40})
    assert wrong["status"] == "falhou"
    assert sys.modules[engines.NEMOTRON_MODULE] is None  # nem chegou a ser importado

    answer = worker.execute(job)
    assert answer["status"] == "ok", answer["reason"]
    assert answer["provider"] == "cpu"
    assert not hasattr(sys.modules["soundfile"], "read")  # só o stub vazio


class OtherEngine:
    def prepare(self):
        sys.audit("socket.getaddrinfo", "exemplo.invalid", 443, 0, 0, 0)

    def load(self):
        pass

    def diarize(self, samples):
        return [(0.0, 1.0, 0)]

    def providers(self):
        return ("DmlExecutionProvider", "CPUExecutionProvider")


def test_worker_reports_cpu_network_and_windows(
    tmp_path: Path, fake_engines: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quiet = worker.execute(_job(tmp_path, "A"))
    assert quiet["provider"] == "cpu" and quiet["network_attempts"] == 0
    expected = sys.getwindowsversion().build if sys.platform == "win32" else 0
    assert quiet["windows_build"] == expected
    assert quiet["t_load_s"] >= 0 and quiet["t_proc_s"] >= 0

    monkeypatch.setattr(worker, "_factory", lambda _name: lambda _job: OtherEngine())
    noisy = worker.execute(_job(tmp_path, "A"))
    assert noisy["provider"] == "DmlExecutionProvider"
    assert noisy["network_attempts"] == 1


def test_windows_block_is_recognized(
    tmp_path: Path, fake_engines: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def blocked(code: int) -> OSError:
        error = OSError("bloqueado")
        error.winerror = code
        return error

    for code in (1260, 4551, 4556, 4557, 4558, 4559):
        assert worker.failure_kind(blocked(code)) == "windows_block"
    assert worker.failure_kind(blocked(5)) == "error"
    assert worker.failure_kind(MemoryError()) == "out_of_memory"
    if sys.platform == "win32":
        import ctypes

        error = ImportError(f"DLL load failed: {ctypes.FormatError(4551).strip()}")
        assert worker.failure_kind(error) == "windows_block"
    assert worker.failure_kind(ImportError("No module named 'x'")) == "error"

    def factory(_name):
        def build(_job):
            error = blocked(4551)
            error.args = (f"falhou em {tmp_path / 'onnxruntime.dll'}",)
            raise error

        return build

    monkeypatch.setattr(worker, "_factory", factory)
    answer = worker.execute(_job(tmp_path, "A"))
    assert answer["status"] == "falhou" and answer["failure_kind"] == "windows_block"
    assert answer["turns"] == [] and str(tmp_path) not in answer["reason"]


@pytest.mark.skipif(sys.platform != "win32", reason="GetProcessMemoryInfo é do Windows")
def test_worker_reports_its_own_peak_memory(
    tmp_path: Path, fake_engines: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    size = 300 * 1024 * 1024

    class Greedy(OtherEngine):
        def prepare(self):
            pass

        def load(self):
            self.block = bytearray(b"\1") * size

        def diarize(self, samples):
            del self.block
            return []

    monkeypatch.setattr(worker, "_factory", lambda _name: lambda _job: Greedy())
    memory = worker.execute(_job(tmp_path, "A"))["memory"]

    assert memory["after_model"] - memory["base_audio"] >= size * 0.9
    assert memory["peak_working_set"] >= memory["after_model"]
    assert memory["peak_pagefile"] >= size
