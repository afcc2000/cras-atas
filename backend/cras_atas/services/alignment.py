"""Alinhamento temporal deterministico ASR <-> diarizacao (RF-05, ADR-0002).

1. Turnos da diarizacao sao ordenados e turnos consecutivos do mesmo falante com intervalo
   `<= merge_gap_sec` sao mesclados.
2. Cada palavra (ou o segmento inteiro, quando o ASR nao traz palavras) recebe o falante de maior
   sobreposicao temporal; sem sobreposicao, o turno mais proximo. Empates ficam com o turno que
   comeca primeiro (resultado sempre identico para a mesma entrada).
3. Trechos consecutivos do mesmo falante com intervalo `<= merge_gap_sec` viram um unico segmento
   (limitado a `max_segment_sec` para manter evidencias granulares na ata).
4. Rotulos normalizados por ordem de primeira fala: `SPEAKER_01`/`Falante 1`, `SPEAKER_02`/...
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from cras_atas.schemas import (
    AlignedSegmentData,
    AlignedSpeakerData,
    RawASRSegment,
    RawDiarizationTurn,
)

DEFAULT_MERGE_GAP_SEC = 1.2
DEFAULT_MAX_SEGMENT_SEC = 30.0
MIN_SEGMENT_SEC = 0.01
# Tolerancia de ponto flutuante nas fronteiras (ex.: 3.2 - 2.0 = 1.2000000000000002).
_TIME_EPSILON = 1e-6
_NO_DIARIZATION_SPEAKER = 0
_WHITESPACE = re.compile(r"\s+")


@dataclass
class _Turn:
    start: float
    end: float
    speaker: int


@dataclass
class _Piece:
    start: float
    end: float
    speaker: int
    texts: list[str] = field(default_factory=list)
    weighted_conf: float = 0.0
    conf_weight: float = 0.0

    def add_confidence(self, confidence: float | None, weight: float) -> None:
        if confidence is None:
            return
        w = max(weight, MIN_SEGMENT_SEC)
        self.weighted_conf += confidence * w
        self.conf_weight += w

    @property
    def text(self) -> str:
        return _WHITESPACE.sub(" ", " ".join(self.texts)).strip()

    @property
    def confidence(self) -> float | None:
        if self.conf_weight <= 0:
            return None
        return round(min(1.0, max(0.0, self.weighted_conf / self.conf_weight)), 4)


def speaker_key_for(index: int) -> str:
    return f"SPEAKER_{index:02d}"


def default_label_for(index: int) -> str:
    return f"Falante {index}"


def _merge_turns(turns: list[RawDiarizationTurn], merge_gap_sec: float) -> list[_Turn]:
    ordered = sorted(
        (t for t in turns if t.end > t.start), key=lambda t: (t.start, t.end, t.speaker)
    )
    merged: list[_Turn] = []
    for turn in ordered:
        last = merged[-1] if merged else None
        gap = turn.start - last.end if last else 0.0
        if last and last.speaker == turn.speaker and gap <= merge_gap_sec + _TIME_EPSILON:
            last.end = max(last.end, turn.end)
            continue
        merged.append(_Turn(turn.start, turn.end, turn.speaker))
    return merged


def _distance(start: float, end: float, turn: _Turn) -> float:
    if end < turn.start:
        return turn.start - end
    if start > turn.end:
        return start - turn.end
    return 0.0


def speaker_for_interval(start: float, end: float, turns: list[_Turn]) -> int:
    """Falante de maior sobreposicao; sem sobreposicao, o turno mais proximo."""
    if not turns:
        return _NO_DIARIZATION_SPEAKER
    best_turn: _Turn | None = None
    best_overlap = 0.0
    for turn in turns:
        overlap = min(end, turn.end) - max(start, turn.start)
        if overlap > best_overlap:
            best_overlap = overlap
            best_turn = turn
    if best_turn is not None:
        return best_turn.speaker
    nearest = min(turns, key=lambda t: _distance(start, end, t))
    return nearest.speaker


def _pieces_from_segment(segment: RawASRSegment, turns: list[_Turn]) -> list[_Piece]:
    if not segment.words:
        text = segment.text.strip()
        if not text:
            return []
        piece = _Piece(
            start=segment.start,
            end=max(segment.end, segment.start),
            speaker=speaker_for_interval(segment.start, segment.end, turns),
            texts=[text],
        )
        piece.add_confidence(segment.confidence, segment.end - segment.start)
        return [piece]

    pieces: list[_Piece] = []
    for word in sorted(segment.words, key=lambda w: (w.start, w.end)):
        speaker = speaker_for_interval(word.start, word.end, turns)
        current = pieces[-1] if pieces else None
        if current is None or current.speaker != speaker:
            current = _Piece(start=word.start, end=word.end, speaker=speaker)
            pieces.append(current)
        # Tokens do faster-whisper ja trazem o espaco inicial (" palavra").
        if current.texts:
            current.texts[-1] = current.texts[-1] + word.word
        else:
            current.texts.append(word.word)
        current.end = max(current.end, word.end)
        probability = word.probability if word.probability is not None else segment.confidence
        current.add_confidence(probability, word.end - word.start)
    return [p for p in pieces if p.text]


def _merge_pieces(
    pieces: list[_Piece], merge_gap_sec: float, max_segment_sec: float
) -> list[_Piece]:
    merged: list[_Piece] = []
    for piece in sorted(pieces, key=lambda p: (p.start, p.end)):
        last = merged[-1] if merged else None
        if (
            last is not None
            and last.speaker == piece.speaker
            and piece.start - last.end <= merge_gap_sec + _TIME_EPSILON
            and max(last.end, piece.end) - last.start <= max_segment_sec + _TIME_EPSILON
        ):
            last.texts.extend(piece.texts)
            last.end = max(last.end, piece.end)
            last.weighted_conf += piece.weighted_conf
            last.conf_weight += piece.conf_weight
            continue
        merged.append(piece)
    return merged


def align_transcript_and_diarization(
    asr_segments: list[RawASRSegment],
    diarization_turns: list[RawDiarizationTurn],
    merge_gap_sec: float = DEFAULT_MERGE_GAP_SEC,
    *,
    max_segment_sec: float = DEFAULT_MAX_SEGMENT_SEC,
) -> tuple[list[AlignedSpeakerData], list[AlignedSegmentData]]:
    """Atribui falantes aos trechos do ASR e devolve `(speakers, segments)` ordenados."""
    if merge_gap_sec < 0:
        raise ValueError("merge_gap_sec nao pode ser negativo.")
    if max_segment_sec <= 0:
        raise ValueError("max_segment_sec deve ser positivo.")

    turns = _merge_turns(list(diarization_turns), merge_gap_sec)
    pieces: list[_Piece] = []
    for segment in sorted(asr_segments, key=lambda s: (s.start, s.end)):
        pieces.extend(_pieces_from_segment(segment, turns))
    merged = _merge_pieces(pieces, merge_gap_sec, max_segment_sec)

    raw_to_index: dict[int, int] = {}
    for piece in merged:
        if piece.speaker not in raw_to_index:
            raw_to_index[piece.speaker] = len(raw_to_index) + 1

    segments: list[AlignedSegmentData] = []
    counts: dict[int, int] = {}
    talk_time: dict[int, float] = {}
    previous_start = 0.0
    for seq_index, piece in enumerate(merged):
        index = raw_to_index[piece.speaker]
        start = round(max(piece.start, previous_start, 0.0), 3)
        end = round(max(piece.end, start + MIN_SEGMENT_SEC), 3)
        previous_start = start
        segments.append(
            AlignedSegmentData(
                seq_index=seq_index,
                start_sec=start,
                end_sec=end,
                speaker_key=speaker_key_for(index),
                text=piece.text,
                confidence=piece.confidence,
            )
        )
        counts[index] = counts.get(index, 0) + 1
        talk_time[index] = talk_time.get(index, 0.0) + (end - start)

    speakers = [
        AlignedSpeakerData(
            speaker_key=speaker_key_for(index),
            default_label=default_label_for(index),
            segment_count=counts.get(index, 0),
            talk_time_sec=round(talk_time.get(index, 0.0), 3),
        )
        for index in sorted(raw_to_index.values())
    ]
    return speakers, segments
