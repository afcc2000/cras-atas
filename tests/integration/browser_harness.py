"""Navegador de verdade nos testes de integração (Onda 4, plano §4.2). Só biblioteca padrão.

- Um ``ThreadingHTTPServer`` em ``127.0.0.1``, porta livre, serve os arquivos **reais** de
  ``frontend/`` e uma API simulada em memória em ``/api/v1/*``, no formato dos schemas. Cada
  pedido à API fica registrado (método, caminho, corpo).
- Uma página de teste abre o app num ``<iframe>`` da mesma origem, executa o roteiro em JS e
  devolve o resultado por ``POST /__test__/result``. O Python espera esse envio: nada de tempo
  virtual.
- Edge headless e, na falta dele, Chrome, nos caminhos padrão do Windows, com perfil novo numa
  pasta temporária. Limite de 30 s por abertura. Ao fim, encerra só a árvore do processo que o
  próprio teste abriu e apaga a pasta.
- Sem internet e sem banco: todos os dados são fictícios e vivem neste processo. As flags de
  ``BROWSER_FLAGS`` cortam a rede do próprio navegador; medido no Windows, com Edge e com Chrome,
  zero conexão TCP fora de ``127.0.0.1`` durante o teste inteiro. O Edge ainda **tenta** o login
  implícito com a conta do Windows (perfil, recompensas, Bing), mas pelo serviço de rede, onde
  nenhum nome resolve: não sai consulta de DNS nem conexão.
"""

from __future__ import annotations

import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
OPEN_TIMEOUT_SEC = 30.0
HOLD_TIMEOUT_SEC = 25.0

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


def _kill_tree(process: subprocess.Popen[bytes]) -> None:
    """Encerra só a árvore do processo aberto pelo teste, nunca outro navegador."""
    if process.poll() is None:
        if sys.platform == "win32":
            system_root = Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
            taskkill = system_root / "System32" / "taskkill.exe"
            subprocess.run(  # noqa: S603 - executavel do sistema, argumentos fixos sem shell
                [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            process.kill()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def _remove_profile(path: Path) -> None:
    # O Windows pode segurar arquivos do perfil por alguns instantes depois do fim do processo.
    for _ in range(20):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return
        time.sleep(0.1)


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


class MockApi:
    """Estado em memória da API. ``reset`` recebe a configuração de um cenário:

    - ``meetings``: lista de detalhes (``meeting_detail``);
    - ``health``: substitui o ``/health`` padrão;
    - ``regenerate_conflicts``: ``{id: n}``, os ``n`` primeiros ``regenerate`` sem ``force``
      respondem ``409 minutes_edited`` (ata editada em outro aparelho);
    - ``failures``: ``[{method, path, status, code, message}]``, respostas de erro forçadas;
    - ``hold``: caminhos cuja resposta fica retida até ``POST /__test__/release``.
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
            return self._route(method, path, body)

    def _route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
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

    def snapshot(self) -> list[dict[str, Any]]:
        with self.lock:
            return copy.deepcopy(self.requests)


# --- Servidor -----------------------------------------------------------------------------------


RUNNER_HELPERS = r"""
const frame = document.getElementById("app");
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(check, label, timeout = 8000) {
  const start = performance.now();
  for (;;) {
    let value = false;
    try { value = await check(); } catch { value = false; }
    if (value) return value;
    if (performance.now() - start > timeout) throw new Error(`Tempo esgotado: ${label}`);
    await sleep(15);
  }
}
async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
}
// Passos do roteiro: se o navegador travar, o Python mostra até onde ele chegou.
const step = (label) => postJson("/__test__/step", { label });
const configure = (config) => postJson("/__test__/configure", config);
const release = (path) => postJson("/__test__/release", { path });
async function apiRequests() {
  return (await fetch("/__test__/requests", { cache: "no-store" })).json();
}
let opened = 0;
async function openApp(hash, { width, height }) {
  frame.style.width = `${width}px`;
  frame.style.height = `${height}px`;
  opened += 1;
  const loaded = new Promise((resolve) => frame.addEventListener("load", resolve, { once: true }));
  frame.src = `/?abertura=${opened}${hash}`;
  await loaded;
  return frame.contentWindow;
}
const appWindow = () => frame.contentWindow;
const appDocument = () => frame.contentDocument;
"""

RUNNER_PAGE = """<!doctype html>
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
  await report({ ok: false, error: String((error && error.stack) || error) });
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

    def _dispatch(self, method: str) -> None:
        url = urlsplit(self.path)
        path = unquote(url.path)
        body = self._body() if method in {"POST", "PATCH", "DELETE"} else None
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
            page = RUNNER_PAGE.replace("__HELPERS__", RUNNER_HELPERS).replace(
                "__SCRIPT__", harness.script)
            self._send(200, page.encode("utf-8"), CONTENT_TYPES[".html"])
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

    def run(self, script: str, *, timeout: float = OPEN_TIMEOUT_SEC) -> Any:
        """Executa ``script`` (corpo de uma função JS ``async``) e devolve o ``return`` dele."""
        self.script = script
        self.result = None
        self.steps: list[str] = []
        self.done.clear()
        profile = Path(tempfile.mkdtemp(prefix="cras-atas-browser-"))
        args = [str(self.browser), *BROWSER_FLAGS, f"--user-data-dir={profile}",
                f"{self.origin}/__test__/page"]
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
        process = subprocess.Popen(  # noqa: S603 - navegador instalado, flags fixas sem shell
            args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags
        )
        try:
            finished = self.done.wait(timeout)
        finally:
            _kill_tree(process)
            _remove_profile(profile)
        if not finished:
            last = " > ".join(self.steps[-6:]) or "nenhum passo (a página não abriu)"
            raise AssertionError(
                f"O navegador não devolveu o resultado em {timeout:.0f} s. Últimos passos: {last}")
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
