from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_CSS = (ROOT / "frontend" / "css" / "app.css").read_text(encoding="utf-8")
PRINT_CSS = (ROOT / "frontend" / "css" / "print.css").read_text(encoding="utf-8")


def _rule(source: str, selector: str) -> str:
    match = re.search(
        rf"(?m)^\s*{re.escape(selector)}\s*\{{(?P<body>[^{{}}]*)\}}",
        source,
    )
    assert match, f"CSS rule missing: {selector}"
    return match.group("body")


def test_meeting_delivery_styles_use_semantic_classes_and_responsive_hierarchy():
    badge = _rule(APP_CSS, ".status-tag")
    assert "border: var(--border-width) solid var(--ink-dark);" in badge
    assert "color: var(--ink-dark);" in badge

    assert (
        "margin: 0 0 var(--space-4);"
        in _rule(APP_CSS, ".meeting-meta-compact")
    )
    assert "color: var(--ink-muted-light);" in _rule(APP_CSS, ".meeting-meta-compact")
    assert (
        "font-size: 0.9375rem;"
        in _rule(APP_CSS, ".meeting-meta-compact")
    )

    delivery = _rule(APP_CSS, ".delivery-actions-bar")
    assert "margin: 0 0 var(--space-6);" in delivery
    assert "padding-bottom: var(--space-4);" in delivery
    assert "border-bottom: var(--border-width) solid var(--border-light);" in delivery
    assert "background: var(--ink-dark);" in _rule(APP_CSS, ".btn-primary")
    assert re.search(
        r'\.delivery-actions-bar\[data-native-share="true"\] \.btn-row > \.delivery-share,\s*'
        r'\.delivery-actions-bar\[data-native-share="false"\] \.btn-row > \.delivery-copy\s*\{'
        r"[^}]*background:\s*var\(--ink-dark\);",
        APP_CSS,
    )


def test_delivery_actions_buttons_wrap_on_mobile_without_changing_other_rows():
    media_blocks = re.finditer(
        r"@media\s*\(max-width:\s*768px\)\s*\{"
        r"(?P<body>[^{}]*(?:\{[^{}]*\}[^{}]*)*)\}",
        APP_CSS,
    )
    mobile_body = next(
        (
            match.group("body")
            for match in media_blocks
            if ".delivery-actions-bar .btn-row > :is(button, details)" in match.group("body")
        ),
        None,
    )
    assert mobile_body

    assert "grid-template-columns: repeat(6, minmax(0, 1fr));" in _rule(
        mobile_body, ".delivery-actions-bar .btn-row"
    )
    assert "grid-column: span 2;" in _rule(
        mobile_body, ".delivery-actions-bar .btn-row > :is(button, details)"
    )
    buttons = re.search(r"\.delivery-actions-bar \.btn-row > button,\s*"
                        r"\.delivery-more > summary\s*\{(?P<body>[^{}]*)\}", mobile_body)
    assert buttons
    assert "min-height: 48px;" in buttons.group("body")
    assert re.search(r"min-width:\s*0;", buttons.group("body"))

    primary = re.search(
        r'\.delivery-actions-bar\[data-native-share="true"\] \.btn-row > \.delivery-share,\s*'
        r'\.delivery-actions-bar\[data-native-share="false"\] \.btn-row > \.delivery-copy\s*\{'
        r"(?P<body>[^{}]*)\}",
        mobile_body,
    )
    assert primary
    assert "grid-column: span 6;" in primary.group("body")
    assert "min-height: 56px;" in primary.group("body")
    assert not re.search(
        r"(?m)^\s*\.btn-row\s*>\s*button\s*\{",
        APP_CSS,
    )


def test_nested_delivery_surface_uses_container_relative_padding():
    nested_surface = _rule(APP_CSS, ".main-content .delivery-surface")
    assert "border: var(--border-width) solid var(--border-light);" in nested_surface
    assert "border-radius: var(--radius-surface);" in nested_surface
    assert "padding: var(--space-6) var(--space-4);" in nested_surface

    desktop_padding = re.search(
        r"@media\s*\(min-width:\s*431px\)\s*\{\s*"
        r"\.main-content\s+\.delivery-surface\s*\{"
        r"[^}]*padding-inline:\s*var\(--space-6\);",
        APP_CSS,
    )
    assert desktop_padding


def test_nested_delivery_surface_is_reset_for_print():
    nested_print_reset = re.search(
        r"\.main-content,\s*"
        r"\.delivery-surface,\s*"
        r"\.main-content\s+\.delivery-surface,\s*"
        r"article,\s*"
        r"section\s*"
        r"\{(?P<body>[^{}]*)\}",
        PRINT_CSS,
    )
    assert nested_print_reset
    assert re.search(r"\bpadding:\s*0;", nested_print_reset.group("body"))
    assert re.search(r"\bborder:\s*0;", nested_print_reset.group("body"))


def test_support_editor_and_destructive_actions_preserve_accessibility_contracts():
    assert "margin-top: var(--space-6);" in _rule(APP_CSS, ".support-section")

    support_card = _rule(APP_CSS, ".support-card")
    assert "background: var(--bg-snow);" in support_card
    assert "border: var(--border-width) solid var(--border-light);" in support_card
    assert "min-height: var(--target-primary);" in _rule(APP_CSS, ".support-card > summary")

    sticky_bar = _rule(APP_CSS, ".editor-sticky-bar")
    assert "position: sticky;" in sticky_bar
    assert "bottom: var(--keyboard-inset, 0px);" in sticky_bar
    assert "z-index: 10;" in sticky_bar
    assert "env(safe-area-inset-bottom)" in sticky_bar

    assert "padding-bottom: var(--space-4);" in _rule(APP_CSS, ".minutes-editor")
    for selector in (
        ".minutes-editor input,",
        ".minutes-editor textarea,",
        ".minutes-editor select",
    ):
        assert selector in APP_CSS
    assert "scroll-margin-bottom: calc(5rem + var(--keyboard-inset, 0px));" in APP_CSS

    tertiary_danger = _rule(APP_CSS, ".btn-tertiary-danger")
    assert "border-color: transparent;" in tertiary_danger
    assert "background: transparent;" in tertiary_danger
    assert "color: var(--ink-muted-light);" in tertiary_danger
    assert "min-height: var(--target-min);" in tertiary_danger
    history_delete = _rule(APP_CSS, ".history-item .btn-tertiary-danger")
    assert "align-self: end;" in history_delete
    assert "justify-self: end;" in history_delete
    assert "min-height: var(--target-min);" in history_delete
    assert ".btn-tertiary-danger:hover," in APP_CSS
    assert ".btn-tertiary-danger:focus-visible" in APP_CSS

    danger_footer = _rule(APP_CSS, ".danger-footer")
    assert "display: flex;" in danger_footer
    assert "flex-wrap: wrap;" in danger_footer
    assert "justify-content: space-between;" in danger_footer

    advanced_options = _rule(APP_CSS, ".advanced-options")
    assert "border-top: var(--border-width) solid var(--border-light);" in advanced_options
    assert "min-height: var(--target-min);" in _rule(APP_CSS, ".advanced-options > summary")
    assert "display: none;" in _rule(APP_CSS, ".print-only")


def test_print_styles_show_print_only_and_exclude_screen_controls():
    assert "display: block !important;" in _rule(PRINT_CSS, ".print-only")
    for selector in (
        ".delivery-actions-bar,",
        ".editor-sticky-bar,",
        ".danger-footer,",
        ".advanced-options,",
        ".support-card.print-exclude,",
        ".support-card:not(#apoio-transcricao),",
        ".support-card > summary",
    ):
        assert selector in PRINT_CSS
    hidden_controls = re.search(
        r"\.delivery-actions-bar,\s*"
        r"\.editor-sticky-bar,\s*"
        r"\.danger-footer,\s*"
        r"\.advanced-options,\s*"
        r"\.support-card\.print-exclude,\s*"
        r"\.support-card:not\(#apoio-transcricao\),\s*"
        r"\.support-card\s*>\s*summary\s*"
        r"\{(?P<body>[^{}]*)\}",
        PRINT_CSS,
    )
    assert hidden_controls
    assert "display: none !important;" in hidden_controls.group("body")

    transcript = _rule(PRINT_CSS, "#apoio-transcricao:not(.print-exclude)")
    assert "display: block !important;" in transcript
    assert "border: 0 !important;" in transcript
    assert "padding: 0 !important;" in transcript
    assert "margin: 0 !important;" in transcript
    assert "background: #FFFFFF !important;" in transcript

    for preserved_rule in (
        "@page {",
        ".screen-only,",
        ".transcript.is-hidden {",
        "orphans: 3;",
        "widows: 3;",
        "break-after: avoid;",
    ):
        assert preserved_rule in PRINT_CSS


def test_cras_css_keeps_focus_motion_and_rejects_warm_or_decorative_effects():
    assert re.search(
        r":focus-visible\s*\{\s*outline:\s*2px solid currentColor;"
        r"\s*outline-offset:\s*4px;\s*\}",
        APP_CSS,
    )
    assert "@media (prefers-reduced-motion: reduce)" in APP_CSS
    assert re.search(r"\.capture-tile\s*\{[^}]*box-shadow:", APP_CSS, re.DOTALL)
    assert not re.search(
        r"(?i)#(?:EDE8DD|F3EEE4)\b|linear-gradient\s*\(|"
        r"radial-gradient\s*\(|backdrop-filter\s*:",
        APP_CSS,
    )
