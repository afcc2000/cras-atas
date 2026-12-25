"""Conferência independente do estudo de vozes (plan.md 4.8, spec.md D5 e D6).

Segunda conta, escrita a partir do plano, sem a pontuação nem o app: só a biblioteca padrão e,
do próprio estudo, os contratos (S1) e a conferência de privacidade do que é gravado.
Trecho de duração zero (`fim <= início`) sai antes de tudo. No mapeamento e nos acertos, os
tempos viram microssegundos inteiros, para comparar e empatar sem erro de ponto flutuante. O
falante por palavra é a exceção: segue a conta do app, em ponto flutuante de 64 bits.
"""

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from statistics import fmean, median

from scripts.diarization_eval import contracts, privacy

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
        if turn_end <= turn_start:  # trecho vazio não é fala (4.6)
            continue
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


def _by_band(values: Mapping[str, float], voices: Mapping[str, int]) -> dict[str, float]:
    """Média das faixas (2, 3, 4 e 5-8 vozes) que têm alguma gravação."""
    bands: dict[str, list] = {}
    for name, value in values.items():
        count = voices[name]
        bands.setdefault("5-8" if 5 <= count <= 8 else str(count), []).append(value)
    return {band: None if None in found else fmean(found) for band, found in bands.items()}


def band_means(values: Mapping[str, float], voices: Mapping[str, int]) -> tuple[dict, float]:
    """Média por faixa (2, 3, 4 e 5-8 vozes) e macro, a média das 4 faixas."""
    means = _by_band(values, voices)
    if len(means) != len(contracts.BANDS):
        raise ValueError("falta gravação em alguma faixa")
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


# --- Leitura do que foi publicado -------------------------------------------------------------

SECONDS_TOLERANCE = 1e-6
RATIO_TOLERANCE = 1e-9
REPETITIONS = 3  # menos que isso, a gravação de medição fica sem dado
QUALITY = ("der", "jer", "word_accuracy", "turn_accuracy", "speaker_error")
SECONDS_FIELDS = ("miss", "false_alarm", "confusion", "total_s")
PERCENT_FIELDS = (
    "der",
    "der_no_collar",
    "der_skip_overlap",
    "jer",
    "word_accuracy",
    "turn_accuracy",
)
COUNT_FIELDS = (
    "speakers_true",
    "speakers_found",
    "speakers_with_words",
    "words_scored",
    "words_excluded",
)
ROUNDS = tuple(name for name in contracts.VARIANTS if name != "cal")


class _Published:
    """Arquivos de `Docs/avaliacoes/diarizacao`, com o hash de tudo o que foi lido."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.hashes: dict[str, str] = {}

    def result(self, kind: str, name: str) -> dict:
        try:
            data = (self.folder / name).read_bytes()
        except FileNotFoundError as exc:
            raise contracts.UsageError(f"Falta publicar {name}.") from exc
        try:
            self.hashes[name] = contracts.text_sha256(data)
            document = json.loads(data)
            contracts.validate_result(kind, document)
        except ValueError as exc:
            raise contracts.IntegrityError(f"Contrato inválido em {name}: {exc}") from exc
        return document

    def ok_runs(self) -> list:
        """Execuções `ok` e fora do ensaio de E4 a E7; quem chama filtra por `spec.stage`."""
        runs, seen = [], set()
        for stage in ("E4", "E5", "E6", "E7"):
            for candidate in contracts.CANDIDATES:
                name = f"execucoes/{stage}-{candidate}.json"
                if not (self.folder / name).is_file():
                    continue
                for row in self.result("execucoes", name)["runs"]:
                    if row["status"] != "ok" or row["dry_run"]:
                        continue
                    try:
                        run = contracts.RunResult.from_dict(row)
                        turns = [(start, end, int(who)) for start, end, who in run.turns]
                    except (KeyError, TypeError, ValueError) as exc:
                        raise contracts.IntegrityError(f"Execução inválida em {name}.") from exc
                    spec = run.spec
                    if (spec.stage, spec.candidate) != (stage, candidate):
                        raise contracts.IntegrityError(f"Execução no arquivo errado: {name}.")
                    identity = (
                        stage,
                        candidate,
                        spec.variant,
                        spec.param,
                        spec.recording,
                        spec.repetition,
                        spec.threads,
                    )
                    if identity in seen:
                        raise contracts.IntegrityError(f"Execução ok repetida em {name}.")
                    seen.add(identity)
                    runs.append((run, turns))
        return runs


class _Study:
    def __init__(self, folder: Path):
        self.published = _Published(folder)
        manifest = self.published.result("manifesto", "manifesto.json")
        self.recordings = {entry["id"]: entry for entry in manifest["recordings"]}
        self.checks: list[Check] = []
        self._turns: dict[str, list] = {}
        self._words: dict[str, list] = {}

    def entry(self, spec) -> dict:
        entry = self.recordings.get(spec.recording)
        if entry is None or entry["wav_sha256"] != spec.wav_sha256:
            raise contracts.IntegrityError(f"WAV de {spec.recording} difere do manifesto.")
        return entry

    def reference(self, recording: str) -> list[tuple]:
        if recording not in self._turns:
            name = f"gabaritos/{recording}.json"
            if self.published.result("gabaritos", name)["recording"] != recording:
                raise contracts.IntegrityError(f"Gravação errada em {name}.")
            turns, check = read_turns(
                self.published.folder / name, self.recordings[recording]["turns_sha256"]
            )
            self._turns[recording] = turns
            self.checks.append(check)
        return self._turns[recording]

    def words(self, recording: str) -> list[tuple]:
        if recording not in self._words:
            name = f"palavras/{recording}.json"
            document = self.published.result("palavras", name)
            if document["recording"] != recording:
                raise contracts.IntegrityError(f"Gravação errada em {name}.")
            self._words[recording] = [(w["start"], w["end"]) for w in document["words"]]
        return self._words[recording]


# --- Números conferidos -----------------------------------------------------------------------


def _digest(value: object) -> str:
    """Listas longas entram em `conferencia.json` só pelo hash."""
    return hashlib.sha256(contracts.canonical_json(value)).hexdigest()


def _measure(study: _Study, run, turns) -> dict:
    """Todas as contas de uma execução; os acertos por palavra só na E5."""
    spec = run.spec
    duration = study.entry(spec)["duration"]
    reference = study.reference(spec.recording)
    main = score(reference, turns, duration)
    found = len({who for start, end, who in turns if end > start})
    true = len({voice for start, end, voice in reference if end > start})
    values = {
        "der": main.der,
        "miss": main.miss_s,
        "false_alarm": main.false_alarm_s,
        "confusion": main.confusion_s,
        "total_s": main.total_s,
        "der_no_collar": score(reference, turns, duration, collar=0).der,
        "der_skip_overlap": score(reference, turns, duration, skip_overlap=True).der,
        "jer": main.jer,
        "mapping": main.mapping,
        "speakers_true": true,
        "speakers_found": found,
        "speaker_error": speaker_error(found, true),
    }
    if spec.stage != "E5":
        return values
    words = study.words(spec.recording)
    labels = label_words(turns, words)
    hits = word_accuracy(reference, words, labels, main.mapping)
    study.checks.append(
        compare_exact(
            f"word_labels:{spec.variant}/{spec.recording}/r{spec.repetition}/t{spec.threads}",
            _digest(
                labels
                if run.word_labels is None and not contracts.has_speaker_turn(run.turns)
                else run.word_labels
            ),
            _digest(labels),
        )
    )
    return values | {
        "word_accuracy": hits.percent,
        "words_scored": hits.scored,
        "words_excluded": hits.excluded,
        "speakers_with_words": speaker_counts(turns, labels)[1],
        "turn_accuracy": turn_accuracy(reference, turns, main.mapping).percent,
    }


def _quality(by_recording: Mapping[str, Mapping | None]) -> dict:
    """Faixas, macro e micro das gravações de medição dadas; `None` é gravação sem dado."""
    voices = {name: contracts.RECORDING_SPEAKERS[name] for name in by_recording}
    per_metric = {
        metric: _by_band({n: row and row[metric] for n, row in by_recording.items()}, voices)
        for metric in QUALITY
    }
    bands = {
        band: {metric: per_metric[metric][band] for metric in QUALITY} for band in per_metric["der"]
    }
    full = len(bands) == len(contracts.BANDS)
    rows = list(by_recording.values())
    total = sum(row["total_s"] for row in rows) if None not in rows else 0
    return {
        "bands": bands,
        "macro": {
            metric: fmean(found.values()) if full and None not in found.values() else None
            for metric, found in per_metric.items()
        },
        # a mediana da DER de cada gravação, ponderada pelo tempo de fala do gabarito
        "micro": sum(row["der"] * row["total_s"] for row in rows) / total if total else None,
    }


def _summary(study: _Study, rows: Sequence[tuple]) -> dict:
    """Agregados de uma rodada (4.6); `rows` são `(execução, contas)` com 8 threads."""
    measured = [
        name
        for name, entry in study.recordings.items()
        if entry["set"] == "medicao" and name != contracts.RAM_RECORDING
    ]
    # as de medição entram só pela E5 e aparecem sempre; `ram-60` entra só pela E6
    grouped: dict[str, list] = {name: [] for name in measured}
    for run, values in rows:
        name, stage = run.spec.recording, run.spec.stage
        if (stage == "E5" and name in measured) or (
            stage == "E6" and name == contracts.RAM_RECORDING
        ):
            grouped.setdefault(name, []).append((run, values))
    # sem as 3 repetições, a gravação de medição fica sem dado
    complete = {
        name: found
        for name, found in grouped.items()
        if name not in measured or len({run.spec.repetition for run, _ in found}) == REPETITIONS
    }
    middle = {
        name: {
            key: median(values[key] for _, values in found)
            for key in found[0][1]
            if key != "mapping"
        }
        for name, found in complete.items()
    }
    time = medians(
        {
            name: [run.t_load_s + run.t_proc_s for run, _ in found]
            for name, found in complete.items()
        }
    )
    first: dict[str, float] = {}
    marked = [run for found in grouped.values() for run, _ in found if run.first_of_session]
    for run in sorted(marked, key=lambda run: datetime.fromisoformat(run.started_at_utc)):
        first.setdefault(run.spec.recording, run.t_load_s + run.t_proc_s)
    by_name = {name: middle.get(name) for name in measured}
    shared = {n for n in measured if (study.recordings[n]["supertonic_share"] or 0) > 0}
    return {
        **_quality(by_name),
        "with_supertonic": _quality({n: v for n, v in by_name.items() if n in shared}),
        "without_supertonic": _quality({n: v for n, v in by_name.items() if n not in shared}),
        "time": {
            "recordings": {
                name: {"median_s": time.get(name), "first_s": first.get(name)} for name in grouped
            },
            "sum_s": sum(time[n] for n in measured) if set(measured) <= set(time) else None,
        },
        "rtf": {
            name: time[name] / study.recordings[name]["duration"] if name in time else None
            for name in grouped
        },
        "ram": {
            name: max(
                (
                    run.memory.peak_working_set
                    for run, _ in complete.get(name, [])
                    if run.memory.peak_working_set is not None
                ),
                default=None,
            )
            for name in grouped
        },
        "repetitions": {
            name: _repetitions([values["der"] for _, values in found], name in complete)
            for name, found in grouped.items()
        },
        "der_outside_measurement": {
            name: values["der"] for name, values in middle.items() if name not in measured
        },
    }


def _repetitions(ders: Sequence[float], complete: bool) -> dict:
    return {
        "count": len(ders),
        "der_median": median(ders) if complete else None,
        "der_range": max(ders) - min(ders) if complete else None,
    }


def _tolerance(path: Sequence[str]) -> float | None:
    """Folga pelo lugar do número no resumo; `None` é igualdade exata."""
    if path[1] in ("ram",) or path[-1] == "count":
        return None
    if path[1] == "time":
        return SECONDS_TOLERANCE
    if path[1] == "rtf" or path[-1] == "speaker_error":
        return RATIO_TOLERANCE
    return TOLERANCE_PP


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _compare(item: str, official: object, checked: object, tolerance: float | None) -> Check:
    if tolerance is None or not (_is_number(official) and _is_number(checked)):
        return compare_exact(item, official, checked)
    difference = abs(official - checked)
    return Check(item, official, checked, difference, round(difference, 9) <= tolerance)


def _compare_tree(path: tuple, official: object, checked: object) -> list[Check]:
    """Compara o resumo folha a folha; o que só existe de um lado reprova."""
    if isinstance(official, Mapping) and isinstance(checked, Mapping):
        found = []
        for key in sorted(set(official) | set(checked)):
            if key in official and key in checked:
                found += _compare_tree((*path, key), official[key], checked[key])
            else:
                where = "official" if key in official else "checked"
                found.append(Check(".".join((*path, key)), where, "ausente do outro", None, False))
        return found
    return [_compare(".".join(("summary", *path)), official, checked, _tolerance(path))]


def _check_scores(study: _Study, runs: Sequence[tuple], official: Mapping) -> None:
    rows: dict[str, list] = {}
    standard: dict[str, tuple] = {}
    for run, turns in runs:
        spec = run.spec
        # a E7 é só informação (plano 4.3): o filtro é a etapa, nunca `expected_speakers`
        if spec.stage not in ("E5", "E6") or spec.variant not in ROUNDS:
            continue
        values = _measure(study, run, turns)
        if spec.threads != contracts.THREADS:
            continue
        rows.setdefault(spec.variant, []).append((run, values))
        if spec.stage == "E5":
            standard[f"{spec.variant}/{spec.recording}/r{spec.repetition}"] = (run, values)
    if not standard:
        raise contracts.UsageError("Faltam execuções ok publicadas da E5.")
    listed = [
        (f"{row['variant']}/{row['recording']}/r{row['repetition']}", row)
        for row in official["runs"]
    ]
    published = dict(listed)
    # lista, não conjunto: linha repetida no oficial também reprova
    study.checks.append(compare_exact("runs", sorted(n for n, _ in listed), sorted(standard)))
    for name in sorted(set(published) & set(standard)):
        row, (run, values) = published[name], standard[name]
        study.checks.append(
            compare_exact(f"{name}.round", row["round"], ROUNDS.index(run.spec.variant) + 1)
        )
        for key in PERCENT_FIELDS:
            study.checks.append(compare_percent(f"{name}.{key}", row[key], values[key]))
        for key in SECONDS_FIELDS:
            study.checks.append(_compare(f"{name}.{key}", row[key], values[key], SECONDS_TOLERANCE))
        for key in COUNT_FIELDS:
            study.checks.append(compare_exact(f"{name}.{key}", row[key], values[key]))
        study.checks.append(compare_mapping(f"{name}.mapping", row["mapping"], values["mapping"]))
    summary = {variant: _summary(study, found) for variant, found in rows.items()}
    study.checks += _compare_tree((), official["summary"], summary)


def _check_calibration(study: _Study, runs: Sequence[tuple], official: Mapping) -> None:
    ders: dict[str, dict] = {}
    for run, turns in runs:
        spec = run.spec
        if spec.stage != "E4" or spec.variant != "cal":
            continue
        duration = study.entry(spec)["duration"]
        result = score(study.reference(spec.recording), turns, duration)
        point = ders.setdefault(spec.candidate, {}).setdefault(Decimal(spec.param), {})
        point[spec.recording] = result.der
    study.checks.append(compare_exact("calibracao.candidates", sorted(official), sorted(ders)))
    for candidate in sorted(set(official) & set(ders)):
        found, row, grid = ders[candidate], official[candidate], GRIDS[candidate]
        item = f"calibracao.{candidate}"
        if any(set(by) != set(contracts.CALIBRATION_RECORDINGS) for by in found.values()):
            raise contracts.IntegrityError(f"Faltam gravações na E4 de {candidate}.")
        curve = {point: fmean(by.values()) for point, by in found.items()}
        try:
            choice = choose_parameter(curve, grid)
        except ValueError as exc:
            raise contracts.IntegrityError(f"E4 de {candidate}: {exc}") from exc
        published = {Decimal(point["param"]): point for point in row["curve"]}
        study.checks += [
            compare_exact(f"{item}.default", row["default"], f"{grid.default:.2f}"),
            compare_exact(f"{item}.grid", row["grid"], [f"{p:.2f}" for p in grid.points]),
            compare_exact(f"{item}.extended", row["extended"], choice.extended),
            compare_exact(f"{item}.chosen", row["chosen"], f"{choice.chosen:.2f}"),
            compare_exact(
                f"{item}.points",
                [f"{p:.2f}" for p in sorted(published)],
                [f"{p:.2f}" for p in sorted(curve)],
            ),
        ]
        for point in sorted(set(published) & set(curve)):
            name = f"{item}.{point:.2f}"
            study.checks.append(
                compare_percent(f"{name}.macro", published[point]["macro"], curve[point])
            )
            study.checks += [
                compare_percent(f"{name}.{rec}", published[point]["der"][rec], found[point][rec])
                for rec in contracts.CALIBRATION_RECORDINGS
            ]


def crosscheck_study(folder: Path) -> tuple[dict, list[Check]]:
    """Recalcula o que foi publicado; devolve o `conferencia.json` e as conferências."""
    study = _Study(folder)
    official = study.published.result("pontuacao", "pontuacao.json")
    calibration = study.published.result("calibracao", "calibracao.json")
    try:
        runs = study.published.ok_runs()
        _check_scores(study, runs, official)
        _check_calibration(study, runs, calibration["candidates"])
    except (KeyError, IndexError, TypeError, ValueError, ArithmeticError) as exc:
        raise contracts.IntegrityError(
            f"Resultado publicado fora do formato ({type(exc).__name__}: {exc})."
        ) from exc
    document = {
        "schema": contracts.SCHEMA_VERSION,
        "inputs": study.published.hashes,
        "items": [asdict(check) for check in study.checks],
    }
    contracts.validate_result("conferencia", document)
    return document, study.checks


def _write(path: Path, document: Mapping) -> None:
    """Troca o arquivo de uma vez, e só depois de passar pela conferência de privacidade."""
    partial = path.with_name(f"{path.stem}.part.json")
    try:
        partial.write_text(
            json.dumps(document, indent=1, ensure_ascii=False, allow_nan=False) + "\n", "utf-8"
        )
        privacy.ensure_publishable([partial])
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def cmd_crosscheck(_args: object) -> int:
    """0 tudo igual; 1 alguma diferença; 2 falta arquivo; 3 conteúdo inválido."""
    folder = contracts.RESULTS_DIR
    document, checks = crosscheck_study(folder)
    _write(folder / "conferencia.json", document)
    failed = [check.item for check in checks if not check.ok]
    print(f"Conferência: {len(checks)} item(ns), {len(failed)} diferença(s).")
    for item in failed[:20]:
        print(f"  diferente: {item}")
    return exit_code(checks)
