"""Contas da conferência independente (plan.md 4.8), com casos feitos à mão."""

import ast
import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import contracts
from scripts.diarization_eval import crosscheck as cc

from cras_atas.schemas import RawDiarizationTurn
from cras_atas.services.alignment import _merge_turns, speaker_for_interval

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


# Casos 3 a 7 da seção 4.6: empates e duração zero.
CASE_3 = {
    "reference": [(0, 4, "V02"), (4, 8, "V01")],
    "hypothesis": [(0, 3.9, 0), (3.9, 8, 1)],
    "duration": 8,
}
CASE_4 = {
    "reference": [(0, 4, "V01"), (4, 8, "V02")],
    "hypothesis": [(0, 2, 1), (4, 8, 1), (2, 4, 0)],
    "duration": 8,
}
CASE_5 = {
    "reference": [(0, 10, "V01"), (10, 14, "V02")],
    "hypothesis": [(6.25, 14, 0)],
    "duration": 14,
}
CASE_6 = {
    "reference": [(0, 8, "V01")],
    "hypothesis": [(0, 4, 1), (4, 8, 0)],
    "duration": 8,
}
CASE_7 = {
    "reference": [(0, 4, "V01"), (4, 8, "V02")],
    "hypothesis": [(0, 4, 0), (4, 8, 1), (5, 5, 2)],
    "duration": 8,
}


def test_ties_follow_the_written_rule():
    # Caso 3: a segunda palavra empata e fica com V02, que começa primeiro.
    three = cc.score(**CASE_3)
    words = [(1, 2), (3.75, 4.25)]
    labels = cc.label_words(CASE_3["hypothesis"], words)
    assert labels == [0, 1]
    by_word = cc.word_accuracy(CASE_3["reference"], words, labels, three.mapping)
    assert (by_word.correct, by_word.scored, by_word.percent) == (1, 2, 50.0)

    # Caso 4: o primeiro turno empata e fica com s1, que começa primeiro.
    four = cc.score(**CASE_4)
    assert four.mapping == {1: "V02", 0: "V01"}
    assert round(four.jer, 4) == 41.6667
    by_turn = cc.turn_accuracy(CASE_4["reference"], CASE_4["hypothesis"], four.mapping)
    assert (by_turn.correct, by_turn.scored, by_turn.percent) == (1, 2, 50.0)


def test_tie_order_is_time_then_start_then_voice():
    def word_voice(reference, voice):
        return cc.word_accuracy(reference, [(2, 6)], [0], {0: voice}).correct

    # mais tempo vence quem começa primeiro
    assert word_voice([(1, 2.5, "V01"), (3, 5, "V02")], "V02") == 1
    # vale o primeiro trecho com tempo em comum, não o primeiro trecho do falante
    assert word_voice([(0, 0.5, "V02"), (3, 4, "V02"), (2, 3, "V01")], "V01") == 1
    # começo sem cortar na borda: V02 começa em 1,0 s, antes dos 1,5 s do V01
    assert word_voice([(1.5, 3, "V01"), (1, 3, "V02")], "V02") == 1
    # mesmo tempo e mesmo começo: menor id de voz
    assert word_voice([(2, 3, "V02"), (2, 3, "V01")], "V01") == 1

    def turn(hypothesis, voice, mapping):
        return cc.turn_accuracy([(2, 4, voice)], hypothesis, mapping).correct

    # mesmo tempo e começo: vence o id da voz pareada, não o número do rótulo
    assert turn([(2, 3, 0), (2, 3, 1)], "V01", {0: "V02", 1: "V01"}) == 1
    # rótulo sem par fica por último no empate
    assert turn([(2, 3, 0), (2, 3, 1)], "V02", {1: "V02"}) == 1
    # rótulo sem par concorre e, se vencer, é erro
    assert turn([(2, 3.5, 0), (3.5, 4, 1)], "V01", {1: "V01"}) == 0


def test_half_overlapped_and_zero_length_words_are_excluded():
    reference = [(0, 10, "V01"), (8, 12, "V02")]
    words = [(7.75, 8.25), (3, 3), (1, 2)]
    result = cc.word_accuracy(reference, words, [0, 0, 0], {0: "V01"})
    assert (result.correct, result.scored, result.excluded) == (1, 1, 2)


def test_mapping_tie_follows_the_written_rule():
    # Caso 5: s0 serve às duas vozes e fica com V01, a primeira em ordem de id.
    five = cc.score(**CASE_5)
    assert five.mapping == {0: "V01"}
    assert (round(five.der, 4), round(five.jer, 4)) == (73.0769, 86.5385)

    # Caso 6: V01 com dois rótulos fica com s1, que começa primeiro.
    six = cc.score(**CASE_6)
    assert six.mapping == {1: "V01"}
    assert round(six.jer, 4) == 50.0
    words = [(1, 2), (2, 3), (6, 7)]
    labels = cc.label_words(CASE_6["hypothesis"], words)
    by_word = cc.word_accuracy(CASE_6["reference"], words, labels, six.mapping)
    assert round(by_word.percent, 4) == 66.6667
    assert cc.turn_accuracy(CASE_6["reference"], CASE_6["hypothesis"], six.mapping).percent == 100


@pytest.mark.parametrize(
    ("hypothesis", "winner"),
    [
        ([(0, 5, 1), (5, 10, 0)], 1),  # começa primeiro
        ([(0, 4, 1), (6, 7, 1), (0, 5, 0)], 1),  # começam juntos: fim do primeiro trecho
        ([(0, 2, 1), (6, 8, 1), (0, 2, 0), (5, 7, 0)], 0),  # trecho seguinte
        ([(0, 5, 1), (0, 5, 0)], 0),  # tudo igual: menor número
    ],
)
def test_mapping_tie_between_two_labels(hypothesis, winner):
    # os dois rótulos têm o mesmo tempo em comum com a única voz
    result = cc.score([(0, 10, "V01")], hypothesis, duration=10, collar=0)
    assert result.mapping == {winner: "V01"}


def test_mapping_tie_decides_by_the_first_voice_in_id_order():
    # Dois mapeamentos somam 10 s. V01 fica com s1, que começa primeiro, apesar do número.
    result = cc.score(
        reference=[(20, 30, "V02"), (0, 10, "V01")],
        hypothesis=[(5, 10, 0), (25, 30, 0), (0, 5, 1), (20, 25, 1)],
        duration=30,
        collar=0,
    )
    assert result.mapping == {1: "V01", 0: "V02"}


def test_mapping_tie_has_a_single_winner():
    reference = [(0, 5, "V01")]

    # Caso 8: s1 é o começo de s0 e tem menos trechos.
    eight = cc.score(reference, [(0, 5, 0), (7, 8, 0), (0, 5, 1)], duration=8)
    assert eight.mapping == {1: "V01"}
    assert (round(eight.der, 4), eight.jer) == (122.2222, 0)

    # Caso 9: 8,1 vem antes de 8,2, mesmo além do fim do WAV.
    nine = cc.score(reference, [(0, 5, 2), (7, 8.2, 2), (0, 5, 10), (7, 8.1, 10)], duration=8)
    assert nine.mapping == {10: "V01"}
    assert round(nine.jer, 4) == 18.1818

    # Caso 10: trechos iguais, vale o número inteiro (2 antes de 10).
    ten = cc.score(reference, [(0, 5, 10), (0, 5, 2)], duration=8)
    assert ten.mapping == {2: "V01"}
    assert (ten.der, ten.jer) == (100, 0)


def test_zero_length_turns_are_not_speakers():
    # Caso 7: s2 de 5 s a 5 s sai de todas as contas.
    seven = cc.score(**CASE_7)
    assert (seven.der, seven.jer, seven.mapping) == (0, 0, {0: "V01", 1: "V02"})
    labels = cc.label_words(CASE_7["hypothesis"], [(1, 2), (5, 5), (6, 7)])
    assert labels == [0, 1, 1]
    assert cc.speaker_counts(CASE_7["hypothesis"], labels) == (2, 2)
    # sai antes de ordenar e juntar: não separa dois trechos do mesmo falante
    assert cc.label_words([(0, 1, 0), (1.1, 1.1, 1), (1.2, 2, 0)], [(1.1, 1.1)]) == [0]
    # só trechos vazios: como execução sem turno
    assert cc.label_words([(5, 5, 0), (3, 2, 1)], [(4, 6)]) == [None]
    assert cc.speaker_counts([(5, 5, 0), (3, 2, 1)], [None]) == (0, 0)
    # trecho vazio no gabarito também não abre collar
    assert cc.score([(0, 8, "V01"), (4, 4, "V02")], [(0, 8, 0)], duration=8).total_s == 7.5


def _app_labels(turns, words):
    merged = _merge_turns([RawDiarizationTurn(start=s, end=e, speaker=w) for s, e, w in turns], 1.2)
    return [speaker_for_interval(s, e, merged) if merged else None for s, e in words]


@pytest.mark.parametrize(
    ("turns", "word", "label"),
    [
        # no papel empata; em ponto flutuante o s1 tem sobreposição um pouco maior
        ([(0, 0.3, 0), (0.3, 30, 1)], (0.2, 0.4), 1),
        ([(0, 2, 1), (0, 2, 0)], (0.5, 1.0), 0),  # mesma sobreposição: primeiro da lista
        ([(0, 1, 0), (3, 4, 1)], (2.0, 2.0), 0),  # mesma distância: primeiro da lista
        # juntar não reordena: o s0 unido continua antes do s1
        ([(0, 1, 0), (0.5, 3, 1), (0.6, 2, 0)], (1.0, 1.5), 1),
    ],
)
def test_word_label_ties_match_the_app(turns, word, label):
    assert cc.label_words(turns, [word]) == _app_labels(turns, [word]) == [label]


def test_word_labels_match_the_app_on_a_dense_grid():
    # Valores de 0,1 em 0,1 geram muitos empates e quase empates.
    random = np.random.default_rng(163)
    for _ in range(500):
        turns = []
        for _ in range(int(random.integers(1, 7))):
            start = int(random.integers(0, 60)) / 10
            length = int(random.integers(0, 25)) / 10
            turns.append((start, round(start + length, 4), int(random.integers(0, 3))))
        words = []
        for start in random.integers(0, 70, size=20):
            words.append((int(start) / 10, round(int(start) / 10 + 0.2, 4)))
        assert cc.label_words(turns, words) == _app_labels(turns, words), turns


def test_mapping_and_word_labels_are_compared_exactly():
    checked = cc.score(**CASE_6).mapping
    assert cc.compare_mapping("mapping", {"1": "V01"}, checked).ok
    assert not cc.compare_mapping("mapping", {"0": "V01"}, checked).ok
    assert not cc.compare_mapping("mapping", {"1": "V01", "0": "V02"}, checked).ok
    assert cc.compare_exact("word_labels", [1, None, 0], [1, None, 0]).ok
    assert not cc.compare_exact("word_labels", [1, 0, 0], [1, None, 0]).ok


def test_reference_turns_are_read_and_their_hash_checked(tmp_path):
    document = {
        "recording": "med-x",
        "turns": [
            {"voice": "V02", "start": 0.5, "end": 3.25},
            {"voice": "V01", "start": 3.0, "end": 4.0},
        ],
    }
    text = json.dumps(document, indent=2) + "\n"
    expected = hashlib.sha256(text.encode()).hexdigest()
    path = tmp_path / "med-x.json"
    path.write_bytes(text.replace("\n", "\r\n").encode())  # o Git no Windows troca o fim de linha

    turns, check = cc.read_turns(path, expected)
    assert turns == [(0.5, 3.25, "V02"), (3.0, 4.0, "V01")]
    assert (check.item, check.ok) == ("turns_sha256:med-x", True)
    _, check = cc.read_turns(path, "0" * 64)
    assert not check.ok
    assert cc.exit_code([check]) == 1


def test_crosscheck_imports_only_stdlib_numpy_and_the_study_contracts():
    tree = ast.parse(Path(cc.__file__).read_text(encoding="utf-8"))
    names, study = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            if node.module == "scripts.diarization_eval":
                study.update(alias.name for alias in node.names)
            else:
                names.add(node.module.split(".")[0])
    assert names <= set(sys.stdlib_module_names) | {"numpy"}
    assert study == {"contracts", "privacy"}  # nunca `scoring`


# --- O comando `crosscheck` sobre uma pasta de resultados fictícia ----------------------------

# Contas à mão do caso 1 (seção 4.6) com três palavras: a segunda cai no rótulo errado.
HAND_RUN = {
    "der": 100 * 1.75 / 19,
    "miss": 0.0,
    "false_alarm": 0.0,
    "confusion": 1.75,
    "total_s": 19.0,
    "der_no_collar": 10.0,
    "der_skip_overlap": 100 * 1.75 / 19,
    "jer": 16.988304093567251,
    "speakers_true": 2,
    "speakers_found": 2,
    "speakers_with_words": 2,
    "word_accuracy": 200 / 3,
    "words_scored": 3,
    "words_excluded": 0,
    "turn_accuracy": 100.0,
    "mapping": {"0": "V01", "1": "V02"},
}
HEX = "a" * 64


def _publish(folder: Path, name: str, **fields) -> str:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema": 1, "inputs": {}, **fields}), "utf-8")
    return contracts.text_sha256(path.read_bytes())


def _run(stage, recording, turns, *, seconds=(1.0, 9.0), **extra) -> dict:
    spec = contracts.RunSpec(
        stage=stage,
        candidate="A",
        variant="cal" if stage == "E4" else "A055",
        param=extra.pop("param", "0.55"),
        recording=recording,
        repetition=extra.pop("repetition", 1),
        threads=8,
        expected_speakers=contracts.RECORDING_SPEAKERS[recording],
        wav_sha256=HEX,
        model_sha256=HEX,
        engine_code_sha256=HEX,
    )
    return contracts.RunResult(
        spec=spec,
        key=spec.key(),
        status="ok",
        reason="",
        turns=turns,
        t_load_s=seconds[0],
        t_proc_s=seconds[1],
        memory=contracts.Memory(peak_working_set=extra.pop("peak", 500)),
        cpu_idle_before=90.0,
        ac_power=True,
        power_plan="plano",
        first_of_session=extra.pop("first", False),
        versions={},
        started_at_utc="2026-01-01T00:00:00Z",
        window="janela",
        dry_run=False,
        **extra,
    ).to_dict()


def _hand_summary() -> dict:
    values = {
        "der": HAND_RUN["der"],
        "jer": HAND_RUN["jer"],
        "word_accuracy": HAND_RUN["word_accuracy"],
        "turn_accuracy": 100.0,
        "speaker_error": 0.0,
    }
    nothing = dict.fromkeys(values)
    quality = {"bands": {"2": values}, "macro": nothing, "micro": HAND_RUN["der"]}
    return {
        **quality,
        "with_supertonic": {"bands": {}, "macro": nothing, "micro": None},
        "without_supertonic": quality,
        # repetições de 10, 30 e 20 s: mediana 20; a primeira da sessão levou 10
        "time": {"recordings": {"med-2a": {"median_s": 20.0, "first_s": 10.0}}, "sum_s": 20.0},
        "rtf": {"med-2a": 1.0},
        "ram": {"med-2a": 700},
        "repetitions": {
            "med-2a": {"count": 3, "der_median": HAND_RUN["der"], "der_range": 0.0}
        },
        "der_outside_measurement": {},
    }


@pytest.fixture
def study(tmp_path, monkeypatch) -> Path:
    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path)
    recordings = []
    for name in ("med-2a", *contracts.CALIBRATION_RECORDINGS):
        turns = [
            {"voice": "V01", "start": 0.0, "end": 10.0},
            {"voice": "V02", "start": 10.0, "end": 20.0},
        ]
        digest = _publish(
            tmp_path,
            f"gabaritos/{name}.json",
            recording=name,
            wav_sha256=HEX,
            script_sha256=HEX,
            turns=turns,
        )
        recordings.append(
            {
                "id": name,
                "set": "calibracao" if name.startswith("cal") else "medicao",
                "voices": 2,
                "duration": 20.0,
                "overlap": 0.0,
                "supertonic_share": 0.0,
                "wav_sha256": HEX,
                "rttm_sha256": HEX,
                "turns_sha256": digest,
                "script_sha256": HEX,
            }
        )
    _publish(tmp_path, "manifesto.json", assets=[], voices=[], recordings=recordings)
    words = [
        {"start": a, "end": b, "text": "um", "segment": 0}
        for a, b in ((1.0, 2.0), (10.5, 11.0), (15.0, 16.0))
    ]
    _publish(tmp_path, "palavras/med-2a.json", recording="med-2a", words=words)

    hypothesis = [[0, 12, 0], [12, 20, 1]]
    measured = [
        _run(
            "E5",
            "med-2a",
            hypothesis,
            repetition=repetition,
            seconds=(1.0, seconds),
            peak=peak,
            first=repetition == 1,
            word_labels=[0, 0, 1],
        )
        for repetition, seconds, peak in ((1, 9.0, 500), (2, 29.0, 700), (3, 19.0, 600))
    ]
    _publish(tmp_path, "execucoes/E5-A.json", stage="E5", candidate="A", runs=measured)
    perfect = [[0, 10, 0], [10, 20, 1]]
    grid = contracts.GRIDS["A"].points()
    _publish(
        tmp_path,
        "execucoes/E4-A.json",
        stage="E4",
        candidate="A",
        runs=[
            _run("E4", name, perfect, param=point)
            for point in grid
            for name in contracts.CALIBRATION_RECORDINGS
        ],
    )
    row = {"der": dict.fromkeys(contracts.CALIBRATION_RECORDINGS, 0.0), "macro": 0.0}
    _publish(
        tmp_path,
        "calibracao.json",
        candidates={
            "A": {
                "default": "0.55",
                "grid": grid,
                "curve": [{"param": point, **row} for point in grid],
                "extended": False,
                "chosen": "0.55",
                "reason": "menor DER macro",
            }
        },
    )
    _publish(
        tmp_path,
        "pontuacao.json",
        runs=[
            {"round": 1, "variant": "A055", "recording": "med-2a", "repetition": n, **HAND_RUN}
            for n in (1, 2, 3)
        ],
        summary={"A055": _hand_summary()},
    )
    return tmp_path


def _conference(folder: Path) -> tuple[dict, list[str]]:
    document = json.loads((folder / "conferencia.json").read_text("utf-8"))
    contracts.validate_result("conferencia", document)
    return document, [item["item"] for item in document["items"] if not item["ok"]]


def _edit(path: Path, change) -> None:
    document = json.loads(path.read_text("utf-8"))
    change(document)
    path.write_text(json.dumps(document), "utf-8")


def test_command_agrees_with_the_hand_numbers(study):
    assert cli.main(["crosscheck"]) == contracts.ExitCode.OK
    document, failed = _conference(study)
    assert failed == []
    items = {item["item"] for item in document["items"]}
    assert {"A055/med-2a/r1.der", "calibracao.A.chosen", "summary.A055.micro"} <= items
    assert "execucoes/E5-A.json" in document["inputs"]
    assert not list(study.glob("*.part.json"))


@pytest.mark.parametrize(
    ("name", "change", "item"),
    [
        (
            "pontuacao.json",
            lambda d: d["runs"][0].update(der=d["runs"][0]["der"] + 0.02),
            "A055/med-2a/r1.der",
        ),
        (
            "pontuacao.json",
            lambda d: d["runs"][1].update(mapping={"0": "V02", "1": "V01"}),
            "A055/med-2a/r2.mapping",
        ),
        ("pontuacao.json", lambda d: d["runs"].pop(), "runs"),
        (
            "pontuacao.json",
            lambda d: d["summary"]["A055"]["time"].update(sum_s=21.0),
            "summary.A055.time.sum_s",
        ),
        (
            "execucoes/E5-A.json",
            lambda d: d["runs"][0].update(word_labels=[0, 1, 1]),
            "word_labels:A055/med-2a/r1/t8",
        ),
        (
            "calibracao.json",
            lambda d: d["candidates"]["A"].update(chosen="0.50"),
            "calibracao.A.chosen",
        ),
        (
            "manifesto.json",
            lambda d: d["recordings"][0].update(turns_sha256="0" * 64),
            "turns_sha256:med-2a",
        ),
    ],
)
def test_any_difference_exits_with_one(study, name, change, item):
    _edit(study / name, change)
    assert cli.main(["crosscheck"]) == contracts.ExitCode.FAILURE
    assert item in _conference(study)[1]


def test_optional_stage_stays_out_of_the_time_summary(study):
    # Mesmo `expected_speakers` da E5: só a etapa separa a E7 (plano 4.3).
    slow = _run("E7", "med-2a", [[0, 20, 0]], seconds=(100.0, 900.0), peak=9999, first=True)
    measured = json.loads((study / "execucoes/E5-A.json").read_text("utf-8"))["runs"][0]
    assert slow["spec"]["expected_speakers"] == measured["spec"]["expected_speakers"]
    _publish(study, "execucoes/E7-A.json", stage="E7", candidate="A", runs=[slow])
    assert cli.main(["crosscheck"]) == contracts.ExitCode.OK
    document, _ = _conference(study)
    found = {item["item"]: item["checked"] for item in document["items"]}
    assert found["summary.A055.time.sum_s"] == 20.0
    assert found["summary.A055.ram.med-2a"] == 700


def test_missing_and_invalid_files_have_their_own_exit_codes(study):
    (study / "pontuacao.json").write_text('{"schema": 1}', "utf-8")
    assert cli.main(["crosscheck"]) == contracts.ExitCode.INTEGRITY
    (study / "pontuacao.json").unlink()
    assert cli.main(["crosscheck"]) == contracts.ExitCode.USAGE
    assert not (study / "conferencia.json").exists()


# --- Resumos: casos 11 e 12 da seção 4.6 (Emenda 5), com os números digitados da tabela ------

QUIET = (0, 0, 0)  # sem rótulos extras nas três repetições
NINE_S = ((1, 9),) * 3
# gravação: vozes, DER (%) e rótulos extras por repetição, (carga, processamento), Supertonic
CASE_11 = {
    "med-2a": (2, (4, 10, 0), QUIET, ((10, 10), (1, 17), (5, 7)), False),
    "med-2b": (2, (20,) * 3, QUIET, NINE_S, False),
    "med-3a": (3, (10,) * 3, QUIET, NINE_S, False),
    "med-3b": (3, (30,) * 3, QUIET, NINE_S, False),
    "med-4a": (4, (5,) * 3, (0, 1, 4), NINE_S, False),
    "med-4b": (4, (15,) * 3, QUIET, NINE_S, True),
    "med-5": (5, (20,) * 3, QUIET, NINE_S, True),
    "med-6": (6, (10,) * 3, QUIET, NINE_S, False),
    "med-8": (8, (30,) * 3, (3, 3, 3), ((2, 38), (2, 68), (2, 58)), True),
    "ram-60": (8, (50, 50, 20), QUIET, ((4, 156), (4, 116), (4, 176)), False),
}
# a repetição 3 começou antes da 2
STARTED = ("2026-01-01T00:01:00Z", "2026-01-01T00:03:00Z", "2026-01-01T00:02:00Z")
RAM_60 = ((1_100, 100), (1_490, 200), (1_200, 100))  # pico e linha de base, em milhões
MILLION = 1_000_000


def _case_11_turns(name, voices, der, extras) -> tuple[list, list]:
    """Turnos da hipótese e rótulo esperado de cada palavra de uma repetição."""
    turns = [[20 * i, round(20 * i + 10.25 - der / 10, 4), i] for i in range(voices)]
    turns += [[20 * i + 10.3, 20 * i + 10.7, voices + i] for i in range(extras)]
    labels = [who for i in range(voices) for who in (i, voices + i if i < extras else i)]
    return turns, labels


def _publish_case_11(folder: Path, monkeypatch, *, missing=()) -> None:
    monkeypatch.setattr(contracts, "RESULTS_DIR", folder)
    recordings, measured, ram = [], [], []
    for name, (voices, ders, extras, seconds, supertonic) in CASE_11.items():
        reference = [
            {"voice": f"V{i + 1:02}", "start": 20 * i, "end": 20 * i + 10.5} for i in range(voices)
        ]
        digest = _publish(
            folder,
            f"gabaritos/{name}.json",
            recording=name,
            wav_sha256=HEX,
            script_sha256=HEX,
            turns=reference,
        )
        recordings.append(
            {
                "id": name,
                "set": "ram" if name == "ram-60" else "medicao",
                "voices": voices,
                "duration": 400.0 if name == "ram-60" else 200.0,
                "overlap": 0.0,
                "supertonic_share": 0.5 if supertonic else 0.0,
                "wav_sha256": HEX,
                "rttm_sha256": HEX,
                "turns_sha256": digest,
                "script_sha256": HEX,
            }
        )
        words = [
            {"start": 20 * i + a, "end": 20 * i + b, "text": "um", "segment": 0}
            for i in range(voices)
            for a, b in ((1, 2), (10.3, 10.7))
        ]
        _publish(folder, f"palavras/{name}.json", recording=name, words=words)
        for index in range(3):
            if (name, index + 1) in missing:
                continue
            turns, labels = _case_11_turns(name, voices, ders[index], extras[index])
            if (name, index) == ("med-2a", 2):
                turns.append([100, 108, 0])  # 8 s de alarme falso: DER 40%, JER 22,2222%
            peak, base = 500, None
            if name == "med-8":
                peak = 2_000
            if name == "ram-60":
                peak, base = RAM_60[index]
            row = _run(
                "E6" if name == "ram-60" else "E5",
                name,
                turns,
                repetition=index + 1,
                seconds=seconds[index],
                peak=peak * MILLION,
                first=name == "med-2a" and index > 0,
                **({} if name == "ram-60" else {"word_labels": labels}),
            )
            row["started_at_utc"] = STARTED[index]
            row["memory"]["base_audio"] = base and base * MILLION
            (ram if name == "ram-60" else measured).append(row)
    _publish(folder, "manifesto.json", assets=[], voices=[], recordings=recordings)
    _publish(folder, "execucoes/E5-A.json", stage="E5", candidate="A", runs=measured)
    _publish(folder, "execucoes/E6-A.json", stage="E6", candidate="A", runs=ram)
    _publish(folder, "calibracao.json", candidates={})


def _bands(der, word, error) -> dict:
    """Uma linha por faixa; a JER é igual à DER e o acerto por turno é 100%."""
    return {
        band: {
            "der": der[band],
            "jer": der[band],
            "word_accuracy": word[band],
            "turn_accuracy": None if der[band] is None else 100,
            "speaker_error": error[band],
        }
        for band in der
    }


def _macro(der, word, error) -> dict:
    return _bands({"": der}, {"": word}, {"": error})[""]


def _case_11_summary() -> dict:
    steady = tuple(f"med-{n}" for n in ("2b", "3a", "3b", "4a", "4b", "5", "6"))
    ders = {"med-2a": 10, "med-2b": 20, "med-3a": 10, "med-3b": 30, "med-4a": 5}
    ders |= {"med-4b": 15, "med-5": 20, "med-6": 10, "med-8": 30, "ram-60": 50}
    time = {name: {"median_s": 10, "first_s": None} for name in steady}
    time |= {
        "med-2a": {"median_s": 18, "first_s": 12},
        "med-8": {"median_s": 60, "first_s": None},
        "ram-60": {"median_s": 160, "first_s": None},
    }
    repetitions = {
        name: {"count": 3, "der_median": der, "der_range": 0} for name, der in ders.items()
    }
    repetitions["med-2a"]["der_range"] = 36
    repetitions["ram-60"]["der_range"] = 30
    ram = dict.fromkeys(ders, 500 * MILLION)
    ram |= {"med-8": 2_000 * MILLION, "ram-60": 1_490 * MILLION}
    return {
        "bands": _bands(
            {"2": 15, "3": 20, "4": 10, "5-8": 20},
            {"2": 100, "3": 100, "4": 93.75, "5-8": 93.75},
            {"2": 0, "3": 0, "4": 0.5, "5-8": 1},
        ),
        "macro": _macro(16.25, 96.875, 0.375),
        "micro": 100 * 66 / 370,
        "with_supertonic": {
            "bands": _bands(
                {"4": 15, "5-8": 25},
                {"4": 100, "5-8": 90.625},
                {"4": 0, "5-8": 1.5},
            ),
            "macro": _macro(None, None, None) | {"turn_accuracy": None},
            "micro": 100 * 40 / 170,
        },
        "without_supertonic": {
            "bands": _bands(
                {"2": 15, "3": 20, "4": 5, "5-8": 10},
                {"2": 100, "3": 100, "4": 87.5, "5-8": 100},
                {"2": 0, "3": 0, "4": 1, "5-8": 0},
            ),
            "macro": _macro(12.5, 96.875, 0.25),
            "micro": 13,
        },
        "time": {"recordings": time, "sum_s": 148},
        "rtf": dict.fromkeys(ders, 0.05) | {"med-2a": 0.09, "med-8": 0.3, "ram-60": 0.4},
        "ram": ram,
        "repetitions": repetitions,
        "der_outside_measurement": {"ram-60": 50},
    }


def _summary_differences(folder: Path, expected: dict) -> list[str]:
    """Confere o resumo digitado; só `runs` pode diferir, porque vai vazio."""
    _publish(folder, "pontuacao.json", runs=[], summary={"A055": expected})
    assert cli.main(["crosscheck"]) == contracts.ExitCode.FAILURE
    document, failed = _conference(folder)
    assert any(item["item"].startswith("summary.A055.") for item in document["items"])
    found = {item["item"]: item["checked"] for item in document["items"]}
    return [f"{item}: calculado {found[item]}" for item in failed if item != "runs"]


def test_summary_hand_case(tmp_path, monkeypatch):
    _publish_case_11(tmp_path, monkeypatch)
    assert _summary_differences(tmp_path, _case_11_summary()) == []


def test_missing_run_gives_null_summary(tmp_path, monkeypatch):
    # Caso 12: o caso 11 sem a repetição 3 de med-3a.
    _publish_case_11(tmp_path, monkeypatch, missing={("med-3a", 3)})
    expected = _case_11_summary()
    for group in (expected, expected["without_supertonic"]):
        group["bands"]["3"] = dict.fromkeys(group["bands"]["3"])
        group["macro"] = dict.fromkeys(group["macro"])
        group["micro"] = None
    expected["time"]["sum_s"] = None
    expected["time"]["recordings"]["med-3a"]["median_s"] = None
    expected["rtf"]["med-3a"] = expected["ram"]["med-3a"] = None
    expected["repetitions"]["med-3a"] = {"count": 2, "der_median": None, "der_range": None}
    assert _summary_differences(tmp_path, expected) == []


# Plano 4.6: trecho com fim <= início não é fala e sai antes de tudo.
EMPTY_SPANS = [(5, 5), (6, 5)]  # duração zero e negativa


@pytest.mark.parametrize(("start", "end"), EMPTY_SPANS)
def test_empty_reference_turn_is_not_scored_by_turn(start, end):
    turns = [(0, 4, "V01"), (4, 8, "V02"), (start, end, "V03")]
    result = cc.turn_accuracy(turns, [(0, 4, 0), (4, 8, 1)], {0: "V01", 1: "V02"})
    assert result == cc.Hits(correct=2, scored=2)


@pytest.mark.parametrize(("start", "end"), EMPTY_SPANS)
def test_empty_spans_change_no_other_count(start, end):
    reference = [(0, 4, "V01"), (4, 8, "V02")]
    hypothesis = [(0, 4, 0), (4, 8, 1)]
    with_reference = [*reference, (start, end, "V03")]
    with_hypothesis = [*hypothesis, (start, end, 2)]
    clean = cc.score(reference, hypothesis, duration=8)
    assert cc.score(with_reference, with_hypothesis, duration=8) == clean
    words = [(1, 2), (4.5, 5.5), (6, 7)]
    labels = cc.label_words(with_hypothesis, words)
    assert labels == cc.label_words(hypothesis, words)
    by_word = cc.word_accuracy(with_reference, words, labels, clean.mapping)
    assert by_word == cc.Hits(correct=3, scored=3)
    assert cc.speaker_counts(with_hypothesis, labels) == (2, 2)
    assert cc.turn_accuracy(reference, with_hypothesis, clean.mapping) == cc.Hits(2, 2)


def test_command_ignores_empty_spans_in_reference_and_hypothesis(study):
    # Os números feitos à mão não mudam, nem speakers_true e speakers_found.
    def add_reference(document):
        document["turns"] += [{"voice": "V03", "start": a, "end": b} for a, b in EMPTY_SPANS]

    def add_hypothesis(document):
        for run in document["runs"]:
            run["turns"] += [[5, 5, 2]]  # o contrato da execução recusa fim < início

    reference = study / "gabaritos" / "med-2a.json"
    _edit(reference, add_reference)
    digest = contracts.text_sha256(reference.read_bytes())

    def new_hash(manifest):
        for entry in manifest["recordings"]:
            if entry["id"] == "med-2a":
                entry["turns_sha256"] = digest

    _edit(study / "manifesto.json", new_hash)
    _edit(study / "execucoes" / "E5-A.json", add_hypothesis)
    code = cli.main(["crosscheck"])
    assert _conference(study)[1] == []
    assert code == contracts.ExitCode.OK
