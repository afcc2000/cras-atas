"""Onda 4 no navegador de verdade (plano §4.2 e §5.1).

W1 (DC-17, RF-11): a ata existente nunca é substituída sem confirmação. O app real roda num
Edge/Chrome headless contra a API simulada de ``browser_harness``; cada caso conta os diálogos
abertos e os pedidos que substituem a ata (``/reprocess`` e ``/minutes/regenerate``).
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


def scenario(**detail: Any) -> dict[str, Any]:
    conflicts = detail.pop("conflicts", 0)
    config: dict[str, Any] = {"meetings": [meeting_detail(MEETING_ID, **detail)]}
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


# Tabela do §4.1 + falha com ata guardada + 409 + cancelar/Esc, por toque e por teclado.
GROUPS: dict[str, list[dict[str, Any]]] = {
    "reprocessar": [
        case("R1 ata sem edição, confirma", scenario(), REPROCESS_BUTTON, mode="touch",
             answers=["confirm"], dialogs=[simple_all(DEFAULT_MODE)], replace=["reprocess"]),
        case("R2 ata editada, confirma", scenario(edited=True), REPROCESS_BUTTON,
             mode="keyboard", answers=["confirm"], dialogs=[strong_reprocess(DEFAULT_MODE)],
             replace=["reprocess"]),
        case("R3 participante renomeado, confirma", scenario(renamed=True), REPROCESS_BUTTON,
             mode="touch", answers=["confirm"], dialogs=[strong_reprocess(DEFAULT_MODE)],
             replace=["reprocess"]),
        case("R4 edição aberta, confirma", scenario(), REPROCESS_BUTTON, mode="keyboard",
             prep=("edit",), answers=["confirm"], dialogs=[strong_reprocess(DEFAULT_MODE)],
             replace=["reprocess"], editor_open=False),
        case("R5 toque com áudio tocando, cancela", scenario(), REPROCESS_BUTTON, mode="touch",
             prep=("play",), answers=["cancel"], dialogs=[simple_all(DEFAULT_MODE)], replace=[],
             playing=True, focus_on_button=True, unchanged=True),
        case("R6 ata editada, Esc", scenario(edited=True), REPROCESS_BUTTON, mode="keyboard",
             answers=["escape"], dialogs=[strong_reprocess(DEFAULT_MODE)], replace=[],
             focus_on_button=True, unchanged=True),
    ],
    "gerar ata": [
        case("G1 ata sem edição, confirma", scenario(), REGENERATE_BUTTON, mode="touch",
             answers=["confirm"], dialogs=[SIMPLE_MINUTES], replace=[False]),
        case("G2 ata editada, confirma", scenario(edited=True), REGENERATE_BUTTON,
             mode="keyboard", answers=["confirm"], dialogs=[STRONG_REGENERATE], replace=[True]),
        case("G3 edição aberta, confirma", scenario(), REGENERATE_BUTTON, mode="touch",
             prep=("edit",), answers=["confirm"], dialogs=[STRONG_REGENERATE], replace=[True],
             editor_open=False),
        case("G4 sem ata, Gerar ata", scenario(minutes=False), {"text": "Gerar ata"},
             mode="touch", answers=[], dialogs=[], replace=[False]),
        case("G5 409 de outro aparelho, cancela", scenario(conflicts=1), REGENERATE_BUTTON,
             mode="touch", answers=["confirm", "cancel"],
             dialogs=[SIMPLE_MINUTES, STRONG_REGENERATE], replace=[False], focus_on_button=True),
        case("G6 409 de outro aparelho, confirma", scenario(conflicts=1), REGENERATE_BUTTON,
             mode="keyboard", answers=["confirm", "confirm"],
             dialogs=[SIMPLE_MINUTES, STRONG_REGENERATE], replace=[False, True]),
        case("G7 ata editada, cancela", scenario(edited=True), REGENERATE_BUTTON, mode="touch",
             answers=["cancel"], dialogs=[STRONG_REGENERATE], replace=[], focus_on_button=True,
             unchanged=True),
        case("G8 ata sem edição, Esc", scenario(), REGENERATE_BUTTON, mode="keyboard",
             answers=["escape"], dialogs=[SIMPLE_MINUTES], replace=[], focus_on_button=True,
             unchanged=True),
    ],
    "tela de falha": [
        case("F1 falha sem ata", scenario(status="failed", minutes=False),
             {"text": "Processar novamente"}, mode="touch", answers=[], dialogs=[],
             replace=["reprocess"]),
        case("F2 falha com ata guardada, confirma", scenario(status="failed"),
             {"text": "Processar novamente"}, mode="keyboard", answers=["confirm"],
             dialogs=[simple_all(DEFAULT_MODE)], replace=["reprocess"]),
        case("F3 alternativo falhou com ata, modo padrão, cancela",
             scenario(status="failed", asr_provider="cohere_transcribe"),
             {"text": "Processar no modo padrão (já pronto no PC)"}, mode="touch",
             answers=["cancel"], dialogs=[simple_all(DEFAULT_MODE)], replace=[],
             focus_on_button=True, unchanged=True),
        case("F4 falha sem ata com participante renomeado, confirma",
             scenario(status="failed", minutes=False, renamed=True),
             {"text": "Processar novamente"}, mode="keyboard", answers=["confirm"],
             dialogs=[strong_reprocess(DEFAULT_MODE)], replace=["reprocess"]),
    ],
}

RUN_CASES = r"""
const VIEWPORT = __VIEWPORT__;
const CASES = __CASES__;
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

async function runCase(spec) {
  await step(`${spec.name}: configura`);
  await configure(spec.config);
  const win = await openApp(`#/reuniao/${spec.config.meetings[0].meeting.id}`, VIEWPORT);
  const doc = appDocument();
  await step("abriu");
  win.focus();
  const meetingScreen = () => doc.querySelector("[data-meeting-title]")
    && doc.querySelector("#entrega, #processamento");
  await waitFor(meetingScreen, "tela da reunião");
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
