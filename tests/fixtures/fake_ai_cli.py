"""CLI falso de IA para os testes da A1 (D3). Nunca chama rede nem o CLI real.

Uso (so via `command_prefix` dos testes, com `sys._base_executable`):

    python -I fake_ai_cli.py <cenario.json> -- <argumentos que o conector passaria>

Registra argumentos, ambiente, diretorio e `stdin` de cada execucao (uma linha JSON em
`record`). Falha com codigo 97 se receber `login` ou `logout` (o unico `login` aceito e o
`login status` do Codex, que so le o estado, e o `auth login --claudeai` exato do login do
Claude). Pode criar um neto e travar.

Cenario (JSON), uma entrada por tipo de execucao (`version`, `status`, `call`, `app_server`):

    {"record": "...", "version": {"stdout": "2.1.300 (Claude Code)"},
     "status": {"stdout": "...", "stderr": "...", "exit": 0},
     "call": {"lines": ["..."], "stdout": "...", "stderr": "...", "stderr_repeat": 0,
              "stdout_repeat": 0, "exit": 0, "pid_file": "...", "ready_file": "...",
              "hang": false},
     "claude_login": {"url": "...", "exit": 0, "then_status": {...}, "delay": 0,
                      "hang_after_code": false, "pid_file": "..."}}
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

FORBIDDEN_EXIT = 97


def _kind(args: list[str]) -> str:
    if args == ["--version"]:
        return "version"
    if args in (["auth", "status"], ["login", "status"]):
        return "status"
    if args[:1] == ["app-server"]:
        return "app_server"
    if args == ["auth", "login", "--claudeai"]:
        return "claude_login"
    if "login" in args or "logout" in args:
        return "forbidden"
    return "call"


def _schema_file(args: list[str]) -> str | None:
    if "--output-schema" in args:
        index = args.index("--output-schema") + 1
        if index < len(args):
            return args[index]
    return None


def _record(path: str, kind: str, args: list[str], stdin_text: str) -> None:
    cwd = os.getcwd()
    schema = _schema_file(args)
    entry = {
        "kind": kind,
        "argv": args,
        "env": dict(os.environ),
        "cwd": cwd,
        "cwd_entries": sorted(os.listdir(cwd)),
        "parent_entries": sorted(os.listdir(os.path.dirname(cwd))),
        "schema": Path(schema).read_text(encoding="utf-8") if schema else None,
        "stdin": stdin_text,
        "pid": os.getpid(),
    }
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def _spawn_grandchild(pid_file: str) -> None:
    grandchild = subprocess.Popen(  # noqa: S603 - teste: o proprio interpretador
        [sys.executable, "-I", os.path.abspath(__file__), "--grandchild"],
        stdin=subprocess.DEVNULL,
        stdout=sys.stdout.buffer,  # o neto segura o pipe, como um CLI real faria
        stderr=sys.stderr.buffer,
    )
    # Pid + hora de criacao identificam o processo: pid reaproveitado nao confunde o teste.
    created = {"child": _creation_time(None), "grandchild": _creation_time(int(grandchild._handle))}
    tmp = pid_file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"child": os.getpid(), "grandchild": grandchild.pid, "created": created}, handle)
    os.replace(tmp, pid_file)


def _hang() -> None:
    while True:
        time.sleep(0.2)


def _serve_app_server(record: str, spec: dict[str, object]) -> int:
    """`codex app-server` falso: JSON por linha; registra cada metodo recebido."""
    lock = threading.Lock()

    def send(message: dict[str, object]) -> None:
        with lock:
            sys.stdout.buffer.write(json.dumps(message).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()

    def complete(success: bool) -> None:
        time.sleep(float(spec.get("delay", 0)))  # type: ignore[arg-type]
        while spec.get("gate") and not Path(str(spec["gate"])).exists():
            time.sleep(0.02)  # o teste decide a hora em que o login conclui
        params = {"loginId": "login-do-codex", "success": success}
        params["error"] = None if success else spec.get("error")
        send({"method": "account/login/completed", "params": params})

    for raw in sys.stdin.buffer:
        message = json.loads(raw)
        method, rid = message.get("method"), message.get("id")
        with open(record, "a", encoding="utf-8") as handle:
            handle.write(json.dumps({"kind": "method", "method": method, "line": message}) + "\n")
        if method == "initialize":
            send({"id": rid, "result": {}})
        elif method == "account/login/start":
            # Pedido do servidor e notificacao alheia: o app ignora sem responder.
            send({"id": 99, "method": "item/tool/call", "params": {}})
            send({"method": "account/login/completed", "params": {"loginId": "x", "success": True}})
            if spec.get("error") and spec.get("completed") is None:
                send({"id": rid, "error": {"message": spec["error"]}})
                continue
            if spec.get("silent"):
                continue
            result = {"type": "chatgptDeviceCode", "loginId": "login-do-codex"}
            result["verificationUrl"] = spec.get("url")
            result["userCode"] = spec.get("code")
            send({"id": rid, "result": result})
            if spec.get("completed") is not None:
                threading.Thread(
                    target=complete, args=(bool(spec["completed"]),), daemon=True
                ).start()
        elif method == "account/login/cancel":
            send({"id": rid, "result": {"status": "canceled"}})
    return 0


def _serve_claude_login(scenario_path: str, record: str, spec: dict[str, object]) -> int:
    """`claude auth login --claudeai` falso: escreve o link, le uma linha e termina."""
    out = sys.stdout.buffer
    if spec.get("url") is None:
        _hang()  # nunca mostra o link
    out.write("Opening browser to sign in\u2026\n".encode())
    out.write(b"If the browser didn't open, visit:\n")
    out.write(str(spec["url"]).encode("utf-8") + b"\n")
    out.write(b"Paste code here if prompted > ")
    out.flush()
    line = sys.stdin.buffer.readline()
    if not line:
        return 1
    with open(record, "a", encoding="utf-8") as handle:
        handle.write(json.dumps({"kind": "code", "line": line.decode("utf-8")}) + "\n")
    time.sleep(float(spec.get("delay", 0)))  # type: ignore[arg-type]
    if spec.get("hang_after_code"):
        _hang()
    code = int(spec.get("exit", 0))  # type: ignore[call-overload]
    if code == 0 and spec.get("then_status") is not None:
        path = Path(scenario_path)
        scenario = json.loads(path.read_text(encoding="utf-8"))
        scenario["status"] = spec["then_status"]
        path.write_text(json.dumps(scenario), encoding="utf-8")
    return code


def main(argv: list[str]) -> int:
    if argv[:1] == ["--grandchild"]:
        _hang()
    scenario_path, separator, *args = argv
    if separator != "--":
        return 2
    scenario = json.loads(Path(scenario_path).read_text(encoding="utf-8"))
    kind = _kind(args)
    if kind == "app_server":
        _record(scenario["record"], kind, args, "")
        spec = scenario.get(kind) or {}
        if spec.get("pid_file"):
            _spawn_grandchild(spec["pid_file"])
        return _serve_app_server(scenario["record"], spec)
    if kind == "claude_login":  # antes de ler a entrada inteira: o codigo chega depois
        _record(scenario["record"], kind, args, "")
        spec = scenario.get(kind) or {}
        if spec.get("pid_file"):
            _spawn_grandchild(spec["pid_file"])
        return _serve_claude_login(scenario_path, scenario["record"], spec)
    stdin_text = sys.stdin.buffer.read().decode("utf-8")
    _record(scenario["record"], kind, args, stdin_text)
    if kind == "forbidden":
        sys.stderr.write("fake: login/logout recebido\n")
        return FORBIDDEN_EXIT

    spec = scenario.get(kind) or {}
    out, err = sys.stdout.buffer, sys.stderr.buffer
    if spec.get("pid_file"):
        _spawn_grandchild(spec["pid_file"])
    for line in spec.get("lines", []):
        out.write(line.encode("utf-8") + b"\n")
        out.flush()
        time.sleep(spec.get("line_delay", 0))
    out.write(spec.get("stdout", "").encode("utf-8"))
    if spec.get("stdout_repeat"):
        out.write(b"x" * int(spec["stdout_repeat"]))
    out.flush()
    err.write(spec.get("stderr", "").encode("utf-8"))
    if spec.get("stderr_repeat"):
        err.write(b"y" * int(spec["stderr_repeat"]))
    err.flush()
    if spec.get("ready_file"):  # avisa o teste: toda a saida do cenario ja foi escrita
        Path(spec["ready_file"]).write_text("ok", encoding="utf-8")
    if spec.get("hang"):
        _hang()
    return int(spec.get("exit", 0))


# --- Lado do teste (importado por tests/unit/test_ai_*.py) --------------------------------

FAKE_PATH = Path(__file__).resolve()
_SYNCHRONIZE = 0x00100000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_PROCESS_TERMINATE = 0x0001
_WAIT_OBJECT_0 = 0


class FakeCli:
    """Cenario em disco + registro das execucoes do CLI falso."""

    def __init__(self, folder: Path, **scenario: object) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder = folder
        self.record = folder / "record.jsonl"
        self.pid_file = folder / "pids.json"
        self.scenario_path = folder / "scenario.json"
        self.scenario: dict[str, object] = {}
        self.set(**scenario)

    def set(self, **scenario: object) -> None:
        self.scenario = {"version": {"stdout": "2.1.300 (Claude Code)\n"}, **scenario}
        self.scenario["record"] = str(self.record)
        self.scenario_path.write_text(json.dumps(self.scenario), encoding="utf-8")

    def prefix(self) -> list[str]:
        base = getattr(sys, "_base_executable", sys.executable)  # sem o lancador do venv
        return [base, "-I", str(FAKE_PATH), str(self.scenario_path), "--"]

    def records(self) -> list[dict[str, object]]:
        if not self.record.exists():
            return []
        lines = self.record.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def kinds(self) -> list[str]:
        return [str(entry["kind"]) for entry in self.records()]

    def _pid_data(self) -> dict[str, dict[str, int] | int] | None:
        try:
            return json.loads(self.pid_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def pids(self) -> dict[str, int] | None:
        data = self._pid_data()
        if data is None:
            return None
        return {name: int(data[name]) for name in ("child", "grandchild")}  # type: ignore[arg-type]

    def created(self) -> dict[str, int] | None:
        """Hora de criacao (FILETIME) de filho e neto, gravada pelo proprio CLI falso."""
        data = self._pid_data()
        return None if data is None else dict(data["created"])  # type: ignore[arg-type]


def _kernel32() -> object:
    import ctypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    k.OpenProcess.restype = ctypes.c_void_p
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.WaitForSingleObject.restype = ctypes.c_uint32
    k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    k.TerminateProcess.restype = ctypes.c_int
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    k.CloseHandle.restype = ctypes.c_int
    k.GetCurrentProcess.argtypes = []
    k.GetCurrentProcess.restype = ctypes.c_void_p
    filetime = ctypes.POINTER(ctypes.c_ulonglong)
    k.GetProcessTimes.argtypes = [ctypes.c_void_p, filetime, filetime, filetime, filetime]
    k.GetProcessTimes.restype = ctypes.c_int
    return k


def _creation_time(handle: int | None) -> int:
    """Hora de criacao do processo (FILETIME); `None` e o processo atual. 0 se falhar."""
    import ctypes

    k = _kernel32()
    target = k.GetCurrentProcess() if handle is None else handle  # type: ignore[attr-defined]
    times = [ctypes.c_ulonglong() for _ in range(4)]
    if not k.GetProcessTimes(target, *(ctypes.byref(t) for t in times)):  # type: ignore[attr-defined]
        return 0
    return times[0].value


class ProcessWatch:
    """Handles abertos enquanto os processos vivem: o pid nao pode ser reaproveitado.

    Com `created`, o handle so vale se a hora de criacao bater: outro processo com o mesmo
    pid fica de fora (nem e esperado nem encerrado). Com `missing_ok`, processo que ja
    terminou e ignorado em vez de erro; o handle pode ainda abrir logo apos o fim, e entao
    `wait_dead` confirma o termino.
    """

    def __init__(
        self,
        pids: dict[str, int],
        created: dict[str, int] | None = None,
        *,
        missing_ok: bool = False,
    ) -> None:
        self._k: object = _kernel32()
        self.pids = dict(pids)
        self.handles: dict[str, int] = {}
        for name, pid in pids.items():
            handle = self._k.OpenProcess(  # type: ignore[attr-defined]
                _SYNCHRONIZE | _PROCESS_QUERY_LIMITED_INFORMATION | _PROCESS_TERMINATE, False, pid
            )
            if handle and created is not None and _creation_time(handle) != created.get(name):
                self._k.CloseHandle(handle)  # type: ignore[attr-defined]
                handle = None  # pid reaproveitado: o processo original ja terminou
            if not handle:
                if missing_ok:
                    continue
                raise OSError(f"processo {name} ja tinha terminado")
            self.handles[name] = handle

    def alive(self) -> list[str]:
        return [
            name
            for name, handle in self.handles.items()
            if self._k.WaitForSingleObject(handle, 0) != _WAIT_OBJECT_0  # type: ignore[attr-defined]
        ]

    def wait_dead(self, seconds: float) -> list[str]:
        """Espera todos terminarem; devolve os que continuam vivos."""
        end = time.monotonic() + seconds
        for handle in self.handles.values():
            remaining = max(0, int((end - time.monotonic()) * 1000))
            self._k.WaitForSingleObject(handle, remaining)  # type: ignore[attr-defined]
        return self.alive()

    def close(self) -> None:
        """Limpeza do teste: encerra o que sobrou (so se a prova ja falhou) e fecha."""
        for handle in self.handles.values():
            if self._k.WaitForSingleObject(handle, 0) != _WAIT_OBJECT_0:  # type: ignore[attr-defined]
                self._k.TerminateProcess(handle, 1)  # type: ignore[attr-defined]
        for handle in self.handles.values():
            self._k.CloseHandle(handle)  # type: ignore[attr-defined]
        self.handles.clear()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
