"""Erro de número de falantes, médias por faixa de vozes, macro e micro (spec, D6)."""

from collections.abc import Iterable, Mapping
from statistics import fmean, median

from scripts.diarization_eval import contracts

BANDS = contracts.BANDS


def band_of(speakers: int) -> str | None:
    """Faixa da gravação; None acima de 8 vozes (estresse, fora da média)."""
    if speakers < 2:
        raise ValueError(f"gravação com {speakers} voz: o mínimo do estudo é 2")
    return contracts.band_for(speakers)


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
    errors = sum(r["miss"] + r["false_alarm"] + r["confusion"] for r in rows)
    return 100 * errors / sum(r["total_s"] for r in rows)


QUALITY_FIELDS = ("der", "jer", "word_accuracy", "turn_accuracy", "speaker_error")


def _quality(rows: list[dict]) -> dict:
    bands = {
        field: band_means((row["speakers_true"], row[field]) for row in rows)
        for field in QUALITY_FIELDS
    }
    return {
        "bands": {band: {field: values[band] for field, values in bands.items()}
                  for band in BANDS if band in bands["der"]},
        "macro": {field: macro_mean(values) if len(values) == len(BANDS) else None
                  for field, values in bands.items()},
        "micro": micro_der(rows) if sum(row["total_s"] for row in rows) else None,
    }


def variant_summary(rows: Iterable[dict], recordings: Mapping, variant: str) -> dict:
    """Medianas por gravação antes de agregar as faixas; RAM e extras ficam à parte."""
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        if row["variant"] == variant and row["standard"]:
            grouped.setdefault(row["recording"], []).append(row)
    measured, long_der = [], {}
    time, rtf, ram, repetitions = {}, {}, {}, {}
    for recording, runs in grouped.items():
        entry = recordings[recording]
        total = [
            run["t_load_s"] + run["t_proc_s"] for run in runs
            if run["t_load_s"] is not None and run["t_proc_s"] is not None
        ]
        if total:
            time[recording] = {
                "median_s": median(total),
                "first_s": next(
                    (run["t_load_s"] + run["t_proc_s"] for run in runs
                     if run["first_of_session"] and run["t_load_s"] is not None
                     and run["t_proc_s"] is not None), None,
                ),
            }
            rtf[recording] = median(total) / entry["duration"]
        peaks = [
            run["memory"]["peak_working_set"] for run in runs
            if run["memory"]["peak_working_set"] is not None
        ]
        if peaks:
            ram[recording] = max(peaks)
        ders = [run["der"] for run in runs]
        repetitions[recording] = {
            "count": len(ders), "der_median": median(ders), "der_range": max(ders) - min(ders),
        }
        if entry["set"] != "medicao":
            long_der[recording] = median(ders)
            continue
        fields = ("der", "jer", "word_accuracy", "turn_accuracy",
                  "miss", "false_alarm", "confusion", "total_s")
        measured.append({
            **{field: median(run[field] for run in runs) for field in fields},
            "speakers_true": runs[0]["speakers_true"],
            "speaker_error": median(
                speaker_count_error(run["speakers_true"], run["speakers_found"]) for run in runs
            ),
            "has_supertonic": entry["supertonic_share"] > 0,
        })
    return {
        **_quality(measured),
        "with_supertonic": _quality([row for row in measured if row["has_supertonic"]]),
        "without_supertonic": _quality([row for row in measured if not row["has_supertonic"]]),
        "time": {
            "recordings": time,
            "sum_s": sum(t["median_s"] for name, t in time.items()
                         if recordings[name]["set"] == "medicao"),
        },
        "rtf": rtf,
        "ram": ram,
        "repetitions": repetitions,
        "der_outside_measurement": long_der,
    }
