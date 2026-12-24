"""Onda 4, fatia W5: o erro de mídia pertence à fonte que falhou (RF-06, CA-99.1 e CA-99.3).

Contrato do plan.md §4.7. O comportamento é provado no navegador em
``tests/integration/test_frontend_wave4_browser.py``; aqui fica o contrato no código-fonte.
"""

from __future__ import annotations

import re
from pathlib import Path

JS_DIR = Path(__file__).resolve().parents[2] / "frontend" / "js"
APP_JS = (JS_DIR / "app.js").read_text(encoding="utf-8")
PLAYER_JS = (JS_DIR / "player.js").read_text(encoding="utf-8")


def _between(source: str, start: str, end: str) -> str:
    return source[source.index(start):source.index(end)]


def test_error_belongs_to_a_source() -> None:
    # O player informa o número da fonte que falhou e diz se ela ainda é a carregada.
    failed = _between(PLAYER_JS, "function mediaFailed() {", "function startPlayback() {")
    assert "const source = generation;" in failed
    assert "reportMediaError(meetingId, source);" in failed
    assert re.search(r"function isCurrentSource\(source\) \{\s*"
                     r"return sourceSet && source === generation;\s*\}", PLAYER_JS)
    returned = re.search(r"return \{\s*([\w,\s]+?)\s*\};\s*\}\s*$", PLAYER_JS)
    assert returned and "isCurrentSource" in returned.group(1)

    # O app repassa o número e o confere depois de cada espera (status e pareamento).
    assert "onMediaError: (meetingId, source) => handlePlayerMediaError(meetingId, source)," \
        in APP_JS
    handler = _between(APP_JS, "async function handlePlayerMediaError(meetingId, source) {",
                       "function bindMeetingPlayer() {")
    showing = handler[handler.index("const stillShowing"):handler.index("let failure")]
    assert "&& player.isCurrentSource(source)" in showing
    assert handler.count("!stillShowing()") == 2
