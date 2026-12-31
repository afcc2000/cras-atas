"""Persistencia SQLite local (`<data_dir>/db/cras_atas.sqlite3`) - contrato do plan.md, secao 2.

Garantias:
- Toda conexao aplica `foreign_keys=ON`, `journal_mode=WAL`, `secure_delete=ON` e
  `busy_timeout=5000`.
- Uma conexao curta por operacao (seguro para o worker em thread separada) e escrita com
  `BEGIN IMMEDIATE` (transacao unica por operacao de negocio).
- Exclusao definitiva LGPD: `DELETE` com cascata + `secure_delete` + `wal_checkpoint(TRUNCATE)`,
  sem residuo do texto apagado no arquivo do banco nem no WAL.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from cras_atas.schemas import (
    ACTIVE_STATUSES,
    ActionItem,
    AIStatus,
    AlignedSegmentData,
    AlignedSpeakerData,
    ASRProvider,
    JobStatus,
    MeetingDetailResponse,
    MeetingListResponse,
    MeetingSourceType,
    MeetingStatus,
    MeetingStatusOut,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesPatchResponse,
    SegmentOut,
    SpeakerOut,
    SpeakersPatchResponse,
    SpeakerUpdateItem,
    TopicDecisionItem,
    stage_label,
)
from cras_atas.services.ai.contracts import AI_PROVIDERS

PRAGMAS: tuple[str, ...] = (
    "PRAGMA foreign_keys = ON",
    "PRAGMA journal_mode = WAL",
    "PRAGMA secure_delete = ON",
    "PRAGMA busy_timeout = 5000",
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meetings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_type TEXT NOT NULL,
    audio_path TEXT NOT NULL,
    audio_mime TEXT NOT NULL,
    audio_bytes INTEGER NOT NULL,
    duration_sec REAL,
    expected_speakers INTEGER,
    consent_confirmed_at TEXT,
    status TEXT NOT NULL,
    progress_pct INTEGER NOT NULL DEFAULT 0,
    error_code TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    asr_provider TEXT NOT NULL DEFAULT 'faster_whisper',
    result_unseen INTEGER NOT NULL DEFAULT 0,
    minutes_requested_provider TEXT,
    minutes_skip_reason TEXT,
    minutes_skip_model TEXT
);
CREATE TABLE IF NOT EXISTS speakers (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    speaker_key TEXT NOT NULL,
    default_label TEXT NOT NULL,
    display_name TEXT NOT NULL,
    segment_count INTEGER NOT NULL DEFAULT 0,
    talk_time_sec REAL NOT NULL DEFAULT 0.0,
    UNIQUE(meeting_id, speaker_key)
);
CREATE TABLE IF NOT EXISTS segments (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    seq_index INTEGER NOT NULL,
    start_sec REAL NOT NULL,
    end_sec REAL NOT NULL,
    speaker_key TEXT NOT NULL,
    text TEXT NOT NULL,
    confidence REAL,
    UNIQUE(meeting_id, seq_index)
);
CREATE TABLE IF NOT EXISTS minutes (
    meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    summary TEXT NOT NULL,
    topics_decisions_json TEXT NOT NULL,
    action_items_json TEXT NOT NULL,
    is_edited INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    requested_provider TEXT,
    fallback_reason TEXT,
    provider_experimental INTEGER NOT NULL DEFAULT 0,
    from_previous_transcript INTEGER NOT NULL DEFAULT 0,
    model_requested TEXT,
    model_reported TEXT,
    model_stamp TEXT
);
CREATE TABLE IF NOT EXISTS processing_jobs (
    id TEXT PRIMARY KEY,
    meeting_id TEXT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    asr_model TEXT NOT NULL,
    diarization_model TEXT NOT NULL,
    duration_ms INTEGER,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_meetings_created_at ON meetings(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_segments_meeting_seq ON segments(meeting_id, seq_index);
CREATE INDEX IF NOT EXISTS idx_jobs_meeting_id ON processing_jobs(meeting_id);
"""

# Ata com IA (D6, ADR-0013). Configuracao do app, nao dado de reuniao: fica fora de `TABLES`
# e a exclusao definitiva nao a toca. Nunca guarda conta, e-mail, token ou texto do CLI.
AI_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS ai_settings (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  active_provider TEXT,
  consent_version TEXT,
  consent_at TEXT,
  training_checked_at TEXT,
  epoch INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_provider_status (
  provider TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  checked_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_model_choice (
  provider TEXT PRIMARY KEY,
  model TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
"""

# Colunas da ata com IA, sempre as duas ultimas de `minutes` (D6).
AI_MINUTES_COLUMNS: tuple[str, ...] = ("requested_provider", "fallback_reason")

# Toda leitura de `meetings` que vira `MeetingSummaryOut` leva `has_minutes`.
MEETING_COLUMNS = (
    "meetings.*, EXISTS(SELECT 1 FROM minutes m WHERE m.meeting_id = meetings.id) AS has_minutes"
)

TABLES: tuple[str, ...] = ("meetings", "speakers", "segments", "minutes", "processing_jobs")

SERVER_RESTARTED_MESSAGE = (
    "O servidor foi reiniciado durante o processamento. Toque em reprocessar para continuar."
)

# Estados que encerram um job; so neles `result_unseen` vale (RF-07).
_TERMINAL_STATUSES: frozenset[MeetingStatus] = frozenset(
    {MeetingStatus.COMPLETED, MeetingStatus.FAILED}
)

_BR_DATE = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?$")


class DatabaseError(Exception):
    """Erro de regra de negocio da camada de dados (mapeado para 4xx pelas rotas)."""

    code = "validation_error"


class UnknownSpeakerError(DatabaseError):
    code = "unknown_speaker"


class MinutesNotReadyError(DatabaseError):
    code = "minutes_not_ready"


class MinutesChangedError(DatabaseError):
    """A ata, o estado ou os nomes mudaram desde a leitura: nada foi substituido."""

    code = "minutes_changed"


class AiEpochChangedError(DatabaseError):
    """A IA foi ligada, desligada ou trocada durante a geracao: nada foi gravado."""

    code = "turned_off"


@dataclass(frozen=True, slots=True)
class AISettings:
    """Linha unica de `ai_settings`. Sem linha: IA desligada e `epoch = 0`."""

    active_provider: str | None = None
    consent_version: str | None = None
    consent_at: str | None = None
    training_checked_at: str | None = None
    epoch: int = 0
    updated_at: str | None = None
    consent_origin: str | None = None


@dataclass(frozen=True, slots=True)
class AIProviderStatusRecord:
    """So o codigo e a hora da ultima verificacao; nunca texto do CLI nem dado da conta."""

    status: AIStatus
    checked_at: str


def now_iso() -> str:
    """Horario local com offset (ISO-8601) - a busca por data usa o dia local do usuario."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def fold_text(value: str | None) -> str:
    """Normaliza para busca: sem acentos e sem diferenca de caixa."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _date_fragment(query: str) -> str | None:
    """Converte `dd/mm` ou `dd/mm/aaaa` em fragmento ISO (`-mm-dd` / `aaaa-mm-dd`)."""
    match = _BR_DATE.match(query.strip())
    if not match:
        return None
    day, month, year = int(match.group(1)), int(match.group(2)), match.group(3)
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    if year is None:
        return f"-{month:02d}-{day:02d}"
    full_year = int(year) + 2000 if len(year) == 2 else int(year)
    return f"{full_year:04d}-{month:02d}-{day:02d}"


def _replace_names(text: str, mapping: dict[str, str]) -> str:
    """Troca nomes antigos por novos em fronteira de palavra, numa unica passada."""
    if not text or not mapping:
        return text
    names = sorted(mapping, key=len, reverse=True)
    pattern = re.compile(r"(?<!\w)(" + "|".join(re.escape(n) for n in names) + r")(?!\w)")
    return pattern.sub(lambda m: mapping[m.group(1)], text)


class Database:
    """Acesso ao SQLite local. Thread-safe por usar uma conexao por operacao."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)

    # --- Infra ---------------------------------------------------------------------------

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Abre conexao com todos os pragmas obrigatorios e fecha ao sair."""
        conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        try:
            conn.row_factory = sqlite3.Row
            for pragma in PRAGMAS:
                conn.execute(pragma).fetchall()
            conn.create_function("cras_fold", 1, fold_text, deterministic=True)
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            else:
                conn.execute("COMMIT")

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            # Migracao aditiva e idempotente de bancos `v0.1.0-mvp` (ADR-0006): a coluna entra
            # no fim de `meetings`, mesma ordem de um banco novo; reunioes legadas ficam com o
            # motor padrao `faster_whisper`.
            columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(meetings)").fetchall()
            }
            if "asr_provider" not in columns:
                conn.execute(
                    "ALTER TABLE meetings ADD COLUMN asr_provider TEXT NOT NULL "
                    "DEFAULT 'faster_whisper'"
                )
            # Onda 3 (RF-07, ADR-0011): `result_unseen` entra depois de `asr_provider`, de novo
            # como ultima coluna. Sem backfill: reunioes antigas nao ganham a marca "nova".
            if "result_unseen" not in columns:
                conn.execute(
                    "ALTER TABLE meetings ADD COLUMN result_unseen INTEGER NOT NULL DEFAULT 0"
                )
            # Ata com IA (D6): duas colunas no fim de `minutes`, nulas nas atas existentes, e
            # duas tabelas novas. Aditiva e idempotente; nenhum dado e reescrito nem apagado.
            minutes_columns = {row["name"] for row in conn.execute("PRAGMA table_info(minutes)")}
            for column in AI_MINUTES_COLUMNS:
                if column not in minutes_columns:
                    conn.execute(f"ALTER TABLE minutes ADD COLUMN {column} TEXT")
            if "provider_experimental" not in minutes_columns:
                conn.execute(
                    "ALTER TABLE minutes ADD COLUMN provider_experimental "
                    "INTEGER NOT NULL DEFAULT 0"
                )
            # Ata so com IA (D14): motivo de nao haver ata nova e marca da ata anterior.
            for column in ("minutes_requested_provider", "minutes_skip_reason"):
                if column not in columns:
                    conn.execute(f"ALTER TABLE meetings ADD COLUMN {column} TEXT")
            if "from_previous_transcript" not in minutes_columns:
                conn.execute(
                    "ALTER TABLE minutes ADD COLUMN from_previous_transcript "
                    "INTEGER NOT NULL DEFAULT 0"
                )
            # Modelo da ata (ADR-0022): colunas nulas no fim, depois de todas as anteriores.
            for column in ("model_requested", "model_reported", "model_stamp"):
                if column not in minutes_columns:
                    conn.execute(f"ALTER TABLE minutes ADD COLUMN {column} TEXT")
            if "minutes_skip_model" not in columns:
                conn.execute("ALTER TABLE meetings ADD COLUMN minutes_skip_model TEXT")
            conn.executescript(AI_SCHEMA_SQL)
            # Aditiva: de onde veio o aceite ("pc" ou "paired"); `NULL` vale "pc".
            ai_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(ai_settings)").fetchall()
            }
            if "consent_origin" not in ai_columns:
                conn.execute("ALTER TABLE ai_settings ADD COLUMN consent_origin TEXT")

    # --- Conversores ---------------------------------------------------------------------

    @staticmethod
    def _meeting_out(row: sqlite3.Row) -> MeetingSummaryOut:
        status = MeetingStatus(row["status"])
        return MeetingSummaryOut(
            id=row["id"],
            title=row["title"],
            source_type=MeetingSourceType(row["source_type"]),
            audio_mime=row["audio_mime"],
            audio_bytes=row["audio_bytes"],
            duration_sec=row["duration_sec"],
            expected_speakers=row["expected_speakers"],
            consent_confirmed_at=row["consent_confirmed_at"],
            status=status,
            progress_pct=row["progress_pct"],
            stage_label=stage_label(row["status"]),
            error_code=row["error_code"],
            error_message=row["error_message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            asr_provider=ASRProvider(row["asr_provider"]),
            result_unseen=bool(row["result_unseen"]) and status in _TERMINAL_STATUSES,
            has_minutes=bool(row["has_minutes"]),
        )

    @staticmethod
    def _minutes_out(row: sqlite3.Row) -> MinutesOut:
        # Outra versao do app regrava a ata sem o selo: o registro do modelo deixa de valer.
        stamped = row["model_stamp"] is not None and row["model_stamp"] == row["updated_at"]
        return MinutesOut(
            provider=row["provider"],
            summary=row["summary"],
            topics_and_decisions=[
                TopicDecisionItem.model_validate(item)
                for item in json.loads(row["topics_decisions_json"])
            ],
            action_items=[
                ActionItem.model_validate(item) for item in json.loads(row["action_items_json"])
            ],
            is_edited=bool(row["is_edited"]),
            updated_at=row["updated_at"],
            requested_provider=row["requested_provider"],
            fallback_reason=row["fallback_reason"],
            provider_experimental=(
                row["provider"] in ("claude", "chatgpt") and bool(row["provider_experimental"])
            ),
            from_previous_transcript=bool(row["from_previous_transcript"]),
            model_requested=row["model_requested"] if stamped else None,
            model_reported=row["model_reported"] if stamped else None,
        )

    @staticmethod
    def _speaker_out(row: sqlite3.Row) -> SpeakerOut:
        return SpeakerOut(
            id=row["id"],
            speaker_key=row["speaker_key"],
            default_label=row["default_label"],
            display_name=row["display_name"],
            segment_count=row["segment_count"],
            talk_time_sec=row["talk_time_sec"],
        )

    @staticmethod
    def _dump_items(items: list[TopicDecisionItem] | list[ActionItem]) -> str:
        return json.dumps([item.model_dump(mode="json") for item in items], ensure_ascii=False)

    @staticmethod
    def _meeting_row(conn: sqlite3.Connection, meeting_id: str) -> sqlite3.Row | None:
        return conn.execute(
            f"SELECT {MEETING_COLUMNS} FROM meetings WHERE id = ?",  # noqa: S608
            (meeting_id,),
        ).fetchone()

    @staticmethod
    def _minutes_row(conn: sqlite3.Connection, meeting_id: str) -> sqlite3.Row | None:
        return conn.execute("SELECT * FROM minutes WHERE meeting_id = ?", (meeting_id,)).fetchone()

    def _speakers(self, conn: sqlite3.Connection, meeting_id: str) -> list[SpeakerOut]:
        rows = conn.execute(
            "SELECT * FROM speakers WHERE meeting_id = ? ORDER BY speaker_key", (meeting_id,)
        ).fetchall()
        return [self._speaker_out(r) for r in rows]

    def _write_minutes(
        self, conn: sqlite3.Connection, meeting_id: str, minutes: MinutesOut, *, is_edited: bool
    ) -> None:
        ts = now_iso()
        conn.execute(
            """
            INSERT INTO minutes (meeting_id, provider, summary, topics_decisions_json,
                                 action_items_json, is_edited, updated_at,
                                 requested_provider, fallback_reason, provider_experimental,
                                 from_previous_transcript, model_requested,
                                 model_reported, model_stamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(meeting_id) DO UPDATE SET
                provider = excluded.provider,
                summary = excluded.summary,
                topics_decisions_json = excluded.topics_decisions_json,
                action_items_json = excluded.action_items_json,
                is_edited = excluded.is_edited,
                updated_at = excluded.updated_at,
                requested_provider = excluded.requested_provider,
                fallback_reason = excluded.fallback_reason,
                provider_experimental = excluded.provider_experimental,
                from_previous_transcript = excluded.from_previous_transcript,
                model_requested = excluded.model_requested,
                model_reported = excluded.model_reported,
                model_stamp = excluded.model_stamp
            """,
            (
                meeting_id,
                str(minutes.provider),
                minutes.summary,
                self._dump_items(minutes.topics_and_decisions),
                self._dump_items(minutes.action_items),
                int(is_edited),
                ts,
                str(minutes.requested_provider) if minutes.requested_provider else None,
                str(minutes.fallback_reason) if minutes.fallback_reason else None,
                int(minutes.provider_experimental),
                int(minutes.from_previous_transcript),
                minutes.model_requested,
                minutes.model_reported,
                ts,
            ),
        )

    def _detach_minutes(self, conn: sqlite3.Connection, meeting_id: str) -> bool:
        """A ata existente deixa de ser da transcricao atual (D14.5): fica marcada, sem
        evidencias nem vinculo com falantes; `owner_label` e o texto ficam. `False` sem ata."""
        row = self._minutes_row(conn, meeting_id)
        if row is None:
            return False
        minutes = self._minutes_out(row)
        topics = [
            item.model_copy(update={"evidence_segment_ids": []})
            for item in minutes.topics_and_decisions
        ]
        actions = [
            item.model_copy(update={"evidence_segment_ids": [], "owner_speaker_key": None})
            for item in minutes.action_items
        ]
        conn.execute(
            "UPDATE minutes SET topics_decisions_json = ?, action_items_json = ?, "
            "from_previous_transcript = 1 WHERE meeting_id = ?",
            (self._dump_items(topics), self._dump_items(actions), meeting_id),
        )
        return True

    @staticmethod
    def _write_skip(
        conn: sqlite3.Connection,
        meeting_id: str,
        requested_provider: str | None,
        reason: str | None,
        model: str | None = None,
    ) -> None:
        conn.execute(
            "UPDATE meetings SET minutes_requested_provider = ?, minutes_skip_reason = ?, "
            "minutes_skip_model = ? WHERE id = ?",
            (
                str(requested_provider) if requested_provider else None,
                str(reason) if reason else None,
                model,
                meeting_id,
            ),
        )

    @staticmethod
    def _ai_epoch(conn: sqlite3.Connection) -> int:
        row = conn.execute("SELECT epoch FROM ai_settings WHERE id = 1").fetchone()
        return int(row["epoch"]) if row is not None else 0

    def _check_ai_epoch(self, conn: sqlite3.Connection, expected_ai_epoch: int | None) -> None:
        if expected_ai_epoch is not None and self._ai_epoch(conn) != expected_ai_epoch:
            raise AiEpochChangedError("a IA mudou durante a geracao")

    @staticmethod
    def _fingerprint(conn: sqlite3.Connection, meeting_id: str) -> str | None:
        # Fora de transacao os tres SELECT nao formam um snapshot: quem chama abre a transacao.
        if not conn.in_transaction:
            raise RuntimeError("_fingerprint precisa de uma transacao aberta")
        meeting = conn.execute("SELECT status FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
        if meeting is None:
            return None
        minutes = conn.execute(
            "SELECT * FROM minutes WHERE meeting_id = ?", (meeting_id,)
        ).fetchone()
        speakers = conn.execute(
            "SELECT speaker_key, display_name FROM speakers WHERE meeting_id = ? "
            "ORDER BY speaker_key, display_name",
            (meeting_id,),
        ).fetchall()
        payload = {
            "minutes": dict(minutes) if minutes is not None else None,
            "status": meeting["status"],
            "speakers": [[r["speaker_key"], r["display_name"]] for r in speakers],
        }
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    # --- Reunioes --------------------------------------------------------------------------

    def create_meeting(
        self,
        meeting_id: str,
        title: str,
        source_type: MeetingSourceType,
        audio_path: str,
        audio_mime: str,
        audio_bytes: int,
        consent_confirmed_at: str | None,
        expected_speakers: int | None,
        asr_provider: ASRProvider | str = ASRProvider.FASTER_WHISPER,
    ) -> MeetingSummaryOut:
        ts = now_iso()
        provider = str(ASRProvider(asr_provider))
        with self._transaction() as conn:
            conn.execute(
                """
                INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,
                                      duration_sec, expected_speakers, consent_confirmed_at,
                                      status, progress_pct, error_code, error_message,
                                      created_at, updated_at, asr_provider)
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, 0, NULL, NULL, ?, ?, ?)
                """,
                (
                    meeting_id,
                    title,
                    str(MeetingSourceType(source_type)),
                    audio_path,
                    audio_mime,
                    int(audio_bytes),
                    expected_speakers,
                    consent_confirmed_at,
                    str(MeetingStatus.RECEIVED),
                    ts,
                    ts,
                    provider,
                ),
            )
            row = self._meeting_row(conn, meeting_id)
        assert row is not None  # noqa: S101 - acabou de ser inserida na mesma transacao
        return self._meeting_out(row)

    def get_meeting_record(self, meeting_id: str) -> dict[str, Any] | None:
        """Linha completa (inclui `audio_path`) - uso interno do worker/delete, nunca na API."""
        with self.connect() as conn:
            row = self._meeting_row(conn, meeting_id)
        return dict(row) if row is not None else None

    def list_meetings(
        self, q: str | None = None, limit: int = 50, offset: int = 0
    ) -> MeetingListResponse:
        limit = max(1, min(int(limit), 100))
        offset = max(0, int(offset))
        where = ""
        params: list[Any] = []
        query = (q or "").strip()
        if query:
            clauses = ["instr(cras_fold(title), ?) > 0", "instr(created_at, ?) > 0"]
            params = [fold_text(query), query]
            fragment = _date_fragment(query)
            if fragment:
                clauses.append("instr(created_at, ?) > 0")
                params.append(fragment)
            where = "WHERE " + " OR ".join(clauses)
        with self.connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM meetings {where}", params).fetchone()[0]  # noqa: S608
            rows = conn.execute(
                f"SELECT {MEETING_COLUMNS} FROM meetings {where} "  # noqa: S608
                "ORDER BY created_at DESC, id DESC "
                "LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return MeetingListResponse(
            items=[self._meeting_out(r) for r in rows], total=total, limit=limit, offset=offset
        )

    def get_meeting_detail(self, meeting_id: str) -> MeetingDetailResponse | None:
        with self.connect() as conn:
            row = self._meeting_row(conn, meeting_id)
            if row is None:
                return None
            speakers = self._speakers(conn, meeting_id)
            seg_rows = conn.execute(
                """
                SELECT s.*, COALESCE(sp.display_name, s.speaker_key) AS speaker_name
                FROM segments s
                LEFT JOIN speakers sp
                       ON sp.meeting_id = s.meeting_id AND sp.speaker_key = s.speaker_key
                WHERE s.meeting_id = ?
                ORDER BY s.seq_index
                """,
                (meeting_id,),
            ).fetchall()
            minutes_row = self._minutes_row(conn, meeting_id)
        segments = [
            SegmentOut(
                id=r["id"],
                seq_index=r["seq_index"],
                start_sec=r["start_sec"],
                end_sec=r["end_sec"],
                speaker_key=r["speaker_key"],
                speaker_name=r["speaker_name"],
                text=r["text"],
                confidence=r["confidence"],
            )
            for r in seg_rows
        ]
        return MeetingDetailResponse(
            meeting=self._meeting_out(row),
            speakers=speakers,
            segments=segments,
            minutes=self._minutes_out(minutes_row) if minutes_row is not None else None,
            minutes_skip_reason=row["minutes_skip_reason"],
            minutes_requested_provider=row["minutes_requested_provider"],
            model_unavailable=(
                row["minutes_skip_model"] if row["minutes_skip_reason"] == "unavailable" else None
            ),
        )

    def get_meeting_status(self, meeting_id: str) -> MeetingStatusOut | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT id, status, progress_pct, error_code, error_message, updated_at "
                "FROM meetings WHERE id = ?",
                (meeting_id,),
            ).fetchone()
        if row is None:
            return None
        return MeetingStatusOut(
            id=row["id"],
            status=MeetingStatus(row["status"]),
            progress_pct=row["progress_pct"],
            stage_label=stage_label(row["status"]),
            error_code=row["error_code"],
            error_message=row["error_message"],
            updated_at=row["updated_at"],
        )

    def update_meeting_status(
        self,
        meeting_id: str,
        status: MeetingStatus,
        progress_pct: int,
        error_code: str | None = None,
        error_message: str | None = None,
        duration_sec: float | None = None,
    ) -> bool:
        """Retorna `False` se a reuniao foi excluida durante o processamento.

        Estado terminal grava `result_unseen = 1` no mesmo UPDATE (RF-07): nao ha janela em
        que a reuniao aparece concluida sem a marca "nova"."""
        status = MeetingStatus(status)
        progress = max(0, min(int(progress_pct), 100))
        with self._transaction() as conn:
            cur = conn.execute(
                """
                UPDATE meetings
                   SET status = ?, progress_pct = ?, error_code = ?, error_message = ?,
                       duration_sec = COALESCE(?, duration_sec), updated_at = ?,
                       result_unseen = CASE WHEN ? THEN 1 ELSE result_unseen END
                 WHERE id = ?
                """,
                (
                    str(status),
                    progress,
                    error_code,
                    error_message,
                    duration_sec,
                    now_iso(),
                    int(status in _TERMINAL_STATUSES),
                    meeting_id,
                ),
            )
            return cur.rowcount > 0

    def prepare_reprocess(
        self,
        meeting_id: str,
        expected_speakers: int | None = None,
        asr_provider: ASRProvider | str | None = None,
        *,
        reset_expected_speakers: bool = False,
    ) -> MeetingSummaryOut | None:
        """Volta para `received` (0%), limpa erro e preserva o audio bruto.

        `None` em `expected_speakers` preserva o valor atual, salvo quando
        `reset_expected_speakers=True`. `asr_provider=None` preserva o motor atual."""
        provider = str(ASRProvider(asr_provider)) if asr_provider is not None else None
        with self._transaction() as conn:
            if reset_expected_speakers and expected_speakers is None:
                cur = conn.execute(
                    """
                    UPDATE meetings
                       SET status = ?, progress_pct = 0, error_code = NULL, error_message = NULL,
                           expected_speakers = NULL, asr_provider = COALESCE(?, asr_provider),
                           updated_at = ?, result_unseen = 0
                     WHERE id = ?
                    """,
                    (str(MeetingStatus.RECEIVED), provider, now_iso(), meeting_id),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE meetings
                       SET status = ?, progress_pct = 0, error_code = NULL, error_message = NULL,
                           expected_speakers = COALESCE(?, expected_speakers),
                           asr_provider = COALESCE(?, asr_provider),
                           updated_at = ?, result_unseen = 0
                     WHERE id = ?
                    """,
                    (
                        str(MeetingStatus.RECEIVED),
                        expected_speakers,
                        provider,
                        now_iso(),
                        meeting_id,
                    ),
                )
            if cur.rowcount == 0:
                return None
            row = self._meeting_row(conn, meeting_id)
        return self._meeting_out(row) if row is not None else None

    def clear_result_unseen(self, meeting_id: str) -> bool | None:
        """Zera `result_unseen`. `None` se a reuniao nao existe; `True` se mudou de 1 para 0;
        `False` se ja estava em 0. Nao altera `updated_at` (abrir nao e editar)."""
        with self._transaction() as conn:
            cur = conn.execute(
                "UPDATE meetings SET result_unseen = 0 WHERE id = ? AND result_unseen != 0",
                (meeting_id,),
            )
            if cur.rowcount > 0:
                return True
            exists = conn.execute("SELECT 1 FROM meetings WHERE id = ?", (meeting_id,)).fetchone()
        return False if exists is not None else None

    def mark_meeting_seen(self, meeting_id: str) -> bool:
        """RF-07: `False` so se a reuniao nao existe. Idempotente; nao altera `updated_at`."""
        return self.clear_result_unseen(meeting_id) is not None

    def clear_pipeline_result(self, meeting_id: str) -> bool:
        """Remove segmentos e falantes de uma reuniao sem ata. Com ata, nada e apagado: ela
        fica, marcada como da transcricao anterior (D14.5)."""
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return False
            if not self._detach_minutes(conn, meeting_id):
                for table in ("segments", "speakers"):
                    conn.execute(f"DELETE FROM {table} WHERE meeting_id = ?", (meeting_id,))  # noqa: S608
            self._write_skip(conn, meeting_id, None, None)
            return True

    # --- Resultado do pipeline -----------------------------------------------------------

    def save_pipeline_result(
        self,
        meeting_id: str,
        speakers: list[AlignedSpeakerData],
        segments: list[AlignedSegmentData],
        minutes: MinutesOut | None,
        *,
        expected_ai_epoch: int | None = None,
        requested_provider: str | None = None,
        skip_reason: str | None = None,
        skip_model: str | None = None,
    ) -> bool:
        """Transacao unica que substitui falantes, segmentos e ata anteriores.

        Sem ata nova (`minutes=None`) grava o motivo e mantem a ata anterior, marcada (D14).

        Com `expected_ai_epoch`, a IA precisa estar no mesmo `epoch` dentro da transacao;
        senao `AiEpochChangedError` e nada e gravado."""
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return False
            self._check_ai_epoch(conn, expected_ai_epoch)
            for table in ("speakers", "segments"):
                conn.execute(f"DELETE FROM {table} WHERE meeting_id = ?", (meeting_id,))  # noqa: S608
            conn.executemany(
                """
                INSERT INTO speakers (id, meeting_id, speaker_key, default_label, display_name,
                                      segment_count, talk_time_sec)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        str(uuid.uuid4()),
                        meeting_id,
                        sp.speaker_key,
                        sp.default_label,
                        sp.default_label,
                        sp.segment_count,
                        sp.talk_time_sec,
                    )
                    for sp in speakers
                ],
            )
            conn.executemany(
                """
                INSERT INTO segments (id, meeting_id, seq_index, start_sec, end_sec, speaker_key,
                                      text, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        seg.id,
                        meeting_id,
                        seg.seq_index,
                        seg.start_sec,
                        seg.end_sec,
                        seg.speaker_key,
                        seg.text,
                        seg.confidence,
                    )
                    for seg in segments
                ],
            )
            if minutes is None:
                self._detach_minutes(conn, meeting_id)
                self._write_skip(conn, meeting_id, requested_provider, skip_reason, skip_model)
            else:
                conn.execute("DELETE FROM minutes WHERE meeting_id = ?", (meeting_id,))
                new = minutes.model_copy(update={"from_previous_transcript": False})
                self._write_minutes(conn, meeting_id, new, is_edited=False)
                self._write_skip(conn, meeting_id, None, None)
            return True

    def set_minutes_skip(
        self,
        meeting_id: str,
        requested_provider: str | None,
        reason: str,
        expected_fingerprint: str,
        *,
        skip_model: str | None = None,
    ) -> bool:
        """Regeneracao que falhou numa reuniao sem ata: grava so o motivo. `False` se a
        reuniao nao existe; impressao diferente levanta `MinutesChangedError`."""
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return False
            if self._fingerprint(conn, meeting_id) != expected_fingerprint:
                raise MinutesChangedError("a reuniao mudou durante a geracao")
            self._write_skip(conn, meeting_id, requested_provider, reason, skip_model)
            return True

    # --- Renomeacao global (RF-06) ----------------------------------------------------------

    def update_speakers_and_propagate(
        self, meeting_id: str, updates: list[SpeakerUpdateItem]
    ) -> SpeakersPatchResponse | None:
        """Renomeia falantes e ressincroniza a ata na mesma transacao.

        - `segments` resolvem o nome via `speaker_key` (join), sem duplicar texto.
        - `action_items[].owner_label` segue `owner_speaker_key`.
        - Mencoes do nome antigo em resumo, topicos/decisoes e texto das acoes sao trocadas em
          fronteira de palavra, numa unica passada (troca A<->B nao encadeia). Nomes antigos
          ambiguos (compartilhados com falante nao renomeado para o mesmo nome) nao sao trocados.
        """
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return None
            current = {
                r["speaker_key"]: r["display_name"]
                for r in conn.execute(
                    "SELECT speaker_key, display_name FROM speakers WHERE meeting_id = ?",
                    (meeting_id,),
                ).fetchall()
            }
            unknown = [u.speaker_key for u in updates if u.speaker_key not in current]
            if unknown:
                raise UnknownSpeakerError("speaker_key inexistente nesta reuniao")

            new_names = {u.speaker_key: u.display_name for u in updates}
            final_names = {**current, **new_names}
            mapping: dict[str, str] = {}
            for key, new_name in new_names.items():
                old_name = current[key]
                if old_name == new_name:
                    continue
                owners = {k for k, name in current.items() if name == old_name}
                targets = {final_names[k] for k in owners}
                if len(targets) == 1:
                    mapping[old_name] = new_name

            ts = now_iso()
            conn.executemany(
                "UPDATE speakers SET display_name = ? WHERE meeting_id = ? AND speaker_key = ?",
                [(name, meeting_id, key) for key, name in new_names.items()],
            )

            minutes_row = self._minutes_row(conn, meeting_id)
            minutes: MinutesOut | None = None
            if minutes_row is not None and minutes_row["from_previous_transcript"]:
                # Ata da transcricao anterior: os nomes novos nao valem para ela (D14.5).
                minutes = self._minutes_out(minutes_row)
            elif minutes_row is not None:
                old = self._minutes_out(minutes_row)
                topics = [
                    item.model_copy(update={"text": _replace_names(item.text, mapping)})
                    for item in old.topics_and_decisions
                ]
                actions = []
                for item in old.action_items:
                    changes: dict[str, Any] = {"action": _replace_names(item.action, mapping)}
                    if item.owner_speaker_key and item.owner_speaker_key in final_names:
                        changes["owner_label"] = final_names[item.owner_speaker_key]
                    actions.append(item.model_copy(update=changes))
                conn.execute(
                    """
                    UPDATE minutes
                       SET summary = ?, topics_decisions_json = ?, action_items_json = ?,
                           updated_at = ?,
                           model_stamp = CASE WHEN model_stamp = updated_at THEN ? ELSE NULL END
                     WHERE meeting_id = ?
                    """,
                    (
                        _replace_names(old.summary, mapping),
                        self._dump_items(topics),
                        self._dump_items(actions),
                        ts,
                        ts,
                        meeting_id,
                    ),
                )
                refreshed = self._minutes_row(conn, meeting_id)
                minutes = self._minutes_out(refreshed) if refreshed is not None else None

            conn.execute("UPDATE meetings SET updated_at = ? WHERE id = ?", (ts, meeting_id))
            speakers = self._speakers(conn, meeting_id)
        return SpeakersPatchResponse(speakers=speakers, minutes=minutes)

    # --- Ata (RF-07 / RF-08) -----------------------------------------------------------

    def update_minutes(
        self, meeting_id: str, patch: MinutesPatchRequest
    ) -> MinutesPatchResponse | None:
        """Edicao manual: `is_edited = 1`; atualiza `meetings.title` quando informado.

        Preserva `provider`, `requested_provider`, `fallback_reason` e `provider_experimental`:
        editar nao troca o motor."""
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return None
            ts = now_iso()
            if patch.title is not None:
                conn.execute(
                    "UPDATE meetings SET title = ?, updated_at = ? WHERE id = ?",
                    (patch.title, ts, meeting_id),
                )
            minutes_row = self._minutes_row(conn, meeting_id)
            minutes: MinutesOut | None = None
            if patch.touches_minutes:
                if minutes_row is None:
                    raise MinutesNotReadyError("a ata ainda nao foi gerada")
                current = self._minutes_out(minutes_row)
                names = {
                    r["speaker_key"]: r["display_name"]
                    for r in conn.execute(
                        "SELECT speaker_key, display_name FROM speakers WHERE meeting_id = ?",
                        (meeting_id,),
                    ).fetchall()
                }
                actions = current.action_items
                if patch.action_items is not None:
                    actions = []
                    for item in patch.action_items:
                        owner_key = item.owner_speaker_key
                        if owner_key is None:
                            actions.append(item)
                            continue
                        if owner_key not in names:
                            raise UnknownSpeakerError("owner_speaker_key inexistente")
                        actions.append(item.model_copy(update={"owner_label": names[owner_key]}))
                edited = current.model_copy(
                    update={
                        "summary": patch.summary
                        if patch.summary is not None
                        else current.summary,
                        "topics_and_decisions": patch.topics_and_decisions
                        if patch.topics_and_decisions is not None
                        else current.topics_and_decisions,
                        "action_items": actions,
                    }
                )
                self._write_minutes(conn, meeting_id, edited, is_edited=True)
                conn.execute("UPDATE meetings SET updated_at = ? WHERE id = ?", (ts, meeting_id))
                minutes_row = self._minutes_row(conn, meeting_id)
            if minutes_row is not None:
                minutes = self._minutes_out(minutes_row)
            row = self._meeting_row(conn, meeting_id)
        assert row is not None  # noqa: S101 - mesma transacao
        return MinutesPatchResponse(meeting=self._meeting_out(row), minutes=minutes)

    def replace_minutes(
        self,
        meeting_id: str,
        minutes: MinutesOut,
        *,
        expected_fingerprint: str | None = None,
        expected_ai_epoch: int | None = None,
    ) -> MinutesOut | None:
        """Regeneracao (`/minutes/regenerate`): substitui a ata e zera `is_edited`.

        Conferido dentro da transacao: `epoch` diferente levanta `AiEpochChangedError` e
        impressao diferente levanta `MinutesChangedError`. Nos dois casos nada e gravado."""
        with self._transaction() as conn:
            if self._meeting_row(conn, meeting_id) is None:
                return None
            self._check_ai_epoch(conn, expected_ai_epoch)
            if (
                expected_fingerprint is not None
                and self._fingerprint(conn, meeting_id) != expected_fingerprint
            ):
                raise MinutesChangedError("a reuniao mudou durante a geracao")
            new = minutes.model_copy(update={"from_previous_transcript": False})
            self._write_minutes(conn, meeting_id, new, is_edited=False)
            self._write_skip(conn, meeting_id, None, None)
            row = self._minutes_row(conn, meeting_id)
        return self._minutes_out(row) if row is not None else None

    def get_minutes_fingerprint(self, meeting_id: str) -> str | None:
        """SHA-256 do JSON canonico: linha inteira de `minutes` (ou nulo), `meetings.status` e
        `(speaker_key, display_name)` ordenados. `None` se a reuniao nao existe.

        Os tres SELECT leem um so snapshot (transacao de leitura): uma escrita no meio nao
        mistura estados. Na gravacao, `replace_minutes` chama `_fingerprint` dentro da
        propria transacao, sem abrir outra."""
        with self.connect() as conn:
            conn.execute("BEGIN")
            try:
                return self._fingerprint(conn, meeting_id)
            finally:
                conn.execute("COMMIT")

    # --- Ata com IA (D6) -----------------------------------------------------------------

    def get_ai_settings(self) -> AISettings:
        """Linha unica ou o padrao (IA desligada, `epoch = 0`). Nunca cria linha."""
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
        if row is None:
            return AISettings()
        return AISettings(
            active_provider=row["active_provider"],
            consent_version=row["consent_version"],
            consent_at=row["consent_at"],
            training_checked_at=row["training_checked_at"],
            epoch=int(row["epoch"]),
            updated_at=row["updated_at"],
            consent_origin=row["consent_origin"],
        )

    def turn_on_ai(
        self, provider: str, consent_version: str, *, consent_origin: str = "pc"
    ) -> int:
        """Grava a escolha, o aceite e a conferencia do treino; soma 1 ao `epoch`."""
        if provider not in AI_PROVIDERS:
            raise ValueError("provedor de IA desconhecido")
        if not consent_version:
            raise ValueError("versao do aceite vazia")
        ts = now_iso()
        with self._transaction() as conn:
            epoch = self._ai_epoch(conn) + 1
            conn.execute(
                """
                INSERT INTO ai_settings (id, active_provider, consent_version, consent_at,
                                         training_checked_at, epoch, updated_at,
                                         consent_origin)
                VALUES (1, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    active_provider = excluded.active_provider,
                    consent_version = excluded.consent_version,
                    consent_at = excluded.consent_at,
                    training_checked_at = excluded.training_checked_at,
                    epoch = excluded.epoch,
                    updated_at = excluded.updated_at,
                    consent_origin = excluded.consent_origin
                """,
                (provider, consent_version, ts, ts, epoch, ts, consent_origin),
            )
        return epoch

    def turn_off_ai(self, forget_consent: bool = False) -> int:
        """Ja desligada: nada muda e devolve o `epoch` atual. Senao zera a escolha e soma 1.

        `forget_consent` (troca de conta, D12) apaga tambem o aceite, sempre somando 1.
        """
        return self.disable_ai(forget_consent)[1]

    def disable_ai(self, forget_consent: bool = False) -> tuple[str | None, int]:
        """`turn_off_ai` que tambem devolve o provedor desligado por esta transacao (ou `None`)."""
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT active_provider, epoch FROM ai_settings WHERE id = 1"
            ).fetchone()
            if row is None:
                return None, 0
            if row["active_provider"] is None and not forget_consent:
                return None, int(row["epoch"])
            epoch = int(row["epoch"]) + 1
            forgotten = (
                "consent_version = NULL, consent_at = NULL, training_checked_at = NULL, "
                "consent_origin = NULL, "
                if forget_consent
                else ""
            )
            conn.execute(
                f"UPDATE ai_settings SET active_provider = NULL, {forgotten}"  # noqa: S608
                "epoch = ?, updated_at = ? WHERE id = 1",
                (epoch, now_iso()),
            )
        return row["active_provider"], epoch

    def get_ai_provider_statuses(self) -> dict[str, AIProviderStatusRecord]:
        """Ultimo codigo e hora de cada provedor ja verificado."""
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT provider, status, checked_at FROM ai_provider_status ORDER BY provider"
            ).fetchall()
        return {
            r["provider"]: AIProviderStatusRecord(AIStatus(r["status"]), r["checked_at"])
            for r in rows
        }

    def save_ai_provider_status(self, provider: str, status: AIStatus | str) -> None:
        """Guarda so o codigo e a hora."""
        if provider not in AI_PROVIDERS:
            raise ValueError("provedor de IA desconhecido")
        code = str(AIStatus(status))
        with self._transaction() as conn:
            conn.execute(
                """
                INSERT INTO ai_provider_status (provider, status, checked_at) VALUES (?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    status = excluded.status,
                    checked_at = excluded.checked_at
                """,
                (provider, code, now_iso()),
            )

    def get_ai_model_choice(self, provider: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT model FROM ai_model_choice WHERE provider = ?", (provider,)
            ).fetchone()
        return str(row["model"]) if row is not None else None

    def set_ai_model_choice(self, provider: str, model: str | None) -> None:
        """`None` apaga a escolha (volta ao padrao)."""
        if provider not in AI_PROVIDERS:
            raise ValueError("provedor de IA desconhecido")
        with self._transaction() as conn:
            if model is None:
                conn.execute("DELETE FROM ai_model_choice WHERE provider = ?", (provider,))
                return
            conn.execute(
                """
                INSERT INTO ai_model_choice (provider, model, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    model = excluded.model,
                    updated_at = excluded.updated_at
                """,
                (provider, model, now_iso()),
            )

    # --- Jobs e recovery (RF-04) ----------------------------------------------------------

    def create_job(self, meeting_id: str, asr_model: str, diarization_model: str) -> str:
        job_id = str(uuid.uuid4())
        with self._transaction() as conn:
            conn.execute(
                """
                INSERT INTO processing_jobs (id, meeting_id, status, asr_model, diarization_model,
                                             duration_ms, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, NULL, ?, NULL)
                """,
                (job_id, meeting_id, str(JobStatus.RUNNING), asr_model, diarization_model,
                 now_iso()),
            )
        return job_id

    def finish_job(self, job_id: str, status: str, duration_ms: int) -> None:
        job_status = JobStatus(status)
        with self._transaction() as conn:
            conn.execute(
                "UPDATE processing_jobs SET status = ?, duration_ms = ?, finished_at = ? "
                "WHERE id = ?",
                (str(job_status), max(0, int(duration_ms)), now_iso(), job_id),
            )

    def recent_processing_ratios(
        self, asr_model: str, *, limit: int = 10, min_duration_sec: float = 60.0
    ) -> list[float]:
        """Amostras do ETA (RF-06): `duration_ms / 1000 / duration_sec` dos ultimos `limit`
        jobs concluidos com o mesmo `asr_model`, audio de pelo menos `min_duration_sec`.

        Mais recente primeiro. A ordem de `rowid` e a ordem de conclusao porque o worker
        processa um job por vez (`max_workers=1`)."""
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT j.duration_ms AS duration_ms, m.duration_sec AS duration_sec
                  FROM processing_jobs j
                  JOIN meetings m ON m.id = j.meeting_id
                 WHERE j.status = ? AND j.asr_model = ? AND j.duration_ms > 0
                   AND m.duration_sec >= ?
                 ORDER BY j.rowid DESC
                 LIMIT ?
                """,
                (str(JobStatus.COMPLETED), asr_model, float(min_duration_sec), max(0, int(limit))),
            ).fetchall()
        return [row["duration_ms"] / 1000.0 / row["duration_sec"] for row in rows]

    def recover_interrupted_jobs(self) -> int:
        """No startup: reunioes em estado ativo viram `failed` (`server_restarted`)."""
        active = sorted(str(s) for s in ACTIVE_STATUSES)
        marks = ", ".join("?" for _ in active)
        ts = now_iso()
        with self._transaction() as conn:
            cur = conn.execute(
                f"UPDATE meetings SET status = ?, error_code = ?, error_message = ?, "  # noqa: S608
                f"updated_at = ?, result_unseen = 1 WHERE status IN ({marks})",
                [str(MeetingStatus.FAILED), "server_restarted", SERVER_RESTARTED_MESSAGE, ts,
                 *active],
            )
            recovered = cur.rowcount
            conn.execute(
                "UPDATE processing_jobs SET status = ?, finished_at = ? "
                "WHERE status IN (?, ?)",
                (str(JobStatus.FAILED), ts, str(JobStatus.QUEUED), str(JobStatus.RUNNING)),
            )
        return recovered

    # --- Exclusao definitiva (RF-10 / LGPD) ---------------------------------------------

    def delete_meeting_hard(self, meeting_id: str) -> tuple[bool, str | None]:
        """Apaga a reuniao e tudo em cascata. Retorna `(deleted, audio_path)`.

        O caller (rota DELETE) remove a pasta de audio. Apos o commit, um checkpoint
        `TRUNCATE` descarrega o WAL, que ja contem as paginas zeradas pelo `secure_delete`.
        """
        with self._transaction() as conn:
            row = conn.execute(
                "SELECT audio_path FROM meetings WHERE id = ?", (meeting_id,)
            ).fetchone()
            if row is None:
                return False, None
            audio_path = row["audio_path"]
            for table in ("processing_jobs", "minutes", "segments", "speakers"):
                conn.execute(f"DELETE FROM {table} WHERE meeting_id = ?", (meeting_id,))  # noqa: S608
            conn.execute("DELETE FROM meetings WHERE id = ?", (meeting_id,))
        with self.connect() as conn:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        return True, audio_path

    def count_rows(self, meeting_id: str) -> dict[str, int]:
        """Contagem por tabela (diagnostico/testes de orfaos)."""
        counts: dict[str, int] = {}
        with self.connect() as conn:
            for table in TABLES:
                column = "id" if table == "meetings" else "meeting_id"
                counts[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE {column} = ?",  # noqa: S608
                    (meeting_id,),
                ).fetchone()[0]
        return counts
