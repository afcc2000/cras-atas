"""Checagem offline de vozes distintas e geração de `R/vozes.json` (E1)."""

import hashlib
import json
import os
import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from itertools import combinations
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from scripts.diarization_eval import contracts, integrity, privacy, voices

MIN_AUC = 0.95
MAX_WER = 20.0  # %
PHRASES_PATH = contracts.FIXTURES_DIR / "frases-checagem.json"


def pair_auc(same: Sequence[float], between: Sequence[float]) -> float:
    """Chance de uma similaridade "mesma voz" passar uma "entre as duas"; empate vale meio."""
    if not len(same) or not len(between):
        raise ValueError("AUC sem similaridades")
    ordered = sorted(between)
    halves = sum(bisect_left(ordered, value) + bisect_right(ordered, value) for value in same)
    return halves / (2 * len(same) * len(ordered))


def auc_from_embeddings(first: Sequence, second: Sequence) -> float:
    """AUC do par a partir dos embeddings das falas de cada voz, por similaridade de cosseno."""
    if len(first) < 2 or len(second) < 2:
        raise ValueError("cada voz precisa de pelo menos duas falas")
    a, b = _unit(first), _unit(second)
    same = [float(x @ y) for group in (a, b) for x, y in combinations(group, 2)]
    between = [float(x @ y) for x in a for y in b]
    return pair_auc(same, between)


def _unit(vectors: Sequence) -> np.ndarray:
    matrix = np.asarray(vectors, dtype=np.float64)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.all(norms > 0):
        raise ValueError("embedding nulo")
    return matrix / norms


def greedy_entry(
    order: Sequence[str],
    auc: Mapping[frozenset[str], float],
    wer: Mapping[str, float] | None = None,
) -> list[str]:
    """Vozes aceitas, na ordem da lista: cada uma distinta de todas as já aceitas.

    Com `wer` (em %), a voz acima de 20% sai antes: não ocupa lugar nem barra outra.
    """
    if wer is not None:
        _require("WER", wer, order)
        order = [voice for voice in order if wer[voice] <= MAX_WER]
    accepted: list[str] = []
    for voice in order:
        if all(auc[frozenset((voice, other))] >= MIN_AUC for other in accepted):
            accepted.append(voice)
    return accepted


def voices_file(
    order: Sequence[str],
    auc: Mapping[frozenset[str], float],
    wer: Mapping[str, float],
    f0: Mapping[str, float],
    *,
    inputs: Mapping[str, str],
) -> dict:
    """Conteúdo de `R/vozes.json` no contrato da S1.

    `order` são os ids de `F/vozes.json`; `wer` em % e `f0` em Hz (mediana), um por voz.
    """
    _require("WER", wer, order)
    _require("F0", f0, order)
    accepted = greedy_entry(order, auc, wer)
    speaker_ids = {voice: f"V{index:02d}" for index, voice in enumerate(accepted, 1)}
    voices = []
    for voice in order:
        reason = None
        if voice not in speaker_ids:
            reason = "wer" if wer[voice] > MAX_WER else "auc"
        voices.append(
            {
                "id": voice,
                "speaker_id": speaker_ids.get(voice),
                "wer": float(wer[voice]),
                "f0_hz": float(f0[voice]),
                "accepted": voice in speaker_ids,
                "reason": reason,
            }
        )
    pairs = [
        {"a": first, "b": second, "auc": float(auc[frozenset((first, second))])}
        for first, second in combinations(order, 2)
    ]
    document = {
        "schema": contracts.SCHEMA_VERSION,
        "inputs": dict(inputs),
        "voices": voices,
        "pairs": pairs,
    }
    contracts.validate_result("vozes", document)
    return document


def _require(label: str, values: Mapping[str, float], order: Sequence[str]) -> None:
    missing = [voice for voice in order if voice not in values]
    if missing:
        raise ValueError(f"sem {label} para: {', '.join(missing)}")


def _words(text: str) -> list[str]:
    text = unicodedata.normalize("NFC", text).lower()
    return re.findall(r"[^\W_]+", text)


def _edit_count(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, actual in enumerate(hypothesis, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (expected != actual)))
        previous = row
    return previous[-1]


def word_error_rate(references: Sequence[str], hypotheses: Sequence[str]) -> float:
    words = edits = 0
    for expected, actual in zip(references, hypotheses, strict=True):
        reference = _words(expected)
        words += len(reference)
        edits += _edit_count(reference, _words(actual))
    return 100.0 * edits / words


def fundamental_frequency(samples: np.ndarray) -> float | None:
    """Mediana dos quadros vozeados, por autocorrelação normalizada entre 60 e 400 Hz."""
    rate = voices.SAMPLE_RATE
    frame_length = rate // 20
    first_lag, last_lag = round(rate / 400), round(rate / 60)
    frequencies = []
    for start in range(0, len(samples) - frame_length + 1, frame_length // 2):
        frame = samples[start : start + frame_length].astype(np.float64)
        frame -= frame.mean()
        energy = np.r_[0.0, np.cumsum(frame**2)]
        if energy[-1] == 0:
            continue
        lags = np.arange(first_lag - 1, last_lag + 2)
        corr = np.correlate(frame, frame, mode="full")[frame_length - 1 + lags]
        norm = np.sqrt(energy[frame_length - lags] * (energy[-1] - energy[lags]))
        corr = np.divide(corr, norm, out=np.zeros_like(corr), where=norm > 0)
        peak = (corr[1:-1] >= corr[:-2]) & (corr[1:-1] >= corr[2:])
        peaks = np.flatnonzero(peak & (corr[1:-1] >= 0.6))
        if peaks.size:
            strongest = corr[1:-1][peaks].max()
            lag = first_lag + peaks[corr[1:-1][peaks] >= 0.95 * strongest][0]
            frequencies.append(max(60.0, rate / lag))
    return float(np.median(frequencies)) if frequencies else None


def _offline_models(cache: contracts.StudyCache):
    asset = next(item for item in integrity.load_assets() if item.id == "check-wespeaker")
    model = integrity.asset_path(cache, asset)
    if not model.is_file():
        raise contracts.UsageError("WeSpeaker falta no cache do estudo; rode prepare (E0).")
    with model.open("rb") as asset_file:
        digest = hashlib.file_digest(asset_file, "sha256").hexdigest()
    if model.stat().st_size != asset.bytes or digest != asset.sha256:
        raise contracts.IntegrityError("WeSpeaker no cache difere do SHA-256 ou tamanho previsto.")

    from cras_atas.services.asr import install_faster_whisper_audio_adapter
    from cras_atas.services.onnx_telemetry import disable_onnx_telemetry

    disable_onnx_telemetry()
    install_faster_whisper_audio_adapter()

    from faster_whisper import WhisperModel
    from faster_whisper.utils import download_model
    from sherpa_onnx import SpeakerEmbeddingExtractor, SpeakerEmbeddingExtractorConfig

    inputs = {asset.id: digest}
    try:
        snapshot = Path(
            download_model(
                "small",
                cache_dir=str(contracts.app_models_root() / "whisper"),
                local_files_only=True,
                use_auth_token=False,
            )
        )
        for name in ("config.json", "model.bin", "tokenizer.json"):
            with (snapshot / name).open("rb") as model_file:
                inputs[f"whisper-small/{name}"] = hashlib.file_digest(
                    model_file, "sha256"
                ).hexdigest()
        for name in ("preprocessor_config.json", "vocabulary.json", "vocabulary.txt"):
            item = snapshot / name
            if item.is_file():
                inputs[f"whisper-small/{name}"] = hashlib.sha256(item.read_bytes()).hexdigest()
        whisper = WhisperModel(
            str(snapshot),
            device="cpu",
            compute_type="int8",
            local_files_only=True,
            use_auth_token=False,
        )
    except (OSError, ValueError) as exc:
        raise contracts.UsageError(
            "Faster Whisper small indisponível no cache local do app."
        ) from exc

    extractor = SpeakerEmbeddingExtractor(
        SpeakerEmbeddingExtractorConfig(model=str(model), num_threads=1, provider="cpu")
    )

    def embed(samples: np.ndarray):
        stream = extractor.create_stream()
        stream.accept_waveform(voices.SAMPLE_RATE, samples)
        stream.input_finished()
        if not extractor.is_ready(stream):
            raise contracts.UsageError("Fala curta demais para extrair o embedding.")
        return extractor.compute(stream)

    def transcribe(samples: np.ndarray) -> str:
        segments, _ = whisper.transcribe(samples, language="pt", vad_filter=True)
        return " ".join(segment.text for segment in segments)

    return embed, transcribe, inputs


def cmd_voices(_args: object) -> int:
    cache = contracts.open_cache(create=False)
    os.environ.update(contracts.OFFLINE_ENV)
    embed, transcribe, model_inputs = _offline_models(cache)
    phrases = json.loads(PHRASES_PATH.read_text(encoding="utf-8"))["phrases"]
    order = [voice["id"] for voice in voices.load_voices()]
    inputs = {
        path.name: contracts.text_sha256(path.read_bytes())
        for path in (voices.VOICES_PATH, PHRASES_PATH)
    }
    inputs.update(model_inputs)
    embeddings, wer, f0 = {}, {}, {}
    for voice in order:
        embeddings[voice], recognized, frequencies = [], [], []
        for index, phrase in enumerate(phrases, 1):
            samples, digest = voices.synthesize(voice, phrase, cache_dir=cache.root)
            inputs[f"utterances/{voice}/{index:02d}.wav"] = digest
            embeddings[voice].append(embed(samples))
            recognized.append(transcribe(samples))
            frequency = fundamental_frequency(samples)
            if frequency is not None:
                frequencies.append(frequency)
        wer[voice] = word_error_rate(phrases, recognized)
        f0[voice] = float(np.median(frequencies)) if frequencies else 0.0
    auc = {
        frozenset((a, b)): auc_from_embeddings(embeddings[a], embeddings[b])
        for a, b in combinations(order, 2)
    }
    document = voices_file(order, auc, wer, f0, inputs=inputs)
    path = contracts.RESULTS_DIR / "vozes.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".json", delete=False) as temp:
        partial = Path(temp.name)
    try:
        partial.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        privacy.ensure_publishable([partial])
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    accepted = [voice["id"] for voice in document["voices"] if voice["accepted"]]
    try:
        plan = voices.allocation(accepted)
    except ValueError as exc:
        raise contracts.UsageError(str(exc)) from exc
    print(f"Vozes aceitas: {len(accepted)}. Faixa: {plan['band']}. Matriz: vozes.json")
    return 0
