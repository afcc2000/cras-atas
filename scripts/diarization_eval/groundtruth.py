"""Gabarito por construção (spec D4): fala ativa por energia, cortes e RTTM.

Tempos em amostras de 16 kHz; só o RTTM sai em segundos.
"""

from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16_000
FRAME = SAMPLE_RATE // 100  # 10 ms
THRESHOLD_DB = 35.0
MIN_PAUSE = SAMPLE_RATE // 2  # o mesmo 0,5 s do `min_duration_off` do app

Segment = tuple[str, int, int]  # voz, início, fim


@dataclass(frozen=True)
class SpeechStats:
    speech: dict[str, int]
    union: int
    overlap: int
    max_voices: int


def active_segments(samples: np.ndarray) -> list[tuple[int, int]]:
    """Trechos com fala: quadros a até 35 dB do pico; pausa de 0,5 s ou mais separa."""
    if not len(samples):
        raise ValueError("sem fala: áudio vazio")
    starts = np.arange(0, len(samples), FRAME)
    squares = np.square(samples, dtype=np.float64)
    counts = np.diff(np.append(starts, len(samples)))
    rms = np.sqrt(np.add.reduceat(squares, starts) / counts)
    peak = rms.max()
    if not peak > 0:
        raise ValueError("sem fala: só silêncio")
    segments: list[tuple[int, int]] = []
    for index in np.flatnonzero(rms >= peak * 10 ** (-THRESHOLD_DB / 20)):
        start = int(starts[index])
        end = min(start + FRAME, len(samples))
        if segments and start - segments[-1][1] < MIN_PAUSE:
            segments[-1] = (segments[-1][0], end)
        else:
            segments.append((start, end))
    return segments


def trim(samples: np.ndarray) -> tuple[np.ndarray, list[tuple[int, int]]]:
    """Fala sem o silêncio das pontas e os trechos ativos dentro dela."""
    segments = active_segments(samples)
    first, last = segments[0][0], segments[-1][1]
    return samples[first:last], [(start - first, end - first) for start, end in segments]


def speech_stats(segments: list[Segment]) -> SpeechStats:
    """Fala por voz, tempo com alguma voz, tempo com duas ou mais e o máximo simultâneo."""
    events = sorted(
        [(start, 1, voice) for voice, start, _ in segments]
        + [(end, -1, voice) for voice, _, end in segments]
    )
    open_count: dict[str, int] = {}
    speech: dict[str, int] = {}
    union = overlap = max_voices = previous = 0
    for time, delta, voice in events:
        active = [name for name, count in open_count.items() if count]
        for name in active:
            speech[name] = speech.get(name, 0) + time - previous
        union += time - previous if active else 0
        overlap += time - previous if len(active) > 1 else 0
        if time > previous:
            max_voices = max(max_voices, len(active))
        open_count[voice] = open_count.get(voice, 0) + delta
        previous = time
    return SpeechStats(speech, union, overlap, max_voices)


def rttm(recording_id: str, segments: list[Segment]) -> str:
    return "".join(
        f"SPEAKER {recording_id} 1 {start / SAMPLE_RATE:.3f} {(end - start) / SAMPLE_RATE:.3f} "
        f"<NA> <NA> {voice} <NA> <NA>\n"
        for voice, start, end in sorted(segments, key=lambda item: (item[1], item[0]))
    )
