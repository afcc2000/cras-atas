"""Erro de número de falantes, médias por faixa de vozes, macro e micro (spec, D6)."""

from collections.abc import Iterable, Mapping
from statistics import fmean

BANDS = ("2", "3", "4", "5-8")


def band_of(speakers: int) -> str | None:
    """Faixa da gravação; None acima de 8 vozes (estresse, fora da média)."""
    if speakers < 2:
        raise ValueError(f"gravação com {speakers} voz: o mínimo do estudo é 2")
    if speakers > 8:
        return None
    return str(speakers) if speakers < 5 else "5-8"


def speaker_count_error(speakers_true: int, speakers_found: int) -> int:
    return abs(speakers_found - speakers_true)


def band_means(values: Iterable[tuple[int, float]]) -> dict[str, float]:
    """Recebe (vozes reais, valor) por gravação e devolve a média de cada faixa."""
    grouped: dict[str, list[float]] = {}
    for speakers, value in values:
        if band := band_of(speakers):
            grouped.setdefault(band, []).append(value)
    return {band: fmean(grouped[band]) for band in BANDS if band in grouped}


def macro_mean(bands: Mapping[str, float]) -> float:
    """Média das 4 faixas; nunca calcula com faixa faltando."""
    if missing := [band for band in BANDS if band not in bands]:
        raise ValueError(f"faixa sem gravação: {', '.join(missing)}")
    return fmean(bands[band] for band in BANDS)


def micro_der(recordings: Iterable[Mapping[str, float]]) -> float:
    """DER ponderada pelo tempo de fala, só como apoio."""
    rows = list(recordings)
    errors = sum(r["miss_s"] + r["false_alarm_s"] + r["confusion_s"] for r in rows)
    return 100 * errors / sum(r["total_s"] for r in rows)
