"""SQLite: pragmas, maquina de estados, recovery, renomeacao global e exclusao LGPD.

Cobre RF-04, RF-06, RF-08 (camada de dados), RF-10 e RNF-06. Dados 100% sinteticos.
"""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from cras_atas.db import (
    SCHEMA_SQL,
    TABLES,
    Database,
    MinutesNotReadyError,
    UnknownSpeakerError,
    fold_text,
)
from cras_atas.schemas import (
    ACTIVE_STATUSES,
    STAGE_LABELS,
    STAGE_PROGRESS,
    ActionItem,
    ASRProvider,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesProvider,
    SpeakerUpdateItem,
    TopicDecisionItem,
)

MakeMeeting = Callable[..., MeetingSummaryOut]

EXPECTED_COLUMNS = {
    "meetings": [
        "id", "title", "source_type", "audio_path", "audio_mime", "audio_bytes", "duration_sec",
        "expected_speakers", "consent_confirmed_at", "status", "progress_pct", "error_code",
        "error_message", "created_at", "updated_at", "asr_provider", "result_unseen",
        "minutes_requested_provider",
        "minutes_skip_reason",
        "minutes_skip_model",
    ],
    "speakers": [
        "id", "meeting_id", "speaker_key", "default_label", "display_name", "segment_count",
        "talk_time_sec",
    ],
    "segments": [
        "id", "meeting_id", "seq_index", "start_sec", "end_sec", "speaker_key", "text",
        "confidence",
    ],
    "minutes": [
        "meeting_id", "provider", "summary", "topics_decisions_json", "action_items_json",
        "is_edited", "updated_at", "requested_provider", "fallback_reason", "provider_experimental",
        "from_previous_transcript", "model_requested", "model_reported", "model_stamp",
    ],
    "processing_jobs": [
        "id", "meeting_id", "status", "asr_model", "diarization_model", "duration_ms",
        "started_at", "finished_at",
    ],
}


def _rename(db: Database, meeting_id: str, **names: str) -> Any:
    updates = [SpeakerUpdateItem(speaker_key=k, display_name=v) for k, v in names.items()]
    return db.update_speakers_and_propagate(meeting_id, updates)


# --- Infra / esquema --------------------------------------------------------------------------


def test_pragmas_applied_on_every_connection(db: Database) -> None:
    for _ in range(2):
        with db.connect() as conn:
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
            assert conn.execute("PRAGMA secure_delete").fetchone()[0] == 1
            assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000


def test_schema_has_exact_columns_and_indexes(db: Database) -> None:
    with db.connect() as conn:
        for table, columns in EXPECTED_COLUMNS.items():
            found = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            assert found == columns, table
        indexes = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()
        }
    assert {"idx_meetings_created_at", "idx_segments_meeting_seq", "idx_jobs_meeting_id"} <= indexes
    assert set(EXPECTED_COLUMNS) == set(TABLES)


def test_init_db_is_idempotent(db: Database) -> None:
    db.init_db()
    with db.connect() as conn:
        conn.executescript(SCHEMA_SQL)


def _legacy_mvp_schema() -> str:
    """Esquema `v0.1.0-mvp`: o atual sem `meetings.asr_provider` (ADR-0006),
    `meetings.result_unseen` (ADR-0011) nem as duas colunas da ata só com IA (ADR-0021)."""
    lines = SCHEMA_SQL.splitlines()
    dropped = (
        "asr_provider", "result_unseen", "minutes_requested_provider", "minutes_skip_reason",
        "minutes_skip_model",
    )
    kept = [line for line in lines if not any(name in line for name in dropped)]
    assert len(kept) == len(lines) - 5
    legacy = "\n".join(kept)
    # As colunas removidas eram as ultimas de `meetings`: a anterior perde a virgula final.
    marker = "    updated_at TEXT NOT NULL,\n);"
    assert marker in legacy
    return legacy.replace(marker, "    updated_at TEXT NOT NULL\n);", 1)


def test_init_db_migrates_legacy_mvp_database(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy" / "cras_atas.sqlite3"
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(_legacy_mvp_schema())
        legacy_columns = [r[1] for r in conn.execute("PRAGMA table_info(meetings)").fetchall()]
        assert legacy_columns == EXPECTED_COLUMNS["meetings"][:-5]
        conn.execute(
            "INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,"
            " status, progress_pct, created_at, updated_at) VALUES ('legado', 'Reuniao legada',"
            " 'upload', 'x.webm', 'audio/webm', 10, 'completed', 100,"
            " '2026-01-02T10:00:00+00:00', '2026-01-02T10:00:00+00:00')"
        )
        conn.commit()
    finally:
        conn.close()

    database = Database(db_path)
    database.init_db()
    database.init_db()

    with database.connect() as conn:
        for table, columns in EXPECTED_COLUMNS.items():
            found = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            assert found == columns, table
    detail = database.get_meeting_detail("legado")
    assert detail is not None
    assert detail.meeting.asr_provider is ASRProvider.FASTER_WHISPER
    listed = database.list_meetings()
    assert [m.asr_provider for m in listed.items] == [ASRProvider.FASTER_WHISPER]


def _wave2_database(tmp_path: Path) -> Path:
    """Banco da Onda 2 (`v0.2.x`): o esquema atual sem `meetings.result_unseen` nem as duas
    colunas da ata só com IA, com uma reuniao concluida, um job e um falante ficticios."""
    lines = SCHEMA_SQL.splitlines()
    dropped = (
        "result_unseen", "minutes_requested_provider", "minutes_skip_reason", "minutes_skip_model"
    )
    kept = [line for line in lines if not any(name in line for name in dropped)]
    assert len(kept) == len(lines) - 4
    marker = "    asr_provider TEXT NOT NULL DEFAULT 'faster_whisper',\n);"
    wave2 = "\n".join(kept)
    assert marker in wave2
    wave2 = wave2.replace(marker, "    asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'\n);", 1)
    db_path = tmp_path / "onda2" / "cras_atas.sqlite3"
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(wave2)
        columns = [r[1] for r in conn.execute("PRAGMA table_info(meetings)").fetchall()]
        assert columns == EXPECTED_COLUMNS["meetings"][:-4]
        conn.execute(
            "INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,"
            " duration_sec, status, progress_pct, created_at, updated_at, asr_provider) VALUES"
            " ('onda2', 'Reuniao ficticia', 'upload', 'x.webm', 'audio/webm', 10, 75.0,"
            " 'completed', 100, '2026-06-01T10:00:00+00:00', '2026-06-01T10:05:00+00:00',"
            " 'cohere_transcribe')"
        )
        conn.execute(
            "INSERT INTO processing_jobs (id, meeting_id, status, asr_model, diarization_model,"
            " duration_ms, started_at, finished_at) VALUES ('job-onda2', 'onda2', 'completed',"
            " 'modelo-ficticio', 'diar-ficticio', 30000, '2026-06-01T10:00:00+00:00',"
            " '2026-06-01T10:05:00+00:00')"
        )
        conn.execute(
            "INSERT INTO speakers (id, meeting_id, speaker_key, default_label, display_name)"
            " VALUES ('sp-onda2', 'onda2', 'SPEAKER_01', 'Pessoa 1', 'Pessoa 1')"
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_init_db_migrates_wave2_database_adds_result_unseen(tmp_path: Path) -> None:
    db_path = _wave2_database(tmp_path)

    database = Database(db_path)
    database.init_db()
    database.init_db()

    with database.connect() as conn:
        for table, columns in EXPECTED_COLUMNS.items():
            found = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            assert found == columns, table
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert [tuple(r) for r in conn.execute("SELECT result_unseen FROM meetings")] == [(0,)]
    detail = database.get_meeting_detail("onda2")
    assert detail is not None
    assert detail.meeting.title == "Reuniao ficticia"
    assert detail.meeting.status is MeetingStatus.COMPLETED
    assert detail.meeting.duration_sec == 75.0
    assert detail.meeting.asr_provider is ASRProvider.COHERE_TRANSCRIBE
    assert detail.meeting.updated_at == "2026-06-01T10:05:00+00:00"
    # Sem backfill: reuniao antiga nao ganha a marca "nova".
    assert detail.meeting.result_unseen is False
    assert [s.display_name for s in detail.speakers] == ["Pessoa 1"]
    assert database.count_rows("onda2")["processing_jobs"] == 1
    assert database.recent_processing_ratios("modelo-ficticio") == [pytest.approx(0.4)]


def test_wave2_statements_work_on_migrated_database(tmp_path: Path) -> None:
    """Os INSERT/UPDATE literais do `db.py` da Onda 2 continuam validos no banco migrado
    (rollback da Onda 3 sem restaurar backup)."""
    database = Database(_wave2_database(tmp_path))
    database.init_db()
    ts = "2026-06-02T09:00:00+00:00"
    with database.connect() as conn:
        conn.execute(
            """
                INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,
                                      duration_sec, expected_speakers, consent_confirmed_at,
                                      status, progress_pct, error_code, error_message,
                                      created_at, updated_at, asr_provider)
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, 0, NULL, NULL, ?, ?, ?)
                """,
            ("nova", "Outra reuniao ficticia", "upload", "y.webm", "audio/webm", 20, None, None,
             "received", ts, ts, "faster_whisper"),
        )
        conn.execute(
            """
                UPDATE meetings
                   SET status = ?, progress_pct = ?, error_code = ?, error_message = ?,
                       duration_sec = COALESCE(?, duration_sec), updated_at = ?
                 WHERE id = ?
                """,
            ("completed", 100, None, None, 61.0, ts, "nova"),
        )
        conn.execute(
            """
                INSERT INTO processing_jobs (id, meeting_id, status, asr_model, diarization_model,
                                             duration_ms, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, NULL, ?, NULL)
                """,
            ("job-nova", "nova", "running", "modelo-ficticio", "diar-ficticio", ts),
        )
        conn.execute(
            "UPDATE processing_jobs SET status = ?, duration_ms = ?, finished_at = ? "
            "WHERE id = ?",
            ("completed", 1000, ts, "job-nova"),
        )
        conn.execute(
            """
                    UPDATE meetings
                       SET status = ?, progress_pct = 0, error_code = NULL, error_message = NULL,
                           expected_speakers = NULL, asr_provider = COALESCE(?, asr_provider),
                           updated_at = ?
                     WHERE id = ?
                    """,
            ("received", None, ts, "onda2"),
        )
        conn.execute(
            """
                    UPDATE meetings
                       SET status = ?, progress_pct = 0, error_code = NULL, error_message = NULL,
                           expected_speakers = COALESCE(?, expected_speakers),
                           asr_provider = COALESCE(?, asr_provider),
                           updated_at = ?
                     WHERE id = ?
                    """,
            ("received", 2, None, ts, "onda2"),
        )
        active = sorted(str(s) for s in ACTIVE_STATUSES)
        marks = ", ".join("?" for _ in active)
        conn.execute(
            f"UPDATE meetings SET status = ?, error_code = ?, error_message = ?, "  # noqa: S608
            f"updated_at = ? WHERE status IN ({marks})",
            ["failed", "server_restarted", "mensagem ficticia", ts, *active],
        )
        conn.execute(
            "UPDATE processing_jobs SET status = ?, finished_at = ? WHERE status IN (?, ?)",
            ("failed", ts, "queued", "running"),
        )
        rows = conn.execute("SELECT id, status, result_unseen FROM meetings ORDER BY id").fetchall()
        assert [tuple(r) for r in rows] == [("nova", "completed", 0), ("onda2", "failed", 0)]
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    assert database.delete_meeting_hard("onda2")[0] is True
    assert database.count_rows("onda2") == dict.fromkeys(TABLES, 0)
    listed = database.list_meetings()
    assert [m.id for m in listed.items] == ["nova"]
    assert listed.items[0].result_unseen is False


def test_foreign_keys_reject_orphan_rows(db: Database) -> None:
    with db.connect() as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO segments (id, meeting_id, seq_index, start_sec, end_sec, speaker_key,"
            " text) VALUES ('s', 'nao-existe', 0, 0, 1, 'SPEAKER_01', 'x')"
        )


# --- Maquina de estados / recovery / reprocessamento (RF-04) --------------------------------


def test_create_meeting_starts_received_status(make_meeting: MakeMeeting) -> None:
    meeting = make_meeting(source_type="recording", consent=True, expected_speakers=2)
    assert meeting.status is MeetingStatus.RECEIVED
    assert meeting.progress_pct == 0
    assert meeting.stage_label == STAGE_LABELS[MeetingStatus.RECEIVED]
    assert meeting.consent_confirmed_at is not None
    assert meeting.expected_speakers == 2
    assert "audio_path" not in meeting.model_dump()


def test_status_transitions_follow_pipeline_stages(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting()
    for status, pct in STAGE_PROGRESS.items():
        assert db.update_meeting_status(meeting.id, status, pct)
        current = db.get_meeting_status(meeting.id)
        assert current is not None
        assert current.status is status
        assert current.progress_pct == pct
        assert current.stage_label == STAGE_LABELS[status]
    assert db.update_meeting_status(meeting.id, MeetingStatus.COMPLETED, 100, duration_sec=12.5)
    record = db.get_meeting_record(meeting.id)
    assert record is not None
    assert record["duration_sec"] == 12.5


def test_status_failed_keeps_error_and_clamps_progress(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting()
    assert db.update_meeting_status(
        meeting.id, MeetingStatus.FAILED, 250, error_code="invalid_audio", error_message="Falhou"
    )
    status = db.get_meeting_status(meeting.id)
    assert status is not None
    assert status.progress_pct == 100
    assert (status.error_code, status.error_message) == ("invalid_audio", "Falhou")


def test_status_update_returns_false_when_meeting_deleted(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting()
    assert db.delete_meeting_hard(meeting.id)[0]
    assert db.update_meeting_status(meeting.id, MeetingStatus.DECODING, 15) is False
    assert db.get_meeting_status(meeting.id) is None


def test_restart_recovery_marks_active_meetings_failed(
    db: Database, make_meeting: MakeMeeting
) -> None:
    active = {status: make_meeting(title=f"ativa {status}") for status in ACTIVE_STATUSES}
    done = make_meeting(title="concluida")
    db.update_meeting_status(done.id, MeetingStatus.COMPLETED, 100)
    for status, meeting in active.items():
        db.update_meeting_status(meeting.id, status, STAGE_PROGRESS[status])
    job_id = db.create_job(done.id, "small", "sherpa")

    assert db.recover_interrupted_jobs() == len(active)

    for meeting in active.values():
        status = db.get_meeting_status(meeting.id)
        assert status is not None
        assert status.status is MeetingStatus.FAILED
        assert status.error_code == "server_restarted"
        assert status.error_message
    completed = db.get_meeting_status(done.id)
    assert completed is not None
    assert completed.status is MeetingStatus.COMPLETED
    with db.connect() as conn:
        job = conn.execute(
            "SELECT status, finished_at FROM processing_jobs WHERE id = ?", (job_id,)
        ).fetchone()
    assert job["status"] == "failed"
    assert job["finished_at"]
    assert db.recover_interrupted_jobs() == 0


def test_reprocess_resets_status_and_preserves_audio(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting(expected_speakers=2)
    db.update_meeting_status(
        meeting.id, MeetingStatus.FAILED, 45, error_code="server_restarted", error_message="x"
    )
    record = db.get_meeting_record(meeting.id)
    assert record is not None

    again = db.prepare_reprocess(meeting.id, expected_speakers=3)

    assert again is not None
    assert again.status is MeetingStatus.RECEIVED
    assert again.progress_pct == 0
    assert again.error_code is None
    assert again.error_message is None
    assert again.expected_speakers == 3
    after = db.get_meeting_record(meeting.id)
    assert after is not None
    assert after["audio_path"] == record["audio_path"]
    assert Path(after["audio_path"]).is_file()
    assert db.prepare_reprocess("nao-existe") is None


def test_prepare_reprocess_preserves_overrides_or_explicitly_resets_expected_speakers(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting(expected_speakers=4)

    preserved = db.prepare_reprocess(meeting.id)
    assert preserved is not None
    assert preserved.expected_speakers == 4

    overwritten = db.prepare_reprocess(meeting.id, expected_speakers=2)
    assert overwritten is not None
    assert overwritten.expected_speakers == 2

    reset = db.prepare_reprocess(meeting.id, reset_expected_speakers=True)
    assert reset is not None
    assert reset.expected_speakers is None


def test_create_meeting_persists_asr_provider(db: Database, make_meeting: MakeMeeting) -> None:
    default = make_meeting(title="padrao")
    cohere = make_meeting(title="cohere", asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    as_text = make_meeting(title="texto", asr_provider="cohere_transcribe")

    assert default.asr_provider is ASRProvider.FASTER_WHISPER
    assert cohere.asr_provider is ASRProvider.COHERE_TRANSCRIBE
    assert as_text.asr_provider is ASRProvider.COHERE_TRANSCRIBE
    record = db.get_meeting_record(cohere.id)
    assert record is not None
    assert record["asr_provider"] == "cohere_transcribe"
    detail = db.get_meeting_detail(cohere.id)
    assert detail is not None
    assert detail.meeting.asr_provider is ASRProvider.COHERE_TRANSCRIBE
    with pytest.raises(ValueError):
        make_meeting(title="invalido", asr_provider="whisper_cpp")


def test_reprocess_preserves_or_switches_asr_provider(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting(asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    db.update_meeting_status(meeting.id, MeetingStatus.FAILED, 30, error_code="asr_failed")

    kept = db.prepare_reprocess(meeting.id, asr_provider=None)
    assert kept is not None
    assert kept.asr_provider is ASRProvider.COHERE_TRANSCRIBE

    switched = db.prepare_reprocess(meeting.id, asr_provider=ASRProvider.FASTER_WHISPER)
    assert switched is not None
    assert switched.asr_provider is ASRProvider.FASTER_WHISPER
    assert switched.status is MeetingStatus.RECEIVED

    back = db.prepare_reprocess(meeting.id, asr_provider="cohere_transcribe")
    assert back is not None
    assert back.asr_provider is ASRProvider.COHERE_TRANSCRIBE
    with pytest.raises(ValueError):
        db.prepare_reprocess(meeting.id, asr_provider="invalido")
    record = db.get_meeting_record(meeting.id)
    assert record is not None
    assert record["asr_provider"] == "cohere_transcribe"


def test_preparing_model_is_active_and_recovered_after_restart(
    db: Database, make_meeting: MakeMeeting
) -> None:
    assert MeetingStatus.PREPARING_MODEL in ACTIVE_STATUSES
    assert STAGE_PROGRESS[MeetingStatus.PREPARING_MODEL] == 25
    meeting = make_meeting(asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    assert db.update_meeting_status(meeting.id, MeetingStatus.PREPARING_MODEL, 25)
    status = db.get_meeting_status(meeting.id)
    assert status is not None
    assert status.stage_label == "Preparando modelo de transcrição"

    assert db.recover_interrupted_jobs() == 1

    status = db.get_meeting_status(meeting.id)
    assert status is not None
    assert status.status is MeetingStatus.FAILED
    assert status.error_code == "server_restarted"


def test_reprocess_save_pipeline_result_replaces_previous_results(
    db: Database, completed_meeting: MeetingSummaryOut, pipeline_data: dict[str, Any]
) -> None:
    _rename(db, completed_meeting.id, SPEAKER_01="Ana")
    shorter = {
        "speakers": pipeline_data["speakers"][:1],
        "segments": [
            s.model_copy(update={"id": f"novo-{s.seq_index}"})
            for s in pipeline_data["segments"][:1]
        ],
        "minutes": MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE, summary="Nova ata"),
    }
    assert db.save_pipeline_result(completed_meeting.id, **shorter)
    detail = db.get_meeting_detail(completed_meeting.id)
    assert detail is not None
    assert [s.speaker_key for s in detail.speakers] == ["SPEAKER_01"]
    assert detail.speakers[0].display_name == "Falante 1"
    assert [s.id for s in detail.segments] == ["novo-0"]
    assert detail.minutes is not None
    assert detail.minutes.summary == "Nova ata"
    assert detail.minutes.is_edited is False


def test_save_pipeline_result_returns_false_for_deleted_meeting(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    meeting = make_meeting()
    db.delete_meeting_hard(meeting.id)
    assert db.save_pipeline_result(meeting.id, **pipeline_data) is False
    assert all(count == 0 for count in db.count_rows(meeting.id).values())


def test_jobs_create_and_finish(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting()
    job_id = db.create_job(meeting.id, "small", "pyannote+titanet")
    db.finish_job(job_id, "completed", 1234)
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM processing_jobs WHERE id = ?", (job_id,)).fetchone()
    assert row["status"] == "completed"
    assert row["duration_ms"] == 1234
    assert row["finished_at"]
    with pytest.raises(ValueError, match="invalido"):
        db.finish_job(job_id, "invalido", 1)


# --- Detalhe e renomeacao global (RF-06) ----------------------------------------------------


def test_detail_joins_speaker_names_into_segments(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    detail = db.get_meeting_detail(completed_meeting.id)
    assert detail is not None
    assert [s.seq_index for s in detail.segments] == [0, 1, 2]
    assert [s.speaker_name for s in detail.segments] == ["Falante 1", "Falante 2", "Falante 1"]
    assert detail.meeting.status is MeetingStatus.COMPLETED
    assert detail.minutes is not None
    assert detail.minutes.action_items[0].owner_label == "Falante 1"
    assert db.get_meeting_detail("nao-existe") is None


def test_speaker_rename_propagates_to_segments_and_minutes(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    result = _rename(db, completed_meeting.id, SPEAKER_01="André")

    assert result is not None
    names = {s.speaker_key: s.display_name for s in result.speakers}
    assert names == {"SPEAKER_01": "André", "SPEAKER_02": "Falante 2"}
    assert result.minutes is not None
    assert result.minutes.action_items[0].owner_label == "André"
    assert result.minutes.action_items[0].action == "André envia o relatorio."
    assert result.minutes.summary.startswith("André e Falante 2")

    detail = Database(db.db_path).get_meeting_detail(completed_meeting.id)
    assert detail is not None
    by_key = {s.speaker_key: s.speaker_name for s in detail.segments}
    assert by_key == {"SPEAKER_01": "André", "SPEAKER_02": "Falante 2"}
    assert all(s.speaker_name == "André" for s in detail.segments if s.speaker_key == "SPEAKER_01")
    assert detail.minutes is not None
    assert detail.minutes.action_items[0].owner_label == "André"
    assert detail.speakers[0].default_label == "Falante 1"


def test_speaker_rename_updates_topics_and_swaps_without_chaining(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    result = _rename(db, completed_meeting.id, SPEAKER_01="Falante 2", SPEAKER_02="Falante 1")
    assert result is not None
    assert result.minutes is not None
    assert result.minutes.summary == "Falante 2 e Falante 1 revisaram o cronograma do projeto."
    assert result.minutes.topics_and_decisions[0].text.startswith("Falante 1 decidiu")
    assert result.minutes.action_items[0].owner_label == "Falante 2"


def test_speaker_rename_respects_word_boundaries(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    db.update_minutes(
        completed_meeting.id,
        MinutesPatchRequest(summary="Falante 1 falou com Falante 10 e Falante 1."),
    )
    result = _rename(db, completed_meeting.id, SPEAKER_01="Bia")
    assert result is not None
    assert result.minutes is not None
    assert result.minutes.summary == "Bia falou com Falante 10 e Bia."


def test_speaker_rename_skips_ambiguous_old_name_in_free_text(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    _rename(db, completed_meeting.id, SPEAKER_01="Ana", SPEAKER_02="Ana")
    result = _rename(db, completed_meeting.id, SPEAKER_01="Carla")
    assert result is not None
    assert result.minutes is not None
    assert result.minutes.action_items[0].owner_label == "Carla"
    assert "Carla" not in result.minutes.summary


def test_speaker_rename_unknown_key_rolls_back(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    with pytest.raises(UnknownSpeakerError):
        _rename(db, completed_meeting.id, SPEAKER_01="Ana", SPEAKER_09="Zeca")
    detail = db.get_meeting_detail(completed_meeting.id)
    assert detail is not None
    assert {s.display_name for s in detail.speakers} == {"Falante 1", "Falante 2"}
    assert _rename(db, "nao-existe", SPEAKER_01="Ana") is None


def test_speaker_rename_before_pipeline_result_is_rejected(
    db: Database, make_meeting: MakeMeeting
) -> None:
    meeting = make_meeting()
    with pytest.raises(UnknownSpeakerError):
        _rename(db, meeting.id, SPEAKER_01="Ana")


# --- Edicao da ata (RF-08, camada de dados) --------------------------------------------------


def test_update_minutes_marks_edited_and_updates_title(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    patch = MinutesPatchRequest(
        title="  Comite   de obras  ",
        summary="Resumo revisado.",
        topics_and_decisions=[TopicDecisionItem(text="Tema manual", evidence_segment_ids=[])],
        action_items=[
            ActionItem(action="Ligar para o fornecedor", owner_speaker_key="SPEAKER_02",
                       owner_label="qualquer"),
            ActionItem(action="Revisar orcamento"),
        ],
    )
    result = db.update_minutes(completed_meeting.id, patch)

    assert result is not None
    assert result.meeting.title == "Comite de obras"
    assert result.minutes is not None
    assert result.minutes.is_edited is True
    assert result.minutes.summary == "Resumo revisado."
    assert result.minutes.action_items[0].owner_label == "Falante 2"
    assert result.minutes.action_items[1].owner_label == "A definir"
    stored = db.get_meeting_detail(completed_meeting.id)
    assert stored is not None
    assert stored.minutes == result.minutes
    assert db.update_minutes("nao-existe", patch) is None


def test_update_minutes_rejects_unknown_owner_and_missing_minutes(
    db: Database, completed_meeting: MeetingSummaryOut, make_meeting: MakeMeeting
) -> None:
    bad = MinutesPatchRequest(action_items=[ActionItem(action="x", owner_speaker_key="SPEAKER_07")])
    with pytest.raises(UnknownSpeakerError):
        db.update_minutes(completed_meeting.id, bad)

    fresh = make_meeting()
    title_only = db.update_minutes(fresh.id, MinutesPatchRequest(title="Novo titulo"))
    assert title_only is not None
    assert title_only.meeting.title == "Novo titulo"
    assert title_only.minutes is None
    with pytest.raises(MinutesNotReadyError):
        db.update_minutes(fresh.id, MinutesPatchRequest(summary="sem ata"))


def test_replace_minutes_resets_edited_flag(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    db.update_minutes(completed_meeting.id, MinutesPatchRequest(summary="manual"))
    regenerated = db.replace_minutes(
        completed_meeting.id,
        MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE, summary="regenerada"),
    )
    assert regenerated is not None
    assert regenerated.is_edited is False
    assert regenerated.summary == "regenerada"
    assert regenerated.topics_and_decisions == []
    assert db.replace_minutes("nao-existe", regenerated) is None


# --- Historico (RF-10) -----------------------------------------------------------------------


def test_history_lists_newest_first_with_pagination(
    db: Database, make_meeting: MakeMeeting
) -> None:
    created = [make_meeting(title=f"Reuniao {i}") for i in range(5)]
    with db.connect() as conn:
        for i, meeting in enumerate(created):
            conn.execute(
                "UPDATE meetings SET created_at = ? WHERE id = ?",
                (f"2026-03-0{i + 1}T09:00:00-03:00", meeting.id),
            )
    page = db.list_meetings(limit=2, offset=1)
    assert page.total == 5
    assert (page.limit, page.offset) == (2, 1)
    assert [m.title for m in page.items] == ["Reuniao 3", "Reuniao 2"]
    assert db.list_meetings(limit=1000).limit == 100
    assert db.list_meetings(limit=0, offset=-5).items[0].title == "Reuniao 4"


def test_history_search_by_title_ignores_accents_and_case(
    db: Database, make_meeting: MakeMeeting
) -> None:
    make_meeting(title="Reunião de Orçamento")
    make_meeting(title="Planejamento semanal")
    for query in ("orcamento", "ORÇAMENTO", "reuniao de"):
        result = db.list_meetings(q=query)
        assert [m.title for m in result.items] == ["Reunião de Orçamento"], query
    assert db.list_meetings(q="inexistente").total == 0
    assert fold_text("Ação É") == "acao e"


def test_history_search_by_brazilian_date(db: Database, make_meeting: MakeMeeting) -> None:
    first = make_meeting(title="Primeira")
    second = make_meeting(title="Segunda")
    with db.connect() as conn:
        conn.execute(
            "UPDATE meetings SET created_at = '2026-05-07T10:00:00-03:00' WHERE id = ?",
            (first.id,),
        )
        conn.execute(
            "UPDATE meetings SET created_at = '2026-06-08T10:00:00-03:00' WHERE id = ?",
            (second.id,),
        )
    for query in ("07/05/2026", "7/5", "07/05/26", "2026-05-07"):
        assert [m.title for m in db.list_meetings(q=query).items] == ["Primeira"], query
    assert db.list_meetings(q="31/02").total == 0


# --- Exclusao definitiva (RF-10 / RNF-06 / LGPD) ---------------------------------------------


def test_delete_hard_cascades_all_tables(
    db: Database, completed_meeting: MeetingSummaryOut
) -> None:
    db.create_job(completed_meeting.id, "small", "sherpa")
    before = db.count_rows(completed_meeting.id)
    assert all(before[t] > 0 for t in TABLES)
    record = db.get_meeting_record(completed_meeting.id)
    assert record is not None

    deleted, audio_path = db.delete_meeting_hard(completed_meeting.id)

    assert deleted is True
    assert audio_path == record["audio_path"]
    assert db.count_rows(completed_meeting.id) == dict.fromkeys(TABLES, 0)
    assert db.get_meeting_detail(completed_meeting.id) is None
    assert db.get_meeting_status(completed_meeting.id) is None
    assert db.delete_meeting_hard(completed_meeting.id) == (False, None)


def test_delete_keeps_other_meetings_intact(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    keep = make_meeting(title="Manter")
    gone = make_meeting(title="Apagar")
    db.save_pipeline_result(keep.id, **pipeline_data)
    db.delete_meeting_hard(gone.id)
    assert db.get_meeting_detail(keep.id) is not None
    assert db.list_meetings().total == 1


def test_delete_secure_delete_and_no_residue_on_disk(
    db: Database, make_meeting: MakeMeeting, pipeline_data: dict[str, Any]
) -> None:
    marker = "MARCADORLGPDZ"
    meeting = make_meeting(title=f"Titulo {marker}")
    segments = [
        s.model_copy(
            update={"id": f"lgpd-{s.seq_index}", "text": f"{s.text} {marker}{s.seq_index}"}
        )
        for s in pipeline_data["segments"]
    ]
    minutes = pipeline_data["minutes"].model_copy(update={"summary": f"Resumo {marker}"})
    db.save_pipeline_result(meeting.id, pipeline_data["speakers"], segments, minutes)
    _rename(db, meeting.id, SPEAKER_01=f"Nome{marker}")
    other = make_meeting(title="Outra reuniao")
    db.save_pipeline_result(other.id, **pipeline_data)

    needle = marker.encode("utf-8")
    on_disk = b"".join(p.read_bytes() for p in db.db_path.parent.iterdir() if p.is_file())
    assert needle in on_disk  # sanidade: o marcador estava gravado antes da exclusao

    deleted, audio_path = db.delete_meeting_hard(meeting.id)
    assert deleted
    assert audio_path is not None
    shutil.rmtree(Path(audio_path).parent)

    with db.connect() as conn:
        assert conn.execute("PRAGMA secure_delete").fetchone()[0] == 1
    assert not Path(audio_path).parent.exists()
    files = [p for p in db.db_path.parent.iterdir() if p.is_file()]
    assert db.db_path in files
    for path in files:
        assert needle not in path.read_bytes(), path.name
    assert db.get_meeting_detail(other.id) is not None
