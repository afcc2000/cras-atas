"""Conferência independente do estudo de vozes (plan.md 4.8, spec.md D5 e D6).

Segunda conta, escrita a partir do plano, sem a pontuação nem o app: só a biblioteca padrão.
Trecho de duração zero (`fim <= início`) sai antes de tudo. No mapeamento e nos acertos, os
tempos viram microssegundos inteiros, para comparar e empatar sem erro de ponto flutuante. O
falante por palavra é a exceção: segue a conta do app, em ponto flutuante de 64 bits.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from statistics import fmean, median

TICKS = 1_000_000
COLLAR_S = 0.5  # largura total: ±0,25 s em cada fronteira do gabarito
MERGE_GAP_S = 1.2 + 1e-6  # junção do falante por palavra, com a folga do app
TIE_DER = 0.1  # pontos percentuais; abaixo disso é empate na calibração
TOLERANCE_PP = 0.01


def _ticks(seconds: float) -> int:
    return round(seconds * TICKS)


# --- Intervalos ------------------------------------------------------------------------------


def _by_label(segments) -> dict:
    """Tira os trechos de duração zero e une os do mesmo falante que se tocam ou se cruzam."""
    spans: dict = {}
    kept = sorted((_ticks(s), _ticks(e), who) for s, e, who in segments if e > s)
    for start, end, label in kept:
        own = spans.setdefault(label, [])
        if own and start <= own[-1][1]:
            own[-1] = (own[-1][0], max(own[-1][1], end))
        else:
            own.append((start, end))
    return spans


def _common(start: int, end: int, spans) -> int:
    return sum(max(0, min(end, e) - max(start, s)) for s, e in spans)


def _elementary(*groups):
    """Fatias de tempo entre as fronteiras de todos os grupos de intervalos."""
    cuts = sorted({edge for spans in groups for span in spans for edge in span})
    return pairwise(cuts)


def _active(spans_by_label: Mapping, start: int) -> list:
    return [
        label for label, spans in spans_by_label.items() if any(s <= start < e for s, e in spans)
    ]


# --- DER, JER e mapeamento -------------------------------------------------------------------


@dataclass(frozen=True)
class Score:
    total_s: float
    miss_s: float
    false_alarm_s: float
    confusion_s: float
    der: float  # porcentagem, sem arredondar
    jer: float
    mapping: dict  # falante da hipótese -> voz do gabarito


def _optimal_mapping(common: Mapping[tuple, int], spans: Mapping) -> dict:
    """Atribuição um para um de maior tempo em comum, exata (programação dinâmica nas vozes).

    No empate, as vozes são olhadas em ordem de id: na primeira em que dois mapeamentos diferem,
    vence o rótulo que começa primeiro (depois o fim, os trechos seguintes e o menor número), e
    voz sem par perde. `spans` são os trechos unidos de cada rótulo, sem collar.
    """
    voices = sorted({voice for _, voice in common})
    # posição na lista = preferência no empate
    labels = sorted({hyp for hyp, _ in common}, key=lambda hyp: (spans[hyp], hyp))
    unpaired = len(labels)
    # vozes usadas -> (-tempo total, posição do rótulo de cada voz); vale o menor
    best = {0: (0, (unpaired,) * len(voices))}
    for rank, hyp in enumerate(labels):
        step = dict(best)
        for used, (cost, ranks) in best.items():
            for index, voice in enumerate(voices):
                time = common.get((hyp, voice), 0)
                if not time or used & (1 << index):
                    continue
                key = used | (1 << index)
                option = (cost - time, (*ranks[:index], rank, *ranks[index + 1 :]))
                if key not in step or option < step[key]:
                    step[key] = option
        best = step
    _, ranks = min(best.values())
    return {
        labels[rank]: voice for voice, rank in zip(voices, ranks, strict=True) if rank < unpaired
    }


def score(
    reference, hypothesis, duration: float, collar: float = COLLAR_S, skip_overlap: bool = False
) -> Score:
    """Varre o UEM (0 até a duração), sem o collar em volta das fronteiras do gabarito."""
    ref, hyp = _by_label(reference), _by_label(hypothesis)
    half, limit = _ticks(collar) // 2, _ticks(duration)
    edges = [edge for spans in ref.values() for span in spans for edge in span]
    removed = [(edge - half, edge + half) for edge in edges] if half else []

    total = miss = false_alarm = paired = 0
    ref_time: dict = {}
    hyp_time: dict = {}
    common: dict = {}
    for start, end in _elementary([(0, limit)], removed, *ref.values(), *hyp.values()):
        if start < 0 or end > limit or any(s <= start < e for s, e in removed):
            continue
        voices, speakers = _active(ref, start), _active(hyp, start)
        if skip_overlap and len(voices) > 1:
            continue
        time = end - start
        total += time * len(voices)
        miss += time * max(0, len(voices) - len(speakers))
        false_alarm += time * max(0, len(speakers) - len(voices))
        paired += time * min(len(voices), len(speakers))
        for voice in voices:
            ref_time[voice] = ref_time.get(voice, 0) + time
        for speaker in speakers:
            hyp_time[speaker] = hyp_time.get(speaker, 0) + time
            for voice in voices:
                common[speaker, voice] = common.get((speaker, voice), 0) + time
    if not total:
        raise ValueError("gabarito sem fala avaliável")

    mapping = _optimal_mapping(common, hyp)
    confusion = paired - sum(common[pair] for pair in mapping.items())
    of_voice = {voice: speaker for speaker, voice in mapping.items()}
    errors = []
    for voice, time in ref_time.items():
        if voice not in of_voice:
            errors.append(1.0)
            continue
        speaker = of_voice[voice]
        union = time + hyp_time[speaker] - common[speaker, voice]
        errors.append((union - common[speaker, voice]) / union)
    return Score(
        total_s=total / TICKS,
        miss_s=miss / TICKS,
        false_alarm_s=false_alarm / TICKS,
        confusion_s=confusion / TICKS,
        der=100 * (miss + false_alarm + confusion) / total,
        jer=100 * fmean(errors),
        mapping=mapping,
    )


# --- Falante por palavra, acertos e número de falantes ----------------------------------------


@dataclass(frozen=True)
class Hits:
    correct: int
    scored: int
    excluded: int = 0

    @property
    def percent(self) -> float:
        if not self.scored:
            raise ValueError("nada avaliado")
        return 100 * self.correct / self.scored


def _merged_turns(turns) -> list[tuple]:
    """Ordena por início, fim e falante; junta consecutivos do mesmo falante até 1,2 s."""
    merged: list[tuple] = []
    for start, end, who in sorted((s, e, who) for s, e, who in turns if e > s):
        if merged and merged[-1][2] == who and start - merged[-1][1] <= MERGE_GAP_S:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end), who)
        else:
            merged.append((start, end, who))
    return merged


def label_words(turns, words) -> list:
    """Falante de cada palavra `(início, fim)` pela regra escrita na seção 4.8.

    Sem passar para microssegundos nem arredondar: é a conta do app, também nos quase empates.
    Nos empates fica o primeiro da lista.
    """
    merged = _merged_turns(turns)
    labels = []
    for start, end in words:
        label, top = None, 0.0
        for turn_start, turn_end, who in merged:
            overlap = min(end, turn_end) - max(start, turn_start)
            if overlap > top:
                label, top = who, overlap
        if not top and merged:
            label = min(merged, key=lambda turn: max(turn[0] - end, start - turn[1], 0.0))[2]
        labels.append(label)
    return labels


def _first_start(start: int, end: int, spans) -> int:
    """Início, sem cortar na borda, do primeiro trecho com tempo em comum com o intervalo."""
    return next(s for s, e in spans if min(end, e) > max(start, s))


def word_accuracy(reference, words, labels, mapping: Mapping) -> Hits:
    """Fica fora a palavra sem fala no gabarito ou com metade ou mais em sobreposição."""
    ref = _by_label(reference)
    correct = scored = excluded = 0
    for (word_start, word_end), label in zip(words, labels, strict=True):
        start, end = _ticks(word_start), _ticks(word_end)
        time = {voice: _common(start, end, spans) for voice, spans in ref.items()}
        time = {voice: value for voice, value in time.items() if value}
        overlapped = sum(
            b - a
            for a, b in _elementary([(start, end)], *ref.values())
            if start <= a and b <= end and len(_active(ref, a)) > 1
        )
        if not time or 2 * overlapped >= end - start:
            excluded += 1
            continue
        # mais tempo, depois quem começa primeiro, depois o menor id
        voice = min(time, key=lambda v: (-time[v], _first_start(start, end, ref[v]), v))
        scored += 1
        correct += label is not None and mapping.get(label) == voice
    return Hits(correct=correct, scored=scored, excluded=excluded)


def turn_accuracy(reference_turns, hypothesis, mapping: Mapping) -> Hits:
    """Cada `(início, fim, voz)` é uma fala do roteiro; vale quem fala mais tempo dentro dela."""
    hyp = _by_label(hypothesis)
    correct = scored = 0
    for turn_start, turn_end, voice in reference_turns:
        start, end = _ticks(turn_start), _ticks(turn_end)
        time = {label: _common(start, end, spans) for label, spans in hyp.items()}
        top = max(time.values(), default=0)
        scored += 1
        if not top:
            continue
        # mais tempo, depois quem começa primeiro, depois a voz pareada; sem par por último
        label = min(
            (who for who, value in time.items() if value == top),
            key=lambda who: (
                _first_start(start, end, hyp[who]),
                who not in mapping,
                mapping.get(who, ""),
            ),
        )
        correct += mapping.get(label) == voice
    return Hits(correct=correct, scored=scored)


def speaker_counts(turns, word_labels) -> tuple[int, int]:
    """Rótulos com algum trecho na saída e rótulos que recebem ao menos uma palavra."""
    found = {who for start, end, who in turns if end > start}
    return len(found), len({label for label in word_labels if label is not None})


def speaker_error(found: int, true: int) -> int:
    return abs(found - true)


# --- Médias, tempo e escolha do parâmetro -----------------------------------------------------


def medians(by_recording: Mapping[str, Sequence[float]]) -> dict[str, float]:
    """Mediana das repetições de cada gravação."""
    return {name: median(values) for name, values in by_recording.items()}


def band_means(values: Mapping[str, float], voices: Mapping[str, int]) -> tuple[dict, float]:
    """Média por faixa (2, 3, 4 e 5-8 vozes) e macro, a média das 4 faixas."""
    bands: dict[str, list] = {"2": [], "3": [], "4": [], "5-8": []}
    for name, value in values.items():
        count = voices[name]
        bands["5-8" if 5 <= count <= 8 else str(count)].append(value)
    if not all(bands.values()):
        raise ValueError("falta gravação em alguma faixa")
    means = {band: fmean(found) for band, found in bands.items()}
    return means, fmean(means.values())


@dataclass(frozen=True)
class TimeSummary:
    by_recording: dict[str, float]  # mediana de t_load_s + t_proc_s
    total_s: float
    worst_rtf: float


def time_summary(runs, durations: Mapping[str, float]) -> TimeSummary:
    """`runs` traz `(gravação, t_load_s, t_proc_s)` de cada repetição."""
    totals: dict[str, list] = {}
    for name, load, process in runs:
        totals.setdefault(name, []).append(load + process)
    middle = medians(totals)
    return TimeSummary(
        by_recording=middle,
        total_s=sum(middle.values()),
        worst_rtf=max(value / durations[name] for name, value in middle.items()),
    )


@dataclass(frozen=True)
class Grid:
    points: tuple[Decimal, ...]
    step: Decimal
    default: Decimal


def _grid(first: str, step: str, default: str) -> Grid:
    points = tuple(Decimal(first) + Decimal(step) * index for index in range(11))
    return Grid(points, Decimal(step), Decimal(default))


GRIDS = {
    "A": _grid("0.30", "0.05", "0.55"),
    "B": _grid("0.30", "0.05", "0.55"),
    "C": _grid("0.30", "0.04", "0.50"),
}


@dataclass(frozen=True)
class Choice:
    chosen: Decimal
    extended: bool


def _best(curve: Mapping[Decimal, float], points, default: Decimal) -> Decimal:
    lowest = min(curve[point] for point in points)
    tied = [point for point in points if round(curve[point] - lowest, 9) < TIE_DER]
    return min(tied, key=lambda point: (abs(point - default), curve[point], point))


def choose_parameter(curve: Mapping[Decimal, float], grid: Grid) -> Choice:
    """`curve` é a DER macro de cada ponto rodado; a grade cresce 3 pontos, uma vez só."""
    points = list(grid.points)
    if missing := [point for point in points if point not in curve]:
        raise ValueError(f"pontos da grade sem resultado: {missing}")
    chosen = _best(curve, points, grid.default)
    extended = chosen in (points[0], points[-1])
    if extended:
        step = grid.step if chosen == points[-1] else -grid.step
        more = [chosen + step * index for index in (1, 2, 3)]
        if missing := [point for point in more if point not in curve]:
            raise ValueError(f"o escolhido é ponta e faltam os pontos a mais: {missing}")
        points += more
        chosen = _best(curve, points, grid.default)
    if extra := sorted(set(curve) - set(points)):
        raise ValueError(f"pontos fora da grade: {extra}")
    return Choice(chosen, extended)


# --- Comparação com os números oficiais -------------------------------------------------------


@dataclass(frozen=True)
class Check:
    item: str
    official: object
    checked: object
    difference: float | None
    ok: bool


def compare_percent(item: str, official: float, checked: float) -> Check:
    difference = abs(official - checked)
    return Check(item, official, checked, difference, round(difference, 9) <= TOLERANCE_PP)


def compare_exact(item: str, official: object, checked: object) -> Check:
    return Check(item, official, checked, None, official == checked)


def compare_mapping(item: str, official: Mapping, checked: Mapping) -> Check:
    """Igualdade exata de rótulo para voz; no JSON o rótulo é chave de texto."""
    as_text = [
        {str(label): voice for label, voice in found.items()} for found in (official, checked)
    ]
    return compare_exact(item, *as_text)


def exit_code(checks: Sequence[Check]) -> int:
    """0 só com alguma conferência feita e todas certas."""
    return 0 if checks and all(check.ok for check in checks) else 1


# --- Falas do roteiro -------------------------------------------------------------------------


def read_turns(path: Path, expected_sha256: str) -> tuple[list[tuple], Check]:
    """Falas `(início, fim, voz)` de `gabaritos/<gravação>.json` e a conferência do seu hash.

    O hash é o do texto com fim de linha LF (plan.md 4.10).
    """
    data = path.read_bytes().replace(b"\r\n", b"\n")
    document = json.loads(data)
    check = compare_exact(
        f"turns_sha256:{document['recording']}", expected_sha256, hashlib.sha256(data).hexdigest()
    )
    return [(turn["start"], turn["end"], turn["voice"]) for turn in document["turns"]], check
