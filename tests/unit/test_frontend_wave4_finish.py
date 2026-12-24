"""Onda 4, fatia W6: títulos, textos de erro na tela e 401 em ``quiet`` (RF-05, RF-08, RF-09).

Contratos do plan.md §4.6 e §4.8. O número do cache e a lista do shell ficam em
``test_frontend_shell_cache.py``.
"""

from __future__ import annotations

import re
from pathlib import Path

from cras_atas.services.worker import ASR_FAILED_MESSAGE, ASR_MODEL_UNAVAILABLE_MESSAGE

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")
VIEWS_JS = (FRONTEND / "js" / "views.js").read_text(encoding="utf-8")

HOME_TITLE = "Cras Atas — transforme a gravação da reunião em ata"

MODEL_UNAVAILABLE_TEXT = (
    "O modo alternativo de transcrição não está disponível neste PC. "
    "Processe de novo no modo padrão."
)
FAILED_TEXT = (
    "Não foi possível transcrever este áudio no modo alternativo. "
    "Processe de novo no modo padrão ou tente o modo alternativo outra vez."
)
AUDIO_KEPT_HINT = '"O áudio original continua guardado no PC."'


def _block(source: str, signature: str) -> str:
    """Da assinatura até a chave que fecha o bloco que ela abre."""
    start = source.index(signature)
    depth = 0
    for index in range(source.index("{\n", start), len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise AssertionError(f"bloco sem fechamento: {signature}")


def test_titles() -> None:
    """CA-36.4: HTML e rota inicial com o título inteiro; as demais terminam em "· Cras Atas"."""
    assert re.findall(r"<title>(.*?)</title>", INDEX_HTML) == [HOME_TITLE]
    assert APP_JS.count(f'const HOME_TITLE = "{HOME_TITLE}";') == 1
    for claim in ("nuvem", "privacidade", "privado", "local"):
        assert claim not in HOME_TITLE.lower(), claim

    route_titles = _block(APP_JS, "const ROUTE_TITLES = {")
    assert re.findall(r"^\s+(\w+):", route_titles, flags=re.MULTILINE) == [
        "gravar", "historico", "privacidade", "configuracoes", "reuniao",
    ]
    assert APP_JS.count("document.title =") == 2
    route = _block(APP_JS, "function applyRoute() {")
    assert ('document.title = route.name === "gravar"\n'
            "    ? HOME_TITLE\n"
            "    : `${ROUTE_TITLES[route.name]} · Cras Atas`;") in route
    meeting = _block(APP_JS, "function renderCurrentMeeting() {")
    assert 'document.title = `${detail.meeting.title || "Reunião"} · Cras Atas`;' in meeting
    assert "· cras.atas" not in APP_JS


def test_worker_and_screen_texts_match() -> None:
    """CA-ERR.1: os textos de D5 são os mesmos no worker (W4) e na tela."""
    table = _block(VIEWS_JS, "const TRANSCRIPTION_ERROR_TEXTS = {")
    screen = dict(re.findall(r'^\s+(\w+):\s*"([^"]*)",?$', table, flags=re.MULTILINE))
    assert screen == {
        "asr_model_unavailable": ASR_MODEL_UNAVAILABLE_MESSAGE,
        "asr_failed": ASR_FAILED_MESSAGE,
    }
    assert ASR_MODEL_UNAVAILABLE_MESSAGE == MODEL_UNAVAILABLE_TEXT
    assert ASR_FAILED_MESSAGE == FAILED_TEXT


def test_error_text_comes_from_code() -> None:
    """CA-ERR.2: a tela escolhe o texto pelo código, mesmo com a mensagem antiga no banco."""
    card = _block(VIEWS_JS, "export function renderProcessingCard(\n"
                            "  meeting,\n"
                            "  { onReprocess, onDelete, canRequestNotification = null, "
                            "onRequestNotification = null },\n"
                            ") {")
    assert "const codedText = TRANSCRIPTION_ERROR_TEXTS[meeting.error_code];" in card
    assert ('text: codedText || meeting.error_message || "Não foi possível processar este áudio."'
            in card)
    # Para os dois códigos, a dica não repete o que a mensagem já diz.
    assert re.search(r"text: codedText\s*\? " + re.escape(AUDIO_KEPT_HINT) + r"\s*: cohereFailed",
                     card)
    # A mensagem gravada só aparece na tela por este cartão.
    assert "error_message" not in APP_JS


def test_quiet_401_clears_paired() -> None:
    """CA-N51.1: 401 na conferência silenciosa zera ``state.paired`` sem pedir pareamento."""
    ensure = _block(APP_JS, "async function ensurePaired({ quiet = false } = {}) {")
    catch = ensure[ensure.index("} catch (error) {"):]
    branch = catch[catch.index("if (quiet) {"):catch.index("} else if (error.status === 401)")]
    quiet = "\n".join(line for line in branch.splitlines() if not line.lstrip().startswith("//"))
    assert re.search(
        r"if \(!isAbort\(error\)\) \{\s*"
        r"if \(error\.status === 401\) \{\s*state\.paired = false;\s*\}\s*"
        r"noteBackendResult\(error\);",
        quiet,
    )
    assert "callApi" not in quiet and "requestPairing" not in ensure
    # O aviso do ticket recusado não é trocado nem apagado aqui.
    assert "showAlert" not in quiet and "clearAlert" not in ensure
    assert ensure.count("state.paired = false;") == 1
