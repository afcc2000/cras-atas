"""Chama a pontuação no ambiente isolado da seção 4.1 do plano."""

import os
import subprocess
from collections.abc import Sequence
from typing import Literal

from scripts.diarization_eval import contracts


def launch(module: Literal["score", "calibration"], arguments: Sequence[str] = ()) -> int:
    cache = contracts.open_cache(create=False)
    env = {
        **os.environ,
        **contracts.OFFLINE_ENV,
        "UV_PROJECT_ENVIRONMENT": str(cache.sub("scoring-venv")),
        "UV_CACHE_DIR": str(cache.sub("uv")),
    }
    command = [
        "uv", "run", "--project", "scripts/diarization_eval/scoring", "--locked",
        "--offline", "python", "-m", f"scripts.diarization_eval.scoring.{module}", *arguments,
    ]
    try:
        result = subprocess.run(  # noqa: S603 - comando uv, sem shell, argumentos da CLI
            command, cwd=contracts.REPO_ROOT, env=env, check=False,
        )
    except FileNotFoundError as exc:
        raise contracts.UsageError("uv não encontrado para iniciar a pontuação offline.") from exc
    return result.returncode


def cmd_score(_args: object) -> int:
    return launch("score")
