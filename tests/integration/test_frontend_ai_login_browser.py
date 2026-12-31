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
CLAUDE_LOGIN_URL = "https://claude.ai/oauth/authorize?code=true&state=ficticio"
CLAUDE_LOGIN_ID = "claude-login-ficticio-1"
CLAUDE_CHECKING = "Conferindo o código…"
CLAUDE_INVALID_CODE = "Confira o código: cole inteiro, como aparece na página."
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


def claude_login_state(state: str, *, url: str = CLAUDE_LOGIN_URL) -> dict[str, Any]:
    pending = state == "pending"
    return {
        "state": state,
        "login_id": CLAUDE_LOGIN_ID if state != "idle" else None,
        "verification_url": url if pending else None,
        "user_code": None,
        "expires_at": "2026-12-30T23:59:59Z" if pending else None,
        "error_code": None,
    }


class LoginMockApi(MockApi):
    """MockApi com o login do ChatGPT (L1) e do Claude (C1) fictícios."""

    def reset(self, config: dict[str, Any]) -> None:
        super().reset(config)
        with self.lock:
            self.login = login_state("idle")
            self.claude_login = claude_login_state("idle")

    def _ai_route(self, method: str, action: str, body: Any) -> tuple[int, Any]:
        if action == "chatgpt/login":
            if method == "POST":
                self.login = login_state("pending")
            elif method == "DELETE":
                self.login = login_state("canceled")
            return 200, dict(self.login)
        if action == "claude/login":
            if method == "POST":
                self.claude_login = claude_login_state("pending")
            elif method == "DELETE":
                self.claude_login = claude_login_state("canceled")
            return 200, dict(self.claude_login)
        if action == "claude/login/code" and method == "POST":
            return 200, dict(self.claude_login)
        return super()._ai_route(method, action, body)


def ai_state(*, claude_can_login: bool = False) -> dict[str, Any]:
    return {
        "active_provider": None,
        "managed_by_env": False,
        "can_manage": True,
        "manage_blocked_reason": None,
        "consent_version": "2026-12",
        "providers": [
            {
                "id": "claude", "availability": "ready", "status": "not_logged_in",
                "checked_at": None, "can_login": claude_can_login, "consent_version": "2026-12",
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


CLAUDE_POLL_422_JS = r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector(".ai-provider"), "cartões da IA");
const card = (id) => doc.getElementById(`ai-provider-${id}-name`).closest(".ai-provider");
card("claude").querySelector('[data-ai-action="login-start"]').click();
await waitFor(() => doc.getElementById("ai-claude-login-code"), "campo do código do Claude");
const input = doc.getElementById("ai-claude-login-code");
input.value = "codigo-invalido";
input.dispatchEvent(new win.Event("input", { bubbles: true }));
const beforePolls = (await apiRequests()).filter(
  (item) => item.method === "GET" && item.path === "/ai/claude/login",
).length;
card("claude").querySelector('[data-ai-action="login-submit"]').click();
await waitFor(
  async () => (await apiRequests()).some(
    (item) => item.method === "POST" && item.path === "/ai/claude/login/code",
  ),
  "POST do código do Claude",
);
await waitFor(
  async () => (await apiRequests()).filter(
    (item) => item.method === "GET" && item.path === "/ai/claude/login",
  ).length > beforePolls,
  "poll GET /ai/claude/login durante o POST",
);
await release("/ai/claude/login/code");
await sleep(400);
const finalInput = doc.getElementById("ai-claude-login-code");
const finalBtn = card("claude").querySelector('[data-ai-action="login-submit"]');
return {
  input_disabled: finalInput ? finalInput.disabled : null,
  button_disabled: finalBtn ? finalBtn.disabled : null,
  button_text: finalBtn ? finalBtn.textContent : null,
  error: doc.getElementById("ai-settings-error").textContent,
  status: doc.getElementById("ai-settings-status").textContent,
};
"""


def test_claude_code_422_with_poll_in_flight_unlocks_and_shows_error(browser: Path) -> None:
    """PR #261 review: poll de 3 s durante POST 422 não pode travar em 'Conferindo o código…'."""
    config = {
        "ai": ai_state(claude_can_login=True),
        "hold": ["/ai/claude/login/code"],
        "failures": [
            {
                "method": "POST",
                "path": "/ai/claude/login/code",
                "status": 422,
                "code": "validation_error",
                "message": "Corpo inválido.",
            },
        ],
    }
    spec = {"config": config, "viewport": VIEWPORT}
    script = CLAUDE_POLL_422_JS.replace("__SPEC__", json.dumps(spec))
    with browser_harness(browser) as harness:
        harness.api = LoginMockApi()
        got = harness.run(script, timeout=60)
    assert got["input_disabled"] is False, got
    assert got["button_disabled"] is False, got
    assert got["button_text"] == "Enviar", got
    assert got["error"] == CLAUDE_INVALID_CODE, got


CLAUDE_LEAVE_422_JS = r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector(".ai-provider"), "cartões da IA");
const card = (id) => doc.getElementById(`ai-provider-${id}-name`).closest(".ai-provider");
card("claude").querySelector('[data-ai-action="login-start"]').click();
await waitFor(() => doc.getElementById("ai-claude-login-code"), "campo do código do Claude");
const input = doc.getElementById("ai-claude-login-code");
input.value = "codigo-invalido";
input.dispatchEvent(new win.Event("input", { bubbles: true }));
card("claude").querySelector('[data-ai-action="login-submit"]').click();
await waitFor(
  async () => (await apiRequests()).some(
    (item) => item.method === "POST" && item.path === "/ai/claude/login/code",
  ),
  "POST do código do Claude",
);
win.location.hash = "#/";
await waitFor(() => win.location.hash === "#/", "saiu de ajustes");
await release("/ai/claude/login/code");
await sleep(300);
const beforeReturn = (await apiRequests()).filter(
  (item) => item.method === "GET" && item.path === "/ai/claude/login",
).length;
win.location.hash = "#/configuracoes";
await waitFor(
  async () => (await apiRequests()).filter(
    (item) => item.method === "GET" && item.path === "/ai/claude/login",
  ).length > beforeReturn,
  "releitura do login ao voltar para ajustes",
);
await sleep(200);
await waitFor(() => doc.getElementById("ai-claude-login-code"), "volta para ajustes");
const finalInput = doc.getElementById("ai-claude-login-code");
const finalBtn = card("claude").querySelector('[data-ai-action="login-submit"]');
return {
  input_disabled: finalInput ? finalInput.disabled : null,
  button_disabled: finalBtn ? finalBtn.disabled : null,
  button_text: finalBtn ? finalBtn.textContent : null,
};
"""


def test_claude_code_leave_during_post_does_not_return_locked(browser: Path) -> None:
    """PR #261 review: sair de Ajustes com POST em voo não deixa o cartão travado ao voltar."""
    config = {
        "ai": ai_state(claude_can_login=True),
        "hold": ["/ai/claude/login/code"],
        "failures": [
            {
                "method": "POST",
                "path": "/ai/claude/login/code",
                "status": 422,
                "code": "validation_error",
                "message": "Corpo inválido.",
            },
        ],
    }
    spec = {"config": config, "viewport": VIEWPORT}
    script = CLAUDE_LEAVE_422_JS.replace("__SPEC__", json.dumps(spec))
    with browser_harness(browser) as harness:
        harness.api = LoginMockApi()
        got = harness.run(script, timeout=60)
    assert got["input_disabled"] is False, got
    assert got["button_disabled"] is False, got
    assert got["button_text"] == "Enviar", got
