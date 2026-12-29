"""Ata com IA no processamento e no "Gerar ata novamente" (plano 4.7, fatia B2).

Somente conectores falsos em memoria: nenhum CLI, processo, rede, login ou modelo de verdade.
Reunioes, falas e textos sao ficticios. Cobre CA-ATA-01, 03, 05, 06 e 07 e a tabela de
regeneracao do plano 4.7, linha por linha.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer, FakeMinutesGenerator
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

import cras_atas.db as db_module
from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.logging_utils import FIELDS_ATTR
from cras_atas.main import create_app
from cras_atas.schemas import (
    AI_HTTP_ERRORS,
    AIStatus,
    AlignedSegmentData,
    AlignedSpeakerData,
    ErrorCode,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesPatchRequest,
    MinutesProvider,
    RawASRSegment,
    SpeakerUpdateItem,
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
from cras_atas.services.worker import MeetingWorker

API = "/api/v1/meetings"
LOCAL = MinutesProvider.LOCAL_EXTRACTIVE.value
READY_PROFILES = {
    "claude": ProviderProfile(READY, None, None, None),
    "chatgpt": ProviderProfile(READY, None, None, None),
}
AI_ANSWER = {
    "summary": "O grupo combinou adiar a entrega.",
    "topics_and_decisions": [],
    "action_items": [],
}
# Codigos que o conector pode levantar. `unknown` e `connected` nao sao erro; `turned_off`
# tem teste proprio.
CONNECTOR_ERRORS = tuple(
    code
    for code in AIStatus
    if code not in (AIStatus.UNKNOWN, AIStatus.CONNECTED, AIStatus.TURNED_OFF)
)
EDITED_TEXT = "Texto editado à mão: ação de Falante 1 até sexta. ✓"


class FakeConnector:
    """Duble do `MinutesConnector`. `block` segura a chamada ate `release` ou cancelamento."""

    def __init__(self, provider: str) -> None:
        self.provider = provider
        self.answer: object = AI_ANSWER
        self.error: BaseException | None = None
        self.block = False
        self.on_complete: Callable[[], None] | None = None
        self.calls = 0
        self.checks = 0
        self.cancelled_seen = False
        self.started = threading.Event()
        self.release = threading.Event()

    def check(self) -> AIStatus:
        self.checks += 1
        return AIStatus.CONNECTED

    def complete(self, prompt: MinutesPrompt, *, deadline: float, cancelled: Any) -> str:
        self.calls += 1
        self.started.set()
        if self.block:
            while not self.release.wait(0.01):
                if cancelled():
                    self.cancelled_seen = True
                    raise AiCancelledError
        if self.on_complete is not None:
            self.on_complete()
        if self.error is not None:
            raise self.error
        if isinstance(self.answer, str):
            return self.answer
        return json.dumps(self.answer, ensure_ascii=False)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class ClockASR(FakeASR):
    """ASR ficticio que gasta `seconds` no relogio do worker."""

    def __init__(self, clock: FakeClock, seconds: float) -> None:
        super().__init__()
        self.clock = clock
        self.seconds = seconds

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.clock.now += self.seconds
        return super().transcribe(samples, sample_rate)


# --- Ajudantes: worker direto ------------------------------------------------------------


def _fakes() -> dict[str, FakeConnector]:
    return {provider: FakeConnector(provider) for provider in AI_PROVIDERS}


def _runtime(settings: Settings, db: Database, fakes: dict[str, FakeConnector]) -> AiRuntime:
    return AiRuntime(settings, db, connectors=fakes, profiles=READY_PROFILES)  # type: ignore[arg-type]


def _worker(
    settings: Settings,
    db: Database,
    *,
    clock: FakeClock | None = None,
    asr: FakeASR | None = None,
    minutes_generator: FakeMinutesGenerator | None = None,
) -> MeetingWorker:
    def decoder(path: Path) -> tuple[np.ndarray, float]:
        return np.zeros(1600, dtype=np.float32), 10.0

    return MeetingWorker(
        settings,
        db,
        asr=asr or FakeASR(),
        diarizer=FakeDiarizer(),
        minutes_generator=minutes_generator,
        decoder=decoder,
        clock=clock,
    )


def _process(worker: MeetingWorker, meeting_id: str, runtime: AiRuntime | None) -> None:
    worker.start()
    try:
        assert worker.submit(meeting_id, ai_runtime=runtime)
        assert worker.wait_idle(15)
    finally:
        worker.shutdown(wait=True)


def _minutes(db: Database, meeting_id: str) -> MinutesOut:
    detail = db.get_meeting_detail(meeting_id)
    assert detail is not None
    assert detail.minutes is not None
    return detail.minutes


def _status(db: Database, meeting_id: str) -> str:
    status = db.get_meeting_status(meeting_id)
    assert status is not None
    return str(status.status)


# --- Ajudantes: app com rotas ------------------------------------------------------------


@pytest.fixture
def ai_app(settings: Settings) -> Iterator[tuple[TestClient, FastAPI]]:
    fakes = _fakes()
    app = create_app(
        settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=READY_PROFILES,
    )
    app.state.fakes = fakes
    with TestClient(app) as client:
        yield client, app


def _db(app: FastAPI) -> Database:
    return app.state.db


def _rt(app: FastAPI) -> AiRuntime:
    return app.state.ai_runtime


def _fake(app: FastAPI, provider: str = "claude") -> FakeConnector:
    return app.state.fakes[provider]


def _turn_on(app: FastAPI, provider: str = "claude") -> None:
    _rt(app).turn_on(provider, AI_CONSENT_VERSION)  # type: ignore[arg-type]


def _seed_completed(app: FastAPI, settings: Settings) -> str:
    """Reuniao concluida com 2 falantes ficticios e ata local, sem passar pelo worker."""
    db = _db(app)
    meeting_id = str(uuid.uuid4())
    audio_dir = settings.audio_root_dir / meeting_id
    audio_dir.mkdir(parents=True, exist_ok=True)
    audio_path = audio_dir / "ficticio.wav"
    audio_path.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
    db.create_meeting(
        meeting_id=meeting_id,
        title="Reunião fictícia",
        source_type="upload",
        audio_path=str(audio_path),
        audio_mime="audio/wav",
        audio_bytes=audio_path.stat().st_size,
        consent_confirmed_at=None,
        expected_speakers=None,
        asr_provider="faster_whisper",
    )
    speakers = [
        AlignedSpeakerData(speaker_key="SPEAKER_01", default_label="Falante 1",
                           segment_count=1, talk_time_sec=3.0),
        AlignedSpeakerData(speaker_key="SPEAKER_02", default_label="Falante 2",
                           segment_count=1, talk_time_sec=3.0),
    ]
    segments = [
        AlignedSegmentData(seq_index=0, start_sec=0.0, end_sec=3.0, speaker_key="SPEAKER_01",
                           text="Bom dia, vamos revisar o cronograma.", confidence=0.9),
        AlignedSegmentData(seq_index=1, start_sec=3.0, end_sec=6.0, speaker_key="SPEAKER_02",
                           text="Decidimos adiar a entrega.", confidence=0.9),
    ]
    local = MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE, summary="Ata local ficticia.")
    assert db.save_pipeline_result(meeting_id, speakers, segments, local)
    assert db.update_meeting_status(meeting_id, MeetingStatus.COMPLETED, 100, duration_sec=6.0)
    return meeting_id


def _set_ai_minutes(app: FastAPI, meeting_id: str) -> None:
    saved = _db(app).replace_minutes(
        meeting_id,
        MinutesOut(provider=MinutesProvider.CHATGPT, summary="Ata ficticia feita pela IA."),
    )
    assert saved is not None


def _edit(app: FastAPI, meeting_id: str, text: str = EDITED_TEXT) -> None:
    assert _db(app).update_minutes(meeting_id, MinutesPatchRequest(summary=text)) is not None


def _drop_minutes(app: FastAPI, meeting_id: str) -> None:
    with _db(app).connect() as conn:
        conn.execute("DELETE FROM minutes WHERE meeting_id = ?", (meeting_id,))


def _raw_minutes(app: FastAPI, meeting_id: str) -> bytes | None:
    """Linha inteira de `minutes` serializada: comparacao byte a byte."""
    with _db(app).connect() as conn:
        row = conn.execute("SELECT * FROM minutes WHERE meeting_id = ?", (meeting_id,)).fetchone()
    if row is None:
        return None
    return json.dumps(dict(row), ensure_ascii=False, sort_keys=True).encode("utf-8")


def _wait_worker_done(app: FastAPI, meeting_id: str, timeout: float = 15.0) -> bool:
    """O job sai de `_futures` (ou fica `done`) quando o worker termina de vez."""
    worker = app.state.worker
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        future = worker._futures.get(meeting_id)
        if future is None or future.done():
            return True
        time.sleep(0.02)
    return False


def _wait_terminal(client: TestClient, meeting_id: str, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    status = ""
    while time.monotonic() < deadline:
        status = client.get(f"{API}/{meeting_id}/status").json()["status"]
        if status in ("completed", "failed"):
            return status
        time.sleep(0.02)
    pytest.fail(f"status final nao alcancado: {status}")


def _regenerate(client: TestClient, meeting_id: str, **body: Any) -> Any:
    return client.post(f"{API}/{meeting_id}/minutes/regenerate", json=body or None)


def _assert_error(response: Any, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.text
    assert response.json()["error"]["code"] == code


def _in_thread(target: Callable[[], Any]) -> tuple[threading.Thread, dict[str, Any]]:
    box: dict[str, Any] = {}

    def run() -> None:
        box["result"] = target()

    thread = threading.Thread(target=run)
    thread.start()
    return thread, box


# --- CA-ATA-01: de fabrica ---------------------------------------------------------------


def test_default_install_uses_local_and_never_calls_connector(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    assert _status(db, meeting.id) == "completed"
    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider is None
    assert minutes.fallback_reason is None
    assert [(f.calls, f.checks) for f in fakes.values()] == [(0, 0), (0, 0)]


def test_worker_without_runtime_keeps_todays_minutes(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    _runtime(settings, db, fakes).turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, None)

    assert _minutes(db, meeting.id).provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert fakes["claude"].calls == 0


def test_injected_generator_has_precedence_over_ai(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()

    _process(
        _worker(settings, db, minutes_generator=FakeMinutesGenerator()), meeting.id, runtime
    )

    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.summary.startswith("Reuniao com")  # texto do FakeMinutesGenerator
    assert fakes["claude"].calls == 0


# --- CA-ATA-05: motor real ---------------------------------------------------------------


@pytest.mark.parametrize("provider", AI_PROVIDERS)
def test_ai_minutes_are_saved_with_real_provider(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    provider: str,
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on(provider, AI_CONSENT_VERSION)  # type: ignore[arg-type]
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    assert _status(db, meeting.id) == "completed"
    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider(provider)
    assert minutes.summary == AI_ANSWER["summary"]
    assert minutes.requested_provider is None
    assert minutes.fallback_reason is None
    assert fakes[provider].calls == 1
    assert sum(f.calls for f in fakes.values()) == 1


def test_upload_and_reprocess_pass_the_app_runtime_to_the_worker(
    ai_app: tuple[TestClient, FastAPI], tmp_path: Path
) -> None:
    client, app = ai_app
    _turn_on(app)
    audio = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0)
    with audio.open("rb") as fh:
        response = client.post(
            API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
        )
    assert response.status_code == 201, response.text
    meeting_id = response.json()["id"]
    assert _wait_terminal(client, meeting_id) == "completed"
    body = client.get(f"{API}/{meeting_id}").json()
    assert body["minutes"]["provider"] == "claude"
    assert _fake(app).calls == 1

    _rt(app).turn_off()
    assert client.post(f"{API}/{meeting_id}/reprocess").status_code == 202
    assert _wait_terminal(client, meeting_id) == "completed"
    body = client.get(f"{API}/{meeting_id}").json()
    assert body["meeting"]["status"] == "completed"
    assert body["minutes"]["provider"] == LOCAL
    assert body["minutes"]["requested_provider"] is None
    assert _fake(app).calls == 1


# --- CA-ATA-06: cada erro vira a ata local, uma vez --------------------------------------


@pytest.mark.parametrize("code", CONNECTOR_ERRORS)
def test_each_ai_error_falls_back_to_local_once(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    code: AIStatus,
) -> None:
    fakes = _fakes()
    fakes["claude"].error = ConnectorError(code)
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    assert _status(db, meeting.id) == "completed"
    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider == MinutesProvider.CLAUDE
    assert minutes.fallback_reason == code
    assert fakes["claude"].calls == 1


def test_invalid_ai_answer_falls_back_to_local_once(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    fakes["claude"].answer = "isto nao e json"
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    minutes = _minutes(db, meeting.id)
    assert _status(db, meeting.id) == "completed"
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.fallback_reason == AIStatus.INVALID_OUTPUT
    assert fakes["claude"].calls == 1


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (RuntimeError("falha ficticia"), AIStatus.UNAVAILABLE),
        (KeyError("chave ficticia"), AIStatus.UNAVAILABLE),
        (AiCancelledError(), AIStatus.UNKNOWN),
    ],
)
def test_unexpected_ai_error_never_fails_the_meeting(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    monkeypatch: pytest.MonkeyPatch,
    error: BaseException,
    reason: AIStatus,
) -> None:
    """Erro inesperado, ou parada pedida so pelo runtime, nunca derruba a reuniao."""
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)

    def boom(**_kwargs: Any) -> MinutesOut:
        raise error

    monkeypatch.setattr(runtime, "generate", boom)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    assert _status(db, meeting.id) == "completed"
    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider == MinutesProvider.CLAUDE
    assert minutes.fallback_reason == reason


def test_unreadable_engine_is_local_without_reason(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)

    def broken() -> tuple[MinutesProvider, int]:
        raise RuntimeError("leitura ficticia falhou")

    monkeypatch.setattr(runtime, "active", broken)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    minutes = _minutes(db, meeting.id)
    assert _status(db, meeting.id) == "completed"
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider is None
    assert fakes["claude"].calls == 0


# --- CA-ATA-03: desligar -----------------------------------------------------------------


def test_no_call_after_turn_off(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    runtime.turn_off()
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider is None
    assert minutes.fallback_reason is None
    assert sum(f.calls for f in fakes.values()) == 0


def test_turn_off_during_pipeline_saves_local_with_reason(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    fakes = _fakes()
    fakes["claude"].block = True
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()
    worker = _worker(settings, db)
    worker.start()
    try:
        assert worker.submit(meeting.id, ai_runtime=runtime)
        assert fakes["claude"].started.wait(10)
        runtime.turn_off()
        assert worker.wait_idle(15)
    finally:
        fakes["claude"].release.set()
        worker.shutdown(wait=True)

    assert _status(db, meeting.id) == "completed"
    minutes = _minutes(db, meeting.id)
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider == MinutesProvider.CLAUDE
    assert minutes.fallback_reason == AIStatus.TURNED_OFF
    assert fakes["claude"].calls == 1


def test_epoch_change_before_save_keeps_local_with_turned_off(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A IA respondeu, mas foi desligada antes da gravacao: `AiEpochChangedError` -> local."""
    fakes = _fakes()
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    original = runtime.generate

    def answer_then_turn_off(**kwargs: Any) -> MinutesOut:
        minutes = original(**kwargs)
        db.turn_off_ai()
        return minutes

    monkeypatch.setattr(runtime, "generate", answer_then_turn_off)
    meeting = make_meeting()

    _process(_worker(settings, db), meeting.id, runtime)

    minutes = _minutes(db, meeting.id)
    assert _status(db, meeting.id) == "completed"
    assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.requested_provider == MinutesProvider.CLAUDE
    assert minutes.fallback_reason == AIStatus.TURNED_OFF
    assert fakes["claude"].calls == 1


# --- RF-06: o tempo da IA fica fora do ETA -----------------------------------------------


def test_ai_time_is_outside_eta_sample(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    clock = FakeClock()
    fakes = _fakes()
    fakes["claude"].on_complete = lambda: setattr(clock, "now", clock.now + 500.0)
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()

    _process(_worker(settings, db, clock=clock, asr=ClockASR(clock, 2.0)), meeting.id, runtime)

    assert _minutes(db, meeting.id).provider == MinutesProvider.CLAUDE
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT status, duration_ms FROM processing_jobs WHERE meeting_id = ?", (meeting.id,)
        ).fetchall()
    # So os 2 s do ASR contam; os 500 s da IA ficam fora da amostra do ETA.
    assert [(r["status"], r["duration_ms"]) for r in rows] == [("completed", 2000)]


def test_eta_clock_is_paused_while_ai_runs(
    settings: Settings, db: Database, make_meeting: Callable[..., MeetingSummaryOut]
) -> None:
    clock = FakeClock()
    fakes = _fakes()
    fakes["claude"].block = True
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting()
    worker = _worker(settings, db, clock=clock, asr=ClockASR(clock, 2.0))
    worker.start()
    try:
        assert worker.submit(meeting.id, ai_runtime=runtime)
        assert fakes["claude"].started.wait(10)
        before = worker._job_clocks[meeting.id].processing_sec(clock.now)
        clock.now += 300.0
        during = worker._job_clocks[meeting.id].processing_sec(clock.now)
        fakes["claude"].release.set()
        assert worker.wait_idle(15)
    finally:
        fakes["claude"].release.set()
        worker.shutdown(wait=True)
    assert before == during == pytest.approx(2.0)


# --- Exclusao durante o processamento ----------------------------------------------------


def test_delete_meeting_ends_call(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Processamento e regeneracao: excluir encerra a chamada, nada e gravado, sem residuo."""
    client, app = ai_app
    _turn_on(app)
    fake = _fake(app)
    fake.block = True
    order: list[str] = []
    runtime, db = _rt(app), _db(app)
    original_cancel, original_delete = runtime.cancel_meeting, db.delete_meeting_hard

    def spy_cancel(meeting_id: str) -> None:
        order.append("cancel_meeting")
        original_cancel(meeting_id)

    def spy_delete(meeting_id: str) -> tuple[bool, str | None]:
        order.append("delete")
        return original_delete(meeting_id)

    monkeypatch.setattr(runtime, "cancel_meeting", spy_cancel)
    monkeypatch.setattr(db, "delete_meeting_hard", spy_delete)

    # Regeneracao em curso.
    meeting_id = _seed_completed(app, settings)
    thread, box = _in_thread(lambda: _regenerate(client, meeting_id))
    assert fake.started.wait(10)
    assert client.delete(f"{API}/{meeting_id}").status_code == 204
    thread.join(10)
    assert not thread.is_alive()
    _assert_error(box["result"], 404, "not_found")
    assert fake.cancelled_seen
    assert order == ["cancel_meeting", "delete"]
    assert db.get_meeting_record(meeting_id) is None
    assert _raw_minutes(app, meeting_id) is None

    # Processamento em curso.
    fake.started.clear()
    fake.cancelled_seen = False
    order.clear()
    audio = generate_tone_wav(settings.data_dir / "sintetico" / "tom.wav", duration_sec=1.0)
    with audio.open("rb") as fh:
        response = client.post(
            API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
        )
    processing_id = response.json()["id"]
    assert fake.started.wait(10)
    assert client.delete(f"{API}/{processing_id}").status_code == 204
    assert _wait_worker_done(app, processing_id)
    assert fake.cancelled_seen
    assert order == ["cancel_meeting", "delete"]
    assert db.get_meeting_record(processing_id) is None
    assert _raw_minutes(app, processing_id) is None
    assert not (settings.audio_root_dir / processing_id).exists()
    assert fake.calls == 2


def test_delete_before_call_registers_cancels_regenerate(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Issue #105: `cancel_meeting` so alcanca chamada registrada. A exclusao no intervalo
    entre ler os dados e registrar a chamada tambem encerra: 404, nada gravado, 0 chamadas."""
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    runtime = _rt(app)
    original = runtime.generate
    deleted: list[int] = []

    def delete_first(**kwargs: Any) -> MinutesOut:
        thread, box = _in_thread(lambda: client.delete(f"{API}/{meeting_id}"))
        thread.join(10)
        deleted.append(box["result"].status_code)
        return original(**kwargs)

    monkeypatch.setattr(runtime, "generate", delete_first)

    _assert_error(_regenerate(client, meeting_id), 404, "not_found")
    assert deleted == [204]
    assert _fake(app).calls == 0
    assert _raw_minutes(app, meeting_id) is None


def test_delete_before_call_registers_discards_processing(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, app = ai_app
    _turn_on(app)
    runtime = _rt(app)
    original = runtime.generate
    deleted: list[int] = []

    def delete_first(**kwargs: Any) -> MinutesOut:
        meeting_id = kwargs["meeting"].id
        thread, box = _in_thread(lambda: client.delete(f"{API}/{meeting_id}"))
        thread.join(10)
        deleted.append(box["result"].status_code)
        return original(**kwargs)

    monkeypatch.setattr(runtime, "generate", delete_first)
    audio = generate_tone_wav(settings.data_dir / "sintetico" / "tom.wav", duration_sec=1.0)
    with audio.open("rb") as fh:
        response = client.post(
            API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
        )
    meeting_id = response.json()["id"]
    assert _wait_worker_done(app, meeting_id)

    assert deleted == [204]
    assert _fake(app).calls == 0
    assert _db(app).get_meeting_record(meeting_id) is None
    assert _raw_minutes(app, meeting_id) is None
    assert not (settings.audio_root_dir / meeting_id).exists()


# --- RF-09 / RF-10: tabela da regeneracao (plano 4.7) ------------------------------------


@pytest.mark.parametrize("current", ["local", "none", "ai", "edited"])
def test_row1_local_engine_never_calls_ai(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, current: str
) -> None:
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    if current == "none":
        _drop_minutes(app, meeting_id)
    elif current == "ai":
        _set_ai_minutes(app, meeting_id)
    elif current == "edited":
        _edit(app, meeting_id)

    body: dict[str, Any] = {"engine": "local"}
    if current == "edited":
        body["force"] = True
    response = _regenerate(client, meeting_id, **body)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] is None
    assert payload["minutes"]["provider"] == LOCAL
    assert payload["minutes"]["is_edited"] is False
    assert payload["minutes"]["requested_provider"] is None
    assert _fake(app).calls == 0


@pytest.mark.parametrize("current", ["local", "none"])
def test_row2_local_or_none_with_working_ai_is_replaced(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, current: str
) -> None:
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    if current == "none":
        _drop_minutes(app, meeting_id)

    response = _regenerate(client, meeting_id)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] is None
    assert payload["minutes"]["provider"] == "claude"
    assert payload["minutes"]["summary"] == AI_ANSWER["summary"]
    assert payload["minutes"]["requested_provider"] is None
    assert _minutes(_db(app), meeting_id).provider == MinutesProvider.CLAUDE
    assert _fake(app).calls == 1


@pytest.mark.parametrize("current", ["local", "none"])
@pytest.mark.parametrize("code", [AIStatus.NOT_LOGGED_IN, AIStatus.TIMEOUT])
def test_row3_local_or_none_with_failed_ai_saves_local_with_reason(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, current: str, code: AIStatus
) -> None:
    client, app = ai_app
    _turn_on(app)
    _fake(app).error = ConnectorError(code)
    meeting_id = _seed_completed(app, settings)
    if current == "none":
        _drop_minutes(app, meeting_id)

    response = _regenerate(client, meeting_id)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] == code.value
    assert payload["minutes"]["provider"] == LOCAL
    saved = _minutes(_db(app), meeting_id)
    assert saved.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert saved.requested_provider == MinutesProvider.CLAUDE
    assert saved.fallback_reason == code
    assert _fake(app).calls == 1


def test_row3_turn_off_during_regenerate_saves_local_with_turned_off(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    client, app = ai_app
    _turn_on(app)
    fake = _fake(app)
    fake.block = True
    meeting_id = _seed_completed(app, settings)

    thread, box = _in_thread(lambda: _regenerate(client, meeting_id))
    assert fake.started.wait(10)
    _rt(app).turn_off()
    thread.join(10)

    payload = box["result"].json()
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] == "turned_off"
    saved = _minutes(_db(app), meeting_id)
    assert saved.provider == MinutesProvider.LOCAL_EXTRACTIVE
    assert saved.fallback_reason == AIStatus.TURNED_OFF


def test_row6_edited_without_force_is_409_for_any_engine(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    _edit(app, meeting_id)
    before = _raw_minutes(app, meeting_id)

    for body in ({}, {"engine": "active"}, {"engine": "local"}):
        _assert_error(_regenerate(client, meeting_id, **body), 409, "minutes_edited")

    assert _raw_minutes(app, meeting_id) == before
    assert _fake(app).calls == 0


def test_regenerate_five_cases_keep_text_byte_by_byte(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CA-ATA-07: ata de IA ou editada fica identica, byte a byte, quando a IA falha.

    1. de IA sem edicao, IA falha -> `kept`;
    2. editada com `force`, IA falha -> `kept`;
    3. editada com `force`, IA desligada no meio (`turned_off`) -> `kept`;
    4. editada com `force`, IA desligada entre a resposta e a gravacao (`epoch`) -> `kept`;
    5. editada sem `force` -> `409 minutes_edited`, IA nao chamada.
    """
    client, app = ai_app
    _turn_on(app)
    fake = _fake(app)
    runtime = _rt(app)

    def check_kept(meeting_id: str, code: str, **body: Any) -> None:
        before = _raw_minutes(app, meeting_id)
        response = _regenerate(client, meeting_id, **body)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["outcome"] == "kept"
        assert payload["ai_error"] == code
        assert _raw_minutes(app, meeting_id) == before

    # 1. De IA sem edicao.
    fake.error = ConnectorError(AIStatus.USAGE_LIMIT)
    ai_minutes = _seed_completed(app, settings)
    _set_ai_minutes(app, ai_minutes)
    check_kept(ai_minutes, "usage_limit")

    # 2. Editada com force.
    edited = _seed_completed(app, settings)
    _edit(app, edited)
    check_kept(edited, "usage_limit", force=True)
    assert _minutes(_db(app), edited).summary == EDITED_TEXT

    # 3. IA desligada durante a chamada.
    fake.error = None
    fake.block = True
    fake.started.clear()
    thread, box = _in_thread(
        lambda: check_kept(edited, "turned_off", force=True) or "ok"
    )
    assert fake.started.wait(10)
    runtime.turn_off()
    thread.join(10)
    assert box.get("result") == "ok"
    fake.block = False

    # 4. IA desligada entre a resposta e a gravacao.
    _turn_on(app)
    original = runtime.generate

    def answer_then_turn_off(**kwargs: Any) -> MinutesOut:
        minutes = original(**kwargs)
        _db(app).turn_off_ai()
        return minutes

    monkeypatch.setattr(runtime, "generate", answer_then_turn_off)
    check_kept(edited, "turned_off", force=True)
    monkeypatch.setattr(runtime, "generate", original)

    # 5. Editada sem force.
    _turn_on(app)
    calls = fake.calls
    before = _raw_minutes(app, edited)
    _assert_error(_regenerate(client, edited), 409, "minutes_edited")
    assert _raw_minutes(app, edited) == before
    assert fake.calls == calls
    assert _minutes(_db(app), edited).summary == EDITED_TEXT


def test_edited_with_force_and_working_ai_is_replaced(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    _set_ai_minutes(app, meeting_id)
    _edit(app, meeting_id)

    response = _regenerate(client, meeting_id, force=True)

    payload = response.json()
    assert payload["outcome"] == "replaced"
    assert payload["minutes"]["provider"] == "claude"
    assert payload["minutes"]["is_edited"] is False


# --- Concorrencia: impressao, epoch e vaga -----------------------------------------------


def test_edit_in_the_same_second_returns_minutes_changed(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Edicao durante a chamada, com o mesmo `updated_at`: a impressao ve o texto, nao a hora."""
    client, app = ai_app
    _turn_on(app)
    monkeypatch.setattr(db_module, "now_iso", lambda: "2026-01-01T10:00:00-03:00")
    meeting_id = _seed_completed(app, settings)
    _edit(app, meeting_id, "Primeira edicao ficticia.")
    _fake(app).on_complete = lambda: _edit(app, meeting_id, "Segunda edicao ficticia.")

    response = _regenerate(client, meeting_id, force=True)

    _assert_error(response, 409, "minutes_changed")
    assert response.json()["error"]["message"] == AI_HTTP_ERRORS[ErrorCode.MINUTES_CHANGED][1]
    saved = _minutes(_db(app), meeting_id)
    assert saved.summary == "Segunda edicao ficticia."
    assert saved.updated_at == "2026-01-01T10:00:00-03:00"
    assert saved.provider == MinutesProvider.LOCAL_EXTRACTIVE


def test_rename_during_failed_ai_returns_minutes_changed(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    """Linha "Falhou" com ata local: a gravacao da local tambem confere a impressao."""
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    before = _raw_minutes(app, meeting_id)
    fake = _fake(app)
    fake.error = ConnectorError(AIStatus.NETWORK)

    def rename() -> None:
        _db(app).update_speakers_and_propagate(
            meeting_id, [SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="Ana")]
        )

    fake.on_complete = rename

    _assert_error(_regenerate(client, meeting_id), 409, "minutes_changed")
    # A ata local de reserva nao foi gravada; so a renomeacao ficou. A renomeacao regrava
    # `updated_at` da ata (propaga os nomes), entao a hora fica fora da comparacao.
    after = _raw_minutes(app, meeting_id)
    assert before is not None
    assert after is not None
    before_row, after_row = json.loads(before), json.loads(after)
    before_row.pop("updated_at")
    after_row.pop("updated_at")
    assert after_row == before_row
    assert after_row["fallback_reason"] is None
    assert after_row["requested_provider"] is None
    detail = _db(app).get_meeting_detail(meeting_id)
    assert detail is not None
    assert [s.display_name for s in detail.speakers][:1] == ["Ana"]


def _seed_kept_row(app: FastAPI, settings: Settings, row: str) -> tuple[str, dict[str, Any]]:
    """Linha 4 (de IA sem edicao) ou 5 (editada, com `force`) da tabela do plano 4.7."""
    meeting_id = _seed_completed(app, settings)
    _set_ai_minutes(app, meeting_id)
    if row == "edited":
        _edit(app, meeting_id)
        return meeting_id, {"force": True}
    return meeting_id, {}


@pytest.mark.parametrize("row", ["ai", "edited"])
def test_kept_after_patch_during_failed_call_is_minutes_changed(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, row: str
) -> None:
    """Review da B2: `PATCH` de outro aparelho durante a chamada e a IA falha. A resposta nao
    pode trazer a ata lida antes da chamada: `409 minutes_changed`, e a edicao fica no banco."""
    client, app = ai_app
    _turn_on(app)
    meeting_id, body = _seed_kept_row(app, settings, row)
    fake = _fake(app)
    fake.error = ConnectorError(AIStatus.NETWORK)
    patched: list[int] = []

    def patch_from_phone() -> None:
        thread, box = _in_thread(
            lambda: client.patch(
                f"{API}/{meeting_id}/minutes", json={"summary": "EDITADA NO CELULAR"}
            )
        )
        thread.join(10)
        patched.append(box["result"].status_code)

    fake.on_complete = patch_from_phone

    response = _regenerate(client, meeting_id, **body)

    assert patched == [200]
    _assert_error(response, 409, "minutes_changed")
    assert response.json()["error"]["message"] == AI_HTTP_ERRORS[ErrorCode.MINUTES_CHANGED][1]
    assert "minutes" not in response.json()
    saved = _minutes(_db(app), meeting_id)
    assert saved.summary == "EDITADA NO CELULAR"
    assert saved.is_edited is True
    assert fake.calls == 1


@pytest.mark.parametrize("row", ["ai", "edited"])
def test_kept_after_meeting_deleted_during_failed_call_is_404(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, row: str
) -> None:
    """Review da B2: reuniao excluida logo antes da falha da IA. `404`, nunca `200 kept`."""
    client, app = ai_app
    _turn_on(app)
    meeting_id, body = _seed_kept_row(app, settings, row)
    fake = _fake(app)
    fake.error = ConnectorError(AIStatus.NETWORK)

    def delete_meeting() -> None:
        deleted, _ = _db(app).delete_meeting_hard(meeting_id)
        assert deleted

    fake.on_complete = delete_meeting

    response = _regenerate(client, meeting_id, **body)

    _assert_error(response, 404, "not_found")
    assert _db(app).get_meeting_record(meeting_id) is None
    assert _raw_minutes(app, meeting_id) is None
    assert fake.calls == 1


@pytest.mark.parametrize("row", ["ai", "edited"])
def test_kept_without_change_returns_current_minutes(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, row: str
) -> None:
    """Sem mudanca durante a chamada: `200 kept` como hoje, com a ata atual no corpo."""
    client, app = ai_app
    _turn_on(app)
    meeting_id, body = _seed_kept_row(app, settings, row)
    _fake(app).error = ConnectorError(AIStatus.NETWORK)
    before = _raw_minutes(app, meeting_id)

    response = _regenerate(client, meeting_id, **body)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["outcome"] == "kept"
    assert payload["ai_error"] == "network"
    current = _minutes(_db(app), meeting_id)
    assert payload["minutes"] == current.model_dump(mode="json")
    assert payload["minutes"]["is_edited"] is (row == "edited")
    assert _raw_minutes(app, meeting_id) == before


def test_regenerate_reads_epoch_then_fingerprint_then_data(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Issue #105: impressao antes dos dados da IA; `epoch` antes da impressao."""
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)
    db, runtime = _db(app), _rt(app)
    order: list[str] = []
    originals = {
        "active": runtime.active,
        "generate": runtime.generate,
        "fingerprint": db.get_minutes_fingerprint,
        "detail": db.get_meeting_detail,
    }

    def spy(name: str) -> Callable[..., Any]:
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            order.append(name)
            return originals[name](*args, **kwargs)

        return wrapper

    monkeypatch.setattr(runtime, "active", spy("active"))
    monkeypatch.setattr(runtime, "generate", spy("generate"))
    monkeypatch.setattr(db, "get_minutes_fingerprint", spy("fingerprint"))
    monkeypatch.setattr(db, "get_meeting_detail", spy("detail"))

    assert _regenerate(client, meeting_id).status_code == 200
    # epoch (active) -> impressao -> dados enviados a IA -> chamada.
    assert "active" in order
    tail = order[order.index("active"):]
    assert tail[: tail.index("generate") + 1][0] == "active"
    after_fp = tail[tail.index("fingerprint"):]
    assert after_fp[0] == "fingerprint"
    assert "detail" in after_fp[: after_fp.index("generate")]
    assert order.count("generate") == 1


def test_busy_slot_returns_409_on_regenerate(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    client, app = ai_app
    _turn_on(app)
    fake = _fake(app)
    fake.block = True
    first = _seed_completed(app, settings)
    second = _seed_completed(app, settings)
    second_before = _raw_minutes(app, second)

    thread, box = _in_thread(lambda: _regenerate(client, first))
    try:
        assert fake.started.wait(10)
        response = _regenerate(client, second)
        _assert_error(response, 409, "ai_busy")
        assert response.json()["error"]["message"] == AI_HTTP_ERRORS[ErrorCode.AI_BUSY][1]
        assert _raw_minutes(app, second) == second_before
    finally:
        fake.release.set()
        thread.join(10)
    assert box["result"].status_code == 200
    assert box["result"].json()["minutes"]["provider"] == "claude"
    assert fake.calls == 1


def test_unexpected_error_on_regenerate_is_a_failed_row_not_500(
    ai_app: tuple[TestClient, FastAPI], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, app = ai_app
    _turn_on(app)
    meeting_id = _seed_completed(app, settings)

    def boom(**_kwargs: Any) -> MinutesOut:
        raise RuntimeError("falha ficticia")

    monkeypatch.setattr(_rt(app), "generate", boom)

    response = _regenerate(client, meeting_id)

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] == "unavailable"
    assert payload["minutes"]["provider"] == LOCAL


def test_regenerate_without_ai_keeps_todays_response(
    ai_app: tuple[TestClient, FastAPI], settings: Settings
) -> None:
    client, app = ai_app
    meeting_id = _seed_completed(app, settings)

    response = _regenerate(client, meeting_id)

    payload = response.json()
    assert response.status_code == 200
    assert payload["outcome"] == "replaced"
    assert payload["ai_error"] is None
    assert payload["minutes"]["provider"] == LOCAL
    assert sum(f.calls for f in app.state.fakes.values()) == 0


def test_fallback_logs_only_codes(
    settings: Settings,
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    fakes = _fakes()
    fakes["claude"].error = ConnectorError(AIStatus.SESSION_EXPIRED)
    runtime = _runtime(settings, db, fakes)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    meeting = make_meeting(title="Titulo ficticio sigiloso")

    _process(_worker(settings, db), meeting.id, runtime)

    events = [r for r in caplog.records if r.getMessage() == "minutes_ai_fallback"]
    assert len(events) == 1
    assert getattr(events[0], FIELDS_ATTR) == {
        "meeting_id": meeting.id,
        "provider": "claude",
        "error_code": "session_expired",
    }
    assert not events[0].exc_info
    assert "Titulo ficticio sigiloso" not in caplog.text


# --- Emenda G3 (X2): CA-ATA-17, marcacao experimental e protecao de edicao -------------------


@pytest.mark.parametrize("provider", AI_PROVIDERS)
@pytest.mark.parametrize("consent", ["valid", "missing_date", "wrong_version", "missing_training"])
def test_experimental_minutes_are_marked(
    tmp_path: Path, provider: str, consent: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from cras_atas.services.ai import runtime as runtime_module
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    exp_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / f"exp-{provider}" / "data",
        models_dir=str(tmp_path / f"exp-{provider}" / "models"),
        ai_experimental=True,
    )
    fakes = _fakes()
    app = create_app(
        exp_settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=None,
    )
    app.state.fakes = fakes
    audio = generate_tone_wav(tmp_path / f"tom-{provider}.wav", duration_sec=1.0)

    with TestClient(app) as client:
        _rt(app).turn_on(provider, AI_EXPERIMENTAL_CONSENT_VERSION)  # type: ignore[arg-type]

        with _db(app).connect() as conn:
            if consent == "missing_date":
                conn.execute("UPDATE ai_settings SET consent_at = NULL")
            elif consent == "wrong_version":
                conn.execute("UPDATE ai_settings SET consent_version = '2026-12'")
            elif consent == "missing_training":
                conn.execute("UPDATE ai_settings SET training_checked_at = NULL")

        resolve = Mock(wraps=runtime_module.resolve_profiles)
        monkeypatch.setattr(runtime_module, "resolve_profiles", resolve)

        # 1. Geracao inicial no worker marca provider_experimental = True (1 no SQLite).
        with audio.open("rb") as fh:
            created = client.post(
                API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
            )
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
        assert _wait_terminal(client, meeting_id) == "completed"
        minutes = _minutes(_db(app), meeting_id)
        if consent != "valid":
            assert minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
            assert minutes.provider_experimental is False
            assert minutes.requested_provider is None
            assert minutes.fallback_reason is None
            regenerated = _regenerate(client, meeting_id)
            assert regenerated.status_code == 200
            assert regenerated.json()["minutes"]["provider"] == LOCAL
            assert regenerated.json()["minutes"]["provider_experimental"] is False
            assert all(fake.calls == 0 for fake in fakes.values())
            assert _rt(app).active()[0] == MinutesProvider.LOCAL_EXTRACTIVE
            return
        assert resolve.call_count == 1
        assert minutes.provider == MinutesProvider(provider)
        assert minutes.provider_experimental is True
        assert minutes.requested_provider is None
        assert minutes.fallback_reason is None
        assert json.loads(_raw_minutes(app, meeting_id) or b"{}")["provider_experimental"] == 1
        assert fakes[provider].calls == 1

        # 2. Edicao preserva provider_experimental = True.
        _edit(app, meeting_id)
        edited = _minutes(_db(app), meeting_id)
        assert edited.is_edited is True
        assert edited.provider_experimental is True
        assert json.loads(_raw_minutes(app, meeting_id) or b"{}")["provider_experimental"] == 1

        # 3. Regeneracao com engine="local" grava provider_experimental = False (0).
        local_regen = _regenerate(client, meeting_id, engine="local", force=True)
        assert local_regen.status_code == 200
        assert local_regen.json()["minutes"]["provider"] == LOCAL
        assert local_regen.json()["minutes"]["provider_experimental"] is False
        assert json.loads(_raw_minutes(app, meeting_id) or b"{}")["provider_experimental"] == 0
        assert fakes[provider].calls == 1

        # 4. Regeneracao com IA experimental grava provider_experimental = True (1).
        resolve.reset_mock()
        exp_regen = _regenerate(client, meeting_id)
        assert resolve.call_count == 1
        assert exp_regen.status_code == 200
        assert exp_regen.json()["minutes"]["provider"] == provider
        assert exp_regen.json()["minutes"]["provider_experimental"] is True
        assert json.loads(_raw_minutes(app, meeting_id) or b"{}")["provider_experimental"] == 1
        assert fakes[provider].calls == 2

        # 5. Reprocessamento com IA experimental funcionando tambem grava 1.
        assert client.post(f"{API}/{meeting_id}/reprocess").status_code == 202
        assert _wait_terminal(client, meeting_id) == "completed"
        reproc = _minutes(_db(app), meeting_id)
        assert reproc.provider == MinutesProvider(provider)
        assert reproc.provider_experimental is True
        assert json.loads(_raw_minutes(app, meeting_id) or b"{}")["provider_experimental"] == 1
        assert fakes[provider].calls == 3

        # 6. Plano B (falha no processamento e na regeneracao de ata local) grava 0 com motivo.
        fakes[provider].error = ConnectorError(AIStatus.TIMEOUT)
        with audio.open("rb") as fh:
            failed_upload = client.post(
                API, data={"source_type": "upload"}, files={"audio": ("tom.wav", fh, "audio/wav")}
            )
        fb_id = failed_upload.json()["id"]
        assert _wait_terminal(client, fb_id) == "completed"
        fb_minutes = _minutes(_db(app), fb_id)
        assert fb_minutes.provider == MinutesProvider.LOCAL_EXTRACTIVE
        assert fb_minutes.requested_provider == MinutesProvider(provider)
        assert fb_minutes.fallback_reason == AIStatus.TIMEOUT
        assert fb_minutes.provider_experimental is False
        assert json.loads(_raw_minutes(app, fb_id) or b"{}")["provider_experimental"] == 0
        assert fakes[provider].calls == 4

        fakes[provider].error = ConnectorError(AIStatus.USAGE_LIMIT)
        fb_regen = _regenerate(client, fb_id)
        assert fb_regen.status_code == 200
        assert fb_regen.json()["outcome"] == "replaced"
        assert fb_regen.json()["ai_error"] == "usage_limit"
        assert fb_regen.json()["minutes"]["provider"] == LOCAL
        assert fb_regen.json()["minutes"]["provider_experimental"] is False
        assert json.loads(_raw_minutes(app, fb_id) or b"{}")["provider_experimental"] == 0
        assert fakes[provider].calls == 5

    # Controle: provedor ready grava provider_experimental = False (0).
    ready_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / f"ready-{provider}" / "data",
        models_dir=str(tmp_path / f"ready-{provider}" / "models"),
        ai_experimental=False,
    )
    ready_fakes = _fakes()
    ready_app = create_app(
        ready_settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=ready_fakes,  # type: ignore[arg-type]
        ai_profiles=READY_PROFILES,
    )
    with TestClient(ready_app) as ready_client:
        _rt(ready_app).turn_on(provider, AI_CONSENT_VERSION)  # type: ignore[arg-type]
        ready_id = _seed_completed(ready_app, ready_settings)
        ready_regen = _regenerate(ready_client, ready_id)
        assert ready_regen.status_code == 200
        assert ready_regen.json()["minutes"]["provider"] == provider
        assert ready_regen.json()["minutes"]["provider_experimental"] is False
        assert json.loads(_raw_minutes(ready_app, ready_id) or b"{}")["provider_experimental"] == 0


def test_experimental_failure_keeps_edited_minutes(tmp_path: Path) -> None:
    from cras_atas.services.ai.contracts import AI_EXPERIMENTAL_CONSENT_VERSION

    exp_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        ai_experimental=True,
    )
    fakes = _fakes()
    app = create_app(
        exp_settings,
        asr=FakeASR(),
        diarizer=FakeDiarizer(),
        configure_logging=False,
        frontend_dir=None,
        ai_connectors=fakes,  # type: ignore[arg-type]
        ai_profiles=None,
    )
    app.state.fakes = fakes

    with TestClient(app) as client:
        _rt(app).turn_on("claude", AI_EXPERIMENTAL_CONSENT_VERSION)
        meeting_id = _seed_completed(app, exp_settings)

        # Gera a ata experimental inicial via regeneracao.
        first = _regenerate(client, meeting_id)
        assert first.status_code == 200
        assert first.json()["minutes"]["provider"] == "claude"
        assert first.json()["minutes"]["provider_experimental"] is True
        assert fakes["claude"].calls == 1

        # 1. Ata experimental sem edicao: falha na regeneracao mantem a ata (1 chamada).
        unedit_before = _raw_minutes(app, meeting_id)
        fakes["claude"].error = ConnectorError(AIStatus.CLI_UNSUPPORTED)
        kept_ai = _regenerate(client, meeting_id)
        assert kept_ai.status_code == 200
        assert kept_ai.json()["outcome"] == "kept"
        assert kept_ai.json()["ai_error"] == "cli_unsupported"
        assert kept_ai.json()["minutes"]["provider_experimental"] is True
        assert _raw_minutes(app, meeting_id) == unedit_before
        assert fakes["claude"].calls == 2

        # 2. Ata experimental editada: sem force = 409; com force e falha = kept (1 chamada).
        _edit(app, meeting_id)
        edited_before = _raw_minutes(app, meeting_id)
        assert edited_before is not None

        _assert_error(_regenerate(client, meeting_id), 409, "minutes_edited")
        assert _raw_minutes(app, meeting_id) == edited_before
        assert fakes["claude"].calls == 2

        fakes["claude"].error = ConnectorError(AIStatus.TIMEOUT)
        kept_edited = _regenerate(client, meeting_id, force=True)
        assert kept_edited.status_code == 200
        payload = kept_edited.json()
        assert payload["outcome"] == "kept"
        assert payload["ai_error"] == "timeout"
        assert payload["minutes"]["summary"] == EDITED_TEXT
        assert payload["minutes"]["is_edited"] is True
        assert payload["minutes"]["provider"] == "claude"
        assert payload["minutes"]["provider_experimental"] is True
        assert _raw_minutes(app, meeting_id) == edited_before
        assert fakes["claude"].calls == 3
