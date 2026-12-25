"""CA-DIAR-07 e CA-DIAR-08: o relatório (spec, D9). Todos os dados aqui são fictícios."""

import ast
import json
from pathlib import Path

import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import contracts, gates, integrity, privacy, rehearsal, report
from scripts.diarization_eval.tests.test_diar_gates import (
    _execution,
    _p5,
    build_study,
    gate,
    make_pass,
    published,
    set_score,
)

CHECK_OK = {
    "schema": 1,
    "items": [{"item": "der", "official": 20.0, "checked": 20.0, "difference": 0.0, "ok": True}],
}


def render(study=None, **options):
    study = study or build_study()
    ruler = gates.evaluate(**study, draft=options.get("final") is False)
    options.setdefault("check", CHECK_OK)
    return report.render_report(
        manifest=study["manifest"],
        calibration=study["calibration"],
        scores=study["scores"],
        runs=study["runs"],
        ruler=ruler,
        declarations=study["declarations"],
        **options,
    )


def test_report_has_the_full_curve():
    study = build_study()
    text = render(study)
    for candidate in ("A", "B", "C"):
        section = text.split(f"### Calibração do candidato {candidate}")[1].split("\n###")[0]
        for point in study["calibration"]["candidates"][candidate]["curve"]:
            assert f"| {point['param']}" in section
        chosen = study["calibration"]["candidates"][candidate]["chosen"]
        assert f"| {chosen} (escolhido) |" in section


def test_report_has_every_gate_with_its_number():
    study = build_study()
    make_pass(study, "Bcal")
    ruler = gates.evaluate(**study)
    text = render(study)
    section = text.split("## Régua porta a porta")[1].split("\n## ")[0]
    for row in ruler["gates"]:
        assert row["value"] is not None
        line = f"| {row['candidate']} | {row['gate']} | {row['reference']} |"
        (found,) = [x for x in section.splitlines() if x.startswith(line)]
        assert ("| passa |" if row["passed"] else "| **falha** |") in found
    assert "| B | Q1 | A055 | 5,00 |" in section


def test_rounding_never_hides_why_a_gate_failed():
    study = build_study()
    set_score(study, "Bcal", "der", 17.001)
    section = render(study).split("## Régua porta a porta")[1]
    assert "| B | Q1 | A055 | 2,999 |" in section


def test_final_report_refuses_dry_run_or_failed_check():
    study = build_study()
    study["runs"][0]["dry_run"] = True
    with pytest.raises(ValueError, match="ensaio"):
        render(study)
    del study["runs"][0]["dry_run"]
    with pytest.raises(ValueError, match="ensaio"):
        render(study)
    assert "RASCUNHO" in render(study, final=False)
    failed = {"schema": 1, "items": [{**CHECK_OK["items"][0], "ok": False}]}
    with pytest.raises(ValueError, match="conferência"):
        render(check=failed)
    with pytest.raises(ValueError, match="conferência"):
        render(check={"schema": 1, "items": []})
    assert "RASCUNHO" not in render()
    study = build_study()
    study["declarations"]["candidates"]["A"]["commercial_license"]["checked_by"] = None
    with pytest.raises(ValueError, match=r"A\.commercial_license"):
        render(study)
    assert "RASCUNHO" in render(study, final=False)


def test_report_opens_with_highlights_and_ends_with_the_owner():
    study = build_study()
    set_score(study, "Acal", "der", 19.5)
    text = render(study)
    assert text.index("só a A calibrada melhora") < text.index("## Régua porta a porta")
    assert text.index("áudio sintético") < text.index("## Régua porta a porta")
    assert text.rstrip().endswith("A adoção é decisão do André.")
    assert "**manter a stack atual**" in text


def test_report_is_the_same_for_the_same_data():
    study = build_study()
    first = render(study)
    study["scores"]["runs"].reverse()
    study["runs"].reverse()
    study["manifest"]["assets"].reverse()
    study["manifest"]["recordings"].reverse()
    assert render(study) == first


def test_report_has_the_tables_the_spec_asks_for():
    study = build_study()
    study["manifest"]["recordings"][0]["supertonic_share"] = 0.5
    text = render(study)
    for heading in (
        "## Recomendação",
        "## Resultado por gravação",
        "## Resumo por faixa",
        "## Com e sem Supertonic",
        "## Tempo, memória e download",
        "## Calibração",
        "## Corpus",
        "## Arquivos, licenças e versões",
        "## Limitações",
        "## Atribuições",
    ):
        assert heading in text, heading
    assert "| med-8 | 8 | Ccal |" in text
    for name in ("segmentacao", "titanet-small", "titanet-large", "nemotron"):
        assert name in text
    assert "0" * 64 in text
    assert "CC BY 4.0" in text and "OpenMDW 1.1" in text and "OpenRAIL-M" in text


def test_missing_voice_matrix_is_said_and_given_matrix_is_shown():
    assert "Matriz de vozes: não informada" in render()
    voice_check = {
        "voices": [{"id": "V01", "wer": 4.5, "f0_hz": 180.0}],
        "pairs": [{"a": "V01", "b": "V02", "auc": 0.97}],
    }
    text = render(voice_check=voice_check)
    assert "| V01 | 4,50 | 180,00 |" in text
    assert "| V01 | V02 | 0,9700 |" in text


def test_reduced_band_is_declared():
    assert "virou 5-6" not in render()
    study = build_study()
    for row in study["scores"]["runs"]:
        if row["recording"] == "med-8":
            row["recording"], row["speakers_true"], row["speakers_found"] = "med-6b", 6, 6
    for run in study["runs"]:
        if run["recording"] == "med-8":
            run["recording"] = "med-6b"
    study["manifest"]["recordings"][8] = {"id": "med-6b", "duration": 360.0, "voices": 6}
    assert "a faixa 5-8 virou 5-6" in render(study)


def test_report_lists_failures_and_disk():
    study = build_study()
    study["runs"] = [r for r in study["runs"] if r["variant"] != "Ccal"]
    study["scores"]["runs"] = [r for r in study["scores"]["runs"] if r["variant"] != "Ccal"]
    base = {**study["runs"][0], "status": "falhou"}
    blocked = {
        **base,
        "candidate": "C",
        "variant": "Ccal",
        "key": "Ccal-med-2a-1",
        "failure_kind": "windows_block",
        "reason": "bloqueado | pelo\nWindows",
    }
    overcome = {**base, "stage": "E7", "failure_kind": "crash", "reason": "caiu", "attempt": 1}
    study["runs"] += [blocked, overcome]
    text = render(study)

    section = text.split("## Falhas")[1].split("\n## ")[0]
    assert (
        "| C | E5 | Ccal | med-2a | 1 | 1 | windows_block | bloqueado / pelo Windows | não |"
        in section
    )
    assert "| A | E7 | A055 | med-2a | 1 | 1 | crash | caiu | sim |" in section
    assert "sem dado" in text

    # download, em disco e arquivos de A: segmentação e TitaNet-Small
    cost = text.split("## Tempo, memória e download")[1].split("\n## ")[0]
    (row,) = [line for line in cost.splitlines() if line.startswith("| A055 |")]
    assert row.endswith("| 47000000 | 49000000 | 4 |")


def test_report_lists_the_declared_facts_and_the_network_limit():
    study = build_study()
    study["declarations"]["candidates"]["C"]["no_new_telemetry"]["value"] = None
    section = render(study).split("## Fatos de P1 e P2")[1].split("\n## ")[0]
    assert "código nativo" in section
    assert (
        "| C | no_new_telemetry | não confirmado | https://example.invalid/fonte | Dev-1 | QA |"
        in section
    )


def test_report_declares_corpus_limits():
    section = render().split("## Limitações")[1].split("\n## ")[0]
    for text in (
        "frases soltas, sem diálogo coerente",
        "a mesma voz repete frases dentro de turnos diferentes",
        "`ram-60` e `ram-120` reaproveitam um banco curto de falas",
        "a diferença entre candidatos pode sair menor",
    ):
        assert text in section, text


def test_report_shows_the_groundtruth_hash():
    study = build_study()
    study["manifest"]["recordings"][0]["turns_sha256"] = "f" * 64
    text = render(study)
    assert "SHA-256 do gabarito" in text
    assert "f" * 64 in text


def published_documents(study=None):
    """O estudo fictício como os arquivos de `Docs/avaliacoes/diarizacao/` (plano 4.10)."""
    study = study or build_study()
    study["runs"] = [published(run) for run in study["runs"]]
    manifest = {**study["manifest"], "inputs": {}}
    for entry in manifest["recordings"]:
        entry.update(
            set="ram" if entry["id"] == "ram-60" else "medicao",
            overlap=10.0,
            wav_sha256="1" * 64,
            rttm_sha256="4" * 64,
            turns_sha256="5" * 64,
            script_sha256="6" * 64,
        )
    rows = [
        {**dict.fromkeys(contracts.SCORE_RUN_FIELDS, 0), **row, "mapping": {}}
        for row in study["scores"]["runs"]
    ]
    documents = {
        "manifesto.json": manifest,
        "calibracao.json": {**study["calibration"], "inputs": {}},
        "pontuacao.json": {"schema": 1, "inputs": {}, "runs": rows, "summary": {}},
        "declaracoes.json": {**study["declarations"], "inputs": {}},
        "conferencia.json": {**CHECK_OK, "inputs": {}},
    }
    for run in study["runs"]:
        stage, candidate = run["spec"]["stage"], run["spec"]["candidate"]
        document = documents.setdefault(
            f"execucoes/{stage}-{candidate}.json",
            {"schema": 1, "inputs": {}, "stage": stage, "candidate": candidate, "runs": []},
        )
        document["runs"].append(run)
    return documents


@pytest.fixture
def publish_study(tmp_path, monkeypatch):
    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path)

    def write(documents=None):
        for name, document in (documents or published_documents()).items():
            (tmp_path / name).parent.mkdir(exist_ok=True)
            (tmp_path / name).write_text(json.dumps(document), encoding="utf-8")
        return tmp_path

    return write


def test_cli_writes_ruler_and_report_then_checks_them(publish_study, capsys):
    folder = publish_study()
    assert cli.main(["gates"]) == 0
    ruler = json.loads((folder / "regua.json").read_text(encoding="utf-8"))
    contracts.validate_result("regua", ruler)
    assert "execucoes/E6-B.json" in ruler["inputs"]
    assert cli.main(["report", "--check"]) == 2  # ainda não há relatório
    assert cli.main(["report"]) == 0
    text = (folder / "relatorio.md").read_bytes()
    assert b"A ado" in text and b"RASCUNHO" not in text
    assert cli.main(["report", "--check"]) == 0
    # o Git troca o fim de linha no Windows: a comparação ignora
    (folder / "relatorio.md").write_bytes(text.replace(b"\n", b"\r\n"))
    assert cli.main(["report", "--check"]) == 0
    (folder / "relatorio.md").write_bytes(text + b"editado\n")
    capsys.readouterr()
    assert cli.main(["report", "--check"]) == 3
    assert "difere do regerado" in capsys.readouterr().err
    assert (folder / "relatorio.md").read_bytes() == text + b"editado\n"


def _without_fact(documents):
    del documents["declaracoes.json"]["candidates"]["B"]["no_new_telemetry"]


def _without_scores(documents):
    del documents["pontuacao.json"]


def _incomplete(documents):
    runs = documents["pontuacao.json"]["runs"]
    runs[:] = [r for r in runs if (r["variant"], r["recording"]) != ("Bcal", "med-8")]


def _broken_run(documents):
    documents["execucoes/E5-B.json"]["runs"][0]["key"] = "0" * 64


@pytest.mark.parametrize(
    ("spoil", "code", "message"),
    [
        (_without_fact, 2, "B.no_new_telemetry"),
        (_without_scores, 2, "pontuacao.json"),
        (_incomplete, 2, "med-8"),
        (_broken_run, 3, "execucoes/E5-B.json"),
    ],
)
def test_cli_gates_exit_codes(publish_study, capsys, spoil, code, message):
    documents = published_documents()
    spoil(documents)
    folder = publish_study(documents)
    assert cli.main(["gates"]) == code
    assert message in capsys.readouterr().err
    assert not (folder / "regua.json").exists()


def test_cli_report_refuses_stale_ruler_failed_check_and_dry_run(publish_study, capsys):
    documents = published_documents()
    folder = publish_study(documents)
    assert cli.main(["report"]) == 2  # sem regua.json
    assert cli.main(["gates"]) == 0

    documents["conferencia.json"]["items"][0]["ok"] = False
    publish_study(documents)
    capsys.readouterr()
    assert cli.main(["report"]) == 2
    assert "conferência" in capsys.readouterr().err

    documents["conferencia.json"]["items"][0]["ok"] = True
    documents["execucoes/E5-B.json"]["runs"][0]["dry_run"] = True
    publish_study(documents)
    assert cli.main(["report"]) == 3  # a régua publicada ficou velha
    assert "rode `gates`" in capsys.readouterr().err
    assert cli.main(["gates"]) == 0
    assert cli.main(["report"]) == 2
    assert "ensaio" in capsys.readouterr().err
    assert not (folder / "relatorio.md").exists()


def test_rehearsal_shaped_input_still_gives_a_draft():
    """O ensaio da S3 achata o `spec`, deixa `memory` aninhada e grava calibração curta."""
    study = build_study()
    runs = [published(run) for run in study["runs"]]
    study["runs"] = [{**run, **run["spec"]} for run in runs]
    study["calibration"] = {
        "schema": 1,
        "inputs": {},
        "candidates": {name: {"chosen": "0.55"} for name in contracts.CANDIDATES},
    }
    study["scores"] = {"schema": 1, "inputs": {}, "runs": [], "summary": {}}
    ruler = gates.evaluate(**study, draft=True)
    text = report.render_report(**study, ruler=ruler, check=CHECK_OK, final=False)
    assert "RASCUNHO" in text and "Sem calibração." in text


def test_cli_without_acal_reuses_a055_when_calibration_keeps_the_default(publish_study):
    """Com A calibrada no padrão, a fila da E5 não roda `Acal`: não é execução faltando."""
    documents = published_documents()
    documents["calibracao.json"]["candidates"]["A"]["chosen"] = "0.55"
    rows = documents["pontuacao.json"]["runs"]
    rows[:] = [row for row in rows if row["variant"] != "Acal"]
    for name, document in documents.items():
        if name.startswith("execucoes/"):
            document["runs"] = [r for r in document["runs"] if r["spec"]["variant"] != "Acal"]
    folder = publish_study(documents)
    assert cli.main(["gates"]) == 0
    assert cli.main(["report"]) == 0
    text = (folder / "relatorio.md").read_text(encoding="utf-8")
    section = text.split("### DER (%)")[1].split("\n###")[0]
    cells = {
        line.split("|")[1].strip(): line.split("|")[2:] for line in section.splitlines()
        if line.startswith(("| A055 |", "| Acal |"))
    }
    assert cells["Acal"] == cells["A055"]
    assert "sem dado" not in "".join(cells["Acal"])


def _real_model_record(asset):
    """O registro que o `prepare` grava; o hash que assets.json não traz é fictício."""
    installed = [inner.bytes for inner in asset.inner] or [asset.bytes]
    return {
        "id": asset.id,
        "candidate": asset.candidate,
        "url": asset.url,
        "bytes": asset.bytes,
        "installed_bytes": sum(installed),
        "installed_files": len(installed),
        "sha256": asset.sha256 or "0" * 64,
        "author_hash": bool(asset.author_hash and (asset.sha256 or asset.git_blob)),
        "license": asset.license,
    }


def test_real_study_assets_count_the_segmentation_for_b():
    """Plano 4.7 e D7: B é segmentação mais TitaNet-Large, com os ativos de assets.json."""
    study = build_study()
    study["manifest"]["assets"] = [_real_model_record(a) for a in integrity.load_assets()]
    ruler = gates.evaluate(**study)
    assert gate(ruler, "B", "P3")["value"] == 108_363_937
    assert (gate(ruler, "B", "P1")["value"], gate(ruler, "B", "P1")["limit"]) == (2, 2)
    section = render(study).split("## Tempo, memória e download")[1].split("\n## ")[0]
    (row,) = [line for line in section.splitlines() if line.startswith("| Bcal |")]
    assert row.endswith("| 108363937 | 102945999 | 2 |")


# Casos 11 e 12 da 4.6 (Emenda 5). Por repetição: DER, rótulos extras e (carga, processamento).
# O total de fala é 10 s por voz; os esperados abaixo são os da tabela do plano.
HAND_CASE = {
    "med-2a": (2, (4.0, 10.0, 40.0), (0, 0, 0), ((10, 10), (1, 17), (5, 7))),
    "med-2b": (2, (20.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-3a": (3, (10.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-3b": (3, (30.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-4a": (4, (5.0,) * 3, (0, 1, 4), ((1, 9),) * 3),
    "med-4b": (4, (15.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-5": (5, (20.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-6": (6, (10.0,) * 3, (0, 0, 0), ((1, 9),) * 3),
    "med-8": (8, (30.0,) * 3, (3, 3, 3), ((2, 38), (2, 68), (2, 58))),
}
HAND_SUPERTONIC = ("med-4b", "med-5", "med-8")
HAND_LONG = (  # carga, processamento, pico e linha de base da ram-60
    ((4, 156), 1_100_000_000, 100_000_000),
    ((4, 116), 1_490_000_000, 200_000_000),
    ((4, 176), 1_200_000_000, 100_000_000),
)


def hand_study():
    study = build_study()
    for entry in study["manifest"]["recordings"]:
        entry["duration"] = 400.0 if entry["id"] == "ram-60" else 200.0
        entry["supertonic_share"] = 0.5 if entry["id"] in HAND_SUPERTONIC else 0.0
    templates = {r["variant"]: r for r in study["runs"]}
    scores, runs = [], []
    for variant, template in templates.items():
        for name, (voices, ders, extras, times) in HAND_CASE.items():
            reps = zip(ders, extras, times, strict=True)
            for index, (der, extra, (load, proc)) in enumerate(reps):
                total = 10.0 * voices
                alarm = name == "med-2a" and index == 2
                scores.append(
                    {
                        "variant": variant,
                        "recording": name,
                        "repetition": index + 1,
                        "der": der,
                        "miss": 0.0 if alarm else der * total / 100,
                        "false_alarm": 8.0 if alarm else 0.0,
                        "confusion": 0.0,
                        "total_s": total,
                        "jer": 22.2222 if alarm else der,
                        "speakers_true": voices,
                        "speakers_found": voices + extra,
                        "word_accuracy": 100.0 * (2 * voices - extra) / (2 * voices),
                        "turn_accuracy": 100.0,
                    }
                )
                runs.append(
                    {
                        **template,
                        "stage": "E5",
                        "recording": name,
                        "repetition": index + 1,
                        "key": f"{variant}-{name}-{index + 1}",
                        "t_load_s": float(load),
                        "t_proc_s": float(proc),
                        "peak_working_set": 2_000_000_000 if name == "med-8" else 500_000_000,
                        "first_of_session": name == "med-2a" and index > 0,
                        # a repetição 3 começou antes da 2
                        "started_at_utc": f"2026-12-24T0{(0, 2, 1)[index]}:00:00Z",
                    }
                )
        for index, ((load, proc), peak, base) in enumerate(HAND_LONG):
            runs.append(
                {
                    **template,
                    "stage": "E6",
                    "recording": "ram-60",
                    "repetition": index + 1,
                    "key": f"{variant}-ram-60-{index + 1}",
                    "t_load_s": float(load),
                    "t_proc_s": float(proc),
                    "peak_working_set": peak,
                    "base_audio": base,
                }
            )
    study["scores"]["runs"] = scores
    study["runs"] = runs
    return study


def _tables(text, heading):
    """Linhas da primeira tabela depois do título, cada uma como {coluna: célula}."""
    lines = text.split(heading + "\n")[1].splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("|"))
    cells = []
    for line in lines[start:]:
        if not line.startswith("|"):
            break
        cells.append([c.strip() for c in line.strip("|").split("|")])
    header, _, *rows = cells
    return [dict(zip(header, row, strict=True)) for row in rows]


def _row_of(text, heading, **match):
    (row,) = [r for r in _tables(text, heading) if all(r[k] == v for k, v in match.items())]
    return row


def _values(text, heading, variant="A055"):
    return list(_row_of(text, heading, Rodada=variant).values())[1:]


def test_summary_hand_case():
    study = hand_study()
    text = render(study)

    assert _values(text, "### DER (%)") == ["15,00", "20,00", "10,00", "20,00", "16,25", "17,84"]
    assert _values(text, "### JER (%)") == ["15,00", "20,00", "10,00", "20,00", "16,25"]
    accuracy = ["100,00", "100,00", "93,75", "93,75", "96,88"]
    assert _values(text, "### Acerto por palavra (%)") == accuracy
    assert _values(text, "### Acerto por turno (%)") == ["100,00"] * 5
    errors = ["0,00", "0,00", "0,50", "1,00", "0,38"]
    assert _values(text, "### Erro do número de falantes") == errors
    assert _values(text, "## Com e sem Supertonic") == ["21,67", "3", "14,17", "6"]

    recordings = "## Resultado por gravação"
    for name, expected in {
        "med-2a": ("18,00", "12,00", "0,0900", "5,00", "500000000"),
        "med-2b": ("10,00", "sem dado", "0,0500", "1,00", "500000000"),
        "med-8": ("60,00", "sem dado", "0,3000", "2,00", "2000000000"),
    }.items():
        row = _row_of(text, recordings, **{"Gravação": name, "Rodada": "A055"})
        columns = ("Tempo (s)", "1ª execução (s)", "RTF", "Carga (s)", "Pico de RAM (bytes)")
        assert tuple(row[c] for c in columns) == expected, name
    first = _row_of(text, recordings, **{"Gravação": "med-2a", "Rodada": "A055"})
    assert first["DER (%)"] == "10,00 (varia 4,00 a 40,00)"

    cost = _row_of(text, "## Tempo, memória e download", Rodada="A055")
    assert cost["Tempo das 9 (s)"] == "148,00"
    assert cost["Pior RTF"] == "0,3000"
    assert cost["ram-60 (s)"] == "160,00"
    assert cost["RTF de ram-60"] == "0,4000"
    assert cost["Carga de ram-60 (s)"] == "4,00"
    assert cost["Pico de RAM (bytes)"] == "1490000000"
    assert cost["Acréscimo de RAM (bytes)"] == "1290000000"
    assert "O RTF inclui a carga do modelo" in text
    assert "também é de primeira execução" not in text

    for run in study["runs"]:
        if run["recording"] == "med-2b":
            run["first_of_session"] = True
    warned = render(study).split("## Leia antes")[1].split("\n## ")[0]
    (line,) = [x for x in warned.splitlines() if "também é de primeira execução" in x]
    assert "med-2b" in line and "med-2a" not in line


def test_missing_run_gives_null_summary():
    study = hand_study()
    lost = ("Bcal", "med-3a", 3)
    study["scores"]["runs"] = [
        r
        for r in study["scores"]["runs"]
        if (r["variant"], r["recording"], r["repetition"]) != lost
    ]
    for run in study["runs"]:
        if (run["variant"], run["recording"], run["repetition"]) == lost:
            run.update(status="falhou", reason="falha fictícia", failure_kind="error")
    text = render(study)

    missing = "sem dado"
    assert _values(text, "### DER (%)", "Bcal") == [
        "15,00", missing, "10,00", "20,00", missing, missing
    ]
    assert _values(text, "### JER (%)", "Bcal") == ["15,00", missing, "10,00", "20,00", missing]
    for heading in ("### Acerto por palavra (%)", "### Acerto por turno (%)"):
        values = _values(text, heading, "Bcal")
        assert values[1] == values[4] == missing
    errors = _values(text, "### Erro do número de falantes", "Bcal")
    assert errors == ["0,00", missing, "0,50", "1,00", missing]
    assert _values(text, "## Com e sem Supertonic", "Bcal")[:3] == ["21,67", "3", missing]
    row = _row_of(text, "## Resultado por gravação", **{"Gravação": "med-3a", "Rodada": "Bcal"})
    columns = ("DER (%)", "Tempo (s)", "RTF", "Carga (s)", "Pico de RAM (bytes)")
    assert [row[c] for c in columns] == [missing] * 5
    cost = _row_of(text, "## Tempo, memória e download", Rodada="Bcal")
    assert cost["Tempo das 9 (s)"] == cost["Pior RTF"] == missing
    assert cost["Pico de RAM (bytes)"] == "1490000000"
    # as outras rodadas não mudam
    assert _values(text, "### DER (%)")[-2:] == ["16,25", "17,84"]


def test_first_run_survives_and_partial_ram_reading_counts():
    study = hand_study()
    lost = ("Bcal", "med-2a", 1)
    study["scores"]["runs"] = [
        r
        for r in study["scores"]["runs"]
        if (r["variant"], r["recording"], r["repetition"]) != lost
    ]
    for run in study["runs"]:
        key = (run["variant"], run["recording"], run["repetition"])
        if key == lost:
            run.update(status="falhou", reason="falha fictícia", failure_kind="error")
        if key == ("Bcal", "med-2b", 2) or (run["variant"], run["recording"]) == ("Bcal", "ram-60"):
            run["peak_working_set"] = None
    text = render(study)

    recordings = "## Resultado por gravação"
    row = _row_of(text, recordings, **{"Gravação": "med-2a", "Rodada": "Bcal"})
    assert (row["Tempo (s)"], row["1ª execução (s)"]) == ("sem dado", "12,00")
    row = _row_of(text, recordings, **{"Gravação": "med-2b", "Rodada": "Bcal"})
    assert row["Pico de RAM (bytes)"] == "500000000"
    cost = _row_of(text, "## Tempo, memória e download", Rodada="Bcal")
    assert cost["Pico de RAM (bytes)"] == cost["Acréscimo de RAM (bytes)"] == "sem dado"
    p4 = gate(gates.evaluate(**study), "B", "P4")
    assert (p4["passed"], p4["value"]) == (False, None)
    assert "sem leitura de RAM" in p4["note"]


def test_report_declares_crosscheck_limits():
    section = render().split("## Limitações")[1].split("\n## ")[0]
    assert (
        "A segunda conta não é totalmente independente: quem escreveu a leitura dos arquivos e "
        "os resumos já tinha lido parte da primeira. Os resumos foram conferidos por casos "
        "feitos à mão e por uma conta à parte do QA."
    ) in section


def test_cli_gates_refuses_true_fact_without_source(publish_study, capsys):
    documents = published_documents()
    documents["declaracoes.json"]["candidates"]["B"]["commercial_license"]["evidence"] = []
    folder = publish_study(documents)
    assert cli.main(["gates"]) == 2
    assert "sem fonte: B.commercial_license" in capsys.readouterr().err
    assert not (folder / "regua.json").exists()


def rehearsal_study():
    """O que o ensaio entrega (`rehearsal._conclude`): 1 gravação, 1 repetição, dry_run."""
    runs = []
    for variant, candidate in (("A055", "A"), ("Bcal", "B"), ("Ccal", "C"), ("cal", "B")):
        run = _execution(
            "Bcal" if variant == "cal" else variant,
            "ensaio-2",
            1,
            stage="ensaio",
            dry_run=True,
        )
        data = published({**run, "variant": variant, "candidate": candidate})
        runs.append({**data, **data["spec"]})
    scores = [
        # os campos de `score.score_recording`: sem acertos nem falantes
        {
            "variant": variant,
            "recording": "ensaio-2",
            "repetition": 1,
            "der": 12.34,
            "miss": 1.0,
            "false_alarm": 2.0,
            "confusion": 3.0,
            "total_s": 40.0,
            "der_no_collar": 13.0,
            "der_skip_overlap": 11.0,
            "jer": 14.0,
        }
        for variant in ("A055", "Bcal", "Ccal")
    ]
    unknown = {"value": None, "evidence": [], "filled_by": "ensaio", "checked_by": None}
    facts = ("commercial_license", "no_account_or_token", "no_new_telemetry")
    return {
        "manifest": {
            "schema": 1,
            "inputs": {},
            "assets": [],
            "voices": [],
            "recordings": [
                {
                    "id": "ensaio-2",
                    "set": "ensaio",
                    "voices": ["V01", "V02"],
                    "duration": 45.0,
                    "overlap": 0.0,
                    "supertonic_share": 0.0,
                }
            ],
        },
        "calibration": {
            "schema": 1,
            "inputs": {},
            "candidates": {name: {"chosen": "0.55"} for name in contracts.CANDIDATES},
        },
        "scores": {"schema": 1, "inputs": {}, "runs": scores, "summary": {}},
        "runs": runs,
        "declarations": {
            "candidates": {
                name: {fact: {**unknown, "date": ""} for fact in facts}
                for name in contracts.CANDIDATES
            }
        },
    }


def test_rehearsal_draft_shows_the_numbers_of_the_rehearsal_recording():
    study = rehearsal_study()
    ruler = gates.evaluate(**study, draft=True)
    text = report.render_report(**study, ruler=ruler, check=CHECK_OK, final=False)

    section = text.split("## Resultado por gravação")[1].split("\n## ")[0]
    assert "med-2a" not in section
    (row,) = [x for x in section.splitlines() if x.startswith("| ensaio-2 | 2 | A055 |")]
    assert "| 12,34 |" in row and "| 10,00 |" in row
    for name in ("P5", "P6", "Q1", "Q2", "Q3", "Q4", "Q5"):
        found = gate(ruler, "B", name)
        assert (found["passed"], found["value"]) == (False, None), name
        assert "sem dados das 9 gravações" in found["note"]
    cost = text.split("## Tempo, memória e download")[1].split("\n## ")[0]
    assert "| A055 | sem dado | sem dado |" in cost
    assert "virou 5-6" not in text


def test_cli_missing_a055_without_failure_exits_2(publish_study, capsys):
    documents = published_documents()
    rows = documents["pontuacao.json"]["runs"]
    rows[:] = [r for r in rows if (r["variant"], r["recording"]) != ("A055", "med-8")]
    publish_study(documents)
    assert cli.main(["gates"]) == 2
    assert "A055: med-8" in capsys.readouterr().err


def test_rehearsal_conclude_runs_with_the_real_crosscheck(tmp_path):
    """Conferência (S6), régua e rascunho (S7) no formato que o ensaio grava."""
    study = rehearsal_study()
    (tmp_path / "gabaritos").mkdir()
    (tmp_path / "gabaritos" / "ensaio-2.rttm").write_text(
        "SPEAKER ensaio-2 1 0.000 20.000 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER ensaio-2 1 20.000 20.000 <NA> <NA> V02 <NA> <NA>\n",
        encoding="utf-8",
    )
    # À mão: o collar de ±0,25 s deixa 39 s de fala; faltam 36 s a 39,75 s.
    der = 100 * 3.75 / 39
    for row in study["scores"]["runs"]:
        row["der"] = der
    for name, key in (("manifesto", "manifest"), ("pontuacao", "scores"),
                      ("calibracao", "calibration")):
        (tmp_path / f"{name}.json").write_text(json.dumps(study[key]), encoding="utf-8")
    fields = contracts.RUN_RESULT_FIELDS + contracts.RUN_RESULT_OPTIONAL_FIELDS
    (tmp_path / "runs" / "ensaio").mkdir(parents=True)
    for number, run in enumerate(study["runs"]):
        data = {key: value for key, value in run.items() if key in fields}
        data["turns"] = [[0.0, 20.0, "0"], [20.0, 36.0, "1"]]
        path = tmp_path / "runs" / "ensaio" / f"{number}.json"
        path.write_text(json.dumps(data), encoding="utf-8")

    rehearsal._conclude(tmp_path)

    check = json.loads((tmp_path / "conferencia.json").read_text(encoding="utf-8"))
    assert [item["ok"] for item in check["items"]] == [True, True, True]
    assert json.loads((tmp_path / "regua.json").read_text(encoding="utf-8"))["gates"]
    text = (tmp_path / "relatorio.md").read_text(encoding="utf-8")
    assert "RASCUNHO" in text
    (line,) = [x for x in text.splitlines() if x.startswith("| ensaio-2 | 2 | A055 |")]
    cells = [cell.strip() for cell in line.split("|")[1:-1]]
    # DER, tempo, RTF e pico de RAM
    assert [cells[3], cells[11], cells[13], cells[15]] == ["9,62", "10,00", "0,2222", "1000000000"]


# No PC das medições o usuário do Windows é igual ao handle do dono no GitHub. A identidade é
# simulada para o teste passar ou falhar igual em qualquer máquina.
MEASURING_PC = privacy.LocalIdentity(hostnames=("PC-DAS-MEDICOES",), users=("afcc2000",))


@pytest.fixture
def measuring_pc(monkeypatch):
    monkeypatch.setattr(privacy, "local_identity", lambda: MEASURING_PC)


def _only_calibrated_a_improves(study):
    set_score(study, "Acal", "der", 18.5)


def _c_passes_a055_but_not_acal(study):
    set_score(study, "Acal", "der", 15.0)
    set_score(study, "Ccal", "der", 15.0)


def _only_p5_fails(study):
    make_pass(study, "Bcal")
    _p5(study, 20.01)


@pytest.mark.parametrize(
    ("arrange", "highlight"),
    [
        (_only_calibrated_a_improves, "só a A calibrada melhora"),
        (_c_passes_a055_but_not_acal, "C passa contra A055 e não contra Acal"),
        (_only_p5_fails, "B reprova só na P5"),
    ],
)
def test_cli_publishes_highlights_on_the_measuring_pc(
    publish_study, measuring_pc, capsys, arrange, highlight
):
    study = build_study()
    arrange(study)
    folder = publish_study(published_documents(study))
    assert cli.main(["gates"]) == 0, capsys.readouterr().err
    ruler = json.loads((folder / "regua.json").read_text(encoding="utf-8"))
    assert any(highlight in text for text in ruler["highlights"])
    assert cli.main(["report"]) == 0, capsys.readouterr().err
    text = (folder / "relatorio.md").read_text(encoding="utf-8")
    assert any(highlight in x for x in text.splitlines() if x.startswith("- **Destaque:**"))
    assert cli.main(["report", "--check"]) == 0, capsys.readouterr().err


@pytest.mark.parametrize("module", [gates, report])
def test_fixed_texts_pass_the_privacy_lock(module):
    """Nenhum literal nosso tem usuário, nome do PC, caminho, IP ou e-mail."""
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    found = [
        (node.lineno, problem)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        for problem in privacy.find_problems(node.value, MEASURING_PC)
    ]
    assert found == []
