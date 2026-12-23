"""Numero exato do cache da casca do Service Worker (S1; plan.md §4.8 e §2.2).

Este e o **unico** teste com o numero exato. Os demais exigem so `cras-atas-shell-v\\d+`.
Sequencia reservada: Onda 4 = v5, S1 = v6, F1 = v7, F2 = v8. Nunca reutilizar numero: a CSP
so chega ao navegador que ja tem a casca em cache quando o nome do cache muda.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SW_JS = (ROOT / "frontend" / "sw.js").read_text(encoding="utf-8")

EXPECTED_CACHE_NAME = "cras-atas-shell-v7"


def test_shell_cache_has_the_exact_reserved_number() -> None:
    assert f'const CACHE_NAME = "{EXPECTED_CACHE_NAME}";' in SW_JS
    assert re.findall(r"cras-atas-shell-v\d+", SW_JS) == [EXPECTED_CACHE_NAME]


def test_shell_cache_never_reuses_an_older_or_reserved_number() -> None:
    number = int(EXPECTED_CACHE_NAME.rsplit("v", 1)[1])
    assert number > 4, "acima do v4 que ja esta nos navegadores"
    assert number != 5, "v5 e reservado para a Onda 4"


def test_activate_still_drops_every_other_shell_cache() -> None:
    assert '.filter((key) => key.startsWith("cras-atas-shell-") && key !== CACHE_NAME)' in SW_JS
    assert ".map((key) => caches.delete(key))" in SW_JS
