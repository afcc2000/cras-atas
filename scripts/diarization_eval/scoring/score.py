"""DER, JER, acertos e falantes de uma gravação (plan.md, seção 4.6; spec, D6).

Só contas: sem arquivos nem CLI.
"""

from collections.abc import Hashable, Iterable, Mapping, Sequence

from pyannote.core import Annotation, Segment, Timeline
from pyannote.metrics.diarization import DiarizationErrorRate, JaccardErrorRate

# largura total do collar no pyannote.metrics: ±0,25 s em cada fronteira
COLLAR = 0.5

Turn = tuple[float, float, str]  # início, fim, falante


class AmbiguousScore(ValueError):
    """Empate que a spec não resolve e que mudaria o acerto."""


def to_annotation(turns: Iterable[Turn]) -> Annotation:
    """Trechos do mesmo falante que se tocam ou se cruzam viram um só."""
    annotation = Annotation()
    for track, (start, end, speaker) in enumerate(turns):
        annotation[Segment(start, end), track] = speaker
    return annotation.support()


def score_recording(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], duration: float
) -> dict[str, float]:
    """Porcentagens de 0 a 100 sem arredondar; componentes e total em segundos."""
    ref, hyp = to_annotation(reference), to_annotation(hypothesis)
    uem = Timeline([Segment(0.0, duration)])

    def der(collar: float, skip_overlap: bool) -> dict[str, float]:
        metric = DiarizationErrorRate(collar=collar, skip_overlap=skip_overlap)
        return metric(ref, hyp, uem=uem, detailed=True)

    main = der(COLLAR, False)
    jer = JaccardErrorRate(collar=COLLAR, skip_overlap=False)(ref, hyp, uem=uem)
    return {
        "der": 100 * main["diarization error rate"],
        "miss_s": main["missed detection"],
        "false_alarm_s": main["false alarm"],
        "confusion_s": main["confusion"],
        "total_s": main["total"],
        "der_no_collar": 100 * der(0.0, False)["diarization error rate"],
        "der_skip_overlap": 100 * der(COLLAR, True)["diarization error rate"],
        "jer": 100 * jer,
    }


def optimal_mapping(
    reference: Iterable[Turn], hypothesis: Iterable[Turn], duration: float
) -> dict[Hashable, str]:
    """Rótulo da hipótese -> voz do gabarito, o mapeamento da DER; sem par, fica de fora."""
    metric = DiarizationErrorRate(collar=COLLAR, skip_overlap=False)
    ref, hyp = metric.uemify(
        to_annotation(reference),
        to_annotation(hypothesis),
        uem=Timeline([Segment(0.0, duration)]),
        collar=COLLAR,
        skip_overlap=False,
    )
    return dict(metric.optimal_mapping(ref, hyp))


def _time_inside(start: float, end: float, timeline: Timeline) -> float:
    return sum(max(0.0, min(end, s.end) - max(start, s.start)) for s in timeline)


def _leaders(annotation: Annotation, start: float, end: float) -> list[Hashable]:
    """Falantes com o maior tempo dentro do intervalo; vazio se ninguém fala nele."""
    times = {
        label: round(_time_inside(start, end, annotation.label_timeline(label)), 9)
        for label in annotation.labels()
    }
    best = max(times.values(), default=0.0)
    return [label for label, time in times.items() if time == best] if best > 0 else []


def _only_outcome(outcomes: set[bool], start: float, end: float) -> bool:
    if len(outcomes) > 1:
        raise AmbiguousScore(f"empate de tempo entre {start} e {end} s muda o acerto")
    return outcomes.pop()


def word_accuracy(
    reference: Iterable[Turn],
    words: Sequence[tuple[float, float]],
    labels: Sequence[Hashable | None],
    mapping: Mapping[Hashable, str],
) -> dict[str, float]:
    """`words` é (início, fim) e `labels` o rótulo de cada uma, na mesma ordem.

    Fica fora a palavra sem fala no gabarito ou com metade ou mais em sobreposição.
    """
    ref = to_annotation(reference)
    overlap = ref.get_overlap().support()
    scored = correct = 0
    for (start, end), label in zip(words, labels, strict=True):
        voices = _leaders(ref, start, end)
        if not voices or round(2 * _time_inside(start, end, overlap) - (end - start), 9) >= 0:
            continue
        scored += 1
        # rótulo nulo ou sem par não é voz nenhuma, logo é erro
        found = mapping.get(label)
        correct += _only_outcome({found == voice for voice in voices}, start, end)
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
    """Cada trecho do gabarito é uma fala do roteiro: não os una antes de passar aqui."""
    turns = list(reference)
    if not turns:
        raise ValueError("gabarito sem falas")
    hyp = to_annotation(hypothesis)
    correct = 0
    for start, end, voice in turns:
        if labels := _leaders(hyp, start, end):
            correct += _only_outcome({mapping.get(label) == voice for label in labels}, start, end)
    return 100 * correct / len(turns)


def speaker_counts(
    reference: Iterable[Turn],
    hypothesis: Iterable[Turn],
    labels: Iterable[Hashable | None],
) -> dict[str, int]:
    """Trecho sem duração não é turno: não conta como falante detectado."""
    return {
        "speakers_true": len(to_annotation(reference).labels()),
        "speakers_found": len(to_annotation(hypothesis).labels()),
        "speakers_with_words": len({label for label in labels if label is not None}),
    }
