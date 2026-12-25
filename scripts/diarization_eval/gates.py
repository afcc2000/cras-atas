"""Régua do estudo (plano, seção 4.9): funções puras sobre os dicionários da seção 4.10.

As contas usam o valor decimal gravado nos arquivos (Fraction do texto), sem arredondar e sem
erro de float na borda. No fim ficam a leitura dos arquivos publicados e o comando `gates`.
"""

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

from scripts.diarization_eval import contracts, privacy

BANDS = ("2", "3", "4", "5-8")
VARIANTS = ("A055", "Acal", "Bcal", "Ccal")
CANDIDATE_VARIANT = {"B": "Bcal", "C": "Ccal"}
FIXED_RECORDINGS = ("med-2a", "med-2b", "med-3a", "med-3b", "med-4a", "med-4b", "med-5", "med-6")
LONG_RECORDING = "ram-60"
OPTIONAL_RECORDINGS = ("ram-120", "estresse-10")
THREADS = 8
REPETITIONS = 3
QUALITY_KEYS = ("der", "miss", "false_alarm", "confusion", "jer", "word_accuracy", "turn_accuracy")
# Fatos que uma pessoa declara em declaracoes.json; os outros saem dos resultados.
DECLARATIONS = {
    "P1": ("commercial_license", "no_account_or_token"),
    "P2": ("no_new_telemetry",),
}
DECLARED_CANDIDATES = ("A", "B", "C")
# Etapas publicadas que a régua e o relatório leem; a E7 só aparece na tabela de falhas.
RUN_STAGES = ("E4", "E5", "E6", "E7")
OPTIONAL_STAGE = "E7"
P2_STAGES = ("E4", "E5", "E6")
WINDOWS_11_BUILD = 22000
REDUCED_RECORDING = "med-6b"
FULL_RECORDING = "med-8"
MEASUREMENT_SIZE = len(FIXED_RECORDINGS) + 1
MEASUREMENT_SET = "medicao"
REHEARSAL_SET = "ensaio"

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
    # Só para o relatório (plano 4.6). variante -> gravação -> valor:
    firsts: dict[str, dict[str, Fraction]]
    loads: dict[str, dict[str, Fraction]]
    peaks: dict[str, dict[str, int | None]]
    # variante -> (mediana de t_load_s, acréscimo de RAM) da gravação longa
    long_extra: dict[str, tuple]

    @property
    def full(self) -> bool:
        """As 9 de medição; o rascunho do ensaio tem só a gravação dele."""
        return len(self.recordings) == MEASUREMENT_SIZE


def _br(value: Fraction, places: int = 4) -> str:
    return f"{float(value):.{places}f}".replace(".", ",")


def exact(value: object) -> Fraction:
    return Fraction(str(value))


def flat_run(run: Mapping) -> dict:
    """Traz `spec` e `memory` do `RunResult` publicado (S1) para o nível do resultado.

    Uma execução que já veio achatada, como a do ensaio, passa igual.
    """
    return {**run, **run.get("spec", {}), **(run.get("memory") or {})}


def is_main_run(run: Mapping, draft: bool = False) -> bool:
    """Fora fica a E7 inteira (pela etapa, plano 4.3), além de 1 thread e dos opcionais.

    Fora do rascunho, a medição precisa ser de verdade e da etapa certa (plano 4.6):
    a `ram-60` vem da E6 e as outras da E5. O rascunho aceita o ensaio.
    """
    recording = run.get("recording")
    main = (
        run.get("stage") != OPTIONAL_STAGE
        and run.get("threads") == THREADS
        and recording not in OPTIONAL_RECORDINGS
    )
    if draft or not main:
        return main
    stage = "E6" if recording == LONG_RECORDING else "E5"
    return run.get("dry_run") is False and run.get("stage") == stage


def rehearsal_runs(runs: Iterable[Mapping]) -> list[Mapping]:
    """Execuções `ok` de ensaio em lugar de medição: não contam, mas explicam a falta."""
    return [
        r
        for r in runs
        if r["status"] == "ok" and r.get("dry_run") is not False and is_main_run(r, draft=True)
    ]


def _repetition(row: Mapping) -> tuple:
    return (row["variant"], row["recording"], row.get("repetition"))


def measurement_recordings(manifest: Mapping, draft: bool = False) -> tuple[str, ...]:
    """As gravações de `set: medicao`; no rascunho do ensaio, as do ensaio."""
    entries = manifest["recordings"]
    if draft:
        rehearsal = tuple(r["id"] for r in entries if r.get("set") == REHEARSAL_SET)
        if rehearsal:
            return rehearsal
    # O contrato exige `set`; num dicionário sem ele, vale o id.
    known = (*FIXED_RECORDINGS, FULL_RECORDING, REDUCED_RECORDING)
    declared = {
        r["id"]
        for r in entries
        if r.get("set", MEASUREMENT_SET if r["id"] in known else None) == MEASUREMENT_SET
    }
    last = REDUCED_RECORDING if REDUCED_RECORDING in declared else FULL_RECORDING
    study = (*FIXED_RECORDINGS, last)
    if not draft and declared != set(study):
        found = ", ".join(sorted(declared)) or "nenhuma"
        raise ValueError(f"gravações de medição do manifesto não são as do estudo: {found}")
    return study


def band_of(speakers: int) -> str:
    return str(speakers) if speakers < 5 else "5-8"


def band_summary(rows: Mapping[str, Mapping], key: str) -> tuple[dict, Fraction | None]:
    """Média por faixa e macro; sem as 4 faixas não há macro."""
    grouped: dict[str, list] = {}
    for row in rows.values():
        grouped.setdefault(band_of(row["speakers_true"]), []).append(row[key])
    bands = {
        b: sum(grouped[b]) / len(grouped[b])
        for b in BANDS
        if b in grouped and None not in grouped[b]
    }
    macro = sum(bands.values()) / len(BANDS) if len(bands) == len(BANDS) else None
    return bands, macro


def _median(values: Iterable[Fraction]) -> Fraction | None:
    values = list(values)
    return median(values) if values else None


def collect(
    *,
    manifest: Mapping,
    calibration: Mapping,
    scores: Mapping,
    runs: Iterable[Mapping],
    draft: bool = False,
) -> Study:
    """Junta os arquivos por rodada e gravação. Com `draft`, aceita estudo incompleto."""
    recordings = measurement_recordings(manifest, draft)
    needed = 1 if draft else REPETITIONS
    runs = [flat_run(r) for r in runs]
    ok_runs = [r for r in runs if r["status"] == "ok" and is_main_run(r, draft)]

    rehearsed = set() if draft else {_repetition(r) for r in rehearsal_runs(runs)}
    rehearsed -= {_repetition(r) for r in ok_runs}

    quality = {}
    times = {}
    long = {}
    firsts, loads, peaks, long_extra = {}, {}, {}, {}
    for variant in VARIANTS:
        quality[variant] = {}
        times[variant] = {}
        firsts[variant], loads[variant], peaks[variant] = {}, {}, {}
        for recording in recordings:
            rows = [
                r
                for r in scores["runs"]
                if (r["variant"], r["recording"]) == (variant, recording)
                and _repetition(r) not in rehearsed
            ]
            if len(rows) >= needed:
                # A pontuação do ensaio não tem acertos nem falantes: ficam sem dado.
                stats = {k: _median(exact(r[k]) for r in rows if k in r) for k in QUALITY_KEYS}
                stats["speaker_error"] = _median(
                    Fraction(abs(r["speakers_found"] - r["speakers_true"]))
                    for r in rows
                    if "speakers_found" in r
                )
                stats["speakers_true"] = rows[0].get(
                    "speakers_true", contracts.RECORDING_SPEAKERS.get(recording)
                )
                stats["total_s"] = median(exact(r.get("total_s", 0)) for r in rows)
                stats["speakers_found"] = _median(
                    exact(r["speakers_found"]) for r in rows if "speakers_found" in r
                )
                stats["der_range"] = (
                    min(exact(r["der"]) for r in rows),
                    max(exact(r["der"]) for r in rows),
                )
                quality[variant][recording] = stats

            done = [r for r in ok_runs if (r["variant"], r["recording"]) == (variant, recording)]
            # A primeira execução vale mesmo sem as 3 repetições.
            flagged = [r for r in done if r.get("first_of_session")]
            if flagged:
                first = min(flagged, key=lambda r: r.get("started_at_utc", ""))
                firsts[variant][recording] = _total(first)
            if len(done) >= needed:
                median_total = median(_total(r) for r in done)
                times[variant][recording] = (median_total, firsts[variant].get(recording))
                loads[variant][recording] = median(exact(r["t_load_s"]) for r in done)
                peaks[variant][recording] = _peak(done)

        done = [r for r in ok_runs if (r["variant"], r["recording"]) == (variant, LONG_RECORDING)]
        if done:
            peak = _peak(done)
            long[variant] = (median(_total(r) for r in done), peak)
            # acréscimo sobre a linha de base da mesma execução; no empate de pico, o maior
            increases = [
                peak - r["base_audio"]
                for r in done
                if peak is not None
                and r.get("peak_working_set") == peak
                and r.get("base_audio") is not None
            ]
            long_extra[variant] = (
                median(exact(r["t_load_s"]) for r in done),
                max(increases, default=None),
            )

    chosen = calibration.get("candidates", {}).get("A", {})
    acal_is_a055 = (
        not quality["Acal"]
        and not times["Acal"]
        and "chosen" in chosen
        and "default" in chosen  # a calibração de 2 pontos do ensaio não traz o padrão
        and Decimal(str(chosen["chosen"])) == Decimal(str(chosen["default"]))
    )
    if acal_is_a055:
        for table in (quality, times, long, firsts, loads, peaks, long_extra):
            if "A055" in table:
                table["Acal"] = table["A055"]

    durations = {r["id"]: exact(r["duration"]) for r in manifest["recordings"]}
    return Study(
        recordings,
        durations,
        quality,
        times,
        long,
        acal_is_a055,
        firsts,
        loads,
        peaks,
        long_extra,
    )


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

    `declarations` é o conteúdo de declaracoes.json; `inputs` são os SHA-256 das entradas.
    """
    runs = [flat_run(r) for r in runs]
    study = collect(
        manifest=manifest, calibration=calibration, scores=scores, runs=runs, draft=draft
    )
    ok_keys = {r["key"] for r in runs if r["status"] == "ok"}
    if not draft:
        # Só a falha que ficou sem resultado explica dado faltando.
        pending = [
            r
            for r in runs
            if r["status"] != "ok"
            and r["key"] not in ok_keys
            and r.get("dry_run") is False
            and is_main_run(r, draft=True)  # falha de qualquer etapa de E4 a E6 explica a falta
        ]
        rehearsed = {(r["variant"], r["recording"]) for r in rehearsal_runs(runs)}
        _require_complete(study, pending, rehearsed)
    declared = declared_facts(declarations)

    rows = []
    for candidate, variant in CANDIDATE_VARIANT.items():
        facts = {key: fact["value"] for key, fact in declared[candidate].items()}
        assets = [a for a in manifest["assets"] if candidate in candidates_of(a)]
        rows += [
            _license_gate(candidate, facts, assets),
            _operation_gate(
                candidate, facts, [r for r in runs if r["candidate"] == candidate], draft
            ),
            _download_gate(candidate, manifest["assets"], assets),
            _ram_gate(candidate, study, variant),
            _time_gate(candidate, study, variant),
            _rtf_gate(candidate, study, variant),
        ]
        for reference in ("A055", "Acal"):
            rows += _quality_gates(candidate, study, variant, reference)

    if not draft:
        _note_rehearsal(rows, {r["variant"] for r in rehearsal_runs(runs)})
    recommendation, highlights = _recommend(rows, study)
    return {
        "schema": 1,
        "inputs": dict(inputs or {}),
        "gates": rows,
        "recommendation": recommendation,
        "highlights": highlights,
    }


def _note_rehearsal(rows: list[dict], variants: set) -> None:
    """Diz por que a porta ficou sem número quando havia só execução de ensaio."""
    for row in rows:
        used = {CANDIDATE_VARIANT[row["candidate"]]}
        if row["gate"] == "P5" or row["gate"].startswith("Q"):
            used.add(row["reference"])
        if row["value"] is None and used & variants:
            row["note"] += "; há execução de ensaio (dry_run), que não conta"


def declared_facts(declarations: Mapping) -> dict[str, dict[str, Mapping]]:
    """Os fatos declarados de A, B e C. Fato ausente é erro de entrada, não reprovação."""
    candidates = declarations.get("candidates", {})
    facts = {}
    for candidate in DECLARED_CANDIDATES:
        facts[candidate] = {}
        for key in (k for keys in DECLARATIONS.values() for k in keys):
            fact = candidates.get(candidate, {}).get(key, {})
            if "value" not in fact or not (fact["value"] is None or type(fact["value"]) is bool):
                raise ValueError(f"declaração ausente: {candidate}.{key}")
            if fact["value"] is True and not _has_source(fact.get("evidence")):
                raise ValueError(f"declaração sem fonte: {candidate}.{key}")
            facts[candidate][key] = fact
    return facts


def _has_source(evidence: object) -> bool:
    return isinstance(evidence, list) and any(
        isinstance(text, str) and text.strip() for text in evidence
    )


def _total(run: Mapping) -> Fraction:
    return exact(run["t_load_s"]) + exact(run["t_proc_s"])


def _peak(runs: list) -> int | None:
    """Maior leitura de RAM entre as execuções; nulo quando nenhuma tem leitura."""
    return max(
        (r["peak_working_set"] for r in runs if r.get("peak_working_set") is not None),
        default=None,
    )


def candidates_of(asset: Mapping) -> tuple:
    value = asset["candidate"]
    return (value,) if isinstance(value, str) else tuple(value)


def _require_complete(study: Study, pending: list[Mapping], rehearsed: set) -> None:
    """Dado faltando sem falha registrada é erro de entrada, não reprovação."""
    for variant in VARIANTS:
        # A falha da Acal não explica o que falta na referência.
        if any(
            r["candidate"] == variant[0] and not (variant == "A055" and r["variant"] == "Acal")
            for r in pending
        ):
            continue
        missing = [
            r
            for r in study.recordings
            if r not in study.quality[variant] or r not in study.times[variant]
        ]
        if variant not in study.long and variant != "Acal":
            missing.append(LONG_RECORDING)
        missing = [r for r in missing if (variant, r) not in rehearsed]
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


def _declared_notes(gate, facts) -> list[str]:
    """Só `true` passa."""
    return [
        f"{'não confirmado' if facts[k] is None else 'declarado como falso'}: {k}"
        for k in DECLARATIONS[gate]
        if facts[k] is not True
    ]


def _license_gate(candidate, facts, assets) -> dict:
    checked = sum(1 for a in assets if a.get("sha256"))
    notes = _declared_notes("P1", facts)
    if unchecked := sorted(a["id"] for a in assets if not a.get("sha256")):
        notes.append(f"sem SHA-256 conferido: {', '.join(unchecked)}")
    passed = not notes and bool(assets)
    if not assets:
        notes.append("sem arquivos do candidato")
    if missing := sorted(a["id"] for a in assets if not a.get("author_hash")):
        notes.append(f"sem hash do autor: {', '.join(missing)}")
    return _row(candidate, "P1", checked, len(assets), passed, "; ".join(notes))


def _operation_gate(candidate, facts, runs, draft) -> dict:
    """Fatos medidos e declarados, mais a regra das falhas, sobre E4 a E6.

    O valor é o número de falhas que reprovam.
    """
    mine = [r for r in runs if r["stage"] in P2_STAGES]
    done = [r for r in mine if r["status"] == "ok" and (draft or r.get("dry_run") is False)]
    notes = _declared_notes("P2", facts)
    if not done:
        notes.append("sem execução ok em E4 a E6 para medir")
    else:
        if any(r.get("network_attempts") != 0 for r in done):
            notes.append("houve tentativa de rede (network_attempts)")
        if any(r.get("provider") != "cpu" for r in done):
            notes.append("execução fora da CPU (provider)")
        if any((r.get("windows_build") or 0) < WINDOWS_11_BUILD for r in done):
            notes.append(f"execução abaixo do Windows 11 (windows_build < {WINDOWS_11_BUILD})")

    failed = [r for r in mine if r["status"] != "ok" and r.get("dry_run") is False]
    ok_keys = {r["key"] for r in done}
    kinds = Counter(r["failure_kind"] for r in failed)
    against = [
        r
        for r in failed
        if r["failure_kind"] == "windows_block"
        or r["key"] not in ok_keys
        or kinds[r["failure_kind"]] > 1
    ]
    notes += sorted(
        {f"falhou ({r['failure_kind']}): {r.get('reason') or 'sem motivo'}" for r in against}
    )
    passed = not notes
    if failed:
        overcome = sum(r["key"] in ok_keys for r in failed)
        notes.append(f"falhas em E4 a E6: {len(failed)}, superadas: {overcome}")
    return _row(candidate, "P2", len(against), 0, passed, "; ".join(notes))


def _download_gate(candidate, all_assets, assets) -> dict:
    total = sum(a["bytes"] for a in assets)
    with_a = sum(a["bytes"] for a in all_assets if {"A", candidate}.intersection(candidates_of(a)))
    note = f"instalado ao lado de A: {with_a} bytes (informação)"
    if not assets:
        note = f"sem arquivos do candidato; {note}"
    return _row(candidate, "P3", total, DOWNLOAD_MAX, assets and total <= DOWNLOAD_MAX, note)


def _ram_gate(candidate, study, variant) -> dict:
    if variant not in study.long:
        return _row(candidate, "P4", None, RAM_MAX, False, "sem dados de ram-60")
    peak = study.long[variant][1]
    if peak is None:
        return _row(candidate, "P4", None, RAM_MAX, False, "sem leitura de RAM em ram-60")
    passed = peak <= RAM_MAX
    if (peak <= RAM_MAX_GIB) == passed:
        note = "com limite de 1,5 GiB o resultado não mudaria"
    else:
        note = "com limite de 1,5 GiB, passaria"
    return _row(candidate, "P4", peak, RAM_MAX, passed, note)


def _complete_times(study, variant) -> dict | None:
    times = study.times[variant]
    return times if study.full and all(r in times for r in study.recordings) else None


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
    ratios = [(times[r][0] / study.durations[r], r) for r in study.recordings]
    note = []
    long_rtf = None
    if variant in study.long:
        long_rtf = study.long[variant][0] / study.durations[LONG_RECORDING]
    # Na faixa 5-6, a gravação longa é a porta de tempo das muitas vozes (spec, D3).
    if REDUCED_RECORDING in study.recordings:
        if long_rtf is None:
            return _row(candidate, "P6", None, RTF_MAX, False, "sem dados de ram-60")
        ratios.append((long_rtf, LONG_RECORDING))
        note.append("faixa 5-6: ram-60 conta")
    worst, recording = max(ratios)
    note.insert(0, f"pior gravação: {recording}")
    if long_rtf is not None:
        note.append(f"RTF de ram-60: {_br(long_rtf)}")
    return _row(candidate, "P6", worst, RTF_MAX, worst <= RTF_MAX, "; ".join(note))


def _quality_gates(candidate, study, variant, reference) -> list[dict]:
    mine, base = study.quality[variant], study.quality[reference]
    note = "Acal usa o padrão: é a própria A055" if study.acal_is_a055 else ""
    if not study.full or not all(r in mine and r in base for r in study.recordings):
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
            f"só a A calibrada melhora: DER macro de {_br(calibrated, 2)}% na Acal contra "
            f"{_br(base, 2)}% na A055, {_br(base - calibrated, 2)} pp a menos. A recomendação "
            "da régua não muda; decisão à parte de @afcc2000."
        )
    if c_passes and failed_gates("C", "Acal"):
        highlights.append(
            "C passa contra A055 e não contra Acal. A recomendação da régua não muda; decisão "
            "à parte de @afcc2000."
        )
    for candidate in CANDIDATE_VARIANT:
        if failed_gates(candidate) == {"P5"}:
            highlights.append(
                f"{candidate} reprova só na P5 nas portas contra A055 (tempo acima de 2x a "
                "A055), com RTF dentro do limite. Decisão de @afcc2000."
            )
    return recommendation, highlights


class PublishedInputs:
    """Lê os resultados publicados e guarda o SHA-256 do texto de cada arquivo lido."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.hashes: dict[str, str] = {}

    def text(self, name: str) -> str:
        try:
            data = (self.folder / name).read_bytes()
        except FileNotFoundError as exc:
            raise contracts.UsageError(f"Falta publicar {name}.") from exc
        self.hashes[name] = contracts.text_sha256(data)
        return data.decode("utf-8")

    def json(self, name: str) -> dict:
        try:
            return json.loads(self.text(name))
        except ValueError as exc:
            raise contracts.IntegrityError(f"JSON inválido em {name}.") from exc

    def result(self, kind: str, name: str, document: dict | None = None) -> dict:
        document = self.json(name) if document is None else document
        try:
            contracts.validate_result(kind, document)
        except ValueError as exc:
            raise contracts.IntegrityError(f"Contrato inválido em {name}: {exc}") from exc
        return document

    def declarations(self) -> dict:
        """Fato ausente é pré-condição (saída 2), não quebra de integridade."""
        document = self.json("declaracoes.json")
        try:
            declared_facts(document)
        except ValueError as exc:
            raise contracts.UsageError(f"declaracoes.json: {exc}") from exc
        return self.result("declaracoes", "declaracoes.json", document)

    def runs(self) -> list[dict]:
        """Todas as tentativas publicadas, no formato gravado, conferidas pelo contrato."""
        runs = []
        for stage in RUN_STAGES:
            for candidate in contracts.CANDIDATES:
                name = f"execucoes/{stage}-{candidate}.json"
                if not (self.folder / name).is_file():
                    continue
                for row in self.result("execucoes", name)["runs"]:
                    try:
                        spec = contracts.RunResult.from_dict(row).spec
                    except (TypeError, ValueError, KeyError) as exc:
                        raise contracts.IntegrityError(
                            f"Execução inválida em {name}: {exc}"
                        ) from exc
                    if (spec.stage, spec.candidate) != (stage, candidate):
                        raise contracts.IntegrityError(f"Execução em arquivo incorreto: {name}.")
                    runs.append(row)
        if not runs:
            raise contracts.UsageError("Falta publicar as execuções (execucoes/).")
        return runs


def load_study(inputs: PublishedInputs) -> dict:
    """Os argumentos de `evaluate`, lidos da pasta publicada."""
    return {
        "manifest": inputs.result("manifesto", "manifesto.json"),
        "calibration": inputs.result("calibracao", "calibracao.json"),
        "scores": inputs.result("pontuacao", "pontuacao.json"),
        "runs": inputs.runs(),
        "declarations": inputs.declarations(),
    }


def current_ruler(study: Mapping, inputs: PublishedInputs) -> dict:
    """O conteúdo de regua.json para os arquivos lidos."""
    try:
        return evaluate(**study, inputs=inputs.hashes)
    except ValueError as exc:
        raise contracts.UsageError(f"Régua não calculada: {exc}") from exc


def write_published(path: Path, text: str) -> None:
    """Grava por cima só depois de a trava de dados pessoais aceitar o texto."""
    with NamedTemporaryFile(dir=path.parent, suffix=path.suffix, delete=False) as temp:
        partial = Path(temp.name)
    try:
        partial.write_bytes(text.encode("utf-8"))
        privacy.ensure_publishable([partial])
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def cmd_gates(_args: object) -> int:
    folder = contracts.RESULTS_DIR
    inputs = PublishedInputs(folder)
    ruler = current_ruler(load_study(inputs), inputs)
    contracts.validate_result("regua", ruler)
    text = json.dumps(ruler, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    write_published(folder / "regua.json", text)
    print(f"Régua gravada em regua.json. Recomendação: {ruler['recommendation']}.")
    return 0
