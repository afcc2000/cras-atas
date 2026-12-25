from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
CHECKER = ROOT / "scripts" / "verify-frontend-static.ps1"
POWERSHELL = shutil.which("powershell") or "powershell"


def _copy_frontend(tmp_path: Path) -> Path:
    target = tmp_path / "frontend"
    shutil.copytree(FRONTEND, target)
    return target


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text, f"mutante não encontrou: {old!r} em {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _add_sheet(match: re.Match[str]) -> str:
    tag = match.group(0)
    if 'class="' in tag:
        return tag.replace('class="', 'class="glass-sheet ', 1)
    return tag.replace("<dialog", '<dialog class="glass-sheet"', 1)


PRINT_RESET = (
    "@media print { .glass, .glass-dark, .glass-sheet { "
    "background: #FFFFFF !important; -webkit-backdrop-filter: none !important; "
    "backdrop-filter: none !important; box-shadow: none !important; } }"
)


def _print_reset(transform):
    """Muda só a regra que _wire() acrescenta; o print.css já tem outros !important."""

    def apply(frontend: Path) -> None:
        _replace(frontend / "css" / "print.css", PRINT_RESET, transform(PRINT_RESET))

    return apply


def _wire(frontend: Path) -> None:
    """Liga só na cópia as classes que a V4 vai pôr no HTML e nos componentes."""
    index = frontend / "index.html"
    text = index.read_text(encoding="utf-8")
    text = text.replace('<nav class="tab-bar"', '<nav class="tab-bar glass-dark"', 1)
    text = re.sub(r"<dialog\b[^>]*>", _add_sheet, text)
    index.write_text(text, encoding="utf-8")

    views = frontend / "js" / "views.js"
    text = views.read_text(encoding="utf-8")
    text = text.replace('className: "editor-sticky-bar"', 'className: "editor-sticky-bar glass"', 1)
    views.write_text(text, encoding="utf-8")
    player = frontend / "js" / "player.js"
    text = player.read_text(encoding="utf-8")
    text = text.replace(
        'className: "audio-player screen-only"', 'className: "audio-player glass screen-only"', 1
    )
    player.write_text(text, encoding="utf-8")

    print_css = frontend / "css" / "print.css"
    text = print_css.read_text(encoding="utf-8")
    text += "\n/* Regras de impressão ligadas só na cópia de teste. */\n"
    text += PRINT_RESET + "\n"
    print_css.write_text(text, encoding="utf-8")

    app_css = frontend / "css" / "app.css"
    text = app_css.read_text(encoding="utf-8")
    text = re.sub(
        r"(\.speaker-option[^{]*\{[^}]*?)\s*box-shadow:\s*inset[^;]+;",
        r"\1 outline: 2px solid var(--ink-dark);",
        text,
        count=1,
        flags=re.S,
    )
    app_css.write_text(text, encoding="utf-8")


def _run(frontend: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - executável e argumentos são fixos; root é temporário
        [
            POWERSHELL,
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(CHECKER),
            "-Stage",
            "glass",
            "-FrontendRoot",
            str(frontend),
        ],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
        timeout=60,
    )


def _block(source: str, marker: str) -> tuple[int, int]:
    start = source.index(marker)
    open_at = source.index("{", start)
    depth = 0
    for index in range(open_at, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return start, index + 1
    raise AssertionError(f"bloco sem fechamento: {marker}")


def test_wired_copy_passes_every_rule(tmp_path: Path) -> None:
    frontend = _copy_frontend(tmp_path)
    _wire(frontend)
    result = _run(frontend)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "G1 a G13" in result.stdout


def _mutants() -> list[tuple[str, str, object]]:
    def mutate_css(marker: str, transform):
        def apply(frontend: Path) -> None:
            path = frontend / "css" / "glass.css"
            source = path.read_text(encoding="utf-8")
            path.write_text(transform(source, marker), encoding="utf-8")

        return apply

    def create(relative: str, content: str):
        def apply(frontend: Path) -> None:
            (frontend / relative).write_text(content + "\n", encoding="utf-8")

        return apply

    def append(relative: str, content: str):
        def apply(frontend: Path) -> None:
            path = frontend / relative
            path.write_text(
                path.read_text(encoding="utf-8") + "\n" + content + "\n", encoding="utf-8"
            )

        return apply

    def remove_media_term(term: str):
        return mutate_css("@media", lambda source, _: source.replace(term, "", 1))

    def reorder_media(frontend: Path) -> None:
        path = frontend / "css" / "glass.css"
        source = path.read_text(encoding="utf-8")
        start, end = _block(source, "@media")
        block = source[start:end]
        source = source[:start] + source[end:]
        supports_at = source.index("@supports")
        source = source[:supports_at] + block + "\n" + source[supports_at:]
        path.write_text(source, encoding="utf-8")

    def add_outside_support(frontend: Path) -> None:
        path = frontend / "css" / "glass.css"
        path.write_text(
            path.read_text(encoding="utf-8") + "\n.glass { backdrop-filter: var(--glass-blur); }\n",
            encoding="utf-8",
        )

    def add_card_glass(frontend: Path) -> None:
        path = frontend / "css" / "glass.css"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            ':root[data-glass="on"] .glass {',
            (
                ':root[data-glass="on"] .card {\n'
                '  backdrop-filter: var(--glass-blur);\n'
                '}\n:root[data-glass="on"] .glass {'
            ),
            1,
        )
        path.write_text(text, encoding="utf-8")

    def remove_print_reset(frontend: Path) -> None:
        path = frontend / "css" / "print.css"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            (
                "background: #FFFFFF !important; -webkit-backdrop-filter: none !important; "
                "backdrop-filter: none !important; box-shadow: none !important;"
            ),
            "",
            1,
        )
        path.write_text(text, encoding="utf-8")

    def remove_desktop_blur(frontend: Path) -> None:
        path = frontend / "css" / "tokens.css"
        source = path.read_text(encoding="utf-8")
        start, end = _block(source, "@media (min-width: 769px)")
        path.write_text(source[:start] + source[end:], encoding="utf-8")

    def add_untagged_dialog(frontend: Path) -> None:
        path = frontend / "index.html"
        text = path.read_text(encoding="utf-8")
        text += '\n<dialog id="mutante"></dialog>\n'
        path.write_text(text, encoding="utf-8")

    cases: list[tuple[str, str, object]] = [
        (
            "remove opaque base",
            "G4",
            mutate_css(
                ".glass {", lambda source, _: source.replace("background: var(--bg-snow);", "", 1)
            ),
        ),
        ("filter outside supports", "G2", add_outside_support),
        (
            "missing reduced transparency",
            "G5",
            remove_media_term("prefers-reduced-transparency: reduce"),
        ),
        ("missing contrast preference", "G5", remove_media_term("prefers-contrast: more")),
        ("missing forced colors", "G5", remove_media_term("forced-colors: active")),
        ("preference block before supports", "G5", reorder_media),
        (
            "missing glass permission selector",
            "G3",
            mutate_css(
                ':root[data-glass="on"] .glass {',
                lambda source, _: source.replace(':root[data-glass="on"] ', "", 1),
            ),
        ),
        ("glass on card", "G3", add_card_glass),
        ("filter in app css", "G1", append("css/app.css", ".card { backdrop-filter: blur(2px); }")),
        (
            "filter in inline css",
            "G1",
            lambda frontend: _replace(
                frontend / "index.html",
                "</head>",
                "<style>.card { backdrop-filter: blur(2px); }</style>\n</head>",
            ),
        ),
        (
            "filter from JavaScript",
            "G1",
            append(
                "js/preferences.js", 'document.documentElement.style.backdropFilter = "blur(2px)";'
            ),
        ),
        (
            "glass on generated card",
            "G8",
            lambda frontend: _replace(
                frontend / "js" / "views.js", 'className: "card"', 'className: "card glass"'
            ),
        ),
        (
            "bar alpha below limit",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "rgba(242, 245, 247, 0.80)",
                "rgba(242, 245, 247, 0.70)",
            ),
        ),
        (
            "mobile blur over limit",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-blur: blur(14px)",
                "--glass-blur: blur(20px)",
            ),
        ),
        (
            "transition all",
            "G9",
            append("css/glass.css", ".glass { transition: all 140ms ease-out; }"),
        ),
        (
            "conic gradient",
            "G10",
            append("css/tokens.css", ":root { --bad: conic-gradient(red, blue); }"),
        ),
        (
            "svg gradient",
            "G10",
            create(
                "icons/mutante.svg", '<svg><linearGradient id="mutante"></linearGradient></svg>'
            ),
        ),
        ("warm color", "G11", append("css/print.css", ".card { color: #F3EEE4; }")),
        ("warm rgb color", "G11", append("css/print.css", ".card { color: rgb(243, 238, 228); }")),
        ("red in glass", "G12", append("css/glass.css", ".glass { color: #E86A54; }")),
        ("missing print reset", "G6", remove_print_reset),
        ("dialog without glass", "G8", add_untagged_dialog),
        # Laudo do QA no PR #182: brechas que passavam com saída 0.
        ("desktop blur block removed", "G7", remove_desktop_blur),
        (
            "desktop blur below 20px",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-blur: blur(20px)",
                "--glass-blur: blur(16px)",
            ),
        ),
        (
            "mobile blur below 14px",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-blur: blur(14px)",
                "--glass-blur: blur(10px)",
            ),
        ),
        (
            "bar alpha above the token",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-light: rgba(242, 245, 247, 0.80)",
                "--glass-light: rgba(242, 245, 247, 0.99)",
            ),
        ),
        (
            "dark bar alpha above the token",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-dark: rgba(7, 8, 10, 0.80)",
                "--glass-dark: rgba(7, 8, 10, 0.99)",
            ),
        ),
        (
            "sheet alpha above the token",
            "G7",
            lambda frontend: _replace(
                frontend / "css" / "tokens.css",
                "--glass-sheet: rgba(242, 245, 247, 0.92)",
                "--glass-sheet: rgba(242, 245, 247, 0.99)",
            ),
        ),
        (
            "negated forced colors",
            "G5",
            mutate_css(
                "@media",
                lambda source, _: source.replace(
                    "(forced-colors: active) {", "(not (forced-colors: active)) {", 1
                ),
            ),
        ),
        (
            "glass token outside supports",
            "G3",
            append("css/glass.css", ".card { background: var(--glass-light); }"),
        ),
        (
            "tab bar with single quotes and no glass",
            "G8",
            lambda frontend: _replace(
                frontend / "index.html", '<nav class="tab-bar glass-dark"', "<nav class='tab-bar'"
            ),
        ),
        (
            "tab bar with single quotes and glass",
            "PASS",
            lambda frontend: _replace(
                frontend / "index.html",
                '<nav class="tab-bar glass-dark"',
                "<nav class='tab-bar glass-dark'",
            ),
        ),
        (
            "capture tile shadow changed",
            "G13",
            lambda frontend: _replace(
                frontend / "css" / "app.css",
                "box-shadow: 0 0.3rem 1rem rgba(0, 0, 0, 0.24);",
                "box-shadow: 0 0 1px #2A2F34;",
            ),
        ),
        (
            "gradient only in a JavaScript comment",
            "PASS",
            append("js/viewport.js", "// Sem linear-gradient( aqui: o vidro é cor lisa."),
        ),
        # Review do PR #182 (ciclo 1): impressão que não vence o vidro e preferências desfeitas.
        (
            "print reset without important",
            "G6",
            _print_reset(lambda rule: rule.replace(" !important", "")),
        ),
        (
            "print background translucent",
            "G6",
            _print_reset(lambda rule: rule.replace("#FFFFFF", "var(--glass-light)")),
        ),
        (
            "print reset under media screen",
            "G6",
            _print_reset(lambda rule: rule.replace("@media print", "@media screen")),
        ),
        (
            "print reset winning by specificity",
            "PASS",
            _print_reset(
                lambda rule: rule.replace(" !important", "").replace(
                    ".glass, .glass-dark, .glass-sheet",
                    (
                        'html:root[data-glass="on"] .glass, '
                        'html:root[data-glass="on"] .glass-dark, '
                        'html:root[data-glass="on"] .glass-sheet'
                    ),
                )
            ),
        ),
        (
            "print reset with snow background",
            "PASS",
            _print_reset(lambda rule: rule.replace("#FFFFFF", "var(--bg-snow)")),
        ),
        # Re-review (ciclo 2): especificidade só conta entre seletores que casam com o elemento.
        (
            "print reset only for glass off",
            "G6",
            _print_reset(
                lambda rule: rule.replace(" !important", "").replace(
                    ".glass, .glass-dark, .glass-sheet",
                    (
                        ':root[data-glass="off"] body .glass, '
                        ':root[data-glass="off"] body .glass-dark, '
                        ':root[data-glass="off"] body .glass-sheet'
                    ),
                )
            ),
        ),
        (
            "important print reset only for glass off",
            "G6",
            _print_reset(
                lambda rule: rule.replace(
                    ".glass, .glass-dark, .glass-sheet",
                    (
                        ':root[data-glass="off"] .glass, '
                        ':root[data-glass="off"] .glass-dark, '
                        ':root[data-glass="off"] .glass-sheet'
                    ),
                )
            ),
        ),
        (
            "important print reset under another class",
            "G6",
            _print_reset(
                lambda rule: rule.replace(
                    ".glass, .glass-dark, .glass-sheet",
                    ".screen-only .glass, .screen-only .glass-dark, .screen-only .glass-sheet",
                )
            ),
        ),
        (
            "print reset for glass on inside body",
            "PASS",
            _print_reset(
                lambda rule: rule.replace(" !important", "").replace(
                    ".glass, .glass-dark, .glass-sheet",
                    (
                        ':root[data-glass="on"] body .glass, '
                        ':root[data-glass="on"] body .glass-dark, '
                        ':root[data-glass="on"] body .glass-sheet'
                    ),
                )
            ),
        ),
        (
            "glass background undone after preferences",
            "G5",
            append("css/glass.css", ':root[data-glass="on"] .glass { background: transparent; }'),
        ),
        (
            "preference reset inside nested media",
            "G5",
            lambda frontend: _replace(
                frontend / "css" / "glass.css",
                (
                    '  :root[data-glass="on"] .glass {\n'
                    "    background: var(--bg-snow);\n"
                    "    -webkit-backdrop-filter: none;\n"
                    "    backdrop-filter: none;\n"
                    "    box-shadow: none;\n"
                    "  }"
                ),
                (
                    "  @media (max-width: 1px) {\n"
                    '  :root[data-glass="on"] .glass {\n'
                    "    background: var(--bg-snow);\n"
                    "    -webkit-backdrop-filter: none;\n"
                    "    backdrop-filter: none;\n"
                    "    box-shadow: none;\n"
                    "  }\n"
                    "  }"
                ),
            ),
        ),
        (
            "filter in unquoted style attribute",
            "G1",
            lambda frontend: _replace(
                frontend / "index.html",
                "</body>",
                "<div style=backdrop-filter:blur(2px)></div>\n</body>",
            ),
        ),
        # Seletor composto na impressão (Nit da V1, PR #182).
        (
            "print compound translucent background",
            "G6",
            append(
                "css/print.css",
                "@media print { .glass.x { background: var(--glass-light) !important; } }",
            ),
        ),
        (
            "print compound shadow",
            "G6",
            append(
                "css/print.css",
                "@media print { .audio-player.glass { box-shadow: 0 0 4px #07080A !important; } }",
            ),
        ),
        (
            "print compound blur inside is",
            "G6",
            append(
                "css/print.css",
                "@media print { :is(.glass, .x) { backdrop-filter: blur(2px) !important; } }",
            ),
        ),
        (
            "print compound with attribute",
            "G6",
            append(
                "css/print.css",
                "@media print { .glass-sheet[open] { background: transparent !important; } }",
            ),
        ),
        (
            "print reset only in compound selectors",
            "G6",
            _print_reset(
                lambda rule: rule.replace(
                    ".glass, .glass-dark, .glass-sheet", ".glass.x, .glass-dark.x, .glass-sheet.x"
                )
            ),
        ),
        (
            "print compound with paper values",
            "PASS",
            append(
                "css/print.css",
                "@media print { .glass.x { background: #FFFFFF !important; "
                "-webkit-backdrop-filter: none !important; backdrop-filter: none !important; "
                "box-shadow: none !important; } }",
            ),
        ),
        (
            "print rule that excludes glass",
            "PASS",
            append(
                "css/print.css",
                "@media print { .notice:not(.glass) { background: var(--bg-ice) !important; } }",
            ),
        ),
    ]
    return cases


@pytest.mark.parametrize(
    "name, expected, mutation", _mutants(), ids=[case[0] for case in _mutants()]
)
def test_each_defect_fails_with_its_rule(
    tmp_path: Path, name: str, expected: str, mutation
) -> None:
    frontend = _copy_frontend(tmp_path)
    _wire(frontend)
    mutation(frontend)
    result = _run(frontend)
    output = result.stdout + result.stderr
    if expected == "PASS":
        assert result.returncode == 0, f"{name}: {output}"
    else:
        assert result.returncode != 0, f"{name} passou sem detectar o defeito"
        assert f"{expected}:" in output, f"{name}: esperado {expected}; saída: {output}"


def test_comment_is_not_a_false_positive(tmp_path: Path) -> None:
    frontend = _copy_frontend(tmp_path)
    _wire(frontend)
    glass = frontend / "css" / "glass.css"
    glass.write_text(
        glass.read_text(encoding="utf-8") + "\n/* backdrop-filter: blur(2px); */\n",
        encoding="utf-8",
    )
    result = _run(frontend)
    assert result.returncode == 0, result.stdout + result.stderr


def test_wave_vetoes_and_focus_rule_stay() -> None:
    app_css = (FRONTEND / "css" / "app.css").read_text(encoding="utf-8")
    assert "backdrop-filter:" not in app_css
    assert "linear-gradient(" not in app_css
    assert ":focus-visible" in app_css


def test_critique_tokens_and_twelve_colors() -> None:
    tokens = (FRONTEND / "css" / "tokens.css").read_text(encoding="utf-8")
    expected_colors = {
        "--bg-void": "#07080A",
        "--bg-ice": "#E4E8EB",
        "--bg-snow": "#F2F5F7",
        "--ink-dark": "#0F1113",
        "--ink-body": "#2A2F34",
        "--ink-muted-light": "#43494F",
        "--ink-on-dark": "#F2F5F7",
        "--ink-muted-dark": "#BFC6CC",
        "--border-light": "rgba(15, 17, 19, 0.16)",
        "--border-dark": "rgba(242, 245, 247, 0.18)",
        "--state-recording-light": "#9E2F1B",
        "--state-recording-dark": "#E86A54",
    }
    for token, value in expected_colors.items():
        assert re.search(rf"{re.escape(token)}\s*:\s*{re.escape(value)}\s*;", tokens)
    # Seção 2.3 da crítica: mesmos nomes e valores, em :root fora de bloco (plano V1).
    root_block = tokens[: tokens.index("@media (min-width: 769px)")]
    expected_tokens = {
        "--glass-light": "rgba(242, 245, 247, 0.80)",
        "--glass-dark": "rgba(7, 8, 10, 0.80)",
        "--glass-sheet": "rgba(242, 245, 247, 0.92)",
        "--glass-blur": "blur(14px) saturate(140%)",
        "--glass-edge-light": "rgba(15, 17, 19, 0.16)",
        "--glass-edge-dark": "rgba(242, 245, 247, 0.24)",
        "--glass-shine": "inset 0 1px 0 rgba(255, 255, 255, 0.55)",
        "--glass-shine-dark": "inset 0 1px 0 rgba(255, 255, 255, 0.16)",
        "--shadow-float": "0 8px 28px rgba(7, 8, 10, 0.18)",
        "--shadow-card": "0 1px 2px rgba(7, 8, 10, 0.05)",
        "--radius-field": "14px",
        "--radius-sheet": "32px",
        "--radius-pill": "999px",
        "--space-5": "1.25rem",
        "--space-12": "3rem",
        "--motion-fast": "140ms ease-out",
        "--motion-base": "240ms cubic-bezier(.2, .8, .2, 1)",
    }
    for token, value in expected_tokens.items():
        found = re.findall(rf"(?m)^\s*{re.escape(token)}\s*:\s*([^;]+);", tokens)
        assert found, f"{token} ausente"
        assert re.search(rf"(?m)^\s*{re.escape(token)}\s*:", root_block), f"{token} fora de :root"
        if token == "--glass-blur":
            continue
        assert found == [value], f"{token}: {found} em vez de {value}"
    # Desfoque: 14 px até 768 px e 20 px só em @media (min-width: 769px).
    desktop = re.findall(
        r"@media\s*\(min-width:\s*769px\)\s*\{\s*:root\s*\{([^}]*)\}\s*\}", tokens
    )
    assert len(desktop) == 1, "falta um @media (min-width: 769px) com o desfoque do desktop"
    assert re.findall(r"--glass-blur\s*:\s*([^;]+);", desktop[0]) == ["blur(20px) saturate(140%)"]
    assert re.findall(r"--glass-blur\s*:\s*([^;]+);", tokens) == [
        "blur(14px) saturate(140%)",
        "blur(20px) saturate(140%)",
    ]
    assert "--radius-control: 0.35rem;" in tokens
    assert "--radius-surface: 0.5rem;" in tokens


def test_new_files_stay_within_40_kb() -> None:
    paths = [
        FRONTEND / "css" / "glass.css",
        FRONTEND / "js" / "preferences.js",
        FRONTEND / "js" / "viewport.js",
    ]
    assert sum(path.stat().st_size for path in paths) <= 40 * 1024
