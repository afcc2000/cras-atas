"""Login do ChatGPT no navegador de verdade (D12, RF-15; plan.md §8.5).

Regressão do QA no PR #255: uma recusa tardia de "Verificar" (429) que chega depois de sair
da aba Ajustes não pode reabrir a tela nem religar a consulta do login pendente. Só API
simulada; nenhum login, conta ou provedor real.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from tests.integration.browser_harness import MockApi, browser_harness, find_browser

LOGIN_URL = "https://auth.openai.com/codex/device"
LOGIN_CODE = "ABCD-1234"
LOGIN_ID = "login-ficticio-1"
RATE_LIMITED = "Muitas ações seguidas. Espere um minuto e tente de novo."
VIEWPORT = {"width": 1280, "height": 800}


@pytest.fixture(scope="module")
def browser() -> Path:
    found = find_browser()
    if found is None:
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI sem Edge nem Chrome: o teste de navegador é obrigatório no CI.")
        pytest.skip("Edge ou Chrome não encontrado neste PC.")
    return found


def login_state(state: str) -> dict[str, Any]:
    pending = state == "pending"
    return {
        "state": state,
        "login_id": LOGIN_ID if state != "idle" else None,
        "verification_url": LOGIN_URL if pending else None,
        "user_code": LOGIN_CODE if pending else None,
        "expires_at": "2026-12-30T23:59:59Z" if pending else None,
        "error_code": None,
    }


class LoginMockApi(MockApi):
    """MockApi com o login do ChatGPT (L1) fictício e pendente até ser cancelado."""

    def reset(self, config: dict[str, Any]) -> None:
        super().reset(config)
        with self.lock:
            self.login = login_state("idle")

    def _ai_route(self, method: str, action: str, body: Any) -> tuple[int, Any]:
        if action == "chatgpt/login":
            if method == "POST":
                self.login = login_state("pending")
            elif method == "DELETE":
                self.login = login_state("canceled")
            return 200, dict(self.login)
        return super()._ai_route(method, action, body)


def ai_state() -> dict[str, Any]:
    return {
        "active_provider": None,
        "managed_by_env": False,
        "can_manage": True,
        "manage_blocked_reason": None,
        "consent_version": "2026-12",
        "providers": [
            {
                "id": "claude", "availability": "ready", "status": "not_logged_in",
                "checked_at": None, "can_login": False, "consent_version": "2026-12",
            },
            {
                "id": "chatgpt", "availability": "ready", "status": "not_logged_in",
                "checked_at": None, "can_login": True, "consent_version": "2026-12",
            },
        ],
    }


REPRO_JS = r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector(".ai-provider"), "cartões da IA");
const card = (id) => doc.getElementById(`ai-provider-${id}-name`).closest(".ai-provider");
await waitFor(
  async () => (await apiRequests()).some(
    (item) => item.method === "GET" && item.path === "/ai/chatgpt/login",
  ),
  "GET inicial do login",
);
await step("entrar");
card("chatgpt").querySelector('[data-ai-action="login-start"]').click();
await waitFor(() => doc.querySelector(".ai-login-code strong"), "código do login");
const code = doc.querySelector(".ai-login-code strong").textContent;
await step("verificar claude com resposta retida");
card("claude").querySelector('[data-ai-action="check"]').click();
await waitFor(
  async () => (await apiRequests()).some(
    (item) => item.method === "POST" && item.path === "/ai/claude/check",
  ),
  "POST de verificar",
);
await step("sair de ajustes");
win.location.hash = "#/";
await waitFor(() => win.location.hash === "#/", "hash inicial");
const atLeave = (await apiRequests()).filter(
  (item) => item.method === "GET" && item.path === "/ai/chatgpt/login",
).length;
const released = Date.now();
await release("/ai/claude/check");
await waitFor(
  () => doc.getElementById("ai-settings-error").textContent === SPEC.rate_limited,
  "erro tardio da recusa",
);
await step("esperar 9 s fora de ajustes");
await sleep(9000);
const requests = await apiRequests();
const gets = requests.filter(
  (item) => item.method === "GET" && item.path === "/ai/chatgpt/login",
);
return {
  code,
  rate_limited: doc.getElementById("ai-settings-error").textContent,
  gets_before_leave: atLeave,
  gets_after_leave: gets.length - atLeave,
  hash: win.location.hash,
  elapsed_ms: Date.now() - released,
};
"""


def test_late_refusal_after_leaving_settings_never_polls_login(browser: Path) -> None:
    """QA #255: recusa tardia depois de leave() não faz GET /ai/chatgpt/login fora de Ajustes."""
    config = {
        "ai": ai_state(),
        "hold": ["/ai/claude/check"],
        "failures": [
            {
                "method": "POST",
                "path": "/ai/claude/check",
                "status": 429,
                "code": "rate_limited",
                "message": "Muitas ações seguidas.",
            },
        ],
    }
    spec = {"config": config, "rate_limited": RATE_LIMITED, "viewport": VIEWPORT}
    script = REPRO_JS.replace("__SPEC__", json.dumps(spec))
    with browser_harness(browser) as harness:
        harness.api = LoginMockApi()
        got = harness.run(script, timeout=60)
    assert got["code"] == LOGIN_CODE
    assert got["rate_limited"] == RATE_LIMITED
    assert got["gets_before_leave"] >= 1
    assert got["hash"] == "#/"
    assert got["gets_after_leave"] == 0, got
