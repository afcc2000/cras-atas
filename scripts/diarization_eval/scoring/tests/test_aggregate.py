"""RF-06: médias por faixa, macro das 4 faixas e micro (spec D6), conferidas à mão."""

import pytest
from scripts.diarization_eval.scoring.aggregate import band_means, macro_mean, micro_der

# (vozes reais, DER) das 9 gravações de medição e do estresse, que fica fora
RECORDINGS = [
    (2, 4.0),
    (2, 6.0),
    (3, 8.0),
    (3, 10.0),
    (4, 12.0),
    (4, 14.0),
    (5, 15.0),
    (6, 18.0),
    (8, 24.0),
    (10, 90.0),
]


def test_macro_and_bands():
    bands = band_means(RECORDINGS)

    assert bands == pytest.approx({"2": 5.0, "3": 9.0, "4": 13.0, "5-8": 19.0})
    # média das 4 faixas, e não das 9 gravações (que daria 12,33)
    assert macro_mean(bands) == pytest.approx(11.5)


def test_macro_refuses_a_missing_band():
    with pytest.raises(ValueError, match="5-8"):
        macro_mean(band_means(RECORDINGS[:6]))


def test_fewer_than_two_speakers_is_refused():
    with pytest.raises(ValueError, match="1 voz"):
        band_means([(1, 5.0)])


def test_micro_is_weighted_by_speech_time():
    short = {"miss_s": 1.0, "false_alarm_s": 0.5, "confusion_s": 0.5, "total_s": 10.0}
    long = {"miss_s": 1.0, "false_alarm_s": 1.0, "confusion_s": 2.0, "total_s": 90.0}

    assert micro_der([short, long]) == pytest.approx(6.0)
