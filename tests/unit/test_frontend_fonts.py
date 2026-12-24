"""Fontes locais da marca, licenças e exceção da auditoria (RF-04; CA-36.1, CA-36.3)."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
FONTS = FRONTEND / "fonts"
TOKENS_CSS = FRONTEND / "css" / "tokens.css"
README = FONTS / "README.md"
HYGIENE_SCRIPT = ROOT / "scripts" / "verify-hygiene.ps1"

MAX_FONT_BYTES = 125_000
LATIN_RANGE = (
    "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, "
    "U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, "
    "U+FEFF, U+FFFD"
)

# plan.md §4.3 e spec-kit.yaml (fonts_contract).
FONT_FACES = {
    "Cinzel Decorative": {
        "file": "CinzelDecorative-Regular.ttf",
        "format": "truetype",
        "weight": "400",
        "style": "normal",
        "unicode-range": None,
        "bytes": 60_408,
        "magic": b"\x00\x01\x00\x00",
    },
    "Cormorant Garamond": {
        "file": "CormorantGaramond-MediumItalic-latin.woff2",
        "format": "woff2",
        "weight": "500",
        "style": "italic",
        "unicode-range": LATIN_RANGE,
        "bytes": 23_924,
        "magic": b"wOF2",
    },
    "Roboto Flex": {
        "file": "RobotoFlex-wght300-700-latin.woff2",
        "format": "woff2",
        "weight": "300 700",
        "style": "normal",
        "unicode-range": LATIN_RANGE,
        "bytes": 34_672,
        "magic": b"wOF2",
    },
}
FONT_STACKS = {
    "--f-logo": '"Cinzel Decorative", Georgia, serif',
    "--f-display": '"Cormorant Garamond", Georgia, serif',
    "--f-body": '"Roboto Flex", system-ui, sans-serif',
}
CINZEL_GIT_BLOB = "2308d3465b2363164b4a7ee58b1a107fa7a90ff2"
LICENSE_SHA256 = {
    "OFL-CinzelDecorative.txt": "1e5d6660366ddcfca4f2fc10e2acfba9fa4d97d40aec80d7dbfd41d730a420ae",
    "OFL-CormorantGaramond.txt": "60700d351cac4650c51f3f9db318d2a420f8b45052dba2715eb5fec41f0f6956",
    "OFL-RobotoFlex.txt": "9cbaed04b20c853f99840efe5dc96956f6f6120ed83a0ade35f9281a2b63e5d0",
}

CINZEL_LICENSE = "frontend/fonts/OFL-CinzelDecorative.txt"
EXCEPTION_SHA256 = "3b6ab71a091f26379cc13688cda85e6025b25504e2c0154ae892b0755dba6b7f"
# Mesmo padrão da regra "personal email address" de verify-hygiene.ps1.
EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.(?:com|net|org|io|br)\b", re.IGNORECASE)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_blob_sha1(data: bytes) -> str:
    # Mesmo cálculo de `git hash-object`: identifica o arquivo, não protege nada.
    return hashlib.sha1(b"blob %d\x00" % len(data) + data, usedforsecurity=False).hexdigest()


def _font_face_blocks(css: str) -> list[dict[str, str]]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    blocks = []
    for body in re.findall(r"@font-face\s*\{([^}]*)\}", css):
        declarations = {}
        for declaration in body.split(";"):
            if declaration.strip():
                name, _, value = declaration.partition(":")
                declarations[name.strip()] = " ".join(value.split())
        blocks.append(declarations)
    return blocks


def test_font_faces_are_local_and_within_budget() -> None:
    css = TOKENS_CSS.read_text(encoding="utf-8")
    blocks = _font_face_blocks(css)

    assert len(blocks) == 3
    assert css.index("@font-face") < css.index(":root")
    by_family = {block["font-family"].strip('"'): block for block in blocks}
    assert set(by_family) == set(FONT_FACES)

    for family, expected in FONT_FACES.items():
        block = by_family[family]
        assert block["src"] == f'url("/fonts/{expected["file"]}") format("{expected["format"]}")'
        assert block["font-display"] == "swap"
        assert block["font-weight"] == expected["weight"]
        assert block["font-style"] == expected["style"]
        assert block.get("unicode-range") == expected["unicode-range"]

    # As pilhas continuam iguais: a fonte de reserva vem logo depois da local.
    for variable, stack in FONT_STACKS.items():
        assert re.search(rf"{re.escape(variable)}:\s*{re.escape(stack)};", css)

    # Nenhuma URL externa nas folhas, na página nem nos scripts do app.
    assert re.findall(r"url\(\s*['\"]?([^'\")]+)", css) == [
        f"/fonts/{expected['file']}" for expected in FONT_FACES.values()
    ]
    for path in FRONTEND.rglob("*"):
        if path.suffix in {".css", ".html", ".js", ".webmanifest"}:
            text = path.read_text(encoding="utf-8")
            assert "fonts.googleapis" not in text, path
            assert "fonts.gstatic" not in text, path

    total = 0
    for expected in FONT_FACES.values():
        data = (FONTS / expected["file"]).read_bytes()
        assert data.startswith(expected["magic"]), expected["file"]
        assert len(data) == expected["bytes"], expected["file"]
        total += len(data)
    assert total <= MAX_FONT_BYTES

    # A Cinzel é o arquivo oficial inteiro (nome reservado): o blob é o do google/fonts.
    assert _git_blob_sha1((FONTS / "CinzelDecorative-Regular.ttf").read_bytes()) == CINZEL_GIT_BLOB


def _readme_rows() -> dict[str, tuple[str, int, str]]:
    rows = {}
    row = re.compile(
        r"^\| `([^`]+)` \| (https://\S+) \| (\d{4}-\d{2}-\d{2}) \| (\d+) \| `([0-9a-f]{64})` \|$"
    )
    for line in README.read_text(encoding="utf-8").splitlines():
        match = row.match(line)
        if match:
            name, url, _date, size, digest = match.groups()
            rows[name] = (url, int(size), digest)
    return rows


def test_licenses_and_hashes_match_readme() -> None:
    licenses = sorted(path.name for path in FONTS.glob("OFL-*.txt"))
    assert licenses == sorted(LICENSE_SHA256)
    for name, digest in LICENSE_SHA256.items():
        data = (FONTS / name).read_bytes()
        assert _sha256(data) == digest, name
        assert b"SIL OPEN FONT LICENSE Version 1.1" in data, name

    rows = _readme_rows()
    font_files = {expected["file"] for expected in FONT_FACES.values()}
    assert set(rows) == font_files | set(LICENSE_SHA256)
    for name, (url, size, digest) in rows.items():
        data = (FONTS / name).read_bytes()
        assert size == len(data), name
        assert digest == _sha256(data), name
        assert url.startswith(
            ("https://github.com/google/fonts/blob/", "https://fonts.gstatic.com/")
        )
    for name in LICENSE_SHA256:
        assert rows[name][0].endswith("/OFL.txt")

    readme = README.read_text(encoding="utf-8")
    assert "/ofl/cinzeldecorative/FONTLOG.txt" in readme
    assert EMAIL_PATTERN.search(readme) is None

    # Licenças guardadas byte a byte: sem conversão de fim de linha nem checagem de espaço.
    attributes = (FONTS / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert attributes == ["OFL-*.txt -text -whitespace"]


def _executable(*names: str) -> str:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    pytest.fail(f"{names[0]} é necessário para rodar verify-hygiene.ps1")


def _git(*args: str) -> None:
    git = _executable("git")
    subprocess.run([git, *args], check=True)  # noqa: S603 - git local, argumentos fixos em tmp


def _hygiene_repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    (repo / "frontend" / "fonts").mkdir(parents=True)
    _git("init", "-q", str(repo))
    shutil.copyfile(ROOT / ".gitignore", repo / ".gitignore")
    shutil.copyfile(FONTS / ".gitattributes", repo / "frontend" / "fonts" / ".gitattributes")
    shutil.copyfile(ROOT / CINZEL_LICENSE, repo / CINZEL_LICENSE)
    return repo


def _run_hygiene(repo: Path, outputs: list[str]) -> subprocess.CompletedProcess[str]:
    _git("-C", str(repo), "add", "-A")
    result = subprocess.run(  # noqa: S603 - script do proprio repositorio, argumentos fixos
        [
            _executable("powershell", "pwsh"),
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(HYGIENE_SCRIPT),
            "-Root",
            str(repo),
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    outputs.append(result.stdout + result.stderr)
    return result


def _license_address() -> str:
    text = (ROOT / CINZEL_LICENSE).read_text(encoding="utf-8")
    found = [m.group(0) for m in EMAIL_PATTERN.finditer(text)]
    assert [_sha256(value.encode("utf-8")) for value in found] == [EXCEPTION_SHA256]
    return found[0]


def _append(path: Path, text: str) -> None:
    with path.open("ab") as handle:
        handle.write(text.encode("utf-8"))


def test_hygiene_exception_is_exact(tmp_path: Path) -> None:
    address = _license_address()
    email_failure = "[FAIL] source has no personal email address - "
    outputs: list[str] = []

    repo = _hygiene_repo(tmp_path / "ok")
    result = _run_hygiene(repo, outputs)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "[PASS] Repository hygiene audit passed." in result.stdout

    # Caso proibido 1: um segundo e-mail (fictício) na própria licença.
    repo = _hygiene_repo(tmp_path / "second")
    _append(repo / CINZEL_LICENSE, "\n" + "@".join(("pessoa.ficticia", "exemplo.org")) + "\n")
    result = _run_hygiene(repo, outputs)
    assert result.returncode == 1
    assert email_failure + CINZEL_LICENSE in result.stdout

    # Caso proibido 2: o mesmo endereço em outro arquivo.
    repo = _hygiene_repo(tmp_path / "elsewhere")
    (repo / "docs").mkdir()
    (repo / "docs" / "contato.txt").write_text(address + "\n", encoding="utf-8")
    result = _run_hygiene(repo, outputs)
    assert result.returncode == 1
    assert email_failure + "docs/contato.txt" in result.stdout
    assert email_failure + CINZEL_LICENSE not in result.stdout

    # O hash é do texto exato: outra grafia do endereço não entra na exceção.
    repo = _hygiene_repo(tmp_path / "case")
    _append(repo / CINZEL_LICENSE, "\n" + address.upper() + "\n")
    result = _run_hygiene(repo, outputs)
    assert result.returncode == 1
    assert email_failure + CINZEL_LICENSE in result.stdout

    # As outras regras continuam valendo dentro da licença.
    repo = _hygiene_repo(tmp_path / "other-rule")
    _append(repo / CINZEL_LICENSE, "\n" + ".".join(("10", "0", "0", "1")) + "\n")
    result = _run_hygiene(repo, outputs)
    assert result.returncode == 1
    assert "[FAIL] source has no private IPv4 address - " + CINZEL_LICENSE in result.stdout

    # A saída da auditoria nunca repete o endereço.
    assert len(outputs) == 5
    assert all(address.lower() not in output.lower() for output in outputs)
