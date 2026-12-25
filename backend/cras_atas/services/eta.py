"""Estimativa de término do processamento (RF-06, ADR-0011).

Função pura: não consulta banco nem relógio. O worker entrega as amostras (razão
`tempo de processamento / duração do áudio` dos últimos jobs concluídos com o mesmo
modelo), a duração do áudio atual e o tempo já gasto sem `preparing_model`.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from cras_atas.schemas import EtaState, MeetingEtaOut, MeetingStatus

MIN_SAMPLES = 2
MAX_SAMPLES = 10
MIN_SAMPLE_DURATION_SEC = 60.0

_TERMINAL = frozenset({MeetingStatus.COMPLETED, MeetingStatus.FAILED})


def compute_eta(
    status: MeetingStatus,
    ratios: Sequence[float],
    duration_sec: float | None,
    elapsed_sec: float,
) -> MeetingEtaOut | None:
    """Aplica a tabela de regras do plan.md §4.2, na ordem; a primeira que casa vence."""
    if status in _TERMINAL:
        return None
    if status == MeetingStatus.RECEIVED:
        return MeetingEtaOut(state=EtaState.QUEUED)
    if status == MeetingStatus.PREPARING_MODEL:
        return MeetingEtaOut(state=EtaState.PREPARING_MODEL)
    if len(ratios) < MIN_SAMPLES:
        return MeetingEtaOut(state=EtaState.LEARNING)
    if duration_sec is None or duration_sec <= 0:
        return MeetingEtaOut(state=EtaState.MEASURING)
    remaining = statistics.median(ratios) * duration_sec - elapsed_sec
    if remaining > 0:
        return MeetingEtaOut(state=EtaState.ESTIMATED, remaining_sec=max(1, math.ceil(remaining)))
    return MeetingEtaOut(state=EtaState.OVERRUN)
