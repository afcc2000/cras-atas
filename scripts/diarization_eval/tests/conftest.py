"""Fixtures dos testes do estudo de diarização.

Todo teste roda sem rede e com pastas falsas: a pasta de trabalho do estudo, a pasta do
usuário e o cache de modelos do app apontam para `tmp_path`. Nenhum teste lê ou apaga
pasta real.
"""

from __future__ import annotations

import socket
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

CACHE_ENV = "DIAR_EVAL_CACHE"


class NetworkBlockedError(RuntimeError):
    """Algum teste tentou usar a rede."""


def _blocked(*_args: object, **_kwargs: object) -> None:
    raise NetworkBlockedError("rede bloqueada nos testes do estudo")


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)


@pytest.fixture
def fake_home(tmp_path: Path) -> Path:
    path = tmp_path / "pessoa-ficticia"
    path.mkdir()
    return path


@pytest.fixture
def fake_local_app_data(tmp_path: Path) -> Path:
    path = tmp_path / "localappdata"
    path.mkdir()
    return path


@pytest.fixture
def app_models(fake_local_app_data: Path, fake_home: Path) -> Path:
    """Cache de modelos do app, falso, no mesmo lugar que `shared_models_root()` calcula."""
    if sys.platform == "win32":
        return fake_local_app_data / "cras-atas" / "models"
    return fake_home / ".cache" / "cras-atas" / "models"


@pytest.fixture
def study_cache(tmp_path: Path) -> Path:
    """Pasta de trabalho do estudo, ainda não criada."""
    return tmp_path / "diar-cache"


@pytest.fixture(autouse=True)
def _isolated_folders(
    monkeypatch: pytest.MonkeyPatch,
    fake_home: Path,
    fake_local_app_data: Path,
    study_cache: Path,
) -> Iterator[None]:
    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("LOCALAPPDATA", str(fake_local_app_data))
    monkeypatch.setenv(CACHE_ENV, str(study_cache))
    yield
