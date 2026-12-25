"""Estado do PC (spec D6): tomada, plano de energia, CPU ociosa e suspensão."""

import uuid

import pytest
from scripts.diarization_eval import pc_state

PLAN = "00000000-1111-2222-3333-444444444444"


class FakePc:
    """Leituras e relógio falsos. Cada par de `system_times` cobre uma janela de CPU."""

    def __init__(self, idle: list[float], ac: list[bool] | None = None) -> None:
        self.idle = list(idle)
        self.ac = list(ac or [True])
        self.sleeps: list[float] = []
        self.reading = False
        self.times = (1_000, 5_000, 2_000)  # ociosa, núcleo (inclui a ociosa), usuário

    def ac_power(self) -> bool:
        return self.ac.pop(0) if len(self.ac) > 1 else self.ac[0]

    def power_plan(self) -> str:
        return PLAN

    def system_times(self) -> tuple[int, int, int]:
        self.reading = not self.reading
        return self.times

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        if self.reading:
            percent = self.idle.pop(0)
            idle, kernel, user = self.times
            busy = 1000 - percent * 10
            self.times = (idle + percent * 10, kernel + percent * 10 + busy / 2, user + busy / 2)


def check(pc: FakePc, **options):
    return pc_state.check(pc, sleep=pc.sleep, **options)


def test_power_and_idle_rules() -> None:
    pc = FakePc([90])
    state = check(pc)
    assert (state.ac_power, state.power_plan) == (True, PLAN)
    assert state.cpu_idle_before == pytest.approx(90)
    assert pc.sleeps == [10]


def test_the_idle_limit_is_inclusive() -> None:
    assert check(FakePc([85])).cpu_idle_before == pytest.approx(85)
    with pytest.raises(pc_state.PcNotReadyError):
        check(FakePc([84.9, 84.9, 84.9]))


def test_waits_between_attempts_and_accepts_the_third() -> None:
    pc = FakePc([10, 50, 95])
    assert check(pc).cpu_idle_before == pytest.approx(95)
    assert pc.sleeps == [10, 30, 10, 30, 10]


def test_stops_after_three_busy_attempts() -> None:
    pc = FakePc([50, 60, 70, 99])
    three = r"50\.0%, 60\.0% e 70\.0%"
    with pytest.raises(pc_state.PcNotReadyError, match=three) as error:
        check(pc)
    assert error.value.readings == pytest.approx((50, 60, 70))
    assert pc.sleeps == [10, 30, 10, 30, 10]  # sem espera depois da última
    assert pc.idle == [99]


def test_battery_stops_without_retrying() -> None:
    pc = FakePc([90], ac=[False])
    with pytest.raises(pc_state.PcNotReadyError, match="tomada"):
        check(pc)
    assert pc.sleeps == [10]


@pytest.mark.parametrize("line_status", [0, 255], ids=["na bateria", "desconhecido"])
def test_unknown_power_counts_as_unplugged(
    monkeypatch: pytest.MonkeyPatch, line_status: int
) -> None:
    """A resposta do Windows é falsa: 255 é o valor de "estado desconhecido"."""

    def read(status) -> int:
        status._obj.ACLineStatus = line_status
        return 1

    monkeypatch.setattr(pc_state, "_function", lambda *signature: read)
    pc = FakePc([90, 90])
    pc.ac_power = pc_state.WindowsPc().ac_power
    with pytest.raises(pc_state.PcNotReadyError, match="tomada"):
        check(pc)
    assert pc.sleeps == [10]  # parou na primeira leitura, sem nova tentativa


def test_unplugged_while_waiting_stops() -> None:
    pc = FakePc([50, 90], ac=[True, False])
    with pytest.raises(pc_state.PcNotReadyError, match="tomada"):
        check(pc)
    assert pc.sleeps == [10, 30, 10]


def test_stage_that_does_not_time_runs_skips_the_idle_wait() -> None:
    pc = FakePc([])
    state = check(pc, require_idle=False)
    assert (state.ac_power, state.cpu_idle_before, pc.sleeps) == (True, None, [])
    with pytest.raises(pc_state.PcNotReadyError, match="tomada"):
        check(FakePc([], ac=[False]), require_idle=False)


class Calls(list):
    def __init__(self, answer: int = 0x80000000) -> None:
        super().__init__()
        self.answer = answer

    def __call__(self, flags: int) -> int:
        self.append(flags)
        return self.answer


ASK = 0x80000000 | 0x00000001  # contínuo + sistema em uso
RELEASE = 0x80000000


def test_keeps_the_pc_awake_only_while_running() -> None:
    calls = Calls()
    with pc_state.keep_awake(calls):
        assert calls == [ASK]
    assert calls == [ASK, RELEASE]


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_releases_the_request_on_error(error: type[BaseException]) -> None:
    calls = Calls()
    with pytest.raises(error), pc_state.keep_awake(calls):
        raise error
    assert calls == [ASK, RELEASE]


def test_refused_request_does_not_run_the_stage() -> None:
    calls = Calls(answer=0)
    ran = []
    with pytest.raises(OSError, match="suspender"), pc_state.keep_awake(calls):
        ran.append(True)
    assert (ran, calls) == ([], [ASK])


def test_windows_readings_have_the_expected_shape() -> None:
    """Só leitura no PC: confere as chamadas ao Windows, sem julgar os valores."""
    pc = pc_state.WindowsPc()
    assert isinstance(pc.ac_power(), bool)
    assert str(uuid.UUID(pc.power_plan())) == pc.power_plan()
    idle, kernel, user = pc.system_times()
    assert 0 < idle <= kernel and user > 0
    with pc_state.keep_awake():
        pass
