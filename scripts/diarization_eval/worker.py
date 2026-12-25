"""Um processo por execução (plano 4.3 e 4.7). O runner chama:

`python -m scripts.diarization_eval.worker <pedido.json> <resposta.json> <pid do runner>`

A resposta é gravada inteira (`.tmp` e `os.replace`) mesmo quando o motor falha; sem
resposta, o runner trata como `crash`. O topo do módulo usa só a biblioteca padrão, para um
bloqueio do Windows em `numpy` ou no motor virar resposta.
"""

from __future__ import annotations

import ctypes
import importlib
import json
import os
import re
import sys
import threading
import time
import wave
from ctypes import wintypes
from importlib import metadata
from pathlib import Path
from typing import Any

from scripts.diarization_eval import privacy

WINDOWS_BLOCK_WINERRORS = (1260, 4551, 4556, 4557, 4558, 4559)
DEFAULT_FACTORY = "scripts.diarization_eval.engines:build_engine"
NETWORK_EVENTS = ("socket.connect", "socket.getaddrinfo")
PACKAGES = ("numpy", "onnxruntime", "sherpa-onnx")
_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|/(?:home|Users)/)[^\r\n'\"]*")


def is_windows_block(error: BaseException) -> bool:
    """`OSError` com um dos códigos de bloqueio, ou `ImportError` com o texto de um deles."""
    if isinstance(error, OSError) and getattr(error, "winerror", None) in WINDOWS_BLOCK_WINERRORS:
        return True
    if isinstance(error, ImportError) and sys.platform == "win32":
        return any(
            ctypes.FormatError(code).strip() in str(error) for code in WINDOWS_BLOCK_WINERRORS
        )
    return False


def failure_kind(error: BaseException) -> str:
    if is_windows_block(error):
        return "windows_block"
    text = str(error).lower()
    if isinstance(error, MemoryError) or "bad_alloc" in text or "failed to allocate" in text:
        return "out_of_memory"
    return "error"


def publishable_reason(error: BaseException) -> str:
    """Motivo sem caminho, usuário nem nome do PC: o `reason` é publicado."""
    name = type(error).__name__
    text = _PATH.sub("<caminho>", " ".join(str(error).split()))[:300]
    reason = f"{name}: {text}" if text else name
    if privacy.find_problems(reason):
        return f"{name}: detalhe omitido por privacidade"
    return reason


class _MemoryCounters(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in (
            "PeakWorkingSetSize",
            "WorkingSetSize",
            "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage",
            "QuotaPeakNonPagedPoolUsage",
            "QuotaNonPagedPoolUsage",
            "PagefileUsage",
            "PeakPagefileUsage",
        )
    ]


def memory_counters() -> _MemoryCounters | None:
    """`GetProcessMemoryInfo` do próprio processo; None fora do Windows."""
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    read = kernel32.K32GetProcessMemoryInfo
    read.argtypes = (wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD)
    read.restype = wintypes.BOOL
    counters = _MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    if not read(kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters


def read_wav(path: Path) -> Any:
    """WAV PCM 16 bits, 16 kHz mono, em `float32` de -1 a 1."""
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        layout = (wav.getframerate(), wav.getnchannels(), wav.getsampwidth())
        if layout != (16_000, 1, 2):
            raise ValueError("o WAV precisa ser PCM 16 bits, 16 kHz mono")
        data = wav.readframes(wav.getnframes())
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0


def _versions() -> dict[str, str]:
    found = {"python": ".".join(map(str, sys.version_info[:3]))}
    for name in PACKAGES:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def _factory(name: str):
    module, function = name.split(":")
    return getattr(importlib.import_module(module), function)


def execute(job: dict[str, Any]) -> dict[str, Any]:
    """Roda o pedido e devolve a resposta; erro do motor vira resposta `falhou`."""
    attempts = [0]

    def count(event: str, _arguments: tuple) -> None:
        if event in NETWORK_EVENTS:
            attempts[0] += 1

    sys.addaudithook(count)
    memory = dict.fromkeys(("base_audio", "after_model", "peak_working_set", "peak_pagefile"))
    answer: dict[str, Any] = {
        "status": "ok",
        "reason": "",
        "failure_kind": None,
        "turns": [],
        "t_load_s": None,
        "t_proc_s": None,
        "provider": "cpu",
    }
    try:
        from scripts.diarization_eval import engines

        samples = read_wav(Path(job["wav"]))
        if counters := memory_counters():
            memory["base_audio"] = counters.WorkingSetSize
        engine = _factory(job.get("factory") or DEFAULT_FACTORY)(job)
        engine.prepare()
        start = time.perf_counter()
        engine.load()
        answer["t_load_s"] = time.perf_counter() - start
        if counters := memory_counters():
            memory["after_model"] = counters.WorkingSetSize
        start = time.perf_counter()
        turns = engine.diarize(samples)
        answer["t_proc_s"] = time.perf_counter() - start
        answer["turns"] = [[float(a), float(b), str(who)] for a, b, who in turns]
        answer["provider"] = engines.provider_name(engine.providers())
    except Exception as error:
        answer.update(
            status="falhou",
            reason=publishable_reason(error),
            failure_kind=failure_kind(error),
            turns=[],
        )
    if counters := memory_counters():
        memory["peak_working_set"] = counters.PeakWorkingSetSize
        memory["peak_pagefile"] = counters.PeakPagefileUsage
    answer["memory"] = memory
    answer["network_attempts"] = attempts[0]
    answer["windows_build"] = sys.getwindowsversion().build if sys.platform == "win32" else 0
    answer["versions"] = _versions()
    return answer


def _exit_with_runner(runner_pid: int) -> None:
    """Se o runner morrer, o worker se encerra (5.3)."""
    if sys.platform != "win32":
        return
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    synchronize, infinite = 0x00100000, 0xFFFFFFFF
    handle = kernel32.OpenProcess(synchronize, False, runner_pid)
    if not handle:
        os._exit(1)

    def wait() -> None:
        kernel32.WaitForSingleObject(handle, infinite)
        os._exit(1)

    threading.Thread(target=wait, daemon=True).start()


def write_atomic(path: Path, text: str) -> None:
    part = path.with_name(path.name + ".tmp")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


def main(arguments: list[str]) -> int:
    job_path, answer_path, runner_pid = Path(arguments[0]), Path(arguments[1]), int(arguments[2])
    # No Windows o python.exe do venv pode ser só um lançador: o runner precisa deste PID.
    write_atomic(answer_path.with_suffix(".pid"), str(os.getpid()))
    _exit_with_runner(runner_pid)
    job = json.loads(job_path.read_text(encoding="utf-8"))
    write_atomic(answer_path, json.dumps(execute(job)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
