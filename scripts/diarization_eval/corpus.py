"""Mixagem das gravações a partir dos roteiros e recusa do que foge do protocolo (spec D4).

A síntese entra como função `synthesize(voz, texto) -> (amostras 16 kHz mono, sha256)`; este
módulo não depende de modelo. Mesma semente e mesmas falas geram o mesmo WAV.
"""

import os
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .groundtruth import SAMPLE_RATE, Segment, rttm, speech_stats, trim

TAIL = SAMPLE_RATE // 2
TARGET_DBFS = -26.0
VOICE_SPREAD_DB = 3.0
NOISE_BELOW_DB = 30.0
NOISE_BLOCK = 2**20  # um bloco periódico de ruído rosa, repetido sem emenda audível
# ESTIMATIVA para escrever roteiros; a duração real só sai com as vozes de verdade.
ESTIMATED_WORDS_PER_SECOND = 2.5
# Duração alvo e tolerância em segundos. O plano não dá tolerância para `ram` nem `ensaio`.
DURATION_S = {"cal": (240, 20), "med": (360, 30), "estresse": (360, 30)}
MIN_OVERLAP, MAX_OVERLAP = 6, 10
MIN_COORDINATOR, MAX_COORDINATOR = 25, 35
MIN_SHARE, MIN_TURNS = 6, 3


class ProtocolError(ValueError):
    """A gravação não cumpre o protocolo (saída 2 na CLI)."""


@dataclass(frozen=True, eq=False)
class Recording:
    id: str
    pcm: np.ndarray  # int16, 16 kHz mono
    segments: list[Segment]  # fala ativa, em amostras
    turns: list[dict]  # uma fala do roteiro: voz, início e fim em segundos
    speech: dict[str, float]  # segundos de fala ativa por voz
    duration: float
    overlap: float  # fração do tempo com alguma voz em que há duas
    max_voices: int
    utterances: dict[str, list[str]]  # SHA-256 das falas usadas, por voz

    def rttm(self) -> str:
        return rttm(self.id, self.segments)


def estimated_seconds(text: str) -> float:
    return len(text.split()) / ESTIMATED_WORDS_PER_SECOND


def protocol_problems(
    recording_id: str,
    duration: int,
    segments: list[Segment],
    turns: dict[str, int],
    coordinator: str,
) -> list[str]:
    """O que foge do protocolo, com o número. `duration` e os trechos vêm em amostras."""
    stats = speech_stats(segments)
    total = sum(stats.speech.values())
    problems = []
    limits = DURATION_S.get(recording_id.split("-")[0])
    if limits and abs(duration - limits[0] * SAMPLE_RATE) > limits[1] * SAMPLE_RATE:
        seconds = duration / SAMPLE_RATE
        problems.append(f"duração de {seconds:.2f} s (esperado {limits[0]} ± {limits[1]} s)")
    # Contas em inteiros: o limite exato entra.
    if not MIN_OVERLAP * stats.union <= 100 * stats.overlap <= MAX_OVERLAP * stats.union:
        share = 100 * stats.overlap / stats.union
        problems.append(f"sobreposição de {share:.2f}% (esperado 6% a 10%)")
    if stats.max_voices > 2:
        problems.append(f"{stats.max_voices} vozes ao mesmo tempo (máximo 2)")
    speech = stats.speech.get(coordinator, 0)
    if not MIN_COORDINATOR * total <= 100 * speech <= MAX_COORDINATOR * total:
        problems.append(f"coordenação com {100 * speech / total:.2f}% da fala (esperado 25% a 35%)")
    for voice in sorted((set(turns) | set(stats.speech)) - {coordinator}):
        speech = stats.speech.get(voice, 0)
        if 100 * speech < MIN_SHARE * total:
            problems.append(f"{voice} com {100 * speech / total:.2f}% da fala (mínimo 6%)")
        if turns.get(voice, 0) < MIN_TURNS:
            problems.append(f"{voice} com {turns.get(voice, 0)} turnos (mínimo 3)")
    return problems


def build_recording(
    script: dict,
    *,
    voices: list[str],
    voice_ids: dict[str, str],
    synthesize: Callable[[str, str], tuple[np.ndarray, str]],
    check: bool = True,
) -> Recording:
    """Monta a gravação de um roteiro. `voices` segue a ordem dos `slot` (1 = primeira).

    `voice_ids` dá o id anônimo (`V01`…) de cada voz. Com `check`, recusa o que foge do
    protocolo.
    """
    used = {turn["slot"] for turn in script["turns"]}
    used |= {reply["slot"] for turn in script["turns"] for reply in turn["backchannels"]}
    if used != set(range(1, len(voices) + 1)):
        raise ValueError(f"{script['id']}: o roteiro usa {len(used)} vozes, vieram {len(voices)}")

    cache: dict[tuple[int, str], tuple] = {}
    utterances: dict[str, list[str]] = {voice_ids[voice]: [] for voice in voices}

    def utterance(slot: int, text: str) -> tuple:
        if (slot, text) not in cache:
            samples, digest = synthesize(voices[slot - 1], text)
            cache[slot, text] = trim(np.asarray(samples, dtype=np.float32))
            utterances[voice_ids[voices[slot - 1]]].append(digest)
        return cache[slot, text]

    placed: list[tuple[int, int, np.ndarray, list]] = []  # slot, início, fala, trechos
    turns: list[dict] = []
    turn_counts = dict.fromkeys(utterances, 0)
    previous_end = 0
    for turn in script["turns"]:
        samples, active = utterance(turn["slot"], turn["text"])
        start = max(0, previous_end + turn["gap_ms"] * SAMPLE_RATE // 1000)
        previous_end = start + len(samples)
        placed.append((turn["slot"], start, samples, active))
        voice = voice_ids[voices[turn["slot"] - 1]]
        turn_counts[voice] += 1
        turns.append(
            {"voice": voice, "start": start / SAMPLE_RATE, "end": previous_end / SAMPLE_RATE}
        )
        for reply in turn["backchannels"]:
            answer, answer_active = utterance(reply["slot"], reply["text"])
            offset = round(reply["at"] * max(0, len(samples) - len(answer)))
            placed.append((reply["slot"], start + offset, answer, answer_active))

    segments = sorted(
        (
            (voice_ids[voices[slot - 1]], start + begin, start + end)
            for slot, start, _, active in placed
            for begin, end in active
        ),
        key=lambda item: (item[1], item[0]),
    )
    last_end: dict[str, int] = {}
    for voice, start, end in segments:
        if start < last_end.get(voice, 0):
            raise ValueError(f"{script['id']}: a mesma voz ({voice}) se sobrepõe a si mesma")
        last_end[voice] = end
    length = max(start + len(samples) for _, start, samples, _ in placed) + TAIL

    if check:
        coordinator = voice_ids[voices[script["coordinator"] - 1]]
        problems = protocol_problems(script["id"], length, segments, turn_counts, coordinator)
        if problems:
            raise ProtocolError(f"{script['id']}: " + "; ".join(problems))

    stats = speech_stats(segments)
    return Recording(
        id=script["id"],
        pcm=_mix(placed, len(voices), length, script["seed"]),
        segments=segments,
        turns=turns,
        speech={voice: stats.speech[voice] / SAMPLE_RATE for voice in utterances},
        duration=length / SAMPLE_RATE,
        overlap=stats.overlap / stats.union,
        max_voices=stats.max_voices,
        utterances=utterances,
    )


def _mix(placed: list, voice_count: int, length: int, seed: int) -> np.ndarray:
    """Vozes a -26 dBFS de fala ativa (± 3 dB por voz) sobre ruído rosa 30 dB abaixo."""
    rng = np.random.default_rng(seed)
    offsets = rng.uniform(-VOICE_SPREAD_DB, VOICE_SPREAD_DB, voice_count)
    energy = np.zeros(voice_count)
    count = np.zeros(voice_count)
    for slot, _, samples, active in placed:
        for begin, end in active:
            energy[slot - 1] += np.sum(np.square(samples[begin:end], dtype=np.float64))
            count[slot - 1] += end - begin
    gains = 10 ** ((TARGET_DBFS + offsets) / 20) / np.sqrt(energy / count)

    mix = np.zeros(length, dtype=np.float32)
    for slot, start, samples, _ in placed:
        mix[start : start + len(samples)] += samples * np.float32(gains[slot - 1])

    speech_rms = np.sqrt(np.sum(energy * gains**2) / count.sum())
    spectrum = np.fft.rfft(rng.standard_normal(NOISE_BLOCK))
    spectrum[0] = 0
    spectrum[1:] /= np.sqrt(np.arange(1, len(spectrum)))
    noise = np.fft.irfft(spectrum, NOISE_BLOCK)
    noise *= speech_rms * 10 ** (-NOISE_BELOW_DB / 20) / np.sqrt(np.mean(noise**2))
    mix += np.resize(noise.astype(np.float32), length)
    mix *= 32768  # no lugar: a gravação de 120 min não cabe várias vezes na memória
    np.round(mix, out=mix)
    np.clip(mix, -32768, 32767, out=mix)
    return mix.astype("<i2")


def write_wav(path: Path, pcm: np.ndarray) -> None:
    """WAV PCM 16 bits, 16 kHz mono, trocado de uma vez."""
    part = path.with_name(path.name + ".part")
    with wave.open(str(part), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm.astype("<i2").tobytes())
    os.replace(part, path)
