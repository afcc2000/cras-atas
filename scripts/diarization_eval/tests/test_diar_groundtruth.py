"""Gabarito por energia e RTTM, com falas de brinquedo feitas à mão (CA-DIAR-01)."""

import numpy as np
import pytest
from scripts.diarization_eval import groundtruth

RATE = 16_000


def clip(*parts: tuple[float, float]) -> np.ndarray:
    """Trechos `(segundos, amplitude)` em sequência; amplitude zero é silêncio."""
    return np.concatenate(
        [np.full(round(seconds * RATE), level, dtype=np.float32) for seconds, level in parts]
    )


def seconds(segments: list[tuple[int, int]]) -> list[tuple[float, float]]:
    return [(start / RATE, end / RATE) for start, end in segments]


def test_rttm_matches_known_speech() -> None:
    samples = clip(
        (0.2, 0), (1.0, 0.5), (0.3, 0), (0.5, 0.5), (0.6, 0), (0.7, 0.5), (0.4, 0)
    )
    trimmed, segments = groundtruth.trim(samples)
    # As pontas saem, a pausa de 0,3 s fica dentro da fala e a de 0,6 s vira corte.
    assert len(trimmed) == round(3.1 * RATE)
    assert seconds(segments) == [(0.0, 1.8), (2.4, 3.1)]
    text = groundtruth.rttm("med-2a", [("V02", 2.4 * RATE, 3.1 * RATE), ("V01", 0, 1.8 * RATE)])
    assert text == (
        "SPEAKER med-2a 1 0.000 1.800 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER med-2a 1 2.400 0.700 <NA> <NA> V02 <NA> <NA>\n"
    )


def test_pause_of_half_a_second_is_a_cut() -> None:
    assert len(groundtruth.trim(clip((1, 0.5), (0.5, 0), (1, 0.5)))[1]) == 2
    assert len(groundtruth.trim(clip((1, 0.5), (0.49, 0), (1, 0.5)))[1]) == 1


def test_threshold_is_35_db_below_the_peak() -> None:
    def quiet(decibels: float) -> np.ndarray:
        return clip((1, 0.5), (1, 0.5 * 10 ** (decibels / 20)))

    assert len(groundtruth.trim(quiet(-34))[0]) == 2 * RATE
    assert len(groundtruth.trim(quiet(-36))[0]) == RATE
    with pytest.raises(ValueError, match="sem fala"):
        groundtruth.trim(clip((1, 0)))


def test_speech_stats_by_hand() -> None:
    stats = groundtruth.speech_stats(
        [("V01", 0, 100), ("V02", 80, 200), ("V01", 150, 170), ("V02", 300, 350)]
    )
    assert stats.speech == {"V01": 120, "V02": 170}
    assert (stats.union, stats.overlap, stats.max_voices) == (250, 40, 2)
    assert groundtruth.speech_stats([("a", 0, 10), ("b", 0, 10), ("c", 5, 6)]).max_voices == 3
    # Fala que encosta em outra não é sobreposição.
    assert groundtruth.speech_stats([("a", 0, 10), ("b", 10, 20)]).overlap == 0
