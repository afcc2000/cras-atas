"""QR Code de pareamento sem dependencias (RF-M03, ADR-0007).

Encoder QR Model 2 em Python puro: modo byte, correcao L/M, versoes 1-10 (ate 271 bytes),
Reed-Solomon em GF(256) com polinomio 0x11D e escolha de mascara por penalidade (ISO 18004).
O QR carrega so `<base>/#pair=<ticket>`: o ticket e efemero (5 min, uso unico) e o token
permanente nunca entra na URL, no QR ou na saida do terminal (MOB-SEC-02).

CLI (no PC, com o servidor configurado):
    python -m cras_atas.pairing --url https://<endereco-do-pc> [--ttl 300]
O token e lido de `CRAS_ACCESS_TOKEN` no ambiente (nunca de argumentos de linha de comando).
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from cras_atas.auth import PAIR_TICKET_TTL_SEC, create_pair_ticket
from cras_atas.config import Settings, normalize_origin

Matrix = list[list[bool]]

QR_MAX_VERSION = 10
_FORMAT_ECC_BITS = {"L": 1, "M": 0}
# versao -> nivel -> (ec por bloco, [(blocos, codewords de dados por bloco), ...])
_EC_TABLE: dict[int, dict[str, tuple[int, tuple[tuple[int, int], ...]]]] = {
    1: {"L": (7, ((1, 19),)), "M": (10, ((1, 16),))},
    2: {"L": (10, ((1, 34),)), "M": (16, ((1, 28),))},
    3: {"L": (15, ((1, 55),)), "M": (26, ((1, 44),))},
    4: {"L": (20, ((1, 80),)), "M": (18, ((2, 32),))},
    5: {"L": (26, ((1, 108),)), "M": (24, ((2, 43),))},
    6: {"L": (18, ((2, 68),)), "M": (16, ((4, 27),))},
    7: {"L": (20, ((2, 78),)), "M": (18, ((4, 31),))},
    8: {"L": (24, ((2, 97),)), "M": (22, ((2, 38), (2, 39)))},
    9: {"L": (30, ((2, 116),)), "M": (22, ((3, 36), (2, 37)))},
    10: {"L": (18, ((2, 68), (2, 69))), "M": (26, ((4, 43), (1, 44)))},
}
_ALIGNMENT_POSITIONS: dict[int, tuple[int, ...]] = {
    1: (),
    2: (6, 18),
    3: (6, 22),
    4: (6, 26),
    5: (6, 30),
    6: (6, 34),
    7: (6, 22, 38),
    8: (6, 24, 42),
    9: (6, 26, 46),
    10: (6, 28, 50),
}
_PAD_BYTES = (0xEC, 0x11)
_PENALTY_N1, _PENALTY_N2, _PENALTY_N3, _PENALTY_N4 = 3, 3, 40, 10
_FINDER_LIKE = ("10111010000", "00001011101")

# Blocos Unicode (terminal escuro: o bloco aceso representa o modulo CLARO).
_FULL_BLOCK = "\u2588"
_UPPER_HALF = "\u2580"
_LOWER_HALF = "\u2584"


# --- Reed-Solomon / GF(256) --------------------------------------------------------------------


def _gf_mul(x: int, y: int) -> int:
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def rs_generator(degree: int) -> list[int]:
    """Coeficientes (sem o termo lider) do polinomio gerador de grau `degree`."""
    if not 1 <= degree <= 255:
        raise ValueError("Grau Reed-Solomon fora do intervalo.")
    result = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _gf_mul(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _gf_mul(root, 0x02)
    return result


def rs_remainder(data: Sequence[int], degree: int) -> list[int]:
    """Codewords de correcao (resto da divisao de `data * x^degree` pelo gerador)."""
    divisor = rs_generator(degree)
    result = [0] * degree
    for byte in data:
        factor = byte ^ result.pop(0)
        result.append(0)
        for i, coef in enumerate(divisor):
            result[i] ^= _gf_mul(coef, factor)
    return result


# --- Codificacao de dados -----------------------------------------------------------------------


def _data_capacity(version: int, ecc: str) -> int:
    return sum(blocks * size for blocks, size in _EC_TABLE[version][ecc][1])


def _count_bits(version: int) -> int:
    return 8 if version <= 9 else 16


def _choose_version(length: int) -> tuple[int, str]:
    for ecc in ("M", "L"):
        for version in range(1, QR_MAX_VERSION + 1):
            needed_bits = 4 + _count_bits(version) + 8 * length
            if needed_bits <= _data_capacity(version, ecc) * 8:
                return version, ecc
    raise ValueError(f"Dados longos demais para QR versao {QR_MAX_VERSION}.")


def _data_codewords(payload: bytes, version: int, ecc: str) -> list[int]:
    capacity_bits = _data_capacity(version, ecc) * 8
    bits: list[int] = []

    def append(value: int, length: int) -> None:
        bits.extend((value >> i) & 1 for i in reversed(range(length)))

    append(0b0100, 4)
    append(len(payload), _count_bits(version))
    for byte in payload:
        append(byte, 8)
    append(0, min(4, capacity_bits - len(bits)))
    append(0, -len(bits) % 8)
    codewords = [int("".join(map(str, bits[i : i + 8])), 2) for i in range(0, len(bits), 8)]
    pad_index = 0
    while len(codewords) < capacity_bits // 8:
        codewords.append(_PAD_BYTES[pad_index % 2])
        pad_index += 1
    return codewords


def _interleave(codewords: list[int], version: int, ecc: str) -> list[int]:
    ec_len, groups = _EC_TABLE[version][ecc]
    data_blocks: list[list[int]] = []
    offset = 0
    for blocks, size in groups:
        for _ in range(blocks):
            data_blocks.append(codewords[offset : offset + size])
            offset += size
    ec_blocks = [rs_remainder(block, ec_len) for block in data_blocks]
    result: list[int] = []
    for i in range(max(len(block) for block in data_blocks)):
        result.extend(block[i] for block in data_blocks if i < len(block))
    for i in range(ec_len):
        result.extend(block[i] for block in ec_blocks)
    return result


# --- Matriz ---------------------------------------------------------------------------------------


def format_bits(ecc: str, mask: int) -> int:
    """15 bits de formato (BCH(15,5), polinomio 0x537, mascara 0x5412)."""
    data = (_FORMAT_ECC_BITS[ecc] << 3) | mask
    rem = data
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((data << 10) | rem) ^ 0x5412


def version_bits(version: int) -> int:
    """18 bits de versao (BCH(18,6), polinomio 0x1F25); so para versao >= 7."""
    rem = version
    for _ in range(12):
        rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
    return (version << 12) | rem


def _mask_applies(mask: int, x: int, y: int) -> bool:
    if mask == 0:
        return (x + y) % 2 == 0
    if mask == 1:
        return y % 2 == 0
    if mask == 2:
        return x % 3 == 0
    if mask == 3:
        return (x + y) % 3 == 0
    if mask == 4:
        return (x // 3 + y // 2) % 2 == 0
    if mask == 5:
        return (x * y) % 2 + (x * y) % 3 == 0
    if mask == 6:
        return ((x * y) % 2 + (x * y) % 3) % 2 == 0
    return ((x + y) % 2 + (x * y) % 3) % 2 == 0


class _QrBuilder:
    def __init__(self, version: int) -> None:
        self.version = version
        self.size = version * 4 + 17
        self.modules: Matrix = [[False] * self.size for _ in range(self.size)]
        self.function: Matrix = [[False] * self.size for _ in range(self.size)]

    def set_function(self, x: int, y: int, dark: bool) -> None:
        self.modules[y][x] = dark
        self.function[y][x] = True

    def draw_function_patterns(self) -> None:
        size = self.size
        for i in range(size):
            self.set_function(6, i, i % 2 == 0)
            self.set_function(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < size and 0 <= y < size:
                        self.set_function(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        positions = _ALIGNMENT_POSITIONS[self.version]
        last = len(positions) - 1
        for i, cx in enumerate(positions):
            for j, cy in enumerate(positions):
                if (i, j) in {(0, 0), (0, last), (last, 0)}:
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.set_function(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)
        self.draw_format(0, "M")  # reserva as areas; reescrito com a mascara escolhida
        if self.version >= 7:
            bits = version_bits(self.version)
            for i in range(18):
                dark = (bits >> i) & 1 == 1
                a, b = size - 11 + i % 3, i // 3
                self.set_function(a, b, dark)
                self.set_function(b, a, dark)

    def draw_format(self, mask: int, ecc: str) -> None:
        bits = format_bits(ecc, mask)
        size = self.size

        def bit(i: int) -> bool:
            return (bits >> i) & 1 == 1

        for i in range(6):
            self.set_function(8, i, bit(i))
        self.set_function(8, 7, bit(6))
        self.set_function(8, 8, bit(7))
        self.set_function(7, 8, bit(8))
        for i in range(9, 15):
            self.set_function(14 - i, 8, bit(i))
        for i in range(8):
            self.set_function(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.set_function(8, size - 15 + i, bit(i))
        self.set_function(8, size - 8, True)  # modulo escuro fixo

    def place_codewords(self, codewords: Sequence[int]) -> None:
        size = self.size
        total_bits = len(codewords) * 8
        index = 0
        right = size - 1
        while right >= 1:
            if right == 6:
                right = 5
            upward = ((right + 1) & 2) == 0
            for vert in range(size):
                y = size - 1 - vert if upward else vert
                for j in range(2):
                    x = right - j
                    if not self.function[y][x] and index < total_bits:
                        self.modules[y][x] = (codewords[index >> 3] >> (7 - (index & 7))) & 1 == 1
                        index += 1
            right -= 2

    def apply_mask(self, mask: int) -> None:
        for y in range(self.size):
            for x in range(self.size):
                if not self.function[y][x] and _mask_applies(mask, x, y):
                    self.modules[y][x] = not self.modules[y][x]


def _penalty(modules: Matrix) -> int:
    size = len(modules)
    score = 0
    lines = [*modules, *([modules[y][x] for y in range(size)] for x in range(size))]
    for line in lines:
        run_color, run_len = line[0], 1
        for value in line[1:]:
            if value == run_color:
                run_len += 1
            else:
                if run_len >= 5:
                    score += _PENALTY_N1 + run_len - 5
                run_color, run_len = value, 1
        if run_len >= 5:
            score += _PENALTY_N1 + run_len - 5
        text = "".join("1" if value else "0" for value in line)
        for pattern in _FINDER_LIKE:
            start = text.find(pattern)
            while start != -1:
                score += _PENALTY_N3
                start = text.find(pattern, start + 1)
    for y in range(size - 1):
        for x in range(size - 1):
            color = modules[y][x]
            if color == modules[y][x + 1] == modules[y + 1][x] == modules[y + 1][x + 1]:
                score += _PENALTY_N2
    dark = sum(sum(row) for row in modules)
    total = size * size
    score += _PENALTY_N4 * (abs(dark * 100 - total * 50) // (total * 5))
    return score


def _encode_raw(payload: bytes, *, mask: int | None = None) -> tuple[Matrix, int, str, int]:
    """Matriz sem quiet zone + (versao, nivel, mascara). `mask` fixa a mascara (testes)."""
    version, ecc = _choose_version(len(payload))
    codewords = _interleave(_data_codewords(payload, version, ecc), version, ecc)
    masks = range(8) if mask is None else (mask,)
    best: tuple[int, Matrix, int] | None = None
    for candidate in masks:
        builder = _QrBuilder(version)
        builder.draw_function_patterns()
        builder.place_codewords(codewords)
        builder.apply_mask(candidate)
        builder.draw_format(candidate, ecc)
        score = _penalty(builder.modules)
        if best is None or score < best[0]:
            best = (score, builder.modules, candidate)
    assert best is not None  # noqa: S101 - masks nunca e vazio
    return best[1], version, ecc, best[2]


def _as_bytes(data: str | bytes) -> bytes:
    return data.encode("utf-8") if isinstance(data, str) else bytes(data)


def encode_qr_matrix(data: str | bytes, *, border: int = 2) -> Matrix:
    """Matriz QR (`True` = modulo escuro) com `border` modulos claros de quiet zone."""
    if border < 0:
        raise ValueError("border deve ser >= 0.")
    modules, *_ = _encode_raw(_as_bytes(data))
    size = len(modules) + 2 * border
    matrix: Matrix = [[False] * size for _ in range(size)]
    for y, row in enumerate(modules):
        for x, dark in enumerate(row):
            matrix[y + border][x + border] = dark
    return matrix


def render_qr_unicode(data: str | bytes, *, border: int = 2) -> str:
    """QR em meio-blocos Unicode para terminal escuro (bloco aceso = modulo claro)."""
    matrix = encode_qr_matrix(data, border=border)
    lines: list[str] = []
    for y in range(0, len(matrix), 2):
        top = matrix[y]
        bottom = matrix[y + 1] if y + 1 < len(matrix) else [False] * len(top)
        chars = []
        for upper_dark, lower_dark in zip(top, bottom, strict=True):
            if not upper_dark and not lower_dark:
                chars.append(_FULL_BLOCK)
            elif not upper_dark:
                chars.append(_UPPER_HALF)
            elif not lower_dark:
                chars.append(_LOWER_HALF)
            else:
                chars.append(" ")
        lines.append("".join(chars))
    return "\n".join(lines)


def render_qr_svg_path(data: str | bytes, *, border: int = 2) -> tuple[int, str]:
    """`(tamanho, d)` de um `<path>` SVG com os modulos escuros (viewBox `0 0 tamanho tamanho`)."""
    matrix = encode_qr_matrix(data, border=border)
    parts: list[str] = []
    for y, row in enumerate(matrix):
        x = 0
        while x < len(row):
            if not row[x]:
                x += 1
                continue
            start = x
            while x < len(row) and row[x]:
                x += 1
            run = x - start
            parts.append(f"M{start} {y}h{run}v1h-{run}z")
    return len(matrix), "".join(parts)


def pair_link(base_url: str, ticket: str) -> str:
    """Link de pareamento; o ticket vai no fragmento (`#`), que nunca e enviado ao servidor."""
    return f"{normalize_origin(base_url)}/#pair={ticket}"


# --- CLI ------------------------------------------------------------------------------------------


def _access_token_from_environment() -> str:
    token = os.environ.get("CRAS_ACCESS_TOKEN", "").strip()
    if token:
        return token
    try:
        return Settings().access_token.strip()  # `.env` local, lido pela propria app
    except Exception:  # configuracao invalida = sem token (nunca ecoa o erro)
        return ""


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m cras_atas.pairing",
        description="Mostra um QR Code de uso unico para parear um celular (valido por 5 min).",
    )
    parser.add_argument("--url", required=True, help="Endereco base, ex.: https://pc.example")
    parser.add_argument("--ttl", type=int, default=PAIR_TICKET_TTL_SEC, help="Validade em segundos")
    args = parser.parse_args(argv)

    try:
        base_url = normalize_origin(args.url)
    except ValueError:
        print("Endereco invalido: use http(s)://host[:porta], sem caminho.", file=sys.stderr)
        return 2
    token = _access_token_from_environment()
    if not token:
        print("CRAS_ACCESS_TOKEN nao configurado: pareamento desativado.", file=sys.stderr)
        return 2
    try:
        ticket = create_pair_ticket(token, ttl_sec=args.ttl)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    link = pair_link(base_url, ticket)
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8")
    minutes = max(1, round(args.ttl / 60))
    print(render_qr_unicode(link))
    print()
    print("Aponte a camera do celular para o QR Code acima.")
    print(f"Valido por {minutes} min, uso unico. Link: {link}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
