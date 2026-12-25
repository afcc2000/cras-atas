"""Junta `runs/` em `Docs/avaliacoes/diarizacao/execucoes/` (plano 4.10)."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path

from scripts.diarization_eval import contracts, labels, privacy, runner

PUBLISHED_STAGES = ("E4", "E5", "E6", "E7")


def _order(result: contracts.RunResult) -> tuple:
    spec = result.spec
    return (
        spec.recording,
        spec.variant,
        spec.param,
        spec.repetition,
        spec.threads,
        result.attempt,
    )


def _words(results_dir: Path, recording: str) -> tuple[list[tuple[float, float]], str]:
    path = results_dir / "palavras" / f"{recording}.json"
    if not path.is_file():
        raise contracts.UsageError(f"Falta palavras/{recording}.json: rode `words` antes.")
    text = path.read_text(encoding="utf-8")
    words = [(word["start"], word["end"]) for word in json.loads(text)["words"]]
    return words, contracts.text_sha256(text)


def _label(result: contracts.RunResult, words: list[tuple[float, float]]) -> list[int | None]:
    """A partir dos `turns` já gravados (4 casas), com o índice do rótulo do motor."""
    numbers: dict[str, int] = {}
    turns = []
    for start, end, who in result.turns:
        number = int(who) if who.isdigit() else numbers.setdefault(who, len(numbers))
        turns.append((start, end, number))
    if not contracts.has_speaker_turn(result.turns):
        return [None] * len(words)
    return labels.word_labels(words, turns)


def write_publishable(path: Path, document: dict) -> None:
    """Valida a trava de privacidade antes de o arquivo aparecer no repositório."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".tmp")
    part.write_text(
        json.dumps(document, ensure_ascii=False, indent=1, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    try:
        privacy.ensure_publishable([part])
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def publish(
    run_dir: Path, results_dir: Path, *, stages: Sequence[str] = PUBLISHED_STAGES
) -> list[Path]:
    """Todas as tentativas do código atual, por etapa e candidato; ensaio é recusado."""
    results = [item for item in runner.load_results(run_dir) if item.spec.stage in stages]
    if any(item.dry_run for item in results):
        raise contracts.UsageError("Há dados do ensaio (dry_run): eles não são publicados.")
    code = contracts.engine_code_sha256()
    current = [item for item in results if item.spec.engine_code_sha256 == code]
    if len(current) < len(results):
        # Mudou o código que mede: as etapas são refeitas e versões não se misturam (5.3).
        print(f"{len(results) - len(current)} execuções de código anterior ficaram de fora.")
    ok = [item.key for item in current if item.status == "ok"]
    if len(ok) != len(set(ok)):
        raise contracts.IntegrityError("Há duas execuções ok com a mesma chave.")

    manifest = results_dir / "manifesto.json"
    if not manifest.is_file():
        raise contracts.UsageError("Falta manifesto.json.")
    written = []
    for stage, candidate in sorted({(i.spec.stage, i.spec.candidate) for i in current}):
        group = sorted(
            (i for i in current if (i.spec.stage, i.spec.candidate) == (stage, candidate)),
            key=_order,
        )
        inputs = {"manifesto.json": contracts.text_sha256(manifest.read_bytes())}
        if stage == "E5":
            for item in group:
                words, digest = _words(results_dir, item.spec.recording)
                inputs[f"palavras/{item.spec.recording}.json"] = digest
                item.word_labels = _label(item, words)
        document = {
            "schema": contracts.SCHEMA_VERSION,
            "inputs": inputs,
            "stage": stage,
            "candidate": candidate,
            "runs": [item.to_dict() for item in group],
        }
        contracts.validate_result("execucoes", document)
        path = results_dir / "execucoes" / f"{stage}-{candidate}.json"
        write_publishable(path, document)
        written.append(path)
    return written


def cmd_publish(_args: object) -> int:
    cache = contracts.open_cache(create=False)
    with runner.study_lock(cache, honor_stop=False):
        written = publish(cache.sub("runs"), contracts.RESULTS_DIR)
    if not written:
        print("Nada para publicar.")
    for path in written:
        print(f"Publicado: execucoes/{path.name}")
    return 0
