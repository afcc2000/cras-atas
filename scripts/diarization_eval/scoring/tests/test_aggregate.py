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
    assert document["summary"]["A055"]["time"]["sum_s"] == 2.0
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
