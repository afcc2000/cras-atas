"""CA-DIAR-02: os dois casos feitos à mão da seção 4.6 do plano."""

import pytest
from scripts.diarization_eval.scoring.score import optimal_mapping, score_recording


def test_mapping_omits_labels_with_no_overlap():
    assert optimal_mapping([(0, 4, "V01")], [(4, 8, "2")], 8) == {}

FOUR_PLACES = 5e-5

CASE_1 = {
    "reference": [(0.0, 10.0, "V01"), (10.0, 20.0, "V02")],
    "hypothesis": [(0.0, 12.0, "s0"), (12.0, 20.0, "s1")],
    "duration": 20.0,
}
CASE_2 = {
    "reference": [(0.0, 10.0, "V01"), (8.0, 12.0, "V02")],
    "hypothesis": [(0.0, 10.0, "s0"), (10.0, 12.0, "s1"), (12.5, 13.5, "s2")],
    "duration": 14.0,
}


def approx(expected: dict[str, float]):
    return pytest.approx(expected, abs=FOUR_PLACES)


def test_hand_case_confusion():
    assert score_recording(**CASE_1) == approx(
        {
            "total_s": 19.0,
            "miss": 0.0,
            "false_alarm": 0.0,
            "confusion": 1.75,
            "der": 9.2105,
            "der_no_collar": 10.0,
            "der_skip_overlap": 9.2105,
            "jer": 16.9883,
        }
    )


def test_hand_case_overlap_miss_false_alarm():
    assert score_recording(**CASE_2) == approx(
        {
            "total_s": 12.0,
            "miss": 1.5,
            "false_alarm": 1.0,
            "confusion": 0.0,
            "der": 20.8333,
            "der_no_collar": 21.4286,
            # sem 8-10 s: 9 s de fala avaliada e só o 1 s de alarme falso
            "der_skip_overlap": 11.1111,
            "jer": 25.0,
        }
    )


def test_same_speaker_turns_that_touch_or_cross_are_merged():
    split = CASE_1 | {
        "reference": [
            (0.0, 5.0, "V01"),
            (5.0, 10.0, "V01"),
            (10.0, 16.0, "V02"),
            (14.0, 20.0, "V02"),
        ],
        "hypothesis": [(0.0, 7.0, "s0"), (6.0, 12.0, "s0"), (12.0, 20.0, "s1")],
    }

    assert score_recording(**split) == approx(score_recording(**CASE_1))


def test_hand_case_three_uses_first_reference_voice_on_word_tie():
    from scripts.diarization_eval.scoring.score import optimal_mapping, word_accuracy

    reference = [(0.0, 4.0, "V02"), (4.0, 8.0, "V01")]
    hypothesis = [(0.0, 3.9, "s0"), (3.9, 8.0, "s1")]
    mapping = optimal_mapping(reference, hypothesis, 8.0)
    result = word_accuracy(reference, [(1.0, 2.0), (3.75, 4.25)], ["s0", "s1"], mapping)
    assert result == approx({"word_accuracy": 50.0, "words_scored": 2, "words_excluded": 0})


def test_hand_case_four_uses_first_hypothesis_label_on_turn_tie():
    from scripts.diarization_eval.scoring.score import optimal_mapping, turn_accuracy

    reference = [(0.0, 4.0, "V01"), (4.0, 8.0, "V02")]
    hypothesis = [(0.0, 2.0, "s1"), (2.0, 4.0, "s0"), (4.0, 8.0, "s1")]
    mapping = optimal_mapping(reference, hypothesis, 8.0)
    assert mapping == {"s0": "V01", "s1": "V02"}
    assert turn_accuracy(reference, hypothesis, mapping) == pytest.approx(50.0)


def test_mapping_tie_follows_the_written_rule():
    reference = [(0.0, 10.0, "V01"), (10.0, 14.0, "V02")]
    hypothesis = [(6.25, 14.0, "s0")]
    assert optimal_mapping(reference, hypothesis, 14.0) == {"s0": "V01"}
    result = score_recording(reference, hypothesis, 14.0)
    assert result["der"] == pytest.approx(73.0769, abs=FOUR_PLACES)
    assert result["jer"] == pytest.approx(86.5385, abs=FOUR_PLACES)


def test_hand_case_six_mapping_tie_uses_label_that_starts_first():
    from scripts.diarization_eval.scoring.score import optimal_mapping, turn_accuracy, word_accuracy

    reference = [(0.0, 8.0, "V01")]
    hypothesis = [(0.0, 4.0, "s1"), (4.0, 8.0, "s0")]
    mapping = optimal_mapping(reference, hypothesis, 8.0)
    assert mapping == {"s1": "V01"}
    result = word_accuracy(
        reference,
        [(1.0, 2.0), (2.0, 3.0), (6.0, 7.0)],
        ["s1", "s1", "s0"],
        mapping,
    )
    assert result["word_accuracy"] == pytest.approx(66.6667, abs=FOUR_PLACES)
    assert turn_accuracy(reference, hypothesis, mapping) == pytest.approx(100.0)


def test_reads_turns_from_groundtruth_file(tmp_path):
    import json

    from scripts.diarization_eval.scoring.score import read_turns_file

    path = tmp_path / "ensaio-2.json"
    path.write_text(
        json.dumps({"schema": 1, "turns": [{"voice": "V01", "start": 0, "end": 1.25}]}),
        encoding="utf-8",
    )
    assert read_turns_file(path) == [(0.0, 1.25, "V01")]


def test_mapping_tie_has_a_single_winner():
    cases = [
        (
            [(0.0, 5.0, "V01")],
            [(0.0, 5.0, "s0"), (7.0, 8.0, "s0"), (0.0, 5.0, "s1")],
            {"s1": "V01"},
        ),
        (
            [(0.0, 5.0, "V01")],
            [(0.0, 5.0, "s2"), (7.0, 8.2, "s2"), (0.0, 5.0, "s10"), (7.0, 8.1, "s10")],
            {"s10": "V01"},
        ),
        (
            [(0.0, 5.0, "V01")],
            [(0.0, 5.0, "s2"), (0.0, 5.0, "s10")],
            {"s2": "V01"},
        ),
    ]
    for reference, hypothesis, expected in cases:
        assert optimal_mapping(reference, hypothesis, 8.0) == expected

    first = score_recording(cases[0][0], cases[0][1], 8.0)
    second = score_recording(cases[1][0], cases[1][1], 8.0)
    third = score_recording(cases[2][0], cases[2][1], 8.0)
    assert first["der"] == pytest.approx(122.2222, abs=FOUR_PLACES)
    assert first["jer"] == pytest.approx(0.0)
    assert second["jer"] == pytest.approx(18.1818, abs=FOUR_PLACES)
    assert third["der"] == pytest.approx(100.0)
    assert third["jer"] == pytest.approx(0.0)


def test_optional_stage_stays_out_of_the_summary(tmp_path):
    """Emenda 4: a E7 em med-* com 8 threads é só informação (plano 4.3)."""
    import json

    from scripts.diarization_eval import contracts
    from scripts.diarization_eval.scoring.score import score_study

    def write(path, **fields):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps({"schema": 1, "inputs": {}, **fields}).encode("utf-8")
        target.write_bytes(raw)
        return contracts.text_sha256(raw)

    recording, wav_sha, script_sha = "med-2a", "a" * 64, "b" * 64
    rttm = (
        "SPEAKER med-2a 1 0.000 4.000 <NA> <NA> V01 <NA> <NA>\n"
        "SPEAKER med-2a 1 4.000 4.000 <NA> <NA> V02 <NA> <NA>\n"
    )
    turns_sha = write(
        "gabaritos/med-2a.json", recording=recording, wav_sha256=wav_sha, script_sha256=script_sha,
        turns=[{"voice": "V01", "start": 0, "end": 4}, {"voice": "V02", "start": 4, "end": 8}],
    )
    (tmp_path / "gabaritos/med-2a.rttm").write_text(rttm, encoding="utf-8")
    write(
        "manifesto.json", assets=[], voices=[], recordings=[{
            "id": recording, "set": "medicao", "voices": ["V01", "V02"],
            "duration": 8.0, "overlap": 0.0, "supertonic_share": 0.0,
            "wav_sha256": wav_sha, "script_sha256": script_sha,
            "turns_sha256": turns_sha, "rttm_sha256": contracts.text_sha256(rttm),
        }],
    )
    write(
        "palavras/med-2a.json", recording=recording,
        words=[{"start": 1, "end": 2, "text": "um", "segment": 0}],
    )

    def run(stage, repetition, turns, seconds, variant="Acal", **extra):
        candidate = variant[0]
        spec = contracts.RunSpec(
            stage, candidate, variant, "0.60", recording, repetition, 8, 2, wav_sha,
            "c" * 64, "d" * 64,
        )
        return contracts.RunResult(
            spec=spec, key=spec.key(), status="ok", reason="", turns=turns,
            t_load_s=0.5, t_proc_s=seconds, memory=contracts.Memory(), cpu_idle_before=90,
            ac_power=True, power_plan=None, first_of_session=repetition == 1, versions={},
            started_at_utc="2026-12-24T12:00:00Z", window=None, dry_run=False, **extra,
        ).to_dict()

    write("execucoes/E5-A.json", stage="E5", candidate="A", runs=[
        run("E5", repetition, [[0, 4, 0], [4, 8, 1]], 1.5, word_labels=[0])
        for repetition in (1, 2, 3)
    ])
    without = score_study(tmp_path)

    write("execucoes/E7-A.json", stage="E7", candidate="A",
          runs=[run("E7", 1, [[0, 8, 0]], 99.0)])
    # variante que só existe na E7 não pode abrir uma linha vazia no resumo
    write("execucoes/E7-B.json", stage="E7", candidate="B",
          runs=[run("E7", 1, [[0, 8, 0]], 99.0, variant="Bcal")])
    with_e7 = score_study(tmp_path)

    assert with_e7["summary"] == without["summary"]
    assert with_e7["runs"] == without["runs"]
    assert list(with_e7["summary"]) == ["Acal"]
    assert with_e7["summary"]["Acal"]["repetitions"]["med-2a"]["count"] == 3
    assert with_e7["summary"]["Acal"]["time"]["sum_s"] == 2.0
