"""Conector dos CLIs (fatia A1): D2, plano 4.4, CA-ATA-06, CA-ATA-11 e CA-ATA-12.

Tudo com o CLI falso por `command_prefix`. Nenhum teste chama o Claude Code ou o Codex CLI
reais, nem login, logout ou leitura de credencial. Mensagens de erro abaixo sao exemplos
ilustrativos no formato dos CLIs; as gravadas da conta real entram na M1.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import time
import tomllib
import traceback
import uuid
from pathlib import Path

import pytest
from tests.fixtures.fake_ai_cli import FakeCli, ProcessWatch

from cras_atas.config import Settings
from cras_atas.schemas import AIStatus
from cras_atas.services.ai import connector as conn
from cras_atas.services.ai.connector import (
    ENV_ALLOW_LIST,
    FIXED_ENV,
    CliConnector,
    build_connector,
    child_env,
    classify_message,
    claude_call_args,
    codex_call_args,
)
from cras_atas.services.ai.contracts import (
    NOT_EVALUATED,
    AiCancelledError,
    AIProvider,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
)

CODEX_TESTED = ProviderProfile(NOT_EVALUATED, (0, 1, 0), None, None)
CLAUDE_OK = json.dumps({"loggedIn": True, "authMethod": "claude.ai"})
CODEX_OK = "Logged in using ChatGPT\n"
SCHEMA = {"type": "object", "properties": {"resumo": {"type": "string"}}}


def _prompt(tmp_path: Path, data_json: str = '{"trechos": ["Reuniao ficticia."]}') -> MinutesPrompt:
    instruction = tmp_path / "pacote" / "instrucao ata.md"
    instruction.parent.mkdir(parents=True, exist_ok=True)
    instruction.write_text("Instrucao ficticia.", encoding="utf-8")
    return MinutesPrompt(instruction_path=instruction, data_json=data_json, response_schema=SCHEMA)


def _claude_result(**fields: object) -> str:
    payload: dict[str, object] = {"type": "result", "subtype": "success", "is_error": False}
    payload.update(fields)
    return json.dumps(payload)


def _codex_lines(*events: dict[str, object]) -> list[str]:
    return [json.dumps(event) for event in events]


def _agent_message(text: str) -> dict[str, object]:
    return {"type": "item.completed", "item": {"id": "i1", "type": "agent_message", "text": text}}


def _fake(tmp_path: Path, provider: AIProvider, **scenario: object) -> FakeCli:
    scenario.setdefault(
        "status",
        {"stdout": CLAUDE_OK} if provider == "claude" else {"stderr": CODEX_OK},
    )
    if provider == "chatgpt":
        scenario.setdefault("version", {"stdout": "codex-cli 0.200.0\n"})
    return FakeCli(tmp_path / f"fake-{uuid.uuid4().hex[:8]}", **scenario)


def _connector(
    tmp_path: Path, provider: AIProvider, fake: FakeCli, **kwargs: object
) -> CliConnector:
    if provider == "chatgpt":
        kwargs.setdefault("profile", CODEX_TESTED)
    return CliConnector(
        provider,
        command_prefix=fake.prefix(),
        work_parent=tmp_path / "work",
        **kwargs,  # type: ignore[arg-type]
    )


def _complete(connector: CliConnector, prompt: MinutesPrompt, seconds: float = 60.0) -> str:
    return connector.complete(prompt, deadline=time.monotonic() + seconds, cancelled=lambda: False)


def _error(connector: CliConnector, prompt: MinutesPrompt) -> ConnectorError:
    with pytest.raises(ConnectorError) as info:
        _complete(connector, prompt)
    return info.value


def _call_record(fake: FakeCli) -> dict[str, object]:
    calls = [entry for entry in fake.records() if entry["kind"] == "call"]
    assert len(calls) == 1
    return calls[0]


# --- CA-ATA-06: mensagens do CLI viram codigo ------------------------------------------------

# Exemplos ilustrativos no formato das mensagens dos CLIs (as reais entram na M1).
SAVED_MESSAGES: list[tuple[str, AIStatus]] = [
    (
        "OAuth token has expired. Please obtain a new token or refresh your existing token.",
        AIStatus.SESSION_EXPIRED,
    ),
    (
        "Your refresh token was already used. Please log out and sign in again.",
        AIStatus.SESSION_EXPIRED,
    ),
    ("Not logged in · Please run /login", AIStatus.NOT_LOGGED_IN),
    ("Invalid API key · Please run /login", AIStatus.NOT_LOGGED_IN),
    ("401 Unauthorized", AIStatus.NOT_LOGGED_IN),
    ("Claude AI usage limit reached|1767225600", AIStatus.USAGE_LIMIT),
    ("You've hit your usage limit. Try again later.", AIStatus.USAGE_LIMIT),
    ("exceeded retry limit, last status: 429 Too Many Requests", AIStatus.USAGE_LIMIT),
    ("API Error: Connection error.", AIStatus.NETWORK),
    (
        "stream error: error sending request for url (https://api.exemplo.invalid/v1)",
        AIStatus.NETWORK,
    ),
    ("connect ECONNREFUSED 127.0.0.1:443", AIStatus.NETWORK),
    ("getaddrinfo ENOTFOUND api.exemplo.invalid", AIStatus.NETWORK),
    (
        "Claude Code is unable to respond to this request, which appears to violate our "
        "Usage Policy",
        AIStatus.REFUSED,
    ),
    ("The model refused to answer.", AIStatus.REFUSED),
    ('API Error: 529 {"type":"error","error":{"type":"overloaded_error"}}', AIStatus.UNAVAILABLE),
    ("API Error: 500 Internal server error", AIStatus.UNAVAILABLE),
    ("algo totalmente inesperado", AIStatus.UNAVAILABLE),
    ("", AIStatus.UNAVAILABLE),
]


def test_saved_cli_messages_map_to_codes(tmp_path: Path) -> None:
    for message, code in SAVED_MESSAGES:
        assert classify_message(message) == code, message
        assert classify_message(message.upper()) == code, message

    prompt = _prompt(tmp_path)
    cases: list[tuple[AIProvider, dict[str, object], AIStatus]] = [
        # Claude: stderr com saida diferente de 0
        ("claude", {"stderr": "API Error: Connection error.\n", "exit": 1}, AIStatus.NETWORK),
        # Claude: is_error no JSON (subtype "success" nao basta)
        (
            "claude",
            {"stdout": _claude_result(is_error=True, result="Claude AI usage limit reached")},
            AIStatus.USAGE_LIMIT,
        ),
        # Claude: exit 0, is_error falso, sem structured_output
        ("claude", {"stdout": _claude_result(result="texto livre")}, AIStatus.INVALID_OUTPUT),
        # Claude: exit 0 e stdout que nao e JSON
        ("claude", {"stdout": "nao e json"}, AIStatus.INVALID_OUTPUT),
        # Claude: mensagem desconhecida
        ("claude", {"stderr": "falha estranha", "exit": 2}, AIStatus.UNAVAILABLE),
        # Codex: evento error
        (
            "chatgpt",
            {
                "lines": _codex_lines(
                    {"type": "thread.started", "thread_id": "t1"},
                    {"type": "error", "message": "stream error: connection reset by peer"},
                ),
                "exit": 1,
            },
            AIStatus.NETWORK,
        ),
        # Codex: turn.failed
        (
            "chatgpt",
            {
                "lines": _codex_lines(
                    {"type": "turn.started"},
                    {"type": "turn.failed", "error": {"message": "You've hit your usage limit."}},
                ),
                "exit": 1,
            },
            AIStatus.USAGE_LIMIT,
        ),
        # Codex: so stderr
        (
            "chatgpt",
            {"stderr": "Your refresh token has expired. Please log in again.", "exit": 1},
            AIStatus.SESSION_EXPIRED,
        ),
        # Codex: exit 0 sem mensagem final
        ("chatgpt", {"lines": _codex_lines({"type": "turn.completed"})}, AIStatus.INVALID_OUTPUT),
    ]
    for provider, call, code in cases:
        fake = _fake(tmp_path, provider, call=call)
        assert _error(_connector(tmp_path, provider, fake), prompt).code == code, call


# Trechos soltos nao decidem (Revisor, PR #114): sem certeza, `unavailable`.
AMBIGUOUS_MESSAGES: list[tuple[str, AIStatus]] = [
    ("certificate has expired", AIStatus.UNAVAILABLE),
    ("refused to connect", AIStatus.NETWORK),
    (
        "No connection could be made because the target machine actively refused it. "
        "(os error 10061)",
        AIStatus.NETWORK,
    ),
    ("request id req_8a4295 failed: invalid model", AIStatus.UNAVAILABLE),
    ("2026-12-23T10:00:00.429000Z error sending request", AIStatus.NETWORK),
    ("2026-12-23T10:00:00.429Z falha 1429 x5030 502.5", AIStatus.UNAVAILABLE),
    ("last status: 429.", AIStatus.USAGE_LIMIT),
    ('{"type":"rate_limit_error"}', AIStatus.USAGE_LIMIT),
    ("Session expired", AIStatus.SESSION_EXPIRED),
    ("refusal_reason: nenhum", AIStatus.UNAVAILABLE),
]


def test_ambiguous_messages_do_not_pick_a_wrong_code() -> None:
    for message, code in AMBIGUOUS_MESSAGES:
        assert classify_message(message) == code, message
        assert classify_message(message.upper()) == code, message


def test_success_returns_only_the_answer(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    answer = {"resumo": "Resumo ficticio."}
    fake = _fake(tmp_path, "claude", call={"stdout": _claude_result(structured_output=answer)})
    assert json.loads(_complete(_connector(tmp_path, "claude", fake), prompt)) == answer

    fake = _fake(
        tmp_path,
        "chatgpt",
        call={
            "lines": _codex_lines(
                {"type": "thread.started", "thread_id": "t1"},
                {"type": "turn.started"},
                {"type": "item.completed", "item": {"id": "r", "type": "reasoning", "text": "."}},
                {"type": "error", "message": "Reconnecting... 1/5"},
                _agent_message(json.dumps(answer)),
                {"type": "turn.completed", "usage": {}},
            )
        },
    )
    assert json.loads(_complete(_connector(tmp_path, "chatgpt", fake), prompt)) == answer


# --- CA-ATA-11: erro, log e excecao sem texto --------------------------------------------------


def _baits() -> dict[str, str]:
    tag = uuid.uuid4().hex
    return {
        "meeting": f"ISCA-REUNIAO-{tag}",
        "answer": f"ISCA-RESPOSTA-{tag}",
        "stderr": f"ISCA-STDERR-{tag}",
        "email": "isca." + tag[:8] + "@" + "exemplo.invalid",
        "token": "sk-" + "ant-" + "oat01-" + tag,
    }


def _assert_clean(error: BaseException, baits: dict[str, str]) -> None:
    assert error.__cause__ is None
    assert error.__context__ is None
    texts = [
        str(error),
        repr(error),
        repr(error.args),
        "".join(traceback.format_exception(error)),
    ]
    for text in texts:
        for name, bait in baits.items():
            assert bait not in text, (name, text)


def test_answer_with_nonzero_exit_is_not_success(tmp_path: Path) -> None:
    """D2: sucesso exige exit 0, mesmo com resposta valida na saida."""
    prompt = _prompt(tmp_path)
    answer = {"resumo": "Resumo ficticio."}
    fake = _fake(
        tmp_path, "claude", call={"stdout": _claude_result(structured_output=answer), "exit": 1}
    )
    assert _error(_connector(tmp_path, "claude", fake), prompt).code == AIStatus.UNAVAILABLE

    lines = _codex_lines({"type": "turn.started"}, _agent_message(json.dumps(answer)))
    fake = _fake(tmp_path, "chatgpt", call={"lines": lines, "exit": 1})
    assert _error(_connector(tmp_path, "chatgpt", fake), prompt).code == AIStatus.UNAVAILABLE


def test_connector_error_has_no_payload(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    baits = _baits()
    secret = f"{baits['answer']} {baits['email']} {baits['token']}"
    data_json = json.dumps({"trechos": [baits["meeting"], baits["email"]]})
    prompt = _prompt(tmp_path, data_json)
    scenarios: list[tuple[AIProvider, dict[str, object]]] = [
        (
            "claude",
            {
                "stdout": _claude_result(is_error=True, result=secret),
                "stderr": f"{baits['stderr']} {baits['token']} usage limit",
                "exit": 1,
            },
        ),
        ("claude", {"stdout": _claude_result(structured_output=None, result=secret)}),
        ("claude", {"stdout": secret}),
        (
            "chatgpt",
            {
                "lines": _codex_lines(
                    {"type": "error", "message": secret},
                    {"type": "turn.failed", "error": {"message": baits["stderr"]}},
                ),
                "stderr": f"{baits['stderr']} {baits['email']}",
                "exit": 1,
            },
        ),
        (
            "chatgpt",
            {
                "lines": _codex_lines(
                    {
                        "type": "item.started",
                        "item": {"type": "command_execution", "command": secret},
                    },
                ),
                "hang": True,
            },
        ),
        ("chatgpt", {"lines": [secret]}),
    ]
    caplog.set_level(logging.DEBUG)
    for provider, call in scenarios:
        fake = _fake(tmp_path, provider, call=call)
        error = _error(_connector(tmp_path, provider, fake), prompt)
        assert isinstance(error.code, AIStatus)
        assert error.args == (error.code.value,)
        _assert_clean(error, baits)
        assert baits["meeting"] in str(_call_record(fake)["stdin"])  # a isca foi de fato usada

    # Status com e-mail e chave mascarada: check() devolve so o codigo.
    fake = _fake(
        tmp_path,
        "chatgpt",
        status={"stderr": f"API key configured - {baits['token'][:6]}***\n{baits['email']}\n"},
    )
    status = _connector(tmp_path, "chatgpt", fake).check()
    assert status == AIStatus.AUTH_METHOD_MISMATCH
    assert type(status) is AIStatus

    # Erro inesperado dentro do conector: vira `unavailable` sem a mensagem original.
    def explode(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError(secret)

    fake = _fake(tmp_path, "claude")
    connector = _connector(tmp_path, "claude", fake)
    original = conn._process.run_isolated
    conn._process.run_isolated = explode  # type: ignore[assignment]
    try:
        error = _error(connector, prompt)
        assert connector.check() == AIStatus.UNAVAILABLE
    finally:
        conn._process.run_isolated = original
    assert error.code == AIStatus.UNAVAILABLE
    _assert_clean(error, baits)
    assert baits["token"] not in repr(connector)

    logged = "\n".join(record.getMessage() for record in caplog.records)
    captured = capsys.readouterr()
    for name, bait in baits.items():
        assert bait not in logged, name
        assert bait not in captured.out + captured.err, name


# --- CA-ATA-12: argumentos exatos de D2 ------------------------------------------------------


def _claude_expected(schema_json: str, instruction: str) -> list[str]:
    return [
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
        instruction,
        "--permission-prompts",
        "none",
        "--no-session-persistence",
    ]


def _codex_expected(schema_file: str, instruction_toml: str) -> list[str]:
    return [
        "exec",
        "--json",
        "--output-schema",
        schema_file,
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
        "model_instructions_file=" + instruction_toml,
        "-",
    ]


def test_claude_command_is_exact(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    answer = {"resumo": "ok"}
    fake = _fake(tmp_path, "claude", call={"stdout": _claude_result(structured_output=answer)})
    _complete(_connector(tmp_path, "claude", fake), prompt)

    version, status, call = fake.records()
    assert version["argv"] == ["--version"]
    assert status["argv"] == ["auth", "status"]
    schema_json = json.dumps(SCHEMA, ensure_ascii=True)
    assert call["argv"] == _claude_expected(schema_json, str(prompt.instruction_path))
    assert json.loads(str(call["argv"][4])) == SCHEMA  # type: ignore[index]

    fake = _fake(tmp_path, "claude", call={"stdout": _claude_result(structured_output=answer)})
    _complete(_connector(tmp_path, "claude", fake, model="modelo-ficticio"), prompt)
    expected = [*_claude_expected(schema_json, str(prompt.instruction_path))]
    assert _call_record(fake)["argv"] == [*expected, "--model", "modelo-ficticio"]

    built = claude_call_args(schema_json="{}", instruction_path=Path("i.md"), model=None)
    assert conn.FORBIDDEN_ARGS.isdisjoint(built)
    assert "--bare" in conn.FORBIDDEN_ARGS


def test_codex_command_is_exact(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    lines = _codex_lines(_agent_message('{"resumo": "ok"}'))
    fake = _fake(tmp_path, "chatgpt", call={"lines": lines})
    _complete(_connector(tmp_path, "chatgpt", fake), prompt)

    version, status, call = fake.records()
    assert version["argv"] == ["--version"]
    assert status["argv"] == ["login", "status"]
    argv = [str(arg) for arg in call["argv"]]  # type: ignore[union-attr]
    schema_file = argv[3]
    instruction_toml = json.dumps(str(prompt.instruction_path))
    assert argv == _codex_expected(schema_file, instruction_toml)

    # Schema ao lado de `vazio`, dentro da pasta da chamada; `vazio` sem nada.
    cwd = Path(str(call["cwd"]))
    assert cwd.name == "vazio"
    assert Path(schema_file) == cwd.parent / conn.CODEX_SCHEMA_FILE
    assert json.loads(str(call["schema"])) == SCHEMA
    assert call["cwd_entries"] == []
    assert sorted(call["parent_entries"]) == sorted(["vazio", conn.CODEX_SCHEMA_FILE])  # type: ignore[arg-type]

    # Cada `-c` e TOML valido e o caminho da instrucao volta intacto.
    overrides: dict[str, object] = {}
    for flag, value in zip(argv[10:-1:2], argv[11:-1:2], strict=True):
        assert flag == "-c"
        for key, parsed in tomllib.loads(value).items():
            if isinstance(parsed, dict):
                nested = overrides.setdefault(key, {})
                assert isinstance(nested, dict)
                nested.update(parsed)
            else:
                overrides[key] = parsed
    assert overrides["model_instructions_file"] == str(prompt.instruction_path)
    assert overrides["web_search"] == "disabled"
    assert overrides["include_environment_context"] is False
    assert overrides["project_doc_max_bytes"] == 0
    assert overrides["history"] == {"persistence": "none"}
    assert overrides["analytics"] == {"enabled": False}
    assert overrides["features"] == {
        "shell_tool": False,
        "view_image": False,
        "multi_agent": False,
        "apps": False,
        "hooks": False,
    }

    fake = _fake(tmp_path, "chatgpt", call={"lines": lines})
    _complete(_connector(tmp_path, "chatgpt", fake, model="modelo-ficticio"), prompt)
    argv = [str(arg) for arg in _call_record(fake)["argv"]]  # type: ignore[union-attr]
    assert argv[-3:] == ["--model", "modelo-ficticio", "-"]
    assert argv[:-3] == _codex_expected(argv[3], instruction_toml)[:-1]
    assert (tmp_path / "work").is_dir() and list((tmp_path / "work").iterdir()) == []

    tricky = Path('C:/pasta "com" aspas/instrucao.md')
    built = codex_call_args(schema_path=Path("s.json"), instruction_path=tricky, model=None)
    assert tomllib.loads(built[-2])["model_instructions_file"] == str(tricky)


def test_input_goes_only_by_stdin(tmp_path: Path) -> None:
    """Regra 2: texto da reuniao so por stdin; instrucao por arquivo."""
    bait = f"ISCA-REUNIAO-{uuid.uuid4().hex}"
    prompt = _prompt(tmp_path, json.dumps({"trechos": [bait]}))
    for provider, call in (
        ("claude", {"stdout": _claude_result(structured_output={"resumo": "ok"})}),
        ("chatgpt", {"lines": _codex_lines(_agent_message("{}"))}),
    ):
        fake = _fake(tmp_path, provider, call=call)  # type: ignore[arg-type]
        _complete(_connector(tmp_path, provider, fake), prompt)  # type: ignore[arg-type]
        for entry in fake.records():
            if entry["kind"] == "call":
                assert entry["stdin"] == prompt.data_json
            else:
                assert entry["stdin"] == ""
            assert bait not in json.dumps(entry["argv"])
            assert bait not in json.dumps(entry["env"])
        assert "Instrucao ficticia." not in json.dumps(_call_record(fake)["argv"])


# --- Regra 4: ambiente do filho ------------------------------------------------------------

POLLUTION = {
    "ANTHROPIC_API_KEY": "isca-anthropic",
    "ANTHROPIC_BASE_URL": "http://isca.invalid",
    "ANTHROPIC_AUTH_TOKEN": "isca-auth",
    "OPENAI_API_KEY": "isca-openai",
    "OPENAI_BASE_URL": "http://isca.invalid",
    "CODEX_API_KEY": "isca-codex",
    "CODEX_HOME": "C:/isca",
    "CLAUDE_CODE_OAUTH_TOKEN": "isca-oauth",
    "CLAUDE_CODE_USE_BEDROCK": "1",
    "CLAUDE_CODE_USE_VERTEX": "1",
    "CLAUDE_CONFIG_DIR": "C:/isca",
    "CLAUDECODE": "1",
    "CRAS_AI_CLAUDE_CLI_PATH": "C:/isca.exe",
    "AWS_SECRET_ACCESS_KEY": "isca-aws",
    "GITHUB_TOKEN": "isca-gh",
    "HTTPS_PROXY": "http://isca.invalid:8080",
    "PYTHONPATH": "C:/isca",
    "NODE_OPTIONS": "--require isca",
}


def _child_env_of(fake: FakeCli) -> dict[str, str]:
    env = _call_record(fake)["env"]
    assert isinstance(env, dict)
    return {key.upper(): str(value) for key, value in env.items() if not key.startswith("=")}


def test_child_env_is_allow_list(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in POLLUTION.items():
        monkeypatch.setenv(key, value)
    system_root = os.environ["SYSTEMROOT"]
    allowed = set(ENV_ALLOW_LIST)
    prompt = _prompt(tmp_path)

    for provider, call in (
        ("claude", {"stdout": _claude_result(structured_output={"resumo": "ok"})}),
        ("chatgpt", {"lines": _codex_lines(_agent_message("{}"))}),
    ):
        fake = _fake(tmp_path, provider, call=call)  # type: ignore[arg-type]
        _complete(_connector(tmp_path, provider, fake), prompt)  # type: ignore[arg-type]
        env = _child_env_of(fake)
        fixed = dict(FIXED_ENV[provider])  # type: ignore[index]

        assert set(env) <= allowed | set(fixed), set(env) - allowed - set(fixed)
        for key, value in fixed.items():
            assert env[key] == value
        assert env["PATH"] == f"{system_root}\\System32;{system_root}"
        for key in POLLUTION:
            assert key not in env
        for key in env:
            if key not in fixed:
                assert not key.startswith(("ANTHROPIC_", "OPENAI_", "CLAUDE", "CODEX", "CRAS_"))
        assert env == child_env(provider, os.environ)  # type: ignore[arg-type]
        assert all(value for value in env.values())

    assert FIXED_ENV["claude"] == {
        "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
        "CLAUDE_CODE_MAX_RETRIES": "0",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    }
    assert FIXED_ENV["chatgpt"] == {}
    mixed_case = child_env("claude", {"SystemRoot": "C:\\Win", "Path": "C:\\outro", "Temp": "T"})
    assert mixed_case["PATH"] == "C:\\Win\\System32;C:\\Win"
    assert mixed_case["SYSTEMROOT"] == "C:\\Win"
    assert mixed_case["TEMP"] == "T"


# --- Regra 6: vigia do Codex ---------------------------------------------------------------

TOOL_EVENTS: list[dict[str, object]] = [
    {"type": "item.started", "item": {"id": "c", "type": "command_execution", "command": "dir"}},
    {"type": "item.completed", "item": {"id": "m", "type": "mcp_tool_call", "server": "x"}},
    {"type": "item.started", "item": {"id": "f", "type": "file_change", "changes": []}},
    {"type": "item.started", "item": {"id": "w", "type": "web_search", "query": "q"}},
    {"type": "item.updated", "item": {"id": "n", "type": "tipo_novo_desconhecido"}},
    {"type": "item.started", "item": "sem objeto"},
    {"type": "evento.desconhecido"},
]


def test_codex_tool_event_kills_process(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    for event in TOOL_EVENTS:
        fake = _fake(tmp_path, "chatgpt")
        fake.set(
            status={"stderr": CODEX_OK},
            version={"stdout": "codex-cli 0.200.0\n"},
            call={
                "pid_file": str(fake.pid_file),
                "lines": _codex_lines({"type": "turn.started"}, event),
                "hang": True,
            },
        )
        spy: dict[str, ProcessWatch] = {}

        def cancelled(fake: FakeCli = fake, spy: dict[str, ProcessWatch] = spy) -> bool:
            pids = fake.pids()
            if "watch" not in spy and pids:
                spy["watch"] = ProcessWatch(pids, fake.created(), missing_ok=True)
            return False

        started = time.monotonic()
        with pytest.raises(ConnectorError) as info:
            _connector(tmp_path, "chatgpt", fake).complete(
                prompt, deadline=started + 60, cancelled=cancelled
            )
        assert info.value.code == AIStatus.REFUSED, event
        assert time.monotonic() - started < 30.0, "nao esperou o prazo"
        watch = spy.get("watch")
        if watch is None:  # o evento chegou antes da primeira consulta: confere pelos pids
            pids = fake.pids()
            assert pids is not None
            # O handle pode ainda abrir logo apos o fim; o que vale e terminar no limite.
            watch = ProcessWatch(pids, fake.created(), missing_ok=True)
        try:
            assert watch.wait_dead(5.0) == []
        finally:
            watch.close()
    assert list((tmp_path / "work").iterdir()) == []

    fake = _fake(tmp_path, "chatgpt", call={"lines": ["nao e json"], "hang": True})
    started = time.monotonic()
    assert _error(_connector(tmp_path, "chatgpt", fake), prompt).code == AIStatus.INVALID_OUTPUT
    assert time.monotonic() - started < 30.0


PARTIAL_CODEX_LINE = '{"type":"item.completed","item":{"type":"agent'


def test_cancel_and_timeout_win_over_partial_codex_line(tmp_path: Path) -> None:
    """O encerramento corta a ultima linha do Codex; o vigia reclama dela, mas o codigo
    devolvido e o do motivo do encerramento: cancelamento ou prazo."""
    prompt = _prompt(tmp_path)

    def partial_call(fake: FakeCli) -> dict[str, object]:
        return {
            "lines": _codex_lines({"type": "turn.started"}),
            "stdout": PARTIAL_CODEX_LINE,  # sem quebra de linha: so sai no fim do pipe
            "ready_file": str(fake.folder / "pronto"),
            "hang": True,
        }

    fake = _fake(tmp_path, "chatgpt")
    fake.set(
        status={"stderr": CODEX_OK},
        version={"stdout": "codex-cli 0.200.0\n"},
        call=partial_call(fake),
    )
    ready = fake.folder / "pronto"
    with pytest.raises(AiCancelledError):
        _connector(tmp_path, "chatgpt", fake).complete(
            prompt, deadline=time.monotonic() + 60, cancelled=ready.exists
        )
    assert ready.exists()

    fake = _fake(tmp_path, "chatgpt")
    fake.set(
        status={"stderr": CODEX_OK},
        version={"stdout": "codex-cli 0.200.0\n"},
        call=partial_call(fake),
    )
    ready = fake.folder / "pronto"
    with pytest.raises(ConnectorError) as info:
        _complete(_connector(tmp_path, "chatgpt", fake), prompt, seconds=6.0)
    assert info.value.code == AIStatus.TIMEOUT
    assert ready.exists()  # a linha parcial ja estava no pipe antes do prazo
    assert list((tmp_path / "work").iterdir()) == []


# --- Regras 1, 7 e 8: preflight, versao e plataforma ----------------------------------------


def test_login_and_logout_are_never_run(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    fakes: list[FakeCli] = []
    flows: list[tuple[AIProvider, dict[str, object]]] = [
        ("claude", {}),
        ("claude", {"status": {"stdout": '{"authMethod": "none"}', "exit": 1}}),
        ("claude", {"status": {"stderr": "OAuth token has expired", "exit": 1}}),
        ("claude", {"call": {"stderr": "Not logged in · Please run /login", "exit": 1}}),
        ("chatgpt", {}),
        ("chatgpt", {"status": {"stderr": "Not logged in\n", "exit": 1}}),
        ("chatgpt", {"call": {"stderr": "Please log in again", "exit": 1}}),
    ]
    for provider, scenario in flows:
        fake = _fake(tmp_path, provider, **scenario)
        fakes.append(fake)
        connector = _connector(tmp_path, provider, fake)
        connector.check()
        with contextlib.suppress(ConnectorError):
            _complete(connector, prompt)

    for fake in fakes:
        for entry in fake.records():
            argv = [str(arg) for arg in entry["argv"]]  # type: ignore[union-attr]
            assert entry["kind"] != "forbidden", argv
            if argv in (["auth", "status"], ["login", "status"]):
                continue
            assert "login" not in argv and "logout" not in argv, argv
    source = Path(conn.__file__).read_text(encoding="utf-8").lower()
    for needle in ('"logout"', "auth.json", ".credentials", "keyring", "credential manager"):
        assert needle not in source, needle


def test_claude_login_env_and_args(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[tuple[list[str], Path, dict[str, str]]] = []

    def spy(argv: list[str], *, cwd: Path, env: dict[str, str]) -> None:
        opened.append((list(argv), cwd, dict(env)))

    monkeypatch.setattr(conn._process, "open_isolated_session", spy)
    fake = _fake(tmp_path, "claude")
    system_root = "C:" + chr(92) + "Windows"
    environ = {
        "SystemRoot": system_root,
        "ANTHROPIC_API_KEY": "isca",
        "BROWSER": "isca",
        "CLAUDE_CONFIG_DIR": "isca",
    }
    _connector(tmp_path, "claude", fake, environ=environ).open_auth_login(tmp_path)

    (argv, cwd, env) = opened[0]
    assert argv == [*fake.prefix(), "auth", "login", "--claudeai"]
    assert cwd == tmp_path / "vazio"
    browser = chr(92).join((system_root, "System32", "where.exe"))
    assert env == {
        **conn.child_env("claude", environ),
        "BROWSER": browser,
        "CLAUDE_CODE_FULL_SIGN_IN_LINK": "1",
    }
    assert "isca" not in env.values()

    for provider, source in (("claude", {}), ("chatgpt", environ)):
        with pytest.raises(ConnectorError) as refused:
            _connector(tmp_path, provider, fake, environ=source).open_auth_login(tmp_path)
        assert refused.value.code == AIStatus.UNAVAILABLE
    assert len(opened) == 1
    assert fake.records() == []


def test_preflight_runs_inside_every_call(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    ok = {"stdout": _claude_result(structured_output={"resumo": "ok"})}
    fake = _fake(tmp_path, "claude", call=ok)
    connector = _connector(tmp_path, "claude", fake)
    _complete(connector, prompt)
    _complete(connector, prompt)
    assert fake.kinds() == ["version", "status", "call"] * 2

    for status, code in (
        ({"stdout": '{"authMethod": "none"}', "exit": 1}, AIStatus.NOT_LOGGED_IN),
        ({"stdout": '{"authMethod": "none"}'}, AIStatus.NOT_LOGGED_IN),
        ({"stdout": '{"authMethod": "api_key"}'}, AIStatus.AUTH_METHOD_MISMATCH),
        ({"stdout": '{"authMethod": "oauth_token"}'}, AIStatus.AUTH_METHOD_MISMATCH),
        ({"stdout": '{"authMethod": "metodo_novo"}'}, AIStatus.AUTH_METHOD_MISMATCH),
        ({"stderr": "OAuth token has expired", "exit": 1}, AIStatus.SESSION_EXPIRED),
        ({"stdout": "nao e json"}, AIStatus.UNAVAILABLE),
    ):
        fake = _fake(tmp_path, "claude", status=status, call=ok)
        assert _error(_connector(tmp_path, "claude", fake), prompt).code == code, status
        assert fake.kinds() == ["version", "status"]  # o modelo nao foi chamado

    for status, code in (
        ({"stderr": "Not logged in\n", "exit": 1}, AIStatus.NOT_LOGGED_IN),
        ({"stderr": "API key configured - sk-***\n"}, AIStatus.AUTH_METHOD_MISMATCH),
        ({"stderr": "Logged in using access token\n"}, AIStatus.AUTH_METHOD_MISMATCH),
        (
            {"stderr": "Error checking login status: token expired\n", "exit": 1},
            AIStatus.SESSION_EXPIRED,
        ),
    ):
        fake = _fake(tmp_path, "chatgpt", status=status)
        assert _error(_connector(tmp_path, "chatgpt", fake), prompt).code == code, status
        assert fake.kinds() == ["version", "status"]

    fake = _fake(tmp_path, "claude", call=ok)
    with pytest.raises(ConnectorError) as info:
        _connector(tmp_path, "claude", fake).complete(
            prompt, deadline=time.monotonic() - 1, cancelled=lambda: False
        )
    assert info.value.code == AIStatus.TIMEOUT
    assert fake.records() == []

    fake = _fake(tmp_path, "claude", call=ok)
    with pytest.raises(AiCancelledError):
        _connector(tmp_path, "claude", fake).complete(
            prompt, deadline=time.monotonic() + 60, cancelled=lambda: True
        )
    assert "call" not in fake.kinds()


def test_untested_version_is_unsupported(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    ok = {"stdout": _claude_result(structured_output={"resumo": "ok"})}
    for text in ("2.1.258 (Claude Code)", "2.2.0 (Claude Code)", "sem versao"):
        fake = _fake(tmp_path, "claude", version={"stdout": text}, call=ok)
        connector = _connector(tmp_path, "claude", fake)
        assert connector.check() == AIStatus.CLI_UNSUPPORTED, text
        assert _error(connector, prompt).code == AIStatus.CLI_UNSUPPORTED
        assert "call" not in fake.kinds()

    fake = _fake(tmp_path, "claude", version={"stdout": "2.1.259 (Claude Code)"}, call=ok)
    assert _connector(tmp_path, "claude", fake).check() == AIStatus.CONNECTED

    # Versao dentro da faixa, mas `--version` com exit != 0: nao vale.
    fake = _fake(
        tmp_path, "claude", version={"stdout": "2.1.300 (Claude Code)", "exit": 1}, call=ok
    )
    connector = _connector(tmp_path, "claude", fake)
    assert connector.check() == AIStatus.CLI_UNSUPPORTED
    assert _error(connector, prompt).code == AIStatus.CLI_UNSUPPORTED
    assert "call" not in fake.kinds()

    # Codex sem versao minima fixada (G4): nada passa sem allow_untested_version.
    lines = {"lines": _codex_lines(_agent_message("{}"))}
    fake = _fake(tmp_path, "chatgpt", call=lines)
    codex_default = CliConnector(
        "chatgpt", command_prefix=fake.prefix(), work_parent=tmp_path / "work"
    )
    assert codex_default.check() == AIStatus.CLI_UNSUPPORTED
    untested = CliConnector(
        "chatgpt",
        command_prefix=fake.prefix(),
        work_parent=tmp_path / "work",
        allow_untested_version=True,
    )
    assert untested.check() == AIStatus.CONNECTED
    assert _complete(untested, prompt) == "{}"

    fake = _fake(tmp_path, "claude", version={"stdout": "3.0.0"}, call=ok)
    assert _connector(tmp_path, "claude", fake, allow_untested_version=True).check() == (
        AIStatus.CONNECTED
    )


def test_check_returns_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(tmp_path, "claude")
    assert _connector(tmp_path, "claude", fake).check() == AIStatus.CONNECTED
    assert fake.kinds() == ["version", "status"]  # check nao chama o modelo
    fake = _fake(tmp_path, "chatgpt")
    assert _connector(tmp_path, "chatgpt", fake).check() == AIStatus.CONNECTED

    # Sem CLI instalado: nenhum caminho e nenhum PATH.
    for provider in ("claude", "chatgpt"):
        missing = CliConnector(provider, environ={}, work_parent=tmp_path / "work")  # type: ignore[arg-type]
        assert missing.check() == AIStatus.CLI_MISSING
        with pytest.raises(ConnectorError) as info:
            _complete(missing, _prompt(tmp_path))
        assert info.value.code == AIStatus.CLI_MISSING
        configured = CliConnector(
            provider,  # type: ignore[arg-type]
            cli_path=str(tmp_path / "nao-existe.exe"),
            environ={},
            work_parent=tmp_path / "work",
        )
        assert configured.check() == AIStatus.CLI_MISSING

    # Fora do Windows (regra 8).
    monkeypatch.setattr(conn, "_is_windows", lambda: False)
    fake = _fake(tmp_path, "claude")
    connector = _connector(tmp_path, "claude", fake)
    assert connector.check() == AIStatus.CLI_MISSING
    assert _error(connector, _prompt(tmp_path)).code == AIStatus.CLI_MISSING
    assert fake.records() == []
    assert list((tmp_path / "work").iterdir()) == []


def test_check_deadline_is_10_seconds(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`check()` da ate 10 s para versao e login juntos (4.4)."""
    left: list[float] = []
    original = conn._process.run_isolated

    def spy(argv: list[str], **kwargs: object) -> object:
        left.append(float(kwargs["deadline"]) - time.monotonic())  # type: ignore[arg-type]
        return original(argv, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(conn._process, "run_isolated", spy)
    started = time.monotonic()
    fake = _fake(tmp_path, "claude")
    assert _connector(tmp_path, "claude", fake).check() == AIStatus.CONNECTED
    assert len(left) == 2  # versao e login
    assert all(0.0 < value <= 10.0 for value in left), left
    assert left[0] > 10.0 - (time.monotonic() - started) - 0.5, left


def test_output_limits_map_to_codes(tmp_path: Path) -> None:
    """Regra 5: stdout acima de 1 MB e invalid_output; stderr enorme e drenado."""
    prompt = _prompt(tmp_path)
    fake = _fake(tmp_path, "claude", call={"stdout_repeat": 1_048_577})
    assert _error(_connector(tmp_path, "claude", fake), prompt).code == AIStatus.INVALID_OUTPUT
    fake = _fake(tmp_path, "claude", call={"stderr_repeat": 3_000_000, "exit": 1})
    assert _error(_connector(tmp_path, "claude", fake), prompt).code == AIStatus.UNAVAILABLE


def test_timeout_and_cancel_codes(tmp_path: Path) -> None:
    prompt = _prompt(tmp_path)
    fake = _fake(tmp_path, "claude", call={"hang": True})
    with pytest.raises(ConnectorError) as info:
        _complete(_connector(tmp_path, "claude", fake), prompt, seconds=4.0)
    assert info.value.code == AIStatus.TIMEOUT

    def cancelled() -> bool:
        return "call" in fake.kinds()

    fake = _fake(tmp_path, "claude", call={"hang": True})
    with pytest.raises(AiCancelledError) as cancel_info:
        _connector(tmp_path, "claude", fake).complete(
            prompt, deadline=time.monotonic() + 60, cancelled=cancelled
        )
    assert cancel_info.value.__context__ is None
    assert list((tmp_path / "work").iterdir()) == []


def test_build_connector_uses_settings(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        ai_claude_cli_path=str(tmp_path / "claude.exe"),
        ai_claude_model="modelo-a",
        ai_codex_cli_path=str(tmp_path / "codex.exe"),
        ai_chatgpt_model="  ",
    )
    claude = build_connector("claude", settings)
    assert claude.provider == "claude"
    assert claude._cli_path == str(tmp_path / "claude.exe")
    assert claude._model == "modelo-a"
    assert claude._allow_untested is False
    codex = build_connector("chatgpt", settings, allow_untested_version=True)
    assert codex._cli_path == str(tmp_path / "codex.exe")
    assert codex._model is None
    assert codex._allow_untested is True
    assert repr(codex) == "CliConnector(provider='chatgpt')"


@pytest.mark.parametrize(("provider", "version"), [("claude", "2.1.332"), ("chatgpt", "0.180.0")])
def test_experimental_version_must_match_exactly(tmp_path, provider, version):
    from cras_atas.services.ai.contracts import EXPERIMENTAL_INSTRUCTION_PATH, EXPERIMENTAL_PROFILES

    response = ({"stdout": _claude_result(structured_output={})} if provider == "claude"
                else {"lines": _codex_lines(_agent_message("{}"))})
    fake = _fake(tmp_path, provider, version={"stdout": version}, call=response)
    connector = _connector(tmp_path, provider, fake, profile=EXPERIMENTAL_PROFILES[provider],
                           allow_untested_version=True)
    prompt = MinutesPrompt(EXPERIMENTAL_INSTRUCTION_PATH, "{}", SCHEMA)
    assert connector.check() == AIStatus.CONNECTED
    assert _complete(connector, prompt) == "{}"
    for output in ["2.1.331", "2.1.333", "0.180.1", version+".1", version+"-beta.1", "", "abc"]:
        fake.set(version={"stdout": output})
        assert connector.check() == AIStatus.CLI_UNSUPPORTED
        assert _error(connector, prompt).code == AIStatus.CLI_UNSUPPORTED
    fake.set(version={"stdout": version, "exit": 1})
    assert _error(connector, prompt).code == AIStatus.CLI_UNSUPPORTED
    fake.set(version={"stdout": version})
    with pytest.raises(ConnectorError) as expired:
        connector.complete(prompt, deadline=time.monotonic() - 1, cancelled=lambda: False)
    assert expired.value.code == AIStatus.TIMEOUT
    assert fake.kinds().count("call") == 1


@pytest.mark.parametrize("provider", ["claude", "chatgpt"])
def test_instruction_change_after_preflight_blocks_send(tmp_path, provider, monkeypatch):
    from cras_atas.services.ai.contracts import EXPERIMENTAL_INSTRUCTION_PATH, EXPERIMENTAL_PROFILES

    profile = EXPERIMENTAL_PROFILES[provider]
    fake = _fake(tmp_path, provider, version={"stdout": profile.exact_version})
    connector = _connector(tmp_path, provider, fake, profile=profile)
    prompt = _prompt(tmp_path)
    prompt.instruction_path.write_bytes(EXPERIMENTAL_INSTRUCTION_PATH.read_bytes())
    preflight = connector._preflight

    def change_after_check(*args):
        preflight(*args)
        prompt.instruction_path.write_bytes(b"alterada")

    monkeypatch.setattr(connector, "_preflight", change_after_check)
    assert _error(connector, prompt).code == AIStatus.UNAVAILABLE
    assert "call" not in fake.kinds()
