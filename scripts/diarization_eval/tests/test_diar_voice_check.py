"""AUC entre vozes, entrada gulosa e faixa reduzida (CA-DIAR-06), com números feitos à mão."""

import json
import os
from pathlib import Path

import numpy as np
import pytest
from scripts.diarization_eval import contracts, privacy, voice_check, voices
from scripts.diarization_eval.__main__ import main


def test_auc_known_values() -> None:
    # 2 x 2 pares: três vitórias e um empate, que vale meio.
    assert voice_check.pair_auc([0.9, 0.8], [0.1, 0.8]) == 0.875
    assert voice_check.pair_auc([0.9, 0.7], [0.1, 0.2]) == 1.0
    assert voice_check.pair_auc([0.1], [0.9, 0.7]) == 0.0
    assert voice_check.pair_auc([0.5, 0.5], [0.5, 0.5, 0.5]) == 0.5
    with pytest.raises(ValueError):
        voice_check.pair_auc([], [0.1])


def test_auc_from_embeddings_uses_both_voices() -> None:
    # Voz a: dois vetores iguais; voz b: dois ortogonais entre si.
    # Mesma voz: a-a = 1, b-b = 0. Entre as duas: 1, 0, 1, 0.
    a = [[1.0, 0.0], [2.0, 0.0]]
    b = [[1.0, 0.0], [0.0, 1.0]]
    assert voice_check.auc_from_embeddings(a, b) == 0.5
    assert voice_check.auc_from_embeddings([[1, 0], [1, 0]], [[0, 1], [0, 1]]) == 1.0
    with pytest.raises(ValueError):
        voice_check.auc_from_embeddings([[1.0, 0.0]], b)


def matrix(order: list[str], low: dict[tuple[str, str], float] | None = None) -> dict:
    values = {
        frozenset((first, second)): 1.0
        for index, first in enumerate(order)
        for second in order[index + 1 :]
    }
    for pair, value in (low or {}).items():
        values[frozenset(pair)] = value
    return values


def test_greedy_order_and_threshold() -> None:
    order = ["a", "b", "c"]
    at_limit = voice_check.pair_auc([1.0] * 19 + [0.0], [0.5])
    below = voice_check.pair_auc([1.0] * 949 + [0.0] * 51, [0.5])
    assert (at_limit, below) == (0.95, 0.949)
    assert voice_check.greedy_entry(order, matrix(order, {("a", "b"): at_limit})) == order
    assert voice_check.greedy_entry(order, matrix(order, {("a", "b"): below})) == ["a", "c"]
    # A ordem da lista decide quem fica quando duas vozes se confundem.
    low = matrix(order, {("a", "b"): 0.5})
    assert voice_check.greedy_entry(["b", "a", "c"], low) == ["b", "c"]
    # Precisa ser distinta de todas as já aceitas, não só da anterior.
    assert voice_check.greedy_entry(order, matrix(order, {("a", "c"): 0.5})) == ["a", "b"]


def test_wer_filter_comes_first() -> None:
    order = ["a", "b", "c"]
    # "a" reprova no WER (20,1%) e se confunde com "b": não ocupa lugar nem barra "b".
    low = matrix(order, {("a", "b"): 0.5})
    wer = {"a": 20.1, "b": 20.0, "c": 0.0}
    assert voice_check.greedy_entry(order, low, wer) == ["b", "c"]
    assert voice_check.greedy_entry(order, low, {**wer, "a": 20.0}) == ["a", "c"]
    with pytest.raises(ValueError, match="WER"):
        voice_check.greedy_entry(order, low, {"a": 0.0})


def test_voices_file_has_the_contract_fields() -> None:
    order = ["a", "b", "c", "d"]
    auc = matrix(order, {("b", "c"): 0.5})
    wer = {"a": 25.0, "b": 3.5, "c": 0.0, "d": 20.0}
    f0 = {"a": 100.0, "b": 210.5, "c": 99.0, "d": 180.0}
    inputs = {"frases-checagem.json": "a" * 64}
    written = json.loads(json.dumps(voice_check.voices_file(order, auc, wer, f0, inputs=inputs)))
    contracts.validate_result("vozes", written)

    assert set(written) == {"schema", "inputs", "voices", "pairs"}
    assert written["inputs"] == inputs
    assert written["schema"] == 1
    fields = ("id", "speaker_id", "wer", "f0_hz", "accepted", "reason")
    assert [tuple(voice) for voice in written["voices"]] == [fields] * 4
    assert [tuple(voice.values()) for voice in written["voices"]] == [
        ("a", None, 25.0, 100.0, False, "wer"),
        ("b", "V01", 3.5, 210.5, True, None),
        ("c", None, 0.0, 99.0, False, "auc"),
        ("d", "V02", 20.0, 180.0, True, None),
    ]
    # Um item por par, também das vozes recusadas.
    pairs = [(pair["a"], pair["b"], pair["auc"]) for pair in written["pairs"]]
    assert pairs == [
        ("a", "b", 1.0),
        ("a", "c", 1.0),
        ("a", "d", 1.0),
        ("b", "c", 0.5),
        ("b", "d", 1.0),
        ("c", "d", 1.0),
    ]
    with pytest.raises(ValueError, match="F0"):
        voice_check.voices_file(order, auc, wer, {"a": 100.0}, inputs=inputs)


def test_speaker_ids_are_the_same_as_in_the_allocation() -> None:
    order = accepted(7)
    written = voice_check.voices_file(
        order, matrix(order), dict.fromkeys(order, 0.0), dict.fromkeys(order, 120.0), inputs={}
    )
    ids = {voice["id"]: voice["speaker_id"] for voice in written["voices"]}
    assert ids == voices.allocation(order)["voice_ids"]


def accepted(count: int) -> list[str]:
    return [f"voz-{number}" for number in range(1, count + 1)]


def test_reduced_band_is_declared() -> None:
    for count in (6, 7):
        plan = voices.allocation(accepted(count))
        assert plan["band"] == "5-6"
        assert plan["recordings"]["med-6b"] == accepted(6)
        assert plan["recordings"]["ram-60"] == accepted(6)
        assert plan["pitch_variants"] == {"ram-60": [1, 2]}
        assert "med-8" not in plan["recordings"]
        assert "estresse-10" not in plan["recordings"]
    full = voices.allocation(accepted(8))
    assert (full["band"], full["pitch_variants"]) == ("5-8", {})
    assert "med-6b" not in full["recordings"]
    with pytest.raises(ValueError, match="Maestro"):
        voices.allocation(accepted(5))


def test_wer_counts_edits_across_sentences() -> None:
    assert voice_check.word_error_rate(
        ["Olá,  MUNDO!", "Um dois três quatro"], ["olá mundo", "um três quatro extra outra"]
    ) == 50.0
    assert voice_check.word_error_rate(["Tudo bem?"], [""]) == 100.0


@pytest.mark.parametrize("hz", [60, 200, 400])
def test_f0_uses_the_voice_period(hz: int) -> None:
    t = np.arange(voices.SAMPLE_RATE // 2) / voices.SAMPLE_RATE
    assert voice_check.fundamental_frequency(np.sin(2 * np.pi * hz * t)) == pytest.approx(
        hz, abs=1.0
    )
    assert voice_check.fundamental_frequency(np.zeros_like(t)) is None


def test_voices_requires_prepared_neutral_model(capsys: pytest.CaptureFixture) -> None:
    contracts.open_cache()
    assert main(["voices"]) == 2
    assert "WeSpeaker falta" in capsys.readouterr().err


@pytest.mark.parametrize("count, refuse_publication", [(5, False), (6, False), (6, True)])
def test_cli_checks_all_phrases_and_writes_the_matrix(
    count: int, refuse_publication: bool, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture,
) -> None:
    cache = contracts.open_cache()
    monkeypatch.setattr(contracts, "RESULTS_DIR", tmp_path / "results")
    order = accepted(count)
    monkeypatch.setattr(voices, "load_voices", lambda: [{"id": voice} for voice in order])
    calls = []

    def synthesize(voice: str, text: str, *, cache_dir: Path):
        assert cache_dir == cache.root
        calls.append((voice, text))
        return np.array([order.index(voice)], dtype=np.float32), "b" * 64

    phrases = json.loads(voice_check.PHRASES_PATH.read_text(encoding="utf-8"))["phrases"]
    transcribed = iter(phrases * count)

    def offline_models(study_cache: contracts.StudyCache):
        assert study_cache == cache
        assert all(os.environ[key] == value for key, value in contracts.OFFLINE_ENV.items())
        return (
            lambda audio: np.eye(count)[int(audio[0])],
            lambda _audio: next(transcribed),
            {"check-wespeaker": "c" * 64},
        )

    monkeypatch.setattr(voices, "synthesize", synthesize)
    monkeypatch.setattr(voice_check, "_offline_models", offline_models)
    monkeypatch.setattr(voice_check, "fundamental_frequency", lambda _audio: 200.0)

    if refuse_publication:
        rejected = []

        def refuse(paths: list[Path]) -> None:
            [partial] = paths
            assert partial.parent == contracts.RESULTS_DIR
            assert partial.is_file()
            rejected.append(partial)
            raise privacy.PrivacyError("recusa fictícia de privacidade")

        monkeypatch.setattr(privacy, "ensure_publishable", refuse)
        assert main(["voices"]) == 2
        assert len(rejected) == 1
        assert not list(contracts.RESULTS_DIR.iterdir())
        assert "recusa fictícia de privacidade" in capsys.readouterr().err
        return

    assert main(["voices"]) == (0 if count == 6 else 2)
    assert calls == [(voice, phrase) for voice in order for phrase in phrases]
    path = contracts.RESULTS_DIR / "vozes.json"
    written = json.loads(path.read_text(encoding="utf-8"))
    contracts.validate_result("vozes", written)
    assert written["inputs"]["check-wespeaker"] == "c" * 64
    assert written["inputs"]["utterances/voz-1/20.wav"] == "b" * 64
    assert [voice["id"] for voice in written["voices"] if voice["accepted"]] == order
    assert len(written["pairs"]) == count * (count - 1) // 2
    output = capsys.readouterr()
    assert ("5-6" in output.out) if count == 6 else ("Maestro" in output.err)
