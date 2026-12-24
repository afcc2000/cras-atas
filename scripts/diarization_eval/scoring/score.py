"""DER e JER de uma gravação (plan.md, seção 4.6). Só contas: sem arquivos nem CLI."""

from collections.abc import Iterable

from pyannote.core import Annotation, Segment, Timeline
from pyannote.metrics.diarization import DiarizationErrorRate, JaccardErrorRate

# largura total do collar no pyannote.metrics: ±0,25 s em cada fronteira
COLLAR = 0.5

Turn = tuple[float, float, str]  # início, fim, falante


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
