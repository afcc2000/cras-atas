"""Processo isolado dos CLIs de IA (plano 4.4, fatia A1).

- O processo nasce suspenso e sem janela, entra num Windows Job Object com
  `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` e so entao a thread principal e retomada: nao ha
  instante em que um neto escape do Job.
- Prazo, cancelamento, vigia ou fim normal: `TerminateJobObject` encerra a arvore toda.
  Se o app morrer, o Windows fecha o handle do Job e encerra a arvore do mesmo jeito.
- Uma pasta temporaria por chamada, com `vazio\\` (diretorio de trabalho). Apagada em
  `finally`; a de um app que morreu e apagada na chamada seguinte.

So biblioteca padrao (`ctypes`) e nenhum import de `cras_atas`: o teste de morte do app
carrega este arquivo sozinho. Nenhuma mensagem daqui leva texto do processo.
"""

from __future__ import annotations

import contextlib
import ctypes
import functools
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

STDOUT_LIMIT = 1_048_576
STDERR_LIMIT = 65_536
WORKDIR_NAME = "vazio"
WORK_PARENT_NAME = "cras-atas-ai"

CREATE_SUSPENDED = 0x00000004
CREATE_NO_WINDOW = 0x08000000
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

_JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_TH32CS_SNAPTHREAD = 0x00000004
_THREAD_SUSPEND_RESUME = 0x0002
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_STILL_ACTIVE = 259
_ERROR_ACCESS_DENIED = 5
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
_RESUME_FAILED = 0xFFFFFFFF

_POLL_SECONDS = 0.05
_JOIN_SECONDS = 5.0

IsolatedFailure = str  # start_failed | timeout | cancelled | stdout_too_large | failed


class IsolatedProcessError(Exception):
    """So o motivo; nunca texto, argumento ou saida do processo."""

    def __init__(self, reason: IsolatedFailure) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class ProcessResult:
    returncode: int
    # Fora do repr: saida do CLI pode conter a ata; nao vai para log nem traceback.
    stdout: bytes = field(repr=False)  # ate STDOUT_LIMIT
    stderr: bytes = field(repr=False)  # so os primeiros STDERR_LIMIT; o resto e descartado


# --- Windows: Job Object e retomada da thread ---------------------------------------------


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimitInformation),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _BasicAccountingInformation(ctypes.Structure):
    _fields_ = [
        ("TotalUserTime", ctypes.c_longlong),
        ("TotalKernelTime", ctypes.c_longlong),
        ("ThisPeriodTotalUserTime", ctypes.c_longlong),
        ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
        ("TotalPageFaultCount", ctypes.c_uint32),
        ("TotalProcesses", ctypes.c_uint32),
        ("ActiveProcesses", ctypes.c_uint32),
        ("TotalTerminatedProcesses", ctypes.c_uint32),
    ]


class _ThreadEntry32(ctypes.Structure):
    _fields_ = [
        ("dwSize", ctypes.c_uint32),
        ("cntUsage", ctypes.c_uint32),
        ("th32ThreadID", ctypes.c_uint32),
        ("th32OwnerProcessID", ctypes.c_uint32),
        ("tpBasePri", ctypes.c_long),
        ("tpDeltaPri", ctypes.c_long),
        ("dwFlags", ctypes.c_uint32),
    ]


@functools.cache
def _kernel32() -> Any:
    """Instancia propria do kernel32, para nao mexer nos prototipos de outros modulos."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    handle, dword, boolean = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k.CreateJobObjectW.restype = handle
    k.SetInformationJobObject.argtypes = [handle, ctypes.c_int, ctypes.c_void_p, dword]
    k.SetInformationJobObject.restype = boolean
    k.AssignProcessToJobObject.argtypes = [handle, handle]
    k.AssignProcessToJobObject.restype = boolean
    k.QueryInformationJobObject.argtypes = [
        handle,
        ctypes.c_int,
        ctypes.c_void_p,
        dword,
        ctypes.POINTER(dword),
    ]
    k.QueryInformationJobObject.restype = boolean
    k.TerminateJobObject.argtypes = [handle, ctypes.c_uint]
    k.TerminateJobObject.restype = boolean
    k.CloseHandle.argtypes = [handle]
    k.CloseHandle.restype = boolean
    k.CreateToolhelp32Snapshot.argtypes = [dword, dword]
    k.CreateToolhelp32Snapshot.restype = handle
    k.Thread32First.argtypes = [handle, ctypes.POINTER(_ThreadEntry32)]
    k.Thread32First.restype = boolean
    k.Thread32Next.argtypes = [handle, ctypes.POINTER(_ThreadEntry32)]
    k.Thread32Next.restype = boolean
    k.OpenThread.argtypes = [dword, boolean, dword]
    k.OpenThread.restype = handle
    k.ResumeThread.argtypes = [handle]
    k.ResumeThread.restype = dword
    k.OpenProcess.argtypes = [dword, boolean, dword]
    k.OpenProcess.restype = handle
    k.GetExitCodeProcess.argtypes = [handle, ctypes.POINTER(dword)]
    k.GetExitCodeProcess.restype = boolean
    return k


class _Job:
    """Job Object que encerra todos os processos dele quando o ultimo handle fecha."""

    def __init__(self) -> None:
        k = _kernel32()
        handle = k.CreateJobObjectW(None, None)  # handle nao herdavel
        if not handle:
            raise OSError("CreateJobObjectW")
        info = _ExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(
            handle,
            _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
        ):
            k.CloseHandle(handle)
            raise OSError("SetInformationJobObject")
        self._handle: int | None = handle

    def assign(self, process_handle: int) -> None:
        if not self._handle or not _kernel32().AssignProcessToJobObject(
            self._handle, process_handle
        ):
            raise OSError("AssignProcessToJobObject")

    def terminate(self) -> None:
        if self._handle:
            _kernel32().TerminateJobObject(self._handle, 1)

    def active_processes(self) -> int | None:
        if not self._handle:
            return None
        info = _BasicAccountingInformation()
        if not _kernel32().QueryInformationJobObject(
            self._handle,
            _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
            ctypes.byref(info),
            ctypes.sizeof(info),
            None,
        ):
            return None
        return int(info.ActiveProcesses)

    def wait_empty(self, seconds: float) -> None:
        """Espera o Job ficar sem processos (`TerminateJobObject` e assincrono)."""
        end = time.monotonic() + seconds
        while (self.active_processes() or 0) > 0 and time.monotonic() < end:
            time.sleep(0.01)

    def close(self) -> None:
        handle, self._handle = self._handle, None
        if handle:
            _kernel32().CloseHandle(handle)


def _resume_suspended(pid: int) -> None:
    """Retoma a(s) thread(s) do processo criado com CREATE_SUSPENDED."""
    k = _kernel32()
    snapshot = k.CreateToolhelp32Snapshot(_TH32CS_SNAPTHREAD, 0)
    if not snapshot or snapshot == _INVALID_HANDLE_VALUE:
        raise OSError("CreateToolhelp32Snapshot")
    resumed = 0
    try:
        entry = _ThreadEntry32()
        entry.dwSize = ctypes.sizeof(_ThreadEntry32)
        more = k.Thread32First(snapshot, ctypes.byref(entry))
        while more:
            if entry.th32OwnerProcessID == pid:
                thread = k.OpenThread(_THREAD_SUSPEND_RESUME, False, entry.th32ThreadID)
                if thread:
                    try:
                        if k.ResumeThread(thread) != _RESUME_FAILED:
                            resumed += 1
                    finally:
                        k.CloseHandle(thread)
            more = k.Thread32Next(snapshot, ctypes.byref(entry))
    finally:
        k.CloseHandle(snapshot)
    if not resumed:
        raise OSError("ResumeThread")


def pid_is_alive(pid: int) -> bool:
    """Vivo ou sem permissao de consulta conta como vivo (lado seguro)."""
    if sys.platform != "win32":
        return False
    k = _kernel32()
    handle = k.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ctypes.get_last_error() == _ERROR_ACCESS_DENIED  # type: ignore[attr-defined]
    try:
        code = ctypes.c_uint32()
        if not k.GetExitCodeProcess(handle, ctypes.byref(code)):
            return True
        return code.value == _STILL_ACTIVE
    finally:
        k.CloseHandle(handle)


# --- Pasta da chamada ---------------------------------------------------------------------

_active_lock = threading.Lock()
_active_roots: set[Path] = set()
# Formato exato de `call_workdir`: <pid>-<uuid4 hex>. A varredura nao toca em mais nada.
_WORKDIR_PATTERN = re.compile(r"(\d+)-[0-9a-f]{32}", re.ASCII)


def default_work_parent() -> Path:
    return Path(tempfile.gettempdir()) / WORK_PARENT_NAME


def remove_tree(path: Path, *, attempts: int = 40, pause: float = 0.05) -> bool:
    """Apaga com novas tentativas: o Windows pode segurar a pasta logo apos o processo."""
    for attempt in range(max(1, attempts)):
        try:
            shutil.rmtree(path)
        except FileNotFoundError:
            return True
        except OSError:
            if attempt + 1 < attempts:
                time.sleep(pause)
            continue
        return True
    return not path.exists()


def sweep_stale_workdirs(parent: Path | None = None) -> int:
    """Apaga pastas de chamada cujo dono morreu (app encerrado a forca). Devolve quantas."""
    base = parent if parent is not None else default_work_parent()
    if not base.is_dir():
        return 0
    own_pid = os.getpid()
    removed = 0
    for entry in base.iterdir():
        match = _WORKDIR_PATTERN.fullmatch(entry.name)
        if match is None or not entry.is_dir():
            continue  # nao foi criada por este modulo
        pid = int(match.group(1))
        if pid == own_pid:
            with _active_lock:
                if entry in _active_roots:
                    continue
        elif pid_is_alive(pid):
            continue
        if remove_tree(entry, attempts=3):
            removed += 1
    return removed


@contextlib.contextmanager
def call_workdir(parent: Path | None = None) -> Iterator[Path]:
    """Pasta nova da chamada; `vazio\\` dentro dela e o diretorio de trabalho."""
    base = parent if parent is not None else default_work_parent()
    base.mkdir(parents=True, exist_ok=True)
    sweep_stale_workdirs(base)
    root = base / f"{os.getpid()}-{uuid.uuid4().hex}"
    # Registra antes de criar: uma varredura concorrente nunca ve a pasta sem registro.
    with _active_lock:
        _active_roots.add(root)
    try:
        root.mkdir()
    except BaseException:
        with _active_lock:
            _active_roots.discard(root)
        raise
    try:
        (root / WORKDIR_NAME).mkdir()
        yield root
    finally:
        remove_tree(root)
        with _active_lock:
            _active_roots.discard(root)


# --- Execucao -----------------------------------------------------------------------------


def run_isolated(
    argv: Sequence[str],
    *,
    stdin_data: bytes,
    cwd: Path,
    env: Mapping[str, str],
    deadline: float,
    cancelled: Callable[[], bool],
    on_stdout_line: Callable[[bytes], None] | None = None,
    stdout_limit: int = STDOUT_LIMIT,
    stderr_limit: int = STDERR_LIMIT,
) -> ProcessResult:
    """Executa `argv` dentro de um Job Object e devolve codigo, stdout e o inicio do stderr.

    `on_stdout_line` (vigia) recebe cada linha; se levantar, a arvore e encerrada e a mesma
    excecao sobe aqui. Prazo: `timeout`; `cancelled()`: `cancelled`; stdout acima do limite:
    `stdout_too_large`; nao iniciou: `start_failed`. Cancelamento e prazo tem prioridade sobre a
    excecao do vigia. Em todos os casos, o retorno so acontece depois de o Job encerrar a arvore
    e de esperar (ate 5 s) que ela esvazie: 0 processos logo apos o retorno.
    """
    if sys.platform != "win32":
        raise IsolatedProcessError("start_failed")
    if time.monotonic() >= deadline:
        raise IsolatedProcessError("timeout")
    try:
        job = _Job()
    except OSError:
        job = None
    if job is None:
        raise IsolatedProcessError("start_failed")

    proc: subprocess.Popen[bytes] | None = None
    threads: list[threading.Thread] = []
    stop = threading.Event()
    failures: list[BaseException] = []
    out = bytearray()
    err = bytearray()
    reason: IsolatedFailure | None = None
    try:
        proc = _start_suspended(argv, cwd=cwd, env=env, job=job)
        if proc is None:
            reason = "start_failed"
        else:
            threads = _start_pipes(
                proc,
                stdin_data=stdin_data,
                out=out,
                err=err,
                stop=stop,
                failures=failures,
                on_stdout_line=on_stdout_line,
                stdout_limit=stdout_limit,
                stderr_limit=stderr_limit,
            )
            while True:
                if stop.is_set() or proc.poll() is not None:
                    break
                if cancelled():
                    reason = "cancelled"
                    break
                if time.monotonic() >= deadline:
                    reason = "timeout"
                    break
                stop.wait(_POLL_SECONDS)
    finally:
        job.terminate()  # filho e netos, inclusive os que seguram o pipe
        job.wait_empty(_JOIN_SECONDS)
        for thread in threads:
            thread.join(_JOIN_SECONDS)
        if proc is not None:
            with contextlib.suppress(subprocess.TimeoutExpired):
                proc.wait(_JOIN_SECONDS)
        job.close()
        if proc is not None:
            pipes = (proc.stdin, proc.stdout, proc.stderr)
            for index, pipe in enumerate(pipes):
                if index < len(threads) and threads[index].is_alive():
                    continue  # fechar com a thread presa no read trava; ela e daemon
                if pipe is not None:
                    with contextlib.suppress(OSError, ValueError):
                        pipe.close()

    # Cancelamento e prazo vencem: o encerramento pode cortar uma linha e o vigia reclamar dela.
    if reason is not None:
        raise IsolatedProcessError(reason)
    if failures:
        raise failures[0] from None
    assert proc is not None  # noqa: S101 - reason cobre o caso sem processo
    return ProcessResult(proc.returncode, bytes(out), bytes(err))


def _start_suspended(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], job: _Job
) -> subprocess.Popen[bytes] | None:
    try:
        proc = subprocess.Popen(  # noqa: S603 - lista de argumentos, shell=False
            list(argv),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(cwd),
            env=dict(env),
            shell=False,
            creationflags=CREATE_SUSPENDED | CREATE_NO_WINDOW,
        )
    except (OSError, ValueError):
        return None
    try:
        job.assign(int(proc._handle))  # type: ignore[attr-defined]
        _resume_suspended(proc.pid)
    except OSError:
        proc.kill()  # ainda suspenso: nada rodou
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(_JOIN_SECONDS)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            if pipe is not None:
                with contextlib.suppress(OSError, ValueError):
                    pipe.close()
        return None
    return proc


def _start_pipes(
    proc: subprocess.Popen[bytes],
    *,
    stdin_data: bytes,
    out: bytearray,
    err: bytearray,
    stop: threading.Event,
    failures: list[BaseException],
    on_stdout_line: Callable[[bytes], None] | None,
    stdout_limit: int,
    stderr_limit: int,
) -> list[threading.Thread]:
    stdin, stdout, stderr = proc.stdin, proc.stdout, proc.stderr
    assert stdin is not None and stdout is not None and stderr is not None  # noqa: S101

    def write_stdin() -> None:
        with contextlib.suppress(OSError, ValueError):
            stdin.write(stdin_data)
        with contextlib.suppress(OSError, ValueError):
            stdin.close()

    def pump_stdout() -> None:
        while True:
            line = stdout.readline(stdout_limit + 1 - len(out))
            if not line:
                return
            out.extend(line)
            if len(out) > stdout_limit:
                failures.append(IsolatedProcessError("stdout_too_large"))
                stop.set()
                return
            if on_stdout_line is not None:
                on_stdout_line(line)

    def read_stdout() -> None:
        try:
            pump_stdout()
        except (OSError, ValueError):
            return  # pipe fechado ao encerrar o Job
        except Exception as exc:  # a vigia decidiu encerrar
            failures.append(exc)
            stop.set()

    def read_stderr() -> None:
        with contextlib.suppress(OSError, ValueError):
            while True:
                chunk = stderr.read1(65_536)
                if not chunk:
                    break
                room = stderr_limit - len(err)
                if room > 0:
                    err.extend(chunk[:room])

    threads = [
        threading.Thread(target=write_stdin, name="ai-stdin", daemon=True),
        threading.Thread(target=read_stdout, name="ai-stdout", daemon=True),
        threading.Thread(target=read_stderr, name="ai-stderr", daemon=True),
    ]
    for thread in threads:
        thread.start()
    return threads


# --- Sessao de linhas (login pelo `app-server`, plano 8.4) --------------------------------


class IsolatedSession:
    """Conversa linha a linha com um processo dentro de um Job Object. Sempre `close()`."""

    def __init__(
        self,
        proc: subprocess.Popen[bytes],
        job: _Job,
        *,
        stdout_limit: int,
        stderr_limit: int,
    ) -> None:
        self._proc = proc
        self._job = job
        self._lines: queue.Queue[bytes] = queue.Queue()
        self._lock = threading.Lock()
        self._closed = False
        self._threads = [
            threading.Thread(
                target=self._read_stdout, args=(stdout_limit,), name="ai-stdout", daemon=True
            ),
            threading.Thread(
                target=self._drain_stderr, args=(stderr_limit,), name="ai-stderr", daemon=True
            ),
        ]
        for thread in self._threads:
            thread.start()

    def __repr__(self) -> str:
        return "IsolatedSession()"

    def send_line(self, data: bytes) -> None:
        stdin = self._proc.stdin
        assert stdin is not None  # noqa: S101
        try:
            if self._closed:
                raise ValueError
            stdin.write(data + b"\n")
            stdin.flush()
        except (OSError, ValueError):
            raise IsolatedProcessError("failed") from None

    def read_line(self, timeout: float) -> bytes | None:
        """A proxima linha; `None` se o prazo passou; `b""` no fim da saida."""
        try:
            line = self._lines.get(timeout=timeout)
        except queue.Empty:
            return None
        if not line:
            self._lines.put(b"")  # o fim continua sendo o fim
        return line

    def wait(self, timeout: float) -> int | None:
        """Codigo de saida do processo; `None` se ele nao terminou no prazo."""
        try:
            return self._proc.wait(timeout)
        except subprocess.TimeoutExpired:
            return None

    def close(self) -> None:
        """Encerra a arvore toda. Pode repetir."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._job.terminate()
            self._job.wait_empty(_JOIN_SECONDS)
            for thread in self._threads:
                thread.join(_JOIN_SECONDS)
            with contextlib.suppress(subprocess.TimeoutExpired):
                self._proc.wait(_JOIN_SECONDS)
            self._job.close()
            # stdout e stderr com a thread presa no read nao sao fechados: travaria.
            pipes = [self._proc.stdin]
            readers = zip(self._threads, (self._proc.stdout, self._proc.stderr), strict=True)
            pipes.extend(pipe for thread, pipe in readers if not thread.is_alive())
            for pipe in pipes:
                if pipe is not None:
                    with contextlib.suppress(OSError, ValueError):
                        pipe.close()

    def _read_stdout(self, limit: int) -> None:
        stdout = self._proc.stdout
        assert stdout is not None  # noqa: S101
        total = 0
        with contextlib.suppress(OSError, ValueError):
            while True:
                line = stdout.readline(limit + 1 - total)
                total += len(line)
                if not line or total > limit:  # fim ou limite somado: para de ler
                    break
                self._lines.put(line)
        self._lines.put(b"")

    def _drain_stderr(self, limit: int) -> None:
        stderr = self._proc.stderr
        assert stderr is not None  # noqa: S101
        with contextlib.suppress(OSError, ValueError):
            while stderr.read1(min(limit, 65_536)):
                pass  # descartado


def open_isolated_session(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    stdout_limit: int = STDOUT_LIMIT,
    stderr_limit: int = STDERR_LIMIT,
) -> IsolatedSession:
    """Como `run_isolated`, mas devolve o processo aberto para conversa. Sempre `close()`."""
    job = None
    if sys.platform == "win32":
        with contextlib.suppress(OSError):
            job = _Job()
    if job is None:
        raise IsolatedProcessError("start_failed")
    proc = _start_suspended(argv, cwd=cwd, env=env, job=job)
    if proc is None:
        job.close()
        raise IsolatedProcessError("start_failed")
    return IsolatedSession(proc, job, stdout_limit=stdout_limit, stderr_limit=stderr_limit)
