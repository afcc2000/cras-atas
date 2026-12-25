"""CA-DIAR-08: a régua da seção 4.9 do plano. Todos os dados aqui são fictícios."""

import pytest
from scripts.diarization_eval import contracts, gates

# (gravação, vozes reais) das 9 gravações de medição.
RECORDINGS = [
    ("med-2a", 2),
    ("med-2b", 2),
    ("med-3a", 3),
    ("med-3b", 3),
    ("med-4a", 4),
    ("med-4b", 4),
    ("med-5", 5),
    ("med-6", 6),
    ("med-8", 8),
]
VARIANTS = {"A055": "A", "Acal": "A", "Bcal": "B", "Ccal": "C"}


def _execution(variant, recording, repetition, **extra):
    return {
        "stage": "E5",
        "candidate": VARIANTS[variant],
        "variant": variant,
        "param": "0.55",
        "recording": recording,
        "repetition": repetition,
        "threads": 8,
        "expected_speakers": contracts.RECORDING_SPEAKERS[recording],
        "key": f"{variant}-{recording}-{repetition}",
        "status": "ok",
        "reason": None,
        "t_load_s": 1.0,
        "t_proc_s": 9.0,
        "peak_working_set": 1_000_000_000,
        "dry_run": False,
        "attempt": 1,
        "failure_kind": None,
        "provider": "cpu",
        "network_attempts": 0,
        "windows_build": 26100,
        **extra,
    }


def build_study():
    """Estudo fictício em que as quatro rodadas empatam: ninguém passa."""
    scores = []
    runs = []
    for variant in VARIANTS:
        for recording, speakers in RECORDINGS:
            for repetition in (1, 2, 3):
                scores.append(
                    {
                        "variant": variant,
                        "recording": recording,
                        "repetition": repetition,
                        "der": 20.0,
                        "miss": 4.0,
                        "false_alarm": 3.0,
                        "confusion": 5.0,
                        "total_s": 300.0,
                        "jer": 25.0,
                        "speakers_true": speakers,
                        "speakers_found": speakers,
                        "word_accuracy": 90.0,
                        "turn_accuracy": 90.0,
                    }
                )
                runs.append(_execution(variant, recording, repetition))
        runs.append(_execution(variant, "ram-60", 1, stage="E6", t_load_s=1.0, t_proc_s=200.0))
    assets = [
        ("segmentacao", ["A", "B"], 7_000_000),
        ("titanet-small", ["A"], 40_000_000),
        ("titanet-large", ["B"], 100_000_000),
        ("nemotron", ["C"], 104_000_000),
    ]
    manifest = {
        "schema": 1,
        "assets": [
            {
                "id": name,
                "candidate": candidates,
                "bytes": size,
                "installed_bytes": size + 1_000_000,
                "installed_files": 2,
                "sha256": "0" * 64,
                "author_hash": True,
                "license": "licença fictícia",
                "url": "https://example.invalid/" + name,
            }
            for name, candidates, size in assets
        ],
        "voices": [
            {"id": f"V{n:02d}", "source": "voz fictícia", "license": "fictícia", "position": n}
            for n in range(1, 9)
        ],
        "recordings": [
            {"id": name, "duration": 360.0, "voices": count, "supertonic_share": 0.0}
            for name, count in RECORDINGS
        ]
        + [{"id": "ram-60", "duration": 3600.0, "voices": 8, "supertonic_share": 0.0}],
    }
    calibration = {
        "schema": 1,
        "candidates": {
            candidate: {
                "default": default,
                "grid": grid,
                "curve": [
                    {"param": p, "der": {"cal-2": 11.0 + i}, "macro": 11.0 + i}
                    for i, p in enumerate(grid)
                ],
                "extended": False,
                "chosen": chosen,
                "reason": "menor DER macro",
            }
            for candidate, default, grid, chosen in (
                ("A", "0.55", ["0.50", "0.55", "0.60"], "0.50"),
                ("B", "0.55", ["0.45", "0.55", "0.65"], "0.45"),
                ("C", "0.50", ["0.46", "0.50", "0.54"], "0.46"),
            )
        },
    }
    fact = {
        "value": True,
        "evidence": ["https://example.invalid/fonte"],
        "filled_by": "Dev-1",
        "checked_by": "QA",
        "date": "2026-12-24",
    }
    declarations = {
        "schema": 1,
        "candidates": {
            candidate: {
                key: dict(fact)
                for key in ("commercial_license", "no_account_or_token", "no_new_telemetry")
            }
            for candidate in ("A", "B", "C")
        },
    }
    return {
        "manifest": manifest,
        "calibration": calibration,
        "scores": {"schema": 1, "runs": scores},
        "runs": runs,
        "declarations": declarations,
    }


def set_score(study, variant, key, value, only=None):
    for row in study["scores"]["runs"]:
        if row["variant"] == variant and (only is None or row["recording"] in only):
            row[key] = value


def set_time(study, variant, total, only=None):
    for run in study["runs"]:
        mine = run["variant"] == variant and run["recording"] != "ram-60"
        if mine and (only is None or run["recording"] in only):
            run["t_load_s"], run["t_proc_s"] = 0.0, total


def make_pass(study, variant, der=15.0):
    set_score(study, variant, "der", der)


def gate(result, candidate, name, reference="A055"):
    (row,) = [
        r
        for r in result["gates"]
        if (r["candidate"], r["gate"], r["reference"]) == (candidate, name, reference)
    ]
    return row


def _p3(study, total):
    study["manifest"]["assets"][2]["bytes"] = total - 7_000_000


def _p4(study, peak):
    for run in study["runs"]:
        if run["variant"] == "Bcal" and run["recording"] == "ram-60":
            run["peak_working_set"] = peak


def _p5(study, one):
    set_time(study, "A055", 10.0)
    set_time(study, "Bcal", 20.0)
    set_time(study, "Bcal", one, only={"med-2a"})


def _p6(study, one):
    set_time(study, "A055", 100.0)
    set_time(study, "Bcal", one, only={"med-2a"})


def _q1_absolute(study, der):
    set_score(study, "Bcal", "der", der)


def _q1_relative(study, der):
    set_score(study, "A055", "der", 6.0)
    set_score(study, "Bcal", "der", der)


def _q1_floor(study, der):
    set_score(study, "A055", "der", 4.0)
    set_score(study, "Bcal", "der", der)


def _q2(study, der):
    set_score(study, "Bcal", "der", der, only={"med-2a", "med-2b"})


def _q3(study, found):
    set_score(study, "A055", "speakers_found", 3, only={"med-2a"})
    set_score(study, "Bcal", "speakers_found", found, only={"med-2a"})


def _accuracy_macro(key):
    return lambda study, value: set_score(study, "Bcal", key, value)


def _accuracy_band(key):
    return lambda study, value: set_score(study, "Bcal", key, value, only={"med-2a", "med-2b"})


BOUNDARIES = [
    # porta, montagem, (no limite, do lado bom, do lado ruim)
    ("P3", _p3, (150_000_000, 149_999_999, 150_000_001)),
    ("P4", _p4, (1_500_000_000, 1_499_999_999, 1_500_000_001)),
    ("P5", _p5, (20.0, 19.99, 20.01)),
    ("P6", _p6, (180.0, 179.99, 180.01)),
    ("Q1", _q1_absolute, (17.0, 16.99, 17.01)),
    ("Q1", _q1_relative, (4.8, 4.79, 4.81)),
    ("Q1", _q1_floor, (3.0, 2.99, 3.01)),
    ("Q2", _q2, (21.0, 20.99, 21.01)),
    ("Q3", _q3, (3, 2, 4)),
    ("Q4", _accuracy_macro("word_accuracy"), (89.0, 89.01, 88.99)),
    ("Q4", _accuracy_band("word_accuracy"), (88.0, 88.01, 87.99)),
    ("Q5", _accuracy_macro("turn_accuracy"), (89.0, 89.01, 88.99)),
    ("Q5", _accuracy_band("turn_accuracy"), (88.0, 88.01, 87.99)),
]


@pytest.mark.parametrize(("name", "setup", "values"), BOUNDARIES)
def test_each_gate_boundary(name, setup, values):
    for value, expected in zip(values, (True, True, False), strict=True):
        study = build_study()
        setup(study, value)
        assert gate(gates.evaluate(**study), "B", name)["passed"] is expected, (name, value)


def test_exact_limit_is_not_lost_to_float_error():
    # 8.7 - 5.7 dá 2.9999999999999996 em float; a diferença dos valores gravados é 3,0.
    study = build_study()
    set_score(study, "A055", "der", 18.7)
    set_score(study, "Bcal", "der", 15.7)
    assert gate(gates.evaluate(**study), "B", "Q1")["passed"] is True


DECLARED = [("P1", "commercial_license"), ("P1", "no_account_or_token"), ("P2", "no_new_telemetry")]
# (gate, campo da execução, valor que reprova)
MEASURED = [
    ("P2", "network_attempts", 1),
    ("P2", "provider", "CPUExecutionProvider, DmlExecutionProvider"),
    ("P2", "windows_build", 21999),
]


def test_measured_and_declared_facts():
    for name, key in DECLARED:
        for value, reason in ((False, "declarado como falso"), (None, "não confirmado")):
            study = build_study()
            study["declarations"]["candidates"]["B"][key]["value"] = value
            row = gate(gates.evaluate(**study), "B", name)
            assert row["passed"] is False
            assert f"{reason}: {key}" in row["note"]

    for name, field, value in MEASURED:
        study = build_study()
        for run in study["runs"]:
            if run["variant"] == "Bcal" and run["recording"] == "ram-60":
                run[field] = value
        result = gates.evaluate(**study)
        assert gate(result, "B", name)["passed"] is False, field
        assert field in gate(result, "B", name)["note"]
        assert gate(result, "C", name)["passed"] is True

    # o limite do Windows 11 passa, e a E7 não entra na medida
    study = build_study()
    for run in study["runs"]:
        run["windows_build"] = 22000
    study["runs"].append(
        _execution("Bcal", "med-2a", 1, stage="E7", threads=1, network_attempts=5, key="x")
    )
    assert gate(gates.evaluate(**study), "B", "P2")["passed"] is True


@pytest.mark.parametrize("candidate", ["A", "B", "C"])
def test_missing_declaration_is_refused(candidate):
    study = build_study()
    del study["declarations"]["candidates"][candidate]["no_new_telemetry"]
    with pytest.raises(ValueError, match=f"{candidate}.no_new_telemetry"):
        gates.evaluate(**study)


def test_p1_needs_checked_hash_and_declares_missing_author_hash():
    study = build_study()
    study["manifest"]["assets"][2]["author_hash"] = False
    row = gate(gates.evaluate(**study), "B", "P1")
    assert row["passed"] is True
    assert "titanet-large" in row["note"]
    study["manifest"]["assets"][2]["sha256"] = None
    assert gate(gates.evaluate(**study), "B", "P1")["passed"] is False


def test_p3_reports_total_next_to_a():
    row = gate(gates.evaluate(**build_study()), "B", "P3")
    assert row["value"] == 107_000_000
    assert "147000000" in row["note"]


def test_p4_says_whether_gib_would_change_the_result():
    study = build_study()
    _p4(study, 1_600_000_000)
    row = gate(gates.evaluate(**study), "B", "P4")
    assert row["passed"] is False
    assert "GiB, passaria" in row["note"]


def test_p5_uses_the_median_and_ignores_extra_runs():
    study = build_study()
    for run in study["runs"]:
        if run["variant"] == "Bcal" and run["repetition"] == 1 and run["recording"] != "ram-60":
            run["t_proc_s"] = 500.0
    study["runs"].append(_execution("Bcal", "med-2a", 1, threads=1, t_proc_s=900.0, key="x"))
    study["runs"].append(
        _execution("Bcal", "med-2a", 2, stage="E7", t_proc_s=900.0, key="y")
    )
    result = gates.evaluate(**study)
    assert gate(result, "B", "P5")["value"] == 90.0
    assert gate(result, "B", "P6")["passed"] is True


def test_failed_run_reproves_p2_with_the_reason():
    study = build_study()
    study["runs"] = [r for r in study["runs"] if r["variant"] != "Ccal"]
    study["runs"].append(
        _execution(
            "Ccal",
            "med-2a",
            1,
            status="falhou",
            reason="bloqueado pelo Windows",
            failure_kind="windows_block",
        )
    )
    study["scores"]["runs"] = [r for r in study["scores"]["runs"] if r["variant"] != "Ccal"]
    result = gates.evaluate(**study)
    row = gate(result, "C", "P2")
    assert row["passed"] is False
    assert "bloqueado pelo Windows" in row["note"]
    for name in ("P4", "P5", "P6", "Q1", "Q2", "Q3", "Q4", "Q5"):
        assert gate(result, "C", name)["passed"] is False
        assert gate(result, "C", name)["value"] is None


def test_incomplete_data_without_failure_is_refused():
    study = build_study()
    study["scores"]["runs"] = [
        r for r in study["scores"]["runs"] if (r["variant"], r["recording"]) != ("Bcal", "med-8")
    ]
    with pytest.raises(ValueError, match="med-8"):
        gates.evaluate(**study)
    row = gate(gates.evaluate(**study, draft=True), "B", "Q1")
    assert (row["passed"], row["value"]) == (False, None)


def _failure(recording, kind, **extra):
    """Falha de B que, sem `key` nova, foi superada pela execução ok de mesma chave."""
    return _execution(
        "Bcal", recording, 1, status="falhou", reason="falha fictícia", failure_kind=kind, **extra
    )


@pytest.mark.parametrize(
    ("failures", "passed", "count"),
    [
        ([], True, 0),
        # uma falha isolada e superada não reprova
        ([_failure("med-2a", "out_of_memory")], True, 0),
        ([_failure("med-2a", "error"), _failure("med-2b", "crash")], True, 0),
        # um bloqueio reprova mesmo superado
        ([_failure("med-2a", "windows_block")], False, 1),
        # chave que terminou sem execução ok
        ([_failure("med-2a", "error", key="sem-ok")], False, 1),
        # duas do mesmo tipo, na mesma chave ou em chaves diferentes
        ([_failure("med-2a", "crash"), _failure("med-2a", "crash", attempt=2)], False, 2),
        ([_failure("med-2a", "crash"), _failure("med-2b", "crash")], False, 2),
        # E7 e ensaio não contam
        ([_failure("med-2a", "windows_block", stage="E7", key="x", threads=1)], True, 0),
        ([_failure("med-2a", "windows_block", dry_run=True)], True, 0),
    ],
)
def test_failure_rules(failures, passed, count):
    study = build_study()
    study["runs"] += failures
    row = gate(gates.evaluate(**study), "B", "P2")
    assert (row["passed"], row["value"], row["limit"]) == (passed, count, 0)
    counted = [f for f in failures if f["stage"] != "E7" and f["dry_run"] is False]
    if counted:
        overcome = sum(f["key"] != "sem-ok" for f in counted)
        assert f"falhas em E4 a E6: {len(counted)}, superadas: {overcome}" in row["note"]


def test_overcome_failure_does_not_excuse_missing_data():
    study = build_study()
    study["runs"].append(_failure("med-2a", "error"))
    study["scores"]["runs"] = [
        r for r in study["scores"]["runs"] if (r["variant"], r["recording"]) != ("Bcal", "med-8")
    ]
    with pytest.raises(ValueError, match="med-8"):
        gates.evaluate(**study)


def _reduce_band(study):
    """Sem vozes para 8: a gravação de 5-8 passa a ser med-6b."""
    for row in study["scores"]["runs"]:
        if row["recording"] == "med-8":
            row["recording"], row["speakers_true"], row["speakers_found"] = "med-6b", 6, 6
    for run in study["runs"]:
        if run["recording"] == "med-8":
            run["recording"] = "med-6b"
    study["manifest"]["recordings"][8] = {"id": "med-6b", "duration": 360.0, "voices": 6}


def test_rtf_recordings():
    study = build_study()
    for run in study["runs"]:
        if run["variant"] == "Bcal" and run["recording"] == "ram-60":
            run["t_load_s"], run["t_proc_s"] = 0.0, 1801.0

    # com as 8 vozes, ram-60 só informa
    row = gate(gates.evaluate(**study), "B", "P6")
    assert row["passed"] is True
    assert row["value"] == pytest.approx(10 / 360)
    assert "RTF de ram-60: 0,5003" in row["note"]

    # na faixa 5-6 ela também conta
    _reduce_band(study)
    row = gate(gates.evaluate(**study), "B", "P6")
    assert row["passed"] is False
    assert row["value"] == pytest.approx(1801 / 3600)
    assert "ram-60" in row["note"]
    for run in study["runs"]:
        if run["variant"] == "Bcal" and run["recording"] == "ram-60":
            run["t_proc_s"] = 1800.0
    assert gate(gates.evaluate(**study), "B", "P6")["passed"] is True


def test_acal_equal_to_default_reuses_a055():
    study = build_study()
    study["runs"] = [r for r in study["runs"] if r["variant"] != "Acal"]
    study["scores"]["runs"] = [r for r in study["scores"]["runs"] if r["variant"] != "Acal"]
    with pytest.raises(ValueError, match="Acal"):
        gates.evaluate(**study)
    study["calibration"]["candidates"]["A"]["chosen"] = "0.55"
    make_pass(study, "Bcal")
    result = gates.evaluate(**study)
    assert result["recommendation"] == "trocar só o embedding (TitaNet-Large)"
    assert gate(result, "B", "Q1", "Acal")["passed"] is True


KEEP = "manter a stack atual"
THRESHOLD = "ajustar o limiar, não trocar o embedding"
EMBEDDING = "trocar só o embedding (TitaNet-Large)"
NEMOTRON = "avaliar o Nemotron como motor opcional no seletor, nunca padrão"


@pytest.mark.parametrize(
    ("acal", "bcal", "ccal", "expected"),
    [
        (20.0, 20.0, 20.0, KEEP),
        (15.0, 15.0, 20.0, THRESHOLD),
        (20.0, 15.0, 20.0, EMBEDDING),
        (20.0, 15.0, 13.01, EMBEDDING),
        (20.0, 20.0, 15.0, NEMOTRON),
        (20.0, 15.0, 13.0, f"{NEMOTRON}; segunda opção: {EMBEDDING}"),
        (20.0, 15.0, 12.99, f"{NEMOTRON}; segunda opção: {EMBEDDING}"),
        (15.0, 15.0, 13.0, f"{NEMOTRON}; segunda opção: {THRESHOLD}"),
        (15.0, 15.0, 13.01, THRESHOLD),
    ],
)
def test_recommendation_table(acal, bcal, ccal, expected):
    study = build_study()
    set_score(study, "Acal", "der", acal)
    set_score(study, "Bcal", "der", bcal)
    set_score(study, "Ccal", "der", ccal)
    assert gates.evaluate(**study)["recommendation"] == expected


def test_highlight_when_only_calibrated_a_improves():
    study = build_study()
    set_score(study, "Acal", "der", 19.999)
    result = gates.evaluate(**study)
    assert result["recommendation"] == KEEP
    (text,) = result["highlights"]
    # vale qualquer queda; o texto traz as duas DER e a diferença com 2 casas
    assert "só a A calibrada melhora" in text
    assert "20,00% na Acal contra 20,00% na A055, 0,00 pp a menos" in text
    set_score(study, "Acal", "der", 18.5)
    (text,) = gates.evaluate(**study)["highlights"]
    assert "18,50% na Acal contra 20,00% na A055, 1,50 pp a menos" in text
    make_pass(study, "Bcal")
    assert not any("só a A" in text for text in gates.evaluate(**study)["highlights"])


def test_highlight_when_c_passes_a055_but_not_acal():
    study = build_study()
    set_score(study, "Acal", "der", 15.0)
    set_score(study, "Ccal", "der", 15.0)
    result = gates.evaluate(**study)
    assert result["recommendation"] == NEMOTRON
    assert any("C passa contra A055 e não contra Acal" in t for t in result["highlights"])


def test_highlight_when_only_p5_fails():
    study = build_study()
    make_pass(study, "Bcal")
    _p5(study, 20.01)
    result = gates.evaluate(**study)
    assert result["recommendation"] == KEEP
    assert any("B reprova só na P5" in text for text in result["highlights"])
    # Reprovando outra porta junto, o destaque some.
    set_score(study, "Bcal", "speakers_found", 9, only={"med-2a"})
    assert not any("só na P5" in text for text in gates.evaluate(**study)["highlights"])


def test_no_p5_highlight_when_p6_also_fails():
    study = build_study()
    make_pass(study, "Bcal")
    set_time(study, "Bcal", 181.0)
    assert not any("só na P5" in text for text in gates.evaluate(**study)["highlights"])


def test_output_follows_the_regua_file():
    result = gates.evaluate(**build_study(), inputs={"pontuacao.json": "f" * 64})
    assert result["schema"] == 1
    assert result["inputs"] == {"pontuacao.json": "f" * 64}
    keys = {"candidate", "gate", "value", "limit", "reference", "passed", "note"}
    assert all(set(row) == keys for row in result["gates"])
    # P1 a P6 e Q1 a Q5 contra A055, mais Q1 a Q5 contra Acal, para B e C.
    assert len(result["gates"]) == 2 * (11 + 5)


def published(run):
    """A execução fictícia no formato que a S1 grava (`RunResult.to_dict`)."""
    spec = contracts.RunSpec(
        stage=run["stage"],
        candidate=run["candidate"],
        variant=run["variant"],
        param=run["param"],
        recording=run["recording"],
        repetition=run["repetition"],
        threads=run["threads"],
        expected_speakers=contracts.RECORDING_SPEAKERS[run["recording"]],
        wav_sha256="1" * 64,
        model_sha256="2" * 64,
        engine_code_sha256="3" * 64,
    )
    return contracts.RunResult(
        spec=spec,
        key=spec.key(),
        status=run["status"],
        reason=run["reason"] or "",
        turns=[],
        t_load_s=run["t_load_s"],
        t_proc_s=run["t_proc_s"],
        memory=contracts.Memory(peak_working_set=run["peak_working_set"]),
        cpu_idle_before=90.0,
        ac_power=True,
        power_plan="plano fictício",
        first_of_session=False,
        versions={},
        started_at_utc="2026-12-24T00:00:00Z",
        window="janela-ficticia",
        dry_run=run["dry_run"],
        attempt=run["attempt"],
        failure_kind=run["failure_kind"],
        provider=run["provider"],
        network_attempts=run["network_attempts"],
        windows_build=run["windows_build"],
    ).to_dict()


def test_optional_stage_never_counts():
    """CA-DIAR-08: a régua sai igual com e sem a E7, com execuções no formato da S1."""
    study = build_study()
    study["runs"] = [published(run) for run in study["runs"]]
    without = gates.evaluate(**study)
    assert gate(without, "B", "P5")["value"] == 90.0
    assert gate(without, "B", "P4")["value"] == 1_000_000_000

    heavy = {"stage": "E7", "t_proc_s": 9_000.0, "peak_working_set": 9_000_000_000}
    blocked = {"status": "falhou", "reason": "falha", "failure_kind": "windows_block"}
    for variant in VARIANTS:
        for threads in (1, 8):
            for recording in ("med-2a", "ram-60"):
                study["runs"].append(
                    published(_execution(variant, recording, 2, threads=threads, **heavy))
                )
        for recording in ("ram-120", "estresse-10"):
            study["runs"].append(published(_execution(variant, recording, 1, **heavy)))
        study["runs"].append(published(_execution(variant, "med-3a", 1, **heavy, **blocked)))
    assert gates.evaluate(**study) == without


@pytest.mark.parametrize("evidence", [[], ["", "   "], None])
def test_true_fact_without_source_is_refused(evidence):
    """Plano 4.9 e 4.10: fato declarado vem com fonte."""
    study = build_study()
    fact = study["declarations"]["candidates"]["C"]["no_new_telemetry"]
    if evidence is None:
        del fact["evidence"]
    else:
        fact["evidence"] = evidence
    with pytest.raises(ValueError, match=r"sem fonte: C\.no_new_telemetry"):
        gates.evaluate(**study)
    for value in (False, None):
        fact["value"] = value
        assert gate(gates.evaluate(**study), "C", "P2")["passed"] is False


def _fail(study, variant, recording, **extra):
    """Tira as execuções e a pontuação e registra uma falha que ficou sem execução ok."""
    study["runs"] = [
        r for r in study["runs"] if (r["variant"], r["recording"]) != (variant, recording)
    ]
    study["scores"]["runs"] = [
        r
        for r in study["scores"]["runs"]
        if (r["variant"], r["recording"]) != (variant, recording)
    ]
    stage = "E6" if recording == "ram-60" else "E5"
    failure = {"status": "falhou", "reason": "falha fictícia", "failure_kind": "crash"}
    study["runs"].append(
        _execution(variant, recording, 1, stage=stage, key="sem-ok", **failure, **extra)
    )


def test_dry_run_execution_never_counts_outside_the_draft():
    study = build_study()
    for run in study["runs"]:
        if run["variant"] == "Bcal":
            run["dry_run"] = True
    failure = {"status": "falhou", "reason": "falha fictícia", "failure_kind": "crash"}
    study["runs"].append(_execution("Bcal", "med-2a", 1, key="sem-ok", **failure))
    result = gates.evaluate(**study)
    assert "sem execução ok em E4 a E6" in gate(result, "B", "P2")["note"]
    for name in ("P2", "P4", "P5", "P6"):
        assert gate(result, "B", name)["passed"] is False, name
    for name in ("P4", "P5", "P6"):
        assert gate(result, "B", name)["value"] is None, name


@pytest.mark.parametrize(("recording", "stage"), [("med-2a", "E4"), ("ram-60", "E5")])
def test_only_the_measurement_stage_fills_a_recording(recording, stage):
    study = build_study()
    for run in study["runs"]:
        if (run["variant"], run["recording"]) == ("Bcal", recording):
            run["stage"] = stage
    with pytest.raises(ValueError, match=f"Bcal.*{recording}"):
        gates.evaluate(**study)


@pytest.mark.parametrize(
    ("recording", "names"),
    [("med-2a", ("P5", "P6", "Q1", "Q2", "Q3", "Q4", "Q5")), ("ram-60", ("P4",))],
)
def test_ok_rehearsal_execution_fills_no_gate(recording, names):
    study = build_study()
    make_pass(study, "Bcal")
    for run in study["runs"]:
        if (run["variant"], run["recording"]) == ("Bcal", recording):
            run["dry_run"] = True
    result = gates.evaluate(**study)
    for name in names:
        row = gate(result, "B", name)
        assert (row["passed"], row["value"]) == (False, None), name
        assert "dry_run" in row["note"], name


@pytest.mark.parametrize("recording", ["med-2a", "ram-60"])
def test_registered_failure_of_a055_still_writes_the_ruler(recording):
    study = build_study()
    make_pass(study, "Bcal")
    _fail(study, "A055", recording)
    result = gates.evaluate(**study)
    if recording == "ram-60":
        return  # nenhuma porta de B ou C usa a ram-60 da referência nesta faixa
    for name in ("P5", "Q1", "Q2", "Q3", "Q4", "Q5"):
        row = gate(result, "B", name)
        assert (row["passed"], row["value"]) == (False, None), name
        assert "sem dados das 9 gravações" in row["note"]
    assert result["recommendation"] == KEEP


@pytest.mark.parametrize("recording", ["med-2a", "ram-60"])
def test_missing_a055_without_failure_is_still_refused(recording):
    study = build_study()
    study["runs"] = [
        r for r in study["runs"] if (r["variant"], r["recording"]) != ("A055", recording)
    ]
    # uma falha da Acal não explica o que falta na referência
    failure = {"status": "falhou", "reason": "falha fictícia", "failure_kind": "crash"}
    study["runs"].append(_execution("Acal", "med-2b", 1, key="sem-ok", **failure))
    with pytest.raises(ValueError, match=f"A055.*{recording}"):
        gates.evaluate(**study)


def _with_sets(study):
    for entry in study["manifest"]["recordings"]:
        entry["set"] = "ram" if entry["id"] == "ram-60" else "medicao"
    return study["manifest"]["recordings"]


@pytest.mark.parametrize("spoil", ["falta", "sobra"])
def test_measurement_set_comes_from_the_manifest(spoil):
    study = build_study()
    recordings = _with_sets(study)
    gates.evaluate(**study)
    if spoil == "falta":
        recordings[0]["set"] = "calibracao"
    else:
        recordings.append({"id": "med-6b", "set": "medicao", "duration": 360.0, "voices": 6})
    with pytest.raises(ValueError, match="gravações de medição"):
        gates.evaluate(**study)


def test_candidate_without_files_says_why_p1_and_p3_fail():
    study = build_study()
    study["manifest"]["assets"] = []
    result = gates.evaluate(**study)
    for name in ("P1", "P3"):
        row = gate(result, "B", name)
        assert row["passed"] is False
        assert "sem arquivos do candidato" in row["note"], name


def test_p5_highlight_says_it_is_against_a055():
    study = build_study()
    make_pass(study, "Bcal")
    _p5(study, 20.01)
    (text,) = [t for t in gates.evaluate(**study)["highlights"] if "só na P5" in t]
    assert "contra A055" in text
