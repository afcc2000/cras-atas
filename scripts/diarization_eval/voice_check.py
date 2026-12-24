"""Checagem de vozes distintas: AUC por par, entrada gulosa e `R/vozes.json` (plano 4.5 e 4.10).

Só as contas. O embedding, o WER e o F0 saem do áudio e entram na integração.
"""

from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from itertools import combinations

import numpy as np

MIN_AUC = 0.95
MAX_WER = 20.0  # %


def pair_auc(same: Sequence[float], between: Sequence[float]) -> float:
    """Chance de uma similaridade "mesma voz" passar uma "entre as duas"; empate vale meio."""
    if not len(same) or not len(between):
        raise ValueError("AUC sem similaridades")
    ordered = sorted(between)
    halves = sum(bisect_left(ordered, value) + bisect_right(ordered, value) for value in same)
    return halves / (2 * len(same) * len(ordered))


def auc_from_embeddings(first: Sequence, second: Sequence) -> float:
    """AUC do par a partir dos embeddings das falas de cada voz, por similaridade de cosseno."""
    if len(first) < 2 or len(second) < 2:
        raise ValueError("cada voz precisa de pelo menos duas falas")
    a, b = _unit(first), _unit(second)
    same = [float(x @ y) for group in (a, b) for x, y in combinations(group, 2)]
    between = [float(x @ y) for x in a for y in b]
    return pair_auc(same, between)


def _unit(vectors: Sequence) -> np.ndarray:
    matrix = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.all(norms > 0):
        raise ValueError("embedding nulo")
    return matrix / norms


def greedy_entry(
    order: Sequence[str],
    auc: Mapping[frozenset[str], float],
    wer: Mapping[str, float] | None = None,
) -> list[str]:
    """Vozes aceitas, na ordem da lista: cada uma distinta de todas as já aceitas.

    Com `wer` (em %), a voz acima de 20% sai antes: não ocupa lugar nem barra outra.
    """
    if wer is not None:
        _require("WER", wer, order)
        order = [voice for voice in order if wer[voice] <= MAX_WER]
    accepted: list[str] = []
    for voice in order:
        if all(auc[frozenset((voice, other))] >= MIN_AUC for other in accepted):
            accepted.append(voice)
    return accepted


def voices_file(
    order: Sequence[str],
    auc: Mapping[frozenset[str], float],
    wer: Mapping[str, float],
    f0: Mapping[str, float],
) -> dict:
    """Conteúdo de `R/vozes.json`. Os SHA-256 das entradas entram com os contratos da S1.

    `order` são os ids de `F/vozes.json`; `wer` em % e `f0` em Hz (mediana), um por voz.
    """
    _require("WER", wer, order)
    _require("F0", f0, order)
    accepted = greedy_entry(order, auc, wer)
    speaker_ids = {voice: f"V{index:02d}" for index, voice in enumerate(accepted, 1)}
    voices = []
    for voice in order:
        reason = None
        if voice not in speaker_ids:
            reason = "wer" if wer[voice] > MAX_WER else "auc"
        voices.append(
            {
                "id": voice,
                "speaker_id": speaker_ids.get(voice),
                "wer": float(wer[voice]),
                "f0_hz": float(f0[voice]),
                "accepted": voice in speaker_ids,
                "reason": reason,
            }
        )
    pairs = [
        {"a": first, "b": second, "auc": float(auc[frozenset((first, second))])}
        for first, second in combinations(order, 2)
    ]
    return {"schema": 1, "voices": voices, "pairs": pairs}


def _require(label: str, values: Mapping[str, float], order: Sequence[str]) -> None:
    missing = [voice for voice in order if voice not in values]
    if missing:
        raise ValueError(f"sem {label} para: {', '.join(missing)}")
