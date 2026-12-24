"""DER, JER, acertos e falantes de uma gravação (plano, seção 4.6)."""

import json
from collections.abc import Hashable, Iterable, Mapping, Sequence
from functools import cache, cmp_to_key
from pathlib import Path

from pyannote.core import Annotation, Segment, Timeline
from pyannote.metrics.diarization import DiarizationErrorRate

COLLAR = 0.5
Turn = tuple[float, float, str]


def read_turns_file(path: str | Path) -> list[Turn]:
    """Lê os turnos gravados no gabarito, preservando a ordem do roteiro."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        (float(turn["start"]), float(turn["end"]), str(turn["voice"]))
        for turn in payload["turns"]
    ]


def _valid_turns(turns: Iterable[Turn]) -> list[Turn]:
    return [(float(start), float(end), speaker) for start, end, speaker in turns if end > start]


def to_annotation(turns: Iterable[Turn]) -> Annotation:
    """Trechos do mesmo falante que se tocam ou se cruzam viram um só."""
    annotation = Annotation()
    for track, (start, end, speaker) in enumerate(_valid_turns(turns)):
        annotation[Segment(start, end), track] = speaker
    return annotation.support()


def _us(value: float) -> int:
    return round(float(value) * 1_000_000)


def _label_number(label: Hashable) -> tuple[int, object]:
    text = str(label)
    if text.isdigit():
        return 0, int(text)
    digits = "".join(char for char in text if char.isdigit())
    return (1, int(digits)) if digits else (2, text)


def _segments(annotation: Annotation, label: Hashable) -> tuple[tuple[int, int], ...]:
    return tuple(
        (_us(segment.start), _us(segment.end))
        for segment in annotation.label_timeline(label)
    )


def _compare_labels(annotation: Annotation, left: Hashable, right: Hashable) -> int:
    """Compara todos os trechos, sem collar e sem cortar no fim do WAV."""
    left_segments = _segments(annotation, left)
    right_segments = _segments(annotation, right)
    for left_segment, right_segment in zip(left_segments, right_segments, strict=False):
        if left_segment != right_segment:
            return -1 if left_segment < right_segment else 1
    if len(left_segments) != len(right_segments):
        return -1 if len(left_segments) < len(right_segments) else 1
    left_number, right_number = _label_number(left), _label_number(right)
    return (left_number > right_number) - (left_number < right_number)


def _deterministic_mapping(
    ref: Annotation, hyp: Annotation, tie_hyp: Annotation | None = None
) -> dict[Hashable, Hashable]:
    """Maximum-overlap mapping with the deterministic tie-break from Emenda 2."""
    refs = sorted(ref.labels(), key=_label_number)
    hyps = sorted(hyp.labels(), key=_label_number)
    tie_hyp = tie_hyp or hyp
    ordered_hyps = sorted(hyps, key=cmp_to_key(lambda a, b: _compare_labels(tie_hyp, a, b)))
    label_rank = {label: index for index, label in enumerate(ordered_hyps)}
    overlap = {
        (reference, hypothesis): _us(
            ref.label_timeline(reference).crop(hyp.label_timeline(hypothesis)).duration()
        )
        for reference in refs
        for hypothesis in hyps
    }

    @cache
    def best(index: int, used: tuple[Hashable, ...]):
        if index == len(refs):
            return 0, ()
        reference = refs[index]
        used_set = set(used)
        options = [None, *(label for label in hyps if label not in used_set)]
        candidates = []
        for label in options:
            next_used = used if label is None else (*used, label)
            tail_score, tail_mapping = best(index + 1, next_used)
            score = tail_score + (overlap[reference, label] if label is not None else 0)
            candidates.append((score, ((reference, label), *tail_mapping)))
        best_score = max(score for score, _ in candidates)
        tied = [mapping for score, mapping in candidates if score == best_score]
        chosen = min(
            tied,
            key=lambda mapping: tuple(
                len(hyps) + 1 if label is None else label_rank[label]
                for _, label in mapping
            ),
        )
        return best_score, chosen

    _, pairs = best(0, ())
    return {label: reference for reference, label in pairs if label is not None}


def _evaluation_annotations(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], duration: float
) -> tuple[Annotation, Annotation, Annotation]:
    metric = DiarizationErrorRate(collar=COLLAR, skip_overlap=False)
    result = metric.uemify(
        to_annotation(reference),
        to_annotation(hypothesis),
        uem=Timeline([Segment(0.0, duration)]),
        collar=COLLAR,
        skip_overlap=False,
    )
    return result[0], result[1], to_annotation(hypothesis)


def _jer_with_mapping(reference: Annotation, hypothesis: Annotation, mapping: Mapping) -> float:
    if not reference.labels():
        return 1.0
    errors = []
    for voice in reference.labels():
        label = next((label for label, mapped in mapping.items() if mapped == voice), None)
        if label is None:
            errors.append(1.0)
            continue
        ref_timeline = reference.label_timeline(voice)
        hyp_timeline = hypothesis.label_timeline(label)
        total = ref_timeline.union(hyp_timeline).support().duration()
        false_alarm = hyp_timeline.duration() - hyp_timeline.crop(ref_timeline).duration()
        miss = ref_timeline.duration() - ref_timeline.crop(hyp_timeline).duration()
        errors.append((false_alarm + miss) / total if total else 1.0)
    return sum(errors) / len(errors)


def score_recording(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], duration: float
) -> dict[str, float]:
    """Porcentagens de 0 a 100; componentes e total permanecem em segundos."""
    ref, hyp = to_annotation(reference), to_annotation(hypothesis)
    uem = Timeline([Segment(0.0, duration)])

    def der(collar: float, skip_overlap: bool) -> dict[str, float]:
        metric = DiarizationErrorRate(collar=collar, skip_overlap=skip_overlap)
        return metric(ref, hyp, uem=uem, detailed=True)

    main = der(COLLAR, False)
    ref_c, hyp_c, hyp_raw = _evaluation_annotations(reference, hypothesis, duration)
    mapping = _deterministic_mapping(ref_c, hyp_c, hyp_raw)
    return {
        "der": 100 * main["diarization error rate"],
        "miss": main["missed detection"],
        "false_alarm": main["false alarm"],
        "confusion": main["confusion"],
        "total_s": main["total"],
        "der_no_collar": 100 * der(0.0, False)["diarization error rate"],
        "der_skip_overlap": 100 * der(COLLAR, True)["diarization error rate"],
        "jer": 100 * _jer_with_mapping(ref_c, hyp_c, mapping),
    }


def optimal_mapping(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], duration: float
) -> dict[Hashable, str]:
    """Rótulo da hipótese -> voz do gabarito, usando o desempate da Emenda 2."""
    ref, hyp, hyp_raw = _evaluation_annotations(reference, hypothesis, duration)
    return dict(_deterministic_mapping(ref, hyp, hyp_raw))


def _time_inside(start: float, end: float, timeline: Timeline) -> float:
    return sum(max(0.0, min(end, segment.end) - max(start, segment.start)) for segment in timeline)


def _leaders(annotation: Annotation, start: float, end: float) -> list[Hashable]:
    """Falantes ordenados por duração, início do trecho e id."""
    values = []
    for label in annotation.labels():
        timeline = annotation.label_timeline(label)
        time = _us(_time_inside(start, end, timeline))
        if not time:
            continue
        first = min(
            (
                _us(segment.start)
                for segment in timeline
                if segment.end > start and segment.start < end
            ),
            default=0,
        )
        values.append((label, time, first))
    best = max((value[1] for value in values), default=0)
    return [
        label
        for label, time, _ in sorted(
            values, key=lambda row: (-row[1], row[2], _label_number(row[0]))
        )
        if time == best
    ]


def _choose_hypothesis(annotation: Annotation, start: float, end: float, mapping: Mapping):
    labels = _leaders(annotation, start, end)
    if not labels:
        return None
    return min(
        labels,
        key=lambda label: (
            _us(
                min(
                    segment.start
                    for segment in annotation.label_timeline(label)
                    if segment.end > start and segment.start < end
                )
            ),
            0 if mapping.get(label) is not None else 1,
            _label_number(mapping[label]) if mapping.get(label) is not None else (9, ""),
            _label_number(label),
        ),
    )


def word_accuracy(
    reference: Iterable[Turn],
    words: Sequence[tuple[float, float]],
    labels: Sequence[Hashable | None],
    mapping: Mapping[Hashable, str],
) -> dict[str, float]:
    """Palavra sem fala, zero duração ou metade em sobreposição fica fora."""
    ref = to_annotation(reference)
    overlap = ref.get_overlap().support()
    scored = correct = 0
    for (start, end), label in zip(words, labels, strict=True):
        if end <= start:
            continue
        voices = _leaders(ref, start, end)
        if not voices or _us(2 * _time_inside(start, end, overlap)) >= _us(end - start):
            continue
        scored += 1
        correct += mapping.get(label) == voices[0]
    if not scored:
        raise ValueError("nenhuma palavra para avaliar")
    return {
        "word_accuracy": 100 * correct / scored,
        "words_scored": scored,
        "words_excluded": len(words) - scored,
    }


def turn_accuracy(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], mapping: Mapping[Hashable, str]
) -> float:
    """Cada trecho do gabarito é uma fala do roteiro, sem unir os turnos."""
    turns = _valid_turns(reference)
    if not turns:
        raise ValueError("gabarito sem falas")
    hyp = to_annotation(hypothesis)
    correct = 0
    for start, end, voice in turns:
        label = _choose_hypothesis(hyp, start, end, mapping)
        if label is not None:
            correct += mapping.get(label) == voice
    return 100 * correct / len(turns)


def speaker_counts(
    reference: Iterable[Turn],
    hypothesis: Iterable[Turn],
    labels: Iterable[Hashable | None],
) -> dict[str, int]:
    """Trecho sem duração não conta como turno ou falante detectado."""
    return {
        "speakers_true": len(to_annotation(reference).labels()),
        "speakers_found": len(to_annotation(hypothesis).labels()),
        "speakers_with_words": len({label for label in labels if label is not None}),
    }
