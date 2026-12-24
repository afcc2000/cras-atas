"""Estado do PC antes de cada execução (spec D6). Só lê; não muda configuração do Windows.

`keep_awake` pede ao Windows para não suspender só enquanto o bloco roda.
"""

import ctypes
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from ctypes import wintypes
from dataclasses import dataclass
from typing import Protocol

MIN_CPU_IDLE = 85.0  # %
IDLE_WINDOW_S = 10
ATTEMPTS = 3
RETRY_WAIT_S = 30

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


class Pc(Protocol):
    def ac_power(self) -> bool: ...

    def power_plan(self) -> str: ...

    def system_times(self) -> tuple[int, int, int]:
        """Tempos acumulados: ocioso, núcleo (inclui o ocioso) e usuário."""


@dataclass(frozen=True)
class PcState:
    ac_power: bool
    power_plan: str  # GUID do plano de energia
    cpu_idle_before: float | None  # % na janela de 10 s; None quando a etapa não espera


class PcNotReadyError(RuntimeError):
    """O PC não está em condição de medir (saída 4 na CLI)."""

    def __init__(self, message: str, readings: list[float]) -> None:
        super().__init__(message)
        self.readings = readings


class _PowerStatus(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def _function(library: str, name: str, result: type, *arguments: type) -> Callable:
    function = getattr(ctypes.WinDLL(library, use_last_error=True), name)
    function.restype = result
    function.argtypes = arguments
    return function


class WindowsPc:
    """As três leituras, direto da API do Windows."""

    def ac_power(self) -> bool:
        read = _function(
            "kernel32", "GetSystemPowerStatus", wintypes.BOOL, ctypes.POINTER(_PowerStatus)
        )
        status = _PowerStatus()
        if not read(ctypes.byref(status)):
            raise ctypes.WinError(ctypes.get_last_error())
        return status.ACLineStatus == 1  # 255 (desconhecido) conta como fora da tomada

    def power_plan(self) -> str:
        read = _function(
            "powrprof",
            "PowerGetActiveScheme",
            wintypes.DWORD,
            wintypes.HKEY,
            ctypes.POINTER(ctypes.c_void_p),
        )
        free = _function("kernel32", "LocalFree", ctypes.c_void_p, ctypes.c_void_p)
        pointer = ctypes.c_void_p()
        if error := read(None, ctypes.byref(pointer)):
            raise ctypes.WinError(error)
        try:
            return str(uuid.UUID(bytes_le=ctypes.string_at(pointer, 16)))
        finally:
            free(pointer)

    def system_times(self) -> tuple[int, int, int]:
        pointer = ctypes.POINTER(wintypes.FILETIME)
        read = _function("kernel32", "GetSystemTimes", wintypes.BOOL, pointer, pointer, pointer)
        times = [wintypes.FILETIME() for _ in range(3)]
        if not read(*(ctypes.byref(item) for item in times)):
            raise ctypes.WinError(ctypes.get_last_error())
        idle, kernel, user = ((item.dwHighDateTime << 32) | item.dwLowDateTime for item in times)
        return idle, kernel, user


def _cpu_idle(pc: Pc, sleep: Callable[[float], None]) -> float:
    idle, kernel, user = pc.system_times()
    sleep(IDLE_WINDOW_S)
    idle_after, kernel_after, user_after = pc.system_times()
    total = (kernel_after - kernel) + (user_after - user)
    return 100 * (idle_after - idle) / total


def check(
    pc: Pc | None = None,
    *,
    require_idle: bool = True,
    sleep: Callable[[float], None] = time.sleep,
) -> PcState:
    """Confere o PC antes de uma execução ou levanta `PcNotReadyError`.

    Com `require_idle`, a CPU precisa ficar 85% ou mais ociosa na média de 10 s, em até 3
    tentativas. A E4 não mede tempo e usa `require_idle=False`.
    """
    pc = pc or WindowsPc()
    readings: list[float] = []
    for attempt in range(1, ATTEMPTS + 1):
        idle = _cpu_idle(pc, sleep) if require_idle else None
        if idle is not None:
            readings.append(idle)
        if not pc.ac_power():  # lido depois da espera: vale o estado na hora de rodar
            raise PcNotReadyError("PC fora da tomada", readings)
        if idle is None or idle >= MIN_CPU_IDLE:
            return PcState(True, pc.power_plan(), idle)
        if attempt < ATTEMPTS:
            sleep(RETRY_WAIT_S)
    *earlier, last = [f"{reading:.1f}%" for reading in readings]
    raise PcNotReadyError(
        f"CPU ocupada em {ATTEMPTS} tentativas: {', '.join(earlier)} e {last} ociosa "
        f"(mínimo {MIN_CPU_IDLE:.0f}%)",
        readings,
    )


def _set_execution_state(flags: int) -> int:
    return _function("kernel32", "SetThreadExecutionState", wintypes.DWORD, wintypes.DWORD)(flags)


@contextmanager
def keep_awake(set_state: Callable[[int], int] = _set_execution_state) -> Iterator[None]:
    """Impede a suspensão enquanto o bloco roda e desfaz o pedido, mesmo com erro.

    O pedido vale para a thread que chamou e some se o processo morrer.
    """
    if not set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
        raise OSError("o Windows recusou o pedido para não suspender")
    try:
        yield
    finally:
        set_state(ES_CONTINUOUS)
