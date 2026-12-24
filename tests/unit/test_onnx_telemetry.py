"""Telemetria do ONNX Runtime desligada nos dois motores de fala (issue #157, `Docs/PRIVACY.md`).

Cada caso roda num interpretador novo, sem a variável no ambiente e com um `onnxruntime` falso que
anota a ordem: carga do módulo (com o valor da variável naquele instante), desativação e sessões.
O código do app, o VAD do `faster-whisper` e o carregamento do Cohere são os reais.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_FAKE_ORT = """
import importlib.abc, importlib.machinery, json, os, sys
from types import SimpleNamespace

events = []


class FakeOrt(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        return importlib.machinery.ModuleSpec(name, self) if name == "onnxruntime" else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        events.append(["carga", os.environ.get("ORT_DISABLE_TELEMETRY")])
        module.disable_telemetry_events = lambda: events.append(["desativa"])
        module.InferenceSession = lambda *a, **k: events.append(["sessao"]) or SimpleNamespace()
        module.SessionOptions = SimpleNamespace
        module.GraphOptimizationLevel = SimpleNamespace(ORT_ENABLE_ALL=99)


sys.meta_path.insert(0, FakeOrt())
"""

_FASTER_WHISPER = """
import numpy as np
from cras_atas.services import asr

asr.install_faster_whisper_audio_adapter()
import faster_whisper
from faster_whisper.vad import get_vad_model


class FakeWhisperModel:
    def __init__(self, *args, **kwargs):
        pass

    def transcribe(self, audio, **kwargs):
        assert kwargs["vad_filter"] is True
        get_vad_model()  # VAD real da biblioteca: importa o ORT e abre a sessao
        return iter([]), None


faster_whisper.WhisperModel = FakeWhisperModel
asr.FasterWhisperASR("tiny").transcribe(np.zeros(1600, dtype=np.float32))
print(json.dumps(events))
"""

_COHERE = """
from pathlib import Path
from cras_atas.services.asr_cohere import CohereTranscribeASR
from tests.unit.test_cohere_asr import _write_fake_bundle

models = Path(sys.argv[1])
_write_fake_bundle(models)
CohereTranscribeASR(models, auto_download=False)._load_runtime()
print(json.dumps(events))
"""

_APP_IMPORT = """
import cras_atas.services.worker

loaded = sorted(name for name in ("onnxruntime", "sherpa_onnx") if name in sys.modules)
print(json.dumps([os.environ.get("ORT_DISABLE_TELEMETRY"), loaded]))
"""


def _run(script: str, *args: str) -> list[object]:
    env = {k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    env["PYTHONPATH"] = os.pathsep.join([str(ROOT / "backend"), str(ROOT)])
    done = subprocess.run(  # noqa: S603 - interpretador atual e scripts deste arquivo
        [sys.executable, "-c", _FAKE_ORT + script, *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.splitlines()[-1])


def test_default_engine_disables_telemetry_before_loading_and_before_the_vad_session() -> None:
    assert _run(_FASTER_WHISPER) == [["carga", "1"], ["desativa"], ["sessao"]]


def test_cohere_engine_disables_telemetry_before_loading_and_before_its_sessions(
    tmp_path: Path,
) -> None:
    assert _run(_COHERE, str(tmp_path)) == [["carga", "1"], ["desativa"], *[["sessao"]] * 4]


def test_variable_is_set_on_app_import_before_any_speech_runtime_loads() -> None:
    # Cobre a diarizacao: o `sherpa-onnx` so carrega depois, dentro do worker.
    assert _run(_APP_IMPORT) == ["1", []]
