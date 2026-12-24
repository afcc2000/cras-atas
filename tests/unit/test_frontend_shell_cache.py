"""Onda 4, fatia W6: lista e número do cache do shell (RF-04, CA-36.2; plan.md §4.8).

Único lugar com o número exato do cache: os outros testes conferem só o formato.
"""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
SW_JS = (FRONTEND / "sw.js").read_text(encoding="utf-8")
TOKENS_CSS = (FRONTEND / "css" / "tokens.css").read_text(encoding="utf-8")

EXPECTED_CACHE_NAME = "cras-atas-shell-v5"
FONT_PATHS = (
    "/fonts/CinzelDecorative-Regular.ttf",
    "/fonts/CormorantGaramond-MediumItalic-latin.woff2",
    "/fonts/RobotoFlex-wght300-700-latin.woff2",
)
EXPECTED_APP_SHELL = (
    "/",
    "/index.html",
    "/manifest.webmanifest",
    "/css/tokens.css",
    "/css/app.css",
    "/css/print.css",
    "/js/app.js",
    "/js/api.js",
    "/js/recorder.js",
    "/js/views.js",
    "/js/export.js",
    "/js/player.js",
    "/icons/favicon.svg",
    "/icons/icon-192.png",
    "/icons/icon-512.png",
    *FONT_PATHS,
)


def test_shell_has_fonts_and_expected_cache() -> None:
    names = re.findall(r'^const CACHE_NAME = "([^"]+)";$', SW_JS, flags=re.MULTILINE)
    assert names == [EXPECTED_CACHE_NAME]

    block = re.search(r"^const APP_SHELL = \[\n(.*?)\n\];$", SW_JS, flags=re.MULTILINE | re.DOTALL)
    assert block is not None
    entries = re.findall(r'"([^"]+)"', block.group(1))
    assert sorted(entries) == sorted(EXPECTED_APP_SHELL)
    assert len(entries) == len(set(entries)) == 18

    # Toda fonte que o CSS pede está no shell; licenças e README ficam fora.
    assert sorted(re.findall(r'url\("(/fonts/[^"]+)"\)', TOKENS_CSS)) == sorted(FONT_PATHS)
    for path in entries:
        if path != "/":
            assert (FRONTEND / path.lstrip("/")).is_file(), path
