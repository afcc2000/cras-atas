"""Escolha do parâmetro, a mesma para A, B e C (plan.md, seção 4.6; spec, D5)."""

import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from statistics import fmean

from scripts.diarization_eval import contracts
from scripts.diarization_eval.scoring.score import StudyInputs, score_recording, write_result

TIE_POINTS = 0.1  # pontos percentuais
EXTENSION = 3


@dataclass(frozen=True)
class Choice:
    chosen: Decimal
    reason: str
    extend: tuple[Decimal, ...] = ()  # pontos a rodar antes de escolher de novo


def choose_parameter(
    curve: Mapping[Decimal, float], default: Decimal, *, extended: bool = False
) -> Choice:
    """`curve` é parâmetro -> DER macro das gravações de calibração.

    A grade cresce uma vez só: ao escolher de novo, passe `extended=True`.
    """
    points = sorted(curve)
    if len(points) < 2:
        raise ValueError("a curva precisa de pelo menos 2 pontos")
    best = min(curve.values())
    # o arredondamento impede que o erro binário transforme 0,1 exato em empate
    tied = [p for p in points if round(curve[p] - best, 9) < TIE_POINTS]
    chosen = min(tied, key=lambda p: (abs(p - default), curve[p], p))
    reason = (
        "menor DER macro"
        if len(tied) == 1
        else "empate a menos de 0,1 ponto: o mais perto do padrão"
    )

    extend: tuple[Decimal, ...] = ()
    if not extended and chosen in (points[0], points[-1]):
        step = points[0] - points[1] if chosen == points[0] else points[-1] - points[-2]
        extend = tuple(sorted(chosen + step * k for k in range(1, EXTENSION + 1)))
    return Choice(chosen, reason, extend)


def calibration_candidate(
    candidate: str, ders: Mapping[str, Mapping[str, float]],
) -> tuple[dict | None, list[str]]:
    """Devolve a linha do contrato ou os pontos adicionais que a E4 precisa rodar."""
    grid = contracts.GRIDS[candidate]
    recordings = set(contracts.CALIBRATION_RECORDINGS)
    base = grid.points()
    if any(set(ders.get(point, ())) != recordings for point in base):
        raise contracts.UsageError(f"Grade inicial de {candidate} incompleta.")
    curve = {Decimal(point): fmean(ders[point].values()) for point in base}
    default = Decimal(grid.default)
    choice = choose_parameter(curve, default)
    extension = [str(point) for point in choice.extend]
    if unexpected := set(ders) - set(base) - set(extension):
        raise contracts.IntegrityError(
            f"Pontos fora da grade de {candidate}: {', '.join(sorted(unexpected))}."
        )
    if pending := [point for point in extension if set(ders.get(point, ())) != recordings]:
        return None, pending
    if extension:
        curve.update((Decimal(point), fmean(ders[point].values())) for point in extension)
        choice = choose_parameter(curve, default, extended=True)
    return {
        "default": grid.default,
        "grid": base,
        "curve": [
            {"param": str(point), "der": dict(ders[str(point)]), "macro": curve[point]}
            for point in sorted(curve)
        ],
        "extended": bool(extension),
        "chosen": str(choice.chosen),
        "reason": choice.reason,
    }, []


def main() -> int:
    """Lê a E4 publicada e emite as extensões ou grava a calibração completa."""
    folder = contracts.RESULTS_DIR
    inputs = StudyInputs(folder)
    try:
        manifest = inputs.result("manifesto", "manifesto.json")
        recordings = {entry["id"]: entry for entry in manifest["recordings"]}
        ders: dict[str, dict[str, dict[str, float]]] = {c: {} for c in contracts.CANDIDATES}
        for run in inputs.runs(("E4",)):
            spec = run.spec
            if spec.recording not in contracts.CALIBRATION_RECORDINGS:
                raise contracts.IntegrityError(f"Gravação inválida na E4: {spec.recording}.")
            entry = recordings.get(spec.recording)
            if entry is None or entry["wav_sha256"] != spec.wav_sha256:
                raise contracts.IntegrityError(f"WAV de {spec.recording} difere do manifesto.")
            point = ders[spec.candidate].setdefault(spec.param, {})
            if spec.recording in point:
                raise contracts.IntegrityError(f"DER duplicada na E4: {spec.recording}.")
            point[spec.recording] = score_recording(
                inputs.references(entry), run.turns, entry["duration"],
            )["der"]
        rows, pending = {}, {}
        for candidate in contracts.CANDIDATES:
            row, extension = calibration_candidate(candidate, ders[candidate])
            if extension:
                pending[candidate] = extension
            else:
                rows[candidate] = row
        if pending:
            print(json.dumps({"extend": pending}, sort_keys=True))
            return 0
        document = {
            "schema": contracts.SCHEMA_VERSION, "inputs": inputs.hashes, "candidates": rows,
        }
        contracts.validate_result("calibracao", document)
        write_result(folder / "calibracao.json", document)
    except contracts.DiarEvalError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return int(exc.exit_code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
