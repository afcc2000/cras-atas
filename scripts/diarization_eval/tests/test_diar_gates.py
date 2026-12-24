"""CA-DIAR-08: a régua da seção 4.9 do plano. Todos os dados aqui são fictícios."""

import pytest

from scripts.diarization_eval import gates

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
        "expected_speakers": None,
        "key": f"{variant}-{recording}-{repetition}",
        "status": "ok",
        "reason": None,
        "t_load_s": 1.0,
        "t_proc_s": 9.0,
        "peak_working_set": 1_000_000_000,
        "dry_run": False,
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
        **{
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
    declarations = {
        candidate: {
            "commercial_license": True,
            "no_account_or_token": True,
            "offline": True,
            "cpu_only": True,
            "windows_11": True,
            "no_new_telemetry": True,
        }
        for candidate in ("B", "C")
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
        if run["variant"] == variant and run["recording"] != "ram-60":
            if only is None or run["recording"] in only:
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


@pytest.mark.parametrize(
    "fact",
    [
        ("P1", "commercial_license"),
        ("P1", "no_account_or_token"),
        ("P2", "offline"),
        ("P2", "cpu_only"),
        ("P2", "windows_11"),
        ("P2", "no_new_telemetry"),
    ],
)
def test_declared_facts_reprove(fact):
    name, key = fact
    study = build_study()
    study["declarations"]["B"][key] = False
    assert gate(gates.evaluate(**study), "B", name)["passed"] is False


def test_missing_declaration_is_refused():
    study = build_study()
    del study["declarations"]["B"]["offline"]
    with pytest.raises(ValueError, match="offline"):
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
        _execution("Bcal", "med-2a", 2, expected_speakers=2, t_proc_s=900.0, key="y")
    )
    result = gates.evaluate(**study)
    assert gate(result, "B", "P5")["value"] == 90.0
    assert gate(result, "B", "P6")["passed"] is True


def test_failed_run_reproves_p2_with_the_reason():
    study = build_study()
    study["runs"] = [r for r in study["runs"] if r["variant"] != "Ccal"]
    study["runs"].append(
        _execution("Ccal", "med-2a", 1, status="falhou", reason="bloqueado pelo Windows")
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
        r
        for r in study["scores"]["runs"]
        if (r["variant"], r["recording"]) != ("Bcal", "med-8")
    ]
    with pytest.raises(ValueError, match="med-8"):
        gates.evaluate(**study)
    row = gate(gates.evaluate(**study, draft=True), "B", "Q1")
    assert (row["passed"], row["value"]) == (False, None)


def test_failure_later_retried_stops_because_the_ruler_is_ambiguous():
    study = build_study()
    study["runs"].append(
        _execution("Bcal", "med-2a", 1, status="falhou", reason="falta de memória")
    )
    with pytest.raises(gates.AmbiguousRuler, match="P2"):
        gates.evaluate(**study)


def test_long_recording_rtf_stops_only_when_the_readings_differ():
    study = build_study()
    for run in study["runs"]:
        if run["variant"] == "Bcal" and run["recording"] == "ram-60":
            run["t_proc_s"] = 1900.0
    with pytest.raises(gates.AmbiguousRuler, match="P6"):
        gates.evaluate(**study)
    _p6(study, 181.0)
    assert gate(gates.evaluate(**study), "B", "P6")["passed"] is False


def test_acal_equal_to_default_reuses_a055():
    study = build_study()
    study["runs"] = [r for r in study["runs"] if r["variant"] != "Acal"]
    study["scores"]["runs"] = [r for r in study["scores"]["runs"] if r["variant"] != "Acal"]
    with pytest.raises(ValueError, match="Acal"):
        gates.evaluate(**study)
    study["calibration"]["A"]["chosen"] = "0.55"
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
    set_score(study, "Acal", "der", 19.5)
    result = gates.evaluate(**study)
    assert result["recommendation"] == KEEP
    assert any("só a A calibrada melhora" in text for text in result["highlights"])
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
