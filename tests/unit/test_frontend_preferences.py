"""PF (plano visual §4.1, V1): comportamento de `preferences.js` e `viewport.js`.

Os módulos rodam de verdade num Edge/Chrome headless, servidos pelo `browser_harness` a partir de
`frontend/`. Nenhuma página do app os carrega ainda (quem liga é a V4): o roteiro importa cada
módulo direto, com `?caso=N` para ter uma instância nova a cada cenário.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from tests.integration.browser_harness import BrowserHarness, browser_harness, find_browser

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "frontend" / "js"


@pytest.fixture(scope="module")
def harness() -> Iterator[BrowserHarness]:
    path = find_browser()
    if path is None:
        message = "Edge ou Chrome não encontrado nos caminhos padrão do Windows"
        if os.environ.get("CI") == "true":
            pytest.fail(f"{message}: no CI a falta de navegador é falha, não teste pulado")
        pytest.skip(message)
    with browser_harness(path) as running:
        yield running


def _exported(source: str) -> set[str]:
    return set(re.findall(r"\bexport\s+function\s+([A-Za-z_$][\w$]*)", source))


PREFERENCES_JS = r"""
const root = document.documentElement;
const KEY = "cras_reduce_transparency";
let n = 0;
const fresh = () => import(`/js/preferences.js?caso=${++n}`);
const state = () => ({ glass: root.getAttribute("data-glass"), stored: localStorage.getItem(KEY) });
const out = {};

localStorage.clear();
root.removeAttribute("data-glass");
let m = await fresh();
out.exports = Object.keys(m).sort();
out.defaultInit = { ret: m.initPreferences(), get: m.getReduceTransparency(), ...state() };
out.turnOn = { ret: m.setReduceTransparency(true), get: m.getReduceTransparency(), ...state() };
out.turnOff = { ret: m.setReduceTransparency(false), get: m.getReduceTransparency(), ...state() };
out.notTrue = { ret: m.setReduceTransparency("1"), get: m.getReduceTransparency(), ...state() };

localStorage.setItem(KEY, "1");
root.setAttribute("data-glass", "on");
m = await fresh();
out.storedOn = { ret: m.initPreferences(), get: m.getReduceTransparency(), ...state() };

localStorage.setItem(KEY, "true");
root.removeAttribute("data-glass");
m = await fresh();
out.storedOther = { ret: m.initPreferences(), get: m.getReduceTransparency(), ...state() };

localStorage.clear();
root.removeAttribute("data-glass");
const proto = Storage.prototype;
const saved = { getItem: proto.getItem, setItem: proto.setItem, removeItem: proto.removeItem };
const blocked = () => { throw new DOMException("bloqueado", "SecurityError"); };
proto.getItem = blocked;
proto.setItem = blocked;
proto.removeItem = blocked;
try {
  m = await fresh();
  out.blockedInit = { ret: m.initPreferences(), get: m.getReduceTransparency(),
                      glass: root.getAttribute("data-glass") };
  out.blockedOn = { ret: m.setReduceTransparency(true), get: m.getReduceTransparency(),
                    glass: root.getAttribute("data-glass") };
  out.blockedOff = { ret: m.setReduceTransparency(false), get: m.getReduceTransparency(),
                     glass: root.getAttribute("data-glass") };
} finally {
  Object.assign(proto, saved);
}
out.blockedKeys = Object.keys(localStorage);
localStorage.clear();
return out;
"""


def test_preference_contract(harness: BrowserHarness) -> None:
    """Plano V1: chave `"1"` ligada e removida ao desligar; ligar tira `data-glass`."""
    source = (JS / "preferences.js").read_text(encoding="utf-8")
    for veto in ("sessionStorage", "indexedDB", "document.cookie"):
        assert veto not in source

    out: dict[str, Any] = harness.run(PREFERENCES_JS)
    assert out["exports"] == ["getReduceTransparency", "initPreferences", "setReduceTransparency"]
    # Sem nada guardado: opção desligada, vidro permitido.
    assert out["defaultInit"] == {"ret": False, "get": False, "glass": "on", "stored": None}
    # Ligar guarda "1" e tira a permissão; desligar apaga a chave e devolve a permissão.
    assert out["turnOn"] == {"ret": True, "get": True, "glass": None, "stored": "1"}
    assert out["turnOff"] == {"ret": False, "get": False, "glass": "on", "stored": None}
    assert out["notTrue"] == {"ret": False, "get": False, "glass": "on", "stored": None}
    # A escolha guardada vale na próxima visita, mesmo com a raiz vinda com o atributo.
    assert out["storedOn"] == {"ret": True, "get": True, "glass": None, "stored": "1"}
    assert out["storedOther"] == {"ret": False, "get": False, "glass": "on", "stored": "true"}
    # localStorage bloqueado: nenhum erro, padrão na leitura e a escolha vale só na visita.
    assert out["blockedInit"] == {"ret": False, "get": False, "glass": "on"}
    assert out["blockedOn"] == {"ret": True, "get": True, "glass": None}
    assert out["blockedOff"] == {"ret": False, "get": False, "glass": "on"}
    assert out["blockedKeys"] == []


VIEWPORT_JS = r"""
const root = document.documentElement;
const m = await import(`/js/viewport.js?caso=${Date.now()}`);
const out = { exports: Object.keys(m).sort() };
const cases = __CASES__;
out.pure = cases.map((args) => m.readKeyboard(args));

const field = (html) => {
  const holder = document.createElement("div");
  holder.innerHTML = html;
  const el = holder.firstElementChild;
  document.body.append(el);
  return el;
};
const input = field('<input type="text" aria-label="campo">');
const area = field('<textarea aria-label="texto"></textarea>');
const check = field('<input type="checkbox" aria-label="marcar">');
const readonly = field('<input type="text" readonly aria-label="só leitura">');
const button = field('<button type="button">botão</button>');
const editable = field('<div contenteditable="true" aria-label="editável"></div>');
const read = () => ({
  keyboard: root.getAttribute("data-keyboard"),
  inset: root.style.getPropertyValue("--keyboard-inset"),
});

class FakeViewport extends EventTarget {}
const fake = new FakeViewport();
fake.height = innerHeight;
fake.offsetTop = 0;
fake.scale = 1;
const original = Object.getOwnPropertyDescriptor(window, "visualViewport");
Object.defineProperty(window, "visualViewport", { configurable: true, get: () => fake });
const fire = (target, type) => target.dispatchEvent(
  type.startsWith("focus") ? new FocusEvent(type, { bubbles: true }) : new Event(type));
const steps = {};
let stop = null;
try {
  out.fakeInstalled = window.visualViewport === fake;
  document.activeElement?.blur();
  fake.height = innerHeight - 300;
  stop = m.initViewport();
  steps.initWithoutFocus = read();

  input.focus();
  fire(document, "focusin");
  steps.focusin = read();

  fake.height = innerHeight;
  fire(fake, "resize");
  steps.resizeClosed = read();

  fake.height = innerHeight - 200;
  fire(fake, "scroll");
  steps.scrollOpen = read();

  fake.height = innerHeight - 250;
  fire(fake, "resize");
  steps.resizeOpen = read();

  input.blur();
  fire(document, "focusout");
  steps.focusout = read();

  fake.scale = 2;
  input.focus();
  fire(document, "focusin");
  steps.pinchZoom = read();
  fake.scale = 1;

  for (const [name, el] of Object.entries({ area, check, readonly, button, editable })) {
    el.focus();
    fire(document, "focusin");
    steps[name] = read();
  }

  input.focus();
  fake.height = innerHeight - 180;
  fire(fake, "resize");
  steps.beforeStop = read();
  stop();
  steps.afterStop = read();
  fake.height = innerHeight - 300;
  fire(fake, "resize");
  fire(fake, "scroll");
  fire(document, "focusin");
  steps.afterStopEvents = read();

  Object.defineProperty(window, "visualViewport", { configurable: true, get: () => undefined });
  const noop = m.initViewport();
  input.focus();
  fire(document, "focusin");
  steps.withoutVisualViewport = { ...read(), returnsFunction: typeof noop === "function" };
  noop();
} finally {
  if (original) {
    Object.defineProperty(window, "visualViewport", original);
  } else {
    delete window.visualViewport;
  }
}
out.steps = steps;
return out;
"""

# innerHeight 800: ocupado = max(0, 800 - height - offsetTop), zerado com zoom de pinça.
KEYBOARD_CASES: list[tuple[dict[str, Any], dict[str, Any]]] = [
    ({"innerHeight": 800, "height": 800, "offsetTop": 0, "scale": 1, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 680, "offsetTop": 0, "scale": 1, "typing": True},
     {"open": True, "inset": 120}),
    ({"innerHeight": 800, "height": 681, "offsetTop": 0, "scale": 1, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 0, "scale": 1, "typing": True},
     {"open": True, "inset": 300}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 0, "scale": 1, "typing": False},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 0, "scale": 1.5, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 0, "scale": 0.5, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 100, "scale": 1, "typing": True},
     {"open": True, "inset": 200}),
    ({"innerHeight": 800, "height": 600, "offsetTop": 81, "scale": 1, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 700, "offsetTop": 200, "scale": 1, "typing": True},
     {"open": False, "inset": 0}),
    ({"innerHeight": 800, "height": 500, "offsetTop": 0, "scale": 1, "typing": "sim"},
     {"open": False, "inset": 0}),
]


def test_viewport_contract(harness: BrowserHarness) -> None:
    """Spec "Teclado do celular": função pura testada com números e ouvintes de verdade."""
    script = VIEWPORT_JS.replace("__CASES__", json.dumps([case for case, _ in KEYBOARD_CASES]))
    out: dict[str, Any] = harness.run(script)
    assert out["exports"] == ["initViewport", "readKeyboard"]
    for (args, expected), got in zip(KEYBOARD_CASES, out["pure"], strict=True):
        assert got == expected, args

    assert out["fakeInstalled"] is True
    closed = {"keyboard": None, "inset": ""}
    steps = out["steps"]
    # Sem foco em campo de texto, o teclado não conta como aberto.
    assert steps["initWithoutFocus"] == closed
    # Cada ouvinte, sozinho, atualiza a raiz: focusin, resize, scroll e focusout.
    assert steps["focusin"] == {"keyboard": "open", "inset": "300px"}
    assert steps["resizeClosed"] == closed
    assert steps["scrollOpen"] == {"keyboard": "open", "inset": "200px"}
    assert steps["resizeOpen"] == {"keyboard": "open", "inset": "250px"}
    assert steps["focusout"] == closed
    assert steps["pinchZoom"] == closed
    # Campo de texto: textarea e contenteditable sim; caixa, só leitura e botão não.
    assert steps["area"] == {"keyboard": "open", "inset": "250px"}
    assert steps["editable"] == {"keyboard": "open", "inset": "250px"}
    for name in ("check", "readonly", "button"):
        assert steps[name] == closed, name
    # A função devolvida desliga os ouvintes e limpa a raiz.
    assert steps["beforeStop"] == {"keyboard": "open", "inset": "180px"}
    assert steps["afterStop"] == closed
    assert steps["afterStopEvents"] == closed
    # Sem visualViewport, nada acontece.
    assert steps["withoutVisualViewport"] == {**closed, "returnsFunction": True}


def test_modules_export_only_the_contract() -> None:
    """Os nomes do plano V1 continuam exportados, sem depender do navegador."""
    assert _exported((JS / "preferences.js").read_text(encoding="utf-8")) == {
        "initPreferences",
        "getReduceTransparency",
        "setReduceTransparency",
    }
    assert _exported((JS / "viewport.js").read_text(encoding="utf-8")) == {
        "readKeyboard",
        "initViewport",
    }
