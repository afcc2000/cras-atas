"""Lista de vozes, frases, síntese com cache e alocação, com motor falso e sem modelo."""

import json
import os
import shutil
import subprocess
import sys
import types
import wave
from pathlib import Path

import numpy as np
import pytest
from scripts.diarization_eval import contracts, voices

ROOT = Path(__file__).resolve().parents[3]
STUDY = ROOT / "scripts" / "diarization_eval"
PHRASES = ROOT / "tests" / "fixtures" / "diarization_eval" / "frases-checagem.json"
TEXT = "Reunião de avaliação: não há ação pendente."


def test_voice_list_is_ordered_and_licensed() -> None:
    listed = voices.load_voices()
    confirmed = ["maria", "daniel", "cadu", "faber", "jeff", "edresson"]
    assert [voice["id"] for voice in listed] == confirmed + [f"supertonic-{n}" for n in range(10)]
    assert [voice["sid"] for voice in listed[6:]] == list(range(10))
    for voice in listed:
        assert voice["origin"] and voice["license"]
        assert voice["engine"] in {"sapi", "onecore", "piper", "supertonic"}
    assert [voice["gender"] for voice in listed[:2]] == ["F", "M"]
    assert all(voice["gender"] is None for voice in listed[2:])


def test_check_phrases_are_twenty_and_distinct() -> None:
    phrases = json.loads(PHRASES.read_text(encoding="utf-8"))["phrases"]
    assert len(phrases) == len(set(phrases)) == 20
    for phrase in phrases:
        assert phrase.strip() == phrase and len(phrase.split()) >= 6
        assert not any(char.isdigit() for char in phrase)


class FakeEngine:
    def __init__(self, rate: int = 16_000) -> None:
        self.calls: list[tuple[str, str]] = []
        self.rate = rate

    def __call__(self, voice: dict, text: str, cache_dir: Path):
        self.calls.append((voice["id"], text))
        samples = np.full(160, 0.25 * len(self.calls), dtype=np.float32)
        return samples, self.rate


@pytest.fixture
def prepared_cache() -> Path:
    return contracts.open_cache().root


@pytest.mark.parametrize("explicit", [False, True], ids=["ambiente", "argumento"])
def test_cache_per_voice_and_text(prepared_cache: Path, explicit: bool) -> None:
    engine = FakeEngine()
    args = {"cache_dir": prepared_cache} if explicit else {}

    def say(voice_id: str, text: str):
        return voices.synthesize(voice_id, text, engine=engine, **args)

    first, first_sha = say("cadu", "olá")
    again, again_sha = say("cadu", "olá")
    assert len(engine.calls) == 1
    assert first_sha == again_sha and np.array_equal(first, again)
    assert first.dtype == np.float32 and first.shape == (160,) and first[0] == 0.25
    say("cadu", "outra frase")
    say("faber", "olá")
    assert len(engine.calls) == 3
    assert len(list((prepared_cache / "utterances").rglob("*.wav"))) == 3
    assert not list(prepared_cache.rglob("*.part"))


def test_other_rates_are_resampled_to_16k(prepared_cache: Path) -> None:
    seen = []

    def resample(samples, rate):
        seen.append(rate)
        return samples[::2]

    samples, _ = voices.synthesize(
        "cadu", "olá", cache_dir=prepared_cache, engine=FakeEngine(32_000), resample=resample
    )
    assert seen == [32_000] and samples.shape == (80,)


@pytest.mark.parametrize("explicit", [False, True], ids=["ambiente", "argumento"])
@pytest.mark.parametrize("protected", [False, True], ids=["sem-marcador", "cache-app"])
def test_synthesis_refuses_cache_before_any_write(
    explicit: bool, protected: bool, app_models: Path, study_cache: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    folder = app_models if protected else study_cache
    folder.mkdir(parents=True)
    (folder / "sentinela.txt").write_text("intacto", encoding="utf-8")
    args = {"cache_dir": folder} if explicit else {}
    if not explicit:
        monkeypatch.setenv("DIAR_EVAL_CACHE", str(folder))
    engine = FakeEngine()
    reason = "cache de modelos do app" if protected else "marcador"
    with pytest.raises(contracts.UsageError, match=reason):
        voices.synthesize("cadu", "texto fictício", engine=engine, **args)
    assert not engine.calls
    assert sorted(path.name for path in folder.iterdir()) == ["sentinela.txt"]


def test_cache_folder_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DIAR_EVAL_CACHE", raising=False)
    with pytest.raises(contracts.UsageError, match="DIAR_EVAL_CACHE"):
        voices.synthesize("cadu", "olá", engine=FakeEngine())
    with pytest.raises(ValueError, match="desconhecida"):
        voices.synthesize("ninguem", "olá", cache_dir=Path("x"), engine=FakeEngine())


@pytest.mark.parametrize(
    ("voice_id", "script", "name"),
    [
        ("maria", "tts_sapi.ps1", "Microsoft Maria Desktop"),
        ("daniel", "tts_onecore.ps1", "Microsoft Daniel"),
    ],
)
def test_windows_text_goes_by_utf8_file(
    prepared_cache: Path, monkeypatch: pytest.MonkeyPatch, voice_id: str, script: str, name: str
) -> None:
    seen = {}

    def fake_run(args, **kwargs):
        seen["args"] = args
        seen["shell"] = kwargs["shell"]
        seen["text"] = Path(args[args.index("-TextPath") + 1]).read_bytes()
        with wave.open(args[args.index("-OutputPath") + 1], "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16_000)
            wav.writeframes(np.full(32, 8192, dtype="<i2").tobytes())
        return subprocess.CompletedProcess(args, 0, b"", b"")

    monkeypatch.setattr(voices.subprocess, "run", fake_run)
    samples, _ = voices.synthesize(voice_id, TEXT, cache_dir=prepared_cache)
    assert seen["text"] == TEXT.encode("utf-8")
    assert not seen["shell"]
    assert not any(TEXT in part or "Reunião" in part for part in seen["args"])
    assert Path(seen["args"][seen["args"].index("-File") + 1]) == STUDY / script
    assert seen["args"][seen["args"].index("-VoiceName") + 1] == name
    assert samples.shape == (32,) and samples[0] == 0.25
    assert not list(prepared_cache.rglob("text.txt"))


def test_windows_failure_is_reported(prepared_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 3, b"", b"")

    monkeypatch.setattr(voices.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match=r"maria.*3"):
        voices.synthesize("maria", "olá", cache_dir=prepared_cache)


def fake_sherpa(seen: dict) -> types.ModuleType:
    class Config:
        def __init__(self, **kwargs) -> None:
            self.__dict__.update(kwargs)

        def validate(self) -> bool:
            return True

    class GenerationConfig:
        # Como no pacote real: `extra` devolve uma cópia; só a atribuição inteira vale.
        def __init__(self) -> None:
            self.sid = 0
            self._extra: dict[str, str] = {}

        @property
        def extra(self) -> dict[str, str]:
            return dict(self._extra)

        @extra.setter
        def extra(self, value: dict[str, str]) -> None:
            self._extra = dict(value)

    class OfflineTts:
        def __init__(self, config) -> None:
            seen["config"] = config

        def generate(self, text, *args, **kwargs):
            seen["generate"] = (text, args, kwargs)
            return types.SimpleNamespace(samples=[0.5] * 10, sample_rate=16_000)

    module = types.ModuleType("sherpa_onnx")
    module.OfflineTts = OfflineTts
    module.GenerationConfig = GenerationConfig
    for name in (
        "OfflineTtsConfig",
        "OfflineTtsModelConfig",
        "OfflineTtsVitsModelConfig",
        "OfflineTtsSupertonicModelConfig",
    ):
        setattr(module, name, Config)
    return module


def install(cache: Path, voice_id: str) -> None:
    voice = next(v for v in voices.load_voices() if v["id"] == voice_id)
    folder = cache / "voices" / voice["package"]
    folder.mkdir(parents=True)
    for name in voices.package_files(voice):
        if name.endswith("-data"):
            (folder / name).mkdir()
        else:
            (folder / name).write_bytes(b"x")


def test_piper_has_no_noise(prepared_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake_sherpa(seen))
    install(prepared_cache, "cadu")
    voices.synthesize("cadu", "olá", cache_dir=prepared_cache)
    vits = seen["config"].model.vits
    assert (vits.noise_scale, vits.noise_scale_w) == (0.0, 0.0)
    assert Path(vits.model).name == "pt_BR-cadu-medium.onnx"
    assert seen["generate"] == ("olá", (), {"sid": 0, "speed": 1.0})


def test_supertonic_gets_portuguese_and_seed(
    prepared_cache: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict = {}
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake_sherpa(seen))
    install(prepared_cache, "supertonic-3")
    voices.synthesize("supertonic-3", "olá", cache_dir=prepared_cache)
    generation = seen["generate"][1][0]
    assert generation.sid == 3
    assert generation.extra == {"lang": "pt", "seed": str(voices.SUPERTONIC_SEED)}


def test_missing_voice_files_stop(prepared_cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake_sherpa({}))
    with pytest.raises(FileNotFoundError, match="voices/vits-piper-pt_BR-jeff-medium"):
        voices.synthesize("jeff", "olá", cache_dir=prepared_cache)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell 5.1")
@pytest.mark.parametrize("script", ["tts_sapi.ps1", "tts_onecore.ps1"])
def test_powershell_scripts_parse(script: str) -> None:
    path = STUDY / script
    assert path.read_bytes().isascii()
    command = (
        "$errors = $null; "
        "$null = [System.Management.Automation.Language.Parser]::ParseFile("
        "$env:PS1_UNDER_TEST, [ref]$null, [ref]$errors); "
        "if ($PSVersionTable.PSVersion.Major -ne 5) { exit 2 }; "
        "$errors | ForEach-Object { $_.Message }; exit $errors.Count"
    )
    result = subprocess.run(  # noqa: S603 - executável fixo e comando fixo
        [shutil.which("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", command],
        env={**os.environ, "PS1_UNDER_TEST": str(path)},
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout


def test_allocation_table() -> None:
    accepted = [f"v{number}" for number in range(1, 15)]

    def positions(plan: dict, recording: str) -> list[int]:
        return [accepted.index(voice) + 1 for voice in plan["recordings"][recording]]

    plan = voices.allocation(accepted)
    expected = {
        "med-2a": [1, 2],
        "med-2b": [3, 4],
        "med-3a": [1, 3, 5],
        "med-3b": [2, 4, 6],
        "med-4a": [1, 2, 3, 4],
        "med-4b": [3, 4, 5, 6],
        "med-5": [1, 2, 3, 4, 5],
        "med-6": [1, 2, 3, 4, 5, 6],
        "med-8": list(range(1, 9)),
        "ram-60": list(range(1, 9)),
        "estresse-10": list(range(1, 11)),
        "cal-2": [9, 10],
        "cal-3": [11, 12, 13],
        "cal-4": [9, 11, 12, 14],
        "cal-6": [9, 10, 11, 12, 13, 14],
    }
    assert {name: positions(plan, name) for name in plan["recordings"]} == expected
    assert plan["calibration_repeats_measurement"] is False
    assert plan["voice_ids"]["v1"] == "V01" and plan["voice_ids"]["v14"] == "V14"

    fewer = voices.allocation(accepted[:13])
    assert positions(fewer, "cal-2") == [5, 6]
    assert positions(fewer, "cal-3") == [1, 4, 6]
    assert positions(fewer, "cal-4") == [2, 3, 5, 6]
    assert positions(fewer, "cal-6") == [1, 2, 3, 4, 5, 6]
    assert fewer["calibration_repeats_measurement"] is True
    assert "estresse-10" not in voices.allocation(accepted[:9])["recordings"]
