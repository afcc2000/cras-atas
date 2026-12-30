"""Runtime da ata com IA: motor efetivo, vaga unica, desligar e parada (plano 4.6, B1).

Somente conectores falsos em memoria: nenhum CLI, processo, rede ou login de verdade.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.main import REPO_ROOT, create_app
from cras_atas.schemas import (
    AIStatus,
    MeetingSourceType,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai import runtime as runtime_module
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    NOT_EVALUATED,
    READY,
    AiBusyError,
    AiCancelledError,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import (
    NOT_PERSISTED,
    SLOT_POLL_SEC,
    TEST_MAX_TIMEOUT_SEC,
    TEST_MIN_INTERVAL_SEC,
    AiRuntime,
    AiTestTooSoonError,
)

LOCAL = MinutesProvider.LOCAL_EXTRACTIVE
READY_PROFILES = {
    "claude": ProviderProfile(READY, None, None, None),
    "chatgpt": ProviderProfile(READY, None, None, None),
}
GOOD_ANSWER = {
    "summary": "O grupo testou a conexão do aplicativo.",
    "topics_and_decisions": [],
    "action_items": [],
}
WAIT = 5.0  # limite de espera das threads; os testes terminam bem antes


class FakeConnector:
    """Duble do `MinutesConnector`: conta chamadas e simultaneas, pode segurar a chamada."""

    def __init__(
        self,
        provider: str = "claude",
        *,
        answer: object = None,
        error: BaseException | None = None,
        check_result: AIStatus | BaseException = AIStatus.CONNECTED,
        block: bool = False,
    ) -> None:
        self.provider = provider
        self.answer = GOOD_ANSWER if answer is None else answer
        self.error = error
        self.check_result = check_result
        self.block = block
        self.calls = 0
        self.checks = 0
        self.running = 0
        self.max_running = 0
        self.prompts: list[MinutesPrompt] = []
        self.deadlines: list[float] = []
        self.started = threading.Event()
        self.release = threading.Event()
        self.on_cancel: Callable[[], object] | None = None
        self.seen_on_cancel: object = None
        self._lock = threading.Lock()

    def check(self) -> AIStatus:
        self.checks += 1
        if isinstance(self.check_result, BaseException):
            raise self.check_result
        return self.check_result

    def complete(self, prompt: MinutesPrompt, *, deadline: float, cancelled) -> str:
        with self._lock:
            self.calls += 1
            self.running += 1
            self.max_running = max(self.max_running, self.running)
        self.prompts.append(prompt)
        self.deadlines.append(deadline)
        self.started.set()
        try:
            if self.block:
                while not self.release.wait(0.01):
                    if cancelled():
                        if self.on_cancel is not None:
                            self.seen_on_cancel = self.on_cancel()
                        raise AiCancelledError
            if self.error is not None:
                raise self.error
            if isinstance(self.answer, str):
                return self.answer
            return json.dumps(self.answer, ensure_ascii=False)
        finally:
            with self._lock:
                self.running -= 1


class Runner(threading.Thread):
    """Roda uma chamada em outra thread e guarda o resultado ou a excecao."""

    def __init__(self, fn: Callable[[], object]) -> None:
        super().__init__(daemon=True)
        self.fn = fn
        self.result: object = None
        self.error: BaseException | None = None

    def run(self) -> None:
        try:
            self.result = self.fn()
        except BaseException as exc:
            self.error = exc

    def finish(self) -> Runner:
        self.join(WAIT)
        assert not self.is_alive(), "chamada nao terminou"
        return self


class Clock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _meeting(meeting_id: str = "reuniao-ficticia") -> MeetingSummaryOut:
    return MeetingSummaryOut(
        id=meeting_id,
        title="Reunião fictícia",
        source_type=MeetingSourceType.UPLOAD,
        audio_mime="audio/wav",
        audio_bytes=0,
        status=MeetingStatus.GENERATING_MINUTES,
        progress_pct=80,
        stage_label="Gerando ata",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )


SPEAKERS = [
    SpeakerOut(
        id="falante-1",
        speaker_key="SPEAKER_00",
        default_label="Falante 1",
        display_name="Falante 1",
        segment_count=1,
        talk_time_sec=3.0,
    )
]
SEGMENTS = [
    SegmentOut(
        id="trecho-1",
        seq_index=0,
        start_sec=0.0,
        end_sec=3.0,
        speaker_key="SPEAKER_00",
        speaker_name="Falante 1",
        text="Vamos testar a conexão do aplicativo.",
        confidence=0.9,
    )
]


def _never() -> bool:
    return False


def _generate(
    runtime: AiRuntime,
    epoch: int,
    *,
    provider: str = "claude",
    wait: bool = False,
    meeting_id: str = "reuniao-ficticia",
    cancelled: Callable[[], bool] = _never,
) -> MinutesOut:
    return runtime.generate(
        provider=provider,  # type: ignore[arg-type]
        epoch=epoch,
        meeting=_meeting(meeting_id),
        speakers=SPEAKERS,
        segments=SEGMENTS,
        cancelled=cancelled,
        wait=wait,
    )


def _start(fn: Callable[[], object]) -> Runner:
    runner = Runner(fn)
    runner.start()
    return runner


def _wait_until(condition: Callable[[], bool], timeout: float = WAIT) -> None:
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "condicao nao aconteceu a tempo"
        time.sleep(0.005)


def _runtime(
    settings: Settings,
    db: Database,
    *connectors: FakeConnector,
    profiles: dict[str, ProviderProfile] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> AiRuntime:
    return AiRuntime(
        settings,
        db,
        connectors={c.provider: c for c in connectors},  # type: ignore[misc]
        profiles=READY_PROFILES if profiles is None else profiles,  # type: ignore[arg-type]
        clock=clock,
    )


@pytest.fixture
def connector() -> Iterator[FakeConnector]:
    fake = FakeConnector()
    yield fake
    fake.release.set()  # nunca deixa thread presa


# --- Regra 1: motor efetivo -----------------------------------------------------------------


def test_active_uses_ready_provider_with_current_consent(settings: Settings, db: Database) -> None:
    runtime = _runtime(settings, db, FakeConnector())
    assert runtime.active() == (LOCAL, 0)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    assert runtime.active() == (MinutesProvider.CLAUDE, epoch)
    switched = runtime.turn_on("chatgpt", AI_CONSENT_VERSION)
    assert switched == epoch + 1
    assert runtime.active() == (MinutesProvider.CHATGPT, switched)
    assert runtime.turn_off() == switched + 1
    assert runtime.active() == (LOCAL, switched + 1)


def _break_reads(db: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(db, "get_ai_settings", broken)


def _clear_training_check(db: Database) -> None:
    with db.connect() as conn:
        conn.execute("UPDATE ai_settings SET training_checked_at = NULL WHERE id = 1")
        conn.commit()


@pytest.mark.parametrize(
    "doubt",
    ["not_evaluated", "old_consent", "no_training_check", "db_error"],
)
def test_doubt_always_falls_back_to_local_engine(
    settings: Settings, db: Database, monkeypatch: pytest.MonkeyPatch, doubt: str
) -> None:
    profiles = dict(READY_PROFILES)
    version = AI_CONSENT_VERSION
    if doubt == "not_evaluated":
        profiles["claude"] = ProviderProfile(NOT_EVALUATED, None, None, None)
    if doubt == "old_consent":
        version = "2025-01"
    db.turn_on_ai("claude", version)
    if doubt == "no_training_check":
        _clear_training_check(db)
    runtime = _runtime(settings, db, FakeConnector(), profiles=profiles)
    if doubt == "db_error":
        _break_reads(db, monkeypatch)

    engine, _epoch = runtime.active()
    assert engine == LOCAL
    assert runtime.state(can_manage=True).active_provider is None


def test_env_provider_wins_over_screen_choice(
    tmp_path: Path, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        minutes_provider="openai_compatible",
    )
    db.turn_on_ai("claude", AI_CONSENT_VERSION)
    runtime = _runtime(settings, db, FakeConnector())
    assert runtime.active()[0] == MinutesProvider.OPENAI_COMPATIBLE
    state = runtime.state(can_manage=True)
    assert state.managed_by_env is True
    assert state.active_provider is None
    _break_reads(db, monkeypatch)
    assert runtime.active() == (MinutesProvider.OPENAI_COMPATIBLE, 0)


# --- Regra 2: vaga unica ----------------------------------------------------------------------


def test_single_slot_runs_one_process(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)

    first = _start(lambda: _generate(runtime, epoch, meeting_id="a"))
    assert connector.started.wait(WAIT)

    with pytest.raises(AiBusyError):
        _generate(runtime, epoch, meeting_id="b", wait=False)
    with pytest.raises(AiBusyError):
        runtime.check("claude")
    with pytest.raises(AiBusyError):
        runtime.test("claude")
    assert connector.checks == 0

    second = _start(lambda: _generate(runtime, epoch, meeting_id="c", wait=True))
    time.sleep(3 * SLOT_POLL_SEC)
    assert second.is_alive()
    assert connector.calls == 1

    connector.release.set()
    first.finish()
    second.finish()
    assert first.error is None and second.error is None
    assert isinstance(second.result, MinutesOut)
    assert connector.calls == 2
    assert connector.max_running == 1


def test_waiting_call_sees_cancel_within_poll_interval(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    assert SLOT_POLL_SEC <= 0.2
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    holder = _start(lambda: _generate(runtime, epoch, meeting_id="a"))
    assert connector.started.wait(WAIT)

    stop = threading.Event()
    waiting = _start(
        lambda: _generate(runtime, epoch, meeting_id="b", wait=True, cancelled=stop.is_set)
    )
    time.sleep(2 * SLOT_POLL_SEC)
    started = time.monotonic()
    stop.set()
    waiting.finish()
    elapsed = time.monotonic() - started
    assert isinstance(waiting.error, AiCancelledError)
    assert elapsed < SLOT_POLL_SEC + 0.5  # folga para CI lento

    deleted = _start(lambda: _generate(runtime, epoch, meeting_id="c", wait=True))
    time.sleep(2 * SLOT_POLL_SEC)
    runtime.cancel_meeting("c")
    assert isinstance(deleted.finish().error, AiCancelledError)

    connector.release.set()
    assert holder.finish().error is None
    assert connector.calls == 1


def test_deadline_starts_when_slot_is_obtained(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    clock = Clock(1000.0)
    connector.block = True
    runtime = _runtime(settings, db, connector, clock=clock)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    first = _start(lambda: _generate(runtime, epoch, meeting_id="a"))
    assert connector.started.wait(WAIT)
    second = _start(lambda: _generate(runtime, epoch, meeting_id="b", wait=True))
    time.sleep(2 * SLOT_POLL_SEC)

    clock.now = 5000.0  # o tempo na fila nao conta no prazo
    connector.block = False
    connector.release.set()
    first.finish()
    second.finish()
    assert second.error is None
    assert connector.deadlines == [
        1000.0 + settings.ai_timeout_sec,
        5000.0 + settings.ai_timeout_sec,
    ]


def test_epoch_is_rechecked_when_slot_is_obtained(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    first = _start(lambda: _generate(runtime, epoch, meeting_id="a"))
    assert connector.started.wait(WAIT)
    waiting = _start(lambda: _generate(runtime, epoch, meeting_id="b", wait=True))
    time.sleep(2 * SLOT_POLL_SEC)

    # Desliga e religa o mesmo provedor direto no banco: so o epoch denuncia a troca.
    db.turn_off_ai()
    db.turn_on_ai("claude", AI_CONSENT_VERSION)
    connector.block = False
    connector.release.set()
    first.finish()
    waiting.finish()

    assert isinstance(waiting.error, ConnectorError)
    assert waiting.error.code is AIStatus.TURNED_OFF
    assert connector.calls == 1  # a segunda nunca abriu processo


def test_stale_epoch_never_reaches_connector(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch - 1)
    assert info.value.code is AIStatus.TURNED_OFF
    with pytest.raises(ConnectorError):
        _generate(runtime, epoch, provider="chatgpt")
    assert connector.calls == 0


# --- Regra 3: desligar ------------------------------------------------------------------------


def test_turn_off_ends_running_call(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: _generate(runtime, epoch))
    assert connector.started.wait(WAIT)

    started = time.monotonic()
    runtime.turn_off()
    running.finish()
    assert time.monotonic() - started < 2.0
    assert isinstance(running.error, ConnectorError)
    assert running.error.code is AIStatus.TURNED_OFF
    assert connector.running == 0
    assert "claude" not in db.get_ai_provider_statuses()  # turned_off nao fala da conexao

    with pytest.raises(ConnectorError):
        _generate(runtime, epoch)
    assert connector.calls == 1  # nenhuma chamada depois de desligar


def test_turn_off_writes_epoch_before_ending_call(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    connector.on_cancel = db.get_ai_settings
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: _generate(runtime, epoch))
    assert connector.started.wait(WAIT)

    runtime.turn_off()
    running.finish()
    seen = connector.seen_on_cancel
    assert seen is not None, "o conector nao viu o pedido de parada"
    assert seen.active_provider is None  # type: ignore[attr-defined]
    assert seen.epoch == epoch + 1  # type: ignore[attr-defined]


def test_switching_provider_ends_call_of_old_epoch(settings: Settings, db: Database) -> None:
    claude = FakeConnector("claude", block=True)
    chatgpt = FakeConnector("chatgpt")
    runtime = _runtime(settings, db, claude, chatgpt)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: _generate(runtime, epoch))
    assert claude.started.wait(WAIT)
    try:
        runtime.turn_on("chatgpt", AI_CONSENT_VERSION)
        running.finish()
    finally:
        claude.release.set()
    assert isinstance(running.error, ConnectorError)
    assert running.error.code is AIStatus.TURNED_OFF


def test_turn_on_keeps_the_generation_of_its_own_consent(
    settings: Settings, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gravada a escolha, o worker ja le o `epoch` novo antes de as chamadas antigas pararem."""
    claude = FakeConnector("claude", block=True)
    runtime = _runtime(settings, db, claude)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    old = _start(lambda: _generate(runtime, epoch))
    assert claude.started.wait(WAIT)
    newer: list[Runner] = []
    real_turn_on = db.turn_on_ai

    def turn_on_ai(*args: object, **kwargs: object) -> int:
        current = real_turn_on(*args, **kwargs)  # type: ignore[arg-type]
        newer.append(_start(lambda: _generate(runtime, current, wait=True)))
        _wait_until(lambda: len(runtime._calls) == 2)
        return current

    monkeypatch.setattr(db, "turn_on_ai", turn_on_ai)
    try:
        runtime.turn_on("claude", AI_CONSENT_VERSION)
        old.finish()
    finally:
        claude.release.set()
    assert isinstance(old.error, ConnectorError)
    assert old.error.code is AIStatus.TURNED_OFF
    assert newer[0].finish().error is None
    assert isinstance(newer[0].result, MinutesOut)


def test_answer_after_turn_off_is_discarded(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)

    def late_answer(prompt: MinutesPrompt, *, deadline: float, cancelled) -> str:
        runtime.turn_off()  # desligado enquanto a resposta chegava
        return json.dumps(GOOD_ANSWER, ensure_ascii=False)

    connector.complete = late_answer  # type: ignore[method-assign]
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch)
    assert info.value.code is AIStatus.TURNED_OFF
    assert "claude" not in db.get_ai_provider_statuses()


def test_cancel_meeting_ends_only_that_meeting(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: _generate(runtime, epoch, meeting_id="a"))
    assert connector.started.wait(WAIT)

    runtime.cancel_meeting("outra")
    time.sleep(3 * SLOT_POLL_SEC)
    assert running.is_alive()

    runtime.cancel_meeting("a")
    assert isinstance(running.finish().error, AiCancelledError)
    assert db.get_ai_provider_statuses() == {}


# --- Regra 4: estado salvo --------------------------------------------------------------------


def test_generate_success_saves_connected(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    result = _generate(runtime, epoch)
    assert result.provider is MinutesProvider.CLAUDE
    assert db.get_ai_provider_statuses()["claude"].status is AIStatus.CONNECTED


PERSISTED = sorted(set(AIStatus) - NOT_PERSISTED - {AIStatus.CONNECTED})


def test_not_persisted_codes_match_plan() -> None:
    assert {
        AIStatus.INVALID_OUTPUT,
        AIStatus.INPUT_TOO_LARGE,
        AIStatus.TIMEOUT,
        AIStatus.REFUSED,
        AIStatus.TURNED_OFF,
    } <= NOT_PERSISTED
    assert AIStatus.CONNECTED not in NOT_PERSISTED
    assert AIStatus.NOT_LOGGED_IN in PERSISTED


@pytest.mark.parametrize("code", sorted(set(AIStatus) - {AIStatus.CONNECTED}))
def test_generate_saves_only_connection_codes(
    settings: Settings, db: Database, code: AIStatus
) -> None:
    connector = FakeConnector(error=ConnectorError(code))
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    db.save_ai_provider_status("claude", AIStatus.CONNECTED)
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch)
    assert info.value.code is code
    saved = db.get_ai_provider_statuses()["claude"].status
    assert saved is (AIStatus.CONNECTED if code in NOT_PERSISTED else code)


def test_invalid_answer_is_not_saved_as_connection_state(
    settings: Settings, db: Database
) -> None:
    connector = FakeConnector(answer="isto nao e json")
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch)
    assert info.value.code is AIStatus.INVALID_OUTPUT
    assert db.get_ai_provider_statuses() == {}


def test_unexpected_connector_error_becomes_code_only(settings: Settings, db: Database) -> None:
    bait = "isca" + "@" + "exemplo.invalid"
    connector = FakeConnector(error=RuntimeError(bait))
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch)
    assert info.value.code is AIStatus.UNAVAILABLE
    assert bait not in str(info.value)
    assert info.value.__cause__ is None


def test_check_is_accepted_when_not_evaluated_and_saves_code(
    settings: Settings, db: Database
) -> None:
    connector = FakeConnector(check_result=AIStatus.NOT_LOGGED_IN)
    profiles = {
        "claude": ProviderProfile(NOT_EVALUATED, None, None, None),
        "chatgpt": ProviderProfile(NOT_EVALUATED, None, None, None),
    }
    runtime = _runtime(settings, db, connector, profiles=profiles)
    out = runtime.check("claude")
    assert out.status is AIStatus.NOT_LOGGED_IN
    assert out.availability == NOT_EVALUATED
    assert out.checked_at == db.get_ai_provider_statuses()["claude"].checked_at
    assert connector.calls == 0  # check nunca chama o modelo

    connector.check_result = RuntimeError("falha qualquer")
    assert runtime.check("claude").status is AIStatus.UNAVAILABLE
    missing = runtime.check("chatgpt")  # sem conector: CLI ausente
    assert missing.status is AIStatus.CLI_MISSING


DB_ERROR_TEXT = "database is locked " + "isca" + "@" + "exemplo.invalid"


class LogCapture(logging.Handler):
    """Guarda os registros do logger da IA, mesmo com `propagate = False`."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def ai_log() -> Iterator[LogCapture]:
    capture = LogCapture()
    previous = runtime_module.logger.level
    runtime_module.logger.addHandler(capture)
    runtime_module.logger.setLevel(logging.DEBUG)
    yield capture
    runtime_module.logger.removeHandler(capture)
    runtime_module.logger.setLevel(previous)


def _break_status_writes(db: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise sqlite3.OperationalError(DB_ERROR_TEXT)

    monkeypatch.setattr(db, "save_ai_provider_status", broken)
    monkeypatch.setattr(db, "get_ai_provider_statuses", broken)


def _assert_logged_codes_only(capture: LogCapture, provider: str, status: AIStatus) -> None:
    assert capture.records, "falha do banco nao foi registrada"
    for record in capture.records:
        assert record.getMessage() == "ai_status_not_saved"
        assert not record.exc_info
        assert record.cras_fields == {  # type: ignore[attr-defined]
            "provider": provider,
            "status": status.value,
            "error_code": "database_error",
        }
        assert DB_ERROR_TEXT not in repr(record.__dict__)


def test_status_write_failure_keeps_valid_minutes(
    settings: Settings,
    db: Database,
    connector: FakeConnector,
    monkeypatch: pytest.MonkeyPatch,
    ai_log: LogCapture,
) -> None:
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    _break_status_writes(db, monkeypatch)
    result = _generate(runtime, epoch)
    assert result.provider is MinutesProvider.CLAUDE
    assert result.summary == GOOD_ANSWER["summary"]
    _assert_logged_codes_only(ai_log, "claude", AIStatus.CONNECTED)


def test_status_write_failure_keeps_connector_code(
    settings: Settings, db: Database, monkeypatch: pytest.MonkeyPatch, ai_log: LogCapture
) -> None:
    connector = FakeConnector(error=ConnectorError(AIStatus.NOT_LOGGED_IN))
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    _break_status_writes(db, monkeypatch)
    with pytest.raises(ConnectorError) as info:
        _generate(runtime, epoch)
    assert info.value.code is AIStatus.NOT_LOGGED_IN
    assert info.value.__cause__ is None
    assert info.value.__context__ is None
    _assert_logged_codes_only(ai_log, "claude", AIStatus.NOT_LOGGED_IN)


def test_status_write_failure_keeps_check_and_test_codes(
    settings: Settings, db: Database, monkeypatch: pytest.MonkeyPatch, ai_log: LogCapture
) -> None:
    connector = FakeConnector(check_result=AIStatus.NOT_LOGGED_IN)
    runtime = _runtime(settings, db, connector, clock=Clock(100.0))
    _break_status_writes(db, monkeypatch)

    checked = runtime.check("claude")
    assert checked.status is AIStatus.NOT_LOGGED_IN
    assert checked.checked_at
    tested = runtime.test("claude")
    assert tested.status is AIStatus.CONNECTED
    assert tested.checked_at
    assert [r.cras_fields["status"] for r in ai_log.records] == [  # type: ignore[attr-defined]
        "not_logged_in",
        "connected",
    ]
    for record in ai_log.records:
        assert DB_ERROR_TEXT not in repr(record.__dict__)


def test_status_read_failure_after_write_keeps_code(
    settings: Settings, db: Database, monkeypatch: pytest.MonkeyPatch, ai_log: LogCapture
) -> None:
    runtime = _runtime(settings, db, FakeConnector())

    def broken() -> None:
        raise sqlite3.OperationalError(DB_ERROR_TEXT)

    monkeypatch.setattr(db, "get_ai_provider_statuses", broken)
    out = runtime.check("claude")
    assert out.status is AIStatus.CONNECTED
    assert out.checked_at
    monkeypatch.undo()
    assert db.get_ai_provider_statuses()["claude"].status is AIStatus.CONNECTED
    assert [r.getMessage() for r in ai_log.records] == ["ai_status_not_read"]
    assert DB_ERROR_TEXT not in repr(ai_log.records[0].__dict__)


@pytest.mark.parametrize(
    ("timeout_sec", "expected"),
    [(180, TEST_MAX_TIMEOUT_SEC), (60, 60.0), (45, 45.0), (30, 30.0)],
)
def test_test_deadline_is_min_of_60_and_env_timeout(
    tmp_path: Path, db: Database, timeout_sec: int, expected: float
) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
        ai_timeout_sec=timeout_sec,
    )
    connector = FakeConnector()
    runtime = _runtime(settings, db, connector, clock=Clock(100.0))
    assert runtime.test("claude").status is AIStatus.CONNECTED
    assert connector.deadlines == [100.0 + expected]

    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    _generate(runtime, epoch)
    assert connector.deadlines[1] == 100.0 + timeout_sec  # generate segue o .env


def test_test_sends_fixed_phrase_and_keeps_30s_interval(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    clock = Clock(100.0)
    runtime = _runtime(settings, db, connector, clock=clock)
    assert runtime.test("claude").status is AIStatus.CONNECTED
    data = connector.prompts[0].data_json
    assert "Vamos testar a conexão do aplicativo." in data
    assert db.get_ai_provider_statuses()["claude"].status is AIStatus.CONNECTED

    clock.now += TEST_MIN_INTERVAL_SEC - 1
    with pytest.raises(AiTestTooSoonError):
        runtime.test("chatgpt")  # intervalo vale para o app todo
    assert connector.calls == 1

    clock.now += 1
    connector.answer = "isto nao e json"
    out = runtime.test("claude")
    assert out.status is AIStatus.INVALID_OUTPUT  # aparece so na resposta
    assert db.get_ai_provider_statuses()["claude"].status is AIStatus.CONNECTED


def test_busy_test_does_not_start_interval(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    clock = Clock(100.0)
    runtime = _runtime(settings, db, connector, clock=clock)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    holder = _start(lambda: _generate(runtime, epoch))
    assert connector.started.wait(WAIT)
    with pytest.raises(AiBusyError):
        runtime.test("claude")
    connector.block = False
    connector.release.set()
    holder.finish()
    assert runtime.test("claude").status is AIStatus.CONNECTED


def test_turn_off_ends_running_test(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: runtime.test("claude"))
    assert connector.started.wait(WAIT)
    runtime.turn_off()
    running.finish()
    assert running.error is None
    assert running.result.status is AIStatus.TURNED_OFF  # type: ignore[attr-defined]
    assert db.get_ai_provider_statuses() == {}


# --- Regra 7: parada do app -------------------------------------------------------------------


def test_shutdown_ends_running_call_and_refuses_new_ones(
    settings: Settings, db: Database, connector: FakeConnector
) -> None:
    connector.block = True
    runtime = _runtime(settings, db, connector)
    epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
    running = _start(lambda: _generate(runtime, epoch))
    assert connector.started.wait(WAIT)

    started = time.monotonic()
    runtime.shutdown()
    assert time.monotonic() - started < 2.0
    assert connector.running == 0  # shutdown so volta com a vaga livre
    assert isinstance(running.finish().error, AiCancelledError)
    with pytest.raises(AiCancelledError):
        _generate(runtime, epoch)
    with pytest.raises(AiCancelledError):
        runtime.check("claude")
    assert connector.calls == 1
    assert db.get_ai_provider_statuses() == {}


def test_shutdown_ends_call_before_worker(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    connector = FakeConnector(block=True)
    app = create_app(
        settings,
        configure_logging=False,
        frontend_dir=None,
        ai_connectors={"claude": connector},  # type: ignore[dict-item]
        ai_profiles=READY_PROFILES,  # type: ignore[arg-type]
    )
    runtime: AiRuntime = app.state.ai_runtime
    worker = app.state.worker
    order: list[str] = []
    running_when_worker_stops: list[int] = []

    real_ai_shutdown = runtime.shutdown
    real_worker_shutdown = worker.shutdown

    def ai_shutdown() -> None:
        order.append("ai_runtime")
        real_ai_shutdown()

    def worker_shutdown(*args: object, **kwargs: object) -> None:
        order.append("worker")
        running_when_worker_stops.append(connector.running)
        real_worker_shutdown(*args, **kwargs)

    monkeypatch.setattr(runtime, "shutdown", ai_shutdown)
    monkeypatch.setattr(worker, "shutdown", worker_shutdown)

    with TestClient(app):
        epoch = runtime.turn_on("claude", AI_CONSENT_VERSION)
        running = _start(lambda: _generate(runtime, epoch))
        assert connector.started.wait(WAIT)

    connector.release.set()
    assert order == ["ai_runtime", "worker"]
    assert running_when_worker_stops == [0]
    assert isinstance(running.finish().error, AiCancelledError)


def test_start_script_gives_five_seconds_to_stop() -> None:
    script = (REPO_ROOT / "scripts" / "start-local.ps1").read_text(encoding="utf-8")
    assert "--timeout-graceful-shutdown 5" in script
    assert runtime_module.SHUTDOWN_WAIT_SEC == 5.0


# --- Emenda G3 (X2): CA-ATA-19, uma fotografia de perfis por pedido --------------------------


def test_one_profile_snapshot_per_request(
    tmp_path: Path, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.fixtures.fake_ai_cli import FakeCli

    import cras_atas.services.ai.contracts as contracts_mod
    from cras_atas.services.ai.connector import CliConnector
    from cras_atas.services.ai.contracts import (
        AI_EXPERIMENTAL_CONSENT_VERSION,
        resolve_profiles,
    )
    from cras_atas.services.ai.runtime import AiNotAvailableError

    # 1. Sem flag: runtime.test reconfere a fotografia e levanta AiNotAvailableError.
    locked_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "locked-data",
        models_dir=str(tmp_path / "locked-models"),
        ai_experimental=False,
    )
    locked_connector = FakeConnector("claude")
    locked_rt = AiRuntime(
        locked_settings,
        db,
        connectors={"claude": locked_connector},
        profiles=None,
        clock=Clock(100.0),
    )
    with pytest.raises(AiNotAvailableError):
        locked_rt.test("claude")
    assert locked_connector.calls == 0

    # 2. Contagem: cada operacao do runtime tira exatamente 1 fotografia de resolve_profiles.
    exp_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "exp-data",
        models_dir=str(tmp_path / "exp-models"),
        ai_experimental=True,
    )
    snapshots = 0

    def counted_resolve(s: Settings) -> object:
        nonlocal snapshots
        snapshots += 1
        return resolve_profiles(s)

    monkeypatch.setattr(runtime_module, "resolve_profiles", counted_resolve, raising=False)
    fake_mem = FakeConnector("claude")
    clock = Clock(200.0)
    rt = AiRuntime(
        exp_settings,
        db,
        connectors={"claude": fake_mem},
        profiles=None,
        clock=clock,
    )
    epoch = rt.turn_on("claude", AI_EXPERIMENTAL_CONSENT_VERSION)

    snapshots = 0
    assert rt.active() == (MinutesProvider.CLAUDE, epoch)
    assert snapshots == 1

    snapshots = 0
    state = rt.state(can_manage=True)
    assert state.active_provider == "claude"
    assert snapshots == 1

    snapshots = 0
    checked = rt.check("claude")
    assert checked.availability.value == "experimental"
    assert checked.consent_version == AI_EXPERIMENTAL_CONSENT_VERSION
    assert snapshots == 1

    snapshots = 0
    tested = rt.test("claude")
    assert tested.availability.value == "experimental"
    assert tested.consent_version == AI_EXPERIMENTAL_CONSENT_VERSION
    assert snapshots == 1

    snapshots = 0
    generated = _generate(rt, epoch)
    assert generated.provider_experimental is True
    assert snapshots == 1

    # 3. Divergencia 22: CLI 2.1.300 estaria na faixa (2.1.259..2.2.0) de PROVIDER_PROFILES,
    # mas reprova na versao exata 2.1.332. Se a flag ou o hash mudar logo apos a fotografia
    # do pedido, o conector NUNCA cai no perfil de faixa do codigo: 0 chamadas ao modelo.
    fake_cli = FakeCli(
        tmp_path / "cli-range",
        version={"stdout": "2.1.300 (Claude Code)\n"},
        status={"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})},
        call={
            "stdout": json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "structured_output": GOOD_ANSWER,
                }
            )
        },
    )
    cli_connector = CliConnector(
        "claude", command_prefix=fake_cli.prefix(), work_parent=tmp_path / "work"
    )
    race_settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "race-data",
        models_dir=str(tmp_path / "race-models"),
        ai_experimental=True,
    )
    offset = 0.0
    race_rt = AiRuntime(
        race_settings,
        db,
        connectors={"claude": cli_connector},
        profiles=None,
        clock=lambda: time.monotonic() + offset,
    )

    def flip_flag_after_snapshot(s: Settings) -> object:
        first = resolve_profiles(s)
        s.ai_experimental = False
        return first

    monkeypatch.setattr(runtime_module, "resolve_profiles", flip_flag_after_snapshot, raising=False)
    with pytest.raises(ConnectorError) as exc_info:
        _generate(race_rt, epoch)
    assert exc_info.value.code is AIStatus.CLI_UNSUPPORTED
    assert [r for r in fake_cli.records() if r["kind"] == "call"] == []

    race_settings.ai_experimental = True
    offset += TEST_MIN_INTERVAL_SEC + 1
    test_out = race_rt.test("claude")
    assert test_out.status is AIStatus.CLI_UNSUPPORTED
    assert test_out.availability.value == "experimental"
    assert [r for r in fake_cli.records() if r["kind"] == "call"] == []

    # E com a versao exata 2.1.332: se a flag desligar apos a fotografia, a ata gerada
    # naquela chamada ainda sai marcada como provider_experimental=True; a seguinte e bloqueada.
    fake_cli.set(
        version={"stdout": "2.1.332 (Claude Code)\n"},
        status={"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})},
        call={
            "stdout": json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "structured_output": GOOD_ANSWER,
                }
            )
        },
    )
    race_settings.ai_experimental = True
    marked = _generate(race_rt, epoch)
    assert marked.provider is MinutesProvider.CLAUDE
    assert marked.provider_experimental is True
    assert len([r for r in fake_cli.records() if r["kind"] == "call"]) == 1

    # Na chamada seguinte, a flag ja esta False desde o inicio: TURNED_OFF, 0 chamadas novas.
    assert race_settings.ai_experimental is False
    with pytest.raises(ConnectorError) as off_info:
        _generate(race_rt, epoch)
    assert off_info.value.code is AIStatus.TURNED_OFF
    assert len([r for r in fake_cli.records() if r["kind"] == "call"]) == 1

    # Se o hash de ata.md mudar logo apos a fotografia do pedido, o conector reconfere o hash
    # depois do preflight e bloqueia com unavailable e 0 chamadas novas ao modelo.
    bad_ata = tmp_path / "ata-ruim.md"
    bad_ata.write_text("alterada\n", encoding="utf-8")
    race_settings.ai_experimental = True

    def corrupt_instruction_after_snapshot(s: Settings) -> object:
        first = resolve_profiles(s)
        monkeypatch.setattr(contracts_mod, "EXPERIMENTAL_INSTRUCTION_PATH", bad_ata)
        monkeypatch.setattr(runtime_module.minutes_ai, "INSTRUCTION_PATH", bad_ata)
        return first

    monkeypatch.setattr(
        runtime_module, "resolve_profiles", corrupt_instruction_after_snapshot, raising=False
    )
    with pytest.raises(ConnectorError) as hash_info:
        _generate(race_rt, epoch)
    assert hash_info.value.code is AIStatus.UNAVAILABLE
    assert len([r for r in fake_cli.records() if r["kind"] == "call"]) == 1


# --- D11 (fatia R1): limite remoto, origem do aceite e partida ---------------------------------


def test_remote_limiter_is_a_sliding_window_and_thread_safe() -> None:
    clock = Clock()
    limiter = runtime_module.RemoteActionLimiter(clock=clock)
    results: list[int] = []
    def call() -> None:
        results.append(limiter.acquire())

    threads = [threading.Thread(target=call) for _ in range(40)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    assert sorted(results) == [0] * 10 + [60] * 30
    clock.now += 59.5
    assert limiter.acquire() == 1
    clock.now += 0.5
    assert limiter.acquire() == 0


def test_runtime_limiter_uses_runtime_clock_and_records_origin(
    settings: Settings, db: Database
) -> None:
    clock = Clock()
    runtime = _runtime(settings, db, FakeConnector(), clock=clock)
    for _ in range(10):
        assert runtime.remote_limiter.acquire() == 0
    assert runtime.remote_limiter.acquire() == 60
    clock.now += 60
    assert runtime.remote_limiter.acquire() == 0

    runtime.turn_on("claude", AI_CONSENT_VERSION, consent_origin="paired")
    assert db.get_ai_settings().consent_origin == "paired"


def test_start_script_trusts_only_local_proxy() -> None:
    script = (REPO_ROOT / "scripts" / "start-local.ps1").read_text(encoding="utf-8")
    lines = [line for line in script.splitlines() if "uvicorn cras_atas.main:app" in line]
    assert len(lines) == 1
    assert "--forwarded-allow-ips '127.0.0.1,::1'" in lines[0]
    assert "--no-access-log" in lines[0]
    assert "--timeout-graceful-shutdown 5" in lines[0]
