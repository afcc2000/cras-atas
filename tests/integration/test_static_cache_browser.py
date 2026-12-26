"""Regressão #207: atualizar o servidor e recarregar nunca mistura HTML, CSS e JS de versões.

Navegador de verdade (Edge/Chrome headless) contra o app real num uvicorn em 127.0.0.1. O
frontend é uma cópia do real, com uma marca de versão no HTML, no CSS, no `app.js` e num módulo
importado. A versão A tem data de modificação antiga, como numa instalação parada há semanas:
sem `Cache-Control`, o navegador a considera fresca e não pergunta de novo ao servidor.

Uma página de controle abre o app numa janela (a CSP proíbe iframe) e recarrega com
`location.reload()`, a recarga normal. A troca de versão acontece no mesmo servidor e porta.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import socket
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from fastapi.staticfiles import StaticFiles
from tests.integration.browser_harness import (
    BROWSER_FLAGS,
    FRONTEND,
    _browser_process,
    _remove_profile,
    find_browser,
)

from cras_atas.config import Settings
from cras_atas.main import create_app

DAY = 86_400
TIMEOUT_SEC = 90.0

DRIVER_HTML = '<!doctype html><title>driver</title><script src="/__driver.js"></script>'

DRIVER_JS = """
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
let app = null;

async function until(check, label) {
  for (let i = 0; i < 300; i += 1) {
    try { const value = await check(); if (value) return value; } catch { /* carregando */ }
    await sleep(50);
  }
  throw new Error("tempo esgotado: " + label);
}

async function marks() {
  await until(() => app.__stale !== true && app.document.readyState === "complete"
    && app.__buildJs && app.__buildDep, "app carregado");
  const root = app.document.documentElement;
  return {
    html: app.document.querySelector('meta[name="build"]').content,
    css: app.getComputedStyle(root).getPropertyValue("--build").trim().replaceAll('"', ""),
    tokens: app.getComputedStyle(root).getPropertyValue("--tokens").trim().replaceAll('"', ""),
    js: app.__buildJs,
    dep: app.__buildDep,
  };
}

const actions = {
  async open() { app = window.open("/", "app"); return marks(); },
  async reload() { app.__stale = true; app.location.reload(); return marks(); },
  async cached({ name }) {
    await until(async () => {
      const keys = await caches.keys();
      if (keys.length !== 1 || keys[0] !== name) return false;
      const cache = await caches.open(name);
      return (await cache.match("/js/views.js")) && (await cache.match("/css/app.css"));
    }, "cache " + name);
    await until(() => navigator.serviceWorker.controller, "service worker no controle");
    return { keys: await caches.keys() };
  },
  async update() {
    const registration = await navigator.serviceWorker.getRegistration();
    await registration.update();
    return {};
  },
};

async function main() {
  let result = null;
  for (;;) {
    const response = await fetch("/__test__/step", {
      method: "POST", body: JSON.stringify(result),
    });
    const step = await response.json();
    if (!step.action) return;
    try {
      result = { ok: await actions[step.action](step) };
    } catch (error) {
      result = { error: String(error) };
    }
  }
}
main();
"""


def _write_version(root: Path, version: str, *, age_days: int, service_worker: bool) -> None:
    """Grava a versão `version` do frontend em `root`, como uma atualização da instalação."""
    shutil.copytree(FRONTEND, root, dirs_exist_ok=True)
    edits = {
        "index.html": lambda t: t.replace("<head>", f'<head><meta name=build content={version}>'),
        "css/app.css": lambda t: f'{t}\n:root {{ --build: "{version}"; }}\n',
        "css/tokens.css": lambda t: f'{t}\n:root {{ --tokens: "{version}"; }}\n',
        "js/app.js": lambda t: f'{t}\nwindow.__buildJs = "{version}";\n',
        "js/views.js": lambda t: f'{t}\nwindow.__buildDep = "{version}";\n',
        "sw.js": lambda t: re.sub(r'(CACHE_NAME = "[^"]+)"', rf'\1-{version}"', t),
    }
    for name, edit in edits.items():
        path = root / name
        path.write_text(edit(path.read_text(encoding="utf-8")), encoding="utf-8")
    if not service_worker:
        (root / "sw.js").unlink()
    (root / "__driver.html").write_text(DRIVER_HTML, encoding="utf-8")
    (root / "__driver.js").write_text(DRIVER_JS, encoding="utf-8")
    moment = time.time() - age_days * DAY
    for path in root.rglob("*"):
        if path.is_file():
            os.utime(path, (moment, moment))


class _Site:
    """ASGI que envolve o app real: troca de versão, modo fora do ar e canal de controle."""

    def __init__(self, settings: Settings, root: Path) -> None:
        self.settings = settings
        self.root = root
        self.offline = False
        self.app: Any = None
        self.steps: list[dict[str, Any]] = []
        self.results: list[Any] = []
        self.done = threading.Condition()

    def deploy(
        self, version: str, *, age_days: int, service_worker: bool, legacy: bool = False
    ) -> None:
        """`legacy` serve o frontend como antes da #207: `StaticFiles` sem `Cache-Control`."""
        shutil.rmtree(self.root, ignore_errors=True)
        _write_version(self.root, version, age_days=age_days, service_worker=service_worker)
        if legacy:
            self.app = StaticFiles(directory=self.root, html=True)
            return
        app = create_app(self.settings, frontend_dir=self.root, configure_logging=False)
        app.state.db.init_db()
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return
        if scope["path"] == "/__test__/step":
            await self._step(receive, send)
        elif self.offline:
            await send({"type": "http.response.start", "status": 503, "headers": []})
            await send({"type": "http.response.body", "body": b"fora do ar"})
        else:
            await self.app(scope, receive, send)

    async def _step(self, receive: Any, send: Any) -> None:
        body = b""
        more = True
        while more:
            message = await receive()
            body += message.get("body", b"")
            more = message.get("more_body", False)
        result = json.loads(body)
        if result is not None:
            with self.done:
                self.results.append(result)
                self.done.notify_all()
        # Espera o próximo comando sem prender o laço do servidor.
        while not self.steps:
            await asyncio.sleep(0.02)
        payload = json.dumps(self.steps.pop(0)).encode()
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-type", b"application/json"),
                                (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": payload})

    def run(self, action: str, **extra: Any) -> Any:
        with self.done:
            seen = len(self.results)
            self.steps.append({"action": action, **extra})
            assert self.done.wait_for(lambda: len(self.results) > seen, TIMEOUT_SEC), (
                f"navegador não respondeu a {action}"
            )
            result = self.results[-1]
        assert "error" not in result, f"{action}: {result['error']}"
        return result["ok"]


@contextmanager
def _browser_on(site: _Site) -> Iterator[None]:
    browser = find_browser()
    if browser is None:
        pytest.skip("Edge ou Chrome não instalado")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(site, host="127.0.0.1", port=port, lifespan="off",
                                           log_level="warning", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    profile = Path(tempfile.mkdtemp(prefix="cras-cache-"))
    try:
        deadline = time.monotonic() + 10
        while not server.started:
            assert thread.is_alive() and time.monotonic() < deadline, "uvicorn não iniciou"
            time.sleep(0.02)
        args = [str(browser), *BROWSER_FLAGS, "--disable-popup-blocking",
                f"--user-data-dir={profile}", f"http://127.0.0.1:{port}/__driver.html"]
        with _browser_process(args):
            yield
    finally:
        server.should_exit = True
        server.force_exit = True
        thread.join(timeout=10)
        _remove_profile(profile)


def _all(version: str) -> dict[str, str]:
    return dict.fromkeys(("html", "css", "tokens", "js", "dep"), version)


# `legacy`: a versão anterior é a que já está instalada hoje, sem `Cache-Control`.
@pytest.mark.parametrize("legacy", [False, True], ids=["entre-novas", "vindo-da-atual"])
def test_reload_after_update_without_service_worker_loads_one_version(
    settings: Settings, tmp_path: Path, legacy: bool
) -> None:
    site = _Site(settings, tmp_path / "frontend")
    site.deploy("A", age_days=30, service_worker=False, legacy=legacy)
    with _browser_on(site):
        assert site.run("open") == _all("A")
        site.deploy("B", age_days=1, service_worker=False)
        assert site.run("reload") == _all("B")


@pytest.mark.parametrize("legacy", [False, True], ids=["entre-novas", "vindo-da-atual"])
def test_reload_after_update_with_service_worker_never_mixes_and_keeps_offline_shell(
    settings: Settings, tmp_path: Path, legacy: bool
) -> None:
    site = _Site(settings, tmp_path / "frontend")
    site.deploy("A", age_days=30, service_worker=True, legacy=legacy)
    old = re.search(r'CACHE_NAME = "([^"]+)"', (site.root / "sw.js").read_text("utf-8"))
    assert old
    with _browser_on(site):
        assert site.run("open") == _all("A")
        site.run("cached", name=old[1])

        site.deploy("B", age_days=1, service_worker=True)
        first = site.run("reload")
        assert first in (_all("A"), _all("B"))
        site.run("update")
        # O cache da versão anterior é descartado.
        site.run("cached", name=old[1].removesuffix("-A") + "-B")
        assert site.run("reload") == _all("B")

        site.offline = True
        assert site.run("reload") == _all("B")
