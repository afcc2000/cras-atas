"""Onda 3, fatia B1: ETA do processamento (RF-06) e `result_unseen` + `POST /seen` (RF-07).

Contrato do plan.md §4.2 / ADR-0011. Dados 100% ficticios, banco temporario em `tmp_path`.
O relogio do worker e injetado (`clock=`) para que os tempos sejam exatos.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
import statistics
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer, FakeMinutesGenerator
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

from cras_atas.config import COHERE_MODEL_NAME, Settings
from cras_atas.db import Database
from cras_atas.logging_utils import LOG_FILE_NAME, setup_logging, shutdown_logging
from cras_atas.main import create_app
from cras_atas.schemas import (
    ASRProvider,
    EtaState,
    JobStatus,
    MeetingEtaOut,
    MeetingSourceType,
    MeetingStatus,
    MeetingStatusOut,
    MeetingSummaryOut,
    RawASRSegment,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai.contracts import ConnectorError
from cras_atas.services.asr import ASRError
from cras_atas.services.eta import (
    MAX_SAMPLES,
    MIN_SAMPLE_DURATION_SEC,
    MIN_SAMPLES,
    compute_eta,
)
from cras_atas.services.minutes import OpenAICompatibleMinutesGenerator
from cras_atas.services.worker import MeetingWorker

API = "/api/v1/meetings"
MakeMeeting = Callable[..., MeetingSummaryOut]
STATUS_FIELDS = {
    "id", "status", "progress_pct", "stage_label", "error_code", "error_message", "updated_at",
}
OLD_UPDATED_AT = "2026-01-02T03:04:05+00:00"


# --- Apoio -------------------------------------------------------------------------------------


class FakeClock:
    """Relogio monotonico controlado pelo teste."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class HookASR(FakeASR):
    """Motor fake com ganchos em `prepare()` e `transcribe()` (rodam na thread do worker)."""

    def __init__(self) -> None:
        super().__init__()
        self.on_prepare: Callable[[], None] | None = None
        self.on_transcribe: Callable[[], None] | None = None
        self.transcribe_error: Exception | None = None

    def prepare(self) -> None:
        if self.on_prepare is not None:
            self.on_prepare()

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        if self.on_transcribe is not None:
            self.on_transcribe()
        if self.transcribe_error is not None:
            raise self.transcribe_error
        return super().transcribe(samples, sample_rate)


class BlockingASR(FakeASR):
    """Segura o job em `transcribing` ate `release` (testes da API)."""

    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        assert self.release.wait(15), "BlockingASR nunca foi liberado"
        return super().transcribe(samples, sample_rate)


def _worker(
    settings: Settings,
    db: Database,
    clock: FakeClock,
    durations: dict[str, float],
    *,
    asr: HookASR | None = None,
    engine: HookASR | None = None,
) -> MeetingWorker:
    """Worker real com decodificador ficticio: a duracao do audio vem de `durations[id]`."""

    def decoder(path: Path) -> tuple[np.ndarray, float]:
        return np.zeros(1600, dtype=np.float32), durations[path.parent.name]

    factory = (lambda _provider, _settings: engine) if engine is not None else None
    return MeetingWorker(
        settings,
        db,
        asr=asr,
        diarizer=FakeDiarizer(),
        minutes_generator=FakeMinutesGenerator(),
        decoder=decoder,
        asr_factory=factory,
        clock=clock,
    )


def _run(worker: MeetingWorker, meeting_id: str) -> None:
    """Processa uma reuniao e espera o job fechar (`shutdown(wait=True)` garante `finish_job`)."""
    worker.start()
    assert worker.submit(meeting_id)
    assert worker.wait_idle(15)
    worker.shutdown(wait=True)


def _seed_samples(
    db: Database, make_meeting: MakeMeeting, asr_model: str, ratio: float, *, count: int = 2,
    duration_sec: float = 100.0,
) -> None:
    """`count` jobs concluidos de `asr_model` com razao `ratio` (tempo / duracao do audio)."""
    meeting = make_meeting(title="Amostra ficticia")
    assert db.update_meeting_status(meeting.id, MeetingStatus.COMPLETED, 100,
                                    duration_sec=duration_sec)
    for _ in range(count):
        job_id = db.create_job(meeting.id, asr_model, "diarizacao-ficticia")
        db.finish_job(job_id, JobStatus.COMPLETED, int(ratio * duration_sec * 1000))


def _job_rows(db: Database, meeting_id: str) -> list[tuple[str, int | None]]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT status, duration_ms FROM processing_jobs WHERE meeting_id = ? ORDER BY rowid",
            (meeting_id,),
        ).fetchall()
    return [(r["status"], r["duration_ms"]) for r in rows]


def _unseen_column(db: Database, meeting_id: str) -> int:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT result_unseen FROM meetings WHERE id = ?", (meeting_id,)
        ).fetchone()
    return int(row["result_unseen"])


def _log_lines(settings: Settings) -> list[dict[str, Any]]:
    text = (settings.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


@contextmanager
def _logging(settings: Settings) -> Iterator[None]:
    logger = setup_logging(settings, to_stdout=False)
    try:
        yield
    finally:
        shutdown_logging(logger)


def _assert_error(response: Any, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


@pytest.fixture
def tone_wav(tmp_path: Path) -> Path:
    return generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0)


@pytest.fixture
def make_app(settings: Settings) -> Callable[..., FastAPI]:
    def _make(app_settings: Settings | None = None, **overrides: Any) -> FastAPI:
        kwargs: dict[str, Any] = {
            "asr": FakeASR(),
            "diarizer": FakeDiarizer(),
            "minutes_generator": FakeMinutesGenerator(),
        }
        kwargs.update(overrides)
        return create_app(app_settings or settings, **kwargs)

    return _make


def _upload(client: TestClient, audio: Path, title: str = "Reuniao ficticia") -> str:
    with audio.open("rb") as fh:
        response = client.post(
            API,
            data={"source_type": "upload", "title": title},
            files={"audio": (audio.name, fh, "application/octet-stream")},
        )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _wait_status(client: TestClient, meeting_id: str, statuses: set[str]) -> dict[str, Any]:
    deadline = time.monotonic() + 30
    payload: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API}/{meeting_id}/status")
        assert response.status_code == 200
        payload = response.json()
        if payload["status"] in statuses:
            return payload
        time.sleep(0.02)
    pytest.fail(f"status nao alcancado: {payload}")


def _app_db(client: TestClient) -> Database:
    return client.app.state.db  # type: ignore[attr-defined]


def _app_worker(client: TestClient) -> MeetingWorker:
    return client.app.state.worker  # type: ignore[attr-defined]


def _create_received(db: Database, settings: Settings) -> str:
    """Reuniao ficticia em `received`, sem job enfileirado."""
    meeting_id = str(uuid.uuid4())
    audio_dir = settings.audio_root_dir / meeting_id
    audio_dir.mkdir(parents=True, exist_ok=True)
    db.create_meeting(
        meeting_id=meeting_id, title="Reuniao ficticia na fila",
        source_type=MeetingSourceType.UPLOAD, audio_path=str(audio_dir / "a.wav"),
        audio_mime="audio/wav", audio_bytes=10, consent_confirmed_at=None,
        expected_speakers=None,
    )
    return meeting_id


# --- RF-06: tabela de regras e amostras ---------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "ratios", "duration_sec", "elapsed_sec", "expected"),
    [
        # 1. terminal -> sem estimativa
        (MeetingStatus.COMPLETED, [0.5, 0.5], 100.0, 0.0, None),
        (MeetingStatus.FAILED, [0.5, 0.5], 100.0, 0.0, None),
        # 2. received -> queued (mesmo sem amostras)
        (MeetingStatus.RECEIVED, [], None, 0.0, (EtaState.QUEUED, None)),
        (MeetingStatus.RECEIVED, [0.5, 0.5], 100.0, 5.0, (EtaState.QUEUED, None)),
        # 3. preparing_model -> preparing_model (mesmo com amostras)
        (MeetingStatus.PREPARING_MODEL, [0.5, 0.5], 100.0, 0.0,
         (EtaState.PREPARING_MODEL, None)),
        # 4. menos de 2 amostras -> learning (antes de olhar a duracao)
        (MeetingStatus.TRANSCRIBING, [], 100.0, 0.0, (EtaState.LEARNING, None)),
        (MeetingStatus.DECODING, [0.5], None, 0.0, (EtaState.LEARNING, None)),
        # 5. duracao ausente ou <= 0 -> measuring
        (MeetingStatus.DECODING, [0.5, 0.5], None, 0.0, (EtaState.MEASURING, None)),
        (MeetingStatus.TRANSCRIBING, [0.5, 0.5], 0.0, 0.0, (EtaState.MEASURING, None)),
        (MeetingStatus.TRANSCRIBING, [0.5, 0.5], -1.0, 0.0, (EtaState.MEASURING, None)),
        # 6. mediana x duracao - decorrido > 0 -> estimated, teto, minimo 1
        (MeetingStatus.TRANSCRIBING, [0.25, 0.5, 2.0], 100.0, 10.0, (EtaState.ESTIMATED, 40)),
        (MeetingStatus.DIARIZING, [0.25, 0.75], 100.0, 0.0, (EtaState.ESTIMATED, 50)),
        (MeetingStatus.GENERATING_MINUTES, [0.5, 0.5], 10.0, 2.5, (EtaState.ESTIMATED, 3)),
        (MeetingStatus.TRANSCRIBING, [0.5, 0.5], 10.0, 4.999, (EtaState.ESTIMATED, 1)),
        # 7. senao -> overrun (inclui resto exatamente 0)
        (MeetingStatus.TRANSCRIBING, [0.5, 0.5], 10.0, 5.0, (EtaState.OVERRUN, None)),
        (MeetingStatus.TRANSCRIBING, [0.5, 0.5], 10.0, 60.0, (EtaState.OVERRUN, None)),
    ],
)
def test_compute_eta_state_table(
    status: MeetingStatus,
    ratios: list[float],
    duration_sec: float | None,
    elapsed_sec: float,
    expected: tuple[EtaState, int | None] | None,
) -> None:
    assert (MIN_SAMPLES, MAX_SAMPLES, MIN_SAMPLE_DURATION_SEC) == (2, 10, 60.0)
    eta = compute_eta(status, ratios, duration_sec, elapsed_sec)
    if expected is None:
        assert eta is None
        return
    assert eta == MeetingEtaOut(state=expected[0], remaining_sec=expected[1])
    if eta.state is not EtaState.ESTIMATED:
        assert eta.remaining_sec is None
    else:
        assert eta.remaining_sec is not None and eta.remaining_sec >= 1


def test_ratios_use_last_ten_completed_jobs_of_same_model(
    db: Database, make_meeting: MakeMeeting
) -> None:
    long_meeting = make_meeting(title="Reuniao ficticia longa")
    assert db.update_meeting_status(long_meeting.id, MeetingStatus.COMPLETED, 100,
                                    duration_sec=100.0)
    short_meeting = make_meeting(title="Reuniao ficticia curta")
    assert db.update_meeting_status(short_meeting.id, MeetingStatus.COMPLETED, 100,
                                    duration_sec=59.9)
    no_duration = make_meeting(title="Reuniao ficticia sem duracao")

    def job(meeting_id: str, model: str, status: JobStatus, duration_ms: int | None) -> None:
        job_id = db.create_job(meeting_id, model, "diarizacao-ficticia")
        if duration_ms is not None:
            db.finish_job(job_id, status, duration_ms)

    for i in range(12):  # razoes 0.01 .. 0.12, mais recente por ultimo
        job(long_meeting.id, "modelo-a", JobStatus.COMPLETED, (i + 1) * 1000)
        # Ruido intercalado que nunca vira amostra:
        job(long_meeting.id, "modelo-a", JobStatus.FAILED, 99_000)
        job(long_meeting.id, "modelo-a", JobStatus.CANCELLED, 99_000)
        job(long_meeting.id, "modelo-b", JobStatus.COMPLETED, 99_000)
    job(long_meeting.id, "modelo-a", JobStatus.COMPLETED, 0)
    job(long_meeting.id, "modelo-a", JobStatus.RUNNING, None)
    job(short_meeting.id, "modelo-a", JobStatus.COMPLETED, 99_000)
    job(no_duration.id, "modelo-a", JobStatus.COMPLETED, 99_000)

    ratios = db.recent_processing_ratios("modelo-a")
    assert ratios == pytest.approx([n / 100 for n in range(12, 2, -1)])
    assert len(ratios) == MAX_SAMPLES
    assert db.recent_processing_ratios("modelo-a", limit=3) == pytest.approx([0.12, 0.11, 0.10])
    assert db.recent_processing_ratios("modelo-a", min_duration_sec=50.0, limit=1) == [
        pytest.approx(99.0 / 59.9)
    ]
    assert db.recent_processing_ratios("modelo-b") == pytest.approx([0.99] * MAX_SAMPLES)
    assert db.recent_processing_ratios("modelo-inexistente") == []


def test_longer_audio_and_other_model_change_the_estimate(
    settings: Settings, db: Database, make_meeting: MakeMeeting
) -> None:
    whisper_model = settings.effective_asr_model(ASRProvider.FASTER_WHISPER)
    assert whisper_model != COHERE_MODEL_NAME
    _seed_samples(db, make_meeting, whisper_model, 0.5)
    _seed_samples(db, make_meeting, COHERE_MODEL_NAME, 0.25)

    m120 = make_meeting(title="Ficticia 120 s")
    m240 = make_meeting(title="Ficticia 240 s")
    cohere = make_meeting(title="Ficticia Cohere", asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    durations = {m120.id: 120.0, m240.id: 240.0, cohere.id: 120.0}

    clock = FakeClock()
    asr = HookASR()
    worker = _worker(settings, db, clock, durations, asr=asr)
    seen: dict[str, MeetingEtaOut | None] = {}
    current = {"id": ""}
    asr.on_transcribe = lambda: seen.__setitem__(
        current["id"], worker.eta_for(current["id"], MeetingStatus.TRANSCRIBING)
    )
    for meeting in (m120, m240, cohere):
        current["id"] = meeting.id
        _run(worker, meeting.id)

    assert seen[m120.id] == MeetingEtaOut(state=EtaState.ESTIMATED, remaining_sec=60)
    assert seen[m240.id] == MeetingEtaOut(state=EtaState.ESTIMATED, remaining_sec=120)
    assert seen[cohere.id] == MeetingEtaOut(state=EtaState.ESTIMATED, remaining_sec=30)
    # Fim do job: o relogio some e o estado terminal nao tem estimativa.
    assert worker.eta_for(m120.id, MeetingStatus.TRANSCRIBING) is None
    assert worker.eta_for(m120.id, MeetingStatus.COMPLETED) is None


def test_preparing_model_time_is_not_counted(
    settings: Settings, db: Database, make_meeting: MakeMeeting
) -> None:
    assert settings.cohere_auto_download and not settings.is_cohere_ready()
    _seed_samples(db, make_meeting, COHERE_MODEL_NAME, 0.5)
    meeting = make_meeting(asr_provider=ASRProvider.COHERE_TRANSCRIBE)

    clock = FakeClock()
    engine = HookASR()
    worker = _worker(settings, db, clock, {meeting.id: 120.0}, engine=engine)
    seen: dict[str, Any] = {}

    def on_prepare() -> None:
        seen["db_status"] = db.get_meeting_status(meeting.id).status  # type: ignore[union-attr]
        seen["during"] = worker.eta_for(meeting.id, MeetingStatus.PREPARING_MODEL)
        clock.advance(500.0)  # download longo do modelo

    def on_transcribe() -> None:
        clock.advance(30.0)
        seen["after"] = worker.eta_for(meeting.id, MeetingStatus.TRANSCRIBING)

    engine.on_prepare = on_prepare
    engine.on_transcribe = on_transcribe
    _run(worker, meeting.id)

    assert seen["db_status"] is MeetingStatus.PREPARING_MODEL
    assert seen["during"] == MeetingEtaOut(state=EtaState.PREPARING_MODEL)
    # 0.5 x 120 s = 60 s; 30 s de processamento -> faltam 30 s (o download nao conta).
    assert seen["after"] == MeetingEtaOut(state=EtaState.ESTIMATED, remaining_sec=30)
    assert _job_rows(db, meeting.id) == [("completed", 30_000)]
    assert db.recent_processing_ratios(COHERE_MODEL_NAME)[0] == pytest.approx(0.25)


# --- RF-06: contrato do /status ----------------------------------------------------------------


def test_status_keeps_seven_fields_and_adds_eta(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    assert set(MeetingStatusOut.model_fields) == STATUS_FIELDS | {"eta"}
    asr = BlockingASR()
    with TestClient(make_app(asr=asr)) as client:
        queued_id = _create_received(_app_db(client), settings)
        queued = client.get(f"{API}/{queued_id}/status")
        assert queued.status_code == 200
        assert queued.headers["cache-control"] == "no-store"
        assert set(queued.json()) == STATUS_FIELDS | {"eta"}
        assert queued.json()["eta"] == {"state": "queued", "remaining_sec": None}

        meeting_id = _upload(client, tone_wav)
        active = _wait_status(client, meeting_id, {"transcribing"})
        assert set(active) == STATUS_FIELDS | {"eta"}
        assert active["eta"] == {"state": "learning", "remaining_sec": None}
        asr.release.set()
        done = _wait_status(client, meeting_id, {"completed", "failed"})
        assert done["status"] == "completed"
        assert set(done) == STATUS_FIELDS | {"eta"}
        assert done["eta"] is None


def test_status_with_500_jobs_stays_light(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    asr = BlockingASR()
    with TestClient(make_app(asr=asr)) as client:
        db = _app_db(client)
        seed_id = _create_received(db, settings)
        assert db.update_meeting_status(seed_id, MeetingStatus.COMPLETED, 100, duration_sec=100.0)
        model = settings.effective_asr_model()
        with db.connect() as conn:
            conn.executemany(
                "INSERT INTO processing_jobs (id, meeting_id, status, asr_model, "
                "diarization_model, duration_ms, started_at, finished_at) "
                "VALUES (?, ?, 'completed', ?, 'diarizacao-ficticia', ?, ?, ?)",
                [
                    (str(uuid.uuid4()), seed_id, model, 50_000, OLD_UPDATED_AT, OLD_UPDATED_AT)
                    for _ in range(500)
                ],
            )
        calls: list[str] = []
        original = db.recent_processing_ratios

        def spy(asr_model: str, **kwargs: Any) -> list[float]:
            calls.append(asr_model)
            return original(asr_model, **kwargs)

        db.recent_processing_ratios = spy  # type: ignore[method-assign]
        try:
            meeting_id = _upload(client, tone_wav)
            _wait_status(client, meeting_id, {"transcribing"})
            timings = []
            for _ in range(50):
                started = time.perf_counter()
                response = client.get(f"{API}/{meeting_id}/status")
                timings.append(time.perf_counter() - started)
                assert response.status_code == 200
                assert response.json()["eta"]["state"] in {"estimated", "overrun"}
            health = client.get("/api/v1/health")
        finally:
            asr.release.set()
        _wait_status(client, meeting_id, {"completed", "failed"})

    # Amostras lidas uma unica vez (no inicio do job), nunca a cada /status.
    assert calls == [model]
    assert statistics.median(timings) < 0.100, f"mediana {statistics.median(timings):.4f}s"
    assert health.status_code == 200
    assert len(health.json()) == 11


# --- RF-07: result_unseen ----------------------------------------------------------------------


def test_result_unseen_set_when_completed_failed_or_recovered(
    db: Database, make_meeting: MakeMeeting
) -> None:
    # Prova de "mesmo UPDATE": o gatilho ve o valor de result_unseen junto com o novo status.
    with db.connect() as conn:
        conn.executescript(
            """
            CREATE TABLE status_audit (meeting_id TEXT, status TEXT, result_unseen INTEGER);
            CREATE TRIGGER status_audit_trg AFTER UPDATE OF status ON meetings
            BEGIN
                INSERT INTO status_audit VALUES (NEW.id, NEW.status, NEW.result_unseen);
            END;
            """
        )
    completed = make_meeting(title="Ficticia concluida")
    failed = make_meeting(title="Ficticia com falha")
    interrupted = make_meeting(title="Ficticia interrompida")
    queued = make_meeting(title="Ficticia na fila")

    for meeting in (completed, failed, interrupted):
        assert db.update_meeting_status(meeting.id, MeetingStatus.TRANSCRIBING, 30)
        assert _unseen_column(db, meeting.id) == 0
    assert db.update_meeting_status(completed.id, MeetingStatus.COMPLETED, 100)
    assert db.update_meeting_status(failed.id, MeetingStatus.FAILED, 30, error_code="asr_failed",
                                    error_message="falha ficticia")
    assert db.recover_interrupted_jobs() == 2  # `interrupted` e `queued` (received)

    for meeting in (completed, failed, interrupted, queued):
        assert _unseen_column(db, meeting.id) == 1
    listed = {m.id: m for m in db.list_meetings().items}
    assert all(m.result_unseen is True for m in listed.values())
    detail = db.get_meeting_detail(completed.id)
    assert detail is not None and detail.meeting.result_unseen is True

    with db.connect() as conn:
        audit = [tuple(r) for r in conn.execute(
            "SELECT meeting_id, status, result_unseen FROM status_audit ORDER BY rowid"
        )]
    terminal = [row for row in audit if row[1] in {"completed", "failed"}]
    assert terminal and all(row[2] == 1 for row in terminal)
    assert all(row[2] == 0 for row in audit if row[1] not in {"completed", "failed"})

    # A marca so vale em estado terminal, mesmo que a coluna fique em 1.
    with db.connect() as conn:
        conn.execute("UPDATE meetings SET status = 'transcribing' WHERE id = ?", (queued.id,))
    assert {m.id: m.result_unseen for m in db.list_meetings().items}[queued.id] is False


def test_reprocess_clears_result_unseen(db: Database, make_meeting: MakeMeeting) -> None:
    meeting = make_meeting(expected_speakers=3)
    assert db.update_meeting_status(meeting.id, MeetingStatus.COMPLETED, 100)
    assert _unseen_column(db, meeting.id) == 1

    reset = db.prepare_reprocess(meeting.id, reset_expected_speakers=True)  # 1o UPDATE
    assert reset is not None and reset.expected_speakers is None
    assert reset.result_unseen is False
    assert _unseen_column(db, meeting.id) == 0

    assert db.update_meeting_status(meeting.id, MeetingStatus.FAILED, 10, error_code="x",
                                    error_message="falha ficticia")
    assert _unseen_column(db, meeting.id) == 1
    kept = db.prepare_reprocess(meeting.id, expected_speakers=2)  # 2o UPDATE
    assert kept is not None and kept.expected_speakers == 2
    assert _unseen_column(db, meeting.id) == 0


def test_seen_is_idempotent_204_no_store_and_404(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    with TestClient(make_app()) as client:
        db = _app_db(client)
        meeting_id = _upload(client, tone_wav)
        assert _wait_status(client, meeting_id, {"completed", "failed"})["status"] == "completed"
        with db.connect() as conn:
            conn.execute("UPDATE meetings SET updated_at = ? WHERE id = ?",
                         (OLD_UPDATED_AT, meeting_id))
        listed = client.get(API).json()["items"]
        assert [m["result_unseen"] for m in listed] == [True]

        for _ in range(2):
            response = client.post(f"{API}/{meeting_id}/seen")
            assert response.status_code == 204
            assert response.content == b""
            assert response.headers["cache-control"] == "no-store"
            assert _unseen_column(db, meeting_id) == 0

        detail = client.get(f"{API}/{meeting_id}").json()["meeting"]
        assert detail["result_unseen"] is False
        assert detail["updated_at"] == OLD_UPDATED_AT
        assert client.get(f"{API}/{meeting_id}/status").json()["updated_at"] == OLD_UPDATED_AT
        assert client.get(API).json()["items"][0]["result_unseen"] is False

        # Reuniao ainda sem resultado: 204 e nada muda.
        queued_id = _create_received(db, settings)
        assert client.post(f"{API}/{queued_id}/seen").status_code == 204

        _assert_error(client.post(f"{API}/{uuid.uuid4()}/seen"), 404, "not_found")
        assert db.mark_meeting_seen(meeting_id) is True
        assert db.mark_meeting_seen(str(uuid.uuid4())) is False

    events = [e for e in _log_lines(settings) if e["event"] == "meeting_seen"]
    assert events == [
        {"ts": events[0]["ts"], "level": "INFO", "logger": "cras_atas.api",
         "event": "meeting_seen", "meeting_id": meeting_id}
    ]


def test_seen_requires_session(
    make_app: Callable[..., FastAPI], tmp_path: Path
) -> None:
    token = secrets.token_hex(32)
    protected = Settings(
        _env_file=None, data_dir=tmp_path / "data-token", models_dir=str(tmp_path / "m"),
        access_token=token,
    )
    with TestClient(make_app(protected)) as client:
        meeting_id = _create_received(_app_db(client), protected)
        _assert_error(client.post(f"{API}/{meeting_id}/seen"), 401, "unauthorized")
        _assert_error(client.post(f"{API}/{uuid.uuid4()}/seen"), 401, "unauthorized")
        headers = {"X-Cras-Token": token}
        assert client.post(f"{API}/{meeting_id}/seen", headers=headers).status_code == 204
        _assert_error(client.post(f"{API}/{uuid.uuid4()}/seen", headers=headers), 404,
                      "not_found")


# --- Correcao 4: result_unseen fica fora do export e do LLM ------------------------------------


def test_json_export_and_llm_context_do_not_carry_result_unseen(
    make_app: Callable[..., FastAPI], tone_wav: Path
) -> None:
    exported_fields = set(MeetingSummaryOut.model_fields) - {"result_unseen", "has_minutes"}
    with TestClient(make_app()) as client:
        meeting_id = _upload(client, tone_wav)
        assert _wait_status(client, meeting_id, {"completed", "failed"})["status"] == "completed"
        assert client.get(f"{API}/{meeting_id}").json()["meeting"]["result_unseen"] is True
        for include in ("false", "true"):
            response = client.get(
                f"{API}/{meeting_id}/export",
                params={"format": "json", "include_transcript": include},
            )
            assert response.status_code == 200
            assert "result_unseen" not in response.text
            body = response.json()
            assert set(body["meeting"]) == exported_fields
        markdown = client.get(f"{API}/{meeting_id}/export").text
        assert "result_unseen" not in markdown
        detail = _app_db(client).get_meeting_detail(meeting_id)
    assert detail is not None and detail.meeting.result_unseen is True

    captured: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(503)

    llm_settings = Settings(
        _env_file=None,
        minutes_provider="openai_compatible",
        llm_base_url="http://127.0.0.1:11434/v1",
        llm_model="modelo-ficticio",
    )
    speakers = [SpeakerOut(**s.model_dump()) for s in detail.speakers]
    segments = [SegmentOut(**s.model_dump()) for s in detail.segments]
    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as http,
        pytest.raises(ConnectorError),
    ):
        OpenAICompatibleMinutesGenerator(llm_settings, client=http).generate(
            detail.meeting, speakers, segments
        )
    assert len(captured) == 1
    raw = json.dumps(captured[0], ensure_ascii=False)
    assert "result_unseen" not in raw
    context = json.loads(captured[0]["messages"][1]["content"])
    assert set(context["meeting"]) == exported_fields


# --- Observabilidade ---------------------------------------------------------------------------


def test_finished_logs_have_total_and_processing_ms(
    settings: Settings, db: Database, make_meeting: MakeMeeting
) -> None:
    ok = make_meeting(title="Ficticia ok", asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    bad = make_meeting(title="Ficticia falha", asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    clock = FakeClock()
    engine = HookASR()
    engine.on_prepare = lambda: clock.advance(5.0)
    engine.on_transcribe = lambda: clock.advance(2.0)
    worker = _worker(settings, db, clock, {ok.id: 90.0, bad.id: 90.0}, engine=engine)

    with _logging(settings):
        _run(worker, ok.id)
        engine.on_transcribe = lambda: clock.advance(1.0)
        engine.transcribe_error = ASRError("falha ficticia")
        _run(worker, bad.id)

    events = {e["event"]: e for e in _log_lines(settings) if e.get("meeting_id") in {ok.id, bad.id}
              and e["event"] in {"meeting_processed", "meeting_failed"}}
    processed = events["meeting_processed"]
    assert processed["meeting_id"] == ok.id
    assert (processed["duration_ms"], processed["processing_ms"]) == (7000, 2000)
    failed = events["meeting_failed"]
    assert failed["meeting_id"] == bad.id
    assert (failed["duration_ms"], failed["processing_ms"]) == (6000, 1000)
    # O job grava o tempo sem `preparing_model` (amostra do ETA).
    assert _job_rows(db, ok.id) == [("completed", 2000)]
    assert _job_rows(db, bad.id) == [("failed", 1000)]


def test_eta_learning_is_logged_once_without_pii(
    settings: Settings, db: Database, make_meeting: MakeMeeting
) -> None:
    first = make_meeting(title="Reuniao da Maria Sigilosa")
    second = make_meeting(title="Reuniao do Joao Sigiloso")
    clock = FakeClock()
    asr = HookASR()
    asr.on_transcribe = lambda: clock.advance(1.0)
    worker = _worker(settings, db, clock, {first.id: 30.0, second.id: 120.0}, asr=asr)
    model = settings.effective_asr_model()

    with _logging(settings):
        _run(worker, first.id)  # sem amostras -> aprende
        _seed_samples(db, make_meeting, model, 0.5)
        _run(worker, second.id)  # 2 amostras -> nao loga

    raw = (settings.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8")
    learning = [e for e in _log_lines(settings) if e["event"] == "processing_eta_learning"]
    assert len(learning) == 1
    entry = learning[0]
    assert set(entry) - {"ts", "level", "logger", "event"} == {"meeting_id", "job_id", "asr_model"}
    assert entry["meeting_id"] == first.id
    assert entry["asr_model"] == model
    assert entry["job_id"] == _job_ids(db, first.id)[0]
    for forbidden in ("Sigilos", "Maria", "Joao", "Bom dia", "Decidimos", "[REDACTED]"):
        assert forbidden not in raw


def test_eta_samples_db_error_keeps_job_running_in_learning(
    settings: Settings, db: Database, make_meeting: MakeMeeting, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha ao ler as amostras do ETA (ex.: banco travado) nao derruba o job: segue em
    `learning`, conclui e registra um aviso so com ids e modelo."""
    _seed_samples(db, make_meeting, settings.effective_asr_model(), 0.5)
    meeting = make_meeting(title="Reuniao da Maria Sigilosa")
    clock = FakeClock()
    asr = HookASR()
    seen: list[Any] = []
    worker = _worker(settings, db, clock, {meeting.id: 120.0}, asr=asr)
    asr.on_transcribe = lambda: seen.append(worker.eta_for(meeting.id, MeetingStatus.TRANSCRIBING))

    def locked(*_args: Any, **_kwargs: Any) -> list[float]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(db, "recent_processing_ratios", locked)
    with _logging(settings):
        _run(worker, meeting.id)

    status = db.get_meeting_status(meeting.id)
    assert status is not None
    assert status.status == MeetingStatus.COMPLETED
    assert _job_rows(db, meeting.id)[0][0] == "completed"
    assert [eta.state for eta in seen] == [EtaState.LEARNING]
    assert seen[0].remaining_sec is None

    raw = (settings.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8")
    warnings = [e for e in _log_lines(settings)
                if e["event"] == "processing_eta_samples_unavailable"]
    assert len(warnings) == 1
    entry = warnings[0]
    assert entry["level"] == "WARNING"
    assert set(entry) - {"ts", "level", "logger", "event"} == {"meeting_id", "job_id", "asr_model"}
    assert entry["meeting_id"] == meeting.id
    assert entry["job_id"] == _job_ids(db, meeting.id)[0]
    assert not [e for e in _log_lines(settings) if e["event"] == "meeting_failed"]
    for forbidden in ("Sigilos", "Maria", "database is locked", "Traceback", "[REDACTED]"):
        assert forbidden not in raw


def _job_ids(db: Database, meeting_id: str) -> list[str]:
    with db.connect() as conn:
        return [r["id"] for r in conn.execute(
            "SELECT id FROM processing_jobs WHERE meeting_id = ? ORDER BY rowid", (meeting_id,)
        )]


# --- Concorrencia: o lock do worker nunca segura consulta ao banco ------------------------------


def test_worker_lock_is_never_held_during_db_access(
    settings: Settings, db: Database, make_meeting: MakeMeeting, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed_samples(db, make_meeting, COHERE_MODEL_NAME, 0.5)
    ok = make_meeting(asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    bad = make_meeting(asr_provider=ASRProvider.COHERE_TRANSCRIBE)
    clock = FakeClock()
    engine = HookASR()
    worker = _worker(settings, db, clock, {ok.id: 120.0, bad.id: 120.0}, engine=engine)
    engine.on_prepare = lambda: clock.advance(3.0)
    engine.on_transcribe = lambda: (
        clock.advance(1.0), worker.eta_for(ok.id, MeetingStatus.TRANSCRIBING)
    )[1] and None

    original = db.connect
    accesses: list[bool] = []

    @contextmanager
    def guarded() -> Iterator[Any]:
        accesses.append(worker._lock._is_owned())  # type: ignore[attr-defined]
        with original() as conn:
            yield conn

    monkeypatch.setattr(db, "connect", guarded)
    _run(worker, ok.id)
    engine.transcribe_error = ASRError("falha ficticia")
    _run(worker, bad.id)

    assert len(accesses) > 10
    assert not any(accesses)
