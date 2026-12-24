"""AUC entre vozes, entrada gulosa e faixa reduzida (CA-DIAR-06), com números feitos à mão."""

import pytest
from scripts.diarization_eval import voice_check, voices


def test_auc_known_values() -> None:
    # 2 x 2 pares: três vitórias e um empate, que vale meio.
    assert voice_check.pair_auc([0.9, 0.8], [0.1, 0.8]) == 0.875
    assert voice_check.pair_auc([0.9, 0.7], [0.1, 0.2]) == 1.0
    assert voice_check.pair_auc([0.1], [0.9, 0.7]) == 0.0
    assert voice_check.pair_auc([0.5, 0.5], [0.5, 0.5, 0.5]) == 0.5
    with pytest.raises(ValueError):
        voice_check.pair_auc([], [0.1])


def test_auc_from_embeddings_uses_both_voices() -> None:
    # Voz a: dois vetores iguais; voz b: dois ortogonais entre si.
    # Mesma voz: a-a = 1, b-b = 0. Entre as duas: 1, 0, 1, 0.
    a = [[1.0, 0.0], [2.0, 0.0]]
    b = [[1.0, 0.0], [0.0, 1.0]]
    assert voice_check.auc_from_embeddings(a, b) == 0.5
    assert voice_check.auc_from_embeddings([[1, 0], [1, 0]], [[0, 1], [0, 1]]) == 1.0
    with pytest.raises(ValueError):
        voice_check.auc_from_embeddings([[1.0, 0.0]], b)


def matrix(order: list[str], low: dict[tuple[str, str], float] | None = None) -> dict:
    values = {
        frozenset((first, second)): 1.0
        for index, first in enumerate(order)
        for second in order[index + 1 :]
    }
    for pair, value in (low or {}).items():
        values[frozenset(pair)] = value
    return values


def test_greedy_order_and_threshold() -> None:
    order = ["a", "b", "c"]
    at_limit = voice_check.pair_auc([1.0] * 19 + [0.0], [0.5])
    below = voice_check.pair_auc([1.0] * 949 + [0.0] * 51, [0.5])
    assert (at_limit, below) == (0.95, 0.949)
    assert voice_check.greedy_entry(order, matrix(order, {("a", "b"): at_limit})) == order
    assert voice_check.greedy_entry(order, matrix(order, {("a", "b"): below})) == ["a", "c"]
    # A ordem da lista decide quem fica quando duas vozes se confundem.
    low = matrix(order, {("a", "b"): 0.5})
    assert voice_check.greedy_entry(["b", "a", "c"], low) == ["b", "c"]
    # Precisa ser distinta de todas as já aceitas, não só da anterior.
    assert voice_check.greedy_entry(order, matrix(order, {("a", "c"): 0.5})) == ["a", "b"]


def test_wer_limit() -> None:
    order = ["a", "b", "c"]
    wer = {"a": 0.20, "b": 0.2001, "c": 0.0}
    assert voice_check.greedy_entry(order, matrix(order), wer) == ["a", "c"]
    with pytest.raises(ValueError, match="WER"):
        voice_check.greedy_entry(order, matrix(order), {"a": 0.0})


def test_stops_when_wer_order_changes_the_result() -> None:
    # "a" reprova no WER e se confunde com "b": filtrar o WER antes aceita "b"; depois, não.
    order = ["a", "b"]
    auc = matrix(order, {("a", "b"): 0.5})
    with pytest.raises(voice_check.AmbiguousVoiceCheck, match="WER"):
        voice_check.greedy_entry(order, auc, {"a": 0.5, "b": 0.0})


def accepted(count: int) -> list[str]:
    return [f"voz-{number}" for number in range(1, count + 1)]


def test_reduced_band_is_declared() -> None:
    for count in (6, 7):
        plan = voices.allocation(accepted(count))
        assert plan["band"] == "5-6"
        assert plan["recordings"]["med-6b"] == accepted(6)
        assert plan["recordings"]["ram-60"] == accepted(6)
        assert plan["pitch_variants"] == {"ram-60": 2}
        assert "med-8" not in plan["recordings"]
        assert "estresse-10" not in plan["recordings"]
    full = voices.allocation(accepted(8))
    assert (full["band"], full["pitch_variants"]) == ("5-8", {})
    assert "med-6b" not in full["recordings"]
    with pytest.raises(ValueError, match="Maestro"):
        voices.allocation(accepted(5))
