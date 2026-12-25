"""Falante bruto por palavra igual ao que o alinhamento do app usa (plano §4.7)."""

import random

import pytest
from scripts.diarization_eval import labels

from cras_atas.schemas import RawASRSegment, RawDiarizationTurn, WordTimestamp
from cras_atas.services import alignment


def random_case(seed: int) -> tuple[list[RawASRSegment], list[tuple[float, float, int]]]:
    rng = random.Random(seed)  # noqa: S311  (caso de teste repetível, não é segredo)
    segments, clock, number = [], 0.0, 0
    for _ in range(rng.randint(1, 8)):
        words = []
        for _ in range(rng.randint(1, 40)):
            start = clock + rng.choice([0.0, 0.1, 0.3, 1.2, 2.0])
            clock = start + rng.choice([0.1, 0.4, 0.8])
            words.append(WordTimestamp(word=f" p{number}", start=start, end=clock))
            number += 1
        segments.append(
            RawASRSegment(start=words[0].start, end=words[-1].end, text="", words=words)
        )
    turns = []
    for _ in range(rng.randint(1, 30)):
        start = round(rng.uniform(0, clock), 1)
        turns.append((start, start + rng.choice([0.2, 1.0, 3.0, 8.0]), rng.randrange(4)))
    return segments, turns


@pytest.mark.parametrize("seed", range(200))
def test_labels_match_the_app_alignment(seed: int) -> None:
    asr, turns = random_case(seed)
    words = [word for segment in asr for word in segment.words]
    raw = labels.word_labels([(word.start, word.end) for word in words], turns)

    app_turns = [RawDiarizationTurn(start=s, end=e, speaker=k) for s, e, k in turns]
    _, segments = alignment.align_transcript_and_diarization(asr, app_turns)

    keys: dict[int, str] = {}
    seen: list[int] = []
    for segment in segments:
        inside = [int(token[1:]) for token in segment.text.split()]
        label = {raw[index] for index in inside}
        assert len(label) == 1, "um trecho do app juntou palavras de rótulos diferentes"
        key = keys.setdefault(label.pop(), alignment.speaker_key_for(len(keys) + 1))
        assert segment.speaker_key == key
        assert segment.start_sec == round(words[inside[0]].start, 3)
        assert segment.end_sec == round(words[inside[-1]].end, 3)
        seen.extend(inside)
    assert seen == list(range(len(words)))


def test_turns_are_merged_before_choosing() -> None:
    # Sem juntar as duas partes de 0 ganharia o falante 1 (1,5 s contra 1,0 s de cada parte).
    turns = [(0.0, 1.0, 0), (1.2, 2.2, 0), (2.5, 4.0, 1)]
    assert labels.word_labels([(0.0, 4.0)], turns) == [0]


def test_merge_gap_is_the_app_default() -> None:
    assert alignment.DEFAULT_MERGE_GAP_SEC == 1.2


def test_keeps_the_order_of_the_words() -> None:
    turns = [(0.0, 1.0, 3), (5.0, 6.0, 7)]
    assert labels.word_labels([(5.1, 5.5), (0.1, 0.5), (3.9, 4.0)], turns) == [7, 3, 7]


@pytest.mark.parametrize(
    "turns",
    [[], [(1.0, 1.0, 1), (3.0, 2.0, 2)]],
    ids=["sem turno", "nenhum turno sobra depois de juntar"],
)
def test_no_turns_gives_null_labels(turns: list[tuple[float, float, int]]) -> None:
    assert labels.word_labels([(0.0, 1.0), (2.0, 2.5)], turns) == [None, None]
    assert labels.word_labels([], turns) == []


def test_labels_use_the_recorded_turns() -> None:
    """O rótulo publicado sai dos `turns` gravados (4 casas), e não da saída antes de arredondar."""
    from scripts.diarization_eval import publish
    from test_diar_publish import make_result

    result = make_result(turns=[[0.0, 1.00004, "0"], [1.0, 2.0, "1"]])
    words = [(0.2, 0.6), (1.4, 1.9)]

    assert result.turns == [[0.0, 1.0, "0"], [1.0, 2.0, "1"]]
    recorded = [(start, end, int(who)) for start, end, who in result.turns]
    assert publish._label(result, words) == labels.word_labels(words, recorded) == [0, 1]
