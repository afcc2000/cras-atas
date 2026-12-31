"""Navegador de verdade nos testes de integração (Onda 4, plano §4.2). Só biblioteca padrão.

- Um ``ThreadingHTTPServer`` em ``127.0.0.1``, porta livre, serve os arquivos **reais** de
  ``frontend/`` e uma API simulada em memória em ``/api/v1/*``, no formato dos schemas. Cada
  pedido à API fica registrado (método, caminho, corpo).
- Uma página de teste abre o app num ``<iframe>`` da mesma origem, executa o roteiro em JS e
  devolve o resultado por ``POST /__test__/result``. O Python espera esse envio: nada de tempo
  virtual.
- Edge headless e, na falta dele, Chrome, nos caminhos padrão do Windows, com perfil novo numa
  pasta temporária. Limite de 30 s para a página abrir e 45 s de roteiro depois que ela abre
  (padrão de ``run``). Se o navegador nem pedir a página do roteiro, reabre uma vez com perfil
  novo e registra um aviso na saída; página pedida, roteiro que abriu e travou ou falhou numa
  asserção nunca é repetido. Ao fim, encerra todos os processos daquela abertura, e só
  eles (Job Object do Windows), e apaga a pasta.
- Sem internet e sem banco: todos os dados são fictícios e vivem neste processo. As flags de
  ``BROWSER_FLAGS`` cortam a rede do próprio navegador; medido no Windows, com Edge e com Chrome,
  zero conexão TCP fora de ``127.0.0.1`` durante o teste inteiro. O Edge ainda **tenta** o login
  implícito com a conta do Windows (perfil, recompensas, Bing), mas pelo serviço de rede, onde
  nenhum nome resolve: não sai consulta de DNS nem conexão.
"""

from __future__ import annotations

import copy
import ctypes
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import warnings
import wave
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
OPEN_TIMEOUT_SEC = 30.0
RESULT_TIMEOUT_SEC = 45.0
HOLD_TIMEOUT_SEC = 25.0
WAIT_FOR_TIMEOUT_MS = 20_000

BROWSER_FLAGS = (
    "--headless=new",
    "--disable-gpu",
    "--no-first-run",
    "--no-default-browser-check",
    "--autoplay-policy=no-user-gesture-required",
    "--window-size=1500,1100",
    # Sem internet (plano §4.2). Sem elas, uma rodada do teste abria conexões com serviços do
    # próprio navegador: 26 destinos no Edge e 12 no Chrome.
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    # Nenhum nome resolve, exceto o servidor do teste; nada de proxy do sistema.
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--no-proxy-server",
    # Só no Edge (o Chrome ignora): o login implícito com a conta do Windows (OneAuth/WAM) sai
    # pelo processo principal, fora da regra de nomes acima, e buscava a política de nuvem do
    # Edge (`clients.config.office.net`). Desligado, sobra zero destino.
    "--disable-features=msOneAuthWAM,msLoadOneAuthInBackground,msForceOneAuthWAM",
)

# Explícito: no Windows, `mimetypes` lê o registro e pode devolver `text/plain` para `.js`,
# e o navegador recusa módulo ES com esse tipo.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
}

API_PREFIX = "/api/v1"
NOW = "2026-12-01T10:00:00Z"


# --- Navegador ----------------------------------------------------------------------------------


def browser_candidates() -> list[Path]:
    """Edge primeiro, depois Chrome, nos caminhos padrão de instalação do Windows."""
    roots = [os.environ.get(name) for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    relative = (
        Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
        Path("Google") / "Chrome" / "Application" / "chrome.exe",
    )
    return [Path(root) / rel for rel in relative for root in roots if root]


def find_browser() -> Path | None:
    return next((path for path in browser_candidates() if path.is_file()), None)


# O Edge encerra o processo inicial logo depois de abrir outro, então a árvore por PID se perde
# (#146). Um Job Object guarda todo processo que sair do inicial, e nenhum outro: nunca o navegador
# da pessoa nem o de outra rodada. Se o pytest morrer, o Windows fecha o job e encerra todos.
_CREATE_SUSPENDED = 0x00000004
_KILL_ON_JOB_CLOSE = 0x00002000
_BASIC_ACCOUNTING = 1
_EXTENDED_LIMITS = 9
_SNAP_THREADS = 0x00000004
_THREAD_SUSPEND_RESUME = 0x0002


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_uint64 * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _Accounting(ctypes.Structure):
    _fields_ = [
        ("Times", ctypes.c_int64 * 4),
        ("TotalPageFaultCount", wintypes.DWORD),
        ("TotalProcesses", wintypes.DWORD),
        ("ActiveProcesses", wintypes.DWORD),
        ("TotalTerminatedProcesses", wintypes.DWORD),
    ]


class _ThreadEntry(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ThreadID", wintypes.DWORD),
        ("th32OwnerProcessID", wintypes.DWORD),
        ("tpBasePri", wintypes.LONG),
        ("tpDeltaPri", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
    ]


def _kernel32() -> Any:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle, dword, boolean = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
    entry = ctypes.POINTER(_ThreadEntry)
    for name, restype, argtypes in (
        ("CreateJobObjectW", handle, (ctypes.c_void_p, wintypes.LPCWSTR)),
        ("SetInformationJobObject", boolean, (handle, ctypes.c_int, ctypes.c_void_p, dword)),
        ("QueryInformationJobObject", boolean,
         (handle, ctypes.c_int, ctypes.c_void_p, dword, ctypes.c_void_p)),
        ("AssignProcessToJobObject", boolean, (handle, handle)),
        ("TerminateJobObject", boolean, (handle, wintypes.UINT)),
        ("CreateToolhelp32Snapshot", handle, (dword, dword)),
        ("Thread32First", boolean, (handle, entry)),
        ("Thread32Next", boolean, (handle, entry)),
        ("OpenThread", handle, (dword, boolean, dword)),
        ("ResumeThread", dword, (handle,)),
        ("CloseHandle", boolean, (handle,)),
    ):
        function = getattr(kernel32, name)
        function.restype, function.argtypes = restype, argtypes
    return kernel32


def _check(ok: Any) -> None:
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def _resume(kernel32: Any, pid: int) -> None:
    """Retoma o processo criado suspenso, que só tem a thread principal."""
    snapshot = kernel32.CreateToolhelp32Snapshot(_SNAP_THREADS, 0)
    _check(snapshot != wintypes.HANDLE(-1).value)
    try:
        entry = _ThreadEntry(dwSize=ctypes.sizeof(_ThreadEntry))
        found = kernel32.Thread32First(snapshot, ctypes.byref(entry))
        while found and entry.th32OwnerProcessID != pid:
            found = kernel32.Thread32Next(snapshot, ctypes.byref(entry))
        _check(found)
        thread = kernel32.OpenThread(_THREAD_SUSPEND_RESUME, False, entry.th32ThreadID)
        _check(thread)
        try:
            _check(kernel32.ResumeThread(thread) != wintypes.DWORD(-1).value)
        finally:
            kernel32.CloseHandle(thread)
    finally:
        kernel32.CloseHandle(snapshot)


def _end_job(kernel32: Any, job: int) -> None:
    """Encerra os processos do job e espera o último sair."""
    _check(kernel32.TerminateJobObject(job, 1))
    accounting = _Accounting()
    deadline = time.monotonic() + 10
    while True:
        _check(kernel32.QueryInformationJobObject(
            job, _BASIC_ACCOUNTING, ctypes.byref(accounting), ctypes.sizeof(accounting), None))
        if not accounting.ActiveProcesses:
            return
        if time.monotonic() > deadline:
            raise AssertionError(
                f"{accounting.ActiveProcesses} processo(s) do navegador não encerraram em 10 s")
        time.sleep(0.02)


@contextmanager
def _browser_process(args: list[str],
                     *, stderr: Any = subprocess.DEVNULL) -> Iterator[None]:
    """Abre o navegador e, na saída, encerra todos os processos dessa abertura."""
    quiet = {"stdout": subprocess.DEVNULL, "stderr": stderr}
    if sys.platform != "win32":
        process = subprocess.Popen(args, **quiet)  # noqa: S603 - navegador instalado, sem shell
        try:
            yield
        finally:
            process.kill()
            # Já terminado pelo job; sob carga o Windows pode demorar a fechar o processo.
            with suppress(subprocess.TimeoutExpired):
                process.wait(timeout=10)
        return
    kernel32 = _kernel32()
    job = kernel32.CreateJobObjectW(None, None)
    _check(job)
    try:
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_JOB_CLOSE
        _check(kernel32.SetInformationJobObject(
            job, _EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits)))
        # Suspenso até entrar no job: nenhum filho pode nascer fora dele.
        process = subprocess.Popen(  # noqa: S603 - navegador instalado, flags fixas sem shell
            args,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | _CREATE_SUSPENDED,
            **quiet,
        )
        try:
            _check(kernel32.AssignProcessToJobObject(job, int(process._handle)))
            _resume(kernel32, process.pid)
            yield
        finally:
            process.kill()  # cobre a falha antes de o processo entrar no job
            _end_job(kernel32, job)
            # O job já foi encerrado e a conta diz zero processos ativos; sob carga o Windows
            # pode demorar a fechar o processo inicial depois do TerminateJobObject.
            with suppress(subprocess.TimeoutExpired):
                process.wait(timeout=10)
    finally:
        kernel32.CloseHandle(job)


def _remove_profile(path: Path) -> None:
    # O Windows pode segurar arquivos do perfil por alguns instantes depois do fim do processo.
    for _ in range(20):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(0.1)


def _tail(path: Path, limit: int = 600) -> str:
    """Últimas linhas do log do navegador, para explicar uma abertura que falhou."""
    try:
        raw = path.read_bytes()[-limit:]
    except OSError:
        return ""
    return " ".join(raw.decode("utf-8", "replace").split())


# --- Dados fictícios ----------------------------------------------------------------------------


def default_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": "0.0.0-teste",
        "auth_required": False,
        "asr_model": "small",
        "diarization_ready": True,
        "minutes_provider": "local_extractive",
        "external_llm_active": False,
        "queue_depth": 0,
        "disk_free_mb": 50_000,
        "asr_provider": "faster_whisper",
        "asr_providers": [
            {
                "id": "faster_whisper",
                "label": "Padrão",
                "model": "small",
                "ready": True,
                "is_default": True,
                "download_size_mb": None,
            },
            {
                "id": "cohere_transcribe",
                "label": "Alternativo",
                "model": "alternativo",
                "ready": True,
                "is_default": False,
                "download_size_mb": 340,
            },
        ],
    }


def fresh_minutes(summary: str = "Ata gerada de novo a partir da transcrição.") -> dict[str, Any]:
    return {
        "provider": "local_extractive",
        "summary": summary,
        "topics_and_decisions": [
            {"text": "Combinado o horário da próxima oficina.", "evidence_segment_ids": ["seg-1"]},
        ],
        "action_items": [],
        "is_edited": False,
        "updated_at": NOW,
    }


def meeting_detail(
    meeting_id: str,
    *,
    title: str = "Reunião fictícia de teste",
    status: str = "completed",
    minutes: bool = True,
    edited: bool = False,
    renamed: bool = False,
    asr_provider: str = "faster_whisper",
    error_code: str | None = None,
) -> dict[str, Any]:
    """Detalhe de reunião fictícia no formato de ``MeetingDetailResponse``."""
    failed = status == "failed"
    speakers = []
    for index in (1, 2):
        label = f"Falante {index}"
        speakers.append({
            "id": f"spk-{index}",
            "speaker_key": f"SPEAKER_{index - 1:02d}",
            "default_label": label,
            "display_name": "Coordenação" if renamed and index == 1 else label,
            "segment_count": 1,
            "talk_time_sec": 20.0,
        })
    segments = [
        {
            "id": f"seg-{index}",
            "seq_index": index - 1,
            "start_sec": float((index - 1) * 20),
            "end_sec": float(index * 20),
            "speaker_key": speakers[index - 1]["speaker_key"],
            "speaker_name": speakers[index - 1]["display_name"],
            "text": text,
            "confidence": 0.9,
        }
        for index, text in (
            (1, "Vamos combinar a próxima oficina."),
            (2, "Pode ser na quinta pela manhã."),
        )
    ]
    stored = None
    if minutes:
        stored = fresh_minutes("Resumo fictício da reunião de teste.")
        stored["is_edited"] = edited
    return {
        "meeting": {
            "id": meeting_id,
            "title": title,
            "source_type": "upload",
            "audio_mime": "audio/wav",
            "audio_bytes": 1000,
            "duration_sec": 40.0,
            "expected_speakers": None,
            "consent_confirmed_at": None,
            "status": status,
            "progress_pct": 100 if status == "completed" else 0,
            "stage_label": "Concluída" if status == "completed" else "Falhou",
            "error_code": error_code if failed else None,
            "error_message": "Falha fictícia no processamento." if failed else None,
            "created_at": NOW,
            "updated_at": NOW,
            "asr_provider": asr_provider,
            "result_unseen": False,
        },
        "speakers": speakers,
        "segments": segments,
        "minutes": stored,
    }


def silent_wav(seconds: int = 60, rate: int = 8000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(b"\x00\x00" * rate * seconds)
    return buffer.getvalue()


# --- API simulada -------------------------------------------------------------------------------


def _error(code: str, message: str) -> dict[str, Any]:
    return {"error": {"code": code, "message": message}}


class _Markdown(str):
    """Resposta em texto: a exportação não é JSON."""


def default_ai() -> dict[str, Any]:
    """``GET /ai`` de um PC com a IA desligada, no formato de ``AIStateOut``."""
    return {
        "active_provider": None,
        "managed_by_env": False,
        "can_manage": True,
        "consent_version": "2026-12",
        "providers": [
            {"id": "claude", "availability": "ready", "status": "unknown", "checked_at": None},
            {"id": "chatgpt", "availability": "not_evaluated", "status": "unknown",
             "checked_at": None},
        ],
    }


def _invalid() -> tuple[int, Any]:
    return 400, _error("validation_error", "Requisição inválida. Confira os campos enviados.")


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _meeting_page(meetings: list[dict[str, Any]], params: dict[str, str]) -> tuple[int, Any]:
    """Busca e paginação de ``GET /meetings``, como no servidor: mais recentes primeiro."""
    try:
        limit, offset = int(params.get("limit", "50")), int(params.get("offset", "0"))
    except ValueError:
        return _invalid()
    if not 1 <= limit <= 100 or offset < 0:
        return _invalid()
    query = params.get("q", "").strip()
    if query:
        # Título sem acento nem caixa, ou data ISO ou `dd/mm[/aaaa]`.
        fragments = [query]
        date = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?", query)
        if date:
            day, month, year = date.groups()
            tail = f"-{int(month):02d}-{int(day):02d}"
            fragments.append(f"{int(year) % 2000 + 2000:04d}{tail}" if year else tail)
        meetings = [
            item for item in meetings
            if _fold(query) in _fold(item["title"])
            or any(fragment in item["created_at"] for fragment in fragments)
        ]
    ordered = sorted(meetings, key=lambda item: (item["created_at"], item["id"]), reverse=True)
    return 200, {"items": ordered[offset:offset + limit], "total": len(ordered),
                 "limit": limit, "offset": offset}


def _markdown(detail: dict[str, Any], include_transcript: bool) -> str:
    minutes = detail["minutes"]
    lines = [f"# {detail['meeting']['title']}", "", "## Participantes", ""]
    lines += [f"- {speaker['display_name']}" for speaker in detail["speakers"]]
    lines += ["", "## Resumo", "", minutes["summary"], "", "## Assuntos e decisões", ""]
    lines += [f"- {item['text']}" for item in minutes["topics_and_decisions"]]
    lines += ["", "## Ações", ""]
    lines += [f"- {item['action']} ({item['owner_label']})" for item in minutes["action_items"]]
    if include_transcript:
        lines += ["", "## Transcrição", ""]
        lines += [f"{item['speaker_name']}: {item['text']}" for item in detail["segments"]]
    return "\n".join(lines) + "\n"


class MockApi:
    """Estado em memória da API. ``reset`` recebe a configuração de um cenário:

    - ``meetings``: lista de detalhes (``meeting_detail``);
    - ``health``: substitui o ``/health`` padrão;
    - ``regenerate_conflicts``: ``{id: n}``, os ``n`` primeiros ``regenerate`` sem ``force``
      respondem ``409 minutes_edited`` (ata editada em outro aparelho);
    - ``failures``: ``[{method, path, status, code, message}]``, respostas de erro forçadas;
    - ``hold``: caminhos cuja resposta fica retida até ``POST /__test__/release``;
    - ``ai``: substitui o ``GET /ai`` padrão (``default_ai``);
    - ``pair_secret``: único token ou ticket que o ``/auth/pair`` aceita (padrão: qualquer um).
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.audio = silent_wav()
        self.reset({})

    def reset(self, config: dict[str, Any]) -> None:
        with self.lock:
            self.health = copy.deepcopy(config.get("health") or default_health())
            self.meetings = {
                item["meeting"]["id"]: copy.deepcopy(item) for item in config.get("meetings", [])
            }
            self.conflicts = dict(config.get("regenerate_conflicts", {}))
            self.failures = list(config.get("failures", []))
            self.holds = {path: threading.Event() for path in config.get("hold", [])}
            self.requests: list[dict[str, Any]] = []
            self.query = ""
            self.ai = copy.deepcopy(config.get("ai") or default_ai())
            self.pair_secret = config.get("pair_secret")

    def release(self, path: str) -> None:
        with self.lock:
            event = self.holds.get(path)
        if event:
            event.set()

    def handle(self, method: str, path: str, query: str, body: Any) -> tuple[int, Any]:
        with self.lock:
            self.requests.append({"method": method, "path": path, "query": query, "body": body})
            hold = self.holds.get(path)
        if hold is not None:
            hold.wait(HOLD_TIMEOUT_SEC)
        with self.lock:
            for failure in self.failures:
                if failure["method"] == method and failure["path"] == path:
                    return failure["status"], _error(failure.get("code", "http_error"),
                                                     failure.get("message", "Falha simulada."))
            # `_route` não recebe a query; guardada sob a mesma trava que o chama.
            self.query = query
            return self._route(method, path, body)

    def _route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        added = self._added_route(method, path, body)
        if added is not None:
            return added
        if method == "GET" and path == "/health":
            return 200, self.health
        if method == "GET" and path == "/meetings":
            items = [detail["meeting"] for detail in self.meetings.values()]
            return 200, {"items": items, "total": len(items), "limit": 50, "offset": 0}
        parts = path.strip("/").split("/")
        if len(parts) < 2 or parts[0] != "meetings":
            return 404, _error("not_found", "Rota inexistente na API simulada.")
        detail = self.meetings.get(parts[1])
        if detail is None:
            return 404, _error("not_found", "Reunião não encontrada.")
        meeting = detail["meeting"]
        action = "/".join(parts[2:])
        if method == "GET" and action == "":
            return 200, detail
        if method == "GET" and action == "status":
            keys = ("id", "status", "progress_pct", "stage_label", "error_code", "error_message",
                    "updated_at")
            return 200, {**{key: meeting[key] for key in keys}, "eta": None}
        if method == "POST" and action == "seen":
            return 204, None
        if method == "POST" and action == "reprocess":
            # Processamento instantâneo: o próximo GET já traz o resultado novo, sem edição.
            meeting.update(status="completed", progress_pct=100, stage_label="Concluída",
                           error_code=None, error_message=None)
            for speaker in detail["speakers"]:
                speaker["display_name"] = speaker["default_label"]
            for segment, speaker in zip(detail["segments"], detail["speakers"], strict=False):
                segment["speaker_name"] = speaker["display_name"]
            detail["minutes"] = fresh_minutes()
            return 202, {"id": meeting["id"], "status": "received"}
        if method == "POST" and action == "minutes/regenerate":
            force = bool(isinstance(body, dict) and body.get("force"))
            if not force and self.conflicts.get(meeting["id"], 0) > 0:
                self.conflicts[meeting["id"]] -= 1
                return 409, _error("minutes_edited", "A ata foi editada.")
            if not force and detail["minutes"] and detail["minutes"]["is_edited"]:
                return 409, _error("minutes_edited", "A ata foi editada.")
            detail["minutes"] = fresh_minutes()
            return 200, {"minutes": detail["minutes"]}
        if method == "DELETE" and action == "":
            del self.meetings[meeting["id"]]
            return 204, None
        return 405, _error("http_error", "Operação fora da API simulada.")

    def _added_route(self, method: str, path: str, body: Any) -> tuple[int, Any] | None:
        """Rotas da V2 do visual (contratos de ``api.js``). ``None``: segue para as demais."""
        params = dict(parse_qsl(self.query, keep_blank_values=True))
        if method == "GET" and path == "/meetings" and params.keys() & {"q", "limit", "offset"}:
            return _meeting_page([detail["meeting"] for detail in self.meetings.values()], params)
        if method == "POST" and path == "/auth/pair":
            return self._pair(body)
        if path == "/ai" or path.startswith("/ai/"):
            return self._ai_route(method, path[len("/ai"):].strip("/"), body)
        parts = path.strip("/").split("/")
        if len(parts) != 3 or parts[0] != "meetings" or parts[1] not in self.meetings:
            return None
        detail = self.meetings[parts[1]]
        if method == "PATCH" and parts[2] == "speakers":
            return self._patch_speakers(detail, body)
        if method == "PATCH" and parts[2] == "minutes":
            return self._patch_minutes(detail, body)
        if method == "GET" and parts[2] == "export":
            if detail["minutes"] is None:
                return 404, _error("minutes_not_ready", "A ata ainda não foi gerada.")
            transcript = params.get("include_transcript") in {"true", "1"}
            return 200, _Markdown(_markdown(detail, transcript))
        return None

    def _pair(self, body: Any) -> tuple[int, Any]:
        sent = body if isinstance(body, dict) else {}
        values = [sent[key] for key in ("token", "ticket") if sent.get(key)]
        if len(values) != 1:
            return _invalid()
        if self.pair_secret is not None and values[0] != self.pair_secret:
            return 401, _error("unauthorized", "Código de pareamento inválido.")
        return 200, {"paired": True}

    def _ai_route(self, method: str, action: str, body: Any) -> tuple[int, Any]:
        providers = {item["id"]: item for item in self.ai["providers"]}
        if method == "GET" and action == "":
            return 200, self.ai
        if method == "DELETE" and action == "active":
            self.ai["active_provider"] = None
            return 200, self.ai
        if method == "PUT" and action == "active":
            sent = body if isinstance(body, dict) else {}
            provider = providers.get(sent.get("provider"))
            if provider is None:
                return _invalid()
            if provider["availability"] != "ready":
                return 409, _error("ai_not_available", "Ainda não disponível.")
            accepted = (sent.get("consent_accepted") is True
                        and sent.get("training_setting_checked") is True
                        and sent.get("consent_version") == self.ai["consent_version"])
            if not accepted:
                return 409, _error("ai_consent_required",
                                   "Confirme o aviso e a opção de treino para ligar.")
            self.ai["active_provider"] = provider["id"]
            return 200, self.ai
        name, _, verb = action.partition("/")
        if method == "POST" and verb in {"check", "test"} and name in providers:
            if verb == "test" and providers[name]["availability"] != "ready":
                return 409, _error("ai_not_available", "Ainda não disponível.")
            providers[name].update(status="connected", checked_at=NOW)
            return 200, providers[name]
        return 404, _error("not_found", "Rota inexistente na API simulada.")

    def _patch_speakers(self, detail: dict[str, Any], body: Any) -> tuple[int, Any]:
        items = body.get("speakers") if isinstance(body, dict) else None
        if not isinstance(items, list) or not 1 <= len(items) <= 50:
            return _invalid()
        names: dict[str, str] = {}
        for item in items:
            if not isinstance(item, dict):
                return _invalid()
            key, name = item.get("speaker_key"), " ".join(str(item.get("display_name", "")).split())
            if not isinstance(key, str) or key in names or not 1 <= len(name) <= 80:
                return _invalid()
            names[key] = name
        speakers = {speaker["speaker_key"]: speaker for speaker in detail["speakers"]}
        if set(names) - set(speakers):
            return 400, _error("unknown_speaker", "speaker_key inexistente nesta reunião")
        renames = {speakers[key]["display_name"]: name for key, name in names.items()
                   if speakers[key]["display_name"] != name}
        for key, name in names.items():
            speakers[key]["display_name"] = name
        for segment in detail["segments"]:
            segment["speaker_name"] = speakers[segment["speaker_key"]]["display_name"]
        minutes = detail["minutes"]
        if minutes is not None and renames:
            # Menções ao nome antigo, por palavra inteira e numa passada só, como no servidor.
            old = re.compile(rf"(?<!\w)({'|'.join(map(re.escape, renames))})(?!\w)")
            texts = [(minutes, "summary")]
            texts += [(item, "text") for item in minutes["topics_and_decisions"]]
            texts += [(item, "action") for item in minutes["action_items"]]
            for owner, field in texts:
                owner[field] = old.sub(lambda match: renames[match.group(1)], owner[field])
        for item in (minutes or {}).get("action_items", []):
            if item.get("owner_speaker_key") in speakers:
                item["owner_label"] = speakers[item["owner_speaker_key"]]["display_name"]
        return 200, {"speakers": detail["speakers"], "minutes": minutes}

    def _patch_minutes(self, detail: dict[str, Any], body: Any) -> tuple[int, Any]:
        if not isinstance(body, dict):
            return _invalid()
        title = body.get("title")
        if title is not None:
            title = " ".join(str(title).split())
            if not 1 <= len(title) <= 200:
                return _invalid()
        fields = ("summary", "topics_and_decisions", "action_items")
        changes = {key: copy.deepcopy(body[key]) for key in fields if body.get(key) is not None}
        if changes and detail["minutes"] is None:
            return 400, _error("minutes_not_ready", "a ata ainda não foi gerada")
        names = {item["speaker_key"]: item["display_name"] for item in detail["speakers"]}
        for item in changes.get("action_items", []):
            owner = item.get("owner_speaker_key")
            if owner is None:
                continue
            if owner not in names:
                return 400, _error("unknown_speaker", "owner_speaker_key inexistente")
            item["owner_label"] = names[owner]
        if title is not None:
            detail["meeting"]["title"] = title
        if changes:
            detail["minutes"].update(changes, is_edited=True, updated_at=NOW)
        return 200, {"meeting": detail["meeting"], "minutes": detail["minutes"]}

    def snapshot(self) -> list[dict[str, Any]]:
        with self.lock:
            return copy.deepcopy(self.requests)


# --- Servidor -----------------------------------------------------------------------------------


RUNNER_HELPERS = r"""
const frame = document.getElementById("app");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
// Padrão de 20 s (antes 8 s): a tela da reunião já estourou os 8 s antigos no CI.
async function waitFor(check, label, timeout = __WAIT_FOR_TIMEOUT_MS__) {
  const start = performance.now();
  for (;;) {
    let value = false;
    try { value = await check(); } catch { value = false; }
    if (value) return value;
    if (performance.now() - start > timeout) throw new Error(`Tempo esgotado: ${label}`);
    await sleep(15);
  }
}
async function timedFetch(url, init = {}, ms = 10000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (error) {
    if (controller.signal.aborted) throw new Error(`Tempo esgotado: ${url}`);
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
async function postJson(url, payload) {
  const response = await timedFetch(url, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
}
// Passos do roteiro: se o navegador travar, o Python mostra até onde ele chegou.
const step = (label) => postJson("/__test__/step", { label });
const configure = (config) => postJson("/__test__/configure", config);
const release = (path) => postJson("/__test__/release", { path });
async function apiRequests() {
  return (await timedFetch("/__test__/requests", { cache: "no-store" })).json();
}
let opened = 0;
async function openApp(hash, { width, height }) {
  frame.style.width = `${width}px`;
  frame.style.height = `${height}px`;
  opened += 1;
  const loaded = new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      frame.removeEventListener("load", onLoad);
      reject(new Error(`Tempo esgotado: abrir o app (${hash})`));
    }, 20000);
    const onLoad = () => {
      clearTimeout(timer);
      resolve();
    };
    frame.addEventListener("load", onLoad, { once: true });
  });
  frame.src = `/?abertura=${opened}${hash}`;
  await loaded;
  return frame.contentWindow;
}
const appWindow = () => frame.contentWindow;
const appDocument = () => frame.contentDocument;
"""

RUNNER_PAGE = r"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Roteiro de teste</title></head>
<body style="margin:0">
<iframe id="app" title="app" style="border:0;display:block"></iframe>
<script>
// Erro de sintaxe no roteiro não executa o módulo: avisa o Python em vez de esperar 30 s.
window.addEventListener("error", (event) => {
  fetch("/__test__/result", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      ok: false,
      error: `Erro no roteiro: ${event.message} (linha ${event.lineno})`,
    }),
  });
});
</script>
<script type="module">
__HELPERS__
// Sinal automático de vida: o Python só reabre o navegador se este POST não chegar.
await postJson("/__test__/started", {}).catch(() => {});
async function report(payload) {
  await fetch("/__test__/result", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
}
try {
  const result = await (async () => {
__SCRIPT__
  })();
  await report({ ok: true, result });
} catch (error) {
  let extra = "";
  try {
    const doc = frame.contentDocument;
    const main = doc && doc.getElementById("conteudo");
    if (main) {
      const text = main.textContent.replace(/\s+/g, " ").trim().slice(0, 200);
      extra = `\n[harness] app=${doc.location.href} pronto=${doc.readyState} `
        + `texto=${JSON.stringify(text)}`;
    }
  } catch {}
  await report({ ok: false, error: String((error && error.stack) || error) + extra });
}
</script>
</body></html>
"""


class _Handler(BaseHTTPRequestHandler):
    server: _Server
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(self, status: int, body: bytes = b"", content_type: str | None = None,
              headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: Any) -> None:
        if status == 204 or payload is None:
            self._send(status)
            return
        self._send(status, json.dumps(payload).encode("utf-8"), "application/json")

    def _body(self) -> Any:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return raw.decode("utf-8", "replace")

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_HEAD(self) -> None:
        self._dispatch("HEAD")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def _dispatch(self, method: str) -> None:
        url = urlsplit(self.path)
        path = unquote(url.path)
        body = self._body() if method in {"POST", "PATCH", "PUT", "DELETE"} else None
        if path.startswith("/__test__/"):
            self._test_route(method, path[len("/__test__/"):], body)
        elif path.startswith(API_PREFIX + "/"):
            self._api(method, path[len(API_PREFIX):], url.query, body)
        elif method in {"GET", "HEAD"}:
            self._static(path)
        else:
            self._send(405)

    def _test_route(self, method: str, name: str, body: Any) -> None:
        harness = self.server.harness
        if method == "GET" and name == "page":
            harness.page_requests += 1
            helpers = RUNNER_HELPERS.replace(
                "__WAIT_FOR_TIMEOUT_MS__", str(WAIT_FOR_TIMEOUT_MS))
            page = RUNNER_PAGE.replace("__HELPERS__", helpers).replace(
                "__SCRIPT__", harness.script)
            self._send(200, page.encode("utf-8"), CONTENT_TYPES[".html"])
        elif method == "POST" and name == "started":
            harness.started.set()
            self._json(204, None)
        elif method == "GET" and name == "requests":
            self._json(200, harness.api.snapshot())
        elif method == "POST" and name == "configure":
            harness.api.reset(body or {})
            self._json(204, None)
        elif method == "POST" and name == "release":
            harness.api.release(str((body or {}).get("path", "")))
            self._json(204, None)
        elif method == "POST" and name == "step":
            harness.steps.append(str((body or {}).get("label", "")))
            self._json(204, None)
        elif method == "POST" and name == "result":
            # Vale só o primeiro resultado: o Python encerra o navegador assim que ele chega, e
            # o `fetch` cortado no meio faria o roteiro enviar um segundo, de erro.
            if not harness.done.is_set():
                harness.result = body
                harness.done.set()
            self._json(204, None)
        else:
            self._send(404)

    def _api(self, method: str, path: str, query: str, body: Any) -> None:
        api = self.server.harness.api
        parts = path.strip("/").split("/")
        if method == "GET" and len(parts) == 3 and parts[0] == "meetings" and parts[2] == "audio":
            api.handle(method, path, query, None)
            self._audio(api.audio)
            return
        status, payload = api.handle(method, path, query, body)
        if isinstance(payload, _Markdown):
            self._send(status, payload.encode("utf-8"), "text/markdown; charset=utf-8",
                       {"Content-Disposition": 'attachment; filename="ata.md"'})
            return
        self._json(status, payload)

    def _audio(self, data: bytes) -> None:
        total = len(data)
        header = self.headers.get("Range", "")
        if header.startswith("bytes="):
            first, _, last = header[len("bytes="):].partition("-")
            start = int(first) if first else 0
            end = min(int(last), total - 1) if last else total - 1
            chunk = data[start:end + 1]
            self._send(206, chunk, "audio/wav", {
                "Accept-Ranges": "bytes",
                "Content-Range": f"bytes {start}-{end}/{total}",
            })
            return
        self._send(200, data, "audio/wav", {"Accept-Ranges": "bytes"})

    def _static(self, path: str) -> None:
        if path in {"", "/"}:
            path = "/index.html"
        # Sem Service Worker: cada abertura do iframe lê os arquivos atuais, nunca um cache.
        if path == "/sw.js" and not self.server.harness.service_worker:
            self._send(404)
            return
        target = (FRONTEND / path.lstrip("/")).resolve()
        if FRONTEND.resolve() not in target.parents or not target.is_file():
            self._send(404)
            return
        content_type = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
        self._send(200, target.read_bytes(), content_type)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # O padrão (5) recusa conexões quando o navegador abre várias de uma vez (módulos, fontes,
    # áudio) e o `fetch` do roteiro falha com "Failed to fetch".
    request_queue_size = 128
    harness: BrowserHarness

    def handle_error(self, request: Any, client_address: Any) -> None:
        # O navegador é encerrado à força no fim de cada roteiro: conexão cortada é esperada.
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


class BrowserHarness:
    """Servidor local + API simulada. ``run`` abre o navegador uma vez por roteiro."""

    def __init__(self, browser: Path, *, service_worker: bool = False) -> None:
        self.browser = browser
        self.service_worker = service_worker
        self.api = MockApi()
        self.script = ""
        self.result: Any = None
        self.steps: list[str] = []
        self.done = threading.Event()
        self.started = threading.Event()
        self.page_requests = 0
        self.open_timeout = OPEN_TIMEOUT_SEC
        self.server = _Server(("127.0.0.1", 0), _Handler)
        self.server.harness = self
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def origin(self) -> str:
        host, port = self.server.server_address[:2]
        return f"http://{host}:{port}"

    def start(self) -> BrowserHarness:
        self.thread.start()
        return self

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def run(self, script: str, *, timeout: float = RESULT_TIMEOUT_SEC,
            extra_flags: tuple[str, ...] = ()) -> Any:
        """Executa ``script`` (corpo de uma função JS ``async``) e devolve o ``return`` dele.

        ``timeout``: prazo do roteiro depois que a página abriu (padrão 45 s); a abertura tem
        prazo próprio, ``self.open_timeout`` (padrão 30 s). Se o navegador nem pedir a página
        do roteiro, reabre uma vez com perfil novo e emite aviso; página pedida, falha ou
        travamento depois de a página abrir nunca é repetido.
        ``extra_flags``: opções do navegador só desta abertura, depois de ``BROWSER_FLAGS``."""
        self.script = script
        logs: list[str] = []
        for attempt in (1, 2):
            self.result = None
            self.steps: list[str] = []
            self.done.clear()
            self.started.clear()
            self.page_requests = 0
            profile = Path(tempfile.mkdtemp(prefix="cras-atas-browser-"))
            log_path = profile / "browser.log"
            args = [str(self.browser), *BROWSER_FLAGS, *extra_flags,
                    f"--user-data-dir={profile}", f"{self.origin}/__test__/page"]
            try:
                with open(log_path, "wb") as log, _browser_process(args, stderr=log):
                    deadline = time.monotonic() + self.open_timeout
                    while (not self.started.is_set() and not self.done.is_set()
                           and time.monotonic() < deadline):
                        self.started.wait(0.05)
                    runner_alive = (self.started.is_set() or self.done.is_set()
                                    or bool(self.steps) or self.result is not None)
                    page_requested = self.page_requests > 0
                    finished = self.done.is_set()
                    if runner_alive and not finished:
                        finished = self.done.wait(timeout)
                tail = "" if finished else _tail(log_path)
            finally:
                _remove_profile(profile)
            if tail:
                logs.append(tail)
            if finished:
                break
            if not page_requested and not runner_alive:
                if attempt == 1:
                    warnings.warn(
                        f"O navegador não abriu a página do roteiro em {self.open_timeout:g} s "
                        f"(tentativa 1 de 2; pedidos da página: {self.page_requests}; o roteiro "
                        "não começou; nenhum passo rodou). Reabrindo o navegador uma vez, com "
                        "perfil novo.", RuntimeWarning, stacklevel=2)
                    continue
                message = (
                    f"O navegador não abriu a página do roteiro em 2 tentativas de "
                    f"{self.open_timeout:g} s cada (pedidos da página: {self.page_requests}; "
                    "o roteiro não começou; nenhum passo rodou).")
            elif not runner_alive:
                message = (
                    f"A página do roteiro foi pedida ao navegador, mas o roteiro não começou "
                    f"em {self.open_timeout:g} s (pedidos da página: {self.page_requests}; "
                    "nenhum passo rodou).")
            else:
                last = " > ".join(self.steps[-6:]) or (
                    "nenhum passo registrado pelo roteiro (ele não usa step())")
                message = (
                    f"O roteiro não devolveu o resultado em {timeout:g} s: a página abriu e o "
                    f"roteiro começou, mas não terminou (passos: {len(self.steps)}; pedidos da "
                    f"página: {self.page_requests}). Últimos passos: {last}")
            if logs:
                message += "\nÚltimas linhas do navegador: " + " | ".join(logs)
            raise AssertionError(message)
        payload = self.result or {}
        if not payload.get("ok"):
            raise AssertionError(f"O roteiro falhou no navegador:\n{payload.get('error')}")
        return payload.get("result")


@contextmanager
def browser_harness(browser: Path, *, service_worker: bool = False) -> Iterator[BrowserHarness]:
    harness = BrowserHarness(browser, service_worker=service_worker).start()
    try:
        yield harness
    finally:
        harness.close()
