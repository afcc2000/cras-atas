"""CA-DIAR-07 e CA-DIAR-08: o relatório (spec, D9). Todos os dados aqui são fictícios."""

import json

import pytest
from scripts.diarization_eval import __main__ as cli
from scripts.diarization_eval import contracts, gates, integrity, report
from scripts.diarization_eval.tests.test_diar_gates import (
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


def test_reduced_band_and_crosscheck_as_official_are_declared():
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
    text = render(official_count="crosscheck")
    assert text.index("conta oficial é a da conferência") < text.index("## Recomendação")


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


def published_documents():
    """O estudo fictício como os arquivos de `Docs/avaliacoes/diarizacao/` (plano 4.10)."""
    study = build_study()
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
