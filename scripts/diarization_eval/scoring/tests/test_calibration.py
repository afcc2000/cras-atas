"""CA-DIAR-07: uma só regra de escolha do parâmetro (plano 4.6, spec D5)."""

from decimal import Decimal

from scripts.diarization_eval import contracts
from scripts.diarization_eval.scoring.calibration import choose_parameter


def grid(first: str, step: str, points: int = 11) -> list[Decimal]:
    return [Decimal(first) + Decimal(step) * i for i in range(points)]


GRIDS = {
    "A": (grid("0.30", "0.05"), Decimal("0.55")),
    "B": (grid("0.30", "0.05"), Decimal("0.55")),
    "C": (grid("0.30", "0.04"), Decimal("0.50")),
}


def curve(points: list[Decimal], ders: dict[int, float]) -> dict[Decimal, float]:
    """DER macro de 20% em toda a grade, menos nas posições informadas."""
    return {point: ders.get(i, 20.0) for i, point in enumerate(points)}


def test_same_rule_for_all_candidates():
    for points, default in GRIDS.values():
        choice = choose_parameter(curve(points, {2: 9.0, 8: 12.0}), default)

        assert choice.chosen == points[2]
        assert choice.extend == ()
        assert choice.reason == "menor DER macro"


def test_tie_prefers_default():
    points, default = GRIDS["A"]

    near = choose_parameter(curve(points, {1: 9.0, 6: 9.09}), default)
    assert near.chosen == points[6]
    assert near.reason.startswith("empate")

    # exatamente 0,1 ponto de diferença já não é empate
    assert choose_parameter(curve(points, {1: 10.0, 6: 10.1}), default).chosen == points[1]
    # mesma distância do padrão: menor DER; persistindo, o menor valor
    assert choose_parameter(curve(points, {3: 9.05, 7: 9.0}), default).chosen == points[7]
    assert choose_parameter(curve(points, {3: 9.0, 7: 9.0}), default).chosen == points[3]


def test_edge_extends_once():
    points, default = GRIDS["C"]

    low = choose_parameter(curve(points, {0: 9.0}), default)
    assert low.chosen == points[0]
    assert low.extend == (Decimal("0.18"), Decimal("0.22"), Decimal("0.26"))

    high = choose_parameter(curve(points, {10: 9.0}), default)
    assert high.extend == (Decimal("0.74"), Decimal("0.78"), Decimal("0.82"))

    bigger = curve(points, {0: 9.0}) | dict(zip(low.extend, (8.0, 8.5, 8.8), strict=True))
    again = choose_parameter(bigger, default, extended=True)
    assert again.chosen == Decimal("0.18")
    assert again.extend == ()


def test_calibration_rows_use_the_contract_grid_and_wait_for_extension():
    from scripts.diarization_eval.scoring.calibration import calibration_candidate

    grid = contracts.GRIDS["C"]
    per_recording = dict.fromkeys(contracts.CALIBRATION_RECORDINGS, 10.0)
    ders = {point: dict.fromkeys(per_recording, 20.0) for point in grid.points()}
    ders[grid.points()[0]] = per_recording
    row, pending = calibration_candidate("C", ders)
    assert row is None
    assert pending == ["0.18", "0.22", "0.26"]

    ders.update({point: dict.fromkeys(per_recording, 2.0) for point in pending})
    row, pending = calibration_candidate("C", ders)
    assert pending == []
    assert row["extended"] is True
    assert row["chosen"] == "0.26"
    assert row["curve"][0] == {"param": "0.18", "der": ders["0.18"], "macro": 2.0}
