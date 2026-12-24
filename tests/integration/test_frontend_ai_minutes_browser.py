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
             engines=["active"], origin=f"Gerada por {name}", check=True,
             announced=f"Ata gerada novamente pelo {name}.", notice=False, t6=True),
        case("C2 ata de IA sem edição, confirma", scenario(provider, minutes_by=provider),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm"], dialogs=[simple_ai],
             replace=[False], engines=["active"], origin=f"Gerada por {name}", check=True),
        case("C3 ata editada, confirma", scenario(provider, minutes_by=provider, edited=True),
             REGENERATE_BUTTON, mode="keyboard", answers=["confirm"], dialogs=[strong],
             replace=[True], engines=["active"], origin=f"Gerada por {name}"),
        case("C4 T6 com ata de IA, confirma", scenario(provider, minutes_by=provider),
             LOCAL_BUTTON, mode="touch", answers=["confirm"],
             dialogs=[dialog(SIMPLE_MINUTES, f"{SIMPLE_MINUTES['message']} {LOCAL_ENDING}")],
             replace=[False], engines=["local"], origin="Gerada no PC", check=False,
             announced="Ata gerada novamente."),
        case("C5 T6 com ata editada, Esc", scenario(provider, edited=True), LOCAL_BUTTON,
             mode="keyboard", answers=["escape"],
             dialogs=[dialog(STRONG_REGENERATE, f"{STRONG_REGENERATE['message']} {LOCAL_ENDING}")],
             replace=[], focus_on_button=True, unchanged=True),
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
             origin=f"Gerada por {name}"),
        case("C10 409 de outro aparelho pelo T6, cancela", scenario(provider, conflicts=1),
             LOCAL_BUTTON, mode="touch", answers=["confirm", "cancel"],
             dialogs=[dialog(SIMPLE_MINUTES, f"{SIMPLE_MINUTES['message']} {LOCAL_ENDING}"),
                      dialog(STRONG_REGENERATE, f"{STRONG_REGENERATE['message']} {LOCAL_ENDING}")],
             replace=[False], engines=["local"], focus_on_button=True),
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
             replace=[False], unchanged=True, origin=f"Gerada por {name}", check=True,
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
             origin=f"Gerada por {name}", check=True,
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
  await waitFor(() => meetingScreen(doc), "tela da reunião");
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
                    "after_t6": True,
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


IMPORT_JS = r"""
const VIEWPORT = __VIEWPORT__;
const SPEC = __SPEC__;
const visible = (node) => Boolean(node) && !node.hidden && !node.closest("[hidden]");
const creates = async () => (await apiRequests())
  .filter((item) => item.method === "POST" && item.path === "/meetings").length;
await configure({ health: SPEC.before, meetings: [] });
const win = await openApp("#/gravar", VIEWPORT);
const doc = appDocument();
await waitFor(() => doc.getElementById("btn-import"), "formulário");
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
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
await configure({ health: SPEC.after, meetings: [] });
button.click();
await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"), "/health");
await sleep(400);
out.first = {
  creates: await creates(),
  status: status.textContent,
  line: visible(line) ? line.textContent : "",
  described: (button.getAttribute("aria-describedby") || "").includes("import-ai-notice"),
  file_kept: Boolean(input.files && input.files.length === 1),
};
button.click();
await waitFor(async () => (await creates()) > 0, "envio", 4000).catch(() => false);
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
            got = harness.run(script)
            if after is not None:
                expected_first = {
                    "creates": 0,
                    "status": "Confira o aviso de envio e toque de novo.",
                    "line": send_notice(after),
                    "described": True,
                    "file_kept": True,
                }
            else:
                expected_first = {"creates": 1, "line": "", "described": False}
            expected = {
                "line_at_start": send_notice(before) if before else "",
                "first": expected_first,
                # IA desligada: o 1º toque já envia (a API simulada recusa) e o 2º envia de novo.
                "second": {"creates": 1 if after is not None else 2},
            }
            first = {key: got["first"][key] for key in expected_first}
            seen = {**got, "first": first}
            if seen != expected:
                failures.append(f"[{viewport}] {json.dumps(seen, ensure_ascii=False)}, esperado "
                                f"{json.dumps(expected, ensure_ascii=False)}")
    assert not failures, "\n".join(failures)
