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
        "error_message", "created_at", "updated_at",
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
        "is_edited", "updated_at",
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
