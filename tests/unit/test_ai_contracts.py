"""Fatia K1 da ata com IA: contratos (plano 4.1 e 4.2), banco (4.3) e rollback (7.2).

Tudo com dado ficticio e banco temporario. Nenhum CLI, conta ou provedor e chamado.
"""

from __future__ import annotations

import dataclasses
import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, get_args

import pytest
import scripts.rollback_ai_minutes as rollback_script
from pydantic import ValidationError
from scripts.rollback_ai_minutes import backup_path_for
from scripts.rollback_ai_minutes import main as rollback_main

from cras_atas.config import Settings
from cras_atas.db import (
    AI_SCHEMA_SQL,
    SCHEMA_SQL,
    TABLES,
    AiEpochChangedError,
    Database,
    MinutesChangedError,
)
from cras_atas.schemas import (
    AI_HTTP_ERRORS,
    AI_STATUS_TEXTS,
    AIAvailability,
    AIStatus,
    ErrorCode,
    HealthResponse,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesProvider,
    MinutesRegenerateRequest,
    MinutesRegenerateResponse,
    SpeakerUpdateItem,
)
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    PROVIDER_PROFILES,
    AiBusyError,
    AiCancelledError,
    AIProvider,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
    resolve_cli_path,
)

MakeMeeting = Callable[..., MeetingSummaryOut]

STATUS_TEXTS = {
    "cli_missing": "O programa oficial não foi encontrado neste PC.",
    "cli_unsupported": "A versão instalada precisa ser verificada antes do uso.",
    "not_logged_in": "Falta entrar na conta, no PC.",
    "session_expired": "A sessão expirou. Entre de novo no PC.",
    "auth_method_mismatch": "O PC está usando outra forma de acesso, diferente da escolhida.",
    "usage_limit": "O limite de uso da conta foi atingido.",
    "refused": "O provedor recusou o pedido.",
    "timeout": "A IA demorou demais.",
    "unavailable": "O serviço está fora do ar no momento.",
    "network": "O PC está sem conexão com o provedor.",
    "invalid_output": "A resposta da IA não passou na conferência.",
    "input_too_large": "A reunião é longa demais para a IA.",
    "turned_off": "A IA foi desligada durante a geração.",
}

HTTP_ERRORS = {
    "ai_pc_only": (403, "Faça isso no PC, com o app aberto em 127.0.0.1."),
    "ai_consent_required": (409, "Confirme o aviso e a opção de treino para ligar."),
    "ai_not_available": (409, "Ainda não disponível."),
    "ai_managed_by_env": (409, "Definido no arquivo de configuração do PC."),
    "ai_busy": (409, "A IA já está em uso. Tente de novo em instantes."),
    "ai_not_connected": (
        409,
        "Nenhuma IA está conectada. Conecte uma em Ajustes para gerar a ata.",
    ),
    "minutes_changed": (
        409,
        "A reunião mudou enquanto a ata era gerada. Nada foi substituído.",
    ),
    "ai_test_too_soon": (429, "Espere 30 segundos para testar de novo."),
    "ai_already_connected": (409, "Já há uma conta conectada. Para trocar, saia no PC."),
    "ai_login_in_progress": (409, "Já há um login em andamento."),
    "ai_login_disabled": (409, "O login do Claude pelo app está desligado neste PC."),
    "ai_login_not_pending": (409, "Este login não está mais esperando um código."),
    "ai_model_invalid": (400, "Este modelo não está na lista. Atualize a tela."),
}

BASE_MINUTES_COLUMNS = [
    "meeting_id", "provider", "summary", "topics_decisions_json", "action_items_json",
    "is_edited", "updated_at",
]


def _minutes(provider: MinutesProvider, summary: str, **extra: Any) -> MinutesOut:
    return MinutesOut(provider=provider, summary=summary, **extra)


def _save(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    minutes: MinutesOut | None = None,
) -> MeetingSummaryOut:
    meeting = make_meeting()
    data = dict(pipeline_data)
    # Cada reuniao ganha trechos com id proprio: o id do trecho e unico no banco todo.
    data["segments"] = [seg.model_copy(update={"id": f"{meeting.id}-{seg.seq_index}"})
                        for seg in pipeline_data["segments"]]
    if minutes is not None:
        data["minutes"] = minutes
    assert db.save_pipeline_result(meeting.id, **data)
    assert db.update_meeting_status(meeting.id, "completed", 100, duration_sec=11.0)
    return meeting


def _rows(db_path: Path, sql: str, *params: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(db_path)
    try:
        return [tuple(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


# --- Primeira abertura (CA-ATA-01) -----------------------------------------------------------


def test_first_open_has_no_active_provider(db: Database) -> None:
    settings = db.get_ai_settings()
    assert settings.active_provider is None
    assert settings.epoch == 0
    assert settings.consent_version is None
    # Ler o padrao nunca cria linha.
    assert _rows(db.db_path, "SELECT COUNT(*) FROM ai_settings") == [(0,)]
    assert db.get_ai_provider_statuses() == {}
    assert all(p.availability is AIAvailability.NOT_EVALUATED for p in PROVIDER_PROFILES.values())
    defaults = Settings(_env_file=None)
    assert defaults.ai_timeout_sec == 180
    assert defaults.ai_claude_cli_path == defaults.ai_codex_cli_path == ""
    assert defaults.ai_claude_model == defaults.ai_chatgpt_model == ""


# --- Contratos (plano 4.1 e 4.2) -------------------------------------------------------------


def test_provider_profiles_are_locked_and_not_evaluated() -> None:
    assert set(get_args(AIProvider)) == {"claude", "chatgpt"}
    assert AI_CONSENT_VERSION == "2026-12"
    assert dict(PROVIDER_PROFILES) == {
        "claude": ProviderProfile(AIAvailability.NOT_EVALUATED, (2, 1, 259), (2, 2, 0), None),
        "chatgpt": ProviderProfile(AIAvailability.NOT_EVALUATED, None, None, None),
    }
    assert [f.name for f in dataclasses.fields(ProviderProfile)] == [
        "availability", "min_version", "below_version", "model",
    ]
    with pytest.raises(TypeError):
        PROVIDER_PROFILES["claude"] = PROVIDER_PROFILES["chatgpt"]  # type: ignore[index]
    with pytest.raises(dataclasses.FrozenInstanceError):
        PROVIDER_PROFILES["claude"].availability = AIAvailability.READY  # type: ignore[misc]


def test_status_codes_and_texts_match_plan() -> None:
    assert {s.value for s in AIStatus} == {"unknown", "connected", *STATUS_TEXTS}
    assert {s.value for s in AIAvailability} == {"ready", "not_evaluated", "experimental"}
    assert {str(k): v for k, v in AI_STATUS_TEXTS.items()} == STATUS_TEXTS


def test_http_errors_match_plan() -> None:
    assert {str(k): v for k, v in AI_HTTP_ERRORS.items()} == HTTP_ERRORS
    assert {ErrorCode(code) for code in HTTP_ERRORS} == set(AI_HTTP_ERRORS)


def test_schemas_gain_optional_fields_with_safe_defaults() -> None:
    assert {"claude", "chatgpt"} <= {p.value for p in MinutesProvider}
    minutes = MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE)
    assert minutes.requested_provider is None
    assert minutes.fallback_reason is None
    assert MinutesRegenerateRequest().engine == "active"
    for engine in ("local", "claude"):
        with pytest.raises(ValidationError):
            MinutesRegenerateRequest.model_validate({"engine": engine})
    response = MinutesRegenerateResponse(minutes=minutes)
    assert response.outcome == "replaced"
    assert response.ai_error is None
    assert len(HealthResponse.model_fields) == 11


def test_ai_settings_validate_range_and_never_show_model() -> None:
    for value in (29, 601):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, ai_timeout_sec=value)
    assert Settings(_env_file=None, ai_timeout_sec=30).ai_timeout_sec == 30
    assert Settings(_env_file=None, ai_timeout_sec=600).ai_timeout_sec == 600
    bait = "modelo-isca-" + "k1" * 4
    configured = Settings(_env_file=None, ai_claude_model=bait, ai_chatgpt_model=bait)
    assert configured.ai_claude_model == bait
    assert bait not in repr(configured)
    assert bait not in str(configured)


def test_connector_error_carries_only_code() -> None:
    def _fail() -> None:
        try:
            raise OSError("texto do CLI que nunca pode vazar")
        except OSError:
            raise ConnectorError(AIStatus.TIMEOUT) from None

    with pytest.raises(ConnectorError) as caught:
        _fail()
    error = caught.value
    assert error.code is AIStatus.TIMEOUT
    assert error.args == ("timeout",)
    assert error.__cause__ is None
    assert error.__suppress_context__ is True
    assert issubclass(AiBusyError, Exception)
    assert issubclass(AiCancelledError, Exception)
    prompt = MinutesPrompt(Path("instrucao.md"), "{}", {"type": "object"})
    with pytest.raises(dataclasses.FrozenInstanceError):
        prompt.data_json = "outro"  # type: ignore[misc]


def test_cli_path_resolution_follows_plan(tmp_path: Path) -> None:
    def _exe(folder: Path, name: str) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        path.write_bytes(b"")
        return path

    only_scripts = tmp_path / "scripts-only"
    _exe(only_scripts, "claude.cmd")
    _exe(only_scripts, "claude.ps1")
    in_path = _exe(tmp_path / "bin", "claude.exe")
    # O teste roda com o diretorio atual em tmp_path: um claude.exe aqui nunca vale.
    _exe(Path.cwd(), "claude.exe")
    _exe(Path.cwd(), "codex.exe")

    env = {"PATH": f".{os.pathsep}relativo{os.pathsep}{only_scripts}"}
    assert resolve_cli_path("claude", "", environ=env) is None
    assert resolve_cli_path("chatgpt", "", environ=env) is None

    env = {"PATH": f".{os.pathsep}{only_scripts}{os.pathsep}{in_path.parent}"}
    assert resolve_cli_path("claude", "", environ=env) == in_path

    home = tmp_path / "perfil"
    official_claude = _exe(home / ".local" / "bin", "claude.exe")
    local = tmp_path / "local"
    official_codex = _exe(local / "Programs" / "OpenAI" / "Codex" / "bin", "codex.exe")
    env = {"PATH": "", "USERPROFILE": str(home), "LOCALAPPDATA": str(local)}
    assert resolve_cli_path("claude", "", environ=env) == official_claude
    assert resolve_cli_path("chatgpt", "", environ=env) == official_codex
    # Base relativa nunca vale.
    assert resolve_cli_path("claude", "", environ={"USERPROFILE": "perfil"}) is None

    # Preenchido: absoluto, existente e .exe; senao None (cli_missing), sem cair na busca.
    assert resolve_cli_path("claude", str(in_path), environ=env) == in_path
    assert resolve_cli_path("claude", "claude.exe", environ=env) is None
    assert resolve_cli_path("claude", str(only_scripts / "claude.cmd"), environ=env) is None
    assert resolve_cli_path("claude", str(tmp_path / "nao-existe.exe"), environ=env) is None
    assert resolve_cli_path("claude", str(tmp_path / "bin"), environ=env) is None




# --- Banco (plano 4.3) -----------------------------------------------------------------------


def _base_schema() -> str:
    """Esquema da base (antes da K1): `minutes` sem as duas colunas e sem tabelas de IA."""
    lines = SCHEMA_SQL.splitlines()
    kept = [
        line for line in lines
        if "requested_provider" not in line
        and "fallback_reason" not in line
        and "provider_experimental" not in line
        and "minutes_skip_reason" not in line
        and "from_previous_transcript" not in line
        and "model_requested" not in line
        and "model_reported" not in line
        and "model_stamp" not in line
        and "minutes_skip_model" not in line
    ]
    # "requested_provider" tambem tira `meetings.minutes_requested_provider` (D14).
    assert len(kept) == len(lines) - 10
    base = "\n".join(kept)
    unseen = "    result_unseen INTEGER NOT NULL DEFAULT 0,\n);"
    assert unseen in base
    base = base.replace(unseen, "    result_unseen INTEGER NOT NULL DEFAULT 0\n);", 1)
    marker = "    is_edited INTEGER NOT NULL DEFAULT 0,\n    updated_at TEXT NOT NULL,\n);"
    assert marker in base
    base = base.replace(
        marker, "    is_edited INTEGER NOT NULL DEFAULT 0,\n    updated_at TEXT NOT NULL\n);", 1
    )
    assert "ai_settings" not in base
    return base


def test_migration_is_additive_and_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "base" / "cras_atas.sqlite3"
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(_base_schema())
        assert [r[1] for r in conn.execute("PRAGMA table_info(minutes)")] == BASE_MINUTES_COLUMNS
        conn.execute(
            "INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,"
            " status, progress_pct, created_at, updated_at) VALUES ('base-1', 'Reuniao ficticia',"
            " 'upload', 'x.webm', 'audio/webm', 10, 'completed', 100,"
            " '2026-12-01T10:00:00-03:00', '2026-12-01T10:05:00-03:00')"
        )
        conn.execute(
            "INSERT INTO speakers (id, meeting_id, speaker_key, default_label, display_name)"
            " VALUES ('sp-1', 'base-1', 'SPEAKER_01', 'Falante 1', 'Pessoa Ficticia')"
        )
        conn.execute(
            "INSERT INTO minutes (meeting_id, provider, summary, topics_decisions_json,"
            " action_items_json, is_edited, updated_at) VALUES ('base-1', 'local_extractive',"
            " 'Resumo editado à mão: ação e decisão.', '[]', '[]', 1,"
            " '2026-12-01T10:06:00-03:00')"
        )
        conn.commit()
        before = [tuple(r) for r in conn.execute("SELECT * FROM minutes")]
    finally:
        conn.close()

    database = Database(db_path)
    database.init_db()
    database.init_db()

    with database.connect() as conn:
        columns = [r["name"] for r in conn.execute("PRAGMA table_info(minutes)").fetchall()]
        assert columns == [
            *BASE_MINUTES_COLUMNS,
            "requested_provider",
            "fallback_reason",
            "provider_experimental",
            "from_previous_transcript",
            "model_requested",
            "model_reported",
            "model_stamp",
        ]
        after = [tuple(r) for r in conn.execute("SELECT * FROM minutes").fetchall()]
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("SELECT COUNT(*) FROM ai_settings").fetchone()[0] == 0
    assert [row[:7] for row in after] == before
    assert [row[7:] for row in after] == [(None, None, 0, 0, None, None, None)]
    assert {"ai_settings", "ai_provider_status"} <= tables
    assert "ai_settings" not in TABLES and "ai_provider_status" not in TABLES

    detail = database.get_meeting_detail("base-1")
    assert detail is not None and detail.minutes is not None
    assert detail.minutes.summary == "Resumo editado à mão: ação e decisão."
    assert detail.minutes.is_edited is True
    assert detail.minutes.requested_provider is None
    assert detail.minutes.fallback_reason is None
    assert database.get_ai_settings().active_provider is None


def test_ai_tables_use_exact_d6_ddl(db: Database) -> None:
    with db.connect() as conn:
        settings_cols = [
            (r["name"], r["type"], r["notnull"], r["dflt_value"], r["pk"])
            for r in conn.execute("PRAGMA table_info(ai_settings)").fetchall()
        ]
        status_cols = [
            (r["name"], r["type"], r["notnull"], r["pk"])
            for r in conn.execute("PRAGMA table_info(ai_provider_status)").fetchall()
        ]
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO ai_settings (id, updated_at) VALUES (2, 'x')")
    assert settings_cols == [
        ("id", "INTEGER", 0, None, 1),
        ("active_provider", "TEXT", 0, None, 0),
        ("consent_version", "TEXT", 0, None, 0),
        ("consent_at", "TEXT", 0, None, 0),
        ("training_checked_at", "TEXT", 0, None, 0),
        ("epoch", "INTEGER", 1, "0", 0),
        ("updated_at", "TEXT", 1, None, 0),
        ("consent_origin", "TEXT", 0, None, 0),  # D11: aditiva, no fim
    ]
    assert status_cols == [
        ("provider", "TEXT", 0, 1),
        ("status", "TEXT", 1, 0),
        ("checked_at", "TEXT", 1, 0),
    ]
    assert "CREATE TABLE IF NOT EXISTS ai_settings" in AI_SCHEMA_SQL


def test_turn_on_and_off_move_epoch(db: Database) -> None:
    assert db.turn_off_ai() == 0
    assert _rows(db.db_path, "SELECT COUNT(*) FROM ai_settings") == [(0,)]

    assert db.turn_on_ai("claude", AI_CONSENT_VERSION) == 1
    on = db.get_ai_settings()
    assert on.active_provider == "claude"
    assert on.consent_version == AI_CONSENT_VERSION
    assert on.consent_at and on.training_checked_at and on.updated_at
    assert on.epoch == 1

    assert db.turn_off_ai() == 2
    off = db.get_ai_settings()
    assert off.active_provider is None
    assert off.epoch == 2
    # Ja desligada: nada muda.
    assert db.turn_off_ai() == 2
    assert db.get_ai_settings() == off

    assert db.turn_on_ai("chatgpt", AI_CONSENT_VERSION) == 3
    assert db.get_ai_settings().active_provider == "chatgpt"
    with pytest.raises(ValueError):
        db.turn_on_ai("outro", AI_CONSENT_VERSION)
    with pytest.raises(ValueError):
        db.turn_on_ai("claude", "")
    assert db.get_ai_settings().epoch == 3


def test_provider_status_keeps_only_code_and_time(db: Database) -> None:
    db.save_ai_provider_status("claude", AIStatus.NOT_LOGGED_IN)
    db.save_ai_provider_status("chatgpt", "cli_missing")
    db.save_ai_provider_status("claude", AIStatus.CONNECTED)
    statuses = db.get_ai_provider_statuses()
    assert {k: v.status for k, v in statuses.items()} == {
        "chatgpt": AIStatus.CLI_MISSING,
        "claude": AIStatus.CONNECTED,
    }
    assert all(v.checked_at for v in statuses.values())
    with pytest.raises(ValueError):
        db.save_ai_provider_status("claude", "texto livre do CLI")
    with pytest.raises(ValueError):
        db.save_ai_provider_status("outro", AIStatus.CONNECTED)


def test_fingerprint_tracks_minutes_status_and_names(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    assert db.get_minutes_fingerprint("nao-existe") is None
    empty = make_meeting()
    assert db.get_minutes_fingerprint(empty.id) is not None

    meeting = _save(db, make_meeting, pipeline_data)
    first = db.get_minutes_fingerprint(meeting.id)
    assert first is not None and len(first) == 64
    assert db.get_minutes_fingerprint(meeting.id) == first

    db.update_minutes(meeting.id, MinutesPatchRequest(summary="Resumo ficticio editado."))
    edited = db.get_minutes_fingerprint(meeting.id)
    assert edited != first

    db.update_speakers_and_propagate(
        meeting.id, [SpeakerUpdateItem(speaker_key="SPEAKER_02", display_name="Pessoa B")]
    )
    renamed = db.get_minutes_fingerprint(meeting.id)
    assert renamed not in {first, edited}

    db.update_meeting_status(meeting.id, "failed", 100)
    assert db.get_minutes_fingerprint(meeting.id) not in {first, edited, renamed}


class _WriteMidRead:
    """Conexao que dispara uma escrita de outra conexao logo depois do primeiro SELECT."""

    def __init__(self, conn: sqlite3.Connection, write: Callable[[], None]) -> None:
        self._conn = conn
        self._write = write
        self.fired = False

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)

    def execute(self, sql: str, *args: Any) -> sqlite3.Cursor:
        cur = self._conn.execute(sql, *args)
        if not self.fired and sql.startswith("SELECT status FROM meetings"):
            self.fired = True
            self._write()
        return cur


def test_fingerprint_reads_one_snapshot(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    meeting = _save(db, make_meeting, pipeline_data)
    before = db.get_minutes_fingerprint(meeting.id)

    def concurrent_edit() -> None:
        other = sqlite3.connect(db.db_path, timeout=5.0, isolation_level=None)
        try:
            other.execute(
                "UPDATE minutes SET summary = ? WHERE meeting_id = ?",
                ("Resumo ficticio gravado no meio da leitura.", meeting.id),
            )
        finally:
            other.close()

    original = Database.connect
    proxies: list[_WriteMidRead] = []

    @contextmanager
    def connect_with_write(self: Database) -> Iterator[Any]:
        with original(self) as conn:
            proxy = _WriteMidRead(conn, concurrent_edit)
            proxies.append(proxy)
            yield proxy

    monkeypatch.setattr(Database, "connect", connect_with_write)
    during = db.get_minutes_fingerprint(meeting.id)
    monkeypatch.undo()

    assert proxies and proxies[0].fired
    # A escrita entrou depois do primeiro SELECT: o snapshot ainda e o de antes.
    assert during == before
    assert db.get_minutes_fingerprint(meeting.id) != before
    assert _rows(db.db_path, "SELECT summary FROM minutes WHERE meeting_id = ?", meeting.id) == [
        ("Resumo ficticio gravado no meio da leitura.",)
    ]


def test_fingerprint_needs_open_transaction_and_write_does_not_nest(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    meeting = _save(db, make_meeting, pipeline_data)
    with db.connect() as conn, pytest.raises(RuntimeError):
        Database._fingerprint(conn, meeting.id)
    # Na gravacao a conferencia roda dentro da transacao de `replace_minutes`, sem outra.
    fresh = db.get_minutes_fingerprint(meeting.id)
    replaced = db.replace_minutes(
        meeting.id, _minutes(MinutesProvider.CHATGPT, "Ata ficticia"), expected_fingerprint=fresh
    )
    assert replaced is not None and replaced.provider is MinutesProvider.CHATGPT


def test_replace_minutes_refuses_when_fingerprint_changed(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    meeting = _save(db, make_meeting, pipeline_data)
    stale = db.get_minutes_fingerprint(meeting.id)
    assert stale is not None
    db.update_minutes(meeting.id, MinutesPatchRequest(summary="Texto editado à mão."))
    before = _rows(db.db_path, "SELECT * FROM minutes")

    with pytest.raises(MinutesChangedError):
        db.replace_minutes(
            meeting.id,
            _minutes(MinutesProvider.CLAUDE, "Ata nova"),
            expected_fingerprint=stale,
        )
    assert _rows(db.db_path, "SELECT * FROM minutes") == before
    assert MinutesChangedError.code == "minutes_changed"

    fresh = db.get_minutes_fingerprint(meeting.id)
    replaced = db.replace_minutes(
        meeting.id, _minutes(MinutesProvider.CLAUDE, "Ata nova"), expected_fingerprint=fresh
    )
    assert replaced is not None
    assert replaced.provider is MinutesProvider.CLAUDE
    assert replaced.is_edited is False


def test_replace_minutes_refuses_when_ai_epoch_changed(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    meeting = _save(db, make_meeting, pipeline_data)
    epoch = db.turn_on_ai("claude", AI_CONSENT_VERSION)
    fingerprint = db.get_minutes_fingerprint(meeting.id)
    db.turn_off_ai()
    before = _rows(db.db_path, "SELECT * FROM minutes")

    with pytest.raises(AiEpochChangedError):
        db.replace_minutes(
            meeting.id,
            _minutes(MinutesProvider.CLAUDE, "Ata nova"),
            expected_fingerprint=fingerprint,
            expected_ai_epoch=epoch,
        )
    assert _rows(db.db_path, "SELECT * FROM minutes") == before
    assert db.replace_minutes("nao-existe", _minutes(MinutesProvider.CLAUDE, "x")) is None


def test_save_pipeline_result_refuses_when_ai_epoch_changed(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    meeting = make_meeting()
    epoch = db.get_ai_settings().epoch
    db.turn_on_ai("chatgpt", AI_CONSENT_VERSION)

    with pytest.raises(AiEpochChangedError):
        db.save_pipeline_result(meeting.id, **pipeline_data, expected_ai_epoch=epoch)
    counts = db.count_rows(meeting.id)
    assert counts["minutes"] == counts["segments"] == counts["speakers"] == 0

    current = db.get_ai_settings().epoch
    assert db.save_pipeline_result(meeting.id, **pipeline_data, expected_ai_epoch=current)
    assert db.count_rows(meeting.id)["minutes"] == 1


def test_minutes_columns_round_trip_and_edit_keeps_engine(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    fallback = pipeline_data["minutes"].model_copy(
        update={
            "requested_provider": MinutesProvider.CLAUDE,
            "fallback_reason": AIStatus.USAGE_LIMIT,
        }
    )
    meeting = _save(db, make_meeting, pipeline_data, fallback)
    detail = db.get_meeting_detail(meeting.id)
    assert detail is not None and detail.minutes is not None
    assert detail.minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE
    assert detail.minutes.requested_provider is MinutesProvider.CLAUDE
    assert detail.minutes.fallback_reason is AIStatus.USAGE_LIMIT

    patched = db.update_minutes(meeting.id, MinutesPatchRequest(summary="Resumo editado."))
    assert patched is not None and patched.minutes is not None
    assert patched.minutes.is_edited is True
    assert patched.minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE
    assert patched.minutes.requested_provider is MinutesProvider.CLAUDE
    assert patched.minutes.fallback_reason is AIStatus.USAGE_LIMIT

    renamed = db.update_speakers_and_propagate(
        meeting.id, [SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="Pessoa A")]
    )
    assert renamed is not None and renamed.minutes is not None
    assert renamed.minutes.fallback_reason is AIStatus.USAGE_LIMIT

    by_ai = db.replace_minutes(meeting.id, _minutes(MinutesProvider.CHATGPT, "Ata da IA"))
    assert by_ai is not None
    assert by_ai.provider is MinutesProvider.CHATGPT
    assert by_ai.requested_provider is None
    assert by_ai.fallback_reason is None


def test_hard_delete_does_not_touch_ai_tables(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    db.turn_on_ai("claude", AI_CONSENT_VERSION)
    db.save_ai_provider_status("claude", AIStatus.CONNECTED)
    deleted, _ = db.delete_meeting_hard(completed_meeting.id)
    assert deleted
    assert db.get_ai_settings().active_provider == "claude"
    assert set(db.get_ai_provider_statuses()) == {"claude"}


# --- Rollback do banco (plano 7.2) -----------------------------------------------------------


def _rollback_fixture(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> dict[str, str]:
    ids: dict[str, str] = {}
    for provider in MinutesProvider:
        meeting = _save(
            db, make_meeting, pipeline_data, _minutes(provider, f"Ata ficticia {provider.value}")
        )
        ids[provider.value] = meeting.id
    db.update_minutes(ids["claude"], MinutesPatchRequest(summary="Ata ficticia editada."))
    return ids


def test_rollback_script_copies_then_rewrites_provider(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    ids = _rollback_fixture(db, make_meeting, pipeline_data)
    before = dict(_rows(db.db_path, "SELECT meeting_id, provider FROM minutes"))
    texts = _rows(db.db_path, "SELECT meeting_id, summary, is_edited FROM minutes ORDER BY 1")

    assert rollback_main(["--db", str(db.db_path)]) == 0
    out = capsys.readouterr().out
    assert "Atas trocadas para openai_compatible: 2" in out
    assert "APAGUE" in out

    copies = list(db.db_path.parent.glob("cras_atas.antes-rollback-*.sqlite3"))
    assert len(copies) == 1
    # A copia foi feita antes da troca: guarda os provedores originais.
    assert dict(_rows(copies[0], "SELECT meeting_id, provider FROM minutes")) == before

    after = dict(_rows(db.db_path, "SELECT meeting_id, provider FROM minutes"))
    assert after[ids["claude"]] == after[ids["chatgpt"]] == "openai_compatible"
    assert after[ids["local_extractive"]] == "local_extractive"
    assert after[ids["openai_compatible"]] == "openai_compatible"
    assert "local_extractive" not in {after[ids["claude"]], after[ids["chatgpt"]]}
    assert (
        _rows(db.db_path, "SELECT meeting_id, summary, is_edited FROM minutes ORDER BY 1")
        == texts
    )
    assert _rows(db.db_path, "PRAGMA integrity_check") == [("ok",)]
    # Nada de DROP: colunas e tabelas novas continuam.
    assert _rows(db.db_path, "SELECT COUNT(*) FROM ai_settings") == [(0,)]
    edited = db.get_meeting_detail(ids["claude"])
    assert edited is not None and edited.minutes is not None
    assert edited.minutes.summary == "Ata ficticia editada."
    assert edited.minutes.is_edited is True


def test_rollback_script_refuses_when_database_is_in_use(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _rollback_fixture(db, make_meeting, pipeline_data)
    before = _rows(db.db_path, "SELECT * FROM minutes ORDER BY meeting_id")
    with db.connect() as busy:
        busy.execute("BEGIN")
        busy.execute("SELECT COUNT(*) FROM minutes").fetchall()
        assert rollback_main(["--db", str(db.db_path)]) == 3
        busy.execute("COMMIT")
    assert "em uso" in capsys.readouterr().err
    assert list(db.db_path.parent.glob("*antes-rollback*")) == []
    assert _rows(db.db_path, "SELECT * FROM minutes ORDER BY meeting_id") == before


def test_rollback_script_rejects_missing_database(tmp_path: Path) -> None:
    assert rollback_main(["--db", str(tmp_path / "nao-existe.sqlite3")]) == 2
    name = backup_path_for(tmp_path / "cras_atas.sqlite3", datetime(2026, 12, 23, 9, 8, 7)).name
    assert name == "cras_atas.antes-rollback-20261223-090807.sqlite3"


def test_rollback_script_says_it_does_not_detect_idle_app(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    doc = rollback_script.__doc__ or ""
    assert "NAO detecta o app aberto e parado" in doc
    assert "FECHE O APP ANTES" in doc
    _rollback_fixture(db, make_meeting, pipeline_data)
    # O app aberto e parado nao segura conexao: o script roda. Por isso o aviso na saida.
    assert rollback_main(["--db", str(db.db_path)]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[0] == rollback_script.CLOSE_APP_NOTICE
    assert "NAO detecta o app aberto e parado" in out
    assert "Feche o app antes" in out


def test_rollback_script_prints_copy_path_before_rewriting(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _rollback_fixture(db, make_meeting, pipeline_data)
    assert rollback_main(["--db", str(db.db_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    (copy,) = db.db_path.parent.glob("cras_atas.antes-rollback-*.sqlite3")
    copy_line = lines.index(f"Copia de seguranca conferida: {copy}")
    count_line = next(i for i, line in enumerate(lines) if line.startswith("Atas trocadas"))
    assert copy_line < count_line


def _assert_no_traceback(err: str) -> None:
    assert "Traceback" not in err
    for name in ("OperationalError", "DatabaseError", "IntegrityError"):
        assert name not in err


def test_rollback_script_rejects_file_that_is_not_a_database(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = tmp_path / "cras_atas.sqlite3"
    fake.write_bytes(b"isto nao e um banco ficticio " * 64)
    code = rollback_main(["--db", str(fake)])
    err = capsys.readouterr().err
    assert code == rollback_script.EXIT_DB_ERROR
    assert "Nada foi alterado" in err
    _assert_no_traceback(err)
    assert list(tmp_path.glob("*antes-rollback*")) == []
    assert fake.read_bytes() == b"isto nao e um banco ficticio " * 64


def test_rollback_script_reports_copy_when_minutes_table_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db_path = tmp_path / "cras_atas.sqlite3"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE meetings (id TEXT PRIMARY KEY)")
    conn.execute("INSERT INTO meetings VALUES ('reuniao-ficticia')")
    conn.commit()
    conn.close()

    code = rollback_main(["--db", str(db_path)])
    captured = capsys.readouterr()
    (copy,) = tmp_path.glob("cras_atas.antes-rollback-*.sqlite3")
    assert code == rollback_script.EXIT_DB_ERROR
    assert f"Copia de seguranca conferida: {copy}" in captured.out
    assert str(copy) in captured.err
    assert "APAGUE" in captured.err
    _assert_no_traceback(captured.err)
    assert _rows(db_path, "SELECT id FROM meetings") == [("reuniao-ficticia",)]


def test_rollback_script_reports_copy_when_update_fails(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
) -> None:
    _rollback_fixture(db, make_meeting, pipeline_data)
    conn = sqlite3.connect(db.db_path)
    conn.execute(
        "CREATE TRIGGER trava_ficticia BEFORE UPDATE ON minutes "
        "BEGIN SELECT RAISE(ABORT, 'troca recusada no teste'); END"
    )
    conn.commit()
    conn.close()
    before = _rows(db.db_path, "SELECT * FROM minutes ORDER BY meeting_id")

    code = rollback_main(["--db", str(db.db_path)])
    err = capsys.readouterr().err
    (copy,) = db.db_path.parent.glob("cras_atas.antes-rollback-*.sqlite3")
    assert code == rollback_script.EXIT_DB_ERROR
    assert "troca recusada no teste" in err
    assert str(copy) in err and "APAGUE" in err
    _assert_no_traceback(err)
    # A transacao foi desfeita: nada mudou.
    assert _rows(db.db_path, "SELECT * FROM minutes ORDER BY meeting_id") == before


def test_rollback_script_existing_copy_message_has_path_and_warning(
    db: Database,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    taken = db.db_path.with_name("cras_atas.antes-rollback-20261223-090807.sqlite3")
    taken.write_bytes(b"copia ficticia anterior")
    monkeypatch.setattr(rollback_script, "backup_path_for", lambda _db, _when: taken)

    assert rollback_main(["--db", str(db.db_path)]) == rollback_script.EXIT_USAGE
    err = capsys.readouterr().err
    assert str(taken) in err
    assert "ja existe" in err and "APAGUE" in err
    assert taken.read_bytes() == b"copia ficticia anterior"


def test_rollback_script_integrity_message_has_copy_path(
    db: Database,
    make_meeting: MakeMeeting,
    pipeline_data: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _rollback_fixture(db, make_meeting, pipeline_data)
    answers = iter([True, False])  # copia ok; banco reprovado depois da troca
    monkeypatch.setattr(rollback_script, "_integrity_ok", lambda _conn: next(answers))

    assert rollback_main(["--db", str(db.db_path)]) == rollback_script.EXIT_INTEGRITY
    err = capsys.readouterr().err
    (copy,) = db.db_path.parent.glob("cras_atas.antes-rollback-*.sqlite3")
    assert f"restaure a copia {copy}\n" in err
    assert "APAGUE" in err
    _assert_no_traceback(err)

def test_resolve_profiles_needs_flag_default_model_and_hash(tmp_path, monkeypatch):
    from cras_atas.services.ai import contracts, minutes_ai

    settings = Settings(_env_file=None)
    assert contracts.resolve_profiles(settings) is PROVIDER_PROFILES
    path = contracts.EXPERIMENTAL_INSTRUCTION_PATH
    assert path == minutes_ai.INSTRUCTION_PATH
    source = path.read_bytes().replace(b"\r\n", b"\n")
    copy = tmp_path / "ata.md"
    copy.write_bytes(source)
    assert contracts.instruction_sha256(copy) == contracts.EXPERIMENTAL_INSTRUCTION_SHA256
    copy.write_bytes(source.replace(b"\n", b"\r\n"))
    assert contracts.instruction_sha256(copy) == contracts.EXPERIMENTAL_INSTRUCTION_SHA256
    assert contracts.instruction_sha256(tmp_path / "ausente.md") is None
    monkeypatch.setattr(contracts, "EXPERIMENTAL_INSTRUCTION_PATH", copy)
    assert contracts.EXPERIMENTAL_PROFILES["claude"].exact_version == "2.1.332"
    assert contracts.EXPERIMENTAL_PROFILES["chatgpt"].exact_version == "0.180.0"
    assert all(
        profile.availability is AIAvailability.EXPERIMENTAL and profile.model is None
        for profile in contracts.EXPERIMENTAL_PROFILES.values()
    )
    settings.ai_experimental = True
    settings.ai_claude_model = "   "
    assert contracts.resolve_profiles(settings) == contracts.EXPERIMENTAL_PROFILES
    settings.ai_claude_model = "outro"
    resolved = contracts.resolve_profiles(settings)
    assert resolved["claude"] == PROVIDER_PROFILES["claude"]
    assert resolved["chatgpt"] == contracts.EXPERIMENTAL_PROFILES["chatgpt"]
    settings.ai_claude_model = ""
    settings.ai_chatgpt_model = " outro "
    resolved = contracts.resolve_profiles(settings)
    assert resolved["claude"] == contracts.EXPERIMENTAL_PROFILES["claude"]
    assert resolved["chatgpt"] == PROVIDER_PROFILES["chatgpt"]
    settings.ai_chatgpt_model = ""
    ready_base = {
        "claude": ProviderProfile(AIAvailability.READY, (2, 1, 259), (2, 2, 0), None),
        "chatgpt": PROVIDER_PROFILES["chatgpt"],
    }
    resolved = contracts.resolve_profiles(settings, ready_base)
    assert resolved["claude"] is ready_base["claude"]
    assert resolved["chatgpt"] == contracts.EXPERIMENTAL_PROFILES["chatgpt"]
    copy.write_bytes(b"alterado")
    assert contracts.resolve_profiles(settings) is PROVIDER_PROFILES


def test_experimental_minutes_round_trip(db, make_meeting, pipeline_data):
    marked = _minutes(MinutesProvider.CLAUDE, "Ata", provider_experimental=True)
    meeting = _save(db, make_meeting, pipeline_data, marked)
    assert db.get_meeting_detail(meeting.id).minutes.provider_experimental
    edited = db.update_minutes(meeting.id, MinutesPatchRequest(summary="Editada"))
    assert edited.minutes.provider_experimental
    assert db.replace_minutes(meeting.id, marked).provider_experimental
    with db.connect() as conn:
        conn.execute(
            "UPDATE minutes SET provider = 'local_extractive' WHERE meeting_id = ?",
            (meeting.id,),
        )
    assert not db.get_meeting_detail(meeting.id).minutes.provider_experimental
    legacy = _save(
        db, make_meeting, pipeline_data, _minutes(MinutesProvider.LOCAL_EXTRACTIVE, "Local")
    )
    assert not db.get_meeting_detail(legacy.id).minutes.provider_experimental
    fake_marked = _save(
        db, make_meeting, pipeline_data,
        _minutes(MinutesProvider.LOCAL_EXTRACTIVE, "Local", provider_experimental=True),
    )
    assert not db.get_meeting_detail(fake_marked.id).minutes.provider_experimental


# --- D11 (fatia R1): origem do aceite ----------------------------------------------------------


def test_consent_origin_is_added_and_keeps_choice(tmp_path: Path) -> None:
    path = tmp_path / "antigo" / "cras_atas.sqlite3"
    database = Database(path)
    database.init_db()
    database.turn_on_ai("claude", AI_CONSENT_VERSION)
    with database.connect() as conn:  # banco de antes da emenda
        conn.execute("ALTER TABLE ai_settings DROP COLUMN consent_origin")

    database.init_db()
    database.init_db()  # idempotente
    saved = database.get_ai_settings()
    assert (saved.active_provider, saved.epoch, saved.consent_origin) == ("claude", 1, None)
    assert saved.consent_at and saved.training_checked_at

    database.turn_on_ai("chatgpt", AI_CONSENT_VERSION, consent_origin="paired")
    assert database.get_ai_settings().consent_origin == "paired"
    database.turn_off_ai()
    assert database.get_ai_settings().consent_origin == "paired"  # desligar nao apaga
    database.turn_on_ai("claude", AI_CONSENT_VERSION)
    assert database.get_ai_settings().consent_origin == "pc"
