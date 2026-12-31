"""Banco e contratos do modelo da ata (#263, M1; RF-02, RF-04, RF-05, RF-11)."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path

import pytest

from cras_atas.db import SCHEMA_SQL, TABLES, Database
from cras_atas.schemas import (
    AIStatus,
    AlignedSegmentData,
    AlignedSpeakerData,
    MeetingDetailResponse,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesProvider,
    MinutesRegenerateResponse,
    SpeakerUpdateItem,
)
from cras_atas.services.ai.contracts import (
    CLAUDE_ALIASES,
    EXPERIMENTAL_PROFILES,
    MODEL_NAME,
    PROVIDER_PROFILES,
    ConnectorError,
    ExperimentalProfile,
    model_options,
    stored_model_name,
)
from cras_atas.services.export import render_minutes_json

MakeMeeting = Callable[..., MeetingSummaryOut]

NEW_MINUTES_COLUMNS = ("model_requested", "model_reported", "model_stamp")


def test_model_options_pinned_to_exact_version() -> None:
    assert CLAUDE_ALIASES == ("opus", "sonnet", "haiku")
    assert model_options(EXPERIMENTAL_PROFILES, "claude") == CLAUDE_ALIASES
    claude = EXPERIMENTAL_PROFILES["claude"]
    other = ExperimentalProfile(claude.availability, None, None, None, "2.1.333")
    assert model_options({"claude": other}, "claude") == ()
    assert model_options(PROVIDER_PROFILES, "claude") == ()
    assert model_options(EXPERIMENTAL_PROFILES, "chatgpt") == ()
    assert model_options({}, "claude") == ()


@pytest.mark.parametrize(
    "value",
    ["", "-x", ".x", "a b", "opus\n", "a" * 65, "a;b", "%X%", 'a"b', "opus[2m]", "[1m]"],
)
def test_model_name_format_rejects_hostile_values(value: str) -> None:
    assert MODEL_NAME.fullmatch(value) is None


@pytest.mark.parametrize("value", ["opus", "claude-opus-5-5", "opus[1m]", "a" * 64])
def test_model_name_format_accepts_cli_names(value: str) -> None:
    assert MODEL_NAME.fullmatch(value) is not None


@pytest.mark.parametrize(
    "value",
    [None, "", "a" * 129, "a b", "a\tb", "a\x00b", "a\\b", "/x", "~x", ".x", "C:x", "d:/x"],
)
def test_stored_model_name_drops_empty_long_and_path_like_values(value: str | None) -> None:
    assert stored_model_name(value) is None


@pytest.mark.parametrize("value", ["gpt-ficticio", "vendor/model:latest", "a" * 128])
def test_stored_model_name_keeps_plain_names(value: str) -> None:
    assert stored_model_name(value) == value


def test_connector_error_keeps_only_the_code_in_args() -> None:
    plain = ConnectorError(AIStatus.UNAVAILABLE)
    assert plain.model_unavailable is None
    signal = ConnectorError(AIStatus.UNAVAILABLE, model_unavailable="opus")
    assert signal.model_unavailable == "opus"
    assert signal.args == plain.args == ("unavailable",)
    assert str(signal) == "unavailable"


def test_new_response_fields_default_to_null() -> None:
    minutes = MinutesOut(provider=MinutesProvider.CLAUDE)
    assert minutes.model_requested is None and minutes.model_reported is None
    assert MinutesRegenerateResponse(minutes=minutes).model_unavailable is None
    assert MeetingDetailResponse.model_fields["model_unavailable"].default is None


def test_model_choice_is_saved_per_provider_and_cleared(db: Database) -> None:
    assert db.get_ai_model_choice("claude") is None
    db.set_ai_model_choice("claude", "opus")
    db.set_ai_model_choice("claude", "sonnet")
    assert Database(db.db_path).get_ai_model_choice("claude") == "sonnet"
    assert db.get_ai_model_choice("chatgpt") is None
    db.set_ai_model_choice("claude", None)
    assert db.get_ai_model_choice("claude") is None
    assert "ai_model_choice" not in TABLES
    with pytest.raises(ValueError):
        db.set_ai_model_choice("outro", "opus")


def _minutes(**extra: object) -> MinutesOut:
    return MinutesOut(
        provider=MinutesProvider.CLAUDE,
        summary="Resumo ficticio de Falante 1.",
        model_requested="sonnet",
        model_reported="claude-sonnet-ficticio",
        **extra,
    )


def _pipeline(db: Database, meeting_id: str, minutes: MinutesOut | None, **extra: object) -> None:
    speakers = [
        AlignedSpeakerData(
            speaker_key="SPEAKER_01",
            default_label="Falante 1",
            segment_count=1,
            talk_time_sec=1.0,
        )
    ]
    segments = [
        AlignedSegmentData(
            id=f"{meeting_id}-1",
            seq_index=0,
            start_sec=0.0,
            end_sec=1.0,
            speaker_key="SPEAKER_01",
            text="Fala ficticia.",
        )
    ]
    assert db.save_pipeline_result(meeting_id, speakers, segments, minutes, **extra)


def _record(db: Database, meeting_id: str) -> tuple[str | None, str | None]:
    detail = db.get_meeting_detail(meeting_id)
    assert detail is not None and detail.minutes is not None
    return detail.minutes.model_requested, detail.minutes.model_reported


SENT = ("sonnet", "claude-sonnet-ficticio")


def test_model_survives_edit_rename_and_detach(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting()
    _pipeline(db, meeting.id, _minutes())
    assert _record(db, meeting.id) == SENT

    edited = db.update_minutes(meeting.id, MinutesPatchRequest(summary="Texto de Falante 1."))
    assert edited is not None and edited.minutes is not None
    assert (edited.minutes.model_requested, edited.minutes.model_reported) == SENT

    renamed = db.update_speakers_and_propagate(
        meeting.id, [SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="Pessoa Ficticia")]
    )
    assert renamed is not None and renamed.minutes is not None
    assert renamed.minutes.summary == "Texto de Pessoa Ficticia."
    assert (renamed.minutes.model_requested, renamed.minutes.model_reported) == SENT

    _pipeline(db, meeting.id, None, skip_reason="unavailable", requested_provider="claude")
    detail = db.get_meeting_detail(meeting.id)
    assert detail is not None and detail.minutes is not None
    assert detail.minutes.from_previous_transcript is True
    assert _record(db, meeting.id) == SENT


def test_replaced_minutes_take_the_new_record(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting()
    _pipeline(db, meeting.id, _minutes())
    replaced = db.replace_minutes(
        meeting.id, MinutesOut(provider=MinutesProvider.CHATGPT, model_requested="default")
    )
    assert replaced is not None
    assert (replaced.model_requested, replaced.model_reported) == ("default", None)


def test_skip_model_only_shows_for_unavailable(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting()

    def shown() -> str | None:
        detail = db.get_meeting_detail(meeting.id)
        assert detail is not None
        return detail.model_unavailable

    _pipeline(db, meeting.id, None, skip_reason="unavailable", skip_model="opus")
    assert shown() == "opus"
    _pipeline(db, meeting.id, None, skip_reason="network", skip_model="opus")
    assert shown() is None
    fingerprint = db.get_minutes_fingerprint(meeting.id)
    assert fingerprint is not None
    assert db.set_minutes_skip(
        meeting.id, "claude", "unavailable", fingerprint, skip_model="default"
    )
    assert shown() == "default"
    _pipeline(db, meeting.id, None, skip_reason="unavailable")
    assert shown() is None
    _pipeline(db, meeting.id, None, skip_reason="unavailable", skip_model="env")
    db.replace_minutes(meeting.id, _minutes())
    with db.connect() as conn:
        assert conn.execute("SELECT minutes_skip_model FROM meetings").fetchone()[0] is None


def _previous_schema() -> str:
    """Esquema anterior a esta fatia: o atual sem as quatro colunas novas."""
    dropped = (*NEW_MINUTES_COLUMNS, "minutes_skip_model")
    lines = SCHEMA_SQL.splitlines()
    kept = [line for line in lines if not any(name in line for name in dropped)]
    assert len(kept) == len(lines) - 4
    base = "\n".join(kept)
    last_lines = ("minutes_skip_reason TEXT", "from_previous_transcript INTEGER NOT NULL DEFAULT 0")
    for last in last_lines:
        assert f"{last},\n);" in base
        base = base.replace(f"{last},\n);", f"{last}\n);", 1)
    return base


def _dump(db_path: Path) -> dict[str, list[tuple[object, ...]]]:
    conn = sqlite3.connect(db_path)
    try:
        return {t: [tuple(r) for r in conn.execute(f"SELECT * FROM {t}")] for t in TABLES}  # noqa: S608
    finally:
        conn.close()


def _schema(db_path: Path) -> dict[str, list[tuple[object, ...]]]:
    conn = sqlite3.connect(db_path)
    try:
        names = [*TABLES, "ai_model_choice"]
        return {t: [tuple(r) for r in conn.execute(f"PRAGMA table_info({t})")] for t in names}
    finally:
        conn.close()


def test_migration_is_additive_and_old_write_hides_model(tmp_path: Path) -> None:
    db_path = tmp_path / "anterior" / "cras_atas.sqlite3"
    db_path.parent.mkdir(parents=True)
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(_previous_schema())
        conn.execute(
            "INSERT INTO meetings (id, title, source_type, audio_path, audio_mime, audio_bytes,"
            " status, progress_pct, created_at, updated_at) VALUES ('base-1', 'Reuniao ficticia',"
            " 'upload', 'x.webm', 'audio/webm', 10, 'completed', 100,"
            " '2026-12-01T10:00:00-03:00', '2026-12-01T10:05:00-03:00')"
        )
        conn.execute(
            "INSERT INTO minutes (meeting_id, provider, summary, topics_decisions_json,"
            " action_items_json, is_edited, updated_at) VALUES ('base-1', 'claude',"
            " 'Resumo ficticio.', '[]', '[]', 1, '2026-12-01T10:06:00-03:00')"
        )
        conn.execute(
            "INSERT INTO speakers (id, meeting_id, speaker_key, default_label, display_name,"
            " segment_count, talk_time_sec) VALUES ('falante-1', 'base-1', 'SPEAKER_01',"
            " 'Falante 1', 'Falante 1', 1, 3.0)"
        )
        conn.execute(
            "INSERT INTO segments (id, meeting_id, seq_index, start_sec, end_sec, speaker_key,"
            " text, confidence) VALUES ('trecho-1', 'base-1', 0, 0.0, 3.0, 'SPEAKER_01',"
            " 'Fala ficticia.', 0.9)"
        )
        conn.commit()
    finally:
        conn.close()
    before = _dump(db_path)

    database = Database(db_path)
    database.init_db()
    first = (_dump(db_path), _schema(db_path))
    database.init_db()
    assert (_dump(db_path), _schema(db_path)) == first

    after = first[0]
    added = {"meetings": 1, "minutes": 3}
    for table in TABLES:
        extra = added.get(table, 0)
        assert [row[: len(row) - extra] for row in after[table]][: len(before[table])] == [
            row[: len(before[table][0])] for row in before[table]
        ]
    for table in ("speakers", "segments"):
        assert len(before[table]) == 1 and after[table] == before[table]
    assert after["meetings"][0][-1:] == (None,)
    assert after["minutes"][0][-3:] == (None, None, None)

    fresh = Database(tmp_path / "novo.sqlite3")
    fresh.init_db()
    for table in ("meetings", "minutes"):
        assert [c[1] for c in first[1][table]] == [c[1] for c in _schema(fresh.db_path)[table]]
    assert _record(database, "base-1") == (None, None)

    database.replace_minutes("base-1", _minutes())
    assert _record(database, "base-1") == SENT

    detail = database.get_meeting_detail("base-1")
    assert detail is not None and detail.minutes is not None
    exported = render_minutes_json(detail.meeting, detail.speakers, [], detail.minutes)
    assert "model_requested" not in exported and "model_reported" not in exported

    # A versao anterior regrava a ata sem conhecer o selo (`now_iso` tem precisao de segundo).
    with database.connect() as conn:
        conn.execute("UPDATE minutes SET updated_at = '2030-01-01T00:00:00-03:00'")
    assert _record(database, "base-1") == (None, None)
    renamed = database.update_speakers_and_propagate("base-1", [])
    assert renamed is not None and renamed.minutes is not None
    assert renamed.minutes.model_requested is None
    assert _record(database, "base-1") == (None, None)
