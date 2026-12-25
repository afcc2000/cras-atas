"""Trava de publicação (plano 4.10 e 10; CA-DIAR-05): S1.

Todos os dados aqui são fictícios: nome de PC, usuário, IP de documentação e e-mail de
domínio reservado.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from scripts.diarization_eval import contracts, privacy

IDENTITY = privacy.LocalIdentity(hostnames=("PC-FICTICIO",), users=("fulana",))

CLEAN_DOCUMENT = {
    "schema": 1,
    "inputs": {"assets.json": "ab" * 32},
    "assets": [
        {
            "id": "A-embedding",
            "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/x/y.onnx",
            "license": "CC-BY-4.0",
        }
    ],
    "versions": {"sherpa_onnx": "2.0.4", "windows": "10.0.26300"},
    "started_at_utc": "2026-12-24T10:15:30Z",
    "note": "reunião fictícia; rótulos V01 a V08; fulanas e ciclanos não contam",
}


def write(folder: Path, name: str, content: object) -> Path:
    path = folder / name
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("caminho absoluto", "C:\\Users\\alguem\\cache\\wav\\med-2a.wav"),
        ("caminho absoluto", "D:/estudo/runs/E5"),
        ("caminho absoluto", "\\\\servidor\\pasta\\x.json"),
        ("caminho absoluto", "/home/alguem/cache"),
        ("caminho absoluto", "/Users/alguem/cache"),
        ("caminho absoluto", "~/cache/x"),
        ("caminho absoluto", "%LOCALAPPDATA%\\cras-atas"),
        ("nome do PC", "rodou no pc-ficticio ontem"),
        ("usuário", "pasta da Fulana"),
        ("IP", "servidor 203.0.113.7 respondeu"),
        ("IP", "fe80::1ff:fe23:4567:890a"),
        ("e-mail", "contato: pessoa@example.invalid"),
    ],
)
def test_publish_refuses_local_data(tmp_path: Path, kind: str, value: str) -> None:
    document = {**CLEAN_DOCUMENT, "note": value}
    path = write(tmp_path, "resultado.json", document)

    problems = privacy.find_problems(path.read_text(encoding="utf-8"), IDENTITY)
    assert kind in {problem.kind for problem in problems}

    with pytest.raises(privacy.PrivacyError) as refused:
        privacy.ensure_publishable([path], identity=IDENTITY)
    assert refused.value.exit_code == contracts.ExitCode.USAGE
    message = str(refused.value)
    assert "resultado.json" in message
    assert kind in message
    # A mensagem diz o tipo e a linha, sem repetir o dado local.
    assert value not in message


def test_clean_results_pass(tmp_path: Path) -> None:
    paths = [
        write(tmp_path, "manifesto.json", CLEAN_DOCUMENT),
        write(tmp_path, "relatorio.md", "# Relatório\n\nDER macro 12,3%; RTF 0,21; 2026-12-24.\n"),
        write(tmp_path, "med-2a.rttm", "SPEAKER med-2a 1 0.000 1.500 <NA> <NA> V01 <NA> <NA>\n"),
    ]
    assert all(not privacy.find_problems(p.read_text(encoding="utf-8"), IDENTITY) for p in paths)
    privacy.ensure_publishable(paths, identity=IDENTITY)


def test_clock_times_are_not_ipv6_addresses() -> None:
    assert privacy.find_problems("A reunião começou às 10:00 e terminou às 10:30.", IDENTITY) == []
    assert privacy.find_problems("O segundo horário foi 10:00:00.", IDENTITY) == []
    assert privacy.find_problems("Etiqueta de rede 00:1a:2b:3c:4d:5e.", IDENTITY) == []


def test_ipv6_loopback_is_refused() -> None:
    for text in ("endereço ::1", "endereço fe80::"):
        assert "IP" in {problem.kind for problem in privacy.find_problems(text, IDENTITY)}


def test_files_must_stay_below_2_mb(tmp_path: Path) -> None:
    assert privacy.MAX_BYTES == 2 * 1024 * 1024
    small = write(tmp_path, "pequeno.json", "x" * (privacy.MAX_BYTES - 1))
    privacy.ensure_publishable([small], identity=IDENTITY)
    large = write(tmp_path, "grande.json", "x" * privacy.MAX_BYTES)
    with pytest.raises(privacy.PrivacyError, match="2 MB"):
        privacy.ensure_publishable([large], identity=IDENTITY)


def test_binary_or_non_utf8_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "bin.json"
    path.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(privacy.PrivacyError, match="UTF-8"):
        privacy.ensure_publishable([path], identity=IDENTITY)


def test_local_identity_comes_from_this_pc(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMPUTERNAME", "PC-FICTICIO")
    monkeypatch.setenv("USERNAME", "fulana")
    monkeypatch.setattr(privacy.socket, "gethostname", lambda: "pc-ficticio.local")
    identity = privacy.local_identity()
    assert "pc-ficticio" in {name.lower() for name in identity.hostnames}
    assert "fulana" in identity.users
    # A pasta do usuário (falsa, no conftest) também conta.
    assert "pessoa-ficticia" in identity.users
    # Nomes curtos ou genéricos não viram regra (falso positivo demais).
    assert all(len(name) >= 3 for name in (*identity.hostnames, *identity.users))
    assert "localhost" not in identity.hostnames
