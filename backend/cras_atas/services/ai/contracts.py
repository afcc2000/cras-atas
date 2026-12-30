"""Contratos travados da ata com IA (plano 4.1 e 4.2, fatia K1).

As fatias seguintes usam estes tipos e nao os alteram. Os perfis dos provedores sao
constantes do codigo: nao vem do `.env` nem da API, e so a fatia M1 os muda.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal, Protocol

from cras_atas.schemas import AIAvailability, AIStatus

if TYPE_CHECKING:
    from cras_atas.config import Settings

AIProvider = Literal["claude", "chatgpt"]
AI_PROVIDERS: tuple[AIProvider, ...] = ("claude", "chatgpt")
AI_CONSENT_VERSION = "2026-12"
# Login pelo app sempre disponivel (D12). O do Claude depende de opcao (D13): `can_login`.
LOGIN_PROVIDERS: Final = ("chatgpt",)

NOT_EVALUATED = AIAvailability.NOT_EVALUATED
READY = AIAvailability.READY


@dataclass(frozen=True, slots=True)
class ProviderProfile:
    availability: AIAvailability
    min_version: tuple[int, int, int] | None  # None = nenhuma versao verificada
    below_version: tuple[int, int, int] | None  # limite exclusivo
    model: str | None  # None = padrao do CLI


PROVIDER_PROFILES: Mapping[AIProvider, ProviderProfile] = MappingProxyType(
    {
        "claude": ProviderProfile(NOT_EVALUATED, (2, 1, 259), (2, 2, 0), None),
        "chatgpt": ProviderProfile(NOT_EVALUATED, None, None, None),
    }
)


@dataclass(frozen=True, slots=True)
class ExperimentalProfile(ProviderProfile):
    exact_version: str


EXPERIMENTAL = AIAvailability.EXPERIMENTAL
EXPERIMENTAL_PROFILES: Mapping[AIProvider, ExperimentalProfile] = MappingProxyType({
    "claude": ExperimentalProfile(EXPERIMENTAL, None, None, None, "2.1.332"),
    "chatgpt": ExperimentalProfile(EXPERIMENTAL, None, None, None, "0.180.0"),
})
AI_EXPERIMENTAL_CONSENT_VERSION = "2026-12-exp"
EXPERIMENTAL_INSTRUCTION_PATH = (Path(__file__).parent / "instructions" / "ata.md").absolute()
EXPERIMENTAL_INSTRUCTION_SHA256 = "2191d56979cccf3bb594a1c961bdb349d54c220fa63819dec412e0748bac02bf"


def instruction_sha256(path: Path) -> str | None:
    try:
        content = path.read_bytes()
    except OSError:
        return None
    return hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest()


def resolve_profiles(
    settings: Settings, base: Mapping[AIProvider, ProviderProfile] = PROVIDER_PROFILES,
) -> Mapping[AIProvider, ProviderProfile]:
    if not settings.ai_experimental:
        return base
    if instruction_sha256(EXPERIMENTAL_INSTRUCTION_PATH) != EXPERIMENTAL_INSTRUCTION_SHA256:
        return base
    result = dict(base)
    models = {"claude": settings.ai_claude_model, "chatgpt": settings.ai_chatgpt_model}
    for provider, experimental in EXPERIMENTAL_PROFILES.items():
        profile = base.get(provider)
        if profile and profile.availability == NOT_EVALUATED and not models[provider].strip():
            result[provider] = experimental
    return MappingProxyType(result)


@dataclass(frozen=True, slots=True)
class MinutesPrompt:
    instruction_path: Path  # arquivo do pacote, nunca texto da reuniao
    data_json: str  # unico lugar com texto da reuniao; vai por stdin
    response_schema: dict[str, object]


class ConnectorError(Exception):
    """Carrega so o codigo. Levantar com `from None` para nao arrastar texto do CLI."""

    code: AIStatus

    def __init__(self, code: AIStatus) -> None:
        self.code = AIStatus(code)
        super().__init__(self.code.value)


class AiBusyError(Exception):
    """Vaga unica ocupada e `wait=False`."""


class AiCancelledError(Exception):
    """Reuniao excluida, job parado ou app fechando: nao gravar."""


class MinutesConnector(Protocol):
    provider: AIProvider

    def check(self) -> AIStatus: ...  # ate 10 s, sem modelo

    def complete(
        self,
        prompt: MinutesPrompt,
        *,
        deadline: float,  # time.monotonic()
        cancelled: Callable[[], bool],
    ) -> str: ...


# --- Localizacao do CLI oficial (plano 4.1) ------------------------------------------------

CLI_EXECUTABLES: Mapping[AIProvider, str] = MappingProxyType(
    {"claude": "claude.exe", "chatgpt": "codex.exe"}
)

# Locais oficiais de instalacao: (variavel de ambiente da base, partes do caminho).
_OFFICIAL_LOCATIONS: Mapping[AIProvider, tuple[str, tuple[str, ...]]] = MappingProxyType(
    {
        "claude": ("USERPROFILE", (".local", "bin", "claude.exe")),
        "chatgpt": ("LOCALAPPDATA", ("Programs", "OpenAI", "Codex", "bin", "codex.exe")),
    }
)


def _is_exe_file(path: Path) -> bool:
    try:
        return path.is_absolute() and path.suffix.lower() == ".exe" and path.is_file()
    except OSError:
        return False


def resolve_cli_path(
    provider: AIProvider,
    configured: str = "",
    *,
    environ: Mapping[str, str] | None = None,
) -> Path | None:
    """Caminho do `.exe` oficial ou `None` (o chamador traduz para `cli_missing`).

    - Preenchido: precisa ser absoluto, existente e `.exe`; nunca cai na busca.
    - Vazio: so entradas absolutas do `PATH` e depois o local oficial. Nunca o diretorio
      atual; `.cmd` e `.ps1` sao ignorados.
    """
    env = os.environ if environ is None else environ
    value = (configured or "").strip()
    if value:
        candidate = Path(value)
        return candidate if _is_exe_file(candidate) else None

    exe_name = CLI_EXECUTABLES[provider]
    for entry in env.get("PATH", "").split(os.pathsep):
        entry = entry.strip().strip('"')
        if not entry or not Path(entry).is_absolute():
            continue
        candidate = Path(entry) / exe_name
        if _is_exe_file(candidate):
            return candidate

    base_var, parts = _OFFICIAL_LOCATIONS[provider]
    base = env.get(base_var, "").strip()
    if base and Path(base).is_absolute():
        candidate = Path(base).joinpath(*parts)
        if _is_exe_file(candidate):
            return candidate
    return None
