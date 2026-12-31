"""Conector dos CLIs oficiais: Claude Code e Codex CLI (D2, plano 4.4, fatia A1).

Unico modulo que conhece o CLI e o estado do login (ADR-0012). Devolve so o texto da
resposta ou `ConnectorError(codigo)`; nunca loga nem repassa prompt, resposta ou `stderr`.
Nao executa `login` nem `logout` e nao le arquivo de credencial. O login pelo app e o
`app-server` de `open_app_server`, conduzido por `codex_login` (D12).
"""

from __future__ import annotations

import json
import ntpath
import os
import re
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING

from cras_atas.schemas import AIStatus
from cras_atas.services.ai import process as _process
from cras_atas.services.ai.contracts import (
    CLAUDE_ALIASES,
    EXPERIMENTAL_INSTRUCTION_SHA256,
    MODEL_NAME,
    PROVIDER_PROFILES,
    AiCancelledError,
    AIProvider,
    ConnectorError,
    ExperimentalProfile,
    MinutesPrompt,
    ProviderProfile,
    instruction_sha256,
    resolve_cli_path,
)

if TYPE_CHECKING:
    from cras_atas.config import Settings

CHECK_SECONDS = 10.0

ENV_ALLOW_LIST: tuple[str, ...] = (
    "SYSTEMROOT",
    "WINDIR",
    "SYSTEMDRIVE",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "USERNAME",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "PATH",
)

FIXED_ENV: Mapping[AIProvider, Mapping[str, str]] = MappingProxyType(
    {
        "claude": MappingProxyType(
            {
                "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
                "CLAUDE_CODE_MAX_RETRIES": "0",
                "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            }
        ),
        "chatgpt": MappingProxyType({}),
    }
)

VERSION_ARGS: tuple[str, ...] = ("--version",)
STATUS_ARGS: Mapping[AIProvider, tuple[str, ...]] = MappingProxyType(
    {"claude": ("auth", "status"), "chatgpt": ("login", "status")}
)
FORBIDDEN_ARGS = frozenset(
    {"--bare", "--dangerously-skip-permissions", "--mcp-config", "--add-dir"}
)
APP_SERVER_ARGS: tuple[str, ...] = (
    "app-server",
    "-c",
    "features.hooks=false",
    "-c",
    "features.apps=false",
    "-c",
    "mcp_servers={}",
)
AUTH_LOGIN_ARGS: tuple[str, ...] = ("auth", "login", "--claudeai")
CODEX_SCHEMA_FILE = "schema.json"
CLAUDE_AUTH_METHOD = "claude.ai"
CODEX_CHATGPT_STATUS = "logged in using chatgpt"

# Vigia do Codex (regra 6): so inicio, raciocinio, mensagem final e fim passam.
_CODEX_PASS_EVENTS = frozenset({"thread.started", "turn.started", "turn.completed"})
_CODEX_ITEM_EVENTS = frozenset({"item.started", "item.updated", "item.completed"})
_CODEX_ALLOWED_ITEMS = frozenset({"reasoning", "agent_message"})

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")

# Mensagens dos CLIs -> codigo. Regex em minusculas, com limite de palavra: trecho solto
# (`expired`, `refus`, `429` dentro de um horario) nao decide. A primeira linha que casar
# vence; o texto e descartado logo depois. Sem certeza: `unavailable`. Mensagens reais: M1.
MESSAGE_TABLE: tuple[tuple[AIStatus, tuple[str, ...]], ...] = (
    (
        AIStatus.SESSION_EXPIRED,
        (
            r"\b(?:token|session) (?:has |is )?expired\b",
            r"\bexpired (?:oauth |access |refresh )?(?:token|session)\b",
            r"\brefresh token (?:was |has been )?(?:already used|revoked)\b",
            r"\bsign in again\b",
            r"\blog ?in again\b",
            r"\blog out and sign in\b",
            r"\bre-?authenticate\b",
        ),
    ),
    (
        AIStatus.NOT_LOGGED_IN,
        (
            r"\bnot logged in\b",
            r"\brun /login\b",
            r"\bplease log ?in\b",
            r"\bnot authenticated\b",
            r"\bunauthorized\b",
            r"\binvalid api key\b",
        ),
    ),
    (
        AIStatus.USAGE_LIMIT,
        (
            r"\busage limit\b",
            r"\brate[-_ ]limit",
            r"\blimit reached\b",
            r"\btoo many requests\b",
            r"\b429\b(?![.:]\d)",
            r"quota",
            r"\bcredit balance\b",
        ),
    ),
    (
        AIStatus.NETWORK,
        (
            r"\bconnection (?:error|refused|reset)\b",
            r"\brefused to connect\b",
            r"\bactively refused\b",
            r"\bnetwork (?:error|is unreachable|unreachable)\b",
            r"\be(?:notfound|connrefused|connreset|timedout)\b",
            r"\bgetaddrinfo\b",
            r"\berror sending request\b",
            r"\bcould not resolve\b",
            r"\bdns\b",
            r"\boffline\b",
        ),
    ),
    (
        AIStatus.REFUSED,
        (
            r"\brefused to (?:answer|respond|help|comply)\b",
            r"\brequest (?:was )?refused\b",
            r"\bcontent policy\b",
            r"\busage policy\b",
            r"\bpolicy violation\b",
            r"\bsafety system\b",
        ),
    ),
    (
        AIStatus.UNAVAILABLE,
        (
            r"\boverloaded",
            r"\b(?:502|503|529)\b(?![.:]\d)",
            r"\bservice unavailable\b",
            r"\binternal server error\b",
            r"\bbad gateway\b",
        ),
    ),
)

_MESSAGE_PATTERNS: tuple[tuple[AIStatus, re.Pattern[str]], ...] = tuple(
    (code, re.compile("|".join(f"(?:{pattern})" for pattern in patterns)))
    for code, patterns in MESSAGE_TABLE
)


def classify_message(text: str) -> AIStatus:
    """Codigo de uma mensagem de erro do CLI. Nunca devolve o texto."""
    lowered = text.lower()
    for code, pattern in _MESSAGE_PATTERNS:
        if pattern.search(lowered):
            return code
    return AIStatus.UNAVAILABLE


def parse_version(text: str) -> tuple[int, int, int] | None:
    match = _VERSION_RE.search(text)
    if match is None:
        return None
    major, minor, patch = (int(part) for part in match.groups())
    return (major, minor, patch)


def version_is_verified(
    version: tuple[int, int, int], profile: ProviderProfile, *, allow_untested: bool
) -> bool:
    if allow_untested:
        return True
    if profile.min_version is None or version < profile.min_version:
        return False
    return profile.below_version is None or version < profile.below_version


def child_env(provider: AIProvider, environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """Ambiente do filho: so a lista permitida, `PATH` reduzido e as fixas de D2."""
    source = os.environ if environ is None else environ
    upper = {key.upper(): value for key, value in source.items()}
    env: dict[str, str] = {}
    for name in ENV_ALLOW_LIST:
        value = upper.get(name, "")
        if name != "PATH" and value:
            env[name] = value
    system_root = upper.get("SYSTEMROOT") or upper.get("WINDIR")
    if system_root:
        env["PATH"] = ";".join((ntpath.join(system_root, "System32"), system_root))
    env.update(FIXED_ENV[provider])
    return env


def claude_call_args(*, schema_json: str, instruction_path: Path, model: str | None) -> list[str]:
    args = [
        "-p",
        "--output-format",
        "json",
        "--json-schema",
        schema_json,
        "--tools",
        "",
        "--disallowedTools",
        "mcp__*",
        "--strict-mcp-config",
        "--restricted",
        "--safe-mode",
        "--disable-slash-commands",
        "--system-prompt-file",
        str(instruction_path),
        "--permission-prompts",
        "none",
        "--no-session-persistence",
    ]
    if model:
        args += ["--model", model]
    return args


def toml_string(value: str) -> str:
    """Texto TOML basico entre aspas (o escape do JSON em ASCII e TOML valido)."""
    return json.dumps(value, ensure_ascii=True)


def codex_call_args(*, schema_path: Path, instruction_path: Path, model: str | None) -> list[str]:
    args = [
        "exec",
        "--json",
        "--output-schema",
        str(schema_path),
        "--ephemeral",
        "--ignore-user-config",
        "--ignore-rules",
        "--skip-git-repo-check",
        "--sandbox",
        "read-only",
        "-c",
        "features.shell_tool=false",
        "-c",
        "features.view_image=false",
        "-c",
        "features.multi_agent=false",
        "-c",
        "features.apps=false",
        "-c",
        "features.hooks=false",
        "-c",
        'web_search="disabled"',
        "-c",
        "include_environment_context=false",
        "-c",
        "project_doc_max_bytes=0",
        "-c",
        'history.persistence="none"',
        "-c",
        "analytics.enabled=false",
        "-c",
        "model_instructions_file=" + toml_string(str(instruction_path)),
    ]
    if model:
        args += ["--model", model]
    args.append("-")
    return args


def _is_windows() -> bool:
    return sys.platform == "win32"


def _text(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


class _CodexWatcher:
    """Le os eventos JSONL do `codex exec --json` enquanto o processo roda."""

    def __init__(self) -> None:
        self.final_text: str | None = None
        self.errors: list[str] = []

    def __call__(self, line: bytes) -> None:
        stripped = line.strip()
        if not stripped:
            return
        try:
            event = json.loads(stripped)
        except ValueError:
            event = None
        if not isinstance(event, dict):
            raise ConnectorError(AIStatus.INVALID_OUTPUT)
        kind = event.get("type")
        if kind in _CODEX_PASS_EVENTS:
            return
        if kind in _CODEX_ITEM_EVENTS:
            item = event.get("item")
            item_type = item.get("type") if isinstance(item, dict) else None
            if item_type not in _CODEX_ALLOWED_ITEMS:
                raise ConnectorError(AIStatus.REFUSED)  # ferramenta, conhecida ou nao
            if kind == "item.completed" and item_type == "agent_message":
                text = item.get("text") if isinstance(item, dict) else None
                if isinstance(text, str):
                    self.final_text = text
            return
        if kind == "turn.failed":
            error = event.get("error")
            message = error.get("message") if isinstance(error, dict) else None
            self.errors.append(message if isinstance(message, str) else "")
            return
        if kind == "error":
            message = event.get("message")
            self.errors.append(message if isinstance(message, str) else "")
            return
        raise ConnectorError(AIStatus.REFUSED)  # evento desconhecido


# Textos do CLI `2.1.332` para modelo que a conta nao atende.
MODEL_NOT_IN_PLAN_TEXT = "is not available with the Claude Pro plan"
MODEL_ISSUE_TEXT = "There's an issue with the selected model ("


class CliConnector:
    """`MinutesConnector` sobre o CLI oficial de um provedor.

    `command_prefix` substitui o executavel e so os testes o passam (CLI falso).
    `allow_untested_version=True` so no script da E1.
    """

    def __init__(
        self,
        provider: AIProvider,
        *,
        cli_path: str = "",
        model: str | None = None,
        profile: ProviderProfile | None = None,
        allow_untested_version: bool = False,
        command_prefix: Sequence[str] | None = None,
        work_parent: Path | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        if provider not in FIXED_ENV:
            raise ValueError("provedor desconhecido")
        self.provider: AIProvider = provider
        self._cli_path = cli_path
        self._profile = profile if profile is not None else PROVIDER_PROFILES[provider]
        self._model = model or self._profile.model or None
        self._allow_untested = allow_untested_version
        self._prefix = tuple(command_prefix) if command_prefix is not None else None
        self._work_parent = work_parent
        self._environ = environ
        # Nome que o CLI disse ter usado na ultima chamada do Claude (ADR-0022).
        self.reported_model: str | None = None

    def __repr__(self) -> str:  # sem caminho nem modelo
        return f"CliConnector(provider={self.provider!r})"

    # --- Protocolo -------------------------------------------------------------------------

    def check(self) -> AIStatus:
        """Versao e forma de login, ate 10 s, sem chamar o modelo."""
        if not _is_windows():
            return AIStatus.CLI_MISSING
        deadline = time.monotonic() + CHECK_SECONDS
        code = AIStatus.UNAVAILABLE
        try:
            with _process.call_workdir(self._work_parent) as root:
                self._preflight(self._base_command(), root, deadline, _never)
            code = AIStatus.CONNECTED
        except ConnectorError as exc:
            code = exc.code
        except AiCancelledError:
            code = AIStatus.UNKNOWN
        except Exception:  # nada do processo sobe
            code = AIStatus.UNAVAILABLE
        return code

    def complete(
        self,
        prompt: MinutesPrompt,
        *,
        deadline: float,
        cancelled: Callable[[], bool],
    ) -> str:
        failure: AIStatus | None = None
        try:
            return self._complete(prompt, deadline, cancelled)
        except (ConnectorError, AiCancelledError):
            raise
        except Exception:  # erro inesperado vira codigo, sem texto
            failure = AIStatus.UNAVAILABLE
        raise ConnectorError(failure) from None

    def open_app_server(self, root: Path) -> _process.IsolatedSession:
        """`codex app-server` para o login, na pasta `root`. Quem chama fecha a sessao.

        `-c mcp_servers={}` nao desliga os servidores MCP do `config.toml` quando ha thread
        (passo zero da L1): o isolamento vem de nunca abrir uma.
        """
        if self.provider != "chatgpt":
            raise ConnectorError(AIStatus.UNAVAILABLE)
        return _process.open_isolated_session(
            [*self._base_command(), *APP_SERVER_ARGS],
            cwd=root / _process.WORKDIR_NAME,
            env=child_env(self.provider, self._environ),
        )

    def open_auth_login(self, root: Path) -> _process.IsolatedSession:
        """`claude auth login --claudeai` na pasta `root` (D13). Quem chama fecha a sessao.

        `BROWSER` aponta para um `.exe` do Windows que nao abre nada: o link vai para a tela
        do app. `CLAUDE_CONFIG_DIR` nao e definido: o login grava onde o dono ja usa.
        """
        if self.provider != "claude":
            raise ConnectorError(AIStatus.UNAVAILABLE)
        env = child_env(self.provider, self._environ)
        system_root = env.get("SYSTEMROOT") or env.get("WINDIR")
        if not system_root:
            raise ConnectorError(AIStatus.UNAVAILABLE)
        env["BROWSER"] = ntpath.join(system_root, "System32", "where.exe")
        env["CLAUDE_CODE_FULL_SIGN_IN_LINK"] = "1"
        return _process.open_isolated_session(
            [*self._base_command(), *AUTH_LOGIN_ARGS],
            cwd=root / _process.WORKDIR_NAME,
            env=env,
        )

    # --- Interno ---------------------------------------------------------------------------

    def _complete(
        self, prompt: MinutesPrompt, deadline: float, cancelled: Callable[[], bool]
    ) -> str:
        if not _is_windows():
            raise ConnectorError(AIStatus.CLI_MISSING)
        base = self._base_command()
        with _process.call_workdir(self._work_parent) as root:
            self._preflight(base, root, deadline, cancelled)
            if (
                isinstance(self._profile, ExperimentalProfile)
                and instruction_sha256(prompt.instruction_path) != EXPERIMENTAL_INSTRUCTION_SHA256
            ):
                raise ConnectorError(AIStatus.UNAVAILABLE)
            if self.provider == "claude":
                return self._call_claude(base, root, prompt, deadline, cancelled)
            return self._call_codex(base, root, prompt, deadline, cancelled)

    def _base_command(self) -> list[str]:
        if self._prefix is not None:
            return list(self._prefix)
        path = resolve_cli_path(self.provider, self._cli_path, environ=self._environ)
        if path is None:
            raise ConnectorError(AIStatus.CLI_MISSING)
        return [str(path)]

    def _run(
        self,
        base: list[str],
        args: Sequence[str],
        root: Path,
        *,
        stdin_data: bytes,
        deadline: float,
        cancelled: Callable[[], bool],
        on_stdout_line: Callable[[bytes], None] | None = None,
        extra_env: Mapping[str, str] | None = None,
    ) -> _process.ProcessResult:
        if FORBIDDEN_ARGS.intersection(args):
            raise ConnectorError(AIStatus.UNAVAILABLE)
        reason: str | None = None
        try:
            return _process.run_isolated(
                [*base, *args],
                stdin_data=stdin_data,
                cwd=root / _process.WORKDIR_NAME,
                env={**child_env(self.provider, self._environ), **(extra_env or {})},
                deadline=deadline,
                cancelled=cancelled,
                on_stdout_line=on_stdout_line,
            )
        except _process.IsolatedProcessError as exc:
            reason = exc.reason
        if reason == "cancelled":
            raise AiCancelledError
        raise ConnectorError(_ISOLATION_CODES.get(reason or "", AIStatus.UNAVAILABLE))

    def _preflight(
        self, base: list[str], root: Path, deadline: float, cancelled: Callable[[], bool]
    ) -> None:
        """Regra 1: versao e forma de login, a cada chamada, antes do modelo."""
        result = self._run(
            base, VERSION_ARGS, root, stdin_data=b"", deadline=deadline, cancelled=cancelled
        )
        if result.returncode != 0:
            raise ConnectorError(AIStatus.CLI_UNSUPPORTED)
        output = _text(result.stdout)
        if isinstance(self._profile, ExperimentalProfile):
            match = re.search(r"\d+\.\d+\.\d+\S*", output)
            verified = match is not None and match.group() == self._profile.exact_version
        else:
            version = parse_version(output)
            verified = version is not None and version_is_verified(
                version, self._profile, allow_untested=self._allow_untested
            )
        if not verified:
            raise ConnectorError(AIStatus.CLI_UNSUPPORTED)

        result = self._run(
            base,
            STATUS_ARGS[self.provider],
            root,
            stdin_data=b"",
            deadline=deadline,
            cancelled=cancelled,
        )
        status_of = _claude_status if self.provider == "claude" else _codex_status
        code = status_of(result)
        if code is not None:
            raise ConnectorError(code)

    def _call_claude(
        self,
        base: list[str],
        root: Path,
        prompt: MinutesPrompt,
        deadline: float,
        cancelled: Callable[[], bool],
    ) -> str:
        self.reported_model = None
        model = self._model
        if model and not MODEL_NAME.fullmatch(model):
            raise ConnectorError(AIStatus.UNAVAILABLE, model_unavailable=model[:64])
        args = claude_call_args(
            schema_json=json.dumps(prompt.response_schema, ensure_ascii=True),
            instruction_path=prompt.instruction_path,
            model=self._model,
        )
        result = self._run(
            base,
            args,
            root,
            stdin_data=prompt.data_json.encode("utf-8"),
            deadline=deadline,
            cancelled=cancelled,
            # Sem isto o CLI troca de modelo por conta propria quando o pedido nao atende.
            extra_env={"CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1"} if model else None,
        )
        payload = _json_object(result.stdout)
        if result.returncode == 0 and payload is not None and payload.get("is_error") is False:
            self.reported_model = _used_model(model, payload.get("modelUsage"))
            structured = payload.get("structured_output")
            if structured is None:
                raise ConnectorError(AIStatus.INVALID_OUTPUT)
            return json.dumps(structured, ensure_ascii=False)
        if result.returncode == 0 and payload is None:
            raise ConnectorError(AIStatus.INVALID_OUTPUT)
        message = payload.get("result") if payload is not None else None
        text = (message if isinstance(message, str) else "") + "\n" + _text(result.stderr)
        signal = model or "default"
        if MODEL_NOT_IN_PLAN_TEXT in text:
            raise ConnectorError(AIStatus.UNAVAILABLE, model_unavailable=signal)
        code = classify_message(text)
        if code == AIStatus.UNAVAILABLE and MODEL_ISSUE_TEXT in text:
            raise ConnectorError(code, model_unavailable=signal)
        raise ConnectorError(code)

    def _call_codex(
        self,
        base: list[str],
        root: Path,
        prompt: MinutesPrompt,
        deadline: float,
        cancelled: Callable[[], bool],
    ) -> str:
        schema_path = root / CODEX_SCHEMA_FILE
        schema_path.write_text(json.dumps(prompt.response_schema), encoding="utf-8")
        args = codex_call_args(
            schema_path=schema_path,
            instruction_path=prompt.instruction_path,
            model=self._model,
        )
        watcher = _CodexWatcher()
        result = self._run(
            base,
            args,
            root,
            stdin_data=prompt.data_json.encode("utf-8"),
            deadline=deadline,
            cancelled=cancelled,
            on_stdout_line=watcher,
        )
        if result.returncode == 0 and watcher.final_text is not None:
            return watcher.final_text
        if result.returncode == 0 and not watcher.errors:
            raise ConnectorError(AIStatus.INVALID_OUTPUT)
        text = "\n".join([*watcher.errors, _text(result.stderr)])
        raise ConnectorError(classify_message(text))


_ISOLATION_CODES: Mapping[str, AIStatus] = MappingProxyType(
    {
        "start_failed": AIStatus.CLI_MISSING,
        "timeout": AIStatus.TIMEOUT,
        "stdout_too_large": AIStatus.INVALID_OUTPUT,
    }
)


def _used_model(model: str | None, usage: object) -> str | None:
    """Nome em `modelUsage`, se houver um so. Apelido atendido por outra familia e recusado."""
    used = [key for key in usage if isinstance(key, str)] if isinstance(usage, dict) else []
    if model in CLAUDE_ALIASES:
        family = [key for key in used if key.startswith(f"claude-{model}-")]
        if used and not family:
            raise ConnectorError(AIStatus.UNAVAILABLE, model_unavailable=model)
        used = family
    names = [key for key in used if MODEL_NAME.fullmatch(key)]
    return names[0] if len(names) == 1 else None


def _never() -> bool:
    return False


def _json_object(data: bytes) -> dict[str, object] | None:
    try:
        value = json.loads(_text(data))
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _claude_status(result: _process.ProcessResult) -> AIStatus | None:
    """`claude auth status`: exit 0 e so o campo `authMethod`, que precisa ser `claude.ai`."""
    if result.returncode != 0:
        expired = classify_message(_text(result.stderr)) == AIStatus.SESSION_EXPIRED
        return AIStatus.SESSION_EXPIRED if expired else AIStatus.NOT_LOGGED_IN
    payload = _json_object(result.stdout)
    method = payload.get("authMethod") if payload is not None else None
    if method == CLAUDE_AUTH_METHOD:
        return None
    if method == "none":
        return AIStatus.NOT_LOGGED_IN
    if isinstance(method, str):
        return AIStatus.AUTH_METHOD_MISMATCH
    return AIStatus.UNAVAILABLE


def _codex_status(result: _process.ProcessResult) -> AIStatus | None:
    """`codex login status`: aceita so o modo ChatGPT. O texto (pode ter chave mascarada)
    e lido em memoria e descartado."""
    text = (_text(result.stdout) + "\n" + _text(result.stderr)).lower()
    if result.returncode == 0:
        if CODEX_CHATGPT_STATUS in text:
            return None
        return AIStatus.AUTH_METHOD_MISMATCH
    if "not logged in" in text:
        return AIStatus.NOT_LOGGED_IN
    code = classify_message(text)
    return code if code == AIStatus.SESSION_EXPIRED else AIStatus.NOT_LOGGED_IN


def build_connector(
    provider: AIProvider,
    settings: Settings,
    *,
    allow_untested_version: bool = False,
) -> CliConnector:
    """Conector a partir das chaves do `.env` (4.1). Modelo vazio: o do perfil."""
    if provider == "claude":
        cli_path, model = settings.ai_claude_cli_path, settings.ai_claude_model
    else:
        cli_path, model = settings.ai_codex_cli_path, settings.ai_chatgpt_model
    return CliConnector(
        provider,
        cli_path=cli_path,
        model=model.strip() or None,
        allow_untested_version=allow_untested_version,
    )
