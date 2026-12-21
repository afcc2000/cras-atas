"""Encoder QR pure-Python e CLI de pareamento (RF-M03, MOB-SEC-02).

Vetores conhecidos (Reed-Solomon do exemplo "HELLO WORLD" 1-M, tabelas de formato/versao da
ISO 18004) + decodificacao completa da matriz gerada (formato, mascara, zigue-zague, blocos,
Reed-Solomon e modo byte). Tokens sao sinteticos e gerados no proprio teste.
"""

from __future__ import annotations

import math
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

from cras_atas import pairing
from cras_atas.auth import PairingTicketStore, create_pair_ticket
from cras_atas.pairing import (
    encode_qr_matrix,
    format_bits,
    main,
    pair_link,
    render_qr_svg_path,
    render_qr_unicode,
    rs_remainder,
    version_bits,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
QR_BLOCKS = {"\u2588", "\u2580", "\u2584", " "}

# --- Vetores conhecidos -------------------------------------------------------------------------


def test_reed_solomon_matches_known_vector() -> None:
    data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
    assert rs_remainder(data, 10) == [196, 35, 39, 119, 235, 215, 231, 226, 93, 23]


@pytest.mark.parametrize(
    ("ecc", "mask", "expected"),
    [
        ("L", 0, "111011111000100"),
        ("L", 4, "110011000101111"),
        ("M", 0, "101010000010010"),
        ("M", 7, "100101010100000"),
    ],
)
def test_format_bits_match_spec_table(ecc: str, mask: int, expected: str) -> None:
    assert format(format_bits(ecc, mask), "015b") == expected


def test_version_bits_match_spec_table() -> None:
    assert format(version_bits(7), "018b") == "000111110010010100"
    assert format(version_bits(10), "018b") == "001010010011010011"


# --- Decodificador de referencia (so para os testes) ------------------------------------------


def _read_format(modules: list[list[bool]]) -> int:
    bits = 0
    positions = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)]
    positions += [(14 - i, 8) for i in range(9, 15)]
    for i, (x, y) in enumerate(positions):
        bits |= int(modules[y][x]) << i
    return bits


def _read_format_copy(modules: list[list[bool]]) -> int:
    size = len(modules)
    bits = 0
    positions = [(size - 1 - i, 8) for i in range(8)]
    positions += [(8, size - 15 + i) for i in range(8, 15)]
    for i, (x, y) in enumerate(positions):
        bits |= int(modules[y][x]) << i
    return bits


def _decode(matrix: list[list[bool]], border: int) -> bytes:
    modules = [row[border : len(row) - border] for row in matrix[border : len(matrix) - border]]
    size = len(modules)
    version = (size - 17) // 4
    fmt = _read_format(modules)
    assert fmt == _read_format_copy(modules)
    candidates = {format_bits(e, m): (e, m) for e in ("L", "M") for m in range(8)}
    ecc, mask = candidates[fmt]

    builder = pairing._QrBuilder(version)
    builder.draw_function_patterns()
    function = builder.function
    bits: list[int] = []
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        upward = ((right + 1) & 2) == 0
        for vert in range(size):
            y = size - 1 - vert if upward else vert
            for x in (right, right - 1):
                if not function[y][x]:
                    bits.append(int(modules[y][x] ^ pairing._mask_applies(mask, x, y)))
        right -= 2
    raw = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits) // 8 * 8, 8)]

    ec_len, groups = pairing._EC_TABLE[version][ecc]
    sizes = [size_ for blocks, size_ in groups for _ in range(blocks)]
    blocks_data: list[list[int]] = [[] for _ in sizes]
    pos = 0
    for i in range(max(sizes)):
        for b, block_size in enumerate(sizes):
            if i < block_size:
                blocks_data[b].append(raw[pos])
                pos += 1
    blocks_ec: list[list[int]] = [[] for _ in sizes]
    for _ in range(ec_len):
        for b in range(len(sizes)):
            blocks_ec[b].append(raw[pos])
            pos += 1
    for data, ec in zip(blocks_data, blocks_ec, strict=True):
        assert rs_remainder(data, ec_len) == ec
    stream = "".join(format(byte, "08b") for block in blocks_data for byte in block)
    assert stream[:4] == "0100"
    count_bits = 8 if version <= 9 else 16
    length = int(stream[4 : 4 + count_bits], 2)
    start = 4 + count_bits
    return bytes(int(stream[start + 8 * i : start + 8 * i + 8], 2) for i in range(length))


def _assert_finder(modules: list[list[bool]], x0: int, y0: int) -> None:
    for dy in range(7):
        for dx in range(7):
            ring = max(abs(dx - 3), abs(dy - 3))
            assert modules[y0 + dy][x0 + dx] is (ring != 2), (x0, y0, dx, dy)


# --- Estrutura e round-trip ---------------------------------------------------------------------


@pytest.mark.parametrize("length", [1, 14, 20, 60, 110, 150, 200, 230, 271])
def test_qr_round_trip_and_structure(length: int) -> None:
    payload = bytes((i * 37 + 11) % 256 for i in range(length))
    border = 2
    matrix = encode_qr_matrix(payload, border=border)
    total = len(matrix)
    assert all(len(row) == total for row in matrix)
    size = total - 2 * border
    assert (size - 17) % 4 == 0
    assert 1 <= (size - 17) // 4 <= 10
    for i in range(border):
        assert not any(matrix[i]) and not any(matrix[-1 - i])
        assert not any(row[i] or row[-1 - i] for row in matrix)

    modules = [row[border:-border] for row in matrix[border:-border]]
    _assert_finder(modules, 0, 0)
    _assert_finder(modules, size - 7, 0)
    _assert_finder(modules, 0, size - 7)
    for i in range(8, size - 8):
        assert modules[6][i] is (i % 2 == 0)
        assert modules[i][6] is (i % 2 == 0)
    assert modules[size - 8][8] is True  # modulo escuro fixo
    assert _decode(matrix, border) == payload


def test_qr_prefers_ecc_m_and_falls_back_to_l() -> None:
    small = encode_qr_matrix(b"x" * 20, border=0)
    fmt = _read_format(small)
    assert fmt in {format_bits("M", m) for m in range(8)}
    big = encode_qr_matrix(b"x" * 271, border=0)
    assert _read_format(big) in {format_bits("L", m) for m in range(8)}
    assert len(big) == 57


def test_qr_rejects_payload_above_version_10() -> None:
    with pytest.raises(ValueError, match="versao 10"):
        encode_qr_matrix(b"x" * 272)
    with pytest.raises(ValueError, match="border"):
        encode_qr_matrix(b"x", border=-1)


def test_qr_pair_link_fits_and_decodes() -> None:
    token = secrets.token_hex(32)
    ticket = create_pair_ticket(token)
    link = pair_link("https://pc-da-sala.example:8443/", ticket)
    assert link == f"https://pc-da-sala.example:8443/#pair={ticket}"
    matrix = encode_qr_matrix(link)
    assert _decode(matrix, 2) == link.encode()
    assert len(matrix) - 4 <= 17 + 4 * 7  # link realista cabe em versao <= 7
    with pytest.raises(ValueError):
        pair_link("https://pc.example/app", ticket)


def test_qr_is_deterministic_for_same_input() -> None:
    assert encode_qr_matrix("abc") == encode_qr_matrix(b"abc")
    assert pairing._encode_raw(b"abc", mask=3)[3] == 3


# --- Renderizadores -------------------------------------------------------------------------------


def test_render_unicode_half_blocks_for_dark_terminal() -> None:
    data = "https://pc.example/#pair=teste"
    matrix = encode_qr_matrix(data, border=2)
    text = render_qr_unicode(data, border=2)
    lines = text.split("\n")
    assert len(lines) == math.ceil(len(matrix) / 2)
    assert all(len(line) == len(matrix) for line in lines)
    assert set(text) <= QR_BLOCKS | {"\n"}
    assert set(lines[0]) == {"\u2588"}  # quiet zone clara = bloco aceso
    for y, line in enumerate(lines):
        for x, char in enumerate(line):
            top = matrix[2 * y][x]
            bottom = matrix[2 * y + 1][x] if 2 * y + 1 < len(matrix) else False
            expected = {
                (False, False): "\u2588",
                (False, True): "\u2580",
                (True, False): "\u2584",
                (True, True): " ",
            }[(top, bottom)]
            assert char == expected


def test_render_svg_path_matches_matrix() -> None:
    data = "https://pc.example/#pair=teste"
    matrix = encode_qr_matrix(data, border=2)
    size, path = render_qr_svg_path(data, border=2)
    assert size == len(matrix)
    assert re.fullmatch(r"(M\d+ \d+h\d+v1h-\d+z)+", path)
    rebuilt = [[False] * size for _ in range(size)]
    for x, y, run, back in re.findall(r"M(\d+) (\d+)h(\d+)v1h-(\d+)z", path):
        assert run == back
        for dx in range(int(run)):
            rebuilt[int(y)][int(x) + dx] = True
    assert rebuilt == matrix


# --- CLI -----------------------------------------------------------------------------------------


def _isolate_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)  # sem `.env` local
    for key in list(os.environ):
        if key.startswith("CRAS_"):
            monkeypatch.delenv(key, raising=False)


def test_cli_prints_qr_and_link_without_token(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_env(monkeypatch, tmp_path)
    token = secrets.token_hex(32)
    monkeypatch.setenv("CRAS_ACCESS_TOKEN", token)

    assert main(["--url", "https://PC.example/"]) == 0
    captured = capsys.readouterr()
    assert token not in captured.out + captured.err
    assert "5 min, uso unico" in captured.out
    match = re.search(r"https://pc\.example/#pair=(v1\.\S+)", captured.out)
    assert match is not None
    assert "\u2588" in captured.out
    assert PairingTicketStore().consume(match.group(1), token) is True


@pytest.mark.parametrize(
    ("argv", "token_set", "message"),
    [
        (["--url", "https://pc.example"], False, "CRAS_ACCESS_TOKEN"),
        (["--url", "https://pc.example/app"], True, "Endereco invalido"),
        (["--url", "https://pc.example", "--ttl", "601"], True, "ttl_sec"),
    ],
)
def test_cli_fails_closed(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    token_set: bool,
    message: str,
) -> None:
    _isolate_env(monkeypatch, tmp_path)
    token = secrets.token_hex(32)
    if token_set:
        monkeypatch.setenv("CRAS_ACCESS_TOKEN", token)
    assert main(argv) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err
    assert token not in captured.err


def test_cli_never_accepts_token_as_argument(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _isolate_env(monkeypatch, tmp_path)
    token = secrets.token_hex(32)
    with pytest.raises(SystemExit) as exc:
        main(["--url", "https://pc.example", "--token", token])
    assert exc.value.code == 2
    assert token not in capsys.readouterr().out


def test_cli_runs_as_module(tmp_path: Path) -> None:
    token = secrets.token_hex(32)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CRAS_")}
    env["CRAS_ACCESS_TOKEN"] = token
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-m", "cras_atas.pairing", "--url", "https://pc.example"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=60,
        check=False,
    )
    out = result.stdout.decode("utf-8")
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert "#pair=v1." in out
    assert token not in out + result.stderr.decode("utf-8", "replace")
    assert str(REPO_ROOT) not in out
