from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "frontend" / "js"


def _exported(source: str) -> set[str]:
    return set(re.findall(r"\bexport\s+function\s+([A-Za-z_$][\w$]*)", source))


def test_preference_contract() -> None:
    source = (JS / "preferences.js").read_text(encoding="utf-8")
    assert _exported(source) >= {
        "initPreferences",
        "getReduceTransparency",
        "setReduceTransparency",
    }
    assert '"cras_reduce_transparency"' in source
    assert 'localStorage.setItem(REDUCE_TRANSPARENCY_KEY, "1")' in source
    assert "localStorage.removeItem(REDUCE_TRANSPARENCY_KEY)" in source
    assert 'root.removeAttribute("data-glass")' in source
    assert 'root.setAttribute("data-glass", "on")' in source
    assert "catch" in source
    assert "sessionStorage" not in source
    assert "indexedDB" not in source
    assert "document.cookie" not in source


def test_viewport_contract() -> None:
    source = (JS / "viewport.js").read_text(encoding="utf-8")
    assert _exported(source) >= {"readKeyboard", "initViewport"}
    assert "scale !== 1" in source
    assert "innerHeight - height - offsetTop" in source
    assert "occupied >= 120 && typing" in source
    assert 'setAttribute("data-keyboard", "open")' in source
    assert 'removeAttribute("data-keyboard")' in source
    assert 'setProperty("--keyboard-inset"' in source
    assert "visualViewport" in source
