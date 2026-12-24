"""CA-DIAR-02: os dois casos feitos à mão da seção 4.6 do plano."""

import pytest
from scripts.diarization_eval.scoring.score import score_recording

FOUR_PLACES = 5e-5

CASE_1 = {
    "reference": [(0.0, 10.0, "V01"), (10.0, 20.0, "V02")],
    "hypothesis": [(0.0, 12.0, "s0"), (12.0, 20.0, "s1")],
    "duration": 20.0,
}
CASE_2 = {
    "reference": [(0.0, 10.0, "V01"), (8.0, 12.0, "V02")],
    "hypothesis": [(0.0, 10.0, "s0"), (10.0, 12.0, "s1"), (12.5, 13.5, "s2")],
    "duration": 14.0,
}


def approx(expected: dict[str, float]):
    return pytest.approx(expected, abs=FOUR_PLACES)


def test_hand_case_confusion():
    assert score_recording(**CASE_1) == approx(
        {
            "total_s": 19.0,
            "miss_s": 0.0,
            "false_alarm_s": 0.0,
            "confusion_s": 1.75,
            "der": 9.2105,
            "der_no_collar": 10.0,
            "der_skip_overlap": 9.2105,
            "jer": 16.9883,
        }
    )


def test_hand_case_overlap_miss_false_alarm():
    assert score_recording(**CASE_2) == approx(
        {
            "total_s": 12.0,
            "miss_s": 1.5,
            "false_alarm_s": 1.0,
            "confusion_s": 0.0,
            "der": 20.8333,
            "der_no_collar": 21.4286,
            # sem 8-10 s: 9 s de fala avaliada e só o 1 s de alarme falso
            "der_skip_overlap": 11.1111,
            "jer": 25.0,
        }
    )


def test_same_speaker_turns_that_touch_or_cross_are_merged():
    split = CASE_1 | {
        "reference": [
            (0.0, 5.0, "V01"),
            (5.0, 10.0, "V01"),
            (10.0, 16.0, "V02"),
            (14.0, 20.0, "V02"),
        ],
        "hypothesis": [(0.0, 7.0, "s0"), (6.0, 12.0, "s0"), (12.0, 20.0, "s1")],
    }

    assert score_recording(**split) == approx(score_recording(**CASE_1))
