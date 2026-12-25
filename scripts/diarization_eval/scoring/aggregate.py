"""Erro de número de falantes, médias por faixa de vozes, macro e micro (spec, D6)."""

from collections.abc import Iterable, Mapping
from statistics import fmean, median

from scripts.diarization_eval import contracts

BANDS = contracts.BANDS
REPETITIONS = 3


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
    """Linha sem as 3 repetições tem valores nulos e anula tudo o que a inclui."""
    bands: dict[str, dict] = {}
    for band in BANDS:
        mine = [row for row in rows if band_of(row["speakers_true"]) == band]
        if mine:
            bands[band] = {
                field: None if any(row[field] is None for row in mine)
                else fmean(row[field] for row in mine)
                for field in QUALITY_FIELDS
            }
    macro = {}
    for field in QUALITY_FIELDS:
        values = {band: means[field] for band, means in bands.items() if means[field] is not None}
        macro[field] = macro_mean(values) if len(values) == len(BANDS) else None
    micro = None
    if all(row["der"] is not None for row in rows) and sum(row["total_s"] for row in rows):
        # a mediana da DER, e não a dos componentes, que podem vir de repetições diferentes
        micro = micro_der(
            {"miss": row["der"] * row["total_s"] / 100, "false_alarm": 0.0,
             "confusion": 0.0, "total_s": row["total_s"]}
            for row in rows
        )
    return {"bands": bands, "macro": macro, "micro": micro}


def _seconds(run: Mapping) -> float | None:
    load, proc = run["t_load_s"], run["t_proc_s"]
    return None if load is None or proc is None else load + proc


def variant_summary(rows: Iterable[dict], recordings: Mapping, variant: str) -> dict:
    """Resumos da rodada pelas regras da seção 4.6 do plano."""
    # as gravações de medição aparecem sempre; as outras, só com execução
    grouped: dict[str, list[dict]] = {
        name: [] for name, entry in recordings.items() if entry["set"] == "medicao"
    }
    for row in rows:
        if row["variant"] == variant and row["standard"]:
            grouped.setdefault(row["recording"], []).append(row)
    measured, long_der = [], {}
    time, rtf, ram, repetitions = {}, {}, {}, {}
    for recording, runs in grouped.items():
        entry = recordings[recording]
        measurement = entry["set"] == "medicao"
        complete = len(runs) >= (REPETITIONS if measurement else 1)
        seconds = [_seconds(run) for run in runs]
        median_s = median(seconds) if complete and None not in seconds else None
        first = min(
            (run for run in runs if run["first_of_session"] and _seconds(run) is not None),
            key=lambda run: run.get("started_at_utc", ""),
            default=None,
        )
        time[recording] = {
            "median_s": median_s,
            "first_s": None if first is None else _seconds(first),
        }
        rtf[recording] = None if median_s is None else median_s / entry["duration"]
        peaks = [
            run["memory"]["peak_working_set"] for run in runs
            if run["memory"]["peak_working_set"] is not None
        ]
        ram[recording] = max(peaks) if complete and peaks else None
        ders = [run["der"] for run in runs]
        repetitions[recording] = {
            "count": len(ders),
            "der_median": median(ders) if complete else None,
            "der_range": max(ders) - min(ders) if complete else None,
        }
        if not measurement:
            long_der[recording] = median(ders)
            continue
        speakers = contracts.RECORDING_SPEAKERS[recording]
        row = {
            field: median(run[field] for run in runs) if complete else None
            for field in ("der", "jer", "word_accuracy", "turn_accuracy")
        }
        row["speaker_error"] = median(
            speaker_count_error(run["speakers_true"], run["speakers_found"]) for run in runs
        ) if complete else None
        row["total_s"] = median(run["total_s"] for run in runs) if complete else 0.0
        row["speakers_true"] = speakers
        row["has_supertonic"] = entry["supertonic_share"] > 0
        measured.append(row)
    measured_times = [
        time[name]["median_s"] for name, entry in recordings.items() if entry["set"] == "medicao"
    ]
    return {
        **_quality(measured),
        "with_supertonic": _quality([row for row in measured if row["has_supertonic"]]),
        "without_supertonic": _quality([row for row in measured if not row["has_supertonic"]]),
        "time": {
            "recordings": time,
            "sum_s": None if None in measured_times else sum(measured_times),
        },
        "rtf": rtf,
        "ram": ram,
        "repetitions": repetitions,
        "der_outside_measurement": long_der,
    }
