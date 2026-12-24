"""Régua do estudo (plano, seção 4.9): funções puras sobre os dicionários da seção 4.10.

As contas usam o valor decimal gravado nos arquivos (Fraction do texto), sem arredondar e sem
erro de float na borda. Onde a régua admite duas leituras que dão resultados diferentes, a função
para com AmbiguousRuler em vez de escolher uma.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from statistics import median

BANDS = ("2", "3", "4", "5-8")
VARIANTS = ("A055", "Acal", "Bcal", "Ccal")
CANDIDATE_VARIANT = {"B": "Bcal", "C": "Ccal"}
FIXED_RECORDINGS = ("med-2a", "med-2b", "med-3a", "med-3b", "med-4a", "med-4b", "med-5", "med-6")
LONG_RECORDING = "ram-60"
OPTIONAL_RECORDINGS = ("ram-120", "estresse-10")
THREADS = 8
REPETITIONS = 3
QUALITY_KEYS = ("der", "miss", "false_alarm", "confusion", "jer", "word_accuracy", "turn_accuracy")
DECLARATIONS = {
    "P1": ("commercial_license", "no_account_or_token"),
    "P2": ("offline", "cpu_only", "windows_11", "no_new_telemetry"),
}

DOWNLOAD_MAX = 150_000_000
RAM_MAX = 1_500_000_000
RAM_MAX_GIB = 1_610_612_736  # 1,5 GiB, só para o aviso no relatório
TIME_RATIO_MAX = 2
RTF_MAX = Fraction(1, 2)
DER_ABSOLUTE_MIN = 3
DER_RELATIVE_MIN = Fraction(1, 5)
DER_RELATIVE_NEEDS_ABSOLUTE = 1
BAND_REGRESSION_MAX = 1
ACCURACY_MACRO_DROP_MAX = 1
ACCURACY_BAND_DROP_MAX = 2
NEMOTRON_ADVANTAGE_MIN = 2

KEEP = "manter a stack atual"
THRESHOLD = "ajustar o limiar, não trocar o embedding"
EMBEDDING = "trocar só o embedding (TitaNet-Large)"
NEMOTRON = "avaliar o Nemotron como motor opcional no seletor, nunca padrão"


class AmbiguousRuler(ValueError):
    """A régua não diz qual leitura vale; a decisão é de quem a aprovou."""


@dataclass
class Study:
    recordings: tuple[str, ...]
    durations: dict[str, Fraction]
    # variante -> gravação -> métrica -> mediana das repetições
    quality: dict[str, dict[str, dict]]
    # variante -> gravação -> (mediana de t_load_s + t_proc_s, primeira execução ou None)
    times: dict[str, dict[str, tuple]]
    # variante -> (mediana do tempo, pico de RAM em bytes) da gravação longa
    long: dict[str, tuple]
    acal_is_a055: bool


def _br(value: Fraction, places: int = 4) -> str:
    return f"{float(value):.{places}f}".replace(".", ",")


def exact(value: object) -> Fraction:
    return Fraction(str(value))


def is_main_run(run: Mapping) -> bool:
    """Fora ficam os extras da E7: 1 thread, número de falantes informado e opcionais."""
    return (
        run.get("threads") == THREADS
        and run.get("expected_speakers") is None
        and run.get("recording") not in OPTIONAL_RECORDINGS
    )


def measurement_recordings(manifest: Mapping) -> tuple[str, ...]:
    reduced = any(r["id"] == "med-6b" for r in manifest["recordings"])
    return (*FIXED_RECORDINGS, "med-6b" if reduced else "med-8")


def band_of(speakers: int) -> str:
    return str(speakers) if speakers < 5 else "5-8"


def band_summary(rows: Mapping[str, Mapping], key: str) -> tuple[dict, Fraction | None]:
    """Média por faixa e macro; sem as 4 faixas não há macro."""
    grouped: dict[str, list] = {}
    for row in rows.values():
        grouped.setdefault(band_of(row["speakers_true"]), []).append(row[key])
    bands = {b: sum(grouped[b]) / len(grouped[b]) for b in BANDS if b in grouped}
    macro = sum(bands.values()) / len(BANDS) if len(bands) == len(BANDS) else None
    return bands, macro


def collect(
    *,
    manifest: Mapping,
    calibration: Mapping,
    scores: Mapping,
    runs: Iterable[Mapping],
    draft: bool = False,
) -> Study:
    """Junta os arquivos por rodada e gravação. Com `draft`, aceita estudo incompleto."""
    recordings = measurement_recordings(manifest)
    needed = 1 if draft else REPETITIONS
    ok_runs = [r for r in runs if r["status"] == "ok" and is_main_run(r)]

    quality = {}
    times = {}
    long = {}
    for variant in VARIANTS:
        quality[variant] = {}
        times[variant] = {}
        for recording in recordings:
            rows = [
                r for r in scores["runs"] if (r["variant"], r["recording"]) == (variant, recording)
            ]
            if len(rows) >= needed:
                stats = {k: median(exact(r[k]) for r in rows if k in r) for k in QUALITY_KEYS}
                stats["speaker_error"] = median(
                    Fraction(abs(r["speakers_found"] - r["speakers_true"])) for r in rows
                )
                stats["speakers_true"] = rows[0]["speakers_true"]
                stats["speakers_found"] = median(exact(r["speakers_found"]) for r in rows)
                stats["der_range"] = (
                    min(exact(r["der"]) for r in rows),
                    max(exact(r["der"]) for r in rows),
                )
                quality[variant][recording] = stats

            done = [r for r in ok_runs if (r["variant"], r["recording"]) == (variant, recording)]
            if len(done) >= needed:
                totals = {r["repetition"]: _total(r) for r in done}
                times[variant][recording] = (median(totals.values()), totals.get(1))

        done = [r for r in ok_runs if (r["variant"], r["recording"]) == (variant, LONG_RECORDING)]
        if done:
            long[variant] = (
                median(_total(r) for r in done),
                max(r["peak_working_set"] for r in done),
            )

    chosen = calibration.get("A", {})
    acal_is_a055 = (
        not quality["Acal"]
        and not times["Acal"]
        and "chosen" in chosen
        and Decimal(str(chosen["chosen"])) == Decimal(str(chosen["default"]))
    )
    if acal_is_a055:
        for table in (quality, times, long):
            if "A055" in table:
                table["Acal"] = table["A055"]

    durations = {r["id"]: exact(r["duration"]) for r in manifest["recordings"]}
    return Study(recordings, durations, quality, times, long, acal_is_a055)


def evaluate(
    *,
    manifest: Mapping,
    calibration: Mapping,
    scores: Mapping,
    runs: Iterable[Mapping],
    declarations: Mapping,
    inputs: Mapping | None = None,
    draft: bool = False,
) -> dict:
    """Devolve o conteúdo de regua.json.

    `declarations` traz, por candidato, os fatos de P1 e P2 que os arquivos da seção 4.10 não
    têm; `inputs` são os SHA-256 das entradas.
    """
    runs = list(runs)
    study = collect(
        manifest=manifest, calibration=calibration, scores=scores, runs=runs, draft=draft
    )
    failed = [r for r in runs if r["status"] != "ok" and is_main_run(r)]
    if not draft:
        _require_complete(study, {r["candidate"] for r in failed})
    ok_keys = {r["key"] for r in runs if r["status"] == "ok"}

    rows = []
    for candidate, variant in CANDIDATE_VARIANT.items():
        declared = declarations.get(candidate, {})
        for key in (k for keys in DECLARATIONS.values() for k in keys):
            if not isinstance(declared.get(key), bool):
                raise ValueError(f"declaração ausente: {candidate}.{key}")
        assets = [a for a in manifest["assets"] if candidate in candidates_of(a)]
        mine = [r for r in failed if r["candidate"] == candidate]
        rows += [
            _license_gate(candidate, declared, assets),
            _operation_gate(candidate, declared, mine, ok_keys),
            _download_gate(candidate, manifest["assets"], assets),
            _ram_gate(candidate, study, variant),
            _time_gate(candidate, study, variant),
            _rtf_gate(candidate, study, variant),
        ]
        for reference in ("A055", "Acal"):
            rows += _quality_gates(candidate, study, variant, reference)

    recommendation, highlights = _recommend(rows, study)
    return {
        "schema": 1,
        "inputs": dict(inputs or {}),
        "gates": rows,
        "recommendation": recommendation,
        "highlights": highlights,
    }


def _total(run: Mapping) -> Fraction:
    return exact(run["t_load_s"]) + exact(run["t_proc_s"])


def candidates_of(asset: Mapping) -> tuple:
    value = asset["candidate"]
    return (value,) if isinstance(value, str) else tuple(value)


def _require_complete(study: Study, failed_candidates: set) -> None:
    """Dado faltando sem falha registrada é erro de entrada, não reprovação."""
    for variant in VARIANTS:
        candidate = variant[0]
        if variant != "A055" and candidate in failed_candidates:
            continue
        missing = [
            r
            for r in study.recordings
            if r not in study.quality[variant] or r not in study.times[variant]
        ]
        if variant not in study.long and variant != "Acal":
            missing.append(LONG_RECORDING)
        if missing:
            raise ValueError(f"estudo incompleto em {variant}: {', '.join(missing)}")


def _row(candidate, gate, value, limit, passed, note="", reference="A055") -> dict:
    return {
        "candidate": candidate,
        "gate": gate,
        "value": float(value) if isinstance(value, Fraction) else value,
        "limit": float(limit) if isinstance(limit, Fraction) else limit,
        "reference": reference,
        "passed": bool(passed),
        "note": note,
    }


def _license_gate(candidate, declared, assets) -> dict:
    checked = sum(1 for a in assets if a.get("sha256"))
    notes = [f"declarado como falso: {k}" for k in DECLARATIONS["P1"] if not declared[k]]
    if unchecked := sorted(a["id"] for a in assets if not a.get("sha256")):
        notes.append(f"sem SHA-256 conferido: {', '.join(unchecked)}")
    passed = not notes and bool(assets)
    if missing := sorted(a["id"] for a in assets if not a.get("author_hash")):
        notes.append(f"sem hash do autor: {', '.join(missing)}")
    return _row(candidate, "P1", checked, len(assets), passed, "; ".join(notes))


def _operation_gate(candidate, declared, failed, ok_keys) -> dict:
    notes = [f"declarado como falso: {k}" for k in DECLARATIONS["P2"] if not declared[k]]
    pending = [r for r in failed if r["key"] not in ok_keys]
    notes += sorted({f"falhou: {r.get('reason') or 'sem motivo'}" for r in pending})
    if not notes and failed:
        raise AmbiguousRuler(
            f"P2 de {candidate}: há falha que depois rodou bem numa retomada. A régua diz que "
            "'bloqueio ou erro reprova' e não diz se uma falha superada conta."
        )
    return _row(candidate, "P2", len(pending), 0, not notes, "; ".join(notes))


def _download_gate(candidate, all_assets, assets) -> dict:
    total = sum(a["bytes"] for a in assets)
    with_a = sum(a["bytes"] for a in all_assets if {"A", candidate}.intersection(candidates_of(a)))
    note = f"instalado ao lado de A: {with_a} bytes (informação)"
    return _row(candidate, "P3", total, DOWNLOAD_MAX, assets and total <= DOWNLOAD_MAX, note)


def _ram_gate(candidate, study, variant) -> dict:
    if variant not in study.long:
        return _row(candidate, "P4", None, RAM_MAX, False, "sem dados de ram-60")
    peak = study.long[variant][1]
    passed = peak <= RAM_MAX
    if (peak <= RAM_MAX_GIB) == passed:
        note = "com limite de 1,5 GiB o resultado não mudaria"
    else:
        note = "com limite de 1,5 GiB, passaria"
    return _row(candidate, "P4", peak, RAM_MAX, passed, note)


def _complete_times(study, variant) -> dict | None:
    times = study.times[variant]
    return times if all(r in times for r in study.recordings) else None


def _time_gate(candidate, study, variant) -> dict:
    mine = _complete_times(study, variant)
    base = _complete_times(study, "A055")
    if mine is None or base is None:
        return _row(candidate, "P5", None, None, False, "sem dados das 9 gravações")
    total = sum(mine[r][0] for r in study.recordings)
    limit = TIME_RATIO_MAX * sum(base[r][0] for r in study.recordings)
    note = "soma em segundos das medianas; limite de 2x a A055"
    return _row(candidate, "P5", total, limit, total <= limit, note)


def _rtf_gate(candidate, study, variant) -> dict:
    times = _complete_times(study, variant)
    if times is None:
        return _row(candidate, "P6", None, RTF_MAX, False, "sem dados das 9 gravações")
    worst, recording = max((times[r][0] / study.durations[r], r) for r in study.recordings)
    passed = worst <= RTF_MAX
    note = f"pior das 9: {recording}"
    if variant in study.long:
        long_rtf = study.long[variant][0] / study.durations[LONG_RECORDING]
        note += f"; RTF de ram-60: {_br(long_rtf)}"
        if passed and long_rtf > RTF_MAX:
            raise AmbiguousRuler(
                f"P6 de {candidate}: as 9 gravações passam e ram-60 não. A régua diz 'pior "
                "gravação' e não diz se ram-60 entra."
            )
    return _row(candidate, "P6", worst, RTF_MAX, passed, note)


def _quality_gates(candidate, study, variant, reference) -> list[dict]:
    mine, base = study.quality[variant], study.quality[reference]
    note = "Acal usa o padrão: é a própria A055" if study.acal_is_a055 else ""
    if not all(r in mine and r in base for r in study.recordings):
        return [
            _row(candidate, g, None, None, False, "sem dados das 9 gravações", reference)
            for g in ("Q1", "Q2", "Q3", "Q4", "Q5")
        ]

    def pair(key):
        mine_bands, mine_macro = band_summary(mine, key)
        base_bands, base_macro = band_summary(base, key)
        if mine_macro is None or base_macro is None:
            raise ValueError("faixa sem gravação nas 9 de medição")
        return mine_bands, mine_macro, base_bands, base_macro

    def row(gate, value, limit, passed, extra=""):
        text = "; ".join(t for t in (extra, note if reference == "Acal" else "") if t)
        return _row(candidate, gate, value, limit, passed, text, reference)

    bands, macro, base_bands, base_macro = pair("der")
    drop = base_macro - macro
    relative = f"redução relativa de {_br(100 * drop / base_macro, 2)}%" if base_macro else ""
    q1 = drop >= DER_ABSOLUTE_MIN or (
        drop >= DER_RELATIVE_NEEDS_ABSOLUTE and drop >= DER_RELATIVE_MIN * base_macro
    )
    worse = max(bands[b] - base_bands[b] for b in BANDS)
    rows = [
        row("Q1", drop, DER_ABSOLUTE_MIN, q1, relative),
        row("Q2", worse, BAND_REGRESSION_MAX, worse <= BAND_REGRESSION_MAX, "pior faixa, em pp"),
    ]

    _, errors, _, base_errors = pair("speaker_error")
    rows.append(row("Q3", errors, base_errors, errors <= base_errors, "erro médio de falantes"))

    for gate, key in (("Q4", "word_accuracy"), ("Q5", "turn_accuracy")):
        bands, macro, base_bands, base_macro = pair(key)
        drop = base_macro - macro
        band_drop = max(base_bands[b] - bands[b] for b in BANDS)
        passed = drop <= ACCURACY_MACRO_DROP_MAX and band_drop <= ACCURACY_BAND_DROP_MAX
        direction = "melhora" if drop < 0 else "piora" if drop > 0 else "igual"
        extra = f"{direction}; pior queda numa faixa: {_br(band_drop)} pp (limite 2,0)"
        rows.append(row(gate, drop, ACCURACY_MACRO_DROP_MAX, passed, extra))
    return rows


def _recommend(rows: list[dict], study: Study) -> tuple[str, list[str]]:
    def failed_gates(candidate, reference="A055"):
        return {
            r["gate"]
            for r in rows
            if r["candidate"] == candidate
            and not r["passed"]
            and r["reference"] == (reference if r["gate"].startswith("Q") else "A055")
        }

    def der_macro(variant):
        macro = None
        if all(r in study.quality[variant] for r in study.recordings):
            macro = band_summary(study.quality[variant], "der")[1]
        return macro

    b_passes = not failed_gates("B")
    c_passes = not failed_gates("C")

    second = None
    if b_passes:
        second = THRESHOLD if failed_gates("B", "Acal") else EMBEDDING

    if c_passes and (
        not b_passes or der_macro("Bcal") - der_macro("Ccal") >= NEMOTRON_ADVANTAGE_MIN
    ):
        recommendation = NEMOTRON if second is None else f"{NEMOTRON}; segunda opção: {second}"
    else:
        recommendation = second or KEEP

    highlights = []
    base, calibrated = der_macro("A055"), der_macro("Acal")
    if not b_passes and not c_passes and None not in (base, calibrated) and calibrated < base:
        highlights.append(
            f"só a A calibrada melhora: DER macro cai {_br(base - calibrated, 2)} pp em "
            "relação à A055. A recomendação da régua não muda; decisão à parte de @afcc2000."
        )
    if c_passes and failed_gates("C", "Acal"):
        highlights.append(
            "C passa contra A055 e não contra Acal. A recomendação da régua não muda; decisão "
            "à parte de @afcc2000."
        )
    for candidate in CANDIDATE_VARIANT:
        if failed_gates(candidate) == {"P5"}:
            highlights.append(
                f"{candidate} reprova só na P5 (tempo acima de 2x a A055), com RTF dentro do "
                "limite. Decisão de @afcc2000."
            )
    return recommendation, highlights
