"""Numero exato do cache da casca do Service Worker (S1; plan.md §4.8 e §2.2).

Este e o **unico** teste com o numero exato. Os demais exigem so `cras-atas-shell-v\\d+`.
Sequencia reservada: Onda 4 = v5, S1 = v6, F1 = v7, sync = v8, F2 = v9,
ajustes = v10;
v11 reservado ao rollback da A1; visual = v12 a v28; R2 = v29. Nunca reutilizar
numero: a CSP so chega ao navegador que ja tem a casca em cache quando o nome do cache muda.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
SW_JS = (FRONTEND / "sw.js").read_text(encoding="utf-8")
TOKENS_CSS = (FRONTEND / "css" / "tokens.css").read_text(encoding="utf-8")

EXPECTED_CACHE_NAME = "cras-atas-shell-v29"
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
    "/css/glass.css",
    "/css/print.css",
    "/js/app.js",
    "/js/api.js",
    "/js/recorder.js",
    "/js/views.js",
    "/js/export.js",
    "/js/player.js",
    "/js/preferences.js",
    "/js/viewport.js",
    "/js/ai-settings.js",
    "/js/ai-text.js",
    "/icons/favicon.svg",
    "/icons/icon-192.png",
    "/icons/icon-512.png",
    *FONT_PATHS,
)


def test_shell_cache_has_the_exact_reserved_number() -> None:
    assert f'const CACHE_NAME = "{EXPECTED_CACHE_NAME}";' in SW_JS
    assert re.findall(r"cras-atas-shell-v\d+", SW_JS) == [EXPECTED_CACHE_NAME]


def test_shell_cache_never_reuses_an_older_or_reserved_number() -> None:
    number = int(EXPECTED_CACHE_NAME.rsplit("v", 1)[1])
    assert number > 4, "acima do v4 que ja esta nos navegadores"
    assert number != 5, "v5 e reservado para a Onda 4"
    assert number != 11, "v11 e reservado ao rollback da A1"


def test_activate_still_drops_every_other_shell_cache() -> None:
    assert '.filter((key) => key.startsWith("cras-atas-shell-") && key !== CACHE_NAME)' in SW_JS
    assert ".map((key) => caches.delete(key))" in SW_JS


def test_shell_has_fonts_and_expected_cache() -> None:
    names = re.findall(r'^const CACHE_NAME = "([^"]+)";$', SW_JS, flags=re.MULTILINE)
    assert names == [EXPECTED_CACHE_NAME]

    block = re.search(r"^const APP_SHELL = \[\n(.*?)\n\];$", SW_JS, flags=re.MULTILINE | re.DOTALL)
    assert block is not None
    entries = re.findall(r'"([^"]+)"', block.group(1))
    assert sorted(entries) == sorted(EXPECTED_APP_SHELL)
    assert len(entries) == len(set(entries)) == 23

    # Toda fonte que o CSS pede está no shell; licenças e README ficam fora.
    assert sorted(re.findall(r'url\("(/fonts/[^"]+)"\)', TOKENS_CSS)) == sorted(FONT_PATHS)
    for path in entries:
        if path != "/":
            assert (FRONTEND / path.lstrip("/")).is_file(), path
