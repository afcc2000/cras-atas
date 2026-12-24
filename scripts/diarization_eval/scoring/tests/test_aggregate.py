"""RF-06: acertos, número de falantes, médias por faixa, macro e micro (spec D6), à mão."""

import pytest
from scripts.diarization_eval.scoring.aggregate import (
    band_means,
    macro_mean,
    micro_der,
    speaker_count_error,
)
from scripts.diarization_eval.scoring.score import (
    AmbiguousScore,
    optimal_mapping,
    score_recording,
    speaker_counts,
    turn_accuracy,
    word_accuracy,
)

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


# cada trecho é uma fala do roteiro; V02 e V01 falam juntos de 13 a 14 s
REFERENCE = [
    (0.0, 4.0, "V01"),
    (4.0, 8.0, "V02"),
    (8.0, 12.0, "V01"),
    (12.5, 14.0, "V02"),
    (13.0, 15.0, "V01"),
]
HYPOTHESIS = [(0.0, 4.0, 0), (4.0, 11.0, 1), (11.0, 12.0, 0), (13.5, 15.0, 2)]
DURATION = 16.0
# (palavra, rótulo da diarização)
WORDS = [
    ((1.0, 1.5), 0),  # certa
    ((5.0, 5.5), 1),  # certa
    ((9.0, 9.5), 1),  # errada: rótulo da V02 numa fala da V01
    ((11.2, 11.6), 0),  # certa
    ((3.7, 4.1), 0),  # certa: 0,3 s na V01 contra 0,1 s na V02
    ((12.1, 12.3), 0),  # fora: sem fala no gabarito
    ((13.2, 13.6), 0),  # fora: toda em sobreposição
    ((12.8, 13.2), 0),  # fora: metade em sobreposição
    ((12.7, 13.1), 2),  # errada: V02, com rótulo sem par no mapeamento
    ((6.0, 6.4), None),  # errada: rótulo nulo
]


def test_word_and_turn_accuracy_known_case():
    mapping = optimal_mapping(REFERENCE, HYPOTHESIS, DURATION)
    assert mapping == {0: "V01", 1: "V02"}

    words, labels = zip(*WORDS, strict=True)
    assert word_accuracy(REFERENCE, words, labels, mapping) == pytest.approx(
        {"word_accuracy": 100 * 4 / 7, "words_scored": 7, "words_excluded": 3}
    )
    # certas as 2 primeiras falas; na 3ª domina o rótulo da V02; nas 2 últimas, o sem par
    assert turn_accuracy(REFERENCE, HYPOTHESIS, mapping) == pytest.approx(40.0)


def test_speaker_count_error():
    labels = [label for _, label in WORDS]
    assert speaker_counts(REFERENCE, HYPOTHESIS, labels) == {
        "speakers_true": 2,
        "speakers_found": 3,
        "speakers_with_words": 3,
    }
    # o rótulo 2 foi detectado, mas não recebe palavra; o nulo não conta
    assert speaker_counts(REFERENCE, HYPOTHESIS, [0, 1, None]) == {
        "speakers_true": 2,
        "speakers_found": 3,
        "speakers_with_words": 2,
    }

    # (reais, detectados): o erro é absoluto, para mais ou para menos
    counts = [(2, 3), (3, 2), (4, 4), (6, 3)]
    errors = [(true, speaker_count_error(true, found)) for true, found in counts]
    bands = band_means(errors)
    assert bands == pytest.approx({"2": 1.0, "3": 1.0, "4": 0.0, "5-8": 3.0})
    assert macro_mean(bands) == pytest.approx(1.25)


@pytest.mark.parametrize("hypothesis", [[], [(1.0, 1.0, 0), (3.0, 2.0, 1)]])
def test_empty_run_scores_no_word(hypothesis):
    mapping = optimal_mapping(REFERENCE, hypothesis, DURATION)
    assert mapping == {}

    words = [word for word, _ in WORDS]
    labels = [None] * len(words)
    assert word_accuracy(REFERENCE, words, labels, mapping) == pytest.approx(
        {"word_accuracy": 0.0, "words_scored": 7, "words_excluded": 3}
    )
    assert turn_accuracy(REFERENCE, hypothesis, mapping) == 0.0
    assert speaker_counts(REFERENCE, hypothesis, labels) == {
        "speakers_true": 2,
        "speakers_found": 0,
        "speakers_with_words": 0,
    }
    scores = score_recording(REFERENCE, hypothesis, DURATION)
    assert scores["der"] == pytest.approx(100.0)
    assert scores["miss_s"] == pytest.approx(scores["total_s"])
    assert scores["false_alarm_s"] == scores["confusion_s"] == 0.0


def test_nothing_to_score_is_refused():
    with pytest.raises(ValueError, match="nenhuma palavra"):
        word_accuracy(REFERENCE, [(12.1, 12.3)], [0], {0: "V01"})
    with pytest.raises(ValueError, match="sem falas"):
        turn_accuracy([], HYPOTHESIS, {})


def test_tie_between_reference_voices_stops_only_if_it_changes_the_result():
    split_word = [(3.75, 4.25)]  # metade na V01 e metade na V02, sem sobreposição
    with pytest.raises(AmbiguousScore, match=r"3\.75"):
        word_accuracy(REFERENCE, split_word, [0], {0: "V01", 1: "V02"})

    result = word_accuracy(REFERENCE, split_word, [None], {0: "V01", 1: "V02"})
    assert result["word_accuracy"] == 0.0


def test_tie_between_labels_in_a_turn_stops_only_if_it_changes_the_result():
    reference = [(0.0, 4.0, "V01")]
    both = [(0.0, 4.0, 0), (0.0, 4.0, 1)]
    with pytest.raises(AmbiguousScore, match=r"0\.0"):
        turn_accuracy(reference, both, {0: "V01", 1: "V02"})

    assert turn_accuracy(reference, both, {0: "V02"}) == 0.0
