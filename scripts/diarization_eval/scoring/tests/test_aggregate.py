"""RF-06: acertos, número de falantes, médias por faixa, macro e micro (spec D6), à mão."""

import json
from types import SimpleNamespace

import pytest
from scripts.diarization_eval import contracts
from scripts.diarization_eval.__main__ import main
from scripts.diarization_eval.scoring.aggregate import (
    band_means,
    macro_mean,
    micro_der,
    speaker_count_error,
)
from scripts.diarization_eval.scoring.score import (
    optimal_mapping,
    score_recording,
    speaker_counts,
    turn_accuracy,
    word_accuracy,
)

# (vozes reais, DER) das 9 gravações de medição e do estresse, que fica fora
RECORDINGS = [
    (2, 4.0),
    (2, 6.0),
    (3, 8.0),
    (3, 10.0),
    (4, 12.0),
    (4, 14.0),
    (5, 15.0),
    (6, 18.0),
    (8, 24.0),
    (10, 90.0),
]


def test_macro_and_bands():
    bands = band_means(RECORDINGS)

    assert bands == pytest.approx({"2": 5.0, "3": 9.0, "4": 13.0, "5-8": 19.0})
    # média das 4 faixas, e não das 9 gravações (que daria 12,33)
    assert macro_mean(bands) == pytest.approx(11.5)


def test_macro_refuses_a_missing_band():
    with pytest.raises(ValueError, match="5-8"):
        macro_mean(band_means(RECORDINGS[:6]))


def test_fewer_than_two_speakers_is_refused():
    with pytest.raises(ValueError, match="1 voz"):
        band_means([(1, 5.0)])


def test_micro_is_weighted_by_speech_time():
    short = {"miss": 1.0, "false_alarm": 0.5, "confusion": 0.5, "total_s": 10.0}
    long = {"miss": 1.0, "false_alarm": 1.0, "confusion": 2.0, "total_s": 90.0}

    assert micro_der([short, long]) == pytest.approx(6.0)


# cada trecho é uma fala do roteiro; V02 e V01 falam juntos de 13 a 14 s
REFERENCE = [
    (0.0, 4.0, "V01"),
    (4.0, 8.0, "V02"),
    (8.0, 12.0, "V01"),
    (12.5, 14.0, "V02"),
    (13.0, 15.0, "V01"),
]
HYPOTHESIS = [(0.0, 4.0, 0), (4.0, 11.0, 1), (11.0, 12.0, 0), (13.5, 15.0, 2)]
DURATION = 16.0
# (palavra, rótulo da diarização)
WORDS = [
    ((1.0, 1.5), 0),  # certa
    ((5.0, 5.5), 1),  # certa
    ((9.0, 9.5), 1),  # errada: rótulo da V02 numa fala da V01
    ((11.2, 11.6), 0),  # certa
    ((3.7, 4.1), 0),  # certa: 0,3 s na V01 contra 0,1 s na V02
    ((12.1, 12.3), 0),  # fora: sem fala no gabarito
    ((13.2, 13.6), 0),  # fora: toda em sobreposição
    ((12.8, 13.2), 0),  # fora: metade em sobreposição
    ((12.7, 13.1), 2),  # errada: V02, com rótulo sem par no mapeamento
    ((6.0, 6.4), None),  # errada: rótulo nulo
]


def test_word_and_turn_accuracy_known_case():
    mapping = optimal_mapping(REFERENCE, HYPOTHESIS, DURATION)
    assert mapping == {0: "V01", 1: "V02"}

    words, labels = zip(*WORDS, strict=True)
    assert word_accuracy(REFERENCE, words, labels, mapping) == pytest.approx(
        {"word_accuracy": 100 * 4 / 7, "words_scored": 7, "words_excluded": 3}
    )
    # certas as 2 primeiras falas; na 3ª domina o rótulo da V02; nas 2 últimas, o sem par
    assert turn_accuracy(REFERENCE, HYPOTHESIS, mapping) == pytest.approx(40.0)


def test_speaker_count_error():
    labels = [label for _, label in WORDS]
    assert speaker_counts(REFERENCE, HYPOTHESIS, labels) == {
        "speakers_true": 2,
        "speakers_found": 3,
        "speakers_with_words": 3,
    }
    # o rótulo 2 foi detectado, mas não recebe palavra; o nulo não conta
    assert speaker_counts(REFERENCE, HYPOTHESIS, [0, 1, None]) == {
        "speakers_true": 2,
        "speakers_found": 3,
        "speakers_with_words": 2,
    }

    # (reais, detectados): o erro é absoluto, para mais ou para menos
    counts = [(2, 3), (3, 2), (4, 4), (6, 3)]
    errors = [(true, speaker_count_error(true, found)) for true, found in counts]
    bands = band_means(errors)
    assert bands == pytest.approx({"2": 1.0, "3": 1.0, "4": 0.0, "5-8": 3.0})
    assert macro_mean(bands) == pytest.approx(1.25)


@pytest.mark.parametrize("hypothesis", [[], [(1.0, 1.0, 0), (3.0, 2.0, 1)]])
def test_empty_run_scores_no_word(hypothesis):
    mapping = optimal_mapping(REFERENCE, hypothesis, DURATION)
    assert mapping == {}

    words = [word for word, _ in WORDS]
    labels = [None] * len(words)
    assert word_accuracy(REFERENCE, words, labels, mapping) == pytest.approx(
        {"word_accuracy": 0.0, "words_scored": 7, "words_excluded": 3}
    )
    assert turn_accuracy(REFERENCE, hypothesis, mapping) == 0.0
    assert speaker_counts(REFERENCE, hypothesis, labels) == {
        "speakers_true": 2,
        "speakers_found": 0,
        "speakers_with_words": 0,
    }
    scores = score_recording(REFERENCE, hypothesis, DURATION)
    assert scores["der"] == pytest.approx(100.0)
    assert scores["miss"] == pytest.approx(scores["total_s"])
    assert scores["false_alarm"] == scores["confusion"] == 0.0


def test_nothing_to_score_is_refused():
    with pytest.raises(ValueError, match="nenhuma palavra"):
        word_accuracy(REFERENCE, [(12.1, 12.3)], [0], {0: "V01"})
    with pytest.raises(ValueError, match="sem falas"):
        turn_accuracy([], HYPOTHESIS, {})


def test_score_cli_uses_the_offline_study_environment(tmp_path, monkeypatch):
    from scripts.diarization_eval import scoring_launch

    cache = contracts.open_cache(str(tmp_path / "study"))
    monkeypatch.setenv("DIAR_EVAL_CACHE", str(cache.root))

    def fake_run(command, *, cwd, env, check):
        assert command == [
            "uv", "run", "--project", "scripts/diarization_eval/scoring", "--locked",
            "--offline", "python", "-m", "scripts.diarization_eval.scoring.score",
        ]
        assert cwd == contracts.REPO_ROOT
        assert env["UV_PROJECT_ENVIRONMENT"] == str(cache.sub("scoring-venv"))
        assert env["UV_CACHE_DIR"] == str(cache.sub("uv"))
        assert all(env[key] == value for key, value in contracts.OFFLINE_ENV.items())
        assert check is False
        return SimpleNamespace(returncode=3)

    monkeypatch.setattr(scoring_launch.subprocess, "run", fake_run)
    assert main(["score"]) == 3


def test_score_reads_published_results_and_writes_contract(tmp_path, monkeypatch):
    from scripts.diarization_eval.scoring import score

    def write(path, **fields):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps({"schema": 1, "inputs": {}, **fields}).encode("utf-8")
        target.write_bytes(raw)
        return contracts.text_sha256(raw)

    recording = "med-2a"
    wav_sha, script_sha = "a" * 64, "b" * 64
    rttm = (
        "SPEAKER med-2a 1 0.000 3.000 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER med-2a 1 4.000 4.000 <NA> <NA> V02 <NA> <NA>\n"
    )
    turns = write(
        "gabaritos/med-2a.json", recording=recording, wav_sha256=wav_sha, script_sha256=script_sha,
        turns=[{"voice": "V01", "start": 0, "end": 4}, {"voice": "V02", "start": 4, "end": 8}],
    )
    (tmp_path / "gabaritos/med-2a.rttm").write_text(rttm, encoding="utf-8")
    manifest = write(
        "manifesto.json", assets=[], voices=[], recordings=[{
            "id": recording, "set": "medicao", "voices": ["V01", "V02"],
            "duration": 8.0, "overlap": 0.0, "supertonic_share": 0.0,
            "wav_sha256": wav_sha, "script_sha256": script_sha,
            "turns_sha256": turns, "rttm_sha256": contracts.text_sha256(rttm),
        }],
    )
    write(
        "palavras/med-2a.json", recording=recording,
        words=[{"start": 1, "end": 2, "text": "um", "segment": 0}],
    )
    spec = contracts.RunSpec("E5", "A", "A055", "0.55", recording, 1, 8, 2, wav_sha,
                             "c" * 64, "d" * 64)
    result = contracts.RunResult(
        spec=spec, key=spec.key(), status="ok", reason="", turns=[[0, 4, 0], [4, 8, 1]],
        t_load_s=0.5, t_proc_s=1.5, memory=contracts.Memory(), cpu_idle_before=90,
        ac_power=True, power_plan=None, first_of_session=True, versions={},
        started_at_utc="2026-12-24T12:00:00Z", window=None, dry_run=False, word_labels=[0],
    ).to_dict()
    failed = dict(result, status="falhou", reason="erro fictício", failure_kind="error")
    write("execucoes/E5-A.json", stage="E5", candidate="A", runs=[failed, result])

    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path)
    assert score.main() == 0
    output = tmp_path / "pontuacao.json"
    document = json.loads(output.read_text(encoding="utf-8"))
    contracts.validate_result("pontuacao", document)
    assert document["inputs"]["manifesto.json"] == manifest
    assert document["inputs"]["gabaritos/med-2a.json"] == turns
    [row] = document["runs"]
    assert (row["round"], row["variant"], row["repetition"]) == (1, "A055", 1)
    assert row["mapping"] == {"0": "V01", "1": "V02"}
    assert row["word_accuracy"] == row["turn_accuracy"] == 100.0
    assert row["false_alarm"] == 0.5
    assert row["miss"] == row["confusion"] == 0.0
    assert document["summary"]["A055"]["time"]["sum_s"] is None
    assert "miss_s" not in row

    (tmp_path / "gabaritos/med-2a.rttm").write_text(rttm + "\n", encoding="utf-8")
    with pytest.raises(contracts.IntegrityError, match=r"med-2a\.rttm"):
        score.score_study(tmp_path)
    assert score.main() == 3
    assert json.loads(output.read_text(encoding="utf-8")) == document


def test_word_tie_goes_to_the_first_voice():
    split_word = [(3.75, 4.25)]  # metade na V01 e metade na V02, sem sobreposição
    result = word_accuracy(REFERENCE, split_word, [0], {0: "V01", 1: "V02"})
    assert result["word_accuracy"] == 100.0


def test_turn_tie_goes_to_the_first_label():
    reference = [(0.0, 4.0, "V01")]
    both = [(0.0, 4.0, 0), (0.0, 4.0, 1)]
    assert turn_accuracy(reference, both, {0: "V02"}) == 0.0


def test_zero_length_turns_are_not_speakers():
    reference = [(0.0, 4.0, "V01"), (4.0, 8.0, "V02")]
    hypothesis = [(0.0, 4.0, "s0"), (4.0, 8.0, "s1"), (5.0, 5.0, "s2")]
    assert speaker_counts(reference, hypothesis, ["s0", "s1", None]) == {
        "speakers_true": 2,
        "speakers_found": 2,
        "speakers_with_words": 2,
    }
    result = score_recording(reference, hypothesis, 8.0)
    assert result["der"] == 0.0
    assert result["jer"] == 0.0


def test_variant_summary_takes_medians_and_peak_ram():
    """Repeticoes diferentes entre si: media e mediana dao numeros diferentes (RF-06)."""
    from scripts.diarization_eval.scoring.aggregate import variant_summary

    def rows(recording, speakers, ders, seconds, peaks):
        return [
            {
                "variant": "A055", "standard": True, "recording": recording,
                "t_load_s": 1.0, "t_proc_s": total - 1.0, "first_of_session": index == 0,
                "memory": {"peak_working_set": peak},
                "der": der, "jer": der / 2, "word_accuracy": 100 - der,
                "turn_accuracy": 100 - der / 2, "miss": der / 10, "false_alarm": 0.0,
                "confusion": 0.0, "total_s": 10.0,
                "speakers_true": speakers, "speakers_found": speakers + found,
            }
            for index, (der, total, peak, found) in enumerate(
                zip(ders, seconds, peaks, (0, 0, 3), strict=True)
            )
        ]

    recordings = {
        "med-2a": {"set": "medicao", "duration": 100.0, "supertonic_share": 0.5},
        "med-3a": {"set": "medicao", "duration": 200.0, "supertonic_share": 0.0},
        "ram-60": {"set": "ram", "duration": 3600.0, "supertonic_share": 0.0},
    }
    summary = variant_summary(
        rows("med-2a", 2, (10.0, 30.0, 80.0), (10.0, 12.0, 25.0), (100, 300, 200))
        + rows("med-3a", 3, (4.0, 6.0, 20.0), (20.0, 22.0, 60.0), (500, 400, 450))
        + rows("ram-60", 6, (7.0, 9.0, 41.0), (360.0, 370.0, 900.0), (800, 900, 700)),
        recordings, "A055",
    )

    assert summary["time"]["recordings"]["med-2a"] == {"median_s": 12.0, "first_s": 10.0}
    assert summary["time"]["sum_s"] == 34.0
    assert summary["rtf"] == pytest.approx({"med-2a": 0.12, "med-3a": 0.11, "ram-60": 370 / 3600})
    assert summary["ram"] == {"med-2a": 300, "med-3a": 500, "ram-60": 900}
    assert summary["repetitions"]["med-2a"] == {
        "count": 3, "der_median": 30.0, "der_range": 70.0,
    }
    assert summary["der_outside_measurement"] == {"ram-60": 9.0}
    assert summary["bands"]["2"]["der"] == 30.0
    assert summary["bands"]["2"]["speaker_error"] == 0
    assert summary["bands"]["3"]["der"] == 6.0
    assert summary["with_supertonic"]["bands"] == {"2": summary["bands"]["2"]}
    assert summary["without_supertonic"]["bands"] == {"3": summary["bands"]["3"]}
    assert summary["micro"] == pytest.approx(18.0)


# Casos 11 e 12 do plano (4.6): feitos à mão; todo número esperado vem da tabela do plano.
# gravação: (DER nas repetições, rótulos extras, (carga, processamento), tem Supertonic)
HAND_CASE = {
    "med-2a": ((4, 10, 40), 0, ((10, 10), (1, 17), (5, 7)), False),
    "med-2b": (20, 0, (1, 9), False),
    "med-3a": (10, 0, (1, 9), False),
    "med-3b": (30, 0, (1, 9), False),
    "med-4a": (5, (0, 1, 4), (1, 9), False),
    "med-4b": (15, 0, (1, 9), True),
    "med-5": (20, 0, (1, 9), True),
    "med-6": (10, 0, (1, 9), False),
    "med-8": (30, 3, ((2, 38), (2, 68), (2, 58)), True),
    "ram-60": ((50, 50, 20), 0, ((4, 156), (4, 116), (4, 176)), False),
}


def _publish_hand_case(folder, skip=(), no_memory=()):
    """Grava os resultados publicados do caso 11; `skip` tira execuções (recording, repetição)."""

    def write(path, **fields):
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps({"schema": 1, "inputs": {}, **fields}).encode("utf-8")
        target.write_bytes(raw)
        return contracts.text_sha256(raw)

    wav_sha, script_sha = "a" * 64, "b" * 64
    entries, runs = [], {"E5": [], "E6": []}
    for recording, (ders, extras, times, supertonic) in HAND_CASE.items():
        speakers = contracts.RECORDING_SPEAKERS[recording]
        long = recording == "ram-60"
        voices = [f"V{i + 1:02d}" for i in range(speakers)]
        reference = [(20.0 * i, 20.0 * i + 10.5, voice) for i, voice in enumerate(voices)]
        rttm = "".join(
            f"SPEAKER {recording} 1 {start:.3f} {end - start:.3f} <NA> <NA> {voice} <NA> <NA>\n"
            for start, end, voice in reference
        )
        turns_sha = write(
            f"gabaritos/{recording}.json", recording=recording, wav_sha256=wav_sha,
            script_sha256=script_sha,
            turns=[{"voice": v, "start": s, "end": e} for s, e, v in reference],
        )
        (folder / f"gabaritos/{recording}.rttm").write_text(rttm, encoding="utf-8")
        words = [
            (20.0 * i + start, 20.0 * i + end)
            for i in range(speakers)
            for start, end in ((1.0, 2.0), (10.3, 10.7))
        ]
        write(
            f"palavras/{recording}.json", recording=recording,
            words=[{"start": s, "end": e, "text": "um", "segment": 0} for s, e in words],
        )
        entries.append({
            "id": recording, "set": "ram" if long else "medicao", "voices": voices,
            "duration": 400.0 if long else 200.0, "overlap": 0.0,
            "supertonic_share": 0.5 if supertonic else 0.0, "wav_sha256": wav_sha,
            "script_sha256": script_sha, "turns_sha256": turns_sha,
            "rttm_sha256": contracts.text_sha256(rttm),
        })
        for repetition in (1, 2, 3):
            if (recording, repetition) in skip:
                continue
            index = repetition - 1
            der = ders[index] if isinstance(ders, tuple) else ders
            x = extras[index] if isinstance(extras, tuple) else extras
            load, proc = times[index] if isinstance(times[0], tuple) else times
            exception = recording == "med-2a" and repetition == 3
            if exception:
                der = 0
            turns = [
                [20.0 * i, round(20.0 * i + 10.25 - der / 10, 2), i] for i in range(speakers)
            ]
            turns += [[20.0 * i + 10.3, 20.0 * i + 10.7, 100 + i] for i in range(x)]
            if exception:
                turns.append([100.0, 108.0, 0])
            labels = [
                label for i in range(speakers) for label in (i, 100 + i if i < x else i)
            ]
            first = recording == "med-2a" and repetition in (2, 3)
            peak, base = 500_000_000, None
            if recording == "med-8":
                peak = 2_000_000_000
            if long:
                peak = (1_100_000_000, 1_490_000_000, 1_200_000_000)[index]
                base = (100_000_000, 200_000_000, 100_000_000)[index]
            if recording in no_memory:
                peak = None
            stage = "E6" if long else "E5"
            spec = contracts.RunSpec(
                stage, "A", "A055", "0.55", recording, repetition, 8, speakers, wav_sha,
                "c" * 64, "d" * 64,
            )
            runs[stage].append(contracts.RunResult(
                spec=spec, key=spec.key(), status="ok", reason="", turns=turns,
                t_load_s=load, t_proc_s=proc,
                memory=contracts.Memory(base_audio=base, peak_working_set=peak),
                cpu_idle_before=90, ac_power=True, power_plan=None, first_of_session=first,
                versions={},
                # a repetição 3 começou antes da 2
                started_at_utc=f"2026-12-24T1{(0, 2, 1)[index]}:00:00Z",
                window=None, dry_run=False, word_labels=None if long else labels,
            ).to_dict())
    write("manifesto.json", assets=[], voices=[], recordings=entries)
    for stage, rows in runs.items():
        write(f"execucoes/{stage}-A.json", stage=stage, candidate="A", runs=rows)


MEDICAO = [name for name in HAND_CASE if name != "ram-60"]


def _band_values(group, field):
    return {band: values[field] for band, values in group["bands"].items()}


def test_summary_hand_case(tmp_path):
    from scripts.diarization_eval.scoring.score import score_study

    _publish_hand_case(tmp_path)
    summary = score_study(tmp_path)["summary"]["A055"]

    for field in ("der", "jer"):
        assert _band_values(summary, field) == pytest.approx(
            {"2": 15.0, "3": 20.0, "4": 10.0, "5-8": 20.0}, abs=0.01
        )
        assert summary["macro"][field] == pytest.approx(16.25, abs=0.01)
    assert summary["micro"] == pytest.approx(17.8378, abs=0.01)

    with_st, without_st = summary["with_supertonic"], summary["without_supertonic"]
    assert _band_values(with_st, "der") == pytest.approx({"4": 15.0, "5-8": 25.0}, abs=0.01)
    assert with_st["macro"]["der"] is None
    assert with_st["micro"] == pytest.approx(23.5294, abs=0.01)
    assert _band_values(without_st, "der") == pytest.approx(
        {"2": 15.0, "3": 20.0, "4": 5.0, "5-8": 10.0}, abs=0.01
    )
    assert without_st["macro"]["der"] == pytest.approx(12.5, abs=0.01)
    assert without_st["micro"] == pytest.approx(13.0, abs=0.01)

    assert _band_values(summary, "speaker_error") == pytest.approx(
        {"2": 0.0, "3": 0.0, "4": 0.5, "5-8": 1.0}, abs=1e-9
    )
    assert summary["macro"]["speaker_error"] == pytest.approx(0.375, abs=1e-9)
    assert _band_values(summary, "word_accuracy") == pytest.approx(
        {"2": 100.0, "3": 100.0, "4": 93.75, "5-8": 93.75}, abs=0.01
    )
    assert summary["macro"]["word_accuracy"] == pytest.approx(96.875, abs=0.01)
    assert _band_values(summary, "turn_accuracy") == {"2": 100, "3": 100, "4": 100, "5-8": 100}
    assert summary["macro"]["turn_accuracy"] == 100

    assert summary["time"]["sum_s"] == pytest.approx(148.0, abs=1e-6)
    first = {name: row["first_s"] for name, row in summary["time"]["recordings"].items()}
    assert first == dict.fromkeys(HAND_CASE) | {"med-2a": 12.0}
    assert summary["rtf"] == pytest.approx(
        dict.fromkeys(MEDICAO, 0.05) | {"med-2a": 0.09, "med-8": 0.3, "ram-60": 0.4}, abs=1e-9
    )
    assert summary["ram"] == dict.fromkeys(MEDICAO, 500_000_000) | {
        "med-8": 2_000_000_000, "ram-60": 1_490_000_000,
    }
    assert summary["der_outside_measurement"] == pytest.approx({"ram-60": 50.0}, abs=0.01)
    repetitions = summary["repetitions"]
    assert {name: row["count"] for name, row in repetitions.items()} == dict.fromkeys(HAND_CASE, 3)
    assert {name: row["der_range"] for name, row in repetitions.items()} == pytest.approx(
        dict.fromkeys(HAND_CASE, 0.0) | {"med-2a": 36.0, "ram-60": 30.0}, abs=0.01
    )


def test_missing_run_gives_null_summary(tmp_path):
    from scripts.diarization_eval.scoring.score import score_study

    _publish_hand_case(tmp_path, skip={("med-3a", 3)})
    summary = score_study(tmp_path)["summary"]["A055"]

    for group in (summary, summary["without_supertonic"]):
        assert group["bands"]["3"] == dict.fromkeys(group["bands"]["2"])
        assert group["macro"] == dict.fromkeys(group["bands"]["2"])
        assert group["micro"] is None
    assert summary["time"]["sum_s"] is None
    assert summary["time"]["recordings"]["med-3a"] == {"median_s": None, "first_s": None}
    assert summary["rtf"]["med-3a"] is None
    assert summary["ram"]["med-3a"] is None
    assert summary["repetitions"]["med-3a"] == {
        "count": 2, "der_median": None, "der_range": None,
    }

    assert _band_values(summary, "der")["2"] == pytest.approx(15.0, abs=0.01)
    assert _band_values(summary, "der")["4"] == pytest.approx(10.0, abs=0.01)
    assert _band_values(summary, "der")["5-8"] == pytest.approx(20.0, abs=0.01)
    assert summary["with_supertonic"]["micro"] == pytest.approx(23.5294, abs=0.01)
    assert summary["time"]["recordings"]["med-2a"]["first_s"] == 12.0
    assert summary["der_outside_measurement"] == pytest.approx({"ram-60": 50.0}, abs=0.01)
    assert summary["ram"]["ram-60"] == 1_490_000_000


def test_recording_without_runs_or_memory_stays_as_null(tmp_path):
    """4.6: as 9 gravações aparecem sempre; RAM sem leitura é nulo, não chave ausente."""
    from scripts.diarization_eval.scoring.score import score_study

    _publish_hand_case(
        tmp_path, skip={("med-6", 1), ("med-6", 2), ("med-6", 3)}, no_memory={"med-5", "ram-60"}
    )
    summary = score_study(tmp_path)["summary"]["A055"]

    assert summary["repetitions"]["med-6"] == {"count": 0, "der_median": None, "der_range": None}
    assert summary["time"]["recordings"]["med-6"] == {"median_s": None, "first_s": None}
    assert summary["rtf"]["med-6"] is None
    assert summary["ram"]["med-6"] is None
    assert summary["ram"]["med-5"] is None
    assert summary["ram"]["ram-60"] is None
    assert summary["time"]["sum_s"] is None
