"""Roteiros fictícios no formato e nas faixas da D4.

Os tempos são ESTIMATIVA por palavra (`corpus.estimated_seconds`): passar aqui não quer dizer
que a gravação com vozes de verdade cumpre o protocolo. Quem decide é o comando `corpus`.
"""

import json
from collections import Counter
from functools import cache
from pathlib import Path

import numpy as np
import pytest
from scripts.diarization_eval import corpus

FOLDER = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "diarization_eval"
VOICES = {
    "cal-2": 2,
    "cal-3": 3,
    "cal-4": 4,
    "cal-6": 6,
    "med-2a": 2,
    "med-2b": 2,
    "med-3a": 3,
    "med-3b": 3,
    "med-4a": 4,
    "med-4b": 4,
    "med-5": 5,
    "med-6": 6,
    "med-6b": 6,
    "med-8": 8,
    "ram-60": 8,
    "ensaio-2": 2,
}
OPTIONAL = {"estresse-10": 10, "ram-120": 8}
SETS = {
    "cal": "calibracao",
    "med": "medicao",
    "ram": "ram",
    "ensaio": "ensaio",
    "estresse": "estresse",
}
PRESENT = sorted(path.stem for path in (FOLDER / "roteiros").glob("*.json"))


@cache
def load(name: str) -> dict:
    return json.loads((FOLDER / "roteiros" / f"{name}.json").read_text(encoding="utf-8"))


def test_every_required_recording_has_a_script() -> None:
    assert set(VOICES) <= set(PRESENT) <= set(VOICES) | set(OPTIONAL)


@pytest.mark.parametrize("name", PRESENT)
def test_script_format(name: str) -> None:
    script = load(name)
    voices = (VOICES | OPTIONAL)[name]
    assert set(script) == {"id", "set", "seed", "coordinator", "turns"}
    assert (script["id"], script["set"]) == (name, SETS[name.split("-")[0]])
    assert isinstance(script["seed"], int) and 1 <= script["coordinator"] <= voices
    assert {turn["slot"] for turn in script["turns"]} == set(range(1, voices + 1))
    previous = None
    for turn in script["turns"]:
        assert set(turn) == {"slot", "text", "gap_ms", "backchannels"}
        assert 200 <= turn["gap_ms"] <= 1000 or -1200 <= turn["gap_ms"] <= -300
        if turn["gap_ms"] < 0:
            assert turn["slot"] != previous
        assert 1.5 <= corpus.estimated_seconds(turn["text"]) <= 15
        assert not any(char.isdigit() for char in turn["text"])
        for reply in turn["backchannels"]:
            assert set(reply) == {"slot", "text", "at"}
            assert reply["slot"] != turn["slot"] and 1 <= reply["slot"] <= voices
            assert 0 <= reply["at"] <= 1
            assert 0.3 <= corpus.estimated_seconds(reply["text"]) <= 0.8
        previous = turn["slot"]


def toy(voice: str, text: str) -> tuple[np.ndarray, str]:
    samples = round(corpus.estimated_seconds(text) * corpus.SAMPLE_RATE)
    return np.full(samples, 0.25, np.float32), ""


@pytest.mark.parametrize("name", PRESENT)
def test_scripts_follow_the_protocol(name: str) -> None:
    voices = [f"voz-{number}" for number in range(1, (VOICES | OPTIONAL)[name] + 1)]
    ids = {voice: f"V{number:02d}" for number, voice in enumerate(voices, 1)}
    # `check=True` recusa a gravação fora do protocolo, aqui com os tempos estimados.
    recording = corpus.build_recording(
        load(name), voices=voices, voice_ids=ids, synthesize=toy, check=True
    )
    assert recording.warnings == []  # o ensaio só avisa; aqui nem aviso pode ter
    if name == "ensaio-2":
        assert recording.duration == pytest.approx(45, rel=0.1)


def repeated_lines(name: str) -> int:
    """Turnos inteiros que a mesma voz já tinha dito na gravação."""
    lines = Counter((turn["slot"], turn["text"]) for turn in load(name)["turns"])
    return sum(count - 1 for count in lines.values())


def test_only_long_recordings_repeat_lines() -> None:
    short = [name for name in PRESENT if not name.startswith("ram")]
    assert {name: repeated_lines(name) for name in short if repeated_lines(name)} == {}
    assert all(repeated_lines(name) for name in PRESENT if name.startswith("ram"))


def texts(prefix: str) -> set[str]:
    found = set()
    for name in PRESENT:
        if name.startswith(prefix):
            for turn in load(name)["turns"]:
                found.add(turn["text"])
                found.update(reply["text"] for reply in turn["backchannels"])
    return found


def test_calibration_and_measurement_texts_differ() -> None:
    assert texts("cal")
    assert not texts("cal") & texts("med")


def test_long_recording_reuses_utterances() -> None:
    turns = load("ram-60")["turns"]
    assert len({(turn["slot"], turn["text"]) for turn in turns}) <= 8 * 16 < len(turns)
