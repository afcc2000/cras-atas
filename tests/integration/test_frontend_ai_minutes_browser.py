"""F2 no navegador de verdade (plano §4.9 e §5.3, item 3): a tela da ata com a IA ligada.

Os 6 casos da tabela "Gerar de novo e reprocessar" com o Claude e com o ChatGPT, em 390x844 e
1280x800: um diálogo por toque, texto exato e ``force`` só depois do diálogo forte, inclusive no
``409``. Também a resposta ``kept`` com o editor aberto, o plano B, a queda de conexão durante a
geração, a reunião aberta pelo link antes do ``/health`` e o formulário de importar.

Mesmo servidor e mesma API simulada de ``browser_harness``, sem editar o harness: a subclasse
``AiMockApi`` só acrescenta o motor da ata ao ``minutes/regenerate``. Dados fictícios; nenhuma IA
real, conta ou credencial.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest
from tests.integration.browser_harness import (
    MockApi,
    browser_harness,
    default_health,
    find_browser,
    meeting_detail,
)
from tests.integration.test_frontend_wave4_browser import (
    COMMON_JS,
    DEFAULT_MODE,
    SIMPLE_MINUTES,
    STRONG_REGENERATE,
    simple_all,
    strong_reprocess,
)

from cras_atas.schemas import HealthResponse, MeetingDetailResponse, MinutesRegenerateResponse
from cras_atas.services.ai.settings import AIStateOut

MEETING_ID = "reuniao-ficticia-ia-1"
VIEWPORTS = {"celular 390x844": (390, 844), "desktop 1280x800": (1280, 800)}
CASES_PER_OPENING = 3
REGENERATED_AT = "2026-12-01T10:05:00Z"
PROVIDERS = {
    "claude": {"name": "Claude", "company": "Anthropic"},
    "chatgpt": {"name": "ChatGPT", "company": "OpenAI"},
}
AI_IDS = tuple(PROVIDERS)

REPROCESS_BUTTON = {"selector": "#btn-reprocess-confirm"}
REGENERATE_BUTTON = {"text": "Gerar ata novamente"}
LOCAL_BUTTON = {"text": "Gerar com o motor local"}
ONDA4_ENDING = "A ata atual será substituída e não dá para recuperá-la."
AI_ENDING = "Se a IA falhar, a ata atual fica como está."
LOCAL_ENDING = "A ata será refeita neste PC."
TYPED = "Texto fictício digitado no editor, ainda não salvo."


class AiMockApi(MockApi):
    """``MockApi`` com o motor da ata (§4.7) no ``minutes/regenerate``.

    - ``health.minutes_provider`` diz o motor ativo; ``engine: "local"`` (``T6``) usa o PC;
    - ``ai_regenerate``: ``{id: {"outcome": "kept" | "fallback", "ai_error": código}}``. Sem
      entrada, a IA responde e a ata nova é dela.
    """

    def reset(self, config: dict[str, Any]) -> None:
        super().reset(config)
        with self.lock:
            self.ai_regenerate = copy.deepcopy(config.get("ai_regenerate", {}))

    def _route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        parts = path.strip("/").split("/")
        regenerate = method == "POST" and parts[0] == "meetings" and parts[2:] == [
            "minutes", "regenerate"]
        detail = self.meetings.get(parts[1]) if regenerate and len(parts) > 1 else None
        before = copy.deepcopy(detail["minutes"]) if detail else None
        status, payload = super()._route(method, path, body)
        if detail is None or status != 200:
            return status, payload
        engine = body.get("engine", "active") if isinstance(body, dict) else "active"
        active = self.health.get("minutes_provider")
        plan = self.ai_regenerate.get(parts[1], {})
        minutes = detail["minutes"]
        minutes["updated_at"] = REGENERATED_AT
        if engine == "local" or active not in AI_IDS:
            return 200, {"minutes": minutes, "outcome": "replaced", "ai_error": None}
        if plan.get("outcome") == "kept":
            detail["minutes"] = before
            return 200, {"minutes": before, "outcome": "kept", "ai_error": plan["ai_error"]}
        if plan.get("outcome") == "fallback":
            minutes.update(requested_provider=active, fallback_reason=plan["ai_error"])
            return 200, {"minutes": minutes, "outcome": "replaced", "ai_error": plan["ai_error"]}
        minutes["provider"] = active
        return 200, {"minutes": minutes, "outcome": "replaced", "ai_error": None}


def ai_health(provider: str | None) -> dict[str, Any]:
    if provider is None:
        return default_health()
    return {**default_health(), "minutes_provider": provider, "external_llm_active": True}


def send_notice(provider: str) -> str:
    """``T1``."""
    company = PROVIDERS[provider]["company"]
    return f"O texto desta reunião será enviado à {company} para escrever a ata."


def failure_text(provider: str, reason: str) -> str:
    """``T3``, sem o "Gerada no PC" da frente."""
    return f"O {PROVIDERS[provider]['name']} não respondeu: {reason}"


def dialog(base: dict[str, str], message: str) -> dict[str, str]:
    return {**base, "message": message}


def scenario(provider: str, *, minutes_by: str | None = None, ai: dict[str, str] | None = None,
             conflicts: int = 0, **detail: Any) -> dict[str, Any]:
    item = meeting_detail(MEETING_ID, **detail)
    if minutes_by and item["minutes"]:
        item["minutes"]["provider"] = minutes_by
    config: dict[str, Any] = {"health": ai_health(provider), "meetings": [item]}
    if conflicts:
        config["regenerate_conflicts"] = {MEETING_ID: conflicts}
    if ai:
        config["ai_regenerate"] = {MEETING_ID: ai}
    return config


def case(name: str, config: dict[str, Any], target: dict[str, str], *, mode: str,
         answers: list[str], dialogs: list[dict[str, str]], replace: list[Any],
         prep: tuple[str, ...] = (), **expect: Any) -> dict[str, Any]:
    """``replace``: pedidos esperados, em ordem: ``"reprocess"`` ou o ``force`` do regenerate."""
    return {
        "name": name,
        "config": config,
        "target": target,
        "mode": mode,
        "answers": answers,
        "prep": list(prep),
        "drop": expect.pop("drop", False),
        "expect": {"dialogs": dialogs, "replace": replace, **expect},
    }


def six_cases(provider: str) -> list[dict[str, Any]]:
    """Tabela de §4.9 com a IA ligada, mais o ``409``, o ``T6`` com ata editada e a falha."""
    name = PROVIDERS[provider]["name"]
    t1 = send_notice(provider)
    t5 = (f"Seu texto será substituído por uma ata nova do {name}. Se a IA falhar, seu texto "
          "fica como está.")
    simple = dialog(SIMPLE_MINUTES, f"{SIMPLE_MINUTES['message']} {t1}")
    simple_ai = dialog(SIMPLE_MINUTES,
                       f"{SIMPLE_MINUTES['message'].replace(ONDA4_ENDING, AI_ENDING)} {t1}")
    strong = dialog(STRONG_REGENERATE, f"{t5} {t1}")
    reprocess = simple_all(DEFAULT_MODE)
    strong_all = strong_reprocess(DEFAULT_MODE)
    return [
        case("C1 ata local sem edição, confirma", scenario(provider), REGENERATE_BUTTON,
             mode="touch", answers=["confirm"], dialogs=[simple], replace=[False],
             engines=["active"], origin=f"Gerada por {name} · modelo não registrado", check=True,
             announced=f"Ata gerada novamente pelo {name}.", notice=False, t6=False),
        case("C2 ata de IA sem edição, confirma", scenario(provider, minutes_by=provider),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm"], dialogs=[simple_ai],
             replace=[False], engines=["active"],
             origin=f"Gerada por {name} · modelo não registrado", check=True),
        case("C3 ata editada, confirma", scenario(provider, minutes_by=provider, edited=True),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm"], dialogs=[strong],
             replace=[True], engines=["active"],
             origin=f"Gerada por {name} · modelo não registrado"),
        case("C6 reprocessar com ata de IA, confirma", scenario(provider, minutes_by=provider),
             REPROCESS_BUTTON, mode="touch", answers=["confirm"],
             dialogs=[dialog(reprocess, f"{reprocess['message']} {t1}")], replace=["reprocess"]),
        case("C7 reprocessar ata editada, cancela",
             scenario(provider, minutes_by=provider, edited=True), REPROCESS_BUTTON,
             mode="keyboard", answers=["cancel"],
             dialogs=[dialog(strong_all, f"{strong_all['message']} {t1}")], replace=[],
             focus_on_button=True, unchanged=True),
        case("C8 sem ata, Gerar ata", scenario(provider, minutes=False), {"text": "Gerar ata"},
             mode="touch", answers=[], dialogs=[], replace=[False], engines=["active"],
             notice=True, t6=False, announced=f"Ata gerada novamente pelo {name}."),
        case("C9 409 de outro aparelho, confirma", scenario(provider, conflicts=1),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm", "confirm"],
             dialogs=[simple, strong], replace=[False, True], engines=["active", "active"],
             origin=f"Gerada por {name} · modelo não registrado"),
        case("C11 falha sem ata, Processar novamente",
             scenario(provider, status="failed", minutes=False), {"text": "Processar novamente"},
             mode="touch", answers=[], dialogs=[], replace=["reprocess"], notice=True),
    ]


def kept_cases(provider: str) -> list[dict[str, Any]]:
    """``kept`` e plano B, com e sem o editor aberto, e a queda de conexão (§4.9)."""
    name = PROVIDERS[provider]["name"]
    t1 = send_notice(provider)
    t5 = (f"Seu texto será substituído por uma ata nova do {name}. Se a IA falhar, seu texto "
          "fica como está.")
    strong = dialog(STRONG_REGENERATE, f"{t5} {t1}")
    simple = dialog(SIMPLE_MINUTES, f"{SIMPLE_MINUTES['message']} {t1}")
    simple_ai = dialog(SIMPLE_MINUTES,
                       f"{SIMPLE_MINUTES['message'].replace(ONDA4_ENDING, AI_ENDING)} {t1}")
    timeout = failure_text(provider, "a IA demorou demais.")
    limit = failure_text(provider, "o limite de uso da conta foi atingido.")
    refused = failure_text(provider, "o provedor recusou o pedido.")
    return [
        case("K1 kept com o editor aberto",
             scenario(provider, minutes_by=provider, ai={"outcome": "kept", "ai_error": "timeout"}),
             REGENERATE_BUTTON, mode="keyboard", prep=("edit", "type"), answers=["confirm"],
             dialogs=[strong], replace=[True], editor_open=True, typed_kept=True,
             alert=f"{timeout} A ata atual ficou como está."),
        case("K2 kept com o editor fechado",
             scenario(provider, minutes_by=provider,
                      ai={"outcome": "kept", "ai_error": "usage_limit"}),
             REGENERATE_BUTTON, mode="touch", answers=["confirm"], dialogs=[simple_ai],
             replace=[False], unchanged=True,
             origin=f"Gerada por {name} · modelo não registrado", check=True,
             alert=f"{limit} A ata atual ficou como está."),
        case("K3 plano B com o editor aberto",
             scenario(provider, ai={"outcome": "fallback", "ai_error": "timeout"}),
             REGENERATE_BUTTON, mode="touch", prep=("edit", "type"), answers=["confirm"],
             dialogs=[strong], replace=[True], editor_open=True, typed_kept=True,
             alert=(f"Ata gerada novamente no PC. {timeout} O texto que você digitou continua "
                    "no editor.")),
        case("K4 plano B com o editor fechado",
             scenario(provider, ai={"outcome": "fallback", "ai_error": "refused"}),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm"], dialogs=[simple],
             replace=[False], editor_open=False, origin=f"Gerada no PC. {refused}", check=False,
             announced=f"Ata gerada novamente no PC. {refused}", alert=""),
        case("K5 conexão cai durante a geração", scenario(provider), REGENERATE_BUTTON,
             mode="touch", answers=["confirm"], dialogs=[simple], replace=[False], drop=True,
             origin=f"Gerada por {name} · modelo não registrado", check=True,
             announced=f"Ata gerada novamente pelo {name}.", alert=""),
    ]


RUN_CASES = COMMON_JS + r"""
const CASES = __CASES__;
const REGENERATE = /\/minutes\/regenerate$/;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");

function noticeLines(doc) {
  return [...doc.querySelectorAll("#view-reuniao [data-ai-send-notice]")]
    .filter(visible)
    .map((node) => ({ id: node.id, text: node.textContent }));
}

async function runCase(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.config.meetings[0].meeting.id}`, VIEWPORT);
  const doc = appDocument();
  await step("abriu");
  win.focus();
  try {
    await waitFor(() => meetingScreen(doc), "tela da reunião", 20000);
  } catch (error) {
    const main = doc.getElementById("conteudo");
    const screen = main ? main.textContent.replace(/\s+/g, " ").trim().slice(0, 240) : "";
    const requests = (await apiRequests().catch(() => [])).slice(-8)
      .map((item) => `${item.method} ${item.path}${item.query || ""}`);
    throw new Error(`${error.message}; url=${doc.location.href}; pronto=${doc.readyState}; `
      + `texto=${JSON.stringify(screen)}; pedidos=${requests.join(", ")}`);
  }
  // A linha T1 e o T6 dependem do /health: espera a leitura antes de olhar a tela.
  await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"),
    "/health");
  await quiet();
  for (const step of spec.prep) {
    if (step === "edit") {
      findTarget(doc, { text: "Editar ata" }).click();
      await waitFor(() => doc.querySelector("#btn-save-minutes"), "editor aberto");
    } else if (step === "type") {
      const field = doc.querySelector("#edit-summary");
      field.value = "__TYPED__";
      field.dispatchEvent(new win.Event("input", { bubbles: true }));
    }
  }
  const button = await waitFor(() => {
    const node = findTarget(doc, spec.target);
    return node && !node.disabled && visible(node) ? node : null;
  }, "botão do caso");
  await step("botão pronto");
  const details = button.closest("details");
  if (details) details.open = true;
  await quiet();
  const notices = noticeLines(doc);
  const described = (button.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
  const t6 = findTarget(doc, { text: "Gerar com o motor local" });
  const baseline = (await apiRequests()).length;
  const snapshotOf = (id) => {
    const node = doc.getElementById(id);
    return node ? node.innerHTML : null;
  };
  const before = { entrega: snapshotOf("entrega"), processamento: snapshotOf("processamento") };
  if (spec.drop) {
    // A resposta se perde depois que o PC já refez a ata: o pedido chega e o fetch falha.
    const originalFetch = win.fetch.bind(win);
    win.fetch = async (input, init) => {
      const response = await originalFetch(input, init);
      if (REGENERATE.test(new win.URL(String(input.url || input), win.location.href).pathname)) {
        throw new win.TypeError("Failed to fetch");
      }
      return response;
    };
  }
  const dialog = doc.getElementById("confirm-dialog");
  let opens = 0;
  let wasOpen = dialog.open;
  const observer = new win.MutationObserver(() => {
    if (dialog.open && !wasOpen) opens += 1;
    wasOpen = dialog.open;
  });
  observer.observe(dialog, { attributes: true, attributeFilter: ["open"] });

  if (spec.mode === "touch") {
    if (doc.activeElement && doc.activeElement !== doc.body) doc.activeElement.blur();
  } else {
    button.focus();
  }
  button.click();
  await step("tocou");

  const dialogs = [];
  for (const answer of spec.answers) {
    const opened = await waitFor(() => dialog.open, "diálogo", 2000).catch(() => false);
    if (!opened) break;
    const sent = replaceRequests((await apiRequests()).slice(baseline));
    const cancel = dialog.querySelector("[data-confirm-cancel]");
    dialogs.push({
      title: dialog.querySelector("[data-confirm-title]").textContent,
      message: dialog.querySelector("[data-confirm-message]").textContent,
      ok: dialog.querySelector("[data-confirm-ok]").textContent,
      cancel_focused: doc.activeElement === cancel,
      sent_before: sent.length,
    });
    await step(`diálogo: ${answer}`);
    if (answer === "confirm") {
      dialog.querySelector("[data-confirm-ok]").click();
    } else if (answer === "cancel") {
      cancel.click();
    } else if (typeof dialog.requestClose === "function") {
      dialog.requestClose();
    } else {
      dialog.dispatchEvent(new win.Event("cancel", { cancelable: true }));
    }
    await waitFor(() => !dialog.open, "diálogo fechado", 2000).catch(() => false);
  }
  await step("respondeu");
  const announcer = doc.getElementById("announcer");
  if (spec.drop) {
    // A tela consulta a reunião a cada 5 s depois da queda (§4.9).
    await waitFor(() => announcer.textContent === spec.expect.announced,
      "ata reaberta depois da queda", 12000).catch(() => false);
  }
  await sleep(150);
  await quiet();
  await sleep(100);
  const leftOpen = dialog.open;
  if (leftOpen) dialog.querySelector("[data-confirm-cancel]").click();
  observer.disconnect();
  const items = (await apiRequests()).slice(baseline);
  const alert = doc.getElementById("app-alert");
  const origin = doc.querySelector("#view-reuniao .minutes-origin");
  const field = doc.querySelector("#edit-summary");
  return {
    name: spec.name,
    dialogs,
    dialog_count: opens,
    dialog_left_open: leftOpen,
    replace: replaceRequests(items),
    engines: items
      .filter((item) => item.method === "POST" && REGENERATE.test(item.path))
      .map((item) => (item.body && item.body.engine) || null),
    notices,
    described,
    t6: visible(t6),
    focus_on_button: button.isConnected && doc.activeElement === button,
    editor_open: Boolean(doc.querySelector("#btn-save-minutes")),
    typed_kept: Boolean(field) && field.value === "__TYPED__",
    unchanged: snapshotOf("entrega") === before.entrega
      && snapshotOf("processamento") === before.processamento,
    origin: origin ? origin.textContent : null,
    check: visible(doc.querySelector("#view-reuniao .minutes-check")),
    announced: announcer.textContent,
    alert: visible(alert) ? alert.textContent : "",
  };
}

const results = [];
for (const spec of CASES) {
  try {
    results.push(await runCase(spec));
  } catch (error) {
    results.push({ name: spec.name, error: String((error && error.message) || error) });
  }
}
return results;
""".replace("__TYPED__", TYPED)


@pytest.fixture(scope="module")
def browser() -> Path:
    found = find_browser()
    if found is None:
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI sem Edge nem Chrome: o teste de navegador é obrigatório no CI.")
        pytest.skip("Edge ou Chrome não encontrado neste PC.")
    return found


def _validate(specs: list[dict[str, Any]]) -> None:
    for spec in specs:
        HealthResponse.model_validate(spec["config"]["health"])
        for item in spec["config"]["meetings"]:
            MeetingDetailResponse.model_validate(item)


def _mismatches(where: str, spec: dict[str, Any], got: dict[str, Any], provider: str) -> list[str]:
    where = f"[{where}] {spec['name']}"
    if "error" in got:
        return [f"{where}: roteiro interrompido: {got['error']}"]
    expect = spec["expect"]
    problems = []
    seen = [{key: item[key] for key in ("title", "message", "ok")} for item in got["dialogs"]]
    if seen != expect["dialogs"]:
        problems.append(f"diálogos {json.dumps(seen, ensure_ascii=False)}, "
                        f"esperado {json.dumps(expect['dialogs'], ensure_ascii=False)}")
    if got["dialog_count"] != len(expect["dialogs"]):
        problems.append(f"{got['dialog_count']} diálogo(s) aberto(s) pelo toque, "
                        f"esperado {len(expect['dialogs'])}")
    if got["dialog_left_open"]:
        problems.append("diálogo extra ficou aberto")
    if got["replace"] != expect["replace"]:
        problems.append(f"pedidos de substituição {got['replace']}, esperado {expect['replace']}")
    for index, item in enumerate(got["dialogs"]):
        if not item["cancel_focused"]:
            problems.append(f"diálogo {index + 1} abriu sem foco em Cancelar")
        if item["sent_before"] != index:
            problems.append(f"diálogo {index + 1} abriu depois de {item['sent_before']} pedido(s)")
    # T1 ao lado do botão só sem ata; com ata, ele vai no diálogo (§4.9).
    if "notice" in expect:
        lines = got["notices"]
        if expect["notice"]:
            if not lines or any(line["text"] != send_notice(provider) for line in lines):
                problems.append(f"linhas T1 {lines}")
            elif not set(got["described"]) & {line["id"] for line in lines}:
                problems.append(f"botão sem aria-describedby da linha T1: {got['described']}")
        elif lines:
            problems.append(f"linha T1 visível com ata: {lines}")
    for key in ("engines", "t6", "focus_on_button", "editor_open", "typed_kept", "unchanged",
                "origin", "check", "announced", "alert"):
        if key in expect and got[key] != expect[key]:
            problems.append(f"{key}={got[key]!r}, esperado {expect[key]!r}")
    return [f"{where}: {problem}" for problem in problems]


def _viewport(width: int, height: int) -> str:
    return json.dumps({"width": width, "height": height})


def _run_cases(browser: Path, build: Any) -> tuple[int, list[str]]:
    failures: list[str] = []
    ran = 0
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for provider in AI_IDS:
            specs_all = build(provider)
            _validate(specs_all)
            for viewport, (width, height) in VIEWPORTS.items():
                for start in range(0, len(specs_all), CASES_PER_OPENING):
                    specs = specs_all[start:start + CASES_PER_OPENING]
                    script = (RUN_CASES
                              .replace("__VIEWPORT__", _viewport(width, height))
                              .replace("__CASES__", json.dumps(specs)))
                    results = harness.run(script, timeout=45)
                    assert [item["name"] for item in results] == [spec["name"] for spec in specs]
                    for spec, got in zip(specs, results, strict=True):
                        ran += 1
                        failures.extend(_mismatches(f"{provider} {viewport}", spec, got, provider))
    return ran, failures


def test_mock_regenerate_matches_the_contract() -> None:
    """A subclasse responde no formato de ``MinutesRegenerateResponse`` nos 4 caminhos."""
    api = AiMockApi()
    path = f"/meetings/{MEETING_ID}/minutes/regenerate"
    for ai, engine, outcome, provider in (
        (None, "active", "replaced", "claude"),
        (None, "local", "replaced", "local_extractive"),
        ({"outcome": "kept", "ai_error": "timeout"}, "active", "kept", "chatgpt"),
        ({"outcome": "fallback", "ai_error": "refused"}, "active", "replaced", "local_extractive"),
    ):
        api.reset(scenario("chatgpt" if outcome == "kept" else "claude", ai=ai,
                           minutes_by="chatgpt" if outcome == "kept" else None))
        status, payload = api.handle("POST", path, "", {"force": False, "engine": engine})
        assert status == 200
        parsed = MinutesRegenerateResponse.model_validate(payload)
        assert parsed.outcome == outcome
        assert parsed.minutes.provider == provider


def test_six_cases_open_one_dialog_with_the_right_text(browser: Path) -> None:
    """CA-ATA-07 e CA-ATA-13: os 6 casos de §4.9 com Claude e ChatGPT, no celular e no desktop."""
    ran, failures = _run_cases(browser, six_cases)
    assert ran == len(AI_IDS) * len(VIEWPORTS) * len(six_cases("claude"))
    assert not failures, "\n".join(failures)


def test_kept_minutes_leave_the_open_editor_alone(browser: Path) -> None:
    """CA-ATA-06 e CA-ATA-07: ``kept``, plano B e queda de conexão, com e sem o editor aberto."""
    ran, failures = _run_cases(browser, kept_cases)
    assert ran == len(AI_IDS) * len(VIEWPORTS) * len(kept_cases("claude"))
    assert not failures, "\n".join(failures)


# --- Tela desenhada antes do /health e formulário de importar ----------------------------------

LATE_HEALTH_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const describedBy = (node, id) => (node.getAttribute("aria-describedby") || "").split(/\s+/)
  .includes(id);
const healthSeen = async () => (await apiRequests())
  .filter((item) => item.path === "/health").length;
const out = { name: SPEC.provider };

// 1. Reunião sem ata aberta pelo link, /health retido: a linha T1 nasce oculta.
await step("sem ata: configura");
await configure({ health: SPEC.health, meetings: [SPEC.without], hold: ["/health"] });
let win = await openApp(`#/reuniao/${SPEC.without.meeting.id}`, VIEWPORT);
let doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc), "tela sem ata");
await waitFor(async () => (await healthSeen()) > 0, "/health retido");
const generate = await waitFor(() => findTarget(doc, { text: "Gerar ata" }), "botão Gerar ata");
const line = () => doc.getElementById("ai-send-notice-delivery");
out.before_line = visible(line());
out.before_described = describedBy(generate, "ai-send-notice-delivery");
await release("/health");
await waitFor(() => visible(line()), "linha T1 depois do /health", 5000).catch(() => false);
out.after_line = visible(line()) ? line().textContent : null;
out.after_described = describedBy(findTarget(doc, { text: "Gerar ata" }),
  "ai-send-notice-delivery");

// 2. Reunião com ata, /health retido: T6 oculto; o toque espera o /health e o diálogo traz T1.
await step("com ata: configura");
await configure({ health: SPEC.health, meetings: [SPEC.with], hold: ["/health"] });
win = await openApp(`#/reuniao/${SPEC.with.meeting.id}`, VIEWPORT);
doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc), "tela com ata");
await waitFor(async () => (await healthSeen()) > 0, "/health retido");
const t6 = () => findTarget(doc, { text: "Gerar com o motor local" });
out.before_t6 = visible(t6());
const dialog = doc.getElementById("confirm-dialog");
let opens = 0;
let wasOpen = dialog.open;
const observer = new win.MutationObserver(() => {
  if (dialog.open && !wasOpen) opens += 1;
  wasOpen = dialog.open;
});
observer.observe(dialog, { attributes: true, attributeFilter: ["open"] });
await pressButton(doc, { text: "Gerar ata novamente" });
await sleep(400);
out.dialog_before_health = dialog.open;
await release("/health");
await waitFor(() => dialog.open, "diálogo depois do /health", 5000).catch(() => false);
out.dialog = dialog.open ? {
  title: dialog.querySelector("[data-confirm-title]").textContent,
  message: dialog.querySelector("[data-confirm-message]").textContent,
  ok: dialog.querySelector("[data-confirm-ok]").textContent,
} : null;
if (dialog.open) dialog.querySelector("[data-confirm-cancel]").click();
await sleep(150);
await quiet();
observer.disconnect();
out.dialog_count = opens;
out.after_t6 = visible(t6());
out.replace = replaceRequests(await apiRequests());

// 3. Gravar pelo link, /health retido: linha do importar, consentimento, Privacidade e rodapé.
await step("gravar: configura");
await configure({ health: SPEC.health, meetings: [], hold: ["/health"] });
win = await openApp("#/gravar", VIEWPORT);
doc = appDocument();
await waitFor(async () => (await healthSeen()) > 0, "/health retido");
const importLine = doc.getElementById("import-ai-notice");
out.import_before = visible(importLine)
  || describedBy(doc.getElementById("btn-import"), "import-ai-notice");
await release("/health");
await waitFor(() => visible(importLine), "linha do importar", 5000).catch(() => false);
out.import_after = visible(importLine) ? importLine.textContent : null;
out.import_described = describedBy(doc.getElementById("btn-import"), "import-ai-notice");
out.consent = doc.getElementById("consent-ai-notice").textContent;
out.consent_described = describedBy(doc.getElementById("consent-dialog"), "consent-ai-notice");
out.privacy = doc.getElementById("privacy-intro").textContent;
out.footer = doc.getElementById("site-footer-text").textContent;
return out;
"""


def test_notice_appears_when_health_arrives_after_the_screen(browser: Path) -> None:
    """CA-ATA-13: aberta pelo link antes do ``/health``, a tela mostra ``T1`` e ``T6`` depois."""
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for provider in AI_IDS:
            name = PROVIDERS[provider]["name"]
            company = PROVIDERS[provider]["company"]
            t1 = send_notice(provider)
            spec = {
                "provider": provider,
                "health": ai_health(provider),
                "without": meeting_detail(MEETING_ID, minutes=False),
                "with": meeting_detail("reuniao-ficticia-ia-2"),
            }
            HealthResponse.model_validate(spec["health"])
            for viewport, (width, height) in VIEWPORTS.items():
                script = (LATE_HEALTH_JS
                          .replace("__VIEWPORT__", _viewport(width, height))
                          .replace("__SPEC__", json.dumps(spec)))
                got = harness.run(script, timeout=45)
                expected = {
                    "name": provider,
                    "before_line": False,
                    "before_described": False,
                    "after_line": t1,
                    "after_described": True,
                    "before_t6": False,
                    "dialog_before_health": False,
                    "dialog": {**SIMPLE_MINUTES, "message": f"{SIMPLE_MINUTES['message']} {t1}"},
                    "dialog_count": 1,
                    "after_t6": False,
                    "replace": [],
                    "import_before": False,
                    "import_after": t1,
                    "import_described": True,
                    "consent": t1,
                    "consent_described": True,
                    "privacy": (
                        "O cras.atas processa as reuniões no seu PC. A ata com IA está ligada: o "
                        f"texto de cada reunião vai para a {company} para escrever a ata. O áudio "
                        "nunca sai do PC."
                    ),
                    "footer": (f"Áudio e transcrição no seu PC · Ata escrita pelo {name} · "
                               "Exclusão definitiva disponível no Histórico"),
                }
                for key, value in expected.items():
                    if got.get(key) != value:
                        failures.append(f"[{provider} {viewport}] {key}={got.get(key)!r}, "
                                        f"esperado {value!r}")
    assert not failures, "\n".join(failures)


SWITCH_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const healthSeen = async () => (await apiRequests())
  .filter((item) => item.path === "/health").length;
const titleOf = (doc) => {
  const node = doc.querySelector("[data-meeting-title]");
  return node ? node.textContent.trim() : null;
};

// Reunião A aberta pelo link com o /health retido; o toque em "Reprocessar reunião" espera o
// /health; a pessoa vai para a B; o /health chega.
await step("configura");
await configure({ health: SPEC.health, meetings: [SPEC.a, SPEC.b], hold: ["/health"] });
const win = await openApp(`#/reuniao/${SPEC.a.meeting.id}`, VIEWPORT);
const doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc) && titleOf(doc) === SPEC.a.meeting.title, "tela da A");
await waitFor(async () => (await healthSeen()) > 0, "/health retido");
const dialog = doc.getElementById("confirm-dialog");
let opens = 0;
let wasOpen = dialog.open;
const observer = new win.MutationObserver(() => {
  if (dialog.open && !wasOpen) opens += 1;
  wasOpen = dialog.open;
});
observer.observe(dialog, { attributes: true, attributeFilter: ["open"] });
await pressButton(doc, { selector: "#btn-reprocess-confirm" });
await sleep(300);
const out = { dialog_before_health: dialog.open };
win.location.hash = `#/reuniao/${SPEC.b.meeting.id}`;
await waitFor(() => meetingScreen(doc) && titleOf(doc) === SPEC.b.meeting.title, "tela da B");
await step("na B");
await release("/health");
await waitFor(() => dialog.open, "diálogo depois do /health", 1500).catch(() => false);
out.dialog_title = dialog.open ? dialog.querySelector("[data-confirm-title]").textContent : null;
// Quem vê um diálogo sobre a B e confirma: o pedido que sair daqui é o que importa.
if (dialog.open) dialog.querySelector("[data-confirm-ok]").click();
await sleep(150);
await quiet();
observer.disconnect();
out.dialog_count = opens;
out.dialog_open = dialog.open;
out.reprocess = (await apiRequests())
  .filter((item) => item.method === "POST" && item.path.endsWith("/reprocess"))
  .map((item) => item.path);
out.hash = win.location.hash;
out.title = titleOf(doc);
return out;
"""


@pytest.mark.parametrize("edited", [False, True], ids=["ata", "ata editada"])
def test_reprocess_waiting_for_health_stays_with_its_meeting(browser: Path, edited: bool) -> None:
    """P1 do QA no PR #159: o toque em reprocessar da A que espera o ``/health`` não abre
    diálogo sobre a B nem envia ``/reprocess`` depois que a pessoa troca de reunião."""
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for provider in AI_IDS:
            spec = {
                "health": ai_health(provider),
                "a": meeting_detail(MEETING_ID, title="Reunião fictícia A", edited=edited),
                "b": meeting_detail("reuniao-ficticia-ia-b", title="Reunião fictícia B"),
            }
            HealthResponse.model_validate(spec["health"])
            for item in (spec["a"], spec["b"]):
                MeetingDetailResponse.model_validate(item)
            for viewport, (width, height) in VIEWPORTS.items():
                script = (SWITCH_JS
                          .replace("__VIEWPORT__", _viewport(width, height))
                          .replace("__SPEC__", json.dumps(spec)))
                got = harness.run(script, timeout=45)
                expected = {
                    "dialog_before_health": False,
                    "dialog_title": None,
                    "dialog_count": 0,
                    "dialog_open": False,
                    "reprocess": [],
                    "hash": "#/reuniao/reuniao-ficticia-ia-b",
                    "title": "Reunião fictícia B",
                }
                for key, value in expected.items():
                    if got.get(key) != value:
                        failures.append(f"[{provider} {viewport}] {key}={got.get(key)!r}, "
                                        f"esperado {value!r}")
    assert not failures, "\n".join(failures)


# --- Toque sem ata antes do /health (Important 1 do review do PR #159) --------------------------

TAP_AGAIN = "Confira o aviso de envio e toque de novo."
HEALTH_FAILURE = {"method": "GET", "path": "/health", "status": 503, "code": "http_error",
                  "message": "Falha simulada do /health."}
NO_MINUTES_TARGETS = {
    "Gerar ata": ({"minutes": False}, {"text": "Gerar ata"}, "ai-send-notice-delivery"),
    "Reprocessar": ({"minutes": False}, REPROCESS_BUTTON, "ai-send-notice-reprocess"),
    "Processar novamente": ({"status": "failed", "minutes": False},
                            {"text": "Processar novamente"}, "ai-send-notice-processing"),
}

NO_AI_NOTICE = "Sem IA conectada: você terá só a transcrição, sem ata."

NO_MINUTES_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const sends = async () => replaceRequests(await apiRequests()).length;
await step(`${SPEC.name}: configura`);
await configure(SPEC.config);
const win = await openApp(`#/reuniao/${SPEC.config.meetings[0].meeting.id}`, VIEWPORT);
const doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc), "tela da reunião");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
if (!SPEC.held) await quiet();
const button = await waitFor(() => {
  const node = findTarget(doc, SPEC.target);
  return node && !node.disabled ? node : null;
}, "botão do caso");
const details = button.closest("details");
if (details) details.open = true;
const line = () => doc.getElementById(SPEC.line);
const alert = doc.getElementById("app-alert");
// Toque no celular: o botão não recebe foco pelo toque (Safari no iPhone).
const touch = () => {
  if (doc.activeElement && doc.activeElement !== doc.body) doc.activeElement.blur();
  button.click();
};
const out = { line_at_tap: visible(line()) ? line().textContent : "" };
touch();
await step("1º toque");
await sleep(300);
out.sent_while_held = await sends();
if (SPEC.held) await release("/health");
await sleep(200);
await quiet();
out.first = {
  sent: await sends(),
  line: visible(line()) ? line().textContent : "",
  described: (button.getAttribute("aria-describedby") || "").split(/\s+/).includes(SPEC.line),
  alert: visible(alert) ? alert.textContent : "",
  focus_on_button: button.isConnected && doc.activeElement === button,
};
if (button.isConnected && !button.disabled) {
  touch();
  await step("2º toque");
  await waitFor(async () => (await sends()) > out.first.sent, "envio", 3000).catch(() => false);
  await sleep(200);
  await quiet();
}
out.second = { sent: await sends(), alert: visible(alert) ? alert.textContent : "" };
return out;
"""


def _no_minutes_expected(provider: str | None, mode: str) -> dict[str, Any]:
    if mode == "falha":
        failed = {"sent": 0, "line": "", "described": False, "alert": HEALTH_FAILURE["message"]}
        return {"sent_while_held": 0, "first": failed,
                "second": {"sent": 0, "alert": HEALTH_FAILURE["message"]}}
    if provider is None:
        # IA desligada: 1 toque envia, como na Onda 4; nenhuma linha nem pedido de novo toque.
        return {"line_at_tap": "", "sent_while_held": 0,
                "first": {"sent": 1, "line": "", "described": False, "alert": ""},
                "second": {"sent": 1, "alert": ""}}
    return {
        "line_at_tap": "",
        "sent_while_held": 0,
        "first": {"sent": 0, "line": send_notice(provider), "described": True,
                  "alert": TAP_AGAIN, "focus_on_button": True},
        "second": {"sent": 1, "alert": ""},
    }


@pytest.mark.parametrize("target", list(NO_MINUTES_TARGETS))
def test_no_minutes_tap_before_health_shows_notice_first(browser: Path, target: str) -> None:
    """Important 1 do review do PR #159 (RF-13, §4.9): sem ata não há diálogo; o toque feito
    com o ``/health`` retido e a IA ligada não envia, mostra o ``T1`` ao lado do botão, pede
    outro toque e deixa o foco no botão. IA desligada: 1 toque, como hoje. ``/health`` com
    falha: não envia e mostra o erro."""
    detail, button, line = NO_MINUTES_TARGETS[target]
    runs: list[tuple[str | None, str, str]] = [
        (provider, "retido", viewport) for provider in AI_IDS for viewport in VIEWPORTS]
    first_viewport = next(iter(VIEWPORTS))
    runs += [(None, "retido", first_viewport), ("claude", "falha", first_viewport)]
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for provider, mode, viewport in runs:
            config: dict[str, Any] = {
                "health": ai_health(provider),
                "meetings": [meeting_detail(MEETING_ID, **detail)],
            }
            if mode == "retido":
                config["hold"] = ["/health"]
            else:
                config["failures"] = [HEALTH_FAILURE]
            HealthResponse.model_validate(config["health"])
            MeetingDetailResponse.model_validate(config["meetings"][0])
            spec = {"name": f"{target} {provider} {mode}", "config": config, "target": button,
                    "line": line, "held": mode == "retido"}
            width, height = VIEWPORTS[viewport]
            script = (NO_MINUTES_JS
                      .replace("__VIEWPORT__", _viewport(width, height))
                      .replace("__SPEC__", json.dumps(spec)))
            got = harness.run(script, timeout=45)
            for key, value in _no_minutes_expected(provider, mode).items():
                seen = got.get(key)
                if isinstance(value, dict) and isinstance(seen, dict):
                    seen = {item: seen.get(item) for item in value}
                if seen != value:
                    failures.append(f"[{provider} {mode} {viewport}] {key}={seen!r}, "
                                    f"esperado {value!r}")
    assert not failures, "\n".join(failures)


# --- Consentimento e envio da gravação (Important 2 do review do PR #159) ----------------------

RECORDING_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const creates = async () => (await apiRequests())
  .filter((item) => item.method === "POST" && item.path === "/meetings").length;
await step(`${SPEC.name}: configura`);
await configure(SPEC.config);
const win = await openApp("#/gravar", VIEWPORT);
const doc = appDocument();
win.focus();
const record = await waitFor(() => {
  const node = doc.getElementById("btn-record");
  return node && !node.disabled && visible(node) ? node : null;
}, "botão de gravar");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");

// Microfone e gravador simulados: nenhum áudio real; a hora de cada pedido de microfone fica
// registrada para provar que nada espera a rede entre o toque e o pedido (Safari no iPhone).
const mic = [];
class FakeRecorder extends win.EventTarget {
  constructor() {
    super();
    this.mimeType = "audio/webm";
    this.state = "inactive";
  }
  static isTypeSupported(type) { return type.startsWith("audio/webm"); }
  start() { this.state = "recording"; }
  pause() { this.state = "paused"; }
  resume() { this.state = "recording"; }
  stop() {
    this.state = "inactive";
    const chunk = new win.Event("dataavailable");
    chunk.data = new win.Blob([new Uint8Array(256)], { type: "audio/webm" });
    this.dispatchEvent(chunk);
    this.dispatchEvent(new win.Event("stop"));
  }
}
Object.defineProperty(win, "MediaRecorder", { configurable: true, writable: true,
  value: FakeRecorder });
Object.defineProperty(win.navigator, "mediaDevices", { configurable: true, value: {
  getUserMedia: async () => { mic.push(performance.now()); return new win.MediaStream(); },
} });

const dialog = doc.getElementById("consent-dialog");
const check = doc.getElementById("consent-check");
const start = doc.getElementById("consent-start");
const notice = doc.getElementById("consent-ai-notice");
const box = doc.getElementById("upload-retry");
const retry = doc.getElementById("btn-retry-upload");
const out = {};
if (doc.activeElement && doc.activeElement !== doc.body) doc.activeElement.blur();
record.click();
await step("Gravar");
await sleep(150);
out.dialog_at_once = dialog.open;
check.click();
await sleep(150);
out.start_disabled_while_waiting = start.disabled;
if (SPEC.release === "consent") await release("/health");
out.start_enabled = await waitFor(() => !start.disabled, "confirmar liberado", SPEC.wait_ms)
  .then(() => true, () => false);
out.consent_notice = visible(notice) ? notice.textContent : "";
const before = mic.length;
start.click();
await step("confirmou");
await sleep(0);
out.mic_before_next_task = mic.length - before;
await waitFor(() => visible(doc.getElementById("btn-stop")), "gravando", 3000)
  .catch(() => false);
if (SPEC.release === "recording") await release("/health");
if (SPEC.during) await configure(SPEC.during);
await sleep(400);
await quiet();

const snapshot = async () => {
  const message = visible(box) ? doc.getElementById("upload-retry-message").textContent : "";
  return {
    creates: await creates(),
    has_t1: Boolean(SPEC.t1) && message.includes(SPEC.t1),
    has_failure: message.includes(SPEC.failure),
    retry_focused: doc.activeElement === retry && visible(retry),
  };
};
const settle = async (count) => {
  await waitFor(async () => visible(box) || (await creates()) > count, "envio ou aviso", 6000)
    .catch(() => false);
  await sleep(300);
  await quiet();
};
doc.getElementById("btn-stop").click();
await step("encerrou");
await settle(0);
out.after_stop = await snapshot();
out.retries = [];
for (const item of SPEC.retries) {
  if (item.configure) await configure(item.configure);
  const count = await creates();
  retry.click();
  await step("tentar de novo");
  await sleep(100);
  await settle(count);
  out.retries.push(await snapshot());
}
return out;
"""

RECORDING_MODES = ("retido", "lento", "falha", "mudou")


def _recording_spec(provider: str | None, mode: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Roteiro e resultado esperado de cada modo. ``provider`` é a IA de quando a pessoa encerra
    a gravação; ``None`` é a IA desligada."""
    t1 = send_notice(provider) if provider else ""
    health = ai_health(provider)
    spec: dict[str, Any] = {"name": f"{provider} {mode}", "t1": t1,
                            "failure": HEALTH_FAILURE["message"], "release": None,
                            "wait_ms": 2000, "during": None, "retries": []}
    asks_tap = {"creates": 0, "has_t1": True, "has_failure": False, "retry_focused": True}
    sent = {"creates": 1, "has_t1": False}
    expected: dict[str, Any] = {"dialog_at_once": True, "start_enabled": True,
                                "mic_before_next_task": 1, "consent_notice": ""}
    if mode == "retido":
        # /health responde com o diálogo aberto: o confirmar só libera depois, com o T1 na tela.
        spec.update(config={"health": health, "meetings": [], "hold": ["/health"]},
                    release="consent")
        expected.update(start_disabled_while_waiting=True,
                        consent_notice=t1 or NO_AI_NOTICE, after_stop=sent,
                        retries=[])
    elif mode == "lento":
        # /health não responde: o confirmar libera sozinho depois do limite; a gravação segue e
        # o envio relê o motor. IA ligada sem T1 no consentimento: não envia sozinho.
        spec.update(config={"health": health, "meetings": [], "hold": ["/health"]},
                    release="recording", wait_ms=8000)
        expected.update(start_disabled_while_waiting=True,
                        after_stop=asks_tap if provider else sent,
                        retries=[sent] if provider else [])
        spec["retries"] = [{}] if provider else []
    elif mode == "falha":
        # /health com erro: a gravação não trava; o envio relê, falha e guarda o áudio. Com o
        # PC de volta e a IA ligada, mostra o T1 e pede outro toque; o toque seguinte envia.
        spec.update(config={"health": health, "meetings": [], "failures": [HEALTH_FAILURE]})
        expected["after_stop"] = {"creates": 0, "has_t1": False, "has_failure": True,
                                  "retry_focused": True}
        healthy = {"health": health, "meetings": []}
        if provider:
            spec["retries"] = [{"configure": healthy}, {}]
            expected["retries"] = [asks_tap, sent]
        else:
            spec["retries"] = [{"configure": healthy}]
            expected["retries"] = [sent]
    else:
        # Motor trocado entre o consentimento (IA desligada) e o envio (IA ligada).
        spec.update(config={"health": ai_health(None), "meetings": []},
                    during={"health": health, "meetings": []})
        expected.update(consent_notice=NO_AI_NOTICE,
                        after_stop=asks_tap if provider else sent,
                        retries=[sent] if provider else [])
        spec["retries"] = [{}] if provider else []
    return spec, expected


@pytest.mark.parametrize("mode", RECORDING_MODES)
def test_recording_never_sends_text_to_ai_without_notice(browser: Path, mode: str) -> None:
    """Important 2 do review do PR #159 (RF-13, §4.9): o consentimento abre na hora, o confirmar
    só libera depois do ``/health`` (ou do limite, se ele falha ou demora) e nada espera a rede
    entre o toque e o pedido de microfone. O envio relê o motor: IA ligada sem ``T1`` no
    consentimento não envia sozinho; mostra o ``T1``, guarda o áudio e o toque seguinte envia."""
    viewport = next(iter(VIEWPORTS))
    width, height = VIEWPORTS[viewport]
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for provider in (*AI_IDS, None):
            spec, expected = _recording_spec(provider, mode)
            HealthResponse.model_validate(spec["config"]["health"])
            script = (RECORDING_JS
                      .replace("__VIEWPORT__", _viewport(width, height))
                      .replace("__SPEC__", json.dumps(spec)))
            got = harness.run(script, timeout=60)
            for key, value in expected.items():
                seen = got.get(key)
                if isinstance(value, dict) and isinstance(seen, dict):
                    seen = {item: seen.get(item) for item in value}
                if isinstance(value, list) and isinstance(seen, list):
                    seen = [{item: done.get(item) for item in want}
                            for want, done in zip(value, seen, strict=False)] + seen[len(value):]
                if seen != value:
                    failures.append(f"[{provider} {mode}] {key}={seen!r}, esperado {value!r}")
    assert not failures, "\n".join(failures)


# --- 409 com queda de conexão no segundo envio (Nit 1 do review do PR #159) -------------------

CONFLICT_DROP_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp(`#/reuniao/${SPEC.config.meetings[0].meeting.id}`, VIEWPORT);
const doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc), "tela da reunião");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await quiet();
// A ata foi editada em outro aparelho: o PC tem a ata editada; esta tela, a anterior.
await configure(SPEC.server);
// A conexão cai no segundo envio, antes de chegar ao PC: a ata do PC não muda.
const originalFetch = win.fetch.bind(win);
win.fetch = async (input, init) => {
  const path = new win.URL(String(input.url || input), win.location.href).pathname;
  if (/\/minutes\/regenerate$/.test(path) && String(init && init.body).includes('"force":true')) {
    throw new win.TypeError("Failed to fetch");
  }
  return originalFetch(input, init);
};
const dialog = doc.getElementById("confirm-dialog");
const announcer = doc.getElementById("announcer");
await pressButton(doc, { text: "Gerar ata novamente" });
let dialogs = 0;
for (let index = 0; index < 2; index += 1) {
  const opened = await waitFor(() => dialog.open, "diálogo", 3000).then(() => true, () => false);
  if (!opened) break;
  dialogs += 1;
  dialog.querySelector("[data-confirm-ok]").click();
  await waitFor(() => !dialog.open, "diálogo fechado", 2000).catch(() => false);
}
await step("esperando a consulta da reunião");
// A primeira consulta depois da queda sai em 5 s.
await sleep(7000);
return {
  dialogs,
  replace: replaceRequests(await apiRequests()),
  announced: announcer.textContent,
};
"""


def test_conflict_then_drop_compares_with_the_server_minutes(browser: Path) -> None:
    """Nit 1 do review do PR #159: depois do ``409 minutes_edited``, a ata de referência da
    queda de conexão é a do PC (relida antes do segundo envio), não a da tela. A ata do PC não
    mudou: a tela não anuncia "Ata gerada novamente"."""
    shown = meeting_detail(MEETING_ID)
    server = meeting_detail(MEETING_ID, edited=True)
    for item in (shown, server):
        MeetingDetailResponse.model_validate(item)
    health = ai_health("claude")
    spec = {"config": {"health": health, "meetings": [shown]},
            "server": {"health": health, "meetings": [server]}}
    width, height = next(iter(VIEWPORTS.values()))
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        script = (CONFLICT_DROP_JS
                  .replace("__VIEWPORT__", _viewport(width, height))
                  .replace("__SPEC__", json.dumps(spec)))
        got = harness.run(script, timeout=45)
    assert got["dialogs"] == 2
    assert got["replace"] == [False]
    assert "Ata gerada" not in got["announced"], got


CONFLICT_SWITCH_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp(`#/reuniao/${SPEC.a.meeting.id}`, VIEWPORT);
const doc = appDocument();
win.focus();
await waitFor(() => meetingScreen(doc), "tela da A");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await quiet();
let releaseRead;
let readStarted;
const reading = new Promise((resolve) => { readStarted = resolve; });
const held = new Promise((resolve) => { releaseRead = resolve; });
const originalFetch = win.fetch.bind(win);
win.fetch = async (input, init) => {
  const url = new win.URL(String(input.url || input), win.location.href);
  const isRead = !init || !init.method || init.method === "GET";
  const pathA = `/api/v1/meetings/${SPEC.a.meeting.id}`;
  if (url.pathname === pathA && isRead && !win.__heldConflictRead) {
    win.__heldConflictRead = true;
    readStarted();
    await held;
  }
  return originalFetch(input, init);
};
await pressButton(doc, { text: "Gerar ata novamente" });
const dialog = doc.getElementById("confirm-dialog");
await waitFor(() => dialog.open, "confirmação simples");
dialog.querySelector("[data-confirm-ok]").click();
await waitFor(() => dialog.open, "confirmação forte");
dialog.querySelector("[data-confirm-ok]").click();
await reading;
win.location.hash = `#/reuniao/${SPEC.b.meeting.id}`;
await waitFor(() => meetingScreen(doc)
  && doc.querySelector("[data-meeting-title]")?.textContent.trim() === SPEC.b.meeting.title,
"tela da B");
releaseRead();
await sleep(250);
await quiet();
return {
  title: doc.querySelector("[data-meeting-title]")?.textContent.trim(),
  posts: (await apiRequests()).filter((item) =>
    item.method === "POST" && item.path.endsWith("/minutes/regenerate")),
};
"""


def test_conflict_re_read_stops_if_meeting_changed(browser: Path) -> None:
    """A troca de reunião durante a releitura pós-409 impede o segundo POST."""
    a = meeting_detail(MEETING_ID, title="Reunião fictícia A")
    b = meeting_detail("reuniao-ficticia-ia-b", title="Reunião fictícia B")
    health = ai_health("claude")
    spec = {"a": a, "b": b, "config": {"health": health, "meetings": [a, b],
                                        "regenerate_conflicts": {MEETING_ID: 1}}}
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        width, height = next(iter(VIEWPORTS.values()))
        script = (CONFLICT_SWITCH_JS.replace("__VIEWPORT__", _viewport(width, height))
                  .replace("__SPEC__", json.dumps(spec)))
        got = harness.run(script, timeout=45)
    assert got["title"] == b["meeting"]["title"]
    assert len(got["posts"]) == 1, got
    assert got["posts"][0]["body"].get("force") is False, got


IMPORT_JS = r"""
const VIEWPORT = __VIEWPORT__;
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const creates = async () => (await apiRequests())
  .filter((item) => item.method === "POST" && item.path === "/meetings").length;
await step("configura antes");
await configure({ health: SPEC.before, meetings: [] });
await step("abre");
const win = await openApp("#/gravar", VIEWPORT);
const doc = appDocument();
await step("abriu");
await waitFor(() => doc.getElementById("btn-import"), "formulário");
await step("formulário");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await step("health inicial");
const input = doc.getElementById("import-file");
const transfer = new win.DataTransfer();
transfer.items.add(new win.File([new Uint8Array(64)], "reuniao-ficticia.wav",
  { type: "audio/wav" }));
input.files = transfer.files;
input.dispatchEvent(new win.Event("change", { bubbles: true }));
await sleep(300);
const line = doc.getElementById("import-ai-notice");
const status = doc.getElementById("import-status");
const button = doc.getElementById("btn-import");
const out = { line_at_start: visible(line) ? line.textContent : "" };
// A IA é ligada em outro aparelho com o formulário aberto e o arquivo escolhido.
await step("configura depois");
await configure({ health: SPEC.after, meetings: [] });
button.click();
await step("tocou 1");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await step("health depois");
await sleep(400);
out.first = {
  creates: await creates(),
  status: status.textContent,
  line: visible(line) ? line.textContent : "",
  described: (button.getAttribute("aria-describedby") || "").includes("import-ai-notice"),
  file_kept: Boolean(input.files && input.files.length === 1),
};
button.click();
await step("tocou 2");
await waitFor(async () => (await creates()) > 0, "envio", 4000).catch(() => false);
await step("fim");
await sleep(200);
out.second = { creates: await creates() };
return out;
"""


@pytest.mark.parametrize(("before", "after"), [
    (None, "claude"),
    (None, "chatgpt"),
    ("claude", None),
    (None, None),
])
def test_import_form_warns_before_upload(browser: Path, before: str | None,
                                         after: str | None) -> None:
    """CA-ATA-13: a linha aparece antes do envio; com a IA desligada, nada muda e envia."""
    spec = {"before": ai_health(before), "after": ai_health(after)}
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = AiMockApi()
        for viewport, (width, height) in VIEWPORTS.items():
            script = (IMPORT_JS
                      .replace("__VIEWPORT__", _viewport(width, height))
                      .replace("__SPEC__", json.dumps(spec)))
            got = harness.run(script, timeout=45)
            if after is not None:
                expected_first = {
                    "creates": 0,
                    "status": "Confira o aviso de envio e toque de novo.",
                    "line": send_notice(after),
                    "described": True,
                    "file_kept": True,
                }
            elif before is not None:
                expected_first = {
                    "creates": 0,
                    "status": "Confira o aviso de envio e toque de novo.",
                    "line": NO_AI_NOTICE,
                    "described": True,
                    "file_kept": True,
                }
            else:
                expected_first = {"creates": 1, "line": NO_AI_NOTICE, "described": True}
            expected = {
                "line_at_start": send_notice(before) if before else NO_AI_NOTICE,
                "first": expected_first,
                # Mudança de aviso (inclusive IA -> sem IA) pede um segundo toque antes de enviar.
                "second": {"creates": 1 if (after is not None or before is not None) else 2},
            }
            first = {key: got["first"][key] for key in expected_first}
            seen = {**got, "first": first}
            if seen != expected:
                failures.append(f"[{viewport}] {json.dumps(seen, ensure_ascii=False)}, esperado "
                                f"{json.dumps(expected, ensure_ascii=False)}")
    assert not failures, "\n".join(failures)


# --- Teste experimental (X3; CA-ATA-16 a CA-ATA-18) --------------------------------------------

TEST_LABEL = "Em teste — qualidade não avaliada"
OFFICIAL_VERSION = "2026-12"
TEST_VERSION = "2026-12-exp"


class ExperimentalAiMockApi(AiMockApi):
    """Rotas ``/ai`` do backend da ``X2``: cada provedor diz a versão do aviso que espera, ligar
    muda o motor do ``/health`` e a ata de IA em teste sai com ``provider_experimental``."""

    def _ai_route(self, method: str, action: str, body: Any) -> tuple[int, Any]:
        if method == "PUT" and action == "active" and isinstance(body, dict):
            item = next(item for item in self.ai["providers"] if item["id"] == body["provider"])
            if (item["availability"] == "not_evaluated"
                    or body.get("consent_version") != item["consent_version"]):
                return 409, {"error": {"code": "ai_consent_required", "message": "Recusado."}}
            self.ai["active_provider"] = item["id"]
            self.health.update(minutes_provider=item["id"], external_llm_active=True)
            return 200, self.ai
        if method == "DELETE" and action == "active":
            self.health.update(minutes_provider="local_extractive", external_llm_active=False)
        return super()._ai_route(method, action, body)

    def _route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        status, payload = super()._route(method, path, body)
        if status == 200 and path.endswith("/minutes/regenerate"):
            states = {item["id"]: item["availability"] for item in self.ai["providers"]}
            minutes = payload["minutes"]
            minutes["provider_experimental"] = states.get(minutes["provider"]) == "experimental"
        return status, payload


def ai_state(provider: str, availability: str = "experimental", *, active: bool = False,
             can_manage: bool = True, **override: Any) -> dict[str, Any]:
    """``AIStateOut`` com ``provider`` em ``availability`` e o outro sem avaliação."""
    version = TEST_VERSION if availability == "experimental" else OFFICIAL_VERSION
    state = {
        "active_provider": provider if active else None,
        "managed_by_env": False,
        "can_manage": can_manage,
        "consent_version": OFFICIAL_VERSION,
        "providers": [
            {"id": item, "availability": availability if item == provider else "not_evaluated",
             "status": "unknown", "checked_at": None,
             "consent_version": version if item == provider else OFFICIAL_VERSION}
            for item in AI_IDS
        ],
    }
    AIStateOut.model_validate(state)
    for item in state["providers"]:
        if item["id"] == provider:
            item.update(override)
    return state


EXPERIMENTAL_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const textOf = (node) => (visible(node) ? node.textContent : null);
const out = {};
const settings = async () => {
  const win = await openApp("#/configuracoes", VIEWPORT);
  const doc = appDocument();
  win.focus();
  await waitFor(() => doc.querySelector(".ai-provider"), "cartões da IA");
  await quiet();
  return { win, doc };
};
const cardOf = (doc) => doc.getElementById(`ai-provider-${SPEC.provider}-name`)
  .closest(".ai-provider");
const cardState = (doc) => ({
  label: textOf(cardOf(doc).querySelector(".ai-availability")),
  buttons: [...cardOf(doc).querySelectorAll("button")].map((node) => node.dataset.aiAction),
  pc_only: visible(cardOf(doc).querySelector(".ai-pc-only")),
  summary: doc.querySelector(".ai-summary").textContent,
});
const small = [];
const measure = (win, root) => {
  for (const node of root.querySelectorAll("button, a.ai-notice-link, label.check-row")) {
    if (visible(node) && node.getBoundingClientRect().height < 43.5) small.push(node.textContent);
  }
  const page = win.document.documentElement;
  if (page.scrollWidth > page.clientWidth) small.push(`rolagem lateral ${page.scrollWidth}`);
};

// 1. Ajustes: o PC liga pelo aviso em teste; o celular pareado só vê.
await step("ajustes");
await configure(SPEC.config);
let { win, doc } = await settings();
out.card = cardState(doc);
measure(win, doc.getElementById("ai-settings"));
if (SPEC.pc) {
  cardOf(doc).querySelector('[data-ai-action="check"]').click();
  await waitFor(() => cardOf(doc).querySelector(".ai-status").textContent.startsWith("Conectado"),
    "verificado");
  out.checked = cardState(doc);
  cardOf(doc).querySelector('[data-ai-action="on"]').click();
  const consent = doc.getElementById("ai-consent-dialog");
  await waitFor(() => consent.open, "aviso aberto");
  const items = [...consent.querySelectorAll("[data-notice]")];
  out.notice_ids = items.map((node) => node.dataset.notice);
  out.notice_first = items[0].textContent;
  out.cancel_focused = doc.activeElement === doc.getElementById("ai-consent-cancel");
  out.confirm_locked = doc.getElementById("ai-consent-confirm").disabled;
  measure(win, consent);
  doc.getElementById("ai-consent-training").click();
  doc.getElementById("ai-consent-confirm").click();
  await waitFor(() => !consent.open, "aviso fechado");
  await quiet();
  out.put = (await apiRequests()).filter((item) => item.method === "PUT").map((item) => item.body);
  out.on = cardState(doc);
}

// 2. Linha de envio: importar e consentimento da gravação.
await step("gravar");
win.location.hash = "#/gravar";
const importLine = doc.getElementById("import-ai-notice");
await waitFor(() => importLine.textContent.includes("será enviado"), "linha do importar");
out.import_line = importLine.textContent;
out.consent_line = doc.getElementById("consent-ai-notice").textContent;

// 3. Reunião sem ata: a linha ao lado do botão.
await step("sem ata");
const goTo = async (id) => {
  win.location.hash = `#/reuniao/${id}`;
  await waitFor(() => meetingScreen(doc)
    && doc.querySelector("[data-meeting-title]").textContent.trim() === SPEC.titles[id], id);
  await quiet();
};
await goTo(SPEC.ids.without);
out.meeting_line = textOf(doc.querySelector("#view-reuniao [data-ai-send-notice]:not([hidden])"));

// 4. Reunião com ata local: as três confirmações e a ata nova com o rótulo.
await step("com ata");
await goTo(SPEC.ids.local);
const dialog = doc.getElementById("confirm-dialog");
const ask = async (target, answer) => {
  await pressButton(doc, target);
  await waitFor(() => dialog.open, "confirmação");
  const message = dialog.querySelector("[data-confirm-message]").textContent;
  dialog.querySelector(`[data-confirm-${answer}]`).click();
  await waitFor(() => !dialog.open, "confirmação fechada");
  await quiet();
  return message;
};
const origin = () => doc.querySelector("#view-reuniao .minutes-origin").textContent;
out.origin_local = origin();
out.reprocess = await ask({ selector: "#btn-reprocess-confirm" }, "cancel");
out.regenerate = await ask({ text: "Gerar ata novamente" }, "ok");
await waitFor(() => origin() !== out.origin_local, "ata nova");
out.origin = origin();
measure(win, doc.getElementById("view-reuniao"));

// 5. Ata em teste editada: origem e confirmação forte.
await goTo(SPEC.ids.edited);
out.origin_edited = origin();
out.strong = await ask({ text: "Gerar ata novamente" }, "cancel");

// 6. Desligar vale no PC e no celular.
await step("desligar");
win.location.hash = "#/configuracoes";
await waitFor(() => visible(cardOf(doc).querySelector('[data-ai-action="off"]')), "Desligar");
await quiet();
out.active = cardState(doc);
cardOf(doc).querySelector('[data-ai-action="off"]').click();
await waitFor(() => !cardOf(doc).querySelector('[data-ai-action="off"]'), "desligada");
out.off = cardState(doc);
out.small = small;
return out;
"""


def _experimental_expected(provider: str, *, pc: bool) -> dict[str, Any]:
    name = PROVIDERS[provider]["name"]
    line = f"{send_notice(provider)} {TEST_LABEL}."
    off = {"label": TEST_LABEL, "buttons": ["check", "test", "on"] if pc else [],
           "pc_only": not pc,
           "summary": "Desligada. As reuniões ficam só com a transcrição, sem ata."}
    active = {**off, "buttons": ["check", "test", "off"] if pc else ["off"],
              "summary": f"Ligada. As atas novas são escritas pelo {name}. {TEST_LABEL}."}
    expected: dict[str, Any] = {
        "card": off if pc else active,
        "import_line": line,
        "consent_line": line,
        "meeting_line": line,
        "origin_local": "Gerada no PC",
        "reprocess": f"{simple_all(DEFAULT_MODE)['message']} {line}",
        "regenerate": f"{SIMPLE_MINUTES['message']} {line}",
        "origin": f"Gerada por {name} (em teste — qualidade não avaliada) · modelo não registrado",
        "origin_edited": (
            f"Gerada por {name} (em teste — qualidade não avaliada) · modelo não registrado, "
            "editada por você"
        ),
        "strong": (f"Seu texto será substituído por uma ata nova do {name}. Se a IA falhar, seu "
                   f"texto fica como está. {line}"),
        "active": active,
        "off": off,
        "small": [],
    }
    if pc:
        expected.update(
            checked=off,
            notice_ids=["X0", *(f"N{number}" for number in range(1, 9))],
            notice_first=(f"{TEST_LABEL}. O {name} ainda não passou na avaliação de qualidade; "
                          "as atas podem conter erros e servem só para teste."),
            cancel_focused=True,
            confirm_locked=True,
            put=[{"provider": provider, "consent_version": TEST_VERSION,
                  "consent_accepted": True, "training_setting_checked": True}],
            on=active,
        )
    return expected


@pytest.mark.parametrize("pc", [True, False], ids=["PC", "celular pareado"])
def test_experimental_label_on_pc_and_paired_phone(browser: Path, pc: bool) -> None:
    """CA-ATA-16 a CA-ATA-18: aviso, cartão, resumo, linhas, confirmações e ata dizem que é
    teste. O celular pareado vê tudo, gera e desliga; não liga, não verifica e não testa."""
    failures: list[str] = []
    with browser_harness(browser) as harness:
        harness.api = ExperimentalAiMockApi()
        for provider in AI_IDS:
            meetings = {
                "without": meeting_detail("reuniao-teste-sem-ata", title="Fictícia sem ata",
                                          minutes=False),
                "local": meeting_detail("reuniao-teste-local", title="Fictícia local"),
                "edited": meeting_detail("reuniao-teste-editada", title="Fictícia editada",
                                         edited=True),
            }
            meetings["edited"]["minutes"].update(provider=provider, provider_experimental=True)
            for item in meetings.values():
                MeetingDetailResponse.model_validate(item)
            spec = {
                "provider": provider,
                "pc": pc,
                "ids": {key: item["meeting"]["id"] for key, item in meetings.items()},
                "titles": {item["meeting"]["id"]: item["meeting"]["title"]
                           for item in meetings.values()},
                "config": {"health": ai_health(None if pc else provider),
                           "meetings": list(meetings.values()),
                           "ai": ai_state(provider, active=not pc, can_manage=pc)},
            }
            for viewport, (width, height) in VIEWPORTS.items():
                script = (EXPERIMENTAL_JS
                          .replace("__VIEWPORT__", _viewport(width, height))
                          .replace("__SPEC__", json.dumps(spec)))
                got = harness.run(script, timeout=60)
                for key, value in _experimental_expected(provider, pc=pc).items():
                    if got.get(key) != value:
                        failures.append(f"[{provider} {viewport}] {key}={got.get(key)!r}, "
                                        f"esperado {value!r}")
    assert not failures, "\n".join(failures)


EXPERIMENTAL_SOURCE_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
await configure(SPEC.config);
let win = await openApp(`#/reuniao/${SPEC.config.meetings[0].meeting.id}`, VIEWPORT);
let doc = appDocument();
await waitFor(() => meetingScreen(doc), "tela da reunião");
const line = doc.getElementById("import-ai-notice");
if (SPEC.ai_on) await waitFor(() => !line.hidden, "linha de envio", 8000);
await quiet();
const out = {
  line: line.hidden ? "" : line.textContent,
  origin: doc.querySelector("#view-reuniao .minutes-origin").textContent,
  asked: (await apiRequests()).filter((item) => item.path === "/ai").length > 0,
  offline: visible(doc.getElementById("offline-banner")),
};
win = await openApp("#/configuracoes", VIEWPORT);
doc = appDocument();
await waitFor(() => doc.querySelector("#ai-settings-panel > :not(.field-hint)"), "Ajustes");
await quiet();
out.can_turn_on = Boolean(doc.querySelector('[data-ai-action="on"]'));
out.outdated = doc.getElementById("ai-settings-panel").textContent
  .includes("O aviso da ata com IA mudou");
return out;
"""

AI_FAILURE = {"method": "GET", "path": "/ai", "status": 500, "code": "internal_error",
              "message": "Falha simulada."}


@pytest.mark.parametrize(("mode", "in_test", "can_turn_on", "outdated"), [
    ("experimental", True, False, False),
    ("ready", False, False, False),
    ("not_evaluated", False, False, False),
    ("falha", True, False, False),
    ("ausente", True, False, False),
    ("desligada", None, True, False),
    ("desligada sem versão", None, False, True),
    ("desligada com versão oficial", None, False, True),
])
def test_experimental_state_source(browser: Path, mode: str, in_test: bool | None,
                                   can_turn_on: bool, outdated: bool) -> None:
    """RF-02 e RF-06: consulta que falha ou não traz o provedor vale como em teste; IA desligada
    não consulta nada; sem a versão certa do provedor, "Ligar" não aparece. O rótulo da ata em
    teste continua, qualquer que seja o estado atual do provedor."""
    provider = "claude"
    ai_on = in_test is not None
    availability = mode if mode in {"ready", "not_evaluated"} else "experimental"
    ai = ai_state(provider, availability, active=ai_on)
    if mode == "ausente":
        ai["providers"] = [item for item in ai["providers"] if item["id"] != provider]
    elif mode == "desligada sem versão":
        del ai["providers"][0]["consent_version"]
    elif mode == "desligada com versão oficial":
        ai["providers"][0]["consent_version"] = OFFICIAL_VERSION
    item = meeting_detail(MEETING_ID)
    item["minutes"].update(provider=provider, provider_experimental=True)
    spec = {"ai_on": ai_on, "config": {
        "health": ai_health(provider if ai_on else None), "meetings": [item], "ai": ai,
        "failures": [AI_FAILURE] if mode == "falha" else []}}
    width, height = next(iter(VIEWPORTS.values()))
    with browser_harness(browser) as harness:
        harness.api = ExperimentalAiMockApi()
        got = harness.run(EXPERIMENTAL_SOURCE_JS
                          .replace("__VIEWPORT__", _viewport(width, height))
                          .replace("__SPEC__", json.dumps(spec)), timeout=45)
    line = f"{send_notice(provider)} {TEST_LABEL}." if in_test else send_notice(provider)
    assert got == {
        "line": line if ai_on else NO_AI_NOTICE,
        "origin": "Gerada por Claude (em teste — qualidade não avaliada) · modelo não registrado",
        "asked": ai_on,
        "offline": False,
        "can_turn_on": can_turn_on,
        "outdated": outdated,
    }


D14_NO_MINUTES_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp(`#/reuniao/${SPEC.meeting_id}`, SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#entrega h2"), "entrega sem ata");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await quiet();
const buttons = Array.from(doc.querySelectorAll("#entrega button, #entrega a.button-link"));
const rect = (el) => el.getBoundingClientRect();
const minHeight = buttons.reduce((acc, el) => Math.min(acc, rect(el).height), 999);
return {
  heading: doc.querySelector("#entrega h2").textContent,
  text: doc.querySelector("#entrega").textContent,
  has_generate: buttons.some((el) => el.textContent.trim() === "Gerar ata"),
  has_connect: buttons.some((el) => el.textContent.trim() === "Conectar uma IA"
    && el.getAttribute("href") === "#/configuracoes"),
  has_copy_transcript: buttons.some((el) => el.textContent.trim() === "Copiar transcrição"),
  has_export_transcript: buttons.some((el) => el.textContent.trim() === "Exportar transcrição"),
  has_status: Boolean(doc.querySelector('#entrega [role="status"]')),
  overflow: doc.documentElement.scrollWidth > doc.documentElement.clientWidth,
  min_target_height: Math.round(minHeight),
};
"""


@pytest.mark.parametrize(("width", "height"), [(360, 800), (430, 932)])
@pytest.mark.parametrize("provider", [None, "claude"])
def test_meeting_without_minutes_offers_connect_or_generate(
    browser: Path, width: int, height: int, provider: str | None,
) -> None:
    """CA-ATA-48: sem IA não há Gerar ata (mostra Conectar uma IA); com IA há Gerar ata."""
    item = meeting_detail(MEETING_ID)
    item["minutes"] = None
    item["meeting"]["has_minutes"] = False
    item["minutes_skip_reason"] = "ai_not_connected"
    config = {
        "health": ai_health(provider),
        "meetings": [item],
        "ai": ai_state("claude", "ready", active=provider is not None),
    }
    spec = {
        "config": config,
        "meeting_id": MEETING_ID,
        "viewport": {"width": width, "height": height},
    }
    with browser_harness(browser) as harness:
        harness.api = ExperimentalAiMockApi()
        script = (D14_NO_MINUTES_JS
                  .replace("__VIEWPORT__", _viewport(width, height))
                  .replace("__SPEC__", json.dumps(spec)))
        got = harness.run(script, timeout=45)
    assert got["heading"] == "Transcrição pronta"
    assert got["has_copy_transcript"] is True
    assert got["has_export_transcript"] is True
    assert got["has_status"] is True
    assert "null" not in got["text"]
    assert got["overflow"] is False, got
    assert got["min_target_height"] >= 44, got
    if provider is None:
        assert got["has_generate"] is False
        assert got["has_connect"] is True
        assert "Transcrição pronta. A ata só é gerada com IA, e nenhuma está conectada." in (
            got["text"]
        )
    else:
        assert got["has_generate"] is True
        assert got["has_connect"] is False
        assert send_notice(provider) in got["text"]


D14_FAILED_WITH_MINUTES_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp(`#/reuniao/${SPEC.meeting_id}`, SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#entrega article"), "ata em reunião com falha");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await quiet();
const buttons = Array.from(doc.querySelectorAll("button, a.button-link"));
const text = (el) => (el ? el.textContent.trim() : "");
const hasButton = (label) => buttons.some((el) => text(el) === label);
return {
  has_failure_card: Boolean(doc.querySelector("#processamento")),
  has_reprocess_button: hasButton("Processar novamente"),
  has_minutes_article: Boolean(doc.querySelector("#entrega article")),
  has_edit: hasButton("Editar ata") || hasButton("Editar"),
  has_export: Boolean(
    doc.querySelector('#entrega [data-export-action="copy"]')
    || doc.querySelector('#entrega [data-export-action="download"]'),
  ) || hasButton("Copiar ata") || hasButton("Exportar"),
  has_regenerate: hasButton("Gerar ata novamente"),
  overflow: doc.documentElement.scrollWidth > doc.documentElement.clientWidth,
};
"""


def test_failed_reprocess_with_minutes_keeps_minutes_without_regenerate(browser: Path) -> None:
    """D14.5: reunião failed com ata mostra falha + ata (editar/exportar), sem gerar de novo."""
    item = meeting_detail(MEETING_ID, status="failed")
    config = {
        "health": ai_health("claude"),
        "meetings": [item],
        "ai": ai_state("claude", "ready", active=True),
    }
    width, height = next(iter(VIEWPORTS.values()))
    spec = {
        "config": config,
        "meeting_id": MEETING_ID,
        "viewport": {"width": width, "height": height},
    }
    with browser_harness(browser) as harness:
        harness.api = ExperimentalAiMockApi()
        script = (D14_FAILED_WITH_MINUTES_JS
                  .replace("__VIEWPORT__", _viewport(width, height))
                  .replace("__SPEC__", json.dumps(spec)))
        got = harness.run(script, timeout=45)
    assert got["has_failure_card"] is True
    assert got["has_reprocess_button"] is True
    assert got["has_minutes_article"] is True
    assert got["has_edit"] is True
    assert got["has_export"] is True
    assert got["has_regenerate"] is False
    assert got["overflow"] is False, got


# --- M3: seletor de modelo e rótulo do modelo na ata (RF-06, RF-07, RF-09, RF-10) ---------------


class ModelMockApi(ExperimentalAiMockApi):
    """``ExperimentalAiMockApi`` com suporte a ``PUT /api/v1/ai/{provider}/model``."""

    def _route(self, method: str, path: str, body: Any) -> tuple[int, Any]:
        if method == "POST" and path == "/auth/logout":
            return 200, {"paired": False}
        return super()._route(method, path, body)

    def _ai_route(self, method: str, action: str, body: Any) -> tuple[int, Any]:
        parts = action.strip("/").split("/")
        if method == "PUT" and len(parts) == 2 and parts[1] == "model":
            provider = parts[0]
            if not self.ai:
                return 404, {"error": {"code": "not_found", "message": "not found"}}
            if not self.ai.get("can_manage"):
                return 403, {"error": {"code": "ai_pc_only", "message": "pc only"}}
            model = body.get("model") if isinstance(body, dict) else None
            for item in self.ai.get("providers", []):
                if item.get("id") == provider:
                    if item.get("model_managed_by_env"):
                        return 409, {
                            "error": {"code": "ai_managed_by_env", "message": "env"},
                        }
                    options = item.get("model_options") or []
                    if model is not None and not options:
                        return 409, {
                            "error": {"code": "ai_not_available", "message": "no options"},
                        }
                    if model is not None and model not in options:
                        return 400, {
                            "error": {"code": "ai_model_invalid", "message": "invalid"},
                        }
                    item["model"] = model
                    return 200, copy.deepcopy(self.ai)
            return 400, {"error": {"code": "invalid_provider", "message": "bad"}}
        return super()._ai_route(method, action, body)


MODEL_SELECTOR_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#ai-settings .ai-provider-list"), "lista de provedores");
await quiet();

const claudeCard = doc.querySelector('[aria-labelledby="ai-provider-claude-name"]');
const chatgptCard = doc.querySelector('[aria-labelledby="ai-provider-chatgpt-name"]');
const readCard = (card) => ({
  selectValue: card?.querySelector('select[data-ai-action="model"]')?.value ?? null,
  optionTexts: [...(card?.querySelectorAll('select[data-ai-action="model"] option') || [])]
    .map((o) => o.textContent),
  label: card?.querySelector("label.field-label")?.textContent ?? null,
  hint: card?.querySelector(".ai-model-hint")?.textContent ?? null,
  readonly: card?.querySelector(".ai-model-readonly")?.textContent ?? null,
  env: card?.querySelector(".ai-model-env")?.textContent ?? null,
});

const before = {
  claude: readCard(claudeCard),
  chatgpt: readCard(chatgptCard),
  overflow: doc.documentElement.scrollWidth > doc.documentElement.clientWidth,
};

let afterReload = null;
if (SPEC.pickModel) {
  const select = claudeCard.querySelector('select[data-ai-action="model"]');
  select.value = SPEC.pickModel;
  select.dispatchEvent(new win.Event("change", { bubbles: true }));
  await waitFor(
    async () => (await apiRequests()).some(
      (r) => r.method === "PUT" && r.path === "/ai/claude/model",
    ),
    "PUT /ai/claude/model",
  );
  await quiet();
  const win2 = await openApp("#/configuracoes", SPEC.viewport);
  const doc2 = appDocument();
  win2.focus();
  await waitFor(() => doc2.querySelector("#ai-settings .ai-provider-list"), "lista recarregada");
  await quiet();
  afterReload = {
    claude: readCard(doc2.querySelector('[aria-labelledby="ai-provider-claude-name"]')),
    chatgpt: readCard(doc2.querySelector('[aria-labelledby="ai-provider-chatgpt-name"]')),
    overflow: doc2.documentElement.scrollWidth > doc2.documentElement.clientWidth,
  };
}

let origins = null;
if (SPEC.meetingIds) {
  origins = {};
  for (const id of SPEC.meetingIds) {
    const winM = await openApp(`#/reuniao/${id}`, SPEC.viewport);
    const docM = appDocument();
    winM.focus();
    await waitFor(
      () => docM.querySelector(".minutes-origin, #entrega p"),
      `origem ou entrega ${id}`,
    );
    await quiet();
    origins[id] = {
      origin: docM.querySelector(".minutes-origin")?.textContent ?? null,
      delivery: docM.querySelector("#entrega p")?.textContent ?? null,
      overflow: docM.documentElement.scrollWidth > docM.documentElement.clientWidth,
    };
  }
}

return { before, afterReload, origins };
"""


def _model_ai_state(
    *,
    can_manage: bool = True,
    claude_model: str | None = None,
    claude_options: list[str] | None = None,
    claude_env: bool = False,
    availability: str = "experimental",
    include_model_fields: bool = True,
) -> dict[str, Any]:
    base = ai_state("claude", availability, active=True, can_manage=can_manage)
    for item in base["providers"]:
        if not include_model_fields:
            continue
        if item["id"] == "claude":
            item["model"] = claude_model
            item["model_options"] = (
                ["opus", "sonnet", "haiku"] if claude_options is None else claude_options
            )
            item["model_managed_by_env"] = claude_env
            item["model_unavailable"] = None
        else:
            item["model"] = None
            item["model_options"] = []
            item["model_managed_by_env"] = False
            item["model_unavailable"] = None
    return base


def test_model_selector_and_minutes_origin_in_browser(browser: Path) -> None:
    """M3: seletor persiste no reload, ChatGPT sem seletor, celular só lê, .env e 4 sufixos."""
    # 1) PC escolhe `opus`, recarrega e vê a escolha; ChatGPT sem seletor; 4 sufixos + local.
    m_reported = meeting_detail("m-reported")
    m_reported["minutes"].update(
        provider="claude",
        provider_experimental=True,
        model_requested="opus",
        model_reported="claude-opus-5-5",
    )
    m_default = meeting_detail("m-default")
    m_default["minutes"].update(
        provider="chatgpt",
        provider_experimental=False,
        model_requested="default",
        model_reported=None,
    )
    m_requested = meeting_detail("m-requested")
    m_requested["minutes"].update(
        provider="openai_compatible",
        provider_experimental=False,
        model_requested="modelo-ficticio-a",
        model_reported=None,
    )
    m_missing = meeting_detail("m-missing")
    m_missing["minutes"].update(provider="claude", provider_experimental=False)
    m_local = meeting_detail("m-local")
    m_local["minutes"].update(provider="local_extractive", provider_experimental=False)
    m_unavail_named = meeting_detail("m-unavail-named")
    m_unavail_named.update(
        minutes=None,
        minutes_skip_reason="unavailable",
        minutes_requested_provider="claude",
        model_unavailable="opus",
    )
    m_unavail_default = meeting_detail("m-unavail-default")
    m_unavail_default.update(
        minutes=None,
        minutes_skip_reason="unavailable",
        minutes_requested_provider="claude",
        model_unavailable="default",
    )
    m_unavail_env = meeting_detail("m-unavail-env")
    m_unavail_env.update(
        minutes=None,
        minutes_skip_reason="unavailable",
        minutes_requested_provider="claude",
        model_unavailable="env",
    )
    meetings = [
        m_reported,
        m_default,
        m_requested,
        m_missing,
        m_local,
        m_unavail_named,
        m_unavail_default,
        m_unavail_env,
    ]
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health("claude"),
                "meetings": meetings,
                "ai": _model_ai_state(can_manage=True),
            },
            "viewport": {"width": 1280, "height": 800},
            "pickModel": "opus",
            "meetingIds": [m["meeting"]["id"] for m in meetings],
        }
        got = harness.run(
            MODEL_SELECTOR_JS
            .replace("__VIEWPORT__", _viewport(1280, 800))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=60,
        )
    assert got["before"]["claude"]["label"] == "Modelo"
    assert got["before"]["claude"]["selectValue"] == ""
    assert got["before"]["claude"]["optionTexts"] == [
        "Padrão da conta", "opus", "sonnet", "haiku",
    ]
    assert got["before"]["claude"]["hint"] == (
        "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer todos. "
        "O consumo da conta muda conforme o modelo."
    )
    assert got["before"]["chatgpt"]["selectValue"] is None
    assert got["before"]["chatgpt"]["readonly"] is None
    assert got["before"]["overflow"] is False
    assert got["afterReload"]["claude"]["selectValue"] == "opus"
    assert got["afterReload"]["chatgpt"]["selectValue"] is None
    assert got["origins"]["m-reported"]["origin"] == (
        "Gerada por Claude (em teste — qualidade não avaliada) · claude-opus-5-5"
    )
    assert got["origins"]["m-default"]["origin"] == "Gerada por ChatGPT · padrão da conta"
    assert got["origins"]["m-requested"]["origin"] == (
        "Gerada por um serviço externo configurado no PC · modelo pedido: modelo-ficticio-a"
    )
    assert got["origins"]["m-missing"]["origin"] == "Gerada por Claude · modelo não registrado"
    assert got["origins"]["m-local"]["origin"] == "Gerada no PC"
    assert got["origins"]["m-unavail-named"]["delivery"] == (
        "A ata não foi gerada. O modelo opus não está disponível para esta conta ou assinatura. "
        "Escolha outro modelo ou Padrão da conta em Ajustes. A transcrição está salva."
    )
    assert got["origins"]["m-unavail-default"]["delivery"] == (
        "A ata não foi gerada. O modelo padrão desta conta não está disponível. "
        "Escolha um modelo em Ajustes. A transcrição está salva."
    )
    assert got["origins"]["m-unavail-env"]["delivery"] == (
        "A ata não foi gerada. O modelo definido no arquivo de configuração do PC não está "
        "disponível para esta conta ou assinatura. A transcrição está salva."
    )

    # 2) Celular sem permissão só lê; .env mostra aviso; API antiga não quebra.
    for viewport, state_kwargs, expected_key, expected_text in (
        (
            (390, 844),
            {"can_manage": False, "claude_model": "opus"},
            "readonly",
            "Modelo: opus",
        ),
        (
            (360, 800),
            {"can_manage": False, "claude_model": None},
            "readonly",
            "Modelo: Padrão da conta",
        ),
        (
            (430, 932),
            {"can_manage": True, "claude_env": True, "availability": "experimental"},
            "env",
            "Definido no arquivo de configuração do PC. "
            "No teste experimental, deixe a variável do modelo vazia.",
        ),
        (
            (1280, 800),
            {"can_manage": True, "claude_env": True, "availability": "ready"},
            "env",
            "Definido no arquivo de configuração do PC.",
        ),
        (
            (390, 844),
            {"can_manage": True, "include_model_fields": False},
            "selectValue",
            None,
        ),
    ):
        width, height = viewport
        with browser_harness(browser) as harness:
            harness.api = ModelMockApi()
            spec = {
                "config": {
                    "health": ai_health("claude"),
                    "meetings": [],
                    "ai": _model_ai_state(**state_kwargs),
                },
                "viewport": {"width": width, "height": height},
            }
            got = harness.run(
                MODEL_SELECTOR_JS
                .replace("__VIEWPORT__", _viewport(width, height))
                .replace("__SPEC__", json.dumps(spec)),
                timeout=45,
            )
        assert got["before"]["claude"][expected_key] == expected_text, (viewport, got)
        assert got["before"]["chatgpt"]["selectValue"] is None
        assert got["before"]["overflow"] is False, (viewport, got)


MODEL_FOCUS_HOLD_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#ai-settings .ai-provider-list"), "lista de provedores");
await quiet();

const select0 = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
select0.focus();
select0.value = "opus";
select0.dispatchEvent(new win.Event("change", { bubbles: true }));
await waitFor(
  async () => (await apiRequests()).some(
    (r) => r.method === "PUT" && r.path === "/ai/claude/model",
  ),
  "PUT /ai/claude/model retido",
);
await sleep(80);
const selectDuring = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
const during = {
  disabled: selectDuring.disabled,
  ariaDisabled: selectDuring.getAttribute("aria-disabled"),
  focusedOnSelect: doc.activeElement === selectDuring,
  activeTag: doc.activeElement?.tagName,
  activeId: doc.activeElement?.id,
  value: selectDuring.value,
};

// Troca durante o PUT não dispara segunda chamada e devolve o valor real da tela.
selectDuring.value = "sonnet";
selectDuring.dispatchEvent(new win.Event("change", { bubbles: true }));
await sleep(80);
const selectAfterSecond = doc.querySelector(
  'select[data-ai-action="model"][data-ai-provider="claude"]',
);
const putCountDuring = (await apiRequests()).filter(
  (r) => r.method === "PUT" && r.path === "/ai/claude/model",
).length;
const blocked = {
  putCount: putCountDuring,
  value: selectAfterSecond.value,
  ariaDisabled: selectAfterSecond.getAttribute("aria-disabled"),
  focusedOnSelect: doc.activeElement === selectAfterSecond,
};

await release("/ai/claude/model");
await waitFor(
  () => {
    const s = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
    return s && !s.getAttribute("aria-disabled") && !s.disabled && s.value === "opus";
  },
  "PUT concluído",
);
const selectAfter = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
return {
  during,
  blocked,
  after: {
    disabled: selectAfter.disabled,
    ariaDisabled: selectAfter.getAttribute("aria-disabled"),
    value: selectAfter.value,
    focusedOnSelect: doc.activeElement === selectAfter,
    activeId: doc.activeElement?.id,
  },
};
"""


MODEL_ERROR_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#ai-settings .ai-provider-list"), "lista de provedores");
await quiet();

const select0 = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
select0.focus();
select0.value = SPEC.pickModel;
select0.dispatchEvent(new win.Event("change", { bubbles: true }));
await waitFor(
  () => {
    const err = doc.getElementById("ai-settings-error");
    return err && !err.hidden && err.textContent.trim().length > 0;
  },
  "mensagem de erro",
);
await quiet();
const selectAfter = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
return {
  error: doc.getElementById("ai-settings-error").textContent.trim(),
  value: selectAfter?.value ?? null,
  focusedOnSelect: doc.activeElement === selectAfter,
  activeId: doc.activeElement?.id,
  getCount: (await apiRequests()).filter((r) => r.method === "GET" && r.path === "/ai").length,
};
"""


MODEL_RESET_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const win = await openApp("#/configuracoes", SPEC.viewport);
const doc = appDocument();
win.focus();
await waitFor(() => doc.querySelector("#ai-settings .ai-provider-list"), "lista de provedores");
await quiet();

const select0 = doc.querySelector('select[data-ai-action="model"][data-ai-provider="claude"]');
select0.focus();
select0.value = "opus";
select0.dispatchEvent(new win.Event("change", { bubbles: true }));
await waitFor(
  async () => (await apiRequests()).some(
    (r) => r.method === "PUT" && r.path === "/ai/claude/model",
  ),
  "PUT retido antes do reset",
);
const logout = doc.getElementById("btn-logout");
logout.click();
await waitFor(() => !doc.querySelector("#ai-settings .ai-provider-list"), "painel limpo");
await release("/ai/claude/model");
await sleep(200);
await quiet();
return {
  hasList: Boolean(doc.querySelector("#ai-settings .ai-provider-list")),
  status: doc.getElementById("ai-settings-status").textContent.trim(),
  error: doc.getElementById("ai-settings-error").textContent.trim(),
};
"""


MODEL_SKIPPED_PROVIDER_JS = COMMON_JS + r"""
const SPEC = __SPEC__;
await configure(SPEC.config);
const winCfg = await openApp("#/configuracoes", SPEC.viewport);
const docCfg = appDocument();
winCfg.focus();
await waitFor(() => docCfg.querySelector("#ai-settings .ai-provider-list"), "lista carregada");
await quiet();

const winM = winCfg;
const docM = docCfg;
winM.location.hash = `#/reuniao/${SPEC.meetingId}`;
await waitFor(() => docM.querySelector("#entrega p"), "entrega da reunião");
await quiet();
return {
  delivery: docM.querySelector("#entrega p")?.textContent ?? "",
};
"""


def test_model_selector_focus_blocks_during_put_and_restores(browser: Path) -> None:
    """Nit 1/2 (M3): select usa aria-disabled no PUT, bloqueia 2ª troca e mantém foco."""
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health("claude"),
                "meetings": [],
                "ai": _model_ai_state(can_manage=True, claude_model=None),
                "hold": ["/ai/claude/model"],
            },
            "viewport": {"width": 1280, "height": 800},
        }
        got = harness.run(
            MODEL_FOCUS_HOLD_JS
            .replace("__VIEWPORT__", _viewport(1280, 800))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=45,
        )
    assert got["during"]["disabled"] is False, got
    assert got["during"]["ariaDisabled"] == "true", got
    assert got["during"]["focusedOnSelect"] is True, got
    assert got["blocked"]["putCount"] == 1, got
    assert got["blocked"]["value"] == "", got
    assert got["blocked"]["focusedOnSelect"] is True, got
    assert got["after"]["disabled"] is False, got
    assert got["after"]["ariaDisabled"] is None, got
    assert got["after"]["value"] == "opus", got
    assert got["after"]["focusedOnSelect"] is True, got


@pytest.mark.parametrize(
    ("status", "code", "expected_error", "expect_reload"),
    [
        (400, "ai_model_invalid", "Este modelo não está na lista. Atualize a tela.", False),
        (409, "ai_managed_by_env", "Definido no arquivo de configuração do PC.", True),
    ],
)
def test_model_selector_error_reverts_and_keeps_focus(
    browser: Path,
    status: int,
    code: str,
    expected_error: str,
    expect_reload: bool,
) -> None:
    """Nit 2 (M3): erro 400/409 mostra a mensagem e mantém o valor anterior."""
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health("claude"),
                "meetings": [],
                "ai": _model_ai_state(can_manage=True, claude_model="opus"),
                "failures": [{
                    "method": "PUT",
                    "path": "/ai/claude/model",
                    "status": status,
                    "code": code,
                    "message": code,
                }],
            },
            "viewport": {"width": 1280, "height": 800},
            "pickModel": "sonnet",
        }
        got = harness.run(
            MODEL_ERROR_JS
            .replace("__VIEWPORT__", _viewport(1280, 800))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=45,
        )
    assert got["error"] == expected_error, got
    assert got["value"] == "opus", got
    assert got["focusedOnSelect"] is True, got
    if expect_reload:
        assert got["getCount"] >= 2, got


def test_model_selector_discards_response_after_reset(browser: Path) -> None:
    """Nit 2 (M3): resposta tardia do PUT é descartada depois de desconectar (reset)."""
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health("claude"),
                "meetings": [],
                "ai": _model_ai_state(can_manage=True, claude_model=None),
                "hold": ["/ai/claude/model"],
            },
            "viewport": {"width": 1280, "height": 800},
        }
        got = harness.run(
            MODEL_RESET_JS
            .replace("__VIEWPORT__", _viewport(1280, 800))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=45,
        )
    assert got["hasList"] is False, got
    assert got["status"] == "", got
    assert got["error"] == "", got


def test_model_selector_mobile_can_manage_saves_model(browser: Path) -> None:
    """Nit 2 (M3): troca bem-sucedida em largura de celular (390 px) com can_manage=true."""
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health("claude"),
                "meetings": [],
                "ai": _model_ai_state(can_manage=True, claude_model=None),
            },
            "viewport": {"width": 390, "height": 844},
            "pickModel": "opus",
        }
        got = harness.run(
            MODEL_SELECTOR_JS
            .replace("__VIEWPORT__", _viewport(390, 844))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=45,
        )
    assert got["before"]["claude"]["selectValue"] == ""
    assert got["afterReload"]["claude"]["selectValue"] == "opus"
    assert got["before"]["overflow"] is False
    assert got["afterReload"]["overflow"] is False


@pytest.mark.parametrize(
    ("active_provider", "failed_provider", "claude_model", "expect_hint"),
    [
        ("chatgpt", "claude", "opus", True),
        ("claude", "chatgpt", "opus", False),
    ],
)
def test_skipped_meeting_has_app_model_uses_failed_provider(
    browser: Path,
    active_provider: str,
    failed_provider: str,
    claude_model: str | None,
    expect_hint: bool,
) -> None:
    """Nit 4 (M3): reunião sem ata checa hasAppModel no provedor da falha."""
    meeting = meeting_detail("m-skip-provider")
    meeting.update(
        minutes=None,
        minutes_skip_reason="unavailable",
        minutes_requested_provider=failed_provider,
        model_unavailable=None,
    )
    hint = "Se continuar, escolha outro modelo ou Padrão da conta."
    with browser_harness(browser) as harness:
        harness.api = ModelMockApi()
        spec = {
            "config": {
                "health": ai_health(active_provider),
                "meetings": [meeting],
                "ai": _model_ai_state(can_manage=True, claude_model=claude_model),
            },
            "viewport": {"width": 1280, "height": 800},
            "meetingId": meeting["meeting"]["id"],
        }
        got = harness.run(
            MODEL_SKIPPED_PROVIDER_JS
            .replace("__VIEWPORT__", _viewport(1280, 800))
            .replace("__SPEC__", json.dumps(spec)),
            timeout=45,
        )
    assert (hint in got["delivery"]) is expect_hint, got
