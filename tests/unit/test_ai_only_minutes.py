"""A ata so e gerada com IA (D14, ADR-0021, plano 10, fatia N1): CA-ATA-41 a 47 e 49.

Somente conectores falsos em memoria e dados ficticios: nenhum CLI, processo, rede, login ou
modelo de verdade. Os casos sem IA nunca injetam gerador de ata (o gerador injetado esconderia
o motor local que a D14 tira do produto).
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.main import create_app
from cras_atas.schemas import (
    ActionItem,
    AIStatus,
    AlignedSegmentData,
    AlignedSpeakerData,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesProvider,
    RawASRSegment,
    SpeakerUpdateItem,
    TopicDecisionItem,
)
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_PROVIDERS,
    READY,
    AiCancelledError,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import AiRuntime
from cras_atas.services.minutes import OpenAICompatibleMinutesGenerator
from cras_atas.services.worker import MeetingWorker

API = "/api/v1/meetings"
READY_PROFILES = {
    "claude": ProviderProfile(READY, None, None, None),
    "chatgpt": ProviderProfile(READY, None, None, None),
}
AI_ANSWER = {
    "summary": "O grupo combinou adiar a entrega.",
    "topics_and_decisions": [],
    "action_items": [],
}
FAILURES = tuple(
    code
    for code in AIStatus
    if code not in (AIStatus.UNKNOWN, AIStatus.CONNECTED, AIStatus.TURNED_OFF)
)
NOT_CONNECTED = "ai_not_connected"


class FakeConnector:
    def __init__(self, provider: str) -> None:
        self.provider = provider
        self.answer: object = AI_ANSWER
        self.error: BaseException | None = None
        self.on_complete: Callable[[], None] | None = None
        self.calls = 0

    def check(self) -> AIStatus:
        return AIStatus.CONNECTED

    def complete(self, prompt: MinutesPrompt, *, deadline: float, cancelled: Any) -> str:
        self.calls += 1
        if self.on_complete is not None:
            self.on_complete()
        if self.error is not None:
            raise self.error
        if isinstance(self.answer, str):
            return self.answer
        return json.dumps(self.answer, ensure_ascii=False)


class SilentASR(FakeASR):
    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        return []


def _fakes() -> dict[str, FakeConnector]:
    return {provider: FakeConnector(provider) for provider in AI_PROVIDERS}


def _runtime(settings: Settings, db: Database, fakes: dict[str, FakeConnector]) -> AiRuntime:
    return AiRuntime(settings, db, connectors=fakes, profiles=READY_PROFILES)  # type: ignore[arg-type]


def _process(
    settings: Settings,
    db: Database,
    meeting_id: str,
    runtime: AiRuntime | None,
    *,
    asr: FakeASR | None = None,
    stages: list[str] | None = None,
) -> None:
    worker = MeetingWorker(
        settings,
        db,
        asr=asr or FakeASR(),
        diarizer=FakeDiarizer(),
        decoder=lambda path: (np.zeros(1600, dtype=np.float32), 10.0),
    )
    if stages is not None:
        original = db.update_meeting_status

        def record(mid: str, status: MeetingStatus, *args: Any, **kwargs: Any) -> bool:
            stages.append(str(status))
            return original(mid, status, *args, **kwargs)

        db.update_meeting_status = record  # type: ignore[method-assign]
    worker.start()
    try:
        assert worker.submit(meeting_id, ai_runtime=runtime)
        assert worker.wait_idle(15)
    finally:
        worker.shutdown(wait=True)


def _detail(db: Database, meeting_id: str) -> Any:
    detail = db.get_meeting_detail(meeting_id)
    assert detail is not None
    return detail


def _raw_minutes(db: Database, meeting_id: str) -> dict[str, Any] | None:
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM minutes WHERE meeting_id = ?", (meeting_id,)).fetchone()
    return dict(row) if row is not None else None


def _assert_transcript_only(
    db: Database, meeting_id: str, reason: str, requested: str | None
) -> None:
    detail = _detail(db, meeting_id)
    assert detail.meeting.status == MeetingStatus.COMPLETED
    assert detail.meeting.has_minutes is False
    assert detail.segments
    assert detail.minutes is None
    assert _raw_minutes(db, meeting_id) is None
    assert str(detail.minutes_skip_reason) == reason
    assert (
        str(detail.minutes_requested_provider) if detail.minutes_requested_provider else None
    ) == requested


def _seed(
    db: Database,
    settings: Settings,
    *,
    provider: MinutesProvider | None = None,
    title: str = "Reunião fictícia",
) -> tuple[str, list[AlignedSegmentData]]:
    """Reuniao concluida com 2 falantes ficticios; com `provider`, ja com ata."""
    meeting_id = str(uuid.uuid4())
    audio_dir = settings.audio_root_dir / meeting_id
    audio_dir.mkdir(parents=True, exist_ok=True)
    audio_path = audio_dir / "ficticio.wav"
    audio_path.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
    db.create_meeting(
        meeting_id=meeting_id,
        title=title,
        source_type="upload",
        audio_path=str(audio_path),
        audio_mime="audio/wav",
        audio_bytes=audio_path.stat().st_size,
        consent_confirmed_at=None,
        expected_speakers=None,
        asr_provider="faster_whisper",
    )
    speakers = [
        AlignedSpeakerData(
            speaker_key="SPEAKER_01", default_label="Falante 1", segment_count=1, talk_time_sec=3.0
        ),
        AlignedSpeakerData(
            speaker_key="SPEAKER_02", default_label="Falante 2", segment_count=1, talk_time_sec=3.0
        ),
    ]
    segments = [
        AlignedSegmentData(
            seq_index=0,
            start_sec=0.0,
            end_sec=3.0,
            speaker_key="SPEAKER_01",
            text="Bom dia, vamos revisar o cronograma.",
            confidence=0.9,
        ),
        AlignedSegmentData(
            seq_index=1,
            start_sec=3.0,
            end_sec=6.0,
            speaker_key="SPEAKER_02",
            text="Decidimos adiar a entrega.",
            confidence=0.9,
        ),
    ]
    minutes = None
    if provider is not None:
        minutes = MinutesOut(
            provider=provider,
            summary="Falante 1 abriu a reunião fictícia.",
            topics_and_decisions=[
                TopicDecisionItem(
                    text="Falante 2 propôs adiar.", evidence_segment_ids=[segments[1].id]
                )
            ],
            action_items=[
                ActionItem(
                    action="Falante 1 revisa o cronograma.",
                    owner_speaker_key="SPEAKER_01",
                    owner_label="Falante 1",
                    evidence_segment_ids=[segments[0].id],
                )
            ],
        )
    assert db.save_pipeline_result(meeting_id, speakers, segments, minutes)
    assert db.update_meeting_status(meeting_id, MeetingStatus.COMPLETED, 100, duration_sec=6.0)
    return meeting_id, segments


def _app(settings: Settings, fakes: dict[str, FakeConnector]) -> FastAPI:
    return create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=READY_PROFILES,
    )


@pytest.fixture
def ai_app(settings: Settings) -> Iterator[tuple[TestClient, FastAPI, dict[str, FakeConnector]]]:
    fakes = _fakes()
    app = _app(settings, fakes)
    with TestClient(app) as client:
        yield client, app, fakes


def _turn_on(app: FastAPI, provider: str = "claude") -> None:
    app.state.ai_runtime.turn_on(provider, AI_CONSENT_VERSION)


def _regenerate(client: TestClient, meeting_id: str, **body: Any) -> Any:
    return client.post(f"{API}/{meeting_id}/minutes/regenerate", json=body or None)


def _dump(db: Database) -> list[str]:
    with db.connect() as conn:
        rows = [
            (table, tuple(row))
            for table in ("meetings", "speakers", "segments", "minutes")
            for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")  # noqa: S608
        ]
    return [repr(row) for row in rows]


def _wait(app: FastAPI, meeting_id: str) -> None:
    # `wait_idle` volta antes do status final: o worker libera a fila antes de gravar `completed`.
    deadline = time.monotonic() + 15
    while app.state.db.get_meeting_status(meeting_id).status not in ("completed", "failed"):
        assert time.monotonic() < deadline
        time.sleep(0.02)


# --- CA-ATA-41: sem IA, so a transcricao -------------------------------------------------


@pytest.mark.parametrize("case", ["no_runtime", "turned_off", "logged_in_but_not_enabled"])
def test_without_ai_saves_transcript_only(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    case: str,
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    if case == "turned_off":
        runtime.turn_on("claude", AI_CONSENT_VERSION)
        runtime.turn_off()
    if case == "logged_in_but_not_enabled":
        db.save_ai_provider_status("claude", AIStatus.CONNECTED)
    meeting = make_meeting()
    stages: list[str] = []

    _process(settings, db, meeting.id, None if case == "no_runtime" else runtime, stages=stages)

    _assert_transcript_only(db, meeting.id, NOT_CONNECTED, None)
    assert "generating_minutes" not in stages
    assert stages[-1] == "completed"
    assert sum(fake.calls for fake in fakes.values()) == 0


def test_upload_and_reprocess_without_ai_follow_the_same_rule(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]], tmp_path: Path
) -> None:
    client, app, fakes = ai_app
    audio = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0)
    with audio.open("rb") as fh:
        response = client.post(
            API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
        )
    assert response.status_code == 201, response.text
    meeting_id = response.json()["id"]
    _wait(app, meeting_id)
    _assert_transcript_only(app.state.db, meeting_id, NOT_CONNECTED, None)

    assert client.post(f"{API}/{meeting_id}/reprocess").status_code == 202
    _wait(app, meeting_id)

    _assert_transcript_only(app.state.db, meeting_id, NOT_CONNECTED, None)
    body = client.get(f"{API}/{meeting_id}").json()
    assert body["minutes"] is None
    assert body["minutes_skip_reason"] == NOT_CONNECTED
    assert body["meeting"]["has_minutes"] is False
    assert client.get(API).json()["items"][0]["has_minutes"] is False
    assert sum(fake.calls for fake in fakes.values()) == 0


# --- CA-ATA-42: falha da IA --------------------------------------------------------------


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        *[(ConnectorError(code), code.value) for code in FAILURES],
        ("isto nao e uma ata", "invalid_output"),
        (RuntimeError("erro ficticio"), "unavailable"),
        (AiCancelledError(), "unknown"),
    ],
    ids=[*[code.value for code in FAILURES], "resposta_invalida", "excecao", "app_fechando"],
)
def test_each_ai_failure_keeps_transcript_without_minutes(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    failure: object,
    reason: str,
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    if isinstance(failure, BaseException):
        fakes["claude"].error = failure
    else:
        fakes["claude"].answer = failure
    meeting = make_meeting()

    _process(settings, db, meeting.id, runtime)

    _assert_transcript_only(db, meeting.id, reason, "claude")
    assert fakes["claude"].calls == 1


@pytest.mark.parametrize("moment", ["during_call", "before_save"])
def test_turn_off_during_or_before_save_keeps_transcript(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    moment: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    if moment == "during_call":
        fakes["claude"].on_complete = runtime.turn_off
    else:
        original = db.save_pipeline_result
        done: list[bool] = []

        def turn_off_then_save(*args: Any, **kwargs: Any) -> bool:
            if not done:
                done.append(True)
                runtime.turn_off()
            return original(*args, **kwargs)

        monkeypatch.setattr(db, "save_pipeline_result", turn_off_then_save)
    meeting = make_meeting()

    _process(settings, db, meeting.id, runtime)

    _assert_transcript_only(db, meeting.id, "turned_off", "claude")
    assert fakes["claude"].calls == 1


# --- CA-ATA-43: gerar sem IA -------------------------------------------------------------


@pytest.mark.parametrize("with_minutes", [False, True])
def test_regenerate_without_ai_is_409_and_writes_nothing(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]],
    settings: Settings,
    with_minutes: bool,
) -> None:
    client, app, fakes = ai_app
    db = app.state.db
    provider = MinutesProvider.LOCAL_EXTRACTIVE if with_minutes else None
    meeting_id, _ = _seed(db, settings, provider=provider)
    if with_minutes:
        assert db.update_minutes(meeting_id, MinutesPatchRequest(summary="Editada.")) is not None
    before = _dump(db)

    # `ai_not_connected` vem antes de `minutes_edited`, com ou sem `force`.
    for body in ({}, {"force": True}, {"engine": "active"}):
        response = _regenerate(client, meeting_id, **body)
        assert response.status_code == 409, response.text
        assert response.json()["error"] == {
            "code": NOT_CONNECTED,
            "message": "Nenhuma IA está conectada. Conecte uma em Ajustes para gerar a ata.",
        }

    assert _dump(db) == before
    assert sum(fake.calls for fake in fakes.values()) == 0


def test_engine_local_is_400(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]], settings: Settings
) -> None:
    client, app, fakes = ai_app
    _turn_on(app)
    meeting_id, _ = _seed(app.state.db, settings)

    response = _regenerate(client, meeting_id, engine="local")

    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "validation_error"
    assert _raw_minutes(app.state.db, meeting_id) is None
    assert fakes["claude"].calls == 0


# --- CA-ATA-44: falha ao gerar de novo ---------------------------------------------------


@pytest.mark.parametrize(
    ("failure", "reason"),
    [(ConnectorError(AIStatus.USAGE_LIMIT), "usage_limit"), (RuntimeError("x"), "unavailable")],
)
def test_failed_regenerate_without_minutes_is_not_generated(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]],
    settings: Settings,
    failure: BaseException,
    reason: str,
) -> None:
    client, app, fakes = ai_app
    db = app.state.db
    _turn_on(app)
    fakes["claude"].error = failure
    meeting_id, _ = _seed(db, settings)

    response = _regenerate(client, meeting_id)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "minutes": None,
        "outcome": "not_generated",
        "ai_error": reason,
        "model_unavailable": None,
    }
    _assert_transcript_only(db, meeting_id, reason, "claude")
    assert fakes["claude"].calls == 1


@pytest.mark.parametrize("kind", ["ai", "local", "edited"])
def test_failed_regenerate_keeps_existing_minutes(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]],
    settings: Settings,
    kind: str,
) -> None:
    client, app, fakes = ai_app
    db = app.state.db
    _turn_on(app)
    fakes["claude"].error = ConnectorError(AIStatus.NETWORK)
    provider = MinutesProvider.CHATGPT if kind == "ai" else MinutesProvider.LOCAL_EXTRACTIVE
    meeting_id, _ = _seed(db, settings, provider=provider)
    if kind == "edited":
        assert db.update_minutes(meeting_id, MinutesPatchRequest(summary="Editada.")) is not None
    before = _dump(db)

    response = _regenerate(client, meeting_id, force=kind == "edited")

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["outcome"], body["ai_error"]) == ("kept", "network")
    assert body["minutes"]["provider"] == provider.value
    assert _dump(db) == before
    assert fakes["claude"].calls == 1


# --- CA-ATA-45: conectar depois ----------------------------------------------------------


def test_connecting_later_sends_nothing_until_generate(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]], settings: Settings
) -> None:
    client, app, fakes = ai_app
    db = app.state.db
    meeting_id, _ = _seed(db, settings)

    _turn_on(app)
    client.get(f"{API}/{meeting_id}")
    client.get(API)
    assert sum(fake.calls for fake in fakes.values()) == 0
    assert _raw_minutes(db, meeting_id) is None

    response = _regenerate(client, meeting_id)

    assert response.status_code == 200, response.text
    assert response.json()["outcome"] == "replaced"
    assert response.json()["minutes"]["provider"] == "claude"
    detail = _detail(db, meeting_id)
    assert detail.meeting.has_minutes is True
    assert detail.minutes_skip_reason is None
    assert detail.minutes_requested_provider is None
    assert fakes["claude"].calls == 1


# --- CA-ATA-46: atas que ja existem ------------------------------------------------------

OLD_SCHEMA = """
CREATE TABLE meetings (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, source_type TEXT NOT NULL,
    audio_path TEXT NOT NULL, audio_mime TEXT NOT NULL, audio_bytes INTEGER NOT NULL,
    duration_sec REAL, expected_speakers INTEGER, consent_confirmed_at TEXT,
    status TEXT NOT NULL, progress_pct INTEGER NOT NULL DEFAULT 0, error_code TEXT,
    error_message TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    asr_provider TEXT NOT NULL DEFAULT 'faster_whisper',
    result_unseen INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE minutes (
    meeting_id TEXT PRIMARY KEY REFERENCES meetings(id) ON DELETE CASCADE,
    provider TEXT NOT NULL, summary TEXT NOT NULL, topics_decisions_json TEXT NOT NULL,
    action_items_json TEXT NOT NULL, is_edited INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL, requested_provider TEXT, fallback_reason TEXT,
    provider_experimental INTEGER NOT NULL DEFAULT 0
);
INSERT INTO meetings VALUES ('antiga', 'Reunião antiga', 'upload', 'a.wav', 'audio/wav', 1,
    6.0, NULL, NULL, 'completed', 100, NULL, NULL, '2026-01-01T10:00:00-03:00',
    '2026-01-01T10:00:00-03:00', 'faster_whisper', 0);
INSERT INTO minutes VALUES ('antiga', 'local_extractive', 'Ata antiga.', '[]', '[]', 1,
    '2026-01-01T10:00:00-03:00', NULL, NULL, 0);
"""


def test_old_database_migrates_without_changing_minutes(tmp_path: Path) -> None:
    path = tmp_path / "antigo.sqlite3"
    with sqlite3.connect(path) as conn:
        conn.executescript(OLD_SCHEMA)
        before = conn.execute("SELECT * FROM minutes").fetchone()
    conn.close()
    database = Database(path)

    database.init_db()
    database.init_db()

    with database.connect() as conn:
        after = tuple(conn.execute("SELECT * FROM minutes").fetchone())
        meeting = tuple(conn.execute("SELECT * FROM meetings").fetchone())
    assert after == (*before, 0, None, None, None)
    assert meeting[-3:] == (None, None, None)
    detail = _detail(database, "antiga")
    assert detail.minutes.from_previous_transcript is False
    assert detail.meeting.has_minutes is True
    assert detail.minutes_skip_reason is None


@pytest.mark.parametrize("case", ["no_ai", "failure", "no_speech"])
def test_reprocess_without_new_minutes_keeps_them(
    settings: Settings, db: Database, case: str
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    meeting_id, old_segments = _seed(db, settings, provider=MinutesProvider.CLAUDE)
    before = _raw_minutes(db, meeting_id)
    assert before is not None
    if case == "failure":
        runtime.turn_on("claude", AI_CONSENT_VERSION)
        fakes["claude"].error = ConnectorError(AIStatus.TIMEOUT)

    assert db.prepare_reprocess(meeting_id) is not None
    _process(settings, db, meeting_id, runtime, asr=SilentASR() if case == "no_speech" else None)

    detail = _detail(db, meeting_id)
    minutes = detail.minutes
    assert minutes is not None
    assert detail.meeting.has_minutes is True
    assert minutes.from_previous_transcript is True
    assert minutes.summary == before["summary"]
    assert [item.text for item in minutes.topics_and_decisions] == ["Falante 2 propôs adiar."]
    assert minutes.topics_and_decisions[0].evidence_segment_ids == []
    action = minutes.action_items[0]
    assert (action.owner_label, action.owner_speaker_key) == ("Falante 1", None)
    assert action.evidence_segment_ids == []
    old_ids = {segment.id for segment in old_segments}
    if case == "no_speech":
        assert detail.meeting.status == MeetingStatus.FAILED
        assert {segment.id for segment in detail.segments} == old_ids
        assert detail.speakers
        assert detail.minutes_skip_reason is None
    else:
        assert detail.meeting.status == MeetingStatus.COMPLETED
        assert not old_ids & {segment.id for segment in detail.segments}
        assert str(detail.minutes_skip_reason) == (NOT_CONNECTED if case == "no_ai" else "timeout")

    # Renomear troca falantes e trechos, nunca o texto da ata anterior.
    frozen = _raw_minutes(db, meeting_id)
    renamed = db.update_speakers_and_propagate(
        meeting_id, [SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="Ana Fictícia")]
    )
    assert renamed is not None
    assert "Ana Fictícia" in [speaker.display_name for speaker in renamed.speakers]
    after = _raw_minutes(db, meeting_id)
    assert after is not None and frozen is not None
    for column in ("summary", "topics_decisions_json", "action_items_json"):
        assert after[column] == frozen[column]

    # A edicao manual mantem a marca; uma ata nova a limpa.
    assert db.update_minutes(meeting_id, MinutesPatchRequest(summary="Editada.")) is not None
    assert _detail(db, meeting_id).minutes.from_previous_transcript is True
    db.replace_minutes(meeting_id, MinutesOut(provider=MinutesProvider.CHATGPT, summary="Nova."))
    detail = _detail(db, meeting_id)
    assert detail.minutes.from_previous_transcript is False
    assert detail.minutes_skip_reason is None
    assert detail.minutes_requested_provider is None


# --- CA-ATA-47: openai_compatible --------------------------------------------------------


def _llm(tmp_path: Path, **kwargs: Any) -> Settings:
    values: dict[str, Any] = {
        "minutes_provider": "openai_compatible",
        "llm_base_url": "http://127.0.0.1:9/v1",
        "llm_model": "modelo-ficticio",
        **kwargs,
    }
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        **values,
    )


def _raise(error: type[httpx.HTTPError]) -> Callable[[httpx.Request], httpx.Response]:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error("falha ficticia", request=request)  # type: ignore[call-arg]

    return handler


@pytest.mark.parametrize(
    ("handler", "reason"),
    [
        (_raise(httpx.ReadTimeout), "timeout"),
        (_raise(httpx.ConnectError), "network"),
        (lambda request: httpx.Response(503), "unavailable"),
        (lambda request: httpx.Response(200, json={"choices": []}), "invalid_output"),
        (lambda request: httpx.Response(200, text="nao e json"), "invalid_output"),
    ],
    ids=["timeout", "rede", "http", "resposta_reprovada", "sem_json"],
)
def test_openai_compatible_failure_or_blocked_writes_no_minutes(
    tmp_path: Path,
    handler: Callable[[httpx.Request], httpx.Response],
    reason: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[httpx.Request] = []

    def recording(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return handler(request)

    original = httpx.Client

    def client_factory(*args: Any, **kwargs: Any) -> httpx.Client:
        return original(transport=httpx.MockTransport(recording))

    monkeypatch.setattr("cras_atas.services.minutes.httpx.Client", client_factory)
    settings = _llm(tmp_path)
    db = Database(settings.db_path)
    db.init_db()
    meeting_id, _ = _seed(db, settings)

    assert db.prepare_reprocess(meeting_id) is not None
    _process(settings, db, meeting_id, _runtime(settings, db, _fakes()))

    _assert_transcript_only(db, meeting_id, reason, "openai_compatible")
    assert len(calls) == 1
    assert "has_minutes" not in calls[0].content.decode("utf-8")


@pytest.mark.parametrize(
    "blocked",
    [{"llm_model": ""}, {"llm_base_url": "https://llm.invalid/v1"}],
    ids=["sem_modelo", "externo_sem_permissao"],
)
def test_openai_compatible_blocked_is_not_an_ai(tmp_path: Path, blocked: dict[str, str]) -> None:
    settings = _llm(tmp_path, **blocked)
    assert settings.is_llm_usable() is False

    def no_http(request: httpx.Request) -> httpx.Response:
        raise AssertionError("adaptador bloqueado nao faz HTTP")

    with httpx.Client(transport=httpx.MockTransport(no_http)) as client:
        meeting = MeetingSummaryOut(
            id="m",
            title="t",
            source_type="upload",
            audio_mime="audio/wav",
            audio_bytes=1,
            status="completed",
            progress_pct=100,
            stage_label="ok",
            created_at="2026-01-01T10:00:00-03:00",
            updated_at="2026-01-01T10:00:00-03:00",
            asr_provider="faster_whisper",
        )
        with pytest.raises(ConnectorError) as caught:
            OpenAICompatibleMinutesGenerator(settings, client=client).generate(meeting, [], [])
    assert caught.value.code == AIStatus.UNAVAILABLE

    fakes = _fakes()
    with TestClient(_app(settings, fakes)) as client_:
        health = client_.get("/api/v1/health").json()
        assert (health["minutes_provider"], health["external_llm_active"]) == (
            "local_extractive",
            False,
        )
        app = client_.app
        db = app.state.db  # type: ignore[attr-defined]
        meeting_id, _ = _seed(db, settings)
        response = _regenerate(client_, meeting_id)
        assert response.status_code == 409, response.text
        assert response.json()["error"]["code"] == NOT_CONNECTED
        assert db.prepare_reprocess(meeting_id) is not None
        _process(settings, db, meeting_id, app.state.ai_runtime)  # type: ignore[attr-defined]
        _assert_transcript_only(db, meeting_id, NOT_CONNECTED, None)


def test_openai_compatible_usable_is_the_engine(tmp_path: Path) -> None:
    settings = _llm(tmp_path)
    assert settings.is_llm_usable() is True
    assert (
        _llm(
            tmp_path, llm_base_url="https://llm.invalid/v1", allow_external_llm=True
        ).is_llm_usable()
        is True
    )
    with TestClient(_app(settings, _fakes())) as client:
        assert client.get("/api/v1/health").json()["minutes_provider"] == "openai_compatible"


# --- CA-ATA-49: exportar a transcricao ---------------------------------------------------


def test_export_transcript_without_minutes(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]], settings: Settings
) -> None:
    client, app, _ = ai_app
    db = app.state.db
    meeting_id, _segments = _seed(db, settings, title="Reunião de teste")

    markdown = client.get(f"{API}/{meeting_id}/export")

    assert markdown.status_code == 200, markdown.text
    assert "transcricao-Reuni" in markdown.headers["content-disposition"]
    text = markdown.text
    assert text.startswith("# Reunião de teste")
    for expected in ("Data e hora", "Falante 1", "Falante 2", "Decidimos adiar a entrega"):
        assert expected in text
    assert "Resumo executivo" not in text

    for query in ("?format=json", "?format=json&include_transcript=true"):
        body = client.get(f"{API}/{meeting_id}/export{query}")
        assert body.status_code == 200, body.text
        assert "transcricao-Reuni" in body.headers["content-disposition"]
        data = body.json()
        assert set(data) == {"meeting", "speakers", "minutes", "segments"}
        assert data["minutes"] is None
        assert len(data["segments"]) == 2
        assert "has_minutes" not in data["meeting"]

    untitled, _ = _seed(db, settings, title="???")
    disposition = client.get(f"{API}/{untitled}/export").headers["content-disposition"]
    assert 'filename="transcricao.md"' in disposition

    with db.connect() as conn:
        conn.execute("DELETE FROM segments WHERE meeting_id = ?", (meeting_id,))
    empty = client.get(f"{API}/{meeting_id}/export")
    assert empty.status_code == 404
    assert empty.json()["error"]["code"] == "minutes_not_ready"


def test_export_of_minutes_keeps_todays_keys(
    ai_app: tuple[TestClient, FastAPI, dict[str, FakeConnector]], settings: Settings
) -> None:
    client, app, _ = ai_app
    meeting_id, _segments = _seed(app.state.db, settings, provider=MinutesProvider.CLAUDE)

    data = client.get(f"{API}/{meeting_id}/export?format=json").json()

    assert "has_minutes" not in data["meeting"]
    assert "from_previous_transcript" not in data["minutes"]
