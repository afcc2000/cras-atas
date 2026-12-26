"""DER, JER, acertos e falantes de uma gravação (plano, seção 4.6)."""

import json
import sys
from collections.abc import Hashable, Iterable, Mapping, Sequence
from functools import cmp_to_key
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from pyannote.core import Annotation, Segment, Timeline
from pyannote.metrics.diarization import DiarizationErrorRate
from scipy.optimize import linear_sum_assignment
from scripts.diarization_eval import contracts, privacy
from scripts.diarization_eval.scoring import aggregate

COLLAR = 0.5
Turn = tuple[float, float, str]


def read_turns_file(path: str | Path) -> list[Turn]:
    """Lê os turnos gravados no gabarito, preservando a ordem do roteiro."""
    return _script_turns(json.loads(Path(path).read_text(encoding="utf-8")))


def _script_turns(payload: Mapping) -> list[Turn]:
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
    refs = sorted(ref.labels(), key=str)
    hyps = hyp.labels()
    tie_hyp = tie_hyp or hyp
    ordered_hyps = sorted(hyps, key=cmp_to_key(lambda a, b: _compare_labels(tie_hyp, a, b)))
    # Colunas de peso zero permitem que qualquer voz fique sem par.
    overlap = np.zeros((len(refs), len(hyps) + len(refs)), dtype=np.int64)
    hyp_timelines = [hyp.label_timeline(label) for label in ordered_hyps]
    for row, reference in enumerate(refs):
        for col, timeline in enumerate(hyp_timelines):
            overlap[row, col] = sum(
                _time_inside(segment.start, segment.end, timeline)
                for segment in ref.label_timeline(reference)
            )

    def maximum(weights: np.ndarray) -> int:
        rows, cols = linear_sum_assignment(weights, maximize=True)
        return int(weights[rows, cols].sum())

    remaining = list(range(overlap.shape[1]))
    target = maximum(overlap)
    mapping = {}
    for row, reference in enumerate(refs):
        options = [col for col in remaining if overlap[row, col] > 0]
        options.append(next(col for col in remaining if col >= len(hyps)))
        for col in options:
            rest = [other for other in remaining if other != col]
            value = int(overlap[row, col])
            if value + maximum(overlap[row + 1 :, rest]) == target:
                if value:
                    mapping[ordered_hyps[col]] = reference
                target -= value
                remaining = rest
                break
    return mapping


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
    reference, hypothesis = list(reference), list(hypothesis)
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


def _time_inside(start: float, end: float, timeline: Timeline) -> int:
    left, right = _us(start), _us(end)
    return sum(
        max(0, min(right, _us(segment.end)) - max(left, _us(segment.start)))
        for segment in timeline
    )


def _leaders(annotation: Annotation, start: float, end: float) -> list[Hashable]:
    """Falantes ordenados por duração, início do trecho e id."""
    values = []
    for label in annotation.labels():
        timeline = annotation.label_timeline(label)
        time = _time_inside(start, end, timeline)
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
            values, key=lambda row: (-row[1], row[2], str(row[0]))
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
            mapping.get(label, ""),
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
        if not voices or 2 * _time_inside(start, end, overlap) >= _us(end) - _us(start):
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


class StudyInputs:
    """Leitura dos resultados publicados, guardando o hash do texto realmente usado."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.hashes: dict[str, str] = {}
        self._text: dict[str, str] = {}

    def read(self, name: str, expected: str | None = None) -> str:
        if name not in self._text:
            try:
                data = (self.folder / name).read_bytes()
            except FileNotFoundError as exc:
                raise contracts.UsageError(f"Falta publicar {name}.") from exc
            self.hashes[name] = contracts.text_sha256(data)
            self._text[name] = data.decode("utf-8")
        if expected is not None and self.hashes[name] != expected:
            raise contracts.IntegrityError(f"SHA-256 diferente para {name}.")
        return self._text[name]

    def result(self, kind: str, name: str, expected: str | None = None) -> dict:
        try:
            document = json.loads(self.read(name, expected))
            contracts.validate_result(kind, document)
        except ValueError as exc:
            raise contracts.IntegrityError(f"Contrato inválido em {name}: {exc}") from exc
        return document

    def references(self, entry: Mapping) -> list[Turn]:
        recording = entry["id"]
        name = f"gabaritos/{recording}.rttm"
        turns = []
        for line in self.read(name, entry["rttm_sha256"]).splitlines():
            if not line.strip():
                continue
            fields = line.split()
            if len(fields) != 10 or fields[:2] != ["SPEAKER", recording]:
                raise contracts.IntegrityError(f"Turno RTTM inválido em {name}.")
            start, duration = map(float, fields[3:5])
            turns.append((start, start + duration, fields[7]))
        return turns

    def runs(self, stages: Sequence[str]) -> Iterable[contracts.RunResult]:
        seen = set()
        for stage in stages:
            for candidate in contracts.CANDIDATES:
                name = f"execucoes/{stage}-{candidate}.json"
                if not (self.folder / name).is_file():
                    continue
                document = self.result("execucoes", name)
                for row in document["runs"]:
                    if row["status"] != "ok" or row["dry_run"]:
                        continue
                    try:
                        run = contracts.RunResult.from_dict(row)
                    except (TypeError, ValueError) as exc:
                        raise contracts.IntegrityError(
                            f"Execução inválida em {name}: {exc}"
                        ) from exc
                    if (run.spec.stage, run.spec.candidate) != (stage, candidate):
                        raise contracts.IntegrityError(f"Execução em arquivo incorreto: {name}.")
                    if run.key in seen:
                        raise contracts.IntegrityError(f"Execução ok duplicada em {name}.")
                    seen.add(run.key)
                    yield run


def _measurement(
    inputs: StudyInputs, run: contracts.RunResult, entry: Mapping, reference: list[Turn],
) -> dict:
    recording = run.spec.recording
    gabarito = inputs.result("gabaritos", f"gabaritos/{recording}.json", entry["turns_sha256"])
    if any(gabarito[key] != entry[key] for key in ("wav_sha256", "script_sha256")):
        raise contracts.IntegrityError(f"Gabarito e manifesto divergem para {recording}.")
    words_doc = inputs.result("palavras", f"palavras/{recording}.json")
    if gabarito["recording"] != recording or words_doc["recording"] != recording:
        raise contracts.IntegrityError(f"Identificador de gravação incorreto em {recording}.")
    words = [(word["start"], word["end"]) for word in words_doc["words"]]
    labels = run.word_labels
    if labels is None and not contracts.has_speaker_turn(run.turns):
        labels = [None] * len(words)
    if labels is None or len(labels) != len(words):
        raise contracts.IntegrityError(f"Rótulos e palavras de {recording} não conferem.")
    labels = [str(label) if label is not None else None for label in labels]
    turns = _script_turns(gabarito)
    duration = entry["duration"]
    mapping = optimal_mapping(reference, run.turns, duration)
    return {
        **score_recording(reference, run.turns, duration),
        **word_accuracy(reference, words, labels, mapping),
        **speaker_counts(reference, run.turns, labels),
        "turn_accuracy": turn_accuracy(turns, run.turns, mapping),
        "mapping": mapping,
    }


def score_study(folder: Path) -> dict:
    inputs = StudyInputs(folder)
    manifest = inputs.result("manifesto", "manifesto.json")
    recordings = {entry["id"]: entry for entry in manifest["recordings"]}
    rows = []
    variants = [name for name in contracts.VARIANTS if name != "cal"]
    seen = set()
    for run in inputs.runs(("E5", "E6", "E7")):
        spec = run.spec
        if spec.variant not in variants:
            continue
        entry = recordings.get(spec.recording)
        if entry is None or entry["wav_sha256"] != spec.wav_sha256:
            raise contracts.IntegrityError(f"WAV da execução {spec.recording} difere do manifesto.")
        key = (spec.stage, spec.variant, spec.recording, spec.repetition, spec.threads)
        if key in seen:
            raise contracts.IntegrityError(f"Mais de uma execução ok para {spec.recording}.")
        seen.add(key)
        if spec.stage == "E7":
            continue  # só informação: fica nos resultados brutos, fora das contas (plano 4.3)
        standard = spec.threads == contracts.THREADS
        reference = inputs.references(entry)
        metrics = (
            _measurement(inputs, run, entry, reference)
            if spec.stage == "E5" else score_recording(reference, run.turns, entry["duration"])
        )
        rows.append({
            "round": variants.index(spec.variant) + 1,
            "variant": spec.variant,
            "recording": spec.recording,
            "repetition": spec.repetition,
            "stage": spec.stage,
            "threads": spec.threads,
            "standard": standard,
            "t_load_s": run.t_load_s,
            "t_proc_s": run.t_proc_s,
            "first_of_session": run.first_of_session,
            "started_at_utc": run.started_at_utc,
            "memory": run.to_dict()["memory"],
            **metrics,
        })
    if not any(row["stage"] == "E5" for row in rows):
        raise contracts.UsageError("Faltam execuções ok publicadas da E5.")
    document = {
        "schema": contracts.SCHEMA_VERSION,
        "inputs": inputs.hashes,
        "runs": [row for row in rows if row["stage"] == "E5" and row["standard"]],
        "summary": {
            variant: aggregate.variant_summary(rows, recordings, variant)
            for variant in variants if any(row["variant"] == variant for row in rows)
        },
    }
    contracts.validate_result("pontuacao", document)
    return document


def write_result(path: Path, document: dict) -> None:
    with NamedTemporaryFile(dir=path.parent, suffix=".json", delete=False) as temp:
        partial = Path(temp.name)
    try:
        partial.write_text(json.dumps(document, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        privacy.ensure_publishable([partial])
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def main() -> int:
    try:
        folder = contracts.RESULTS_DIR
        write_result(folder / "pontuacao.json", score_study(folder))
    except contracts.DiarEvalError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return int(exc.exit_code)
    print("Pontuação gravada em pontuacao.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
