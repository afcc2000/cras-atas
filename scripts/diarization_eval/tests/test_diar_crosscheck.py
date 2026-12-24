"""Contas da conferência independente (plan.md 4.8), com casos feitos à mão."""

import ast
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from scripts.diarization_eval import crosscheck as cc

# Casos da seção 4.6 do plano.
CASE_1 = {
    "reference": [(0, 10, "V01"), (10, 20, "V02")],
    "hypothesis": [(0, 12, 0), (12, 20, 1)],
    "duration": 20,
}
CASE_2 = {
    "reference": [(0, 10, "V01"), (8, 12, "V02")],
    "hypothesis": [(0, 10, 0), (10, 12, 1), (12.5, 13.5, 2)],
    "duration": 14,
}


def test_hand_cases_match():
    one = cc.score(**CASE_1)
    assert (one.total_s, one.miss_s, one.false_alarm_s, one.confusion_s) == (19, 0, 0, 1.75)
    assert round(one.der, 4) == 9.2105
    assert round(one.jer, 4) == 16.9883
    assert one.mapping == {0: "V01", 1: "V02"}
    assert round(cc.score(**CASE_1, collar=0).der, 4) == 10.0

    two = cc.score(**CASE_2)
    assert (two.total_s, two.miss_s, two.false_alarm_s, two.confusion_s) == (12, 1.5, 1, 0)
    assert round(two.der, 4) == 20.8333
    assert round(two.jer, 4) == 25.0
    assert two.mapping == {0: "V01", 1: "V02"}
    assert round(cc.score(**CASE_2, collar=0).der, 4) == 21.4286


def test_skip_overlap_removes_the_overlapped_reference():
    # Caso 2 sem a faixa 8 a 10: total 9,0 s; só sobra o alarme falso de 1,0 s.
    result = cc.score(**CASE_2, skip_overlap=True)
    assert (result.total_s, result.miss_s, result.false_alarm_s) == (9, 0, 1)
    assert round(result.der, 4) == 11.1111


def test_same_speaker_segments_are_merged_before_scoring():
    result = cc.score(
        reference=[(0, 6, "V01"), (4, 10, "V01")],
        hypothesis=[(0, 5, 0), (5, 10, 0)],
        duration=10,
    )
    assert (result.total_s, result.der, result.jer) == (9.5, 0, 0)


def test_mapping_is_the_exact_optimum_not_greedy():
    # s0 cruza V01 por 6 s e V02 por 5 s; s1 cruza V01 por 5 s. Guloso daria 6; o ótimo dá 10.
    result = cc.score(
        reference=[(0, 11, "V01"), (20, 25, "V02")],
        hypothesis=[(0, 6, 0), (20, 25, 0), (6, 11, 1)],
        duration=25,
        collar=0,
    )
    assert result.mapping == {0: "V02", 1: "V01"}
    assert result.confusion_s == 6


def test_word_labels_follow_the_written_rule():
    def one(turns, word):
        return cc.label_words(turns, [word])[0]

    # intervalo de 1,0 s: os dois trechos do falante 0 viram um só
    assert one([(0, 2, 0), (3, 4, 0), (5, 6, 1)], (2.2, 2.8)) == 0
    # intervalo de 1,2 s junta: o falante 0 vira (0, 3) e vence; com 1,21 s não junta
    assert one([(0, 1, 0), (2.2, 3, 0), (2.25, 6, 1)], (0.2, 5)) == 0
    assert one([(0, 1, 0), (2.21, 3, 0), (2.25, 6, 1)], (0.2, 5)) == 1
    # outro falante no meio impede a junção
    assert one([(0, 1, 0), (1.1, 1.2, 1), (1.3, 2, 0)], (1.1, 1.2)) == 1
    # maior sobreposição
    assert one([(0, 1, 0), (0.8, 3, 1)], (0.7, 1.4)) == 1
    # empate de sobreposição: o que começa primeiro
    assert one([(1, 2, 1), (0, 1, 0)], (0.5, 1.5)) == 0
    # sem sobreposição: o mais próximo
    assert one([(0, 1, 0), (5, 6, 1)], (3.5, 3.6)) == 1
    assert one([], (1, 2)) is None
    assert one([(1, 1, 0)], (1, 2)) is None


def test_word_accuracy_by_hand():
    reference = [(0, 10, "V01"), (8, 12, "V02")]
    words = [
        (1.0, 2.0),  # V01, certa
        (8.5, 9.0),  # toda sobreposta: fora
        (7.75, 8.25),  # metade sobreposta: fora
        (7.6, 8.1),  # 0,1 de 0,5 sobreposta: V01, certa
        (12.5, 13.0),  # sem fala no gabarito: fora
        (10.5, 11.0),  # V02 com rótulo do V01: errada
        (11.0, 11.5),  # rótulo nulo: errada
        (11.5, 12.0),  # rótulo sem par no mapeamento: errada
    ]
    labels = [0, 0, 0, 0, 0, 0, None, 7]
    result = cc.word_accuracy(reference, words, labels, {0: "V01", 1: "V02"})
    assert (result.correct, result.scored, result.excluded) == (2, 5, 3)
    assert result.percent == 40.0


def test_turn_accuracy_by_hand():
    hypothesis = [(0, 6, 0), (6, 12, 1), (13, 15, 2)]
    turns = [
        (0, 4, "V01"),  # s0: certo
        (5, 8, "V02"),  # s0 1 s, s1 2 s: certo
        (9, 11, "V01"),  # s1: errado
        (12.2, 12.8, "V02"),  # sem fala na hipótese: errado
        (13, 15, "V01"),  # quem mais fala não tem par: errado
    ]
    result = cc.turn_accuracy(turns, hypothesis, {0: "V01", 1: "V02"})
    assert (result.correct, result.scored) == (2, 5)
    assert result.percent == 40.0


def test_empty_run_scores_no_word():
    reference = CASE_1["reference"]
    result = cc.score(reference=reference, hypothesis=[], duration=20)
    assert (result.der, result.jer, result.mapping) == (100, 100, {})
    assert (result.miss_s, result.false_alarm_s, result.confusion_s) == (19, 0, 0)
    words = [(1, 2), (11, 12)]
    labels = cc.label_words([], words)
    assert labels == [None, None]
    by_word = cc.word_accuracy(reference, words, labels, result.mapping)
    assert (by_word.percent, by_word.scored, by_word.excluded) == (0, 2, 0)
    assert cc.turn_accuracy(reference, [], result.mapping).percent == 0
    assert cc.speaker_counts([], labels) == (0, 0)


def test_speaker_counts_and_error():
    turns = [(0, 1, 0), (1, 2, 1), (2, 3, 0)]
    assert cc.speaker_counts(turns, [0, 0, None]) == (2, 1)
    assert cc.speaker_error(found=2, true=5) == 3
    assert cc.speaker_error(found=6, true=5) == 1


def test_band_means_and_macro():
    voices = {"med-2a": 2, "med-2b": 2, "med-3a": 3, "med-3b": 3, "med-4a": 4, "med-4b": 4}
    voices |= {"med-5": 5, "med-6": 6, "med-8": 8}
    values = dict(zip(voices, [10, 20, 30, 30, 40, 40, 50, 60, 70], strict=True))
    repeated = {name: [value] * 3 for name, value in values.items()}
    repeated["med-2a"] = [10, 99, 10]  # vale a mediana
    bands, macro = cc.band_means(cc.medians(repeated), voices)
    assert bands == {"2": 15, "3": 30, "4": 40, "5-8": 60}
    assert macro == 36.25


def test_macro_needs_the_four_bands():
    with pytest.raises(ValueError):
        cc.band_means({"med-2a": 10.0}, {"med-2a": 2})


def test_time_medians_by_hand():
    runs = [("x", 1, 9), ("x", 1, 11), ("x", 2, 10), ("y", 3, 27)]
    summary = cc.time_summary(runs, {"x": 360, "y": 200})
    assert summary.by_recording == {"x": 12, "y": 30}
    assert summary.total_s == 42
    assert summary.worst_rtf == 0.15


def _curve(grid, **points):
    curve = dict.fromkeys(grid, 20.0)
    curve.update({Decimal(key[1:]) / 100: value for key, value in points.items()})
    return curve


def test_grids_are_the_ones_from_the_spec():
    a, c = cc.GRIDS["A"], cc.GRIDS["C"]
    assert (len(a.points), a.points[0], a.points[-1], a.default) == (
        11,
        Decimal("0.30"),
        Decimal("0.80"),
        Decimal("0.55"),
    )
    assert (len(c.points), c.points[0], c.points[-1], c.default) == (
        11,
        Decimal("0.30"),
        Decimal("0.70"),
        Decimal("0.50"),
    )
    assert cc.GRIDS["B"] == a


@pytest.mark.parametrize(
    ("points", "chosen"),
    [
        ({"p40": 10.0, "p60": 10.05}, "0.60"),  # empate: mais perto de 0,55
        ({"p40": 10.0, "p60": 10.1}, "0.40"),  # 0,1 exato não é empate
        ({"p50": 10.05, "p60": 10.0}, "0.60"),  # mesma distância: menor DER
        ({"p50": 10.0, "p60": 10.0}, "0.50"),  # mesma DER: menor valor
    ],
)
def test_parameter_tie_rules(points, chosen):
    grid = cc.GRIDS["A"]
    result = cc.choose_parameter(_curve(grid.points, **points), grid)
    assert (result.chosen, result.extended) == (Decimal(chosen), False)


def test_parameter_grid_extends_once():
    grid = cc.GRIDS["A"]
    curve = _curve(grid.points, p80=10.0)
    with pytest.raises(ValueError):  # ponta sem os 3 pontos a mais
        cc.choose_parameter(curve, grid)
    curve.update({Decimal("0.85"): 9.0, Decimal("0.90"): 8.0, Decimal("0.95"): 7.0})
    result = cc.choose_parameter(curve, grid)
    assert (result.chosen, result.extended) == (Decimal("0.95"), True)


def test_parameter_grid_extends_downwards_and_refuses_extra_points():
    grid = cc.GRIDS["C"]
    curve = _curve(grid.points, p30=10.0)
    curve.update({Decimal("0.26"): 12.0, Decimal("0.22"): 12.0, Decimal("0.18"): 12.0})
    assert cc.choose_parameter(curve, grid).chosen == Decimal("0.30")
    inside = _curve(grid.points, p50=10.0)
    inside[Decimal("0.74")] = 1.0
    with pytest.raises(ValueError):
        cc.choose_parameter(inside, grid)


def test_comparison_tolerance_and_exit_code():
    ok = cc.compare_percent("der", 10.0, 10.01)
    bad = cc.compare_percent("der", 10.0, 10.0101)
    assert (ok.ok, bad.ok) == (True, False)
    assert round(ok.difference, 4) == 0.01
    assert cc.compare_exact("chosen", "0.55", "0.55").ok
    assert not cc.compare_exact("speakers_found", 3, 4).ok
    assert cc.exit_code([ok]) == 0
    assert cc.exit_code([ok, bad]) == 1


def test_no_check_at_all_is_not_a_pass():
    assert cc.exit_code([]) == 1


# Pontos sem regra no plano: a conta para em vez de escolher.


@pytest.mark.parametrize(
    ("turns", "word"),
    [
        ([(0, 2, 0), (0, 2, 1)], (0.5, 1.0)),  # mesma sobreposição e mesmo começo
        ([(0, 1, 0), (3, 4, 1)], (1.9, 2.1)),  # mesma distância
    ],
)
def test_pending_time_tie_in_word_label(turns, word):
    with pytest.raises(cc.PendingRule, match="empate de tempo"):
        cc.label_words(turns, [word])


def test_pending_time_tie_in_reference_voice():
    reference = [(0, 1, "V01"), (1, 2, "V02")]
    with pytest.raises(cc.PendingRule, match="empate de tempo"):
        cc.word_accuracy(reference, [(0.5, 1.5)], [0], {0: "V01"})


def test_pending_time_tie_in_turn():
    with pytest.raises(cc.PendingRule, match="empate de tempo"):
        cc.turn_accuracy([(5, 7, "V01")], [(0, 6, 0), (6, 12, 1)], {0: "V01", 1: "V02"})


def test_pending_tie_between_optimal_mappings():
    with pytest.raises(cc.PendingRule, match="mapeamento"):
        cc.score([(0, 10, "V01")], [(0, 5, 0), (5, 10, 1)], duration=10, collar=0)


def test_pending_zero_length_turn():
    turns = [(0, 1, 0), (5, 5, 1)]
    with pytest.raises(cc.PendingRule, match="duração zero"):
        cc.speaker_counts(turns, [0])
    with pytest.raises(cc.PendingRule, match="duração zero"):
        cc.label_words(turns, [(0, 1)])


def test_crosscheck_imports_only_stdlib_and_numpy():
    tree = ast.parse(Path(cc.__file__).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add(node.module.split(".")[0])
    assert names <= set(sys.stdlib_module_names) | {"numpy"}
