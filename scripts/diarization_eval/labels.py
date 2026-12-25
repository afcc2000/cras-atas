"""Falante bruto de cada palavra, com as mesmas funções do alinhamento do app (plano §4.7)."""

from collections.abc import Sequence

from cras_atas.schemas import RawDiarizationTurn
from cras_atas.services.alignment import (
    DEFAULT_MERGE_GAP_SEC,
    _merge_turns,
    speaker_for_interval,
)


def word_labels(
    words: Sequence[tuple[float, float]], turns: Sequence[tuple[float, float, int]]
) -> list[int | None]:
    """Um falante por palavra, na ordem de `words` (início, fim).

    `turns` é a saída bruta da diarização (início, fim, falante). Se não sobrar nenhum turno
    depois de juntar, o rótulo de toda palavra é nulo. O app devolve 0 nesse caso, o que daria
    acerto a uma execução que não achou ninguém.
    """
    merged = _merge_turns(
        [RawDiarizationTurn(start=start, end=end, speaker=who) for start, end, who in turns],
        DEFAULT_MERGE_GAP_SEC,
    )
    if not merged:
        return [None] * len(words)
    return [speaker_for_interval(start, end, merged) for start, end in words]
