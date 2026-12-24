"""Escolha do parâmetro, a mesma para A, B e C (plan.md, seção 4.6; spec, D5)."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

TIE_POINTS = 0.1  # pontos percentuais
EXTENSION = 3


@dataclass(frozen=True)
class Choice:
    chosen: Decimal
    reason: str
    extend: tuple[Decimal, ...] = ()  # pontos a rodar antes de escolher de novo


def choose_parameter(
    curve: Mapping[Decimal, float], default: Decimal, *, extended: bool = False
) -> Choice:
    """`curve` é parâmetro -> DER macro das gravações de calibração.

    A grade cresce uma vez só: ao escolher de novo, passe `extended=True`.
    """
    points = sorted(curve)
    if len(points) < 2:
        raise ValueError("a curva precisa de pelo menos 2 pontos")
    best = min(curve.values())
    # o arredondamento impede que o erro binário transforme 0,1 exato em empate
    tied = [p for p in points if round(curve[p] - best, 9) < TIE_POINTS]
    chosen = min(tied, key=lambda p: (abs(p - default), curve[p], p))
    reason = (
        "menor DER macro"
        if len(tied) == 1
        else "empate a menos de 0,1 ponto: o mais perto do padrão"
    )

    extend: tuple[Decimal, ...] = ()
    if not extended and chosen in (points[0], points[-1]):
        step = points[0] - points[1] if chosen == points[0] else points[-1] - points[-2]
        extend = tuple(sorted(chosen + step * k for k in range(1, EXTENSION + 1)))
    return Choice(chosen, reason, extend)
