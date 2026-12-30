"""Onda 4 no navegador de verdade (plano §4.2 e §5.1).

W1 (DC-17, RF-11): a ata existente nunca é substituída sem confirmação. O app real roda num
Edge/Chrome headless contra a API simulada de ``browser_harness``; cada caso conta os diálogos
abertos e os pedidos que substituem a ata (``/reprocess`` e ``/minutes/regenerate``).

W5 (RF-06, RF-07): o erro de mídia vale só para a fonte que falhou e a fala focada continua
visível quando ele aparece. O erro é disparado no ``<audio>`` real do player.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from tests.integration.browser_harness import (
    browser_harness,
    default_health,
    find_browser,
    meeting_detail,
)

from cras_atas.schemas import HealthResponse, MeetingDetailResponse

MEETING_ID = "reuniao-ficticia-1"
DEFAULT_MODE = "Padrão rápido (já pronto no PC)"
VIEWPORTS = {"celular 390x844": (390, 844), "desktop 1280x800": (1280, 800)}
CASES_PER_OPENING = 3


def simple_all(mode: str) -> dict[str, str]:
    return {
        "title": "Reprocessar e substituir a ata?",
        "message": (
            f"Reprocessar com {mode} refaz tudo a partir do áudio guardado no PC: transcrição, "
            "participantes e ata. O resultado atual será substituído e não dá para recuperá-lo."
        ),
        "ok": "Reprocessar e substituir",
    }


SIMPLE_MINUTES = {
    "title": "Substituir a ata atual?",
    "message": (
        "Só a ata será refeita, a partir da transcrição. A transcrição e os nomes dos "
        "participantes não mudam. A ata atual será substituída e não dá para recuperá-la."
    ),
    "ok": "Substituir ata",
}


def strong_reprocess(mode: str) -> dict[str, str]:
    return {
        "title": "Descartar as edições e reprocessar?",
        "message": (
            f"Reprocessar com {mode} refaz a transcrição a partir do áudio guardado no PC e cria "
            "uma nova ata. As edições manuais da ata e os nomes dados aos participantes serão "
            "descartados."
        ),
        "ok": "Reprocessar e descartar edições",
    }


STRONG_REGENERATE = {
    "title": "Substituir a ata editada?",
    "message": (
        "Esta ata tem edições manuais. Gerar novamente descarta essas edições e cria uma nova "
        "ata a partir da transcrição."
    ),
    "ok": "Substituir edições",
}

REPROCESS_BUTTON = {"selector": "#btn-reprocess-confirm"}
REGENERATE_BUTTON = {"text": "Gerar ata novamente"}


AI_HEALTH = {
    **default_health(),
    "minutes_provider": "claude",
    "external_llm_active": True,
}
AI_SEND = " O texto desta reunião será enviado à Anthropic para escrever a ata."


def scenario(**detail: Any) -> dict[str, Any]:
    conflicts = detail.pop("conflicts", 0)
    ai = detail.pop("ai", False)
    config: dict[str, Any] = {"meetings": [meeting_detail(MEETING_ID, **detail)]}
    if ai:
        config["health"] = AI_HEALTH
    if conflicts:
        config["regenerate_conflicts"] = {MEETING_ID: conflicts}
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
        "expect": {"dialogs": dialogs, "replace": replace, **expect},
    }


def no_ai_reprocess(
    mode: str, *, has_edits: bool = False, has_minutes: bool = True,
) -> dict[str, str]:
    ending = (
        "Sem IA conectada, só a transcrição é refeita; a ata atual fica, marcada como feita com "
        "a transcrição anterior."
        if has_minutes
        else "Sem IA conectada, você terá só a transcrição, sem ata."
    )
    middle = "; nomes dados aos participantes serão descartados" if has_edits else ""
    return {
        "title": "Reprocessar só a transcrição?",
        "message": (
            f"Reprocessar com {mode} refaz a transcrição e os participantes a partir do áudio "
            f"guardado no PC{middle}. {ending}"
        ),
        "ok": "Reprocessar transcrição",
    }


# Tabela do §4.1 + falha com ata guardada + 409 + cancelar/Esc, por toque e por teclado.
GROUPS: dict[str, list[dict[str, Any]]] = {
    "reprocessar": [
        case("R1 ata sem edição, confirma", scenario(), REPROCESS_BUTTON, mode="touch",
             answers=["confirm"], dialogs=[no_ai_reprocess(DEFAULT_MODE)], replace=["reprocess"]),
        case("R2 ata editada, confirma", scenario(edited=True), REPROCESS_BUTTON,
             mode="keyboard", answers=["confirm"],
             dialogs=[no_ai_reprocess(DEFAULT_MODE, has_edits=True)],
             replace=["reprocess"]),
        case("R3 participante renomeado, confirma", scenario(renamed=True), REPROCESS_BUTTON,
             mode="touch", answers=["confirm"],
             dialogs=[no_ai_reprocess(DEFAULT_MODE, has_edits=True)],
             replace=["reprocess"]),
        case("R4 edição aberta, confirma", scenario(), REPROCESS_BUTTON, mode="keyboard",
             prep=("edit",), answers=["confirm"],
             dialogs=[no_ai_reprocess(DEFAULT_MODE, has_edits=True)],
             replace=["reprocess"], editor_open=False),
        case("R5 toque com áudio tocando, cancela", scenario(), REPROCESS_BUTTON, mode="touch",
             prep=("play",), answers=["cancel"], dialogs=[no_ai_reprocess(DEFAULT_MODE)],
             replace=[], playing=True, focus_on_button=True, unchanged=True),
        case("R6 ata editada, Esc", scenario(edited=True), REPROCESS_BUTTON, mode="keyboard",
             answers=["escape"], dialogs=[no_ai_reprocess(DEFAULT_MODE, has_edits=True)],
             replace=[], focus_on_button=True, unchanged=True),
    ],
    "gerar ata": [
        case("G1 ata sem edição, confirma", scenario(ai=True), REGENERATE_BUTTON, mode="touch",
             answers=["confirm"],
             dialogs=[{**SIMPLE_MINUTES, "message": SIMPLE_MINUTES["message"] + AI_SEND}],
             replace=[False]),
        case("G2 ata editada, confirma", scenario(ai=True, edited=True), REGENERATE_BUTTON,
             mode="keyboard", answers=["confirm"],
             dialogs=[{**STRONG_REGENERATE,
                       "message": (
                           "Seu texto será substituído por uma ata nova do Claude. "
                           "Se a IA falhar, seu texto fica como está." + AI_SEND
                       )}],
             replace=[True]),
        case("G3 edição aberta, confirma", scenario(ai=True), REGENERATE_BUTTON, mode="touch",
             prep=("edit",), answers=["confirm"],
             dialogs=[{**STRONG_REGENERATE,
                       "message": (
                           "Seu texto será substituído por uma ata nova do Claude. "
                           "Se a IA falhar, seu texto fica como está." + AI_SEND
                       )}],
             replace=[True],
             editor_open=False),
        case("G4 sem ata, Gerar ata", scenario(ai=True, minutes=False), {"text": "Gerar ata"},
             mode="touch", answers=[], dialogs=[], replace=[False]),
        case("G5 409 de outro aparelho, cancela", scenario(ai=True, conflicts=1), REGENERATE_BUTTON,
             mode="touch", answers=["confirm", "cancel"],
             dialogs=[
                 {**SIMPLE_MINUTES, "message": SIMPLE_MINUTES["message"] + AI_SEND},
                 {**STRONG_REGENERATE,
                  "message": (
                      "Seu texto será substituído por uma ata nova do Claude. "
                      "Se a IA falhar, seu texto fica como está." + AI_SEND
                  )},
             ],
             replace=[False], focus_on_button=True),
        case("G6 409 de outro aparelho, confirma", scenario(ai=True, conflicts=1),
             REGENERATE_BUTTON,
             mode="keyboard", answers=["confirm", "confirm"],
             dialogs=[
                 {**SIMPLE_MINUTES, "message": SIMPLE_MINUTES["message"] + AI_SEND},
                 {**STRONG_REGENERATE,
                  "message": (
                      "Seu texto será substituído por uma ata nova do Claude. "
                      "Se a IA falhar, seu texto fica como está." + AI_SEND
                  )},
             ],
             replace=[False, True]),
        case("G7 ata editada, cancela", scenario(ai=True, edited=True), REGENERATE_BUTTON,
             mode="touch", answers=["cancel"],
             dialogs=[{**STRONG_REGENERATE,
                       "message": (
                           "Seu texto será substituído por uma ata nova do Claude. "
                           "Se a IA falhar, seu texto fica como está." + AI_SEND
                       )}],
             replace=[], focus_on_button=True,
             unchanged=True),
        case("G8 ata sem edição, Esc", scenario(ai=True), REGENERATE_BUTTON, mode="keyboard",
             answers=["escape"],
             dialogs=[{**SIMPLE_MINUTES, "message": SIMPLE_MINUTES["message"] + AI_SEND}],
             replace=[], focus_on_button=True,
             unchanged=True),
    ],
    "tela de falha": [
        case("F1 falha sem ata", scenario(status="failed", minutes=False),
             {"text": "Processar novamente"}, mode="touch", answers=[], dialogs=[],
             replace=["reprocess"]),
        case("F2 falha com ata guardada, confirma", scenario(status="failed"),
             {"text": "Processar novamente"}, mode="keyboard", answers=["confirm"],
             dialogs=[no_ai_reprocess(DEFAULT_MODE)], replace=["reprocess"]),
        case("F3 alternativo falhou com ata, modo padrão, cancela",
             scenario(status="failed", asr_provider="cohere_transcribe"),
             {"text": "Processar no modo padrão (já pronto no PC)"}, mode="touch",
             answers=["cancel"], dialogs=[no_ai_reprocess(DEFAULT_MODE)], replace=[],
             focus_on_button=True, unchanged=True),
        case("F4 falha sem ata com participante renomeado, confirma",
             scenario(status="failed", minutes=False, renamed=True),
             {"text": "Processar novamente"}, mode="keyboard", answers=["confirm"],
             dialogs=[no_ai_reprocess(DEFAULT_MODE, has_edits=True, has_minutes=False)],
             replace=["reprocess"]),
    ],
}

COMMON_JS = r"""
const VIEWPORT = __VIEWPORT__;
const REPLACE = /\/(reprocess|minutes\/regenerate)$/;
const replaceRequests = (items) => items
  .filter((item) => item.method === "POST" && REPLACE.test(item.path))
  .map((item) => (
    item.path.endsWith("/reprocess") ? "reprocess" : Boolean(item.body && item.body.force)
  ));
const apiOnly = (items) => items.filter((item) => !item.path.endsWith("/audio"));

function findTarget(doc, target) {
  if (target.selector) return doc.querySelector(target.selector);
  const buttons = [...doc.querySelectorAll("button")];
  return buttons.find((node) => node.textContent.trim() === target.text) || null;
}

async function quiet() {
  let last = -1;
  let stableSince = performance.now();
  for (;;) {
    const count = apiOnly(await apiRequests()).length;
    if (count !== last) { last = count; stableSince = performance.now(); }
    if (performance.now() - stableSince > 350) return;
    await sleep(40);
  }
}

const meetingScreen = (doc) => doc.querySelector("[data-meeting-title]")
  && doc.querySelector("#entrega, #processamento");

async function pressButton(doc, target) {
  const button = await waitFor(() => {
    const node = findTarget(doc, target);
    return node && !node.disabled ? node : null;
  }, `botão ${target.text || target.selector}`);
  const details = button.closest("details");
  if (details) details.open = true;
  button.click();
  return button;
}
"""

RUN_CASES = COMMON_JS + r"""
const CASES = __CASES__;

async function runCase(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.config.meetings[0].meeting.id}`, VIEWPORT);
  const doc = appDocument();
  await step("abriu");
  win.focus();
  await waitFor(() => meetingScreen(doc), "tela da reunião");
  const playerLabel = () => doc.querySelector(".audio-player-toggle").textContent.trim();
  for (const step of spec.prep) {
    if (step === "play") {
      doc.querySelector(".audio-player-toggle").click();
      await waitFor(() => playerLabel() === "Pausar", "áudio tocando");
    } else if (step === "edit") {
      findTarget(doc, { text: "Editar ata" }).click();
      await waitFor(() => doc.querySelector("#btn-save-minutes"), "editor aberto");
    }
  }
  const button = await waitFor(() => {
    const node = findTarget(doc, spec.target);
    return node && !node.disabled ? node : null;
  }, "botão do caso");
  await step("botão pronto");
  const details = button.closest("details");
  if (details) details.open = true;
  await quiet();
  const baseline = (await apiRequests()).length;
  const snapshotOf = (id) => {
    const node = doc.getElementById(id);
    return node ? node.innerHTML : null;
  };
  const before = { entrega: snapshotOf("entrega"), processamento: snapshotOf("processamento") };
  const dialog = doc.getElementById("confirm-dialog");
  let opens = 0;
  let wasOpen = dialog.open;
  const observer = new win.MutationObserver(() => {
    if (dialog.open && !wasOpen) opens += 1;
    wasOpen = dialog.open;
  });
  observer.observe(dialog, { attributes: true, attributeFilter: ["open"] });

  if (spec.mode === "touch") {
    // Toque não leva o foco ao botão (Safari no iPhone): o diálogo precisa saber de onde veio.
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
      cancel_label: cancel.textContent,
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
  await sleep(150);
  await quiet();
  const leftOpen = dialog.open;
  if (leftOpen) dialog.querySelector("[data-confirm-cancel]").click();
  observer.disconnect();
  const toggle = doc.querySelector(".audio-player-toggle");
  return {
    name: spec.name,
    dialogs,
    dialog_count: opens,
    dialog_left_open: leftOpen,
    replace: replaceRequests((await apiRequests()).slice(baseline)),
    focus_on_button: button.isConnected && doc.activeElement === button,
    playing: Boolean(toggle) && toggle.textContent.trim() === "Pausar",
    editor_open: Boolean(doc.querySelector("#btn-save-minutes")),
    unchanged: snapshotOf("entrega") === before.entrega
      && snapshotOf("processamento") === before.processamento,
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
"""


@pytest.fixture(scope="module")
def browser() -> Path:
    found = find_browser()
    if found is None:
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI sem Edge nem Chrome: o teste de navegador é obrigatório no CI.")
        pytest.skip("Edge ou Chrome não encontrado neste PC.")
    return found


def _mismatches(viewport: str, spec: dict[str, Any], got: dict[str, Any]) -> list[str]:
    where = f"[{viewport}] {spec['name']}"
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
        if item["cancel_label"] != "Cancelar":
            problems.append(f"diálogo {index + 1} com botão de cancelar {item['cancel_label']!r}")
        # Pergunta antes de enviar: o 1º diálogo vem antes de qualquer pedido; o do 409, depois
        # do único pedido recusado.
        if item["sent_before"] != index:
            problems.append(f"diálogo {index + 1} abriu depois de {item['sent_before']} pedido(s)")
    for key in ("focus_on_button", "playing", "editor_open", "unchanged"):
        if key in expect and got[key] != expect[key]:
            problems.append(f"{key}={got[key]}, esperado {expect[key]}")
    return [f"{where}: {problem}" for problem in problems]


def test_existing_minutes_are_never_replaced_without_confirmation(browser: Path) -> None:
    """CA-DC17.1 a CA-DC17.6: confirmação antes de substituir a ata, no celular e no desktop."""
    HealthResponse.model_validate(default_health())
    for specs in GROUPS.values():
        for spec in specs:
            for item in spec["config"]["meetings"]:
                MeetingDetailResponse.model_validate(item)

    failures: list[str] = []
    ran = 0
    with browser_harness(browser) as harness:
        for viewport, (width, height) in VIEWPORTS.items():
            for group in GROUPS.values():
                # Até 3 casos por abertura: cada abertura cabe com folga no limite de 30 s.
                for start in range(0, len(group), CASES_PER_OPENING):
                    specs = group[start:start + CASES_PER_OPENING]
                    viewport_json = json.dumps({"width": width, "height": height})
                    script = (RUN_CASES
                              .replace("__VIEWPORT__", viewport_json)
                              .replace("__CASES__", json.dumps(specs)))
                    results = harness.run(script)
                    assert [item["name"] for item in results] == [spec["name"] for spec in specs]
                    for spec, got in zip(specs, results, strict=True):
                        ran += 1
                        failures.extend(_mismatches(viewport, spec, got))
    assert ran == 2 * sum(len(specs) for specs in GROUPS.values())
    assert not failures, "\n".join(failures)


# --- Respostas atrasadas (review do PR #128) ---------------------------------------------------

OTHER_ID = "reuniao-ficticia-2"
OTHER_TITLE = "Outra reunião fictícia"
REGENERATE_PATH = f"/meetings/{MEETING_ID}/minutes/regenerate"
REPROCESS_PATH = f"/meetings/{MEETING_ID}/reprocess"
DELETE_DIALOG = {
    "title": "Excluir definitivamente?",
    "message": (
        "“Reunião fictícia de teste” será apagada do PC: áudio, transcrição e ata. Não há "
        "lixeira e não é possível desfazer."
    ),
    "ok": "Excluir definitivamente",
}

OVERLAP_JS = COMMON_JS + r"""
const SPECS = __SPECS__;
const dialogText = (dialog) => ({
  title: dialog.querySelector("[data-confirm-title]").textContent,
  message: dialog.querySelector("[data-confirm-message]").textContent,
  ok: dialog.querySelector("[data-confirm-ok]").textContent,
});

// Gerar ata novamente em andamento, "Excluir definitivamente" aberto, chega o 409.
async function runOverlap(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.meeting}`, VIEWPORT);
  const doc = appDocument();
  win.focus();
  await waitFor(() => meetingScreen(doc), "tela da reunião");
  await quiet();
  const baseline = (await apiRequests()).length;
  const sent = async () => (await apiRequests()).slice(baseline);
  const dialog = doc.getElementById("confirm-dialog");

  await pressButton(doc, { text: "Gerar ata novamente" });
  await waitFor(() => dialog.open, "diálogo de gerar a ata");
  dialog.querySelector("[data-confirm-ok]").click();
  await waitFor(
    async () => (await sent()).some((item) => item.path === spec.hold),
    "pedido retido",
  );
  await waitFor(() => !dialog.open, "diálogo de gerar fechado");
  await step("gerar em andamento");

  await pressButton(doc, { text: "Excluir definitivamente" });
  await waitFor(() => dialog.open, "diálogo de excluir");
  const before = dialogText(dialog);
  await release(spec.hold);
  // Tratado o 409, o app libera de novo o botão de gerar (antes e depois da correção).
  await waitFor(() => {
    const node = findTarget(doc, { text: "Gerar ata novamente" });
    return node && !node.disabled;
  }, "resposta 409 tratada");
  await sleep(300);
  await quiet();
  const after = { ...dialogText(dialog), open: dialog.open };
  await step(`diálogo de excluir: ${spec.answer}`);
  if (spec.answer === "confirm") {
    dialog.querySelector("[data-confirm-ok]").click();
  } else {
    dialog.querySelector("[data-confirm-cancel]").click();
  }
  await sleep(300);
  await quiet();
  const items = await sent();
  return {
    name: spec.name,
    before,
    after,
    regenerate: items
      .filter((item) => item.method === "POST" && item.path === spec.hold)
      .map((item) => Boolean(item.body && item.body.force)),
    deletes: items.filter((item) => item.method === "DELETE").length,
    dialog_open_at_end: dialog.open,
  };
}

const results = [];
for (const spec of SPECS) {
  try {
    results.push(await runOverlap(spec));
  } catch (error) {
    results.push({ name: spec.name, error: String((error && error.message) || error) });
  }
}
return results;
"""

CROSS_JS = COMMON_JS + r"""
const SPECS = __SPECS__;

// Pedido da reunião A em andamento; a pessoa abre a B e começa a editar a ata; chega a resposta.
async function runCross(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.meeting}`, VIEWPORT);
  const doc = appDocument();
  win.focus();
  await waitFor(() => meetingScreen(doc), "tela da reunião A");
  await quiet();
  const baseline = (await apiRequests()).length;
  const sent = async () => (await apiRequests()).slice(baseline);
  const dialog = doc.getElementById("confirm-dialog");

  await pressButton(doc, spec.target);
  await waitFor(() => dialog.open, "diálogo da reunião A");
  dialog.querySelector("[data-confirm-ok]").click();
  await waitFor(
    async () => (await sent()).some((item) => item.path === spec.hold),
    "pedido retido",
  );
  await waitFor(() => !dialog.open, "diálogo fechado");
  await step("pedido de A em andamento");

  win.location.hash = `#/reuniao/${spec.other}`;
  const title = () => {
    const node = doc.querySelector("[data-meeting-title]");
    return node ? node.textContent.trim() : null;
  };
  await waitFor(() => meetingScreen(doc) && title() === spec.other_title, "tela da reunião B");
  await pressButton(doc, { text: "Editar ata" });
  await waitFor(() => doc.querySelector("#btn-save-minutes"), "editor da B aberto");
  await quiet();
  await step("editando a B");

  let opens = 0;
  const observer = new win.MutationObserver(() => { if (dialog.open) opens += 1; });
  observer.observe(dialog, { attributes: true, attributeFilter: ["open"] });
  await release(spec.hold);
  await sleep(600);
  await quiet();
  observer.disconnect();
  const leftOpen = dialog.open;
  if (leftOpen) dialog.querySelector("[data-confirm-cancel]").click();
  const items = await sent();
  return {
    name: spec.name,
    hash: win.location.hash,
    title: title(),
    editor_open: Boolean(doc.querySelector("#btn-save-minutes")),
    loading: doc.body.textContent.includes("Carregando reunião"),
    dialogs_after_response: opens,
    dialog_left_open: leftOpen,
    regenerate: items
      .filter((item) => item.method === "POST" && item.path.endsWith("/minutes/regenerate"))
      .map((item) => Boolean(item.body && item.body.force)),
  };
}

const results = [];
for (const spec of SPECS) {
  try {
    results.push(await runCross(spec));
  } catch (error) {
    results.push({ name: spec.name, error: String((error && error.message) || error) });
  }
}
return results;
"""


def _run_each_viewport(browser: Path, script: str, specs: list[dict[str, Any]],
                       viewports: dict[str, tuple[int, int]] = VIEWPORTS
                       ) -> list[tuple[str, dict[str, Any], dict[str, Any]]]:
    runs = []
    with browser_harness(browser) as harness:
        for viewport, (width, height) in viewports.items():
            page = (script
                    .replace("__VIEWPORT__", json.dumps({"width": width, "height": height}))
                    .replace("__SPECS__", json.dumps(specs)))
            results = harness.run(page)
            assert [item["name"] for item in results] == [spec["name"] for spec in specs]
            runs.extend((viewport, spec, got) for spec, got in zip(specs, results, strict=True))
    return runs


def test_second_confirmation_never_takes_over_an_open_dialog(browser: Path) -> None:
    """Um diálogo aberto vale até a resposta da pessoa; o pedido que chega depois não confirma.

    Review do PR #128 (views.js): com "Gerar ata novamente" em andamento e "Excluir
    definitivamente" aberto, o ``409`` trocava o texto do diálogo e um toque mandava ``DELETE`` e
    ``regenerate force:true`` juntos.
    """
    config = {
        "health": AI_HEALTH,
        "meetings": [meeting_detail(MEETING_ID)],
        "regenerate_conflicts": {MEETING_ID: 1},
        "hold": [REGENERATE_PATH],
    }
    MeetingDetailResponse.model_validate(config["meetings"][0])
    specs = [
        {"name": "excluir aberto, chega o 409, Cancelar", "meeting": MEETING_ID,
         "hold": REGENERATE_PATH, "config": config, "answer": "cancel"},
        {"name": "excluir aberto, chega o 409, confirma a exclusão", "meeting": MEETING_ID,
         "hold": REGENERATE_PATH, "config": config, "answer": "confirm"},
    ]
    failures = []
    for viewport, spec, got in _run_each_viewport(browser, OVERLAP_JS, specs):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        if got["before"] != DELETE_DIALOG:
            failures.append(f"{where}: diálogo de excluir abriu com {got['before']}")
        if got["after"] != {**DELETE_DIALOG, "open": True}:
            failures.append(f"{where}: depois do 409 o diálogo virou {got['after']}")
        # Só o pedido sem `force`; o 409 que chega com o diálogo ocupado conta como cancelado.
        if got["regenerate"] != [False]:
            failures.append(f"{where}: pedidos de gerar a ata {got['regenerate']}, esperado "
                            "[False]")
        # A exclusão só sai quando a pessoa confirma com o texto da exclusão na tela.
        expected_deletes = 1 if spec["answer"] == "confirm" else 0
        if got["deletes"] != expected_deletes:
            failures.append(f"{where}: {got['deletes']} DELETE, esperado {expected_deletes}")
        if got["dialog_open_at_end"]:
            failures.append(f"{where}: diálogo continuou aberto depois da resposta")
    assert not failures, "\n".join(failures)


def test_late_response_leaves_the_other_meeting_alone(browser: Path) -> None:
    """A resposta do pedido da reunião A não mexe na tela nem na edição aberta da reunião B.

    Review do PR #128 (app.js): a resposta do reprocessar de A limpava a tela da B, que ficava
    em "Carregando reunião…". No gerar a ata, o ``409`` de A abria o diálogo forte sobre a B.
    """
    base = {
        "health": AI_HEALTH,
        "meetings": [
            meeting_detail(MEETING_ID),
            meeting_detail(OTHER_ID, title=OTHER_TITLE),
        ],
    }
    for item in base["meetings"]:
        MeetingDetailResponse.model_validate(item)
    common = {"meeting": MEETING_ID, "other": OTHER_ID, "other_title": OTHER_TITLE}
    specs = [
        {**common, "name": "reprocessar A, editar B, chega o 202", "target": REPROCESS_BUTTON,
         "hold": REPROCESS_PATH, "config": {**base, "hold": [REPROCESS_PATH]}},
        {**common, "name": "gerar a ata de A, editar B, chega o 409", "target": REGENERATE_BUTTON,
         "hold": REGENERATE_PATH,
         "config": {**base, "hold": [REGENERATE_PATH],
                    "regenerate_conflicts": {MEETING_ID: 1}}},
    ]
    failures = []
    for viewport, spec, got in _run_each_viewport(browser, CROSS_JS, specs):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        expected = {
            "hash": f"#/reuniao/{OTHER_ID}",
            "title": OTHER_TITLE,
            "editor_open": True,
            "loading": False,
            "dialogs_after_response": 0,
            "dialog_left_open": False,
        }
        for key, value in expected.items():
            if got[key] != value:
                failures.append(f"{where}: {key}={got[key]!r}, esperado {value!r}")
        if spec["hold"] == REGENERATE_PATH and got["regenerate"] != [False]:
            failures.append(f"{where}: pedidos de gerar a ata {got['regenerate']}, esperado "
                            "[False]")
    assert not failures, "\n".join(failures)


# --- Player: erro da fonte certa e fala visível (W5) -------------------------------------------

# As duas primeiras são 1280x800 e 390x844 com zoom de 200%.
PLAYER_VIEWPORTS = {
    "200% do desktop 640x400": (640, 400),
    "200% do celular 195x422": (195, 422),
    "celular 390x844": (390, 844),
    "desktop 1280x800": (1280, 800),
}
STATUS_PATH = f"/meetings/{MEETING_ID}/status"
AUDIO_ERROR = (
    "Não foi possível abrir o áudio desta reunião. A transcrição e a ata continuam disponíveis."
)
EXPIRED = {"method": "GET", "path": STATUS_PATH, "status": 401, "code": "unauthorized"}
PLAYING = {"error_hidden": True, "text": "", "label": "Pausar", "paused": False, "pairing": False}
FAILED = {"error_hidden": False, "text": AUDIO_ERROR, "label": "Tocar", "paused": True,
          "pairing": False}

PLAYER_COMMON_JS = COMMON_JS + r"""
const SPECS = __SPECS__;

// Abre a reunião com a transcrição aberta. O <audio> do player nunca entra no DOM: o roteiro o
// alcança pela primeira chamada a play().
async function openPlayer(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.meeting}`, VIEWPORT);
  const doc = appDocument();
  win.focus();
  await waitFor(
    () => meetingScreen(doc) && doc.querySelector(".audio-player-toggle"), "tela da reunião");
  await quiet();
  const used = [];
  const proto = win.HTMLMediaElement.prototype;
  const originalPlay = proto.play;
  proto.play = function play() {
    if (!used.includes(this)) used.push(this);
    return originalPlay.call(this);
  };
  doc.getElementById("apoio-transcricao").open = true;
  const toggle = doc.querySelector(".audio-player-toggle");
  const box = doc.querySelector(".audio-player-error");
  return {
    win,
    doc,
    toggle,
    box,
    async play() {
      toggle.click();
      await waitFor(() => toggle.textContent.trim() === "Pausar", "áudio tocando");
      await sleep(100);
    },
    fail() {
      used[0].dispatchEvent(new win.Event("error"));
    },
    async statusRequests() {
      return (await apiRequests()).filter((item) => item.path.endsWith("/status")).length;
    },
    read() {
      return {
        error_hidden: box.hidden,
        text: box.querySelector(".audio-player-error-text").textContent,
        label: toggle.textContent.trim(),
        paused: used[0].paused,
        pairing: doc.getElementById("pair-dialog").open,
      };
    },
  };
}

async function runAll(run) {
  const results = [];
  for (const spec of SPECS) {
    try {
      results.push({ name: spec.name, ...(await run(spec)) });
    } catch (error) {
      results.push({ name: spec.name, error: String((error && error.message) || error) });
    }
  }
  return results;
}
"""

# /status retido, novo toque (fonte nova), resposta antiga liberada.
LATE_ERROR_JS = PLAYER_COMMON_JS + r"""
return runAll(async (spec) => {
  const app = await openPlayer(spec);
  await app.play();
  app.fail();
  await waitFor(async () => (await app.statusRequests()) === 1, "status retido");
  await app.play();
  await release(spec.hold);
  await sleep(500);
  const late = app.read();
  if (!spec.fail_again) return { late };
  app.fail();
  await waitFor(() => !app.box.hidden, "erro da fonte nova", 3000).catch(() => false);
  await sleep(100);
  return { late, next: app.read() };
});
"""

CURRENT_ERROR_JS = PLAYER_COMMON_JS + r"""
return runAll(async (spec) => {
  const app = await openPlayer(spec);
  const { win, doc } = app;
  if (spec.kind === "rede") {
    const originalFetch = win.fetch.bind(win);
    win.fetch = (input, init) => (String(input.url || input).includes("/status")
      ? Promise.reject(new win.TypeError("Failed to fetch"))
      : originalFetch(input, init));
  }
  await app.play();
  app.fail();
  let asked = null;
  if (spec.kind === "401") {
    await waitFor(() => doc.getElementById("pair-dialog").open, "pareamento");
    asked = app.read();
    doc.getElementById("pair-cancel").click();
  }
  if (spec.kind === "outra reunião") {
    await waitFor(async () => (await app.statusRequests()) === 1, "status retido");
    win.location.hash = `#/reuniao/${spec.other}`;
    await waitFor(() => {
      const node = doc.querySelector("[data-meeting-title]");
      return node && node.textContent.trim() === spec.other_title;
    }, "tela da outra reunião");
    await release(spec.hold);
  }
  if (spec.kind === "erro" || spec.kind === "401") {
    await waitFor(() => !app.box.hidden, "erro na tela");
  } else {
    // Aqui o esperado é nada aparecer: não há condição para aguardar.
    await sleep(500);
  }
  return {
    asked,
    screen: app.read(),
    banner: !doc.getElementById("offline-banner").hidden,
    alert_role: app.box.getAttribute("role"),
  };
});
"""

# Fala focada, erro da fonte atual: onde a fala fica e se o app rolou a tela.
SPEECH_JS = PLAYER_COMMON_JS + r"""
return runAll(async (spec) => {
  const app = await openPlayer(spec);
  const { win, doc } = app;
  await app.play();
  const segment = doc.getElementById("trecho-1");
  const speech = spec.focus === "tempo" ? segment.querySelector(".time-link") : segment;
  const focused = spec.focus === "outro" ? app.toggle : speech;
  if (spec.away) {
    win.scrollTo(0, 0);
  } else {
    speech.scrollIntoView({ block: "start" });
  }
  focused.focus({ preventScroll: true });
  await sleep(100);
  const measure = () => {
    const rect = speech.getBoundingClientRect();
    return {
      top: rect.top,
      bottom: rect.bottom,
      player_base: app.box.closest(".audio-player").getBoundingClientRect().bottom,
      window: win.innerHeight,
      scroll: win.scrollY,
      focused: doc.activeElement === focused,
    };
  };
  const before = measure();
  let app_scrolls = 0;
  const count = (owner, name) => {
    const original = owner[name];
    owner[name] = function counted(...args) {
      app_scrolls += 1;
      return original.apply(this, args);
    };
  };
  count(win.Element.prototype, "scrollIntoView");
  count(win, "scrollBy");
  count(win, "scrollTo");
  app.fail();
  await waitFor(() => !app.box.hidden, "erro na tela");
  await sleep(250);
  return { before, after: measure(), app_scrolls };
});
"""

# Fala comprida: a altura é fixada na página do teste a partir do espaço livre com o erro aberto
# (plan.md §5.1, "Fala comprida").
LONG_SPEECH_JS = PLAYER_COMMON_JS + r"""
return runAll(async (spec) => {
  const app = await openPlayer(spec);
  const { win, doc, box } = app;
  await app.play();
  const player = box.closest(".audio-player");
  const slot = doc.getElementById("audio-player-slot");
  const message = box.querySelector(".audio-player-error-text");
  // Mostra o erro só para medir o player com ele, e esconde de novo.
  box.hidden = false;
  message.textContent = spec.message;
  const bar = doc.querySelector(".tab-bar");
  const under = win.getComputedStyle(bar).position === "fixed"
    && bar.getBoundingClientRect().top > 1
    ? win.innerHeight - bar.getBoundingClientRect().top : 0;
  const free = win.innerHeight - under - (parseFloat(win.getComputedStyle(slot).top) || 0)
    - (player.getBoundingClientRect().bottom - slot.getBoundingClientRect().top);
  box.hidden = true;
  message.textContent = "";
  const speech = doc.getElementById(spec.segment);
  const height = free + spec.extra;
  speech.style.boxSizing = "border-box";
  speech.style.height = `${height}px`;
  speech.scrollIntoView({ block: "start" });
  speech.focus({ preventScroll: true });
  await sleep(100);
  app.fail();
  await waitFor(() => !box.hidden, "erro na tela");
  await sleep(250);
  const rect = speech.getBoundingClientRect();
  return {
    height,
    top: rect.top,
    bottom: rect.bottom,
    player_base: player.getBoundingClientRect().bottom,
    window: win.innerHeight,
    focused: doc.activeElement === speech,
  };
});
"""

ANNOUNCE_JS = PLAYER_COMMON_JS + r"""
return runAll(async (spec) => {
  const app = await openPlayer(spec);
  const { win, doc } = app;
  await app.play();
  const segment = doc.getElementById("trecho-1");
  segment.scrollIntoView({ block: "start" });
  segment.focus({ preventScroll: true });
  let focus_calls = 0;
  const originalFocus = win.HTMLElement.prototype.focus;
  win.HTMLElement.prototype.focus = function focus(...args) {
    focus_calls += 1;
    return originalFocus.apply(this, args);
  };
  app.fail();
  await waitFor(() => !app.box.hidden, "erro na tela");
  await sleep(250);
  return {
    role: app.box.getAttribute("role"),
    text: app.box.querySelector(".audio-player-error-text").textContent,
    focused: doc.activeElement === segment,
    focus_calls,
  };
});
"""


def _player_spec(name: str, **extra: Any) -> dict[str, Any]:
    config = extra.pop("config", None) or {"meetings": [meeting_detail(MEETING_ID)]}
    for item in config["meetings"]:
        MeetingDetailResponse.model_validate(item)
    return {"name": name, "meeting": MEETING_ID, "config": config, **extra}


def _problems(where: str, got: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    return [f"{where}: {key}={got[key]!r}, esperado {value!r}"
            for key, value in expected.items() if got[key] != value]


def test_late_error_from_old_source_is_ignored(browser: Path) -> None:
    """CA-99.1 e CA-99.3: a resposta atrasada de uma fonte substituída não muda a tela."""
    meetings = [meeting_detail(MEETING_ID)]
    specs = [
        _player_spec("status atrasado", hold=STATUS_PATH, fail_again=True,
                     config={"meetings": meetings, "hold": [STATUS_PATH]}),
        _player_spec("401 atrasado", hold=STATUS_PATH, fail_again=False,
                     config={"meetings": meetings, "hold": [STATUS_PATH],
                             "failures": [EXPIRED]}),
    ]
    failures: list[str] = []
    for viewport, spec, got in _run_each_viewport(browser, LATE_ERROR_JS, specs,
                                                  PLAYER_VIEWPORTS):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        failures.extend(_problems(where, got["late"], PLAYING))
        # A fonte nova que também falha gera o próprio erro.
        if spec["fail_again"]:
            failures.extend(_problems(f"{where}, fonte nova", got["next"], FAILED))
    assert not failures, "\n".join(failures)


def test_current_source_errors_still_reach_the_user(browser: Path) -> None:
    """CA-99.2: erro atual aparece, 401 pede pareamento, rede vai ao banner, outra reunião não."""
    other = meeting_detail(OTHER_ID, title=OTHER_TITLE)
    specs = [
        _player_spec("erro da fonte atual", kind="erro"),
        _player_spec("401 da fonte atual", kind="401",
                     config={"meetings": [meeting_detail(MEETING_ID)], "failures": [EXPIRED]}),
        _player_spec("queda de rede", kind="rede"),
        _player_spec("outra reunião", kind="outra reunião", hold=STATUS_PATH, other=OTHER_ID,
                     other_title=OTHER_TITLE,
                     config={"meetings": [meeting_detail(MEETING_ID), other],
                             "hold": [STATUS_PATH]}),
    ]
    quiet_screen = {"error_hidden": True, "text": "", "label": "Tocar", "pairing": False}
    failures: list[str] = []
    for viewport, spec, got in _run_each_viewport(browser, CURRENT_ERROR_JS, specs,
                                                  PLAYER_VIEWPORTS):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        kind = spec["kind"]
        expected = FAILED if kind in {"erro", "401"} else quiet_screen
        failures.extend(_problems(where, got["screen"], expected))
        if got["banner"] != (kind == "rede"):
            failures.append(f"{where}: banner offline visível={got['banner']}")
        if got["alert_role"] != "alert":
            failures.append(f"{where}: erro sem role=alert")
        # O pareamento abre antes de qualquer mensagem de erro.
        if kind == "401" and (not got["asked"]["pairing"] or not got["asked"]["error_hidden"]):
            failures.append(f"{where}: 401 sem pareamento antes do erro: {got['asked']}")
    assert not failures, "\n".join(failures)


def test_focused_speech_stays_visible_after_error(browser: Path) -> None:
    """CA-100.1 e CA-100.3: a fala focada fica entre o player e o fim da janela."""
    specs = [
        _player_spec("fala focada", focus="fala", away=False),
        _player_spec("tempo da fala focado", focus="tempo", away=False),
        _player_spec("fala longe da janela", focus="fala", away=True),
        _player_spec("foco em outra coisa", focus="outro", away=False),
    ]
    failures: list[str] = []
    for viewport, spec, got in _run_each_viewport(browser, SPEECH_JS, specs, PLAYER_VIEWPORTS):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        before, after = got["before"], got["after"]
        seen = (f"fala {after['top']:.0f} a {after['bottom']:.0f} px, base do player "
                f"{after['player_base']:.0f}, janela {after['window']}")
        if not after["focused"]:
            failures.append(f"{where}: o foco mudou")
        if spec["away"]:
            # Só vale se a fala começou mesmo fora do espaço visível.
            if not (before["top"] >= before["window"]
                    or before["bottom"] <= max(before["player_base"], 0)):
                failures.append(f"{where}: cenário inválido, a fala começou visível")
            if after["scroll"] != before["scroll"] or got["app_scrolls"]:
                failures.append(f"{where}: a tela rolou de {before['scroll']} para "
                                f"{after['scroll']} ({got['app_scrolls']} chamada(s))")
        elif spec["focus"] == "outro":
            if got["app_scrolls"]:
                failures.append(f"{where}: o app rolou a tela {got['app_scrolls']} vez(es)")
        elif (after["top"] < after["player_base"] - 0.5
              or after["bottom"] > after["window"] + 0.5):
            failures.append(f"{where}: fala fora do espaço visível: {seen}")
    assert not failures, "\n".join(failures)


def test_long_focused_speech_fits_or_shows_its_start(browser: Path) -> None:
    """CA-100.1 (fala comprida): inteira quando cabe; quando não cabe, aparece desde o começo."""
    specs = [
        _player_spec(f"{label}, {case}", segment=segment, extra=extra, message=AUDIO_ERROR)
        for segment, label in (("trecho-1", "primeira fala"), ("trecho-2", "segunda fala"))
        for case, extra in (("cabe", -4), ("não cabe", 100))
    ]
    failures: list[str] = []
    for viewport, spec, got in _run_each_viewport(browser, LONG_SPEECH_JS, specs,
                                                  PLAYER_VIEWPORTS):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        top, bottom, base = got["top"], got["bottom"], got["player_base"]
        seen = (f"fala {top:.0f} a {bottom:.0f} px, base do player {base:.0f}, "
                f"janela {got['window']}")
        if not got["focused"]:
            failures.append(f"{where}: o foco mudou")
        if abs((bottom - top) - got["height"]) > 1:
            failures.append(f"{where}: cenário inválido, altura {got['height']:.0f} px: {seen}")
        if spec["extra"] < 0:
            if top < base - 1 or bottom > got["window"] + 1:
                failures.append(f"{where}: fala fora do espaço visível: {seen}")
        elif not base - 1 <= top <= base + 8 + 1:
            failures.append(f"{where}: começo da fala fora do lugar: {seen}")
    assert not failures, "\n".join(failures)


def test_error_announcement_and_focus_are_preserved(browser: Path) -> None:
    """CA-100.2: o erro é anunciado por ``role="alert"`` sem o app mexer no foco."""
    specs = [_player_spec("erro com a fala focada")]
    expected = {"role": "alert", "text": AUDIO_ERROR, "focused": True, "focus_calls": 0}
    failures: list[str] = []
    for viewport, spec, got in _run_each_viewport(browser, ANNOUNCE_JS, specs, PLAYER_VIEWPORTS):
        where = f"[{viewport}] {spec['name']}"
        if "error" in got:
            failures.append(f"{where}: roteiro interrompido: {got['error']}")
            continue
        failures.extend(_problems(where, got, expected))
    assert not failures, "\n".join(failures)
