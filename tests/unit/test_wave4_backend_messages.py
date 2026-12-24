"""Onda 4, fatia W4: mensagens de transcrição sem nome de motor e cabeçalho do start-local.

CA-ERR.1 (textos de D5) e CA-N51.2 (comentário sobre o token do `.env`).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from cras_atas.services import asr_cohere, worker

ROOT = Path(__file__).resolve().parents[2]
START_LOCAL = ROOT / "scripts" / "start-local.ps1"

# Textos literais de D5 (spec.md). A W6 usa os mesmos na tela.
MODEL_UNAVAILABLE = (
    "O modo alternativo de transcrição não está disponível neste PC. "
    "Processe de novo no modo padrão."
)
FAILED = (
    "Não foi possível transcrever este áudio no modo alternativo. "
    "Processe de novo no modo padrão ou tente o modo alternativo outra vez."
)
JARGON = (
    "cohere",
    "whisper",
    "transcribe",
    "motor",
    "asr",
    "onnx",
    "pesos",
    "download-models",
    ".ps1",
    "includecohere",
    "backend",
    "provider",
    "token",
)

HEADER_LINE = (
    "    - Padrao: loopback puro (http://127.0.0.1:8420). Usa o CRAS_ACCESS_TOKEN do .env "
    "quando ele existe; sem token configurado, nao pede pareamento."
)


def test_transcription_messages_are_plain() -> None:
    # As duas primeiras chegam ao banco e à tela; as de asr_cohere só aparecem em log.
    assert worker.ASR_MODEL_UNAVAILABLE_MESSAGE == MODEL_UNAVAILABLE
    assert worker.ASR_FAILED_MESSAGE == FAILED
    assert asr_cohere._UNAVAILABLE_MESSAGE == "Modo alternativo de transcrição indisponível."
    assert asr_cohere._FAILED_MESSAGE == "Falha no modo alternativo de transcrição."

    for message in (
        worker.ASR_MODEL_UNAVAILABLE_MESSAGE,
        worker.ASR_FAILED_MESSAGE,
        asr_cohere._UNAVAILABLE_MESSAGE,
        asr_cohere._FAILED_MESSAGE,
    ):
        found = [term for term in JARGON if term in message.lower()]
        assert not found, f"jargão {found} em: {message}"


def _parse_error_count() -> str:
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if not powershell:
        pytest.fail("powershell é necessário para analisar start-local.ps1")
    command = (
        "$tokens = $null; $errors = $null; "
        "[void][System.Management.Automation.Language.Parser]::ParseFile("
        "$env:CRAS_PARSE_TARGET, [ref]$tokens, [ref]$errors); "
        "Write-Output $errors.Count"
    )
    result = subprocess.run(  # noqa: S603 - executavel do sistema, comando fixo sem shell
        [powershell, "-NoProfile", "-Command", command],
        env={**os.environ, "CRAS_PARSE_TARGET": str(START_LOCAL)},
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    return result.stdout.strip()


def test_start_local_header_and_syntax() -> None:
    lines = START_LOCAL.read_text(encoding="utf-8").splitlines()

    # A linha 6 fica dentro do bloco de comentário de ajuda (<# ... #>).
    assert lines[0] == "<#"
    assert lines.index("#>") > 5
    assert lines[5] == HEADER_LINE
    assert not any("sem token (uso local" in line for line in lines)

    assert _parse_error_count() == "0"
