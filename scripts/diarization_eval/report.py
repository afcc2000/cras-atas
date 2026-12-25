"""Relatório do estudo (spec, D9): função pura que monta o Markdown a partir dos dicionários.

Sem data, hora ou caminho local no texto: os mesmos dados geram o mesmo relatório, que é o que
`report --check` compara. Os números são arredondados só aqui. No fim fica o comando `report`.
"""

from collections.abc import Iterable, Mapping
from fractions import Fraction

from scripts.diarization_eval import contracts, gates

NO_DATA = "sem dado"

CANDIDATES = (
    ("A", "stack atual: pyannote segmentation 3.0 int8 + TitaNet-Small (sherpa-onnx)"),
    ("B", "mesma segmentação com o embedding TitaNet-Large"),
    ("C", "Nemotron 3 Diarization, export ONNX int8 de terceiro (joosthel)"),
)
VARIANT_NAMES = (
    ("A055", "A com o limiar 0,55, como no app: a referência da régua"),
    ("Acal", "A com o parâmetro calibrado"),
    ("Bcal", "B calibrada"),
    ("Ccal", "C calibrada"),
)
GATE_NAMES = (
    ("P1", "licença e proveniência (arquivos com SHA-256 conferido)"),
    ("P2", "operação offline, em CPU, no Windows 11 (falhas que reprovam)"),
    ("P3", "download, em bytes"),
    ("P4", "pico de RAM em ram-60, em bytes"),
    ("P5", "tempo somado das 9 gravações, em segundos"),
    ("P6", "pior RTF"),
    ("Q1", "queda da DER macro, em pontos percentuais; vale também 20% relativos com 1,0"),
    ("Q2", "pior piora de DER numa faixa, em pontos percentuais"),
    ("Q3", "erro médio do número de falantes (limite: o da referência)"),
    ("Q4", "queda do acerto por palavra na macro, em pontos percentuais"),
    ("Q5", "queda do acerto por turno na macro, em pontos percentuais"),
)
PROTOCOL = (
    "DER principal com collar de ±0,25 s em cada fronteira e sobreposição contada.",
    "Média por faixa e macro das 4 faixas; a DER micro é só apoio.",
    "3 repetições, cada uma num processo novo, com 8 threads; vale a mediana.",
    "RAM é o pico do processo inteiro na gravação longa `ram-60`, de 60 a 65 min.",
    "Cada candidato calibra um parâmetro, em gravações separadas, com a mesma regra: menor DER "
    "macro; diferença abaixo de 0,1 ponto é empate e vence o mais perto do padrão; ponta da "
    "grade cresce 3 pontos uma vez.",
)
LIMITATIONS = (
    "Os roteiros são frases soltas, sem diálogo coerente; a mesma voz repete frases dentro de "
    "turnos diferentes; `ram-60` e `ram-120` reaproveitam um banco curto de falas.",
    "Nenhuma porta muda por isso: A, B e C recebem o mesmo áudio, as palavras são transcritas "
    "uma vez só para todos, e `ram-60` mede custo, com a DER fora das médias. O áudio é mais "
    "fácil que uma reunião real, então DER e acertos não preveem o uso real, e a diferença "
    "entre candidatos pode sair menor.",
    "Áudio sintético não representa sala real, celular na mesa, reverberação nem a fala "
    "sobreposta de uma reunião de verdade.",
    "Os números valem para este corpus e este PC; benchmarks publicados não são medida nossa.",
    "C é uma conversão de terceiro, não oficial e não endossada pela NVIDIA.",
    "Cache frio é aproximado pela primeira execução; o cache do Windows não foi limpo.",
    "O export do Nemotron do sherpa-onnx (C') só entra com versão publicada e licença "
    "confirmada; se não entrou, fica como próximo passo.",
    "A segunda conta não é totalmente independente: quem escreveu a leitura dos arquivos e os "
    "resumos já tinha lido parte da primeira. Os resumos foram conferidos por casos feitos à "
    "mão e por uma conta à parte do QA.",
)
ATTRIBUTIONS = (
    "Voz `edresson` (Piper pt_BR): dataset sob CC BY 4.0.",
    "WeSpeaker VoxCeleb (checagem de vozes): CC BY 4.0.",
    "TitaNet-Large (NVIDIA): CC BY 4.0 pelo cartão da Hugging Face; o NGC cita a licença do "
    "NeMo Toolkit (Apache-2.0). Não confirmado qual vale para o ONNX usado.",
    "Nemotron 3 Diarization (export de C): OpenMDW 1.1.",
    "Supertonic 3: pesos sob BigScience OpenRAIL-M.",
    "O estudo não redistribui modelos; quem redistribuir leva junto as cópias das licenças.",
)


def render_report(
    *,
    manifest: Mapping,
    calibration: Mapping,
    scores: Mapping,
    runs: Iterable[Mapping],
    ruler: Mapping,
    check: Mapping,
    declarations: Mapping,
    voice_check: Mapping | None = None,
    official_count: str = "scoring",
    final: bool = True,
) -> str:
    """O relatório final recusa ensaio, conferência reprovada e fato sem conferência do QA."""
    runs = [gates.flat_run(r) for r in runs]
    declared = gates.declared_facts(declarations)
    if final:
        if any(r.get("dry_run") is not False for r in runs):
            raise ValueError("há execução de ensaio (dry_run): o relatório final não sai")
        items = check.get("items") or []
        if not items or any(i.get("ok") is not True for i in items):
            raise ValueError("conferência ausente ou reprovada: o relatório final não sai")
        unchecked = [
            f"{candidate}.{key}"
            for candidate, facts in declared.items()
            for key, fact in facts.items()
            if not fact.get("checked_by")
        ]
        if unchecked:
            raise ValueError(f"declaração sem conferência do QA: {', '.join(unchecked)}")

    study = gates.collect(
        manifest=manifest, calibration=calibration, scores=scores, runs=runs, draft=not final
    )
    out = ["# Avaliação de diarização (separação de vozes): relatório", ""]
    if not final:
        out += ["> **RASCUNHO:** dados incompletos ou de ensaio. Não serve para decidir.", ""]
    out += _warnings(study, ruler, official_count, runs, not final)
    out += _recommendation(ruler)
    out += _ruler(ruler)
    out += _declared(declared)
    out += _recordings(study, scores)
    out += _bands(study)
    out += _supertonic(study, manifest)
    out += _cost(study, manifest)
    out += _calibration(calibration)
    out += _corpus(manifest, voice_check)
    out += _files(manifest, runs)
    out += _failures(runs)
    out += ["## Limitações", "", *(f"- {t}" for t in LIMITATIONS), ""]
    out += ["## Atribuições", "", *(f"- {t}" for t in ATTRIBUTIONS), ""]
    out += ["A adoção é decisão do André."]
    return "\n".join(out) + "\n"


def _clean(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "/")


def _num(value, places: int = 2) -> str:
    if value is None:
        return NO_DATA
    return f"{float(value):.{places}f}".replace(".", ",")


def _bytes(value) -> str:
    return NO_DATA if value is None else str(value)


def _table(header: Iterable[str], rows: Iterable[Iterable[str]]) -> list[str]:
    header = list(header)
    lines = ["| " + " | ".join(header) + " |", "|" + " --- |" * len(header)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return [*lines, ""]


def _all_first(study, runs, draft) -> list[str]:
    """Gravações em que todas as repetições são marcadas como primeira da sessão."""
    found = []
    for variant in gates.VARIANTS:
        for recording in study.recordings:
            mine = [
                r
                for r in runs
                if (r["variant"], r["recording"]) == (variant, recording)
                and r["status"] == "ok"
                and gates.is_main_run(r, draft)
            ]
            if len(mine) >= gates.REPETITIONS and all(r.get("first_of_session") for r in mine):
                found.append(f"{recording} ({variant})")
    return found


def _warnings(study, ruler, official_count, runs, draft) -> list[str]:
    out = ["## Leia antes", ""]
    out += [f"- **Destaque:** {text}" for text in ruler["highlights"]]
    out.append(
        "- Resultados em áudio sintético: não prometem o desempenho no áudio real do produto."
    )
    speakers = [row["speakers_true"] for table in study.quality.values() for row in table.values()]
    if study.full and speakers and max(speakers) < 7:
        out.append("- Faltaram vozes distintas: a faixa 5-8 virou 5-6; 7 e 8 não foram medidas.")
    if official_count == "crosscheck":
        out.append(
            "- **Desvio declarado:** a conta oficial é a da conferência (`crosscheck.py`), que "
            "deixa de ser independente; o QA confere uma amostra à mão."
        )
    if first := _all_first(study, runs, draft):
        out.append(
            "- As 3 repetições foram a primeira execução da sessão, então a mediana do tempo "
            f"também é de primeira execução: {', '.join(first)}."
        )
    return [*out, ""]


def _recommendation(ruler) -> list[str]:
    out = ["## Recomendação", "", f"**{ruler['recommendation']}**", ""]
    for candidate, variant in gates.CANDIDATE_VARIANT.items():
        failed = [
            r["gate"]
            for r in ruler["gates"]
            if r["candidate"] == candidate and r["reference"] == "A055" and not r["passed"]
        ]
        verdict = f"reprova em {', '.join(failed)}" if failed else "passa em todas as portas"
        out.append(f"- **{candidate}** ({variant}), contra A055: {verdict}.")
    out += ["", "Pergunta: qual opção separa melhor as vozes, a que custo e com qual licença.", ""]
    out += _table(("Candidato", "O que é"), CANDIDATES)
    return out + _table(("Rodada", "O que é"), VARIANT_NAMES)


def _gate_number(row: Mapping, field: str) -> str:
    value, limit = row["value"], row["limit"]
    if value is None or limit is None:
        return _num(row[field])
    if row["gate"] in ("P1", "P2", "P3", "P4"):
        return str(row[field])
    places = 4 if row["gate"] == "P6" else 2
    # Se o arredondamento esconder de que lado do limite ficou, mostra o número inteiro.
    if value != limit and _num(value, places) == _num(limit, places):
        return str(row[field]).replace(".", ",")
    return _num(row[field], places)


def _ruler(ruler) -> list[str]:
    def verdict(row):
        return "passa" if row["passed"] else "**falha**"

    out = ["## Régua porta a porta", ""]
    out += _table(("Porta", "O que mede"), GATE_NAMES)
    out += _table(
        ("Candidato", "Porta", "Referência", "Valor", "Limite", "Resultado", "Observação"),
        (
            (
                row["candidate"],
                row["gate"],
                row["reference"],
                _gate_number(row, "value"),
                _gate_number(row, "limit"),
                verdict(row),
                _clean(row["note"]),
            )
            for row in ruler["gates"]
        ),
    )
    by_key = {(r["candidate"], r["gate"], r["reference"]): r for r in ruler["gates"]}
    out += ["### Contra A055 e contra Acal, lado a lado", ""]
    return out + _table(
        ("Candidato", "Porta", "Contra A055", "Contra Acal"),
        (
            (
                candidate,
                gate,
                *(
                    f"{_gate_number(row, 'value')} ({verdict(row)})"
                    for row in (by_key[candidate, gate, ref] for ref in ("A055", "Acal"))
                ),
            )
            for candidate, gate, ref in by_key
            if ref == "A055" and gate.startswith("Q")
        ),
    )


def _declared(declared) -> list[str]:
    values = {True: "sim", False: "não", None: "não confirmado"}
    note = (
        "P1 e P2 também usam fatos medidos nos resultados. `network_attempts` conta só a rede "
        "aberta pelo Python do worker e não enxerga a de código nativo; por isso a telemetria é "
        "declarada."
    )
    rows = (
        (
            candidate,
            key,
            values[fact["value"]],
            _clean("; ".join(fact.get("evidence") or []) or NO_DATA),
            _clean(fact.get("filled_by") or NO_DATA),
            _clean(fact.get("checked_by") or NO_DATA),
            _clean(fact.get("date") or NO_DATA),
        )
        for candidate, facts in declared.items()
        for key, fact in facts.items()
    )
    header = ("Candidato", "Fato", "Valor", "Fonte", "Preenchido por", "Conferido por", "Data")
    return ["## Fatos de P1 e P2", "", note, "", *_table(header, rows)]


def _recordings(study, scores) -> list[str]:
    rows = []
    for recording in study.recordings:
        for variant in gates.VARIANTS:
            stats = study.quality[variant].get(recording)
            time = study.times[variant].get(recording, (None,))[0]
            first = study.firsts[variant].get(recording)
            load = study.loads[variant].get(recording)
            peak = study.peaks[variant].get(recording)
            rtf = None if time is None else time / study.durations[recording]
            if stats is None:
                cells = [NO_DATA] * 8
            else:
                low, high = stats["der_range"]
                der = _num(stats["der"])
                if low != high:
                    der += f" (varia {_num(low)} a {_num(high)})"
                cells = [
                    der,
                    _num(stats["miss"]),
                    _num(stats["false_alarm"]),
                    _num(stats["confusion"]),
                    _num(stats["jer"]),
                    _num(stats["word_accuracy"]),
                    _num(stats["turn_accuracy"]),
                    f"{stats['speakers_true']} / {_num(stats['speakers_found'], 0)}",
                ]
            speakers = NO_DATA if stats is None else str(stats["speakers_true"])
            rows.append(
                [
                    recording,
                    speakers,
                    variant,
                    *cells,
                    _num(time),
                    _num(first),
                    _num(rtf, 4),
                    _num(load),
                    _bytes(peak),
                ]
            )
    header = (
        "Gravação",
        "Vozes",
        "Rodada",
        "DER (%)",
        "Miss (s)",
        "Alarme falso (s)",
        "Confusão (s)",
        "JER (%)",
        "Acerto palavra (%)",
        "Acerto turno (%)",
        "Falantes (real / achado)",
        "Tempo (s)",
        "1ª execução (s)",
        "RTF",
        "Carga (s)",
        "Pico de RAM (bytes)",
    )
    note = "O RTF inclui a carga do modelo; a coluna Carga é a mediana de t_load_s."
    return ["## Resultado por gravação", "", note, "", *_table(header, rows)]


def _micro_der(table, recordings) -> Fraction | None:
    """Mediana da DER de cada gravação, com o tempo de fala como peso; sem dado, nulo."""
    if len(recordings) != gates.MEASUREMENT_SIZE or not all(r in table for r in recordings):
        return None
    total = sum(table[r]["total_s"] for r in recordings)
    if not total:
        return None
    return sum(table[r]["der"] * table[r]["total_s"] for r in recordings) / total


def _bands(study) -> list[str]:
    out = ["## Resumo por faixa", ""]
    metrics = (
        ("DER (%)", "der"),
        ("JER (%)", "jer"),
        ("Acerto por palavra (%)", "word_accuracy"),
        ("Acerto por turno (%)", "turn_accuracy"),
        ("Erro do número de falantes", "speaker_error"),
    )
    for title, key in metrics:
        rows = []
        for variant in gates.VARIANTS:
            table = study.quality[variant]
            bands, macro = gates.band_summary(table, key)
            # uma gravação sem dado anula a faixa dela e a macro, nunca a média do que sobrou
            for recording in study.recordings:
                if recording not in table:
                    bands.pop(gates.band_of(contracts.RECORDING_SPEAKERS[recording]), None)
            complete = all(r in table for r in study.recordings)
            row = [variant, *(_num(bands.get(b)) for b in gates.BANDS)]
            row.append(_num(macro if complete else None))
            if key == "der":
                row.append(_num(_micro_der(table, study.recordings)))
            rows.append(row)
        header = ["Rodada", *gates.BANDS, "Macro"] + (["Micro"] if key == "der" else [])
        out += [f"### {title}", "", *_table(header, rows)]
    return out


def _supertonic(study, manifest) -> list[str]:
    share = {r["id"]: r.get("supertonic_share") for r in manifest["recordings"]}
    rows = []
    for variant in gates.VARIANTS:
        row = [variant]
        table = study.quality[variant]
        for used in (True, False):
            group = [
                recording
                for recording in study.recordings
                if share.get(recording) is not None and (share[recording] > 0) is used
            ]
            complete = group and all(r in table for r in group)
            mean = sum(table[r]["der"] for r in group) / len(group) if complete else None
            row += [_num(mean), str(len(group))]
        rows.append(row)
    header = ("Rodada", "DER com (%)", "Gravações com", "DER sem (%)", "Gravações sem")
    note = "Média simples das gravações de cada grupo (não é a macro por faixa)."
    return ["## Com e sem Supertonic", "", note, "", *_table(header, rows)]


def _size(manifest, candidate, field) -> str:
    values = [a.get(field) for a in manifest["assets"] if candidate in gates.candidates_of(a)]
    return NO_DATA if not values or None in values else str(sum(values))


def _cost(study, manifest) -> list[str]:
    rows = []
    for variant in gates.VARIANTS:
        times = study.times[variant]
        complete = study.full and all(r in times for r in study.recordings)
        total = sum(times[r][0] for r in study.recordings) if complete else None
        worst = (
            max(times[r][0] / study.durations[r] for r in study.recordings) if complete else None
        )
        long_time, peak = study.long.get(variant, (None, None))
        long_load, increase = study.long_extra.get(variant, (None, None))
        long_duration = study.durations.get(gates.LONG_RECORDING)
        long_rtf = None if long_time is None else long_time / long_duration
        rows.append(
            (
                variant,
                _num(total),
                _num(worst, 4),
                _num(long_time),
                _num(long_rtf, 4),
                _num(long_load),
                _bytes(peak),
                _bytes(increase),
                _size(manifest, variant[0], "bytes"),
                _size(manifest, variant[0], "installed_bytes"),
                _size(manifest, variant[0], "installed_files"),
            )
        )
    header = (
        "Rodada",
        "Tempo das 9 (s)",
        "Pior RTF",
        "ram-60 (s)",
        "RTF de ram-60",
        "Carga de ram-60 (s)",
        "Pico de RAM (bytes)",
        "Acréscimo de RAM (bytes)",
        "Download (bytes)",
        "Em disco (bytes)",
        "Arquivos em disco",
    )
    note = (
        "Tempo e RTF incluem a carga do modelo. Disco é o depois de extrair; é informação, "
        "não porta."
    )
    return ["## Tempo, memória e download", "", note, "", *_table(header, rows)]


def _calibration(calibration) -> list[str]:
    out = ["## Calibração", ""]
    for candidate, _ in CANDIDATES:
        data = calibration.get("candidates", {}).get(candidate)
        out += [f"### Calibração do candidato {candidate}", ""]
        if not data or "curve" not in data:  # o ensaio só grava o ponto escolhido
            out += ["Sem calibração.", ""]
            continue
        recordings = sorted({name for point in data["curve"] for name in point["der"]})
        rows = []
        for point in data["curve"]:
            chosen = str(point["param"]) == str(data["chosen"])
            label = f"{point['param']} (escolhido)" if chosen else str(point["param"])
            per_recording = (_num(point["der"].get(name)) for name in recordings)
            rows.append((label, _num(point["macro"]), *per_recording))
        header = ("Parâmetro", "DER macro (%)", *(f"{name} (%)" for name in recordings))
        out += _table(header, rows)
        grew = "sim" if data["extended"] else "não"
        out += [
            f"Padrão: {data['default']}. Grade ampliada: {grew}. "
            f"Motivo da escolha: {_clean(data['reason'])}.",
            "",
        ]
    return out


def _corpus(manifest, voice_check) -> list[str]:
    def cell(item, key):
        value = item.get(key)
        if value is None:
            return NO_DATA
        if key in ("duration", "overlap", "supertonic_share"):
            return _num(value)
        if isinstance(value, list):
            value = ", ".join(map(str, value))
        return _clean(value)

    out = ["## Corpus e protocolo", "", *(f"- {t}" for t in PROTOCOL), ""]
    out += _table(
        (
            "Gravação",
            "Vozes",
            "Duração (s)",
            "Sobreposição",
            "Parte Supertonic",
            "SHA-256 do WAV",
            "SHA-256 do RTTM",
            "SHA-256 do gabarito",
            "SHA-256 do roteiro",
        ),
        (
            [
                cell(r, key)
                for key in (
                    "id",
                    "voices",
                    "duration",
                    "overlap",
                    "supertonic_share",
                    "wav_sha256",
                    "rttm_sha256",
                    "turns_sha256",
                    "script_sha256",
                )
            ]
            for r in sorted(manifest["recordings"], key=lambda r: r["id"])
        ),
    )
    out += _table(
        ("Voz", "Origem", "Licença", "Posição de entrada"),
        (
            [cell(v, key) for key in ("id", "source", "license", "position")]
            for v in sorted(manifest["voices"], key=lambda v: v["position"])
        ),
    )
    if voice_check is None:
        return [*out, "Matriz de vozes: não informada.", ""]
    out += _table(
        ("Voz", "WER (%)", "F0 mediano (Hz)"),
        (
            (_clean(v["id"]), _num(v["wer"]), _num(v["f0_hz"]))
            for v in sorted(voice_check["voices"], key=lambda v: v["id"])
        ),
    )
    return out + _table(
        ("Voz 1", "Voz 2", "AUC"),
        (
            (_clean(p["a"]), _clean(p["b"]), _num(p["auc"], 4))
            for p in sorted(voice_check["pairs"], key=lambda p: (p["a"], p["b"]))
        ),
    )


def _files(manifest, runs) -> list[str]:
    out = ["## Arquivos, licenças e versões", ""]
    out += _table(
        ("Arquivo", "Candidato", "Bytes", "SHA-256", "Hash do autor", "Licença", "Origem"),
        (
            (
                _clean(a["id"]),
                ", ".join(gates.candidates_of(a)),
                str(a["bytes"]),
                _clean(a.get("sha256") or NO_DATA),
                "sim" if a.get("author_hash") else "não",
                _clean(a["license"]),
                _clean(a["url"]),
            )
            for a in sorted(manifest["assets"], key=lambda a: a["id"])
        ),
    )
    versions: dict[str, set] = {}
    plans = set()
    for run in runs:
        for name, version in (run.get("versions") or {}).items():
            versions.setdefault(name, set()).add(str(version))
        if run.get("power_plan"):
            plans.add(_clean(run["power_plan"]))
    out += [f"- {name}: {', '.join(sorted(versions[name]))}" for name in sorted(versions)]
    if not versions:
        out.append("- Versões: não informadas.")
    out.append(f"- Plano de energia: {', '.join(sorted(plans)) or 'não informado'}.")
    out.append("- PC de referência: o descrito no intent e na ADR-0002.")
    return [*out, ""]


def _failures(runs) -> list[str]:
    ok_keys = {r["key"] for r in runs if r["status"] == "ok"}
    failed = sorted(
        (
            _clean(r["candidate"]),
            _clean(r["stage"]),
            _clean(r["variant"]),
            _clean(r["recording"]),
            str(r["repetition"]),
            str(r["attempt"]),
            _clean(r["failure_kind"]),
            _clean(r.get("reason") or "sem motivo"),
            "sim" if r["key"] in ok_keys else "não",
        )
        for r in runs
        if r["status"] != "ok"
    )
    if not failed:
        return ["## Falhas", "", "Nenhuma falha registrada.", ""]
    header = (
        "Candidato",
        "Etapa",
        "Rodada",
        "Gravação",
        "Repetição",
        "Tentativa",
        "Tipo",
        "Motivo",
        "Superada",
    )
    return ["## Falhas", "", *_table(header, failed)]


def cmd_report(args: object) -> int:
    """Grava relatorio.md; com `--check`, só compara o versionado com o regerado."""
    folder = contracts.RESULTS_DIR
    inputs = gates.PublishedInputs(folder)
    study = gates.load_study(inputs)
    ruler = gates.current_ruler(study, inputs)
    if inputs.result("regua", "regua.json") != ruler:
        raise contracts.IntegrityError("regua.json não confere com as entradas: rode `gates`.")
    voice_check = None
    if (folder / "vozes.json").is_file():
        voice_check = inputs.result("vozes", "vozes.json")
    check = inputs.result("conferencia", "conferencia.json")
    try:
        text = render_report(**study, ruler=ruler, check=check, voice_check=voice_check)
    except ValueError as exc:
        raise contracts.UsageError(f"Relatório não gerado: {exc}") from exc
    path = folder / "relatorio.md"
    if not args.check:
        gates.write_published(path, text)
        print("Relatório gravado em relatorio.md.")
        return 0
    published = inputs.text("relatorio.md")
    if contracts.text_sha256(published) != contracts.text_sha256(text):
        raise contracts.IntegrityError("relatorio.md difere do regerado.")
    print("relatorio.md é idêntico ao regerado.")
    return 0
