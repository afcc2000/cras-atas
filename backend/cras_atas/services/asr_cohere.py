"""ASR PT-BR com Cohere Transcribe 2.0 nano em ONNX Runtime CPU (ADR-0006), sem `torch` e sem `av`.

Atribuicao (Apache License 2.0, http://www.apache.org/licenses/LICENSE-2.0):
- Modelo e cabecas de alinhamento: Cohere Labs, `CohereLabs/cohere-transcribe-2.0-nano`.
- Exportacao ONNX, empacotamento `byte-shuffle-gzip-v1` e scripts de referencia
  (`transcribe.py`, `word_timestamps.py`): Masterx, `whisperian/cohere-transcribe-2.0-nano-onnx`.
- Alinhamento de palavras (CTC Viterbi + programacao dinamica de fronteiras) derivado do
  `CohereAsrV2` do Hugging Face Transformers: Copyright 2026 Cohere and the HuggingFace Inc. team.
Esta e uma adaptacao: o front-end `torch.stft` foi portado para NumPy puro e o resultado e
convertido nos DTOs `RawASRSegment`/`WordTimestamp` consumidos por `alignment.py`.

Fluxo: audio 16 kHz mono -> chunks de ate 35 s (corte no trecho de menor energia) ->
log-Mel 128 (NumPy) -> encoder -> cache cruzado -> decoder guloso com KV-cache ->
texto + palavras com timestamps (cabecas `word_timestamp_logits`/`word_boundary_logits`).
"""

from __future__ import annotations

import itertools
import json
import logging
import math
import threading
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from cras_atas.config import COHERE_MODEL_DIRNAME, has_cohere_model
from cras_atas.logging_utils import LOGGER_NAME
from cras_atas.schemas import RawASRSegment, WordTimestamp
from cras_atas.services.asr import ASRError, ASRModelUnavailableError
from cras_atas.services.audio import TARGET_SAMPLE_RATE, AudioDecodeError
from cras_atas.services.models import ModelError, ensure_cohere_model

if TYPE_CHECKING:
    from tokenizers import Tokenizer

    from cras_atas.config import Settings

logger = logging.getLogger(f"{LOGGER_NAME}.asr_cohere")

Downloader = Callable[[str, Path], None]

COHERE_LANGUAGE = "pt"
TRANSCRIPT_MODES = ("verbatim", "clean")
GRAPH_ENCODER = "encoder/model_with_timestamps.onnx"
GRAPH_CACHE_INIT = "cache_init/model.onnx"
GRAPH_DECODER = "decoder/model.onnx"
GRAPH_ALIGNMENT = "alignment/model.onnx"
SESSION_GRAPHS = (GRAPH_ENCODER, GRAPH_CACHE_INIT, GRAPH_DECODER, GRAPH_ALIGNMENT)
METASPACE = "▁"
MIN_SEGMENT_SEC = 0.01
# Quebra de segmento (apenas granularidade; o texto e preservado integralmente).
SENTENCE_END = (".", "!", "?", "…")
SEGMENT_PAUSE_SEC = 0.8

_UNAVAILABLE_MESSAGE = (
    "Modelo Cohere Transcribe indisponivel. Baixe os pesos (download-models.ps1 -IncludeCohere) "
    "ou use o faster-whisper."
)
_FAILED_MESSAGE = "Falha ao transcrever o audio com o Cohere Transcribe."


# --- Front-end log-Mel (porte NumPy de `torch.stft` + normalizacao por canal) ---------------------


def extract_log_mel_features(
    audio: np.ndarray,
    tables: np.ndarray,
    *,
    n_fft: int = 512,
    win_length: int = 400,
    hop_length: int = 160,
    feature_bins: int = 128,
    preemphasis: float = 0.97,
    dither: float = 1e-5,
) -> dict[str, np.ndarray]:
    """Features `(1, T, 128)` float32 + mascara `(1, T)` bool, equivalentes ao `torch.stft`.

    `tables` = `frontend.f32`: janela de `win_length` amostras seguida da matriz Mel
    `feature_bins x (n_fft // 2 + 1)`.
    """
    wave_in = np.asarray(audio, dtype=np.float32).reshape(-1)
    count = int(wave_in.shape[0])
    valid_frames = count // hop_length
    if valid_frames < 2:
        raise ValueError("Audio precisa de ao menos dois quadros de features (20 ms).")
    bins = n_fft // 2 + 1
    tables = np.asarray(tables, dtype=np.float32).reshape(-1)
    if tables.shape[0] != win_length + feature_bins * bins:
        raise ValueError("Tabela do front-end com tamanho inesperado.")

    # Dither deterministico (semente = numero de amostras), como no front-end de referencia.
    rng = np.random.default_rng(count)
    wave = wave_in.astype(np.float32, copy=True)
    wave += np.float32(dither) * rng.standard_normal(count).astype(np.float32)
    pre = np.empty_like(wave)
    pre[0] = wave[0]
    pre[1:] = wave[1:] - np.float32(preemphasis) * wave[:-1]

    # Janela de `win_length` centralizada em `n_fft` (mesmo padding do `torch.stft`).
    pad_l = (n_fft - win_length) // 2
    window = np.zeros(n_fft, dtype=np.float32)
    window[pad_l : pad_l + win_length] = tables[:win_length]
    mel = tables[win_length:].reshape(feature_bins, bins)

    padded = np.pad(pre, (n_fft // 2, n_fft // 2), mode="constant")
    frames = np.lib.stride_tricks.sliding_window_view(padded, n_fft)[::hop_length]
    spec = np.fft.rfft(frames * window, n=n_fft, axis=-1)
    power = spec.real.astype(np.float32) ** 2 + spec.imag.astype(np.float32) ** 2
    values = np.log(power @ mel.T + np.float32(2.0**-24))[None, :, :]

    num_frames = values.shape[1]
    mask = np.arange(num_frames)[None, :] < valid_frames
    weights = mask[:, :, None].astype(np.float32)
    masked = values * weights
    mean = masked.sum(axis=1, keepdims=True) / np.float32(valid_frames)
    variance = ((masked - mean) ** 2 * weights).sum(axis=1, keepdims=True) / np.float32(
        valid_frames - 1
    )
    values = (values - mean) / (np.sqrt(variance) + np.float32(1e-5)) * weights
    return {"input_features": values.astype(np.float32), "attention_mask": mask}


# --- Chunking deterministico ---------------------------------------------------------------------


def chunk_audio(
    audio: np.ndarray,
    *,
    max_chunk_samples: int = 560_000,
    boundary_search_samples: int = 80_000,
    energy_window_samples: int = 1600,
    hop_length: int = 160,
) -> Iterator[tuple[int, np.ndarray]]:
    """Gera `(offset_amostras, chunk)` de ate `max_chunk_samples` (35 s a 16 kHz).

    Quando o audio continua, o corte vai para a janela de menor energia RMS dentro dos ultimos
    `boundary_search_samples`. Restos com menos de 2 quadros (`2 * hop_length`) sao descartados.
    """
    total = int(audio.shape[0])
    start = 0
    while start < total:
        end = min(start + max_chunk_samples, total)
        if end < total:
            search_start = max(start, end - boundary_search_samples)
            candidates = range(search_start, end - energy_window_samples, energy_window_samples)
            end = min(
                candidates,
                key=lambda offset: float(
                    np.mean(audio[offset : offset + energy_window_samples] ** 2)
                ),
                default=(search_start + end) // 2,
            )
            if end <= start:  # salvaguarda: sempre avanca
                end = min(start + max_chunk_samples, total)
        chunk = audio[start:end]
        if chunk.shape[0] >= 2 * hop_length:
            yield start, chunk
        start = end


# --- ONNX Runtime ---------------------------------------------------------------------------------


def canonical(name: str) -> str:
    return name.removeprefix("input.").removeprefix("output.")


def _run_session(session: Any, values: Mapping[str, np.ndarray]) -> dict[str, np.ndarray]:
    feeds = {item.name: values[canonical(item.name)] for item in session.get_inputs()}
    outputs = session.run(None, feeds)
    return {
        canonical(item.name): value
        for item, value in zip(session.get_outputs(), outputs, strict=True)
    }


def _decode_merged(
    decoder: Any,
    cache: Mapping[str, np.ndarray],
    mask: np.ndarray,
    prompt: list[int],
    *,
    eos_token_id: int,
    max_length: int,
) -> list[int]:
    """Decodificacao gulosa com KV-cache (prompt inteiro no 1o passo, depois 1 token por passo)."""
    values: dict[str, np.ndarray] = dict(cache)
    values["cross_bias"] = np.where(mask[:, None, None, :], np.float32(0), np.float32(-1e4)).astype(
        np.float32
    )
    for item in decoder.get_inputs():
        if item.name.startswith("past_key_values."):
            values[item.name] = np.empty(
                (1, int(item.shape[1]), 0, int(item.shape[3])), dtype=np.float32
            )
    tokens = list(prompt)
    position = 0
    generated: list[int] = []
    for _ in range(max_length - len(prompt)):
        values["input_ids"] = np.asarray([tokens], dtype=np.int64)
        values["position_ids"] = np.arange(position, position + len(tokens), dtype=np.int64)[None]
        outputs = _run_session(decoder, values)
        token = int(outputs["logits"][0, -1].argmax())
        if token == eos_token_id:
            break
        generated.append(token)
        position += len(tokens)
        tokens = [token]
        for name, value in outputs.items():
            if name.startswith("present."):
                values["past_key_values." + name.removeprefix("present.")] = value
    else:
        logger.warning("Cohere: geracao atingiu o limite de tokens antes do fim do texto.")
    return generated


def _create_session(path: Path, *, cpu_threads: int, enable_mem_arena: bool) -> Any:
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = max(0, int(cpu_threads))
    options.inter_op_num_threads = 1
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    options.enable_cpu_mem_arena = enable_mem_arena
    options.log_severity_level = 3
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


# --- Alinhamento de palavras (CohereAsrV2, Apache 2.0) -------------------------------------------


def _place_word_boundaries(
    start_scores: np.ndarray,
    end_scores: np.ndarray,
    anchors: list[tuple[float, float]],
    window: float,
    penalty: float,
    min_duration: int,
) -> list[tuple[int, int]] | None:
    """Programacao dinamica que posiciona `start_1 < end_1 <= start_2 < end_2 <= ...`.

    Cada palavra dura ao menos `min_duration` quadros e cada fronteira fica a ate `window`
    quadros da ancora CTC, maximizando a soma dos escores menos `penalty` por quadro de
    distancia. Devolve os indices de quadro, ou `None` se nenhuma colocacao for viavel.
    """
    if not anchors:
        return []
    num_positions = len(start_scores)
    unreachable = -1e18
    previous_start = 0
    previous_values: np.ndarray | None = None
    previous_best = previous_best_index = np.zeros(0)
    # A 1a fronteira nao tem predecessor: ponteiro vazio nunca consultado no backtracking.
    backpointers: list[tuple[int, np.ndarray]] = []
    for boundary in range(2 * len(anchors)):
        anchor = anchors[boundary // 2][boundary % 2]
        low = int(max(0, math.floor(anchor - window)))
        high = int(min(num_positions - 1, math.ceil(anchor + window)))
        if low > high:
            return None
        positions = np.arange(low, high + 1)
        source = start_scores if boundary % 2 == 0 else end_scores
        scores = source[low : high + 1] - penalty * np.abs(positions - anchor)
        if previous_values is None:
            values = scores
            backpointers.append((low, np.zeros(0, dtype=np.int64)))
        else:
            # Um fim vem >= `min_duration` quadros apos o inicio; um inicio, nunca antes do fim.
            gap = min_duration if boundary % 2 == 1 else 0
            latest = (
                np.minimum(positions - gap, previous_start + len(previous_values) - 1)
                - previous_start
            )
            reachable = latest >= 0
            latest = np.clip(latest, 0, None)
            best = np.where(reachable, previous_best[latest], unreachable)
            values = np.where(best > unreachable / 2, scores + best, unreachable)
            backpointers.append(
                (previous_start, np.where(reachable, previous_best_index[latest], 0))
            )
        if values.max() < unreachable / 2:
            return None
        previous_start, previous_values = low, values
        previous_best = np.maximum.accumulate(values)
        # Entre maximos acumulados iguais, a posicao mais tardia.
        indices = np.arange(len(values))
        previous_best_index = np.maximum.accumulate(np.where(values >= previous_best, indices, 0))

    if previous_values is None:
        return None
    position = previous_start + int(np.argmax(previous_values))
    path = [position]
    window_start = previous_start
    for boundary in range(2 * len(anchors) - 1, 0, -1):
        start, index = backpointers[boundary]
        position = start + int(index[position - window_start])
        window_start = start
        path.append(position)
    path.reverse()
    return [(path[2 * word], path[2 * word + 1]) for word in range(len(anchors))]


def label_spans(
    scores: np.ndarray, labels: list[int], blank: int, subsampling: int
) -> np.ndarray | None:
    """CTC Viterbi: intervalo `[inicio, fim)` (em quadros de feature) de cada rotulo.

    O melhor caminho pode ficar, avancar um estado ou pular um branco entre rotulos diferentes.
    Devolve `None` quando ha quadros de menos para os rotulos.
    """
    needed = len(labels) + sum(a == b for a, b in itertools.pairwise(labels))
    split = next((parts for parts in (1, 2) if len(scores) * parts >= needed), None)
    if split is None or not labels:
        return None
    states = np.full(2 * len(labels) + 1, blank)
    states[1::2] = labels
    skip = np.r_[False, False, (states[2:] != blank) & (states[2:] != states[:-2])]
    previous = np.full(len(states), -np.inf)
    previous[:2] = scores[0, states[:2]]
    back = np.zeros((len(scores) * split, len(states)), dtype=np.uint8)
    for t in range(1, len(back)):
        paths = np.stack(
            (previous, np.r_[-np.inf, previous[:-1]], np.r_[-np.inf, -np.inf, previous[:-2]])
        )
        paths[2, ~skip] = -np.inf
        back[t] = paths.argmax(axis=0)
        previous = paths.max(axis=0) + scores[t // split, states]
    state = len(states) - 2 + int(previous[-1] > previous[-2])
    path = np.empty(len(back), dtype=np.int32)
    for t in range(len(path) - 1, -1, -1):
        path[t] = state
        state -= int(back[t, state])
    # Os estados aparecem em ordem: as bordas de cada rotulo sao buscas binarias no caminho.
    indices = np.arange(1, len(states), 2)
    hop = subsampling // split
    starts = path.searchsorted(indices)
    ends = path.searchsorted(indices, side="right")
    return np.column_stack((starts, ends)) * hop


class CohereWordAligner:
    """Timestamps de palavra a partir das cabecas de alinhamento do Cohere (PT: com espacos)."""

    def __init__(
        self,
        text_tokenizer: Tokenizer,
        alignment_tokenizer: Tokenizer,
        settings: Mapping[str, Any],
    ) -> None:
        from tokenizers import pre_tokenizers

        self.text = text_tokenizer
        self.alignment = alignment_tokenizer
        blank = self.alignment.token_to_id(METASPACE)
        if blank is None:
            raise ValueError("Tokenizer de alinhamento sem o simbolo de espaco.")
        self.blank = int(blank)
        self.splitter = pre_tokenizers.Metaspace(
            replacement=METASPACE, prepend_scheme="never", split=True
        )
        feature = settings.get("feature_extractor", {})
        self.subsampling = int(settings.get("subsampling_factor", 8))
        self.window = float(settings.get("word_boundary_window_frames", 48))
        self.penalty = float(settings.get("word_boundary_penalty", 0.05))
        self.min_duration = int(settings.get("word_boundary_min_duration_frames", 6))
        self.hop_sec = float(feature.get("hop_length", 160)) / float(
            feature.get("sampling_rate", TARGET_SAMPLE_RATE)
        )

    def _pieces(self, text: str) -> list[str]:
        normalizer = self.text.normalizer
        normalized = normalizer.normalize_str(text) if normalizer is not None else text
        return [piece for piece, _ in self.splitter.pre_tokenize_str(normalized)]

    def _decode_piece(self, piece: str) -> str:
        decoder = self.text.decoder
        if decoder is not None:
            return decoder.decode([piece]).strip()
        return piece.replace(METASPACE, " ").strip()

    def align(
        self, text: str, outputs: Mapping[str, np.ndarray], valid: int, offset: float
    ) -> list[tuple[str, float, float]] | None:
        """`[(palavra, inicio_s, fim_s)]` monotonicos, ou `None` quando nao alinha."""
        words: list[str] = []
        labels: list[int] = []
        counts: list[int] = []
        pending = ""  # pecas sem rotulo de alinhamento (ex.: pontuacao isolada) nao se perdem
        for piece in self._pieces(text):
            word = self._decode_piece(piece)
            if not word:
                continue
            normalized = unicodedata.normalize("NFKC", word).casefold()
            ids = [
                int(v)
                for v in self.alignment.encode(normalized, add_special_tokens=False).ids
                if v != self.blank
            ]
            if not ids:
                if words:
                    words[-1] = f"{words[-1]} {word}"
                else:
                    pending = f"{pending} {word}".strip()
                continue
            words.append(f"{pending} {word}".strip() if pending else word)
            pending = ""
            counts.append(len(ids))
            labels.extend(ids)
        if not words or valid <= 0:
            return None
        frames = (valid + self.subsampling - 1) // self.subsampling
        spans = label_spans(
            np.asarray(outputs["word_timestamp_logits"])[0, :frames],
            labels,
            self.blank,
            self.subsampling,
        )
        if spans is None:
            return None
        ends = np.cumsum(counts)
        anchors = [
            (float(a), float(b))
            for a, b in zip(spans[np.r_[0, ends[:-1]], 0], spans[ends - 1, 1], strict=True)
        ]
        boundary_logits = np.asarray(outputs["word_boundary_logits"])[0, :valid]
        scores = -np.logaddexp(0, -boundary_logits).astype(np.float64)
        scores = np.concatenate((scores, scores[-1:]))
        bounds = _place_word_boundaries(
            scores[:, 0], scores[:, 1], anchors, self.window, self.penalty, self.min_duration
        )
        if bounds is None:
            bounds = [(int(a), int(b)) for a, b in anchors]
        timed: list[tuple[str, float, float]] = []
        previous_start = max(0.0, offset)
        for word, (a, b) in zip(words, bounds, strict=True):
            start = max(previous_start, round(offset + int(a) * self.hop_sec, 5))
            end = max(start, round(offset + min(int(b), valid) * self.hop_sec, 5))
            timed.append((word, start, end))
            previous_start = start
        return timed


def _segments_from_words(
    timed: list[tuple[str, float, float]],
) -> list[RawASRSegment]:
    """Agrupa palavras em segmentos (fim de frase ou pausa longa); palavra com espaco inicial."""
    segments: list[RawASRSegment] = []
    current: list[WordTimestamp] = []
    for idx, (token, start, end) in enumerate(timed):
        word = WordTimestamp(start=start, end=end, word=f" {token}" if idx > 0 else token)
        if current and (start - current[-1].end) >= SEGMENT_PAUSE_SEC:
            segments.append(_segment_of(current))
            current = []
        current.append(word)
        if token.endswith(SENTENCE_END):
            segments.append(_segment_of(current))
            current = []
    if current:
        segments.append(_segment_of(current))
    return segments


def _segment_of(words: list[WordTimestamp]) -> RawASRSegment:
    start = words[0].start
    end = max(max(w.end for w in words), start + MIN_SEGMENT_SEC)
    text = "".join(w.word for w in words).strip()
    return RawASRSegment(start=start, end=end, text=text, words=list(words), confidence=None)


# --- Motor ----------------------------------------------------------------------------------------


class CohereTranscribeASR:
    """`ASRProtocol` com Cohere Transcribe 2.0 nano. Sessoes ORT carregadas sob demanda."""

    def __init__(
        self,
        models_dir: Path,
        *,
        transcript_mode: str = "verbatim",
        auto_download: bool = True,
        cpu_threads: int = 0,
        language: str = COHERE_LANGUAGE,
        downloader: Downloader | None = None,
    ) -> None:
        if transcript_mode not in TRANSCRIPT_MODES:
            raise ValueError(f"Modo de transcricao invalido: {transcript_mode}")
        self.models_dir = Path(models_dir)
        self.transcript_mode = transcript_mode
        self.auto_download = bool(auto_download)
        self.cpu_threads = max(0, int(cpu_threads))
        self.language = language
        self._downloader = downloader
        self._lock = threading.RLock()
        self._sessions: dict[str, Any] | None = None
        self._tokenizer: Tokenizer | None = None
        self._aligner: CohereWordAligner | None = None
        self._tables: np.ndarray | None = None
        self._bundle: dict[str, Any] = {}
        self._prompt: list[int] = []

    @classmethod
    def from_settings(cls, settings: Settings) -> CohereTranscribeASR:
        return cls(
            settings.resolve_models_dir(),
            transcript_mode=settings.cohere_transcript_mode,
            auto_download=settings.cohere_auto_download,
            cpu_threads=settings.effective_cpu_threads,
        )

    @property
    def model_dir(self) -> Path:
        return self.models_dir / COHERE_MODEL_DIRNAME

    def is_ready(self) -> bool:
        return has_cohere_model(self.models_dir)

    def prepare(self) -> Path:
        """Garante os pesos no cache (baixa so com `auto_download`). Devolve o diretorio."""
        with self._lock:
            if has_cohere_model(self.models_dir):
                return self.model_dir
            if not self.auto_download:
                raise ASRModelUnavailableError(_UNAVAILABLE_MESSAGE)
            try:
                return ensure_cohere_model(self.models_dir, downloader=self._downloader)
            except (ModelError, OSError):
                raise ASRModelUnavailableError(_UNAVAILABLE_MESSAGE) from None

    def _load_runtime(self) -> None:
        with self._lock:
            if self._sessions is not None:
                return
            root = self.prepare()
            try:
                import onnxruntime as ort
                from tokenizers import Tokenizer

                config = json.loads((root / "config.json").read_text(encoding="utf-8"))
                bundle = config["onnx_bundle"]
                prompt = [int(t) for t in bundle["prompts"][self.language][self.transcript_mode]]
                processor = json.loads((root / "processor_config.json").read_text(encoding="utf-8"))
                tables = np.fromfile(root / "frontend.f32", dtype="<f4")
                tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
                alignment_tokenizer = Tokenizer.from_file(
                    str(root / "alignment_tokenizer" / "tokenizer.json")
                )
                aligner = CohereWordAligner(tokenizer, alignment_tokenizer, processor)
                ort.disable_telemetry_events()
                sessions = {
                    graph: _create_session(
                        root / graph,
                        cpu_threads=self.cpu_threads,
                        enable_mem_arena=graph == GRAPH_DECODER,
                    )
                    for graph in SESSION_GRAPHS
                }
            except ASRError:
                raise
            except Exception:  # ORT/tokenizers/JSON: pesos ausentes, corrompidos ou incompativeis
                logger.warning("Cohere: falha ao carregar o runtime ONNX.")
                raise ASRModelUnavailableError(_UNAVAILABLE_MESSAGE) from None
            self._bundle = bundle
            self._prompt = prompt
            self._tables = tables
            self._tokenizer = tokenizer
            self._aligner = aligner
            self._sessions = sessions

    def _bundle_int(self, key: str, default: int) -> int:
        return int(self._bundle.get(key, default))

    def _transcribe_chunk(self, chunk: np.ndarray, offset_sec: float) -> list[RawASRSegment]:
        sessions, tables = self._sessions, self._tables
        tokenizer, aligner = self._tokenizer, self._aligner
        if sessions is None or tables is None or tokenizer is None or aligner is None:
            raise ASRError(_FAILED_MESSAGE)
        inputs = extract_log_mel_features(
            chunk,
            tables,
            n_fft=self._bundle_int("fft_size", 512),
            win_length=self._bundle_int("window_size", 400),
            hop_length=self._bundle_int("hop_size", 160),
            feature_bins=self._bundle_int("feature_bins", 128),
            preemphasis=float(self._bundle.get("preemphasis", 0.97)),
            dither=float(self._bundle.get("dither", 1e-5)),
        )
        encoded = _run_session(sessions[GRAPH_ENCODER], inputs)
        mask = encoded["attention_mask"]
        cache = _run_session(
            sessions[GRAPH_CACHE_INIT],
            {
                "encoder_outputs.last_hidden_state": encoded["last_hidden_state"],
                "encoder_outputs.attention_mask": mask,
            },
        )
        alignment = _run_session(
            sessions[GRAPH_ALIGNMENT],
            {
                **inputs,
                "timestamp_hidden": encoded["timestamp_hidden"],
                "boundary_hidden": encoded["boundary_hidden"],
            },
        )
        del encoded
        generated = _decode_merged(
            sessions[GRAPH_DECODER],
            cache,
            mask,
            self._prompt,
            eos_token_id=self._bundle_int("eos_token_id", 3),
            max_length=self._bundle_int("max_length", 512),
        )
        text = tokenizer.decode(generated, skip_special_tokens=True).strip()
        if not text:
            return []
        valid = int(inputs["attention_mask"].sum())
        timed = aligner.align(text, alignment, valid, offset_sec)
        if not timed:
            chunk_end = offset_sec + chunk.shape[0] / TARGET_SAMPLE_RATE
            return [
                RawASRSegment(
                    start=offset_sec,
                    end=max(chunk_end, offset_sec + MIN_SEGMENT_SEC),
                    text=text,
                    words=[],
                    confidence=None,
                )
            ]
        return _segments_from_words(timed)

    def transcribe(
        self, samples: np.ndarray, sample_rate: int = TARGET_SAMPLE_RATE
    ) -> list[RawASRSegment]:
        if sample_rate != TARGET_SAMPLE_RATE:
            raise ValueError("CohereTranscribeASR espera audio 16 kHz mono.")
        audio = np.ascontiguousarray(np.asarray(samples, dtype=np.float32).reshape(-1))
        if audio.size == 0:
            raise AudioDecodeError("Audio vazio para transcricao.")
        if not np.isfinite(audio).all():
            raise ASRError("Audio contem amostras invalidas (NaN/Inf).")
        self._load_runtime()
        segments: list[RawASRSegment] = []
        with self._lock:
            if self._sessions is None:  # `close()` concorrente
                raise ASRError(_FAILED_MESSAGE)
            try:
                for offset, chunk in chunk_audio(
                    audio,
                    max_chunk_samples=self._bundle_int("max_chunk_samples", 560_000),
                    boundary_search_samples=self._bundle_int("boundary_search_samples", 80_000),
                    energy_window_samples=self._bundle_int("energy_window_samples", 1600),
                    hop_length=self._bundle_int("hop_size", 160),
                ):
                    segments.extend(self._transcribe_chunk(chunk, offset / TARGET_SAMPLE_RATE))
            except (ASRError, AudioDecodeError):
                raise
            except Exception:  # falha de sessao ORT/tokenizer: mensagem estatica, sem caminhos
                logger.warning("Cohere: falha de inferencia ONNX.")
                raise ASRError(_FAILED_MESSAGE) from None
        return _monotonic(segments)

    def close(self) -> None:
        """Libera sessoes ORT, tokenizers e tabelas (recarregados sob demanda)."""
        with self._lock:
            self._sessions = None
            self._tokenizer = None
            self._aligner = None
            self._tables = None
            self._bundle = {}
            self._prompt = []


def _monotonic(segments: list[RawASRSegment]) -> list[RawASRSegment]:
    """Garante inicios nao decrescentes e `end >= start` entre chunks consecutivos."""
    fixed: list[RawASRSegment] = []
    previous_start = 0.0
    for segment in segments:
        start = max(previous_start, segment.start)
        end = max(start, segment.end)
        if start != segment.start or end != segment.end:
            segment = segment.model_copy(update={"start": start, "end": end})
        fixed.append(segment)
        previous_start = start
    return fixed
