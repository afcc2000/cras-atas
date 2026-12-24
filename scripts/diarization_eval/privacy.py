"""Trava de privacidade dos arquivos que podem ser publicados."""

from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass
from pathlib import Path

from scripts.diarization_eval import contracts

MAX_BYTES = 2 * 1024 * 1024
_IPV6_TOKEN = re.compile(r"(?<![\w:])[0-9a-f:]{2,39}(?![\w:])", re.I)


def _contains_ip(line: str) -> bool:
    if re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", line):
        return True
    for match in _IPV6_TOKEN.finditer(line):
        try:
            if ipaddress.ip_address(match.group()).version == 6:
                return True
        except ValueError:
            continue
    return False


@dataclass(frozen=True)
class LocalIdentity:
    hostnames: tuple[str, ...] = ()
    users: tuple[str, ...] = ()


@dataclass(frozen=True)
class Problem:
    kind: str
    line: int


class PrivacyError(contracts.UsageError):
    pass


def local_identity() -> LocalIdentity:
    import os

    hosts = {socket.gethostname(), os.environ.get("COMPUTERNAME", "")}
    users = {os.environ.get("USERNAME", ""), os.environ.get("USER", ""), Path.home().name}
    return LocalIdentity(
        hostnames=tuple(value.strip() for value in hosts if len(value.strip()) >= 3),
        users=tuple(value.strip() for value in users if len(value.strip()) >= 3),
    )


def find_problems(text: str, identity: LocalIdentity | None = None) -> list[Problem]:
    identity = identity or local_identity()
    problems: list[Problem] = []
    path_patterns = (
        re.compile(
            r"(?<![\w])(?:[A-Za-z]:[\\/]|\\\\[^\s\\]+\\|/home/|/Users/|~/|%LOCALAPPDATA%)", re.I
        ),
    )
    for number, line in enumerate(text.splitlines(), 1):
        kind = None
        if any(pattern.search(line) for pattern in path_patterns):
            kind = "caminho absoluto"
        elif _contains_ip(line):
            kind = "IP"
        elif "@" in line and re.search(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}", line, re.I):
            kind = "e-mail"
        elif any(
            name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", line, re.I)
            for name in identity.hostnames
        ):
            kind = "nome do PC"
        elif any(
            name and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", line, re.I)
            for name in identity.users
        ):
            kind = "usuário"
        if kind:
            problems.append(Problem(kind, number))
    return problems


def ensure_publishable(
    paths: list[Path] | tuple[Path, ...], *, identity: LocalIdentity | None = None
) -> None:
    failures: list[str] = []
    for path in paths:
        try:
            data = path.read_bytes()
        except OSError:
            failures.append(f"{path.name}: não foi possível ler o arquivo")
            continue
        if len(data) >= MAX_BYTES:
            failures.append(f"{path.name}: excede o limite de 2 MB")
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            failures.append(f"{path.name}: conteúdo não é UTF-8")
            continue
        for problem in find_problems(text, identity):
            failures.append(f"{path.name}: {problem.kind} na linha {problem.line}")
    if failures:
        raise PrivacyError("Arquivo recusado para publicação: " + "; ".join(failures))
