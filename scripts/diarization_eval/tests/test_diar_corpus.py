"""Mixagem, gabarito do roteiro e recusa do protocolo, com vozes de brinquedo (CA-DIAR-01)."""

import hashlib
import subprocess
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from scripts.diarization_eval import corpus

RATE = 16_000
LENGTHS = {"um": 5.0, "dois": 4.0, "três": 2.0, "sim": 0.5}


def synthesize(voice: str, text: str) -> tuple[np.ndarray, str]:
    """Tom quadrado do tamanho pedido, com silêncio nas pontas para ser aparado."""
    amplitude = {"maria": 0.5, "daniel": 0.05}[voice]
    tone = amplitude * np.tile(np.array([1.0, -1.0], np.float32), round(LENGTHS[text] * RATE / 2))
    silence = np.zeros(RATE // 5, np.float32)
    return np.concatenate([silence, tone, silence]), f"sha-{voice}-{text}"


def script(seed: int = 7) -> dict:
    backchannel = {"slot": 1, "text": "sim", "at": 0.5}
    return {
        "id": "ensaio-2",
        "set": "ensaio",
        "seed": seed,
        "coordinator": 1,
        "turns": [
            {"slot": 1, "text": "um", "gap_ms": 500, "backchannels": []},
            {"slot": 2, "text": "dois", "gap_ms": -500, "backchannels": [backchannel]},
            {"slot": 1, "text": "três", "gap_ms": 300, "backchannels": []},
        ],
    }


def build(seed: int = 7, **changes) -> corpus.Recording:
    options = {
        "voices": ["maria", "daniel"],
        "voice_ids": {"maria": "V01", "daniel": "V02"},
        "synthesize": synthesize,
        "check": False,
    }
    return corpus.build_recording(script(seed), **(options | changes))


def test_hand_case_overlap_and_backchannel() -> None:
    recording = build()
    assert recording.rttm() == (
        "SPEAKER ensaio-2 1 0.500 5.000 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER ensaio-2 1 5.000 4.000 <NA> <NA> V02 <NA> <NA>\n"
        "SPEAKER ensaio-2 1 6.750 0.500 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER ensaio-2 1 9.300 2.000 <NA> <NA> V01 <NA> <NA>\n"
    )
    assert recording.duration == 11.8 and len(recording.pcm) == round(11.8 * RATE)
    assert recording.overlap == pytest.approx(1.0 / 10.5)
    assert recording.speech == {"V01": 7.5, "V02": 4.0}
    assert recording.max_voices == 2
    assert recording.turns == [
        {"voice": "V01", "start": 0.5, "end": 5.5},
        {"voice": "V02", "start": 5.0, "end": 9.0},
        {"voice": "V01", "start": 9.3, "end": 11.3},
    ]
    assert recording.utterances["V01"] == ["sha-maria-um", "sha-maria-sim", "sha-maria-três"]


def test_same_seed_same_wav_hash(tmp_path: Path) -> None:
    def digest(name: str, seed: int) -> str:
        path = tmp_path / name
        corpus.write_wav(path, build(seed).pcm)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    assert digest("a.wav", 7) == digest("b.wav", 7)
    assert digest("c.wav", 8) != digest("a.wav", 7)
    header = (tmp_path / "a.wav").read_bytes()[:44]
    assert int.from_bytes(header[22:24], "little") == 1
    assert int.from_bytes(header[24:28], "little") == RATE
    assert int.from_bytes(header[34:36], "little") == 16


def level(samples: np.ndarray) -> float:
    return 20 * np.log10(np.sqrt(np.mean((samples.astype(np.float64) / 32768) ** 2)))


def test_voice_levels_and_noise_floor() -> None:
    recording = build()

    def cut(start: float, end: float) -> np.ndarray:
        return recording.pcm[round(start * RATE) : round(end * RATE)]

    first, second = level(cut(1.0, 4.0)), level(cut(7.5, 8.5))
    # -26 dBFS com desvio fixo de até 3 dB, apesar das amplitudes dez vezes diferentes.
    assert -29.1 <= first <= -22.9 and -29.1 <= second <= -22.9
    assert first != pytest.approx(second, abs=0.01)
    noise = cut(0.0, 0.5)
    assert np.any(noise) and -62 <= level(noise) <= -50


def test_same_voice_cannot_overlap_itself() -> None:
    broken = script()
    broken["turns"][2]["gap_ms"] = -300
    broken["turns"][2]["slot"] = 2
    with pytest.raises(ValueError, match="mesma voz"):
        corpus.build_recording(
            broken,
            voices=["maria", "daniel"],
            voice_ids={"maria": "V01", "daniel": "V02"},
            synthesize=synthesize,
            check=False,
        )


def test_voice_count_must_match_the_script() -> None:
    with pytest.raises(ValueError, match="vozes"):
        build(voices=["maria"])


def test_build_refuses_a_recording_out_of_protocol() -> None:
    with pytest.raises(corpus.ProtocolError, match="turnos"):
        corpus.build_recording(
            script() | {"id": "med-2a", "set": "medicao"},
            voices=["maria", "daniel"],
            voice_ids={"maria": "V01", "daniel": "V02"},
            synthesize=synthesize,
        )


def test_rehearsal_only_warns() -> None:
    recording = build(check=True)
    assert any("turnos" in warning for warning in recording.warnings)
    assert np.array_equal(recording.pcm, build(check=False).pcm)
    assert build(check=False).warnings == []


def test_pitch_variants_take_the_next_slots() -> None:
    shifted = []

    def pitch(samples: np.ndarray) -> np.ndarray:
        shifted.append(len(samples))
        return samples[::-1]

    third = script()
    third["turns"].append({"slot": 3, "text": "um", "gap_ms": 300, "backchannels": []})
    recording = corpus.build_recording(
        third,
        voices=["maria", "daniel"],
        voice_ids={"maria": "V01", "daniel": "V02"},
        synthesize=synthesize,
        variants=[1],
        pitch=pitch,
        check=False,
    )
    assert [turn["voice"] for turn in recording.turns] == ["V01", "V02", "V01", "V01T"]
    assert len(shifted) == 1  # só a fala da variação passa pelo filtro
    assert recording.speech["V01T"] == 5.0
    assert recording.utterances["V01T"] == ["sha-maria-um"]  # hash da fala de origem
    assert "V01T" in recording.rttm()


def fake_ffmpeg(monkeypatch: pytest.MonkeyPatch, returncode: int = 0) -> dict:
    seen: dict = {}
    module = types.ModuleType("imageio_ffmpeg")
    module.get_ffmpeg_exe = lambda: "ffmpeg-do-pacote"
    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", module)

    def run(args, **kwargs):
        seen.update(kwargs, args=args)
        return subprocess.CompletedProcess(args, returncode, kwargs["input"], b"")

    monkeypatch.setattr(corpus.subprocess, "run", run)
    return seen


def test_pitch_filter_is_the_one_in_the_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = fake_ffmpeg(monkeypatch)
    samples = np.array([0.5, -0.5, 0.25], np.float32)
    assert np.array_equal(corpus.shift_pitch(samples), samples)  # o falso devolve a entrada
    args = seen["args"]
    assert args[0] == "ffmpeg-do-pacote"
    assert args[args.index("-af") + 1] == "asetrate=16000*0.76,aresample=16000,atempo=1.315"
    assert seen["shell"] is False and seen["input"] == samples.astype("<f4").tobytes()

    fake_ffmpeg(monkeypatch, returncode=1)
    with pytest.raises(RuntimeError, match="código 1"):
        corpus.shift_pitch(samples)


S = RATE  # um "segundo" em amostras, para os limites exatos


def problems(
    segments: list[tuple[str, int, int]],
    *,
    recording: str = "med-2a",
    duration: int = 360 * S,
    turns: dict[str, int] | None = None,
) -> str:
    counts = {voice: 3 for voice, _, _ in segments} if turns is None else turns
    return "; ".join(corpus.protocol_problems(recording, duration, segments, counts, "A"))


def two_voices(first: int = 35 * S, overlap: int = 8 * S) -> list[tuple[str, int, int]]:
    """União de 100 s: A fala no começo e B entra `overlap` antes de A terminar."""
    return [("A", 0, first), ("B", first - overlap, 100 * S)]


def test_accepts_a_recording_inside_the_protocol() -> None:
    assert problems(two_voices()) == ""


@pytest.mark.parametrize(
    ("recording", "lowest", "highest"),
    [
        ("med-2a", 330, 390),
        ("med-6b", 330, 390),
        ("estresse-10", 330, 390),
        ("cal-4", 220, 260),
        ("ram-60", 3600, 3900),
        ("ram-120", 7200, 7800),
    ],
)
def test_duration_limits(recording: str, lowest: int, highest: int) -> None:
    for edge, outward in ((lowest * S, -1), (highest * S, 1)):
        assert problems(two_voices(), recording=recording, duration=edge) == ""
        assert problems(two_voices(), recording=recording, duration=edge - outward) == ""
        assert "duração" in problems(two_voices(), recording=recording, duration=edge + outward)


def test_rehearsal_duration_has_no_stated_tolerance() -> None:
    assert problems(two_voices(), recording="ensaio-2", duration=S) == ""


def test_overlap_limits() -> None:
    for edge, outward in ((6 * S, -1), (10 * S, 1)):
        assert problems(two_voices(overlap=edge)) == ""
        assert problems(two_voices(overlap=edge - outward)) == ""
        assert "sobreposição" in problems(two_voices(overlap=edge + outward))


def test_coordinator_share_limits() -> None:
    # A fala total é 108 s: 25% são 27 s e 35% são 37,8 s.
    for edge, outward in ((27 * S, -1), (37 * S + 4 * S // 5, 1)):
        assert problems(two_voices(first=edge)) == ""
        assert problems(two_voices(first=edge - outward)) == ""
        assert "coordenação" in problems(two_voices(first=edge + outward))


def three_voices(third: int) -> list[tuple[str, int, int]]:
    return [("A", 0, 30 * S), ("B", 22 * S, 100 * S - third), ("C", 100 * S - third, 100 * S)]


def test_other_voices_need_six_percent_and_three_turns() -> None:
    six_percent = 103_680  # 6% de 108 s
    assert problems(three_voices(six_percent)) == ""
    assert problems(three_voices(six_percent + 1)) == ""
    assert "C com" in problems(three_voices(six_percent - 1))
    assert problems(two_voices(), turns={"A": 1, "B": 3}) == ""
    assert "B com 2 turnos" in problems(two_voices(), turns={"A": 9, "B": 2})
    assert "C com" in problems(two_voices(), turns={"A": 3, "B": 3, "C": 3})


def test_no_more_than_two_voices_at_once() -> None:
    segments = three_voices(10 * S)
    assert problems(segments) == ""
    segments.append(("C", 25 * S, 26 * S))
    assert "3 vozes" in problems(segments)
