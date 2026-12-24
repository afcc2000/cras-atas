"""Confere que o diff fica nos caminhos previstos pelo plano."""

from __future__ import annotations

import fnmatch
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from scripts.diarization_eval import contracts

ALLOWED_PATTERNS = (
    "scripts/diarization_eval/**",
    "tests/fixtures/diarization_eval/**",
    "Docs/avaliacoes/diarizacao/**",
    "intent/avaliar-diarizacao/**",
    "Docs/STATE.md",
    "intent/BACKLOG.md",
)

SLICE_PATTERNS = {
    "S1": (
        "scripts/diarization_eval/__init__.py",
        "scripts/diarization_eval/__main__.py",
        "scripts/diarization_eval/README.md",
        "scripts/diarization_eval/ruff.toml",
        "scripts/diarization_eval/contracts.py",
        "scripts/diarization_eval/assets.json",
        "scripts/diarization_eval/integrity.py",
        "scripts/diarization_eval/privacy.py",
        "scripts/diarization_eval/isolation.py",
        "scripts/diarization_eval/cleanup.py",
        "scripts/diarization_eval/tests/conftest.py",
        "scripts/diarization_eval/tests/test_diar_contracts.py",
        "scripts/diarization_eval/tests/test_diar_integrity.py",
        "scripts/diarization_eval/tests/test_diar_privacy.py",
        "scripts/diarization_eval/tests/test_diar_isolation.py",
        "scripts/diarization_eval/tests/test_diar_cleanup.py",
        "intent/avaliar-diarizacao/plan.md",
    ),
    "S2": (
        "scripts/diarization_eval/voices.py",
        "scripts/diarization_eval/voice_check.py",
        "scripts/diarization_eval/tts_*.ps1",
        "scripts/diarization_eval/tests/test_diar_voices.py",
        "scripts/diarization_eval/tests/test_diar_voice_check.py",
        "tests/fixtures/diarization_eval/vozes.json",
        "tests/fixtures/diarization_eval/frases-checagem.json",
    ),
    "S3": (
        "scripts/diarization_eval/engines.py",
        "scripts/diarization_eval/worker.py",
        "scripts/diarization_eval/runner.py",
        "scripts/diarization_eval/pc_state.py",
        "scripts/diarization_eval/words.py",
        "scripts/diarization_eval/labels.py",
        "scripts/diarization_eval/publish.py",
        "scripts/diarization_eval/rehearsal.py",
        "scripts/diarization_eval/tests/test_diar_*.py",
    ),
    "S4": ("scripts/diarization_eval/scoring/**", "scripts/diarization_eval/scoring_launch.py"),
    "S5": (
        "scripts/diarization_eval/corpus.py",
        "scripts/diarization_eval/groundtruth.py",
        "scripts/diarization_eval/tests/test_diar_corpus.py",
        "scripts/diarization_eval/tests/test_diar_groundtruth.py",
        "scripts/diarization_eval/tests/test_diar_scripts.py",
        "tests/fixtures/diarization_eval/roteiros/**",
    ),
    "S6": (
        "scripts/diarization_eval/crosscheck.py",
        "scripts/diarization_eval/tests/test_diar_crosscheck.py",
    ),
    "S7": (
        "scripts/diarization_eval/gates.py",
        "scripts/diarization_eval/report.py",
        "scripts/diarization_eval/tests/test_diar_gates.py",
        "scripts/diarization_eval/tests/test_diar_report.py",
    ),
    "X3a": (
        "Docs/avaliacoes/diarizacao/palavras/**",
        "Docs/avaliacoes/diarizacao/execucoes/E4-*.json",
        "Docs/avaliacoes/diarizacao/calibracao.json",
    ),
    "X1": (
        "Docs/avaliacoes/diarizacao/manifesto.json",
        "Docs/avaliacoes/diarizacao/declaracoes.json",
    ),
    "X2": (
        "Docs/avaliacoes/diarizacao/manifesto.json",
        "Docs/avaliacoes/diarizacao/vozes.json",
        "Docs/avaliacoes/diarizacao/gabaritos/**",
        "tests/fixtures/diarization_eval/roteiros/**",
    ),
    "X3b": (
        "Docs/avaliacoes/diarizacao/execucoes/E5-*.json",
        "Docs/avaliacoes/diarizacao/execucoes/E6-*.json",
        "Docs/avaliacoes/diarizacao/execucoes/E7-*.json",
        "Docs/avaliacoes/diarizacao/pontuacao.json",
    ),
    "X5": (),
    "X4": (
        "Docs/avaliacoes/diarizacao/conferencia.json",
        "Docs/avaliacoes/diarizacao/regua.json",
        "Docs/avaliacoes/diarizacao/relatorio.md",
        "Docs/STATE.md",
        "intent/BACKLOG.md",
    ),
}


def _matches(path: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def disallowed(paths: Sequence[str], slice_id: str | None = None) -> list[str]:
    if slice_id is not None and slice_id not in SLICE_PATTERNS:
        raise contracts.UsageError(f"fatia desconhecida: {slice_id}")
    allowed = SLICE_PATTERNS[slice_id] if slice_id else ALLOWED_PATTERNS
    return [path for path in paths if not _matches(path.replace("\\", "/"), allowed)]


def check(
    base: str,
    *,
    slice_id: str | None = None,
    repo_root: Path = contracts.REPO_ROOT,
    out: TextIO = sys.stdout,
    err: TextIO = sys.stderr,
) -> int:
    # --no-renames: um arquivo do app movido aparece também pelo caminho de origem.
    # ls-files --others: arquivo novo ainda não rastreado também conta.
    commands = (
        ["git", "diff", "--name-only", "--no-renames", "-z", base, "--"],
        ["git", "ls-files", "--others", "--exclude-standard", "-z"],
    )
    paths: list[str] = []
    try:
        for command in commands:
            result = subprocess.run(  # noqa: S603 - fixed git args, base is a git ref
                command,
                cwd=repo_root,
                capture_output=True,
                check=True,
            )
            for name in result.stdout.split(b"\0"):
                path = name.decode("utf-8", errors="replace")
                if path and path not in paths:
                    paths.append(path)
    except (OSError, subprocess.CalledProcessError):
        print(f"Base inválida ou indisponível: {base}", file=err)
        return int(contracts.ExitCode.USAGE)
    refused = disallowed(paths, slice_id)
    if refused:
        print("Arquivos fora da lista permitida: " + ", ".join(refused), file=err)
        return int(contracts.ExitCode.USAGE)
    print(f"Isolamento ok: {len(paths)} arquivo(s) alterado(s).", file=out)
    return 0


def cmd_check_isolation(args: object) -> int:
    return check(args.base, slice_id=args.slice)
