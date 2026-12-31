"""VB (plano visual §4.1, V2): ajudantes de medida e varredura das rotas no navegador de verdade.

O app real roda num Edge/Chrome headless contra a API simulada de ``browser_harness``, com os
dados inventados de ``visual_data``. Um navegador por roteiro, com várias medidas dentro dele.

Limite conhecido da volta de Tab: a página de teste não gera tecla de verdade. ``tabCycle``
percorre os focáveis na ordem de tabulação com ``focus()``, que rola a tela como o Tab, e acusa
quem cancelar a tecla Tab (armadilha de foco em script).
"""

from __future__ import annotations

import base64
import http.client
import itertools
import json
import os
import re
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import pytest
from tests.integration import visual_data
from tests.integration.browser_harness import (
    BrowserHarness,
    browser_harness,
    default_health,
    find_browser,
    silent_wav,
)

from cras_atas.schemas import (
    MeetingDetailResponse,
    MeetingListResponse,
    MinutesPatchResponse,
    SpeakersPatchResponse,
)
from cras_atas.services.ai.settings import AIStateOut

WINDOWS = ((320, 640), (375, 812), (1265, 800), (640, 400), (195, 422))
REDUCE_MOTION = "--force-prefers-reduced-motion"
FULL_MOTION = "--force-prefers-no-reduced-motion"


@pytest.fixture(scope="module")
def browser() -> Path:
    path = find_browser()
    if path is None:
        message = "Edge ou Chrome não encontrado nos caminhos padrão do Windows"
        if os.environ.get("CI") == "true":
            pytest.fail(f"{message}: no CI a falta de navegador é falha, não teste pulado")
        pytest.skip(message)
    return path


# --- Ajudantes de medida (rodam na página de teste, sobre o documento do app) -------------------

HELPERS_JS = r"""
const styleOf = (el) => el.ownerDocument.defaultView.getComputedStyle(el);

// Tamanho e posição na janela do app, em px.
function box(el) {
  const r = el.getBoundingClientRect();
  return { x: r.x, y: r.y, width: r.width, height: r.height, right: r.right, bottom: r.bottom };
}

function parseColor(text) {
  const numbers = (text.match(/-?[\d.]+(e-?\d+)?/g) || []).map(Number);
  if (text.startsWith("rgb")) {
    return [numbers[0], numbers[1], numbers[2], numbers[3] ?? 1];
  }
  if (text.startsWith("color(srgb ")) {
    return [numbers[0] * 255, numbers[1] * 255, numbers[2] * 255, numbers[3] ?? 1];
  }
  throw new Error(`Cor computada em formato desconhecido: ${text}`);
}

const blend = (top, bottom) => [0, 1, 2].map((i) => top[i] * top[3] + bottom[i] * (1 - top[3]));

function luminance(color) {
  const [r, g, b] = color.map((value) => {
    const c = value / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function ratio(a, b) {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

// Contraste do texto pelo valor computado, com branco puro e preto puro atrás de `surface`
// (padrão: a raiz). Soma os fundos de `el` até `surface`; não cobre imagem nem `opacity`.
function contrastOnExtremes(el, surface = el.ownerDocument.documentElement) {
  const layers = [];
  for (let node = el; node; node = node.parentElement) {
    layers.unshift(parseColor(styleOf(node).backgroundColor));
    if (node === surface) break;
  }
  const measure = (base) => {
    const background = layers.reduce((under, layer) => blend(layer, under), base);
    return ratio(blend(parseColor(styleOf(el).color), background), background);
  };
  return { white: measure([255, 255, 255]), black: measure([0, 0, 0]) };
}

function tabbables(root) {
  const doc = root.ownerDocument || root;
  const modal = [...doc.querySelectorAll("dialog")].filter((node) => node.matches(":modal")).pop();
  const scope = modal || root;
  const nodes = [...scope.querySelectorAll(
    "a[href], area[href], button, input, select, textarea, summary, iframe, "
    + "audio[controls], video[controls], [contenteditable=true], [tabindex]",
  )].filter((node) => node.tabIndex >= 0 && !node.matches(":disabled") && !node.closest("[inert]")
    && node.checkVisibility({ visibilityProperty: true }));
  // Grupo de rádio é uma parada só: o marcado ou, sem marcado, o primeiro.
  const stops = nodes.filter((node) => {
    if (node.type !== "radio" || !node.name) return true;
    const group = nodes.filter((other) => other.type === "radio" && other.name === node.name
      && other.form === node.form);
    return node === (group.find((other) => other.checked) || group[0]);
  });
  const positive = stops.filter((node) => node.tabIndex > 0)
    .sort((a, b) => a.tabIndex - b.tabIndex);
  return [...positive, ...stops.filter((node) => node.tabIndex === 0)];
}

const describe = (node) => node.id ? `#${node.id}`
  : `${node.tagName.toLowerCase()} "${(node.textContent || node.value || "").trim().slice(0, 40)}"`;

// Inteiro dentro da janela e sem nada por cima (centro e meio de cada lado).
function focusState(node) {
  const doc = node.ownerDocument;
  const win = doc.defaultView;
  const r = node.getBoundingClientRect();
  const inside = r.width > 0 && r.height > 0 && r.left >= -0.5 && r.top >= -0.5
    && r.right <= win.innerWidth + 0.5 && r.bottom <= win.innerHeight + 0.5;
  const part = node.getClientRects()[0] || r;
  const x = part.left + part.width / 2;
  const y = part.top + part.height / 2;
  const inset = 2;
  const points = [[x, y], [x, part.top + inset], [x, part.bottom - inset],
    [part.left + inset, y], [part.right - inset, y]];
  const own = (hit) => hit && (node === hit || node.contains(hit)
    || [...(node.labels || [])].some((label) => label.contains(hit)));
  const covered = inside && !points.every(([px, py]) => own(doc.elementFromPoint(px, py)));
  return { inside, covered };
}

// Volta completa pela ordem de Tab. Cada item: { name, focused, inside, covered, trapped }.
async function tabCycle(root) {
  const nodes = tabbables(root);
  const results = [];
  for (const node of nodes) {
    node.focus({ focusVisible: true });
    await settle(node.ownerDocument);
    const Key = node.ownerDocument.defaultView.KeyboardEvent;
    const tab = new Key("keydown", { key: "Tab", code: "Tab", bubbles: true, cancelable: true });
    const trapped = !node.dispatchEvent(tab);
    results.push({ name: describe(node), focused: node.ownerDocument.activeElement === node,
      ...focusState(node), trapped });
  }
  return results;
}

function walkRules(doc, visit) {
  const walk = (owner) => {
    for (let index = owner.cssRules.length - 1; index >= 0; index -= 1) {
      const rule = owner.cssRules[index];
      if (visit(rule, owner, index) === "deleted") continue;
      if (rule.styleSheet) walk(rule.styleSheet);
      else if (rule.cssRules) walk(rule);
    }
  };
  [...doc.styleSheets].forEach(walk);
}

// Espera o fim das transições: o app põe transição de 0,01 ms em tudo com movimento
// reduzido. A transição só nasce no recálculo de estilo depois da mudança, então forçamos o
// recálculo antes de perguntar por animações; senão `getAnimations()` volta vazio e a leitura
// seguinte ainda pega o valor inicial.
async function settle(doc) {
  const win = doc.defaultView;
  const flush = () => {
    win.getComputedStyle(doc.documentElement).backgroundColor;
    void doc.documentElement.getBoundingClientRect();
  };
  const hasTransition = () => doc.getAnimations()
    .some((item) => item instanceof win.CSSTransition);
  const deadline = performance.now() + 8000;
  for (;;) {
    flush();
    if (!hasTransition()) {
      await new Promise((resolve) => win.requestAnimationFrame(resolve));
      flush();
      if (!hasTransition()) return;
    } else {
      await new Promise((resolve) => win.requestAnimationFrame(resolve));
    }
    if (performance.now() > deadline) throw new Error("Transições CSS não terminaram");
  }
}

// Liga as regras de um `@media` (ex.: preferência do sistema) trocando a condição por `all`.
async function forceMedia(doc, feature) {
  let changed = 0;
  walkRules(doc, (rule) => {
    if (rule.constructor.name === "CSSMediaRule" && rule.media.mediaText.includes(feature)) {
      rule.media.mediaText = "all";
      changed += 1;
    }
  });
  await settle(doc);
  return changed;
}

// Simula o navegador sem o recurso: apaga os blocos `@supports` que citam `feature`.
async function dropSupports(doc, feature) {
  let removed = 0;
  walkRules(doc, (rule, owner, index) => {
    if (rule.constructor.name === "CSSSupportsRule" && rule.conditionText.includes(feature)) {
      owner.deleteRule(index);
      removed += 1;
      return "deleted";
    }
    return undefined;
  });
  await settle(doc);
  return removed;
}
"""


def run(harness: BrowserHarness, script: str, **kwargs: Any) -> Any:
    return harness.run(HELPERS_JS + script, **kwargs)


# --- Os ajudantes medem certo -------------------------------------------------------------------

FIXTURE_JS = r"""
await openApp("#/gravar", { width: 375, height: 812 });
const doc = appDocument();
await waitFor(() => doc.querySelector(".brand-logo"), "cabeçalho");
const style = doc.createElement("style");
style.textContent = `
  #vb { position: fixed; inset: 0; z-index: 9999; background: rgb(255, 255, 255); }
  #vb-box { position: fixed; left: 10px; top: 20px; width: 100px; height: 40px; margin: 0;
    background: rgb(255, 255, 255); color: rgb(0, 0, 0); }
  #vb-glass { position: fixed; left: 10px; top: 80px; background: rgba(0, 0, 0, 0.5);
    color: rgb(255, 255, 255); }
  @media (prefers-contrast: more) { #vb-glass { background: rgb(0, 0, 0); } }
  @supports (backdrop-filter: blur(1px)) { #vb-box { outline: 3px solid rgb(255, 0, 0); } }
  #vb button { position: fixed; width: 80px; height: 30px; left: 10px; }
  #vb-ok { top: 140px; } #vb-out { top: -200px; } #vb-under { top: 220px; }
  #vb-trap { top: 300px; }
  #vb-cover { position: fixed; left: 0; top: 210px; width: 200px; height: 80px;
    background: rgb(0, 0, 255); }`;
doc.head.append(style);
const holder = doc.createElement("div");
holder.id = "vb";
holder.innerHTML = '<p id="vb-box">caixa</p><p id="vb-glass">vidro</p>'
  + '<button id="vb-ok">ok</button><button id="vb-out">fora</button>'
  + '<button id="vb-under">coberto</button><button id="vb-trap">preso</button>'
  + '<div id="vb-cover"></div>';
doc.body.append(holder);
const find = (id) => doc.getElementById(id);
find("vb-trap").addEventListener("keydown", (event) => {
  if (event.key === "Tab") event.preventDefault();
});
const result = {
  box: box(find("vb-box")),
  solid: contrastOnExtremes(find("vb-box"), find("vb-box")),
  glass: contrastOnExtremes(find("vb-glass"), find("vb-glass")),
  tab: await tabCycle(holder),
  outlineBefore: styleOf(find("vb-box")).outlineStyle,
  forced: await forceMedia(doc, "prefers-contrast"),
  dropped: await dropSupports(doc, "backdrop-filter"),
  reducedMotion: appWindow().matchMedia("(prefers-reduced-motion: reduce)").matches,
};
result.glassForced = contrastOnExtremes(find("vb-glass"), find("vb-glass"));
result.outlineAfter = styleOf(find("vb-box")).outlineStyle;
return result;
"""

MOTION_JS = r"""
await openApp("#/gravar", { width: 375, height: 812 });
return appWindow().matchMedia("(prefers-reduced-motion: reduce)").matches;
"""


def test_helpers_measure_contrast_focus_and_media(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, FIXTURE_JS, extra_flags=(REDUCE_MOTION,))
        full_motion = run(harness, MOTION_JS, extra_flags=(FULL_MOTION,))

    measured = result["box"]
    assert [measured[key] for key in ("x", "y", "width", "height")] == [10, 20, 100, 40]
    assert (measured["right"], measured["bottom"]) == (110, 60)
    assert result["solid"] == pytest.approx({"white": 21.0, "black": 21.0})
    # Branco sobre preto a 50%: cinza médio com branco atrás, preto com preto atrás.
    assert result["glass"] == pytest.approx({"white": 3.98, "black": 21.0}, abs=0.02)
    assert result["forced"] >= 1
    assert result["glassForced"] == pytest.approx({"white": 21.0, "black": 21.0})
    assert result["outlineBefore"] == "solid"
    assert result["dropped"] >= 1
    assert result["outlineAfter"] == "none"

    stops = {item["name"]: item for item in result["tab"]}
    assert list(stops) == ["#vb-ok", "#vb-out", "#vb-under", "#vb-trap"]
    assert all(item["focused"] for item in stops.values())
    assert stops["#vb-ok"]["inside"] and not stops["#vb-ok"]["covered"]
    assert not stops["#vb-out"]["inside"]
    assert stops["#vb-under"]["covered"]
    assert stops["#vb-trap"]["trapped"] and not stops["#vb-ok"]["trapped"]

    assert result["reducedMotion"] is True
    assert full_motion is False


# --- Fontes --------------------------------------------------------------------------------------

FONTS_JS = r"""
await openApp("#/gravar", { width: 375, height: 812 });
const doc = appDocument();
const win = appWindow();
const brand = await waitFor(() => doc.querySelector(".brand-logo"), "marca");
const specs = ['400 24px "Cinzel Decorative"', 'italic 500 24px "Cormorant Garamond"',
  '400 16px "Roboto Flex"'];
const loaded = [];
for (const spec of specs) loaded.push((await doc.fonts.load(spec)).length);
await doc.fonts.ready;
const width = (family) => {
  const probe = doc.createElement("span");
  probe.textContent = brand.textContent;
  probe.style.cssText = `position:absolute;white-space:nowrap;font-size:48px;font-family:${family}`;
  doc.body.append(probe);
  const value = probe.getBoundingClientRect().width;
  probe.remove();
  return value;
};
return {
  origin: win.location.origin,
  loaded,
  faces: [...doc.fonts].map((face) => [face.family.replaceAll('"', ""), face.status]),
  brandFamily: styleOf(brand).fontFamily,
  brandText: brand.textContent.trim(),
  logoWidth: width("var(--f-logo)"),
  fallbackWidth: width("Georgia, serif"),
  resources: win.performance.getEntriesByType("resource").map((entry) => entry.name),
};
"""


def test_fonts_are_local_and_brand_uses_cinzel(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, FONTS_JS)

    assert result["brandText"] == "cras.atas"
    assert result["brandFamily"].startswith('"Cinzel Decorative"')
    assert all(count >= 1 for count in result["loaded"]), result["loaded"]
    statuses = dict(result["faces"])
    for family in ("Cinzel Decorative", "Cormorant Garamond", "Roboto Flex"):
        assert statuses.get(family) == "loaded", result["faces"]
    # A marca é desenhada com a fonte própria, não com a reserva.
    assert abs(result["logoWidth"] - result["fallbackWidth"]) > 1
    outside = [url for url in result["resources"] if not url.startswith(result["origin"] + "/")]
    assert outside == []
    fonts = {urlsplit(url).path for url in result["resources"] if "/fonts/" in url}
    assert any("CinzelDecorative" in path for path in fonts), fonts


# --- Todas as rotas em todas as janelas ----------------------------------------------------------

ROUTES_JS = r"""
const WINDOWS = __WINDOWS__;
const HISTORY = __HISTORY__;
const DETAILS = __DETAILS__;
const measures = [];
const sent = [];
const collect = async () => {
  for (const item of await apiRequests()) {
    if (item.method !== "GET") sent.push(`${item.method} ${item.path}`);
  }
};

async function show(route, view, ready) {
  const win = appWindow();
  const doc = appDocument();
  win.location.hash = route;
  const section = await waitFor(() => {
    const node = doc.getElementById(view);
    return node && !node.hidden && node.getBoundingClientRect().height > 0 ? node : null;
  }, `tela ${route}`);
  await waitFor(() => ready(section), `conteúdo de ${route}`);
  const visible = [...doc.querySelectorAll("section[data-view]")]
    .filter((node) => node.checkVisibility()).map((node) => node.id);
  measures.push({
    window: `${win.innerWidth}x${win.innerHeight}`,
    route,
    visible,
    height: box(section).height,
    overflow: doc.documentElement.scrollWidth - doc.documentElement.clientWidth,
  });
}

for (const [width, height] of WINDOWS) {
  await step(`janela ${width}x${height}`);
  await collect();
  await configure({ meetings: HISTORY });
  await openApp("#/gravar", { width, height });
  await show("#/gravar", "view-gravar", () => appDocument().getElementById("capture-title"));
  await show("#/historico", "view-historico",
    (section) => section.textContent.includes(HISTORY[0].meeting.title));
  await show("#/privacidade", "view-privacidade",
    () => appDocument().getElementById("privacy-heading"));
  await show("#/configuracoes", "view-configuracoes",
    () => appDocument().getElementById("settings-heading"));
  await collect();
  await configure({ meetings: DETAILS });
  for (const detail of DETAILS) {
    await show(`#/reuniao/${detail.meeting.id}`, "view-reuniao",
      () => appDocument().querySelector("[data-meeting-title]")?.textContent
        .includes(detail.meeting.title));
  }
}
await collect();
return { measures, sent };
"""


def test_every_route_opens_in_all_windows(browser: Path) -> None:
    history = visual_data.historico_23()
    details = [
        visual_data.curta(),
        visual_data.longa(),
        visual_data.falha(),
        visual_data.sem_fala(),
        visual_data.processando(),
    ]
    script = (
        ROUTES_JS.replace("__WINDOWS__", json.dumps(WINDOWS))
        .replace("__HISTORY__", json.dumps(history))
        .replace("__DETAILS__", json.dumps(details))
    )
    with browser_harness(browser) as harness:
        result = run(harness, script)

    measures = result["measures"]
    assert len(measures) == len(WINDOWS) * (4 + len(details))
    assert {item["window"] for item in measures} == {f"{w}x{h}" for w, h in WINDOWS}
    for item in measures:
        route = item["route"].split("/")[1]
        assert item["visible"] == [f"view-{route}"], item
        assert item["height"] > 0, item
    # Abrir as telas não envia nada: só o aviso de "vista", que não muda dado da reunião.
    assert [entry for entry in result["sent"] if not entry.endswith("/seen")] == []


# --- A API simulada segue os contratos ------------------------------------------------------------


@pytest.fixture
def mock_server() -> Iterator[BrowserHarness]:
    with browser_harness(Path("sem-navegador")) as harness:
        yield harness


def call(harness: BrowserHarness, method: str, path: str, body: Any = None) -> tuple[int, str, str]:
    url = urlsplit(harness.origin)
    connection = http.client.HTTPConnection(url.hostname, url.port, timeout=10)
    try:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {} if payload is None else {"Content-Type": "application/json"}
        connection.request(method, f"/api/v1{path}", body=payload, headers=headers)
        response = connection.getresponse()
        return response.status, response.headers.get("Content-Type", ""), response.read().decode()
    finally:
        connection.close()


def call_json(harness: BrowserHarness, method: str, path: str, body: Any = None) -> Any:
    status, content_type, text = call(harness, method, path, body)
    assert content_type == "application/json", (status, content_type, text)
    return status, json.loads(text)


def test_mock_api_follows_api_contracts(mock_server: BrowserHarness) -> None:
    """Sem navegador: os dados e as rotas novas validam nos schemas do servidor."""
    history = visual_data.historico_23()
    curta = visual_data.curta()
    details = [curta, visual_data.longa(), visual_data.falha(), visual_data.sem_fala(),
               visual_data.processando()]
    for detail in [*history, *details]:
        MeetingDetailResponse.model_validate(detail)
    meeting_id = curta["meeting"]["id"]
    api = mock_server.api

    api.reset({"meetings": history})
    status, plain = call_json(mock_server, "GET", "/meetings")
    assert status == 200
    assert (plain["total"], plain["limit"], plain["offset"]) == (23, 50, 0)
    _, second = call_json(mock_server, "GET", "/meetings?limit=20&offset=20")
    page = MeetingListResponse.model_validate(second)
    assert (page.total, len(page.items)) == (23, 3)
    assert len({item.created_at[:7] for item in page.items}) == 2  # o mês vira na 2ª página
    _, found = call_json(mock_server, "GET", f"/meetings?q={quote('REVISAO')}")
    assert found["total"] >= 1
    assert all("Revisão" in item["title"] for item in found["items"])
    status, _ = call_json(mock_server, "GET", "/meetings?limit=0")
    assert status == 400

    api.reset({"meetings": [curta], "pair_secret": "codigo-ficticio"})
    status, renamed = call_json(
        mock_server, "PATCH", f"/meetings/{meeting_id}/speakers",
        {"speakers": [{"speaker_key": "SPEAKER_00", "display_name": "  Coordenação  "}]},
    )
    assert status == 200
    response = SpeakersPatchResponse.model_validate(renamed)
    assert response.speakers[0].display_name == "Coordenação"
    assert response.minutes is not None
    assert response.minutes.action_items[0].owner_label == "Coordenação"
    status, unknown = call_json(
        mock_server, "PATCH", f"/meetings/{meeting_id}/speakers",
        {"speakers": [{"speaker_key": "SPEAKER_09", "display_name": "Ana"}]},
    )
    assert (status, unknown["error"]["code"]) == (400, "unknown_speaker")

    status, edited = call_json(
        mock_server, "PATCH", f"/meetings/{meeting_id}/minutes",
        {"title": "Reunião de exemplo revista", "summary": "Resumo fictício revisto."},
    )
    assert status == 200
    patched = MinutesPatchResponse.model_validate(edited)
    assert patched.meeting.title == "Reunião de exemplo revista"
    assert patched.minutes is not None and patched.minutes.is_edited

    status, content_type, markdown = call(
        mock_server, "GET",
        f"/meetings/{meeting_id}/export?format=markdown&include_transcript=true",
    )
    assert (status, content_type) == (200, "text/markdown; charset=utf-8")
    assert "Reunião de exemplo revista" in markdown and "## Transcrição" in markdown

    status, denied = call_json(mock_server, "POST", "/auth/pair", {"token": "outro"})
    assert (status, denied["error"]["code"]) == (401, "unauthorized")
    assert call_json(mock_server, "POST", "/auth/pair", {"token": "codigo-ficticio"}) == (
        200, {"paired": True},
    )

    status, state = call_json(mock_server, "GET", "/ai")
    assert status == 200 and AIStateOut.model_validate(state).active_provider is None
    consent = {"provider": "claude", "consent_version": state["consent_version"]}
    status, refused = call_json(mock_server, "PUT", "/ai/active", consent)
    assert (status, refused["error"]["code"]) == (409, "ai_consent_required")
    status, turned_on = call_json(
        mock_server, "PUT", "/ai/active",
        {**consent, "consent_accepted": True, "training_setting_checked": True},
    )
    assert status == 200 and AIStateOut.model_validate(turned_on).active_provider == "claude"
    status, turned_off = call_json(mock_server, "DELETE", "/ai/active")
    assert status == 200 and turned_off["active_provider"] is None

    sent = [(item["method"], item["path"]) for item in api.snapshot()]
    assert ("PATCH", f"/meetings/{meeting_id}/speakers") in sent
    assert ("PUT", "/ai/active") in sent
    assert ("POST", "/auth/pair") in sent


# --- V4: vidro ligado e alternativas opacas (DC-02, DC-03, DC-04) -------------------------------

SURFACES_JS = r"""
const MEETING = __MEETING__;
const DIALOGS = ["consent-dialog", "confirm-dialog", "pair-dialog", "connection-dialog",
  "ai-consent-dialog", "example-dialog"];
const MOBILE = { width: 375, height: 812 };
const DESKTOP = { width: 1265, height: 800 };

async function openReading(size) {
  await configure({ meetings: [MEETING] });
  await openApp(`#/reuniao/${MEETING.meeting.id}`, size);
  await waitFor(() => appDocument().querySelector(".audio-player"), "player");
  await openTranscript(appDocument());
  return appDocument();
}

async function startEditing() {
  const doc = appDocument();
  const button = await waitFor(() => [...doc.querySelectorAll("button")]
    .find((node) => node.textContent === "Editar ata"), "botão Editar ata");
  button.click();
  await waitFor(() => doc.querySelector(".editor-sticky-bar"), "barra do editor");
  await openTranscript(doc);
}

// O player mora na seção "Transcrição", que nasce fechada (a edição redesenha a tela).
async function openTranscript(doc) {
  doc.getElementById("apoio-transcricao").open = true;
  await settle(doc);
}

// Superfícies da lista fechada que existem agora na página.
function surfaces(doc) {
  const found = [["tab-bar", doc.querySelector("nav.tab-bar")],
    ...DIALOGS.map((id) => [id, doc.getElementById(id)]),
    ["editor-bar", doc.querySelector(".editor-sticky-bar")],
    ["player", doc.querySelector(".audio-player")]];
  return Object.fromEntries(found.filter(([, node]) => node));
}

function material(node) {
  const style = styleOf(node);
  return { alpha: parseColor(style.backgroundColor)[3], backdrop: style.backdropFilter,
    shadow: style.boxShadow };
}

const materials = (doc) => Object.fromEntries(
  Object.entries(surfaces(doc)).map(([name, node]) => [name, material(node)]));

// Leitura e edição juntas: todas as nove superfícies.
async function allMaterials(prepare = async () => {}) {
  const doc = await openReading(MOBILE);
  await prepare(doc);
  const reading = materials(doc);
  const slot = parseColor(styleOf(doc.getElementById("audio-player-slot")).backgroundColor)[3];
  await startEditing();
  return { reading, editing: materials(doc), slot,
    glass: doc.documentElement.getAttribute("data-glass") };
}
"""

SURFACE_NAMES = (
    "tab-bar", "consent-dialog", "confirm-dialog", "pair-dialog", "connection-dialog",
    "ai-consent-dialog", "example-dialog", "player",
)
PREFERENCES = ("prefers-reduced-transparency", "prefers-contrast", "forced-colors")


def surfaces_script(body: str) -> str:
    return SURFACES_JS.replace("__MEETING__", json.dumps(visual_data.curta())) + body


def assert_opaque(found: dict[str, Any], names: tuple[str, ...]) -> None:
    assert set(names) <= set(found), found
    for name, item in found.items():
        assert item == {"alpha": 1, "backdrop": "none", "shadow": "none"}, (name, item)


def assert_translucent(found: dict[str, Any], names: tuple[str, ...]) -> None:
    for name in names:
        item = found[name]
        assert item["alpha"] < 1 and item["backdrop"].startswith("blur("), (name, item)
        assert item["shadow"] != "none", (name, item)


def assert_all_opaque(result: dict[str, Any]) -> None:
    assert_opaque(result["reading"], SURFACE_NAMES)
    assert_opaque(result["editing"], (*SURFACE_NAMES, "editor-bar"))


FALLBACK_JS = r"""
const result = { glass: await allMaterials() };
for (const feature of __PREFERENCES__) {
  await step(feature);
  result[feature] = await allMaterials(async (doc) => {
    if (!(await forceMedia(doc, feature))) throw new Error(`sem regra para ${feature}`);
  });
}
await step("sem suporte");
let removed = 0;
result.noSupport = await allMaterials(async (doc) => {
  removed = await dropSupports(doc, "backdrop-filter");
});
result.removed = removed;
return result;
"""


def test_glass_falls_back_to_opaque(browser: Path) -> None:
    script = surfaces_script(FALLBACK_JS.replace("__PREFERENCES__", json.dumps(PREFERENCES)))
    with browser_harness(browser) as harness:
        result = run(harness, script, timeout=90)

    # Sem forçar nada há vidro: as provas abaixo não passam por falta dele.
    glass = result["glass"]
    assert glass["glass"] == "on"
    assert_translucent(glass["reading"], SURFACE_NAMES)
    assert_translucent(glass["editing"], (*SURFACE_NAMES[:-1], "editor-bar"))
    assert glass["slot"] == 0
    for feature in PREFERENCES:
        assert_all_opaque(result[feature])
        assert result[feature]["slot"] == 1, feature
    assert result["removed"] >= 1
    assert_all_opaque(result["noSupport"])
    assert result["noSupport"]["slot"] == 1


OPTION_JS = r"""
const toggle = async () => {
  await openApp("#/configuracoes", MOBILE);
  const box = await waitFor(() => appDocument().getElementById("reduce-transparency"), "opção");
  await waitFor(() => appDocument().documentElement.hasAttribute("data-glass") !== box.checked,
    "opção ligada ao app");
  return box;
};
const stored = () => appWindow().localStorage.getItem("cras_reduce_transparency");

let option = await toggle();
const start = { checked: option.checked, stored: stored() };
option.click();
const on = { checked: option.checked, stored: stored(),
  glass: appDocument().documentElement.getAttribute("data-glass") };
// Cada abertura recarrega o app: a escolha vem do aparelho.
option = await toggle();
const reloaded = { checked: option.checked, stored: stored() };
const opaque = await allMaterials();
option = await toggle();
option.click();
const off = { checked: option.checked, stored: stored() };
return { start, on, reloaded, opaque, off, again: await allMaterials() };
"""


def test_own_option_persists_and_turns_everything_opaque(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(OPTION_JS), timeout=60)

    assert result["start"] == {"checked": False, "stored": None}
    assert result["on"] == {"checked": True, "stored": "1", "glass": None}
    assert result["reloaded"] == {"checked": True, "stored": "1"}
    assert_all_opaque(result["opaque"])
    assert result["opaque"]["slot"] == 1
    assert result["off"] == {"checked": False, "stored": None}
    assert_translucent(result["again"]["reading"], SURFACE_NAMES)


CONTRAST_JS = r"""
const RED = ["rgb(158, 47, 27)", "rgb(232, 106, 84)"];
const measures = {};
const red = [];

// Textos que só aparecem em uso: preenchidos aqui para a medida passar por eles.
function fill(doc) {
  const put = (id, text) => { doc.getElementById(id).textContent = text; };
  put("ai-consent-heading", "Título de exemplo");
  put("ai-consent-training-text", "Confirmação de exemplo");
  put("ai-consent-error", "Erro de exemplo");
  put("ai-consent-cancel", "Cancelar");
  put("ai-consent-confirm", "Ligar");
  const item = doc.createElement("li");
  item.textContent = "Item de exemplo";
  doc.getElementById("ai-consent-items").append(item);
  put("pair-error", "Código de exemplo não aceito");
  put("connection-status", "Servidor de exemplo sem resposta");
  put("connection-origin", "http://exemplo.invalid");
  const error = doc.querySelector(".audio-player-error");
  if (error) {
    error.hidden = false;
    error.querySelector(".audio-player-error-text").textContent = "Erro de exemplo no áudio";
  }
}

function measure(doc, name, surface) {
  if (material(surface).alpha >= 1) return;
  const nodes = [surface, ...surface.querySelectorAll("*")].filter((node) =>
    node.tagName !== "OPTION" && !node.closest(":disabled") && node.checkVisibility()
    && !node.closest(".visually-hidden")
    && [...node.childNodes].some((child) => child.nodeType === 3 && child.textContent.trim()));
  for (const node of nodes) {
    const found = contrastOnExtremes(node, surface);
    const worst = Math.min(found.white, found.black);
    if (!measures[name] || worst < measures[name].ratio) {
      measures[name] = { ratio: worst, at: describe(node) };
    }
    if (!name.endsWith("dialog") && RED.includes(styleOf(node).color)) {
      red.push(`${name}: ${describe(node)}`);
    }
  }
}

async function measureAll() {
  const doc = appDocument();
  fill(doc);
  await settle(doc);
  for (const [name, node] of Object.entries(surfaces(doc))) {
    const dialog = node.tagName === "DIALOG";
    if (dialog) node.showModal();
    await settle(doc);
    measure(doc, name, node);
    if (dialog) node.close();
  }
}

for (const size of [MOBILE, DESKTOP]) {
  await openReading(size);
  await measureAll();
  await startEditing();
  await measureAll();
}
return { measures, red };
"""


def test_text_on_glass_keeps_contrast(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(CONTRAST_JS), timeout=60)

    measures = result["measures"]
    for name, item in measures.items():
        print(f"contraste no vidro, pior caso: {name} {item['ratio']:.2f} em {item['at']}")
    assert set(measures) == {*SURFACE_NAMES, "editor-bar"}
    assert all(item["ratio"] >= 4.5 for item in measures.values()), measures
    assert result["red"] == []


NO_SCRIPT_JS = r"""
frame.setAttribute("sandbox", "allow-same-origin");
await openApp("#/gravar", MOBILE);
const doc = appDocument();
await waitFor(() => doc.getElementById("example-dialog"), "página sem script");
return {
  glass: doc.documentElement.getAttribute("data-glass"),
  surfaces: materials(doc),
  backdrops: [...doc.querySelectorAll("*")]
    .filter((node) => styleOf(node).backdropFilter !== "none").length,
};
"""


def test_without_script_nothing_is_translucent(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(NO_SCRIPT_JS))

    assert result["glass"] is None
    assert result["backdrops"] == 0
    assert_opaque(result["surfaces"], SURFACE_NAMES[:-1])


TOKENS_JS = r"""
await openApp("#/gravar", MOBILE);
await waitFor(() => appDocument().getElementById("btn-import"), "tela Gravar");
const radius = (selector) => styleOf(appDocument().querySelector(selector)).borderTopLeftRadius;
return {
  button: radius("#btn-import"), card: radius("#importar"),
  input: radius("#import-title"), select: radius("#import-asr-provider"),
};
"""


def test_tokens_reach_buttons_cards_and_fields(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(TOKENS_JS))

    assert result == {"button": "28px", "card": "24px", "input": "14px", "select": "14px"}


PLACEHOLDER_JS = r"""
function placeholder(input, surface) {
  const style = input.ownerDocument.defaultView.getComputedStyle(input, "::placeholder");
  const layers = [];
  for (let node = input; node; node = node.parentElement) {
    layers.unshift(parseColor(styleOf(node).backgroundColor));
    if (node === surface) break;
  }
  const on = (base) => {
    const background = layers.reduce((under, layer) => blend(layer, under), base);
    return ratio(blend(parseColor(style.color), background), background);
  };
  return { color: style.color, opacity: style.opacity,
    ratio: Math.min(on([255, 255, 255]), on([0, 0, 0])) };
}
await openApp("#/historico", MOBILE);
const doc = await waitFor(() => appDocument().getElementById("history-q") && appDocument(),
  "busca");
await settle(doc);
const search = placeholder(doc.getElementById("history-q"), doc.documentElement);
const dialog = doc.getElementById("connection-dialog");
dialog.showModal();
await settle(doc);
return { search, connection: placeholder(doc.getElementById("connection-url"), dialog) };
"""


def test_placeholder_contrast(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(PLACEHOLDER_JS))

    for name, item in result.items():
        print(f"placeholder: {name} {item['ratio']:.2f}")
        assert (item["color"], item["opacity"]) == ("rgb(67, 73, 79)", "1"), (name, item)
        assert item["ratio"] >= 4.5, (name, item)


HIGH_CONTRAST_JS = r"""
const border = (node) => ({ name: describe(node), style: styleOf(node).borderTopStyle,
  width: parseFloat(styleOf(node).borderTopWidth) });
const bordered = [];
const collect = (doc) => {
  const nodes = [...Object.values(surfaces(doc)),
    ...[...doc.querySelectorAll(".card, button")].filter((node) => node.checkVisibility())];
  bordered.push(...nodes.map(border));
};
const opaque = await allMaterials();
await openReading(MOBILE);
const forced = appWindow().matchMedia("(forced-colors: active)").matches;
collect(appDocument());
await startEditing();
collect(appDocument());
await openApp("#/configuracoes", MOBILE);
const tab = await waitFor(
  () => appDocument().querySelector('.tab-bar a[aria-current="page"]'), "aba ativa");
collect(appDocument());
return { forced, opaque, bordered, underline: styleOf(tab).textDecorationLine };
"""


def test_forced_high_contrast_is_opaque_and_bordered(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(HIGH_CONTRAST_JS), timeout=60,
                     extra_flags=("--force-high-contrast",))

    assert result["forced"] is True
    assert_all_opaque(result["opaque"])
    missing = [item for item in result["bordered"]
               if item["style"] != "solid" or item["width"] < 1]
    assert missing == []
    assert "underline" in result["underline"]


LIMITS_JS = r"""
function census(doc) {
  const win = doc.defaultView;
  const glass = [...doc.querySelectorAll("*")].filter((node) => !node.closest("dialog")
    && node.checkVisibility() && styleOf(node).backdropFilter !== "none");
  const inside = (node) => node && glass.some((surface) => surface.contains(node));
  const names = new Map(Object.entries(surfaces(doc)).map(([name, node]) => [node, name]));
  const player = doc.querySelector(".audio-player");
  return {
    width: win.innerWidth,
    glass: glass.map((node) => names.get(node) || describe(node)).sort(),
    blur: Object.values(surfaces(doc)).map((node) => styleOf(node).backdropFilter)
      .filter((value) => value !== "none")
      .map((value) => parseFloat(value.match(/blur\(([\d.]+)px\)/)[1])),
    animated: [
      ...doc.getAnimations().filter((item) => inside(item.effect?.target)).map(String),
      ...glass.flatMap((surface) => [surface, ...surface.querySelectorAll("*")])
        .filter((node) => styleOf(node).animationName !== "none").map(describe),
    ],
    player: material(player),
  };
}
const result = [];
for (const size of [MOBILE, DESKTOP]) {
  await openReading(size);
  result.push({ mode: "leitura", ...census(appDocument()) });
  await startEditing();
  result.push({ mode: "edicao", ...census(appDocument()) });
}
return result;
"""


def test_blur_and_surface_limits(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(LIMITS_JS), timeout=60,
                     extra_flags=(FULL_MOTION,))

    assert [(item["mode"], item["width"] <= 768) for item in result] == [
        ("leitura", True), ("edicao", True), ("leitura", False), ("edicao", False),
    ]
    for item in result:
        limit = 14 if item["width"] <= 768 else 20
        assert item["blur"] and max(item["blur"]) <= limit, item
        assert item["animated"] == [], item
        # O limite de duas vale em toda largura: editando, o player volta a ser opaco.
        if item["mode"] == "leitura":
            assert item["glass"] == ["player", "tab-bar"], item
        else:
            assert item["glass"] == ["editor-bar", "tab-bar"], item
            assert item["player"] == {"alpha": 1, "backdrop": "none", "shadow": "none"}, item


# V5 mede os controles com as folhas reais no iframe do app.
BUTTON_PROBE = r"""
async function dangerProbe(doc, disabled) {
  const dialog = doc.createElement("dialog");
  const button = doc.createElement("button");
  button.className = "btn-danger";
  button.dataset.confirmOk = "";
  button.textContent = "Confirmar";
  button.disabled = disabled;
  dialog.append(button);
  doc.body.append(dialog);
  try {
    dialog.showModal();
    await settle(doc);
    const css = styleOf(button);
    const surface = parseColor(styleOf(dialog).backgroundColor);
    const background = blend(parseColor(css.backgroundColor), surface);
    return {height: box(button).height, color: css.color, background: css.backgroundColor,
      contrast: ratio(parseColor(css.color), background), opacity: css.opacity};
  } finally {
    dialog.close();
    dialog.remove();
  }
}
"""


def test_button_heights_widths_and_single_primary(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, BUTTON_PROBE + r"""
const out = [];
for (const width of [375, 1265]) {
  await openApp("#/gravar", {width, height: 812});
  const doc = appDocument();
  const tile = doc.querySelector(".capture-tile");
  const record = box(doc.querySelector("#btn-record"));
  out.push({record, primary: box(doc.querySelector("#btn-import-audio")).height,
    count: [...tile.querySelectorAll(".btn-primary")].filter(b => b.getClientRects().length).length,
    danger: await dangerProbe(doc, false)});
}
return out;
""")
    for entry in result:
        assert entry["count"] == 1
        assert entry["record"]["height"] == 48
        assert entry["primary"] == 56
        danger = entry["danger"]
        assert danger["height"] == 56
        assert danger["background"] == "rgb(158, 47, 27)"
        assert danger["color"] == "rgb(242, 245, 247)"
        assert round(danger["contrast"], 2) == 6.67
    assert 160 <= result[1]["record"]["width"] <= 320


def test_disabled_buttons_keep_contrast(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, BUTTON_PROBE + r"""
await openApp("#/gravar", {width: 375, height: 812});
return dangerProbe(appDocument(), true);
""")
    assert result["height"] == 56
    assert result["opacity"] == "1"
    assert result["color"] == "rgb(67, 73, 79)"
    assert result["contrast"] >= 4.5


def test_icons_are_local_named_and_share_one_style(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(r"""
const doc = await openReading(MOBILE);
const toggle = doc.querySelector(".audio-player-toggle");
const saved = toggle.querySelector("svg");
const views = await import("/js/views.js");
const states = [];
for (const [text, icon] of [["Pausar", "pausar"], ["Tocar", "tocar"]]) {
  views.setButtonLabel(toggle, text, {icon});
  states.push([toggle.textContent, saved === toggle.querySelector("svg"),
    saved.querySelector("use").getAttribute("href")]);
}
const icons = [...doc.querySelectorAll("button .ui-icon, a .ui-icon")];
const symbols = [...doc.querySelectorAll("symbol")].map(s => s.id);
return {states, symbols, icons: icons.map(node => {
  const css = styleOf(node), href = node.querySelector("use").getAttribute("href");
  const control = node.closest("button,a");
  return {local: href.startsWith("#i-") && !!doc.getElementById(href.slice(1)),
    hidden: node.getAttribute("aria-hidden"), focus: node.getAttribute("focusable"),
    name: (control.getAttribute("aria-label") || control.textContent).trim(),
    size: [css.width, css.height], stroke: css.stroke === css.color, weight: css.strokeWidth};
})};
"""))
    names = "gravar historico privacidade ajustes compartilhar copiar editar mais lixeira"
    names += " tocar pausar seta aviso ok lupa limpar"
    assert sorted(result["symbols"]) == sorted(f"i-{name}" for name in names.split())
    assert result["states"] == [["Pausar", True, "#i-pausar"], ["Tocar", True, "#i-tocar"]]
    assert result["icons"]
    for icon in result["icons"]:
        assert icon["local"] and icon["name"]
        assert (icon["hidden"], icon["focus"]) == ("true", "false")
        assert icon["size"] == ["24px", "24px"]
        assert icon["stroke"] and icon["weight"] == "1.75px"

def test_capture_tabs_preserve_wrapping_and_example_outline(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, r"""
const out = [];
for (const width of [360, 375, 390, 1265]) {
  await openApp("#/gravar", {width, height: 812});
  const doc = appDocument();
  await waitFor(() => doc.documentElement.hasAttribute("data-glass"), "app");
  await doc.fonts.ready;
  const tabs = [...doc.querySelectorAll("nav.tab-bar a")];
  const rows = tabs.map(tab => {
    const label = tab.lastElementChild;
    const range = doc.createRange();
    range.selectNodeContents(label);
    const text = range.getBoundingClientRect();
    const fits = [label, tab].every(node => {
      const area = node.getBoundingClientRect();
      return text.left >= area.left - 0.5 && text.right <= area.right + 0.5
        && text.top >= area.top - 0.5 && text.bottom <= area.bottom + 0.5;
    });
    const icon = tab.querySelector("svg.ui-icon");
    return {text: tab.textContent.trim(), lines: range.getClientRects().length, fits,
      icon: Boolean(icon), iconVisible: Boolean(icon) && icon.checkVisibility()};
  });
  const example = doc.getElementById("btn-example");
  const css = styleOf(example);
  out.push({rows,
    height: box(example).height, border: [css.borderTopWidth, css.borderTopStyle,
      css.borderTopColor, css.color]});
}
return out;
""")
    for width, row in zip((360, 375, 390, 1265), result, strict=True):
        assert [tab["text"] for tab in row["rows"]] == [
            "Gravar", "Histórico", "Privacidade", "Ajustes"], width
        for tab in row["rows"]:
            assert tab["lines"] == 1 and tab["fits"], (width, tab)
            assert tab["icon"] and tab["iconVisible"] is (width <= 768), (width, tab)
        assert row["height"] == 48
        assert row["border"] == ["1px", "solid", "rgb(242, 245, 247)", "rgb(242, 245, 247)"]


# --- V6: etiquetas de status, cards e acordeões (DC-14, DC-11) --------------------------------

STATUS_JS = r"""
const HISTORY = __HISTORY__;
const MEETING = __MEETING__;
const tagInfo = (tag) => {
  const css = styleOf(tag);
  const use = tag.querySelector("svg.ui-icon use");
  const dot = tag.querySelector(".status-dot");
  return {tag: tag.tagName, kind: tag.dataset.status, text: tag.textContent,
    marker: use ? use.getAttribute("href") : dot ? "dot" : null,
    markerHidden: (tag.querySelector("svg, .status-dot") || tag).getAttribute("aria-hidden"),
    height: box(tag).height, font: css.fontSize, radius: css.borderTopLeftRadius,
    cursor: css.cursor, tabIndex: tag.tabIndex, role: tag.getAttribute("role"),
    focusable: tabbables(tag.ownerDocument).includes(tag),
    color: css.color, border: css.borderTopColor, background: css.backgroundColor};
};
const out = {history: {}, meeting: null, print: null};
for (const width of [375, 1265]) {
  await configure({meetings: HISTORY});
  await openApp("#/historico", {width, height: 812});
  const doc = appDocument();
  await waitFor(() => doc.querySelectorAll(".history-item").length >= 5, "histórico");
  out.history[width] = [...doc.querySelectorAll(".history-item")].slice(0, 5).map((item) => {
    const tags = item.querySelectorAll(".status-tag");
    return {count: tags.length, meta: item.querySelector(".history-meta").textContent,
      ...tagInfo(tags[0])};
  });
  if (width === 375) {
    // Papel: as cinco etiquetas, não só a primeira (o "Falhou" escapava assim).
    await forceMedia(doc, "print");
    out.print = [...doc.querySelectorAll(".history-item")].slice(0, 5).map((item) => {
      const tag = item.querySelector(".status-tag");
      const css = styleOf(tag);
      const marker = tag.querySelector("svg.ui-icon, .status-dot");
      return {kind: tag.dataset.status, background: css.backgroundColor, color: css.color,
        border: css.borderTopColor, marker: marker && styleOf(marker).display};
    });
  }
}
await configure({meetings: [MEETING]});
await openApp(`#/reuniao/${MEETING.meeting.id}`, {width: 375, height: 812});
const doc = appDocument();
const badge = await waitFor(() => doc.querySelector(".meeting-ready-badge"), "etiqueta da ata");
out.meeting = {classes: badge.className, ...tagInfo(badge),
  gap: box(badge.nextElementSibling).y - box(badge).bottom};
return out;
"""

STATUS_EXPECTED = (
    ("ready", "#i-ok", "Ata pronta"),
    ("unseen", "#i-historico", "Ata pronta · nova"),
    ("processing", "dot", "Transcrevendo a fala"),
    ("failed", "#i-aviso", "Falhou"),
    ("silent", "#i-gravar", "Nenhuma fala detectada"),
)
INK_DARK = "rgb(15, 17, 19)"
RECORDING_RED = "rgb(158, 47, 27)"


def test_status_tags_have_unique_icon_and_text(browser: Path) -> None:
    script = (
        STATUS_JS.replace("__HISTORY__", json.dumps(visual_data.historico_23()))
        .replace("__MEETING__", json.dumps(visual_data.curta()))
    )
    with browser_harness(browser) as harness:
        result = run(harness, script)

    for width, rows in result["history"].items():
        assert [(row["kind"], row["marker"], row["text"]) for row in rows] == list(
            STATUS_EXPECTED), width
        # Par único: nenhum ícone e nenhum texto se repetem entre os cinco estados.
        assert len({row["marker"] for row in rows}) == 5
        assert len({row["text"] for row in rows}) == 5
        for row in rows:
            assert row["count"] == 1, row
            assert row["tag"] == "SPAN" and row["role"] is None, row
            assert row["markerHidden"] == "true", row
            assert (row["height"], row["font"]) == (28, "14px"), row
            assert row["radius"] == "999px", row
            assert row["cursor"] == "default", row
            assert row["tabIndex"] == -1 and not row["focusable"], row
            # O estado fica na etiqueta; a linha de detalhes não o repete.
            assert row["text"] not in row["meta"], row
            red = row["kind"] == "failed"
            assert row["color"] == (RECORDING_RED if red else INK_DARK), row
            assert row["border"] == row["color"], row

    meeting = result["meeting"]
    assert "status-tag" in meeting["classes"].split()
    assert (meeting["kind"], meeting["marker"], meeting["text"]) == STATUS_EXPECTED[0]
    assert (meeting["height"], meeting["font"], meeting["cursor"]) == (28, "14px", "default")
    assert not meeting["focusable"]
    # Como o <p> de antes: 12 px até a linha "data · duração · origem".
    assert abs(meeting["gap"] - 12) < 1, meeting

    printed = result["print"]
    assert [row["kind"] for row in printed] == [kind for kind, _, _ in STATUS_EXPECTED]
    for row in printed:
        # No papel, todo estado sai sem fundo, em tinta escura e sem ícone nem ponto.
        assert row == {"kind": row["kind"], "background": "rgba(0, 0, 0, 0)",
                       "color": INK_DARK, "border": INK_DARK, "marker": "none"}, row
    failed = next(row for row in printed if row["kind"] == "failed")
    assert RECORDING_RED not in (failed["color"], failed["border"]), failed
    processing = next(row for row in printed if row["kind"] == "processing")
    assert processing["marker"] == "none", processing


LONG_TAG_JS = r"""
const HISTORY = __HISTORY__;
const LONG = __LONG__;
// Caixa da etiqueta e caixas de cada linha do texto (Range), para ver se algo sai da pílula.
const measure = (tag) => {
  const doc = tag.ownerDocument;
  // Só o nó de texto: o marcador (ícone ou ponto) não conta como linha.
  const text = [...tag.childNodes].find((node) => node.nodeType === 3);
  const range = doc.createRange();
  range.selectNodeContents(text);
  const lines = [...range.getClientRects()].filter((rect) => rect.width > 0);
  const outer = tag.getBoundingClientRect();
  return {text: tag.textContent, height: outer.height, top: outer.top, bottom: outer.bottom,
    left: outer.left, right: outer.right,
    textTop: Math.min(...lines.map((rect) => rect.top)),
    textBottom: Math.max(...lines.map((rect) => rect.bottom)),
    textLeft: Math.min(...lines.map((rect) => rect.left)),
    textRight: Math.max(...lines.map((rect) => rect.right)),
    lines: new Set(lines.map((rect) => Math.round(rect.top))).size,
    overflow: tag.scrollHeight > tag.clientHeight + 1 || tag.scrollWidth > tag.clientWidth + 1,
    itemOverflow: tag.closest(".history-item").scrollWidth
      > tag.closest(".history-item").clientWidth + 1};
};
const out = {};
for (const width of [360, 375, 390, 1265]) {
  await configure({meetings: HISTORY});
  await openApp("#/historico", {width, height: 812});
  const doc = appDocument();
  await waitFor(() => doc.querySelectorAll(".history-item").length >= 5, "histórico");
  const tags = [...doc.querySelectorAll(".history-item .status-tag")].slice(0, 5);
  out[width] = {long: measure(tags.find((tag) => tag.textContent === LONG)),
    short: measure(tags[0]), page: doc.documentElement.scrollWidth
      <= doc.documentElement.clientWidth};
}
return out;
"""
LONG_STAGE = "Preparando modelo de transcrição"


def test_status_tag_grows_with_long_label(browser: Path) -> None:
    # Rótulo real da primeira carga do modelo: o mais longo da etiqueta de processamento.
    history = visual_data.historico_23()
    history[2]["meeting"]["stage_label"] = LONG_STAGE
    script = (LONG_TAG_JS.replace("__HISTORY__", json.dumps(history))
              .replace("__LONG__", json.dumps(LONG_STAGE)))
    with browser_harness(browser) as harness:
        result = run(harness, script)

    for width in ("360", "375", "390", "1265"):
        long, short = result[width]["long"], result[width]["short"]
        assert long["text"] == LONG_STAGE, long
        # O texto inteiro cabe na pílula: nada passa da borda nem é cortado.
        for start, end in (("top", "bottom"), ("left", "right")):
            inner = (long["text" + start.title()], long["text" + end.title()])
            assert inner[0] >= long[start] - 0.5 and inner[1] <= long[end] + 0.5, (width, long)
        assert not long["overflow"] and not long["itemOverflow"], (width, long)
        assert long["height"] >= 28, (width, long)
        if long["lines"] > 1:
            assert long["height"] > 28, (width, long)
        # Em uma linha, a etiqueta continua com 28 px.
        assert short["lines"] == 1 and short["height"] == 28, (width, short)
        assert result[width]["page"], width
    assert result["1265"]["long"]["lines"] == 1 and result["1265"]["long"]["height"] == 28


ACCORDION_JS = r"""
const MEETING = __MEETING__;
const arrowInfo = (summary) => {
  const arrow = summary.querySelector(":scope > svg.ui-icon");
  if (!arrow) return null;
  const a = box(arrow), s = box(summary);
  const css = styleOf(arrow);
  return {href: arrow.querySelector("use").getAttribute("href"), width: a.width,
    height: a.height, rightGap: s.right - a.right - parseFloat(styleOf(summary).paddingRight),
    last: summary.lastElementChild === arrow, hidden: arrow.getAttribute("aria-hidden"),
    transform: css.transform, duration: css.transitionDuration};
};
// Tecla de verdade: o roteiro foca o <summary> e pede a tecla ao Python por um passo; o Python
// a envia pelo DevTools do navegador (Input.dispatchKeyEvent), como um teclado. Nada de evento
// sintético nem de summary.click().
let keyCount = 0;
async function press(details, key) {
  const doc = details.ownerDocument;
  const summary = details.querySelector(":scope > summary");
  summary.focus({focusVisible: true});
  const name = key === " " ? "Space" : key;
  keyCount += 1;
  const seen = {trusted: false, focused: false};
  const arrived = new Promise((resolve, reject) => {
    const down = (event) => {
      if (event.key !== key) return;
      seen.trusted = event.isTrusted;
      seen.focused = doc.activeElement === summary;
    };
    const up = (event) => {
      if (event.key !== key) return;
      cleanup();
      resolve();
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error(`a tecla ${name} não chegou ao app`));
    }, 10000);
    function cleanup() {
      clearTimeout(timer);
      doc.removeEventListener("keydown", down, true);
      doc.removeEventListener("keyup", up, true);
    }
    doc.addEventListener("keydown", down, true);
    doc.addEventListener("keyup", up, true);
  });
  await step(`__KEY_STEP__${name}:${keyCount}`);
  await arrived;
  await settle(doc);
  return {key: name, ...seen, open: details.open};
}
async function probe(details) {
  const doc = details.ownerDocument;
  const summary = details.querySelector(":scope > summary");
  const before = {open: details.open, ...arrowInfo(summary)};
  const keys = [await press(details, "Enter")];
  const opened = {open: details.open, ...arrowInfo(summary)};
  const content = details.querySelector(":scope > :not(summary)");
  const inset = [styleOf(summary).paddingLeft, styleOf(summary).paddingRight,
    content && styleOf(content).paddingLeft];
  keys.push(await press(details, "Enter"));
  keys.push(await press(details, " "));
  keys.push(await press(details, " "));
  const card = styleOf(details);
  return {id: details.id, before, opened, keys, closedAgain: !details.open,
    focusable: tabbables(doc).includes(summary), first: details.firstElementChild === summary,
    summaryHeight: box(summary).height, radius: card.borderTopLeftRadius, inset,
    background: card.backgroundColor,
    shadow: card.boxShadow};
}
const out = {};
for (const width of [360, 375, 390, 1265]) {
  await configure({meetings: [MEETING]});
  await openApp(`#/reuniao/${MEETING.meeting.id}`, {width, height: 812});
  let doc = appDocument();
  await waitFor(() => doc.getElementById("opcoes-avancadas-reuniao"), "acordeões da reunião");
  const cards = [];
  for (const details of doc.querySelectorAll("details.support-card")) {
    cards.push(await probe(details));
  }
  await openApp("#/gravar", {width, height: 812});
  doc = appDocument();
  const inner = await waitFor(() => doc.getElementById("import-advanced-options"), "importar");
  const win = doc.defaultView;
  const file = doc.getElementById("import-file");
  const transfer = new win.DataTransfer();
  transfer.items.add(new win.File(["teste"], "teste.wav", {type: "audio/wav"}));
  file.files = transfer.files;
  file.dispatchEvent(new win.Event("change", {bubbles: true}));
  await waitFor(() => inner.checkVisibility(), "opções de importação");
  const plain = styleOf(doc.getElementById("importar"));
  // As opções avançadas do consentimento, dentro do diálogo de verdade.
  const consentDialog = doc.getElementById("consent-dialog");
  consentDialog.showModal();
  await settle(doc);
  doc.querySelector("#consent-details > summary").click();
  const advanced = doc.getElementById("consent-advanced-options");
  await waitFor(() => advanced.checkVisibility(), "opções de gravação");
  const consent = await probe(advanced);
  consentDialog.close();
  out[width] = {cards, inner: await probe(inner), consent,
    card: {padding: [plain.paddingTop, plain.paddingLeft], radius: plain.borderTopLeftRadius,
      background: plain.backgroundColor, shadow: plain.boxShadow}};
}
return out;
"""

ROTATED = "matrix(6.12323e-17, 1, -1, 6.12323e-17, 0, 0)"


KEY_STEP = "tecla:"
# Parâmetros de Input.dispatchKeyEvent para um teclado de verdade.
DEVTOOLS_KEYS = {
    "Enter": {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "text": "\r"},
    "Space": {"key": " ", "code": "Space", "windowsVirtualKeyCode": 32, "text": " "},
    "Escape": {"key": "Escape", "code": "Escape", "windowsVirtualKeyCode": 27},
}
KEYS_EXPECTED = [
    {"key": "Enter", "trusted": True, "focused": True, "open": True},
    {"key": "Enter", "trusted": True, "focused": True, "open": False},
    {"key": "Space", "trusted": True, "focused": True, "open": True},
    {"key": "Space", "trusted": True, "focused": True, "open": False},
]


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class _DevTools:
    """Cliente mínimo do protocolo DevTools por WebSocket, só biblioteca padrão."""

    def __init__(self, url: str) -> None:
        parts = urlsplit(url)
        host, port = parts.hostname or "127.0.0.1", parts.port or 80
        self.sock = socket.create_connection((host, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.sock.sendall((
            f"GET {parts.path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n").encode("ascii"))
        head = b""
        while not head.endswith(b"\r\n\r\n"):
            head += self._exact(1)
        if not head.startswith(b"HTTP/1.1 101"):
            raise ConnectionError(head.decode("latin-1"))
        self.last_id = 0

    def _exact(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            chunk = self.sock.recv(size - len(data))
            if not chunk:
                raise ConnectionError("DevTools fechou a conexão")
            data += chunk
        return data

    def _send(self, text: str) -> None:
        data = text.encode("utf-8")
        header = bytearray([0x81])
        if len(data) < 126:
            header.append(0x80 | len(data))
        else:
            header.append(0x80 | 126)
            header += len(data).to_bytes(2, "big")
        mask = os.urandom(4)
        self.sock.sendall(bytes(header) + mask
                          + bytes(byte ^ mask[i % 4] for i, byte in enumerate(data)))

    def _receive(self) -> tuple[int, bytes]:
        first, second = self._exact(2)
        size = second & 0x7F
        if size == 126:
            size = int.from_bytes(self._exact(2), "big")
        elif size == 127:
            size = int.from_bytes(self._exact(8), "big")
        return first & 0x0F, self._exact(size)

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        self.last_id += 1
        self._send(json.dumps({"id": self.last_id, "method": method, "params": params}))
        while True:
            opcode, payload = self._receive()
            if opcode != 1:
                continue
            message = json.loads(payload)
            if message.get("id") == self.last_id:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    def close(self) -> None:
        self.sock.close()


def _page_socket(port: int) -> str:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", "/json/list")
        targets = json.loads(connection.getresponse().read())
    finally:
        connection.close()
    return next(target["webSocketDebuggerUrl"] for target in targets
                if target.get("type") == "page" and "/__test__/page" in target.get("url", ""))


class _Keyboard(threading.Thread):
    """Envia, pelo DevTools, cada tecla que o roteiro pede com um passo ``tecla:<nome>:<n>``."""

    def __init__(self, harness: BrowserHarness, port: int) -> None:
        super().__init__(daemon=True)
        self.harness = harness
        self.port = port
        self.sent: list[str] = []
        self.error: BaseException | None = None

    def run(self) -> None:
        devtools: _DevTools | None = None
        seen = 0
        try:
            while not self.harness.done.is_set():
                steps = self.harness.steps
                if seen >= len(steps):
                    time.sleep(0.01)
                    continue
                label = steps[seen]
                seen += 1
                if not label.startswith(KEY_STEP):
                    continue
                if devtools is None:
                    devtools = _DevTools(_page_socket(self.port))
                    devtools.call("Emulation.setFocusEmulationEnabled", enabled=True)
                name = label[len(KEY_STEP):].split(":")[0]
                key = DEVTOOLS_KEYS[name]
                devtools.call("Input.dispatchKeyEvent", type="keyDown", **key)
                up = {k: v for k, v in key.items() if k != "text"}
                devtools.call("Input.dispatchKeyEvent", type="keyUp", **up)
                self.sent.append(name)
        except BaseException as error:  # reportado ao teste depois do roteiro
            self.error = error
        finally:
            if devtools is not None:
                devtools.close()


def _accordion(browser: Path, flag: str) -> dict[str, Any]:
    script = (ACCORDION_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
              .replace("__KEY_STEP__", KEY_STEP))
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, script, timeout=120,
                         extra_flags=(flag, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    # 4 larguras x 5 acordeões x (Enter, Enter, Espaço, Espaço), todas pelo DevTools.
    assert keyboard.sent == ["Enter", "Enter", "Space", "Space"] * 20
    return result


def test_accordions_open_by_keyboard_with_visible_arrow(browser: Path) -> None:
    full = _accordion(browser, FULL_MOTION)
    reduced = _accordion(browser, REDUCE_MOTION)

    for width, padding in (("360", "20px"), ("375", "20px"), ("390", "20px"),
                           ("1265", "24px")):
        cards = full[width]["cards"]
        assert [card["id"] for card in cards] == [
            "apoio-participantes", "apoio-transcricao", "opcoes-avancadas-reuniao"]
        for item in [*cards, full[width]["inner"], full[width]["consent"]]:
            assert item["first"] and item["focusable"], item
            # Enter e Espaço de verdade, no <summary> focado: abrem e fecham.
            assert item["keys"] == KEYS_EXPECTED, item
            assert not item["before"]["open"] and item["opened"]["open"], item
            assert item["closedAgain"], item
            for state in (item["before"], item["opened"]):
                assert state["href"] == "#i-seta" and state["hidden"] == "true", item
                assert (state["width"], state["height"]) == (20, 20), item
                assert state["last"] and abs(state["rightGap"]) < 1, item
                assert state["duration"] == "0.14s", item
            assert item["before"]["transform"] == "none", item
            assert item["opened"]["transform"] in (ROTATED, "matrix(0, 1, -1, 0, 0, 0)"), item
        for card in cards:
            assert card["summaryHeight"] >= 56, card
            assert card["radius"] == "24px", card
            assert card["inset"] == [padding, padding, padding], card
            assert card["background"] == "rgb(242, 245, 247)", card
            assert card["shadow"] != "none", card
        plain = full[width]["card"]
        assert plain["padding"] == [padding, padding], plain
        assert (plain["radius"], plain["background"]) == ("24px", "rgb(242, 245, 247)"), plain
        assert plain["shadow"] != "none", plain
        # As opções internas continuam com 44 px.
        assert full[width]["inner"]["summaryHeight"] == 44
        assert full[width]["consent"]["summaryHeight"] >= 44, full[width]["consent"]

    for width in ("360", "375", "390", "1265"):
        for item in [*reduced[width]["cards"], reduced[width]["inner"],
                     reduced[width]["consent"]]:
            assert item["keys"] == KEYS_EXPECTED, item
            for state in (item["before"], item["opened"]):
                assert float(state["duration"].removesuffix("s")) <= 0.00001, item
            assert item["opened"]["transform"] != "none", item


# --- V7: títulos, foco, movimento e rodapé (DC-07, DC-15, DC-16, DC-08) -------------------------

V7_HELPERS_JS = r"""
const HEADINGS = "h1, h2, h3, h4, h5, h6";
const visible = (node) => node.checkVisibility({visibilityProperty: true});
function headingInfo(node) {
  const css = styleOf(node);
  const place = node.closest("dialog") ? "dialog" : node.closest("summary") ? "summary"
    : node.closest(".card") || node.matches(".delivery-surface > h2, .minutes-editor h2")
      ? "card" : "screen";
  return {level: Number(node.tagName[1]), id: node.id, text: node.textContent.trim().slice(0, 60),
    place, size: css.fontSize, family: css.fontFamily, style: css.fontStyle,
    weight: css.fontWeight, lineHeight: css.lineHeight};
}
const headings = (root) => [...root.querySelectorAll(HEADINGS)].filter(visible).map(headingInfo);
// Espera as animações finitas (entrada de aba e de diálogo) e as transições.
async function still(doc) {
  const finite = doc.getAnimations()
    .filter((item) => item.effect && item.effect.getComputedTiming().endTime !== Infinity);
  await Promise.allSettled(finite.map((item) => item.finished));
  await settle(doc);
}
async function show(route, view, ready) {
  const doc = appDocument();
  appWindow().location.hash = route;
  await waitFor(() => {
    const node = doc.getElementById(view);
    return node && !node.hidden ? node : null;
  }, `tela ${route}`);
  await waitFor(() => ready(doc), `conteúdo de ${route}`);
  await still(doc);
}
"""

HEADINGS_JS = r"""
const MEETING = __MEETING__;
const PROCESSING = __PROCESSING__;
const out = {};
for (const [width, height] of [[375, 812], [1265, 800]]) {
  await step(`títulos ${width}`);
  await configure({meetings: [MEETING, PROCESSING]});
  await openApp("#/gravar", {width, height});
  const doc = appDocument();
  await waitFor(() => doc.getElementById("capture-title"), "gravar");
  await doc.fonts.load('italic 500 40px "Cormorant Garamond"');
  await doc.fonts.load('500 18px "Roboto Flex"');
  await doc.fonts.ready;
  await still(doc);
  const routes = {gravar: headings(doc.body)};
  await show("#/historico", "view-historico", (d) => d.querySelector(".history-link"));
  routes.historico = headings(doc.body);
  await show("#/privacidade", "view-privacidade", () => true);
  routes.privacidade = headings(doc.body);
  await show("#/configuracoes", "view-configuracoes", () => true);
  routes.configuracoes = headings(doc.body);
  await show(`#/reuniao/${MEETING.meeting.id}`, "view-reuniao",
    (d) => d.getElementById("opcoes-avancadas-reuniao"));
  const closed = headings(doc.body);
  const supports = [...doc.querySelectorAll("details.support-card")];
  supports.forEach((details) => { details.open = true; });
  await settle(doc);
  routes.reuniao = headings(doc.body);
  const accordions = supports.map((details) => {
    const summary = details.querySelector(":scope > summary");
    const inside = (node) => Boolean(node) && summary.contains(node);
    const titles = [...summary.querySelectorAll(HEADINGS)];
    const content = [...details.children].filter((node) => node !== summary);
    const repeated = content.flatMap((node) => [...node.querySelectorAll(HEADINGS)])
      .filter(visible).map((node) => node.textContent.trim());
    const named = [details, ...content.filter((node) => node.matches("form, section#transcricao"))];
    const labelled = named.map((node) => {
      const target = doc.getElementById(node.getAttribute("aria-labelledby"));
      return {tag: node.tagName.toLowerCase(), inSummary: inside(target),
        name: target ? target.textContent.trim() : null};
    });
    return {id: details.id, titles: titles.map((node) => [node.tagName.toLowerCase(), node.id,
      node.textContent.trim()]), summaryText: summary.textContent.trim(), repeated, labelled};
  });
  const minutesText = styleOf(doc.querySelector(".minutes section p, .minutes section li"));
  const body = {minutes: minutesText.fontSize,
    privacy: styleOf(doc.getElementById("privacy-intro")).fontSize};
  await show(`#/reuniao/${PROCESSING.meeting.id}`, "view-reuniao",
    (d) => d.getElementById("processamento"));
  routes.processando = headings(doc.body);
  const dialog = doc.getElementById("consent-dialog");
  dialog.showModal();
  await still(doc);
  const dialogHeadings = headings(dialog);
  dialog.close();
  const example = doc.getElementById("example-dialog");
  example.showModal();
  await still(doc);
  const exampleHeadings = headings(example);
  example.close();
  out[width] = {routes, closed, accordions, body, dialog: dialogHeadings,
    example: exampleHeadings};
}
return out;
"""

SCREEN_TITLES = {
    "gravar": "capture-title",
    "historico": "history-heading",
    "privacidade": "privacy-heading",
    "configuracoes": "settings-heading",
}


def _no_skipped_level(levels: list[int]) -> bool:
    return bool(levels) and levels[0] <= 2 and all(
        after <= before + 1 for before, after in itertools.pairwise(levels))


def test_heading_sizes_levels_and_names_on_every_route(browser: Path) -> None:
    script = (HEADINGS_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
              .replace("__PROCESSING__", json.dumps(visual_data.processando())))
    with browser_harness(browser) as harness:
        result = run(harness, V7_HELPERS_JS + script, timeout=90, extra_flags=(REDUCE_MOTION,))

    for width, screen in (("375", "30px"), ("1265", "40px")):
        found = result[width]
        line = f"{float(screen.removesuffix('px')) * 1.12:g}px"
        routes = found["routes"]
        # DC-07.2: nenhum nível pulado, em nenhuma rota.
        for name, items in routes.items():
            assert _no_skipped_level([item["level"] for item in items]), (width, name, items)
        assert _no_skipped_level([item["level"] for item in found["closed"]]), found["closed"]
        # DC-07.1: título da tela em Cormorant itálica 500, 30/40 px e linha de 1,12.
        titles = [next(item for item in routes[name] if item["id"] == ident)
                  for name, ident in SCREEN_TITLES.items()]
        titles.append(routes["reuniao"][0])
        assert routes["reuniao"][0]["text"] == visual_data.curta()["meeting"]["title"]
        for item in titles:
            assert item["place"] == "screen", item
            assert (item["size"], item["lineHeight"]) == (screen, line), item
            assert item["family"].startswith('"Cormorant Garamond"'), item
            assert (item["style"], item["weight"]) == ("italic", "500"), item
        # Título em card, acordeão ou diálogo: 24 px. H3: Roboto Flex 500, 18 px.
        everything = [item for items in routes.values() for item in items]
        everything += found["dialog"] + found["example"]
        inner = [item for item in everything if item["level"] <= 2 and item["place"] != "screen"]
        assert {item["place"] for item in inner} == {"card", "summary", "dialog"}, inner
        assert all(item["size"] == "24px" for item in inner), inner
        h3 = [item for item in everything if item["level"] == 3]
        assert len(h3) >= 8, h3
        for item in h3:
            assert (item["size"], item["weight"]) == ("18px", "500"), item
            assert item["family"].startswith('"Roboto Flex"'), item
        assert found["body"] == {"minutes": "17px", "privacy": "16px"}
        # DC-07.3: título do acordeão no <summary>, sem repetir dentro, e seção com nome.
        accordions = {item["id"]: item for item in found["accordions"]}
        assert list(accordions) == [
            "apoio-participantes", "apoio-transcricao", "opcoes-avancadas-reuniao"]
        speakers = len(visual_data.curta()["speakers"])
        assert accordions["apoio-participantes"]["titles"] == [
            ["h2", "speakers-heading", f"Participantes ({speakers}) · Renomear falantes"]]
        assert accordions["apoio-transcricao"]["titles"][0][:2] == ["h2", "transcript-heading"]
        assert accordions["opcoes-avancadas-reuniao"]["titles"] == [
            ["h2", "advanced-heading", "Opções avançadas da reunião"]]
        for item in accordions.values():
            title = item["titles"][0][2]
            assert item["summaryText"] == title, item
            first_word = title.split()[0]
            assert not [text for text in item["repeated"] if first_word in text], item
            assert item["labelled"][0] == {"tag": "details", "inSummary": True, "name": title}
            assert all(entry["inSummary"] for entry in item["labelled"]), item
        assert [entry["tag"] for entry in accordions["apoio-participantes"]["labelled"]] == [
            "details", "form"]
        assert "section" in [entry["tag"] for entry in accordions["apoio-transcricao"]["labelled"]]


FOCUS_JS = r"""
const MEETING = __MEETING__;
let keyCount = 0;
// Tecla de verdade pelo DevTools, como no teste dos acordeões.
async function key(name) {
  const doc = appDocument();
  const value = {Tab: "Tab", Enter: "Enter"}[name];
  keyCount += 1;
  const arrived = new Promise((resolve, reject) => {
    const up = (event) => {
      if (event.key !== value || !event.isTrusted) return;
      doc.removeEventListener("keyup", up, true);
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(() => reject(new Error(`a tecla ${name} não chegou`)), 10000);
    doc.addEventListener("keyup", up, true);
  });
  await step(`__KEY_STEP__${name}:${keyCount}`);
  await arrived;
  await still(doc);
}
function ring(node) {
  const css = styleOf(node);
  return {name: node.id || node.tagName.toLowerCase() + ":" + node.textContent.trim().slice(0, 30),
    visible: node.matches(":focus-visible"), outline: css.outlineStyle, width: css.outlineWidth,
    offset: css.outlineOffset, radius: css.borderTopLeftRadius,
    focused: node.ownerDocument.activeElement === node};
}
const active = () => appDocument().activeElement;
const out = {};
for (const width of [375, 1265]) {
  await configure({meetings: [MEETING]});
  await openApp("#/gravar", {width, height: 812});
  const doc = appDocument();
  await waitFor(() => doc.getElementById("capture-title"), "gravar");
  await still(doc);
  const routes = [];
  // Troca de rota pelo teclado: foca a aba, Enter, título com foco e sem moldura; Tab, anel.
  for (const tab of ["historico", "privacidade", "configuracoes", "gravar"]) {
    doc.querySelector(`.tab-bar a[data-tab="${tab}"]`).focus({focusVisible: true});
    const link = ring(active());
    await key("Enter");
    await waitFor(() => !doc.getElementById(`view-${tab}`).hidden, `rota ${tab}`);
    await still(doc);
    const title = ring(active());
    await key("Tab");
    routes.push({tab, link, title, next: ring(active())});
  }
  // Histórico → reunião pela lista, com Enter.
  appWindow().location.hash = "#/historico";
  await waitFor(() => active().id === "history-heading", "tu{00ED}tulo do histu{00F3}rico");
  await sleep(300);
  const row = await waitFor(() => doc.querySelector(".history-link"), "lista");
  await still(doc);
  row.focus({focusVisible: true});
  await key("Enter");
  await waitFor(() => doc.getElementById("apoio-participantes"), "reuniu{00E3}o");
  await still(doc);
  const meetingTitle = ring(active());
  // Summary: Tab de verdade a partir do controle anterior; anel com canto arredondado.
  const summary = doc.querySelector("#apoio-participantes > summary");
  const order = tabbables(doc);
  order[order.indexOf(summary) - 1].focus({focusVisible: true});
  await key("Tab");
  const closedSummary = ring(active());
  await key("Enter");
  const openSummary = ring(active());
  // Depois de renomear, o app foca o título do acordeão: sem moldura.
  doc.getElementById("speakers-heading").focus();
  await still(doc);
  const speakers = ring(active());
  out[width] = {routes, meetingTitle, closedSummary, openSummary, speakers};
}
return out;
"""

DEVTOOLS_KEYS["Tab"] = {"key": "Tab", "code": "Tab", "windowsVirtualKeyCode": 9}

FOCUS_TITLES = {"historico": "history-heading", "privacidade": "privacy-heading",
                "configuracoes": "settings-heading", "gravar": "capture-title"}


def test_heading_focus_is_silent_and_controls_keep_the_ring(browser: Path) -> None:
    script = (FOCUS_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
              .replace("__KEY_STEP__", KEY_STEP))
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, V7_HELPERS_JS + script, timeout=120,
                         extra_flags=(FULL_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    # 2 larguras x (4 rotas x Enter e Tab + reunião + summary + Enter no summary).
    assert keyboard.sent == (["Enter", "Tab"] * 4 + ["Enter", "Tab", "Enter"]) * 2

    def has_ring(item: dict[str, Any]) -> bool:
        return (item["focused"] and item["visible"] and item["outline"] == "solid"
                and item["width"] == "2px" and item["offset"] == "4px")

    for width in ("375", "1265"):
        found = result[width]
        for route in found["routes"]:
            # DC-15.1: o título recebe o foco do teclado (é :focus-visible) e não tem moldura.
            title = route["title"]
            assert title["name"] == FOCUS_TITLES[route["tab"]], route
            assert title["focused"] and title["visible"] and title["outline"] == "none", route
            # DC-15.2: aba e o controle seguinte mantêm o anel de 2 px com recuo de 4 px.
            assert has_ring(route["link"]) and has_ring(route["next"]), route
            assert route["next"]["name"] != title["name"], route
        meeting = found["meetingTitle"]
        assert meeting["focused"] and meeting["outline"] == "none", meeting
        speakers = found["speakers"]
        assert speakers["name"] == "speakers-heading" and speakers["outline"] == "none", speakers
        closed, opened = found["closedSummary"], found["openSummary"]
        assert closed["name"].startswith("summary:Participantes"), closed
        assert has_ring(closed) and has_ring(opened), found
        assert closed["radius"] == "24px" and opened["radius"] == "24px", found


MOTION_V7_JS = r"""
const MEETING = __MEETING__;
await configure({meetings: [MEETING]});
await openApp(`#/reuniao/${MEETING.meeting.id}`, {width: 375, height: 812});
const doc = appDocument();
await waitFor(() => doc.getElementById("apoio-participantes"), "reunião");
await still(doc);
const ms = (text) => Math.max(...text.split(",").map((part) => {
  const value = parseFloat(part);
  return Math.round((part.trim().endsWith("ms") ? value : value * 1000) * 1000) / 1000;
}));
const animationOf = (node, pseudo) => {
  const items = node.getAnimations({subtree: Boolean(pseudo)})
    .filter((item) => item instanceof appWindow().CSSAnimation)
    .filter((item) => !pseudo || item.effect.pseudoElement === pseudo);
  return items.map((item) => ({name: item.animationName,
    duration: Math.round(item.effect.getComputedTiming().duration * 1000) / 1000,
    properties: [...new Set(item.effect.getKeyframes().flatMap((frame) => Object.keys(frame)
      .filter((prop) => !["offset", "computedOffset", "easing", "composite"].includes(prop))))]
      .sort()}));
};
const result = {};
const arrow = doc.querySelector("#apoio-participantes > summary > .ui-icon");
result.arrow = ms(styleOf(arrow).transitionDuration);
// Aba: troca de rota pelo app.
appWindow().location.hash = "#/privacidade";
const view = await waitFor(() => {
  const node = doc.getElementById("view-privacidade");
  return node && !node.hidden ? node : null;
}, "privacidade");
result.tab = {className: view.classList.contains("view-enter"), animations: animationOf(view),
  computed: ms(styleOf(view).animationDuration)};
await still(doc);
result.tabAfter = {className: view.classList.contains("view-enter"), hidden: view.hidden};
// Diálogo.
const dialog = doc.getElementById("consent-dialog");
dialog.showModal();
result.dialog = {animations: animationOf(dialog), computed: ms(styleOf(dialog).animationDuration),
  open: dialog.open};
await still(doc);
dialog.close();
// Toque: transição só de transform e a regra :active com escala 0,98.
const button = doc.getElementById("btn-privacy-connection");
const buttonCss = styleOf(button);
const active = [];
walkRules(doc, (rule) => {
  if (rule.selectorText && /(^|,\s*)button:active/.test(rule.selectorText)) {
    active.push([rule.style.transform, rule.style.transitionDuration]);
  }
});
result.touch = {property: buttonCss.transitionProperty, duration: ms(buttonCss.transitionDuration),
  active};
// Seta do acordeão e gravação.
const indicator = doc.getElementById("rec-indicator");
indicator.classList.add("is-active");
await settle(doc);
const pulse = appWindow().getComputedStyle(indicator, "::before");
result.recording = {name: pulse.animationName, duration: ms(pulse.animationDuration)};
indicator.classList.remove("is-active");
// Só opacity e transform: toda transição declarada e todo @keyframes das folhas do app.
const transitions = [];
const keyframes = [];
walkRules(doc, (rule) => {
  if (rule.constructor.name === "CSSKeyframesRule") {
    for (const frame of rule.cssRules) {
      keyframes.push([rule.name, [...frame.style]]);
    }
  } else if (rule.style && rule.style.transitionProperty) {
    transitions.push([rule.selectorText, rule.style.transitionProperty]);
  }
});
result.transitions = transitions;
result.keyframes = keyframes;
// Movimento reduzido: nenhum elemento passa de 0,01 ms (RNF-05).
dialog.showModal();
await settle(doc);
const slow = [];
for (const node of doc.querySelectorAll("*")) {
  for (const pseudo of [null, "::before", "::after"]) {
    const css = appWindow().getComputedStyle(node, pseudo);
    const longest = Math.max(ms(css.transitionDuration), ms(css.animationDuration));
    if (longest > 0.01) slow.push(`${node.tagName.toLowerCase()}#${node.id}${pseudo || ""}`);
  }
}
dialog.close();
result.slow = slow.slice(0, 20);
result.reduced = appWindow().matchMedia("(prefers-reduced-motion: reduce)").matches;
return result;
"""


def test_motion_is_short_and_off_when_reduced(browser: Path) -> None:
    script = MOTION_V7_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
    with browser_harness(browser) as harness:
        full = run(harness, V7_HELPERS_JS + script, timeout=90, extra_flags=(FULL_MOTION,))
        reduced = run(harness, V7_HELPERS_JS + script, timeout=90,
                      extra_flags=(REDUCE_MOTION,))

    enter = {"name": "surface-enter", "duration": 240, "properties": ["opacity", "transform"]}
    assert full["reduced"] is False and reduced["reduced"] is True
    # DC-16.1 e .2: aba e diálogo entram em 240 ms, só com opacity e transform.
    assert full["tab"] == {"className": True, "animations": [enter], "computed": 240}
    assert full["tabAfter"] == {"className": False, "hidden": False}
    assert full["dialog"] == {"animations": [enter], "computed": 240, "open": True}
    # Toque: 0,98 em 140 ms, só transform.
    assert full["touch"]["property"] == "transform" and full["touch"]["duration"] == 140
    assert ["scale(0.98)", ""] in full["touch"]["active"]
    assert full["arrow"] == 140
    assert full["recording"]["name"] == "recording-pulse"
    for selector, prop in full["transitions"]:
        assert set(prop.replace(" ", "").split(",")) <= {"transform", "opacity", "none"}, selector
    for name, props in full["keyframes"]:
        assert set(props) <= {"transform", "opacity"}, name
    # DC-16.3 e RNF-05: imediato com movimento reduzido, e tudo continua funcionando.
    for name in ("tab", "dialog"):
        assert reduced[name]["computed"] <= 0.01, reduced[name]
        assert all(item["duration"] <= 0.01 for item in reduced[name]["animations"]), reduced
    assert reduced["tabAfter"] == {"className": False, "hidden": False}
    assert reduced["dialog"]["open"] is True
    assert reduced["touch"]["duration"] <= 0.01 and reduced["arrow"] <= 0.01
    assert reduced["recording"]["name"] == "none" or reduced["recording"]["duration"] <= 0.01
    assert reduced["slow"] == []


FOOTER_JS = r"""
const out = {};
for (const width of [360, 375, 390, 768, 769, 1265]) {
  await openApp("#/gravar", {width, height: 800});
  const doc = appDocument();
  const footer = await waitFor(() => doc.querySelector(".site-footer"), "rodapé");
  await doc.fonts.ready;
  await still(doc);
  const text = doc.getElementById("site-footer-text");
  const link = footer.querySelector("a");
  out[width] = {height: box(footer).height, display: styleOf(footer).display,
    textHeight: box(text).height, lineHeight: parseFloat(styleOf(text).lineHeight),
    textColor: styleOf(text).color, linkColor: link && styleOf(link).color,
    link: link && {href: link.getAttribute("href"), text: link.textContent.trim(),
      parent: link.parentElement === footer, insideText: text.contains(link),
      top: box(link).y >= box(footer).y - 0.5,
      bottom: box(link).bottom <= box(footer).bottom + 0.5},
    footerText: text.textContent, overflow: text.scrollWidth - text.clientWidth};
}
// O link leva à Privacidade, que tem a informação que sai do rodapé no celular.
const doc = appDocument();
doc.querySelector(".site-footer a").click();
const privacy = await waitFor(() => {
  const node = doc.getElementById("view-privacidade");
  return node && !node.hidden ? node : null;
}, "privacidade");
out.privacy = privacy.textContent.replace(/\s+/g, " ");
out.hash = appWindow().location.hash;
return out;
"""


def test_footer_only_on_desktop(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, V7_HELPERS_JS + FOOTER_JS, timeout=90, extra_flags=(REDUCE_MOTION,))

    phrase = "Processamento local no seu PC · Exclusão definitiva disponível no Histórico"
    # DC-08.1: some até 768 px.
    for width in ("360", "375", "390", "768"):
        assert result[width]["height"] == 0 and result[width]["display"] == "none", result[width]
    # DC-08.2: no desktop, uma linha de 40 px, #43494F e link para Privacidade.
    for width in ("769", "1265"):
        found = result[width]
        assert found["height"] == 40, found
        assert found["textHeight"] <= found["lineHeight"] + 0.5, found
        assert found["textColor"] == found["linkColor"] == "rgb(67, 73, 79)", found
        assert found["link"] == {"href": "#/privacidade", "text": "Privacidade", "parent": True,
                                 "insideText": False, "top": True, "bottom": True}, found
        assert found["footerText"] == phrase
    assert result["1265"]["overflow"] == 0
    # DC-08.3: a informação do rodapé está em Privacidade.
    assert result["hash"] == "#/privacidade"
    privacy = result["privacy"]
    assert "O cras.atas processa as reuniões no seu PC." in privacy
    assert "A exclusão definitiva está sempre disponível no Histórico." in privacy

SUMMARY_CLICK_JS = r"""
const MEETING = __MEETING__;
let count = 0;
// Clique e tecla de verdade pelo DevTools; o passo só volta depois do evento chegar ao app.
async function real(kind, label, extra) {
  const doc = appDocument();
  const type = kind === "clique" ? "click" : "keyup";
  count += 1;
  const arrived = new Promise((resolve, reject) => {
    const seen = (event) => {
      if (!event.isTrusted) return;
      doc.removeEventListener(type, seen, true);
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(() => reject(new Error(`${label} não chegou`)), 10000);
    doc.addEventListener(type, seen, true);
  });
  await step(`${kind}:${label}:${count}${extra || ""}`);
  await arrived;
  await sleep(80);
  await still(doc);
}
const out = {};
for (const [width, height] of [[375, 812], [1265, 800]]) {
  await configure({meetings: [MEETING]});
  await openApp(`#/reuniao/${MEETING.meeting.id}`, {width, height});
  const doc = appDocument();
  await waitFor(() => doc.getElementById("apoio-participantes"), "reunião");
  await still(doc);
  const rows = [];
  for (const [id, heading] of [["apoio-participantes", "speakers-heading"],
                               ["apoio-transcricao", "transcript-heading"],
                               ["opcoes-avancadas-reuniao", "advanced-heading"]]) {
    const details = doc.getElementById(id);
    const summary = details.querySelector(":scope > summary");
    const title = doc.getElementById(heading);
    summary.scrollIntoView({block: "center"});
    await still(doc);
    // Ponto no meio da primeira palavra do título, em coordenadas da página de teste.
    const range = doc.createRange();
    range.setStart(title.firstChild, 0);
    range.setEnd(title.firstChild, 4);
    const word = range.getBoundingClientRect();
    const local = {x: word.left + word.width / 2, y: word.top + word.height / 2};
    const outer = frame.getBoundingClientRect();
    const x = Math.round(outer.left + frame.clientLeft + local.x);
    const y = Math.round(outer.top + frame.clientTop + local.y);
    const hit = doc.elementFromPoint(local.x, local.y);
    const before = details.open;
    await real("clique", id, `:${x}:${y}`);
    const afterClick = {open: details.open, focus: doc.activeElement === summary,
      active: doc.activeElement.id || doc.activeElement.tagName};
    await real("tecla", "Enter");
    const afterEnter = {open: details.open, focus: doc.activeElement === summary};
    await real("tecla", "Space");
    const afterSpace = {open: details.open, focus: doc.activeElement === summary};
    // O foco por código no título (só o de Participantes tem tabindex) continua silencioso.
    title.focus();
    const programmatic = {tabindex: title.getAttribute("tabindex"),
      focus: doc.activeElement === title,
      outline: styleOf(title).outlineStyle};
    rows.push({id, hit: hit === summary || summary.contains(hit) && hit !== title,
      hitTag: hit && (hit.id || hit.tagName), before, afterClick, afterEnter, afterSpace,
      programmatic, name: details.getAttribute("aria-labelledby")});
  }
  out[width] = rows;
}
return out;
"""


class _RealInput(_Keyboard):
    """Como ``_Keyboard``, mais o passo ``clique:<rótulo>:<n>:<x>:<y>`` com o mouse de verdade."""

    def run(self) -> None:
        devtools: _DevTools | None = None
        seen = 0
        try:
            while not self.harness.done.is_set():
                steps = self.harness.steps
                if seen >= len(steps):
                    time.sleep(0.01)
                    continue
                label = steps[seen]
                seen += 1
                if not label.startswith(("tecla:", "clique:", "toque:")):
                    continue
                if devtools is None:
                    devtools = _DevTools(_page_socket(self.port))
                    devtools.call("Emulation.setFocusEmulationEnabled", enabled=True)
                parts = label.split(":")
                if parts[0] == "toque":
                    point = {"x": float(parts[3]), "y": float(parts[4])}
                    devtools.call("Emulation.setTouchEmulationEnabled", enabled=True)
                    devtools.call("Input.dispatchTouchEvent", type="touchStart",
                                  touchPoints=[point])
                    devtools.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
                    self.sent.append("toque")
                    continue
                if parts[0] == "clique":
                    x, y = float(parts[3]), float(parts[4])
                    devtools.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
                    for kind in ("mousePressed", "mouseReleased"):
                        devtools.call("Input.dispatchMouseEvent", type=kind, x=x, y=y,
                                      button="left", clickCount=1)
                    self.sent.append("clique")
                    continue
                key = DEVTOOLS_KEYS[parts[1]]
                devtools.call("Input.dispatchKeyEvent", type="keyDown", **key)
                up = {k: v for k, v in key.items() if k != "text"}
                devtools.call("Input.dispatchKeyEvent", type="keyUp", **up)
                self.sent.append(parts[1])
        except BaseException as error:  # reportado ao teste depois do roteiro
            self.error = error
        finally:
            if devtools is not None:
                devtools.close()


def test_summary_title_click_keeps_focus_and_keys_toggle(browser: Path) -> None:
    """Review V7: clicar no texto do título foca o <summary>; Enter e Espaço alternam."""
    assert KEY_STEP == "tecla:"
    script = SUMMARY_CLICK_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
    port = _free_port()
    with browser_harness(browser) as harness:
        pointer = _RealInput(harness, port)
        pointer.start()
        try:
            result = run(harness, V7_HELPERS_JS + script, timeout=120,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            pointer.join(5)
    assert pointer.error is None, pointer.error
    assert pointer.sent == ["clique", "Enter", "Space"] * 6
    for width, rows in result.items():
        for row in rows:
            where = f"{width}px {row['id']}"
            assert row["afterClick"] == {"open": not row["before"], "focus": True,
                                         "active": row["afterClick"]["active"]}, where
            assert row["afterEnter"] == {"open": row["before"], "focus": True}, where
            assert row["afterSpace"] == {"open": not row["before"], "focus": True}, where
            if row["id"] == "apoio-participantes":
                assert row["programmatic"] == {"tabindex": "-1", "focus": True,
                                               "outline": "none"}, where
            assert row["name"], where
            assert row["hit"], (where, row["hitTag"])


# --- V8: navegação (DC-06, DC-32.1) -------------------------------------------------------------

NAV_JS = r"""
const HISTORY = __HISTORY__;
const LONG = __LONG__;
const ROUTES = [
  ["#/gravar", "view-gravar", (doc) => doc.getElementById("capture-title")],
  ["#/historico", "view-historico",
    (doc) => doc.getElementById("view-historico").textContent.includes(HISTORY[0].meeting.title)],
  ["#/privacidade", "view-privacidade", (doc) => doc.getElementById("privacy-heading")],
  ["#/configuracoes", "view-configuracoes", (doc) => doc.getElementById("settings-heading")],
  [`#/reuniao/${LONG.meeting.id}`, "view-reuniao",
    (doc) => doc.querySelector("[data-meeting-title]")?.textContent.includes(LONG.meeting.title)],
];
const navOf = (doc) => doc.querySelector("nav.tab-bar");
async function openRoutes(width, height) {
  await configure({meetings: [...HISTORY, LONG]});
  await openApp("#/gravar", {width, height});
  const doc = appDocument();
  await waitFor(() => doc.getElementById("capture-title"), "app");
  await doc.fonts.ready;
  return doc;
}
"""

FITS_JS = r"""
const out = [];
for (const [width, height] of [[320, 640], [375, 812], [1265, 800]]) {
  await step(`navegação ${width}`);
  const doc = await openRoutes(width, height);
  const win = appWindow();
  for (const [route, view, ready] of ROUTES) {
    await show(route, view, ready);
    const root = doc.documentElement;
    const nav = navOf(doc);
    out.push({width, route, scrollbar: win.innerWidth - root.clientWidth,
      overflow: root.scrollWidth - root.clientWidth, clientWidth: root.clientWidth,
      height: win.innerHeight, position: styleOf(nav).position, nav: box(nav),
      header: box(doc.querySelector(".site-header")).height,
      tabs: [...nav.querySelectorAll("a")].map((link) => {
        const label = link.querySelector(".tab-label");
        const icon = link.querySelector(".ui-icon");
        const outer = box(link);
        const text = box(label);
        return {name: label.textContent, width: outer.width, height: outer.height,
          lines: label.getClientRects().length, size: styleOf(label).fontSize,
          clipped: link.scrollWidth > link.clientWidth || text.x < outer.x - 0.5
            || text.right > outer.right + 0.5,
          icon: visible(icon) ? box(icon).width : 0};
      })});
  }
}
const doc = appDocument();
const nav = navOf(doc);
return {out, place: {navs: doc.querySelectorAll("nav").length, parent: nav.parentElement.tagName,
  previous: nav.previousElementSibling.className, next: nav.nextElementSibling.id}};
"""

TAB_NAMES = ["Gravar", "Histórico", "Privacidade", "Ajustes"]


def nav_script(*bodies: str) -> str:
    return (NAV_JS.replace("__HISTORY__", json.dumps(visual_data.historico_23()))
            .replace("__LONG__", json.dumps(visual_data.longa())) + "".join(bodies))


def test_navigation_fits_and_keeps_its_place(browser: Path) -> None:
    """DC-06.1, DC-06.6 e DC-32.1: quatro abas inteiras em 320 px com a barra clássica."""
    with browser_harness(browser) as harness:
        result = run(harness, V7_HELPERS_JS + nav_script(FITS_JS), timeout=240,
                     extra_flags=(REDUCE_MOTION,))

    assert [item["width"] for item in result["out"]] == [320] * 5 + [375] * 5 + [1265] * 5
    for item in result["out"]:
        where = f"{item['width']}px {item['route']}"
        assert item["scrollbar"] > 0, where  # barra de rolagem clássica visível
        assert item["overflow"] <= 0, where
        assert item["position"] == "fixed", where
        assert [tab["name"] for tab in item["tabs"]] == TAB_NAMES, where
        for tab in item["tabs"]:
            assert tab["width"] >= 44 and tab["height"] >= 44, (where, tab)
            assert tab["lines"] == 1 and not tab["clipped"], (where, tab)
        nav = item["nav"]
        if item["width"] <= 768:
            # Cápsula de 64 px, 16 px das laterais e 12 px do fundo; ícone de 24 sobre 12 px.
            assert (nav["x"], nav["height"]) == (16, 64), (where, nav)
            assert nav["right"] == item["clientWidth"] - 16, (where, nav)
            assert nav["bottom"] == item["height"] - 12, (where, nav)
            assert {(tab["icon"], tab["size"]) for tab in item["tabs"]} == {(24, "12px")}, where
            assert item["header"] <= 56, where
        else:
            assert (nav["y"], nav["height"]) == (0, 64), (where, nav)
            assert {(tab["icon"], tab["size"]) for tab in item["tabs"]} == {(0, "15px")}, where
            assert item["header"] == 64, where
    # DC-06.6: um só <nav>, entre o cabeçalho e o aviso de conexão, como na base.
    assert result["place"] == {"navs": 1, "parent": "BODY", "previous": "site-header",
                               "next": "offline-banner"}


END_JS = r"""
async function atEnd(doc) {
  await doc.fonts.ready;
  const root = doc.documentElement;
  const win = doc.defaultView;
  win.scrollTo(0, root.scrollHeight);
  await settle(doc);
  if (Math.abs(win.scrollY + win.innerHeight - root.scrollHeight) > 1)
    throw Error("Página não chegou ao fim");
}
function requireClear(doc, node, label) {
  const nav = navOf(doc);
  const fixed = styleOf(nav).position === "fixed" && !nav.contains(node)
    && !node.closest(".site-header");
  const desktop = doc.defaultView.innerWidth > 768;
  const top = fixed && desktop ? box(nav).bottom : 0;
  const bottom = fixed && !desktop ? box(nav).y : doc.defaultView.innerHeight + 0.5;
  const r = box(node);
  if (!visible(node) || r.y < top || r.bottom > bottom || r.x < 0
      || r.right > doc.documentElement.clientWidth + 0.5 || focusState(node).covered)
    throw Error(label + " " + describe(node) + " " + JSON.stringify({r, top, bottom}));
}
"""


PRIVACY_JS = r"""
const widths = __WINDOWS__;
const healthBase = __HEALTH__;
let keyNumber = 0;
async function press(doc, name) {
  const value = {Tab: "Tab", ShiftTab: "Tab", Enter: "Enter", Space: " "}[name];
  let received = false;
  const listener = (event) => { if (event.isTrusted && event.key === value) received = true; };
  doc.addEventListener("keyup", listener, true);
  try {
    await step("tecla:" + name + ":" + ++keyNumber);
    await waitFor(() => received, name);
  } finally { doc.removeEventListener("keyup", listener, true); }
  await settle(doc);
}
function must(condition, label) { if (!condition) throw Error(label); }
for (const [width,height] of widths) {
  for (const paired of [false,true]) for (const long of [false,true]) {
    const label = [width,height,paired,long].join("/");
    const health = structuredClone(healthBase);
    health.auth_required = paired;
    if (long) {
      health.external_llm_active = true;
      health.minutes_provider = "openai_compatible";
      health.asr_providers[1].ready = false;
      health.disk_free_mb = 374583;
    }
    await configure({health});
    await openApp("#/privacidade",{width,height});
    const doc = appDocument(), route = doc.getElementById("view-privacidade");
    const dl = doc.getElementById("privacy-runtime"), details = dl.parentElement;
    const summary = details.firstElementChild, logout = doc.getElementById("btn-logout");
    const config = doc.getElementById("btn-privacy-connection");
    const qr = doc.getElementById("btn-show-qr");
    const footer = doc.querySelector(".site-footer-link");
    const lastRoute = paired ? logout : summary;
    await waitFor(() => dl.lastElementChild?.textContent === health.version
      && visible(logout) === paired, "dados e pareamento " + label);
    must(!details.open && summary.matches("summary")
      && summary.textContent.trim() === "Detalhes técnicos"
      && dl.getAttribute("aria-live") === "polite", label);
    const words = () => [...dl.children].map(node => [node.tagName,node.textContent]);
    const before = words();
    health.version = "1.2.3-teste";
    await configure({health});
    doc.dispatchEvent(new Event("visibilitychange"));
    await waitFor(() => dl.lastElementChild.textContent === health.version, "atualização fechada");
    before.at(-1)[1] = health.version;
    const expected = JSON.stringify(before);
    function focused(node) {
      must(doc.activeElement === node && node.matches(":focus-visible")
        && styleOf(node).outlineWidth === "2px", label + " foco " + describe(node));
      requireClear(doc,node,label);
    }
    async function geometry(open) {
      await atEnd(doc);
      must(details.open === open && JSON.stringify(words()) === expected, label + " dados");
      const global = tabbables(doc.body).filter(n => !navOf(doc).contains(n)).at(-1);
      must(global === (width > 768 ? footer : lastRoute)
        && tabbables(route).at(-1) === lastRoute, label + " ordem");
      for (const node of [global,lastRoute,summary]) requireClear(doc,node,label);
      if (!open && width === 320 && !paired) requireClear(doc,config,label);
      must(doc.documentElement.scrollWidth <= doc.documentElement.clientWidth, label + " overflow");
    }
    await geometry(false);
    const order = tabbables(doc.body);
    must(order.includes(qr) === paired && order.includes(logout) === paired, label + " QR/logout");
    order[0].focus({focusVisible:true});
    for (const node of order.slice(1)) {
      await press(doc,"Tab");
      focused(node);
    }
    const prior = order[order.indexOf(summary)-1];
    prior.focus();
    await press(doc,"Tab"); focused(summary);
    await press(doc,"Enter"); focused(summary);
    await geometry(true);
    for (const node of dl.children) {
      node.scrollIntoView({block:"center"});
      await settle(doc);
      requireClear(doc,node,label);
      must(box(node).y >= box(summary).bottom - 0.5,
        label + " linha sob título " + node.textContent);
    }
    config.focus();
    await settle(doc);
    requireClear(doc,config,label);
    prior.focus();
    await press(doc,"Tab"); focused(summary);
    if (paired) {
      await press(doc,"Tab"); focused(logout);
      await press(doc,"ShiftTab"); focused(summary);
    }
    await press(doc,"Space"); focused(summary);
    await geometry(false);
  }
}
return true;
"""


def _privacy_matrix(browser: Path, windows: tuple[tuple[int, int], ...]) -> None:
    from tests.integration.browser_harness import default_health

    script = PRIVACY_JS.replace("__HEALTH__", json.dumps(default_health()))
    script = script.replace("__WINDOWS__", json.dumps(windows))
    port = _free_port()
    with browser_harness(browser) as harness, pytest.MonkeyPatch.context() as patch:
        patch.setitem(DEVTOOLS_KEYS, "ShiftTab", {**DEVTOOLS_KEYS["Tab"], "modifiers": 8})
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            assert run(harness, V7_HELPERS_JS + nav_script(END_JS, script), timeout=300,
                       extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
        assert keyboard.error is None, keyboard.error


LAST_FOCUS_JS = r"""
const out = [];
for (const [width, height] of [[320, 640], [375, 812], [1265, 800]]) {
  await step(`foco ${width}`);
  const doc = await openRoutes(width, height);
  const win = appWindow();
  for (const [route, view, ready] of ROUTES) {
    await show(route, view, ready);
    const nav = navOf(doc);
    win.scrollTo(0, doc.documentElement.scrollHeight);
    await settle(doc);
    const controls = tabbables(doc.body).filter((node) => !nav.contains(node));
    const last = controls[controls.length - 1];
    const item = {width, route, last: describe(last), lastBox: box(last), bar: box(nav),
      height: win.innerHeight,
      atEnd: Math.abs(win.scrollY + win.innerHeight - doc.documentElement.scrollHeight) <= 1};
    item.footer = last.matches(".site-footer-link");
    const cycle = await tabCycle(doc.body);
    item.count = cycle.length;
    item.hidden = cycle.filter((stop) => !stop.focused || !stop.inside || stop.covered
      || stop.trapped);
    out.push(item);
  }
}
return out;
"""


def test_last_control_and_focus_stay_clear_of_bars(browser: Path) -> None:
    """DC-06.2 e DC-06.3: o fim de cada rota e cada parada do Tab ficam fora da barra."""
    with browser_harness(browser) as harness:
        result = run(harness, V7_HELPERS_JS + nav_script(LAST_FOCUS_JS), timeout=300,
                     extra_flags=(REDUCE_MOTION,))

    assert len(result) == 15
    for item in result:
        where = f"{item['width']}px {item['route']} {item['last']}"
        assert item["atEnd"], where
        last, bar = item["lastBox"], item["bar"]
        if item["width"] <= 768:
            assert last["y"] >= 0 and last["bottom"] <= bar["y"], (where, last, bar)
        else:
            # Meio pixel de folga, como em focusState(): o fim da rolagem é fracionário.
            assert item["footer"], where
            bottom = item["height"] + 0.5
            assert last["y"] >= bar["bottom"] and last["bottom"] <= bottom, (where, last)
        assert item["count"] > 4, where
        assert item["hidden"] == [], (where, item["hidden"])


    _privacy_matrix(browser, WINDOWS[:3])


AX_STEP = "ax:"


class _AxProbe(threading.Thread):
    """A cada passo ``ax:<nome>``, lê pelo DevTools a árvore de acessibilidade do iframe do app."""

    def __init__(self, harness: BrowserHarness, port: int) -> None:
        super().__init__(daemon=True)
        self.harness = harness
        self.port = port
        self.trees: dict[str, dict[str, Any]] = {}
        self.error: BaseException | None = None

    def _read(self, devtools: _DevTools) -> dict[str, Any]:
        frames = devtools.call("Page.getFrameTree")["frameTree"]["childFrames"]
        nodes = devtools.call("Accessibility.getFullAXTree",
                              frameId=frames[0]["frame"]["id"])["nodes"]

        def value(node: dict[str, Any], key: str) -> Any:
            return (node.get(key) or {}).get("value")

        shown = [node for node in nodes if not node.get("ignored")]
        return {"navigation": [value(node, "name") for node in shown
                               if value(node, "role") == "navigation"],
                "links": sorted({value(node, "name") for node in shown
                                 if value(node, "role") == "link"})}

    def run(self) -> None:
        devtools: _DevTools | None = None
        seen = 0
        try:
            while not self.harness.done.is_set():
                steps = self.harness.steps
                if seen >= len(steps):
                    time.sleep(0.01)
                    continue
                label = steps[seen]
                seen += 1
                if not label.startswith(AX_STEP):
                    continue
                if devtools is None:
                    devtools = _DevTools(_page_socket(self.port))
                    devtools.call("DOM.enable")
                    devtools.call("Accessibility.enable")
                self.trees[label[len(AX_STEP):]] = self._read(devtools)
                devtools.call("Runtime.evaluate",
                              expression=f"window.__axSeen = {len(self.trees)}")
        except BaseException as error:  # reportado ao teste depois do roteiro
            self.error = error
        finally:
            if devtools is not None:
                devtools.close()


LEAVES_JS = r"""
let axCount = 0;
async function state(label) {
  const doc = appDocument();
  const nav = navOf(doc);
  await settle(doc);
  axCount += 1;
  await step(`__AX_STEP__${label}`);
  await waitFor(() => window.__axSeen === axCount, `árvore de acessibilidade ${label}`);
  const links = [...nav.querySelectorAll("a")];
  const r = box(nav);
  const hit = doc.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
  return {label, visibility: styleOf(nav).visibility,
    inTab: tabbables(doc.body).filter((node) => nav.contains(node)).length,
    seen: links.filter(visible).length, hitNav: Boolean(hit && nav.contains(hit)),
    padding: styleOf(doc.body).paddingBottom};
}
const out = [];
await openReading(MOBILE);
out.push(await state("leitura-375"));
await startEditing();
out.push(await state("edicao-375"));
await openReading({width: 320, height: 640});
await startEditing();
out.push(await state("edicao-320"));
await openApp("#/historico", MOBILE);
await openKeyboard(appDocument(), 476);
out.push(await state("teclado-375"));
await closeKeyboard(appDocument());
out.push(await state("sem-teclado-375"));
await openReading(DESKTOP);
await startEditing();
out.push(await state("edicao-1265"));
await openApp("#/historico", DESKTOP);
await openKeyboard(appDocument(), 464);
out.push(await state("teclado-1265"));
return out;
"""

NAV_LANDMARK = "Seções do aplicativo"
# Teclado simulado pelo caminho real de initViewport(): a área visível encolhe e o foco vai para
# um campo de texto. O teclado de verdade fica na verificação manual.
KEYBOARD_HELPERS_JS = r"""
async function openKeyboard(doc, height) {
  const viewport = doc.defaultView.visualViewport;
  Object.defineProperty(viewport, "height", {configurable: true, get: () => height});
  const field = await waitFor(() => {
    const node = doc.getElementById("history-q");
    return node && node.checkVisibility() ? node : null;
  }, "busca do Histórico");
  field.focus();
  await waitFor(() => doc.documentElement.getAttribute("data-keyboard") === "open",
    "teclado aberto");
}
async function closeKeyboard(doc) {
  delete doc.defaultView.visualViewport.height;
  doc.activeElement.blur();
  await waitFor(() => !doc.documentElement.hasAttribute("data-keyboard"), "teclado fechado");
}
"""


def test_navigation_leaves_when_editing_or_typing(browser: Path) -> None:
    """DC-06.4: no celular, com editor ou teclado, a barra sai da tela, do Tab e da árvore."""
    port = _free_port()
    script = surfaces_script(V7_HELPERS_JS + KEYBOARD_HELPERS_JS
                             + nav_script(LEAVES_JS.replace("__AX_STEP__", AX_STEP)))
    with browser_harness(browser) as harness:
        probe = _AxProbe(harness, port)
        probe.start()
        try:
            result = run(harness, script, timeout=180,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            probe.join(10)
    assert probe.error is None, probe.error
    states = {item["label"]: item for item in result}
    assert list(states) == list(probe.trees) == [
        "leitura-375", "edicao-375", "edicao-320", "teclado-375", "sem-teclado-375",
        "edicao-1265", "teclado-1265"]
    for label in ("leitura-375", "sem-teclado-375"):
        assert states[label] == {"label": label, "visibility": "visible", "inTab": 4, "seen": 4,
                                 "hitNav": True, "padding": "104px"}, states[label]
        assert probe.trees[label]["navigation"] == [NAV_LANDMARK], probe.trees[label]
    for label in ("edicao-375", "edicao-320", "teclado-375"):
        # Sem espaço sobrando: o recuo de 104 px sai junto com a barra.
        assert states[label] == {"label": label, "visibility": "hidden", "inTab": 0, "seen": 0,
                                 "hitNav": False, "padding": "0px"}, states[label]
        tree = probe.trees[label]
        assert tree["navigation"] == [], tree
        assert not {"Gravar", "Histórico", "Ajustes"} & set(tree["links"]), tree
    for label in ("edicao-1265", "teclado-1265"):
        found = states[label]
        assert (found["visibility"], found["inTab"], found["seen"], found["hitNav"]) == (
            "visible", 4, 4, True), found
        assert probe.trees[label]["navigation"] == [NAV_LANDMARK], probe.trees[label]


SHORT_JS = r"""
const out = [];
for (const [width, height] of [[640, 400], [195, 422]]) {
  await step(`janela ${width}x${height}`);
  const doc = await openRoutes(width, height);
  for (const [route, view, ready] of ROUTES) {
    await show(route, view, ready);
    appWindow().scrollTo(0, 0);
    await settle(doc);
    const root = doc.documentElement;
    const nav = navOf(doc);
    out.push({width, route, position: styleOf(nav).position, ...material(nav),
      overflow: root.scrollWidth - root.clientWidth,
      below: box(nav).y >= box(doc.querySelector(".site-header")).bottom - 0.5,
      padding: [styleOf(doc.body).paddingTop, styleOf(doc.body).paddingBottom],
      tabs: [...nav.querySelectorAll("a")].map((link) => ({width: box(link).width,
        height: box(link).height,
        lines: link.querySelector(".tab-label").getClientRects().length}))});
    await atEnd(doc);
    const last = tabbables(doc.body).filter(n => !nav.contains(n)).at(-1);
    requireClear(doc,last,route);
    const cycle = await tabCycle(doc.body);
    if (cycle.some(n => !n.focused || !n.inside || n.covered || n.trapped)) throw Error(route);
  }
  // Player da reunião longa com o erro aberto (seção 4.2, "Janela estreita na V8").
  await step(`player ${width}x${height}`);
  const win = appWindow();
  const root = doc.documentElement;
  doc.getElementById("apoio-transcricao").open = true;
  await waitFor(() => doc.querySelector(".audio-player-toggle"), "player");
  const slot = doc.getElementById("audio-player-slot");
  const error = doc.querySelector(".audio-player-error");
  const retry = error.querySelector(".audio-player-retry");
  const speech = doc.querySelector("#apoio-transcricao .segment");
  const inWindow = (node) => {
    const rect = node.getBoundingClientRect();
    return rect.top >= -0.5 && rect.bottom <= win.innerHeight + 0.5 && rect.left >= -0.5
      && rect.right <= root.clientWidth + 0.5;
  };
  // Erro pelo caminho real do app: o <audio> do player é alcançado pela chamada a play().
  const used = [];
  const proto = win.HTMLMediaElement.prototype;
  const originalPlay = proto.play;
  proto.play = function play() {
    if (!used.includes(this)) used.push(this);
    return originalPlay.call(this);
  };
  const toggle = doc.querySelector(".audio-player-toggle");
  toggle.click();
  await waitFor(() => toggle.textContent.trim() === "Pausar", "áudio tocando");
  speech.scrollIntoView({block: "start"});
  speech.focus({preventScroll: true});
  await settle(doc);
  const quiet = styleOf(slot).top;
  used[0].dispatchEvent(new win.Event("error"));
  await waitFor(() => !error.hidden, "erro na tela");
  await sleep(250);
  await settle(doc);
  const variable = styleOf(doc.getElementById("apoio-transcricao"))
    .getPropertyValue("--player-controls").trim();
  const player = {quiet, top: styleOf(slot).top, overflow: root.scrollWidth - root.clientWidth,
    speech: doc.activeElement === speech, retryName: retry.textContent.trim(),
    text: inWindow(error.querySelector(".audio-player-error-text")), retry: inWindow(retry),
    boxes: {error: box(error), retry: box(retry), slot: box(slot), window: win.innerHeight,
      clientWidth: root.clientWidth},
    controls: box(doc.querySelector(".audio-player-controls")).height,
    variable: variable ? parseFloat(variable) * parseFloat(styleOf(root).fontSize) : null,
    keyboard: {}};
  for (const [name, node] of [["Tocar", doc.querySelector(".audio-player-toggle")],
    ["Posição do áudio", doc.querySelector(".audio-player-slider")]]) {
    node.focus({preventScroll: true});
    await settle(doc);
    player.keyboard[name] = {visible: node.matches(":focus-visible"), inside: inWindow(node),
      top: styleOf(slot).top};
    speech.focus({preventScroll: true});
    await settle(doc);
  }
  error.hidden = true;
  await settle(doc);
  player.closed = styleOf(slot).top;
  out.push({width, route: "player", player});
}
return out;
"""


def test_short_or_narrow_window_keeps_navigation_in_flow(browser: Path) -> None:
    """DC-06.5: abaixo de 480 px de altura ou de 320 de largura, no fluxo e opaca."""
    with browser_harness(browser) as harness:
        result = run(harness, surfaces_script(V7_HELPERS_JS + nav_script(END_JS, SHORT_JS)),
                     timeout=180, extra_flags=(REDUCE_MOTION,))

    assert [item["width"] for item in result] == [640] * 6 + [195] * 6
    for item in result:
        where = f"{item['width']}px {item['route']}"
        if item["route"] == "player":
            _assert_narrow_player(item["width"], item["player"])
            continue
        assert item["position"] == "static" and item["below"], (where, item)
        assert (item["alpha"], item["backdrop"], item["shadow"]) == (1, "none", "none"), where
        assert item["overflow"] <= 0, where
        assert item["padding"] == ["0px", "0px"], where
        for tab in item["tabs"]:
            assert tab["width"] >= 44 and tab["height"] >= 44 and tab["lines"] == 1, (where, tab)


    _privacy_matrix(browser, WINDOWS[3:])


def _assert_narrow_player(width: int, player: dict[str, Any]) -> None:
    """Seção 4.2, provas 1 a 5: erro preso no topo abaixo de 320 px, player inteiro no foco."""
    where = f"{width}px player"
    assert player["overflow"] <= 0, (where, player)
    assert player["quiet"] == "0px" and player["closed"] == "0px", (where, player)
    assert player["speech"] and player["retryName"] == "Tentar de novo", (where, player)
    assert player["text"] and player["retry"], (where, player["boxes"])
    for name, found in player["keyboard"].items():
        assert found == {"visible": True, "inside": True, "top": "0px"}, (where, name, found)
    if width < 320:
        assert player["variable"] is not None, (where, player)
        assert abs(player["controls"] - player["variable"]) <= 1, (where, player)
        assert player["top"] == f"-{player['variable']:g}px", (where, player)
    else:
        assert player["variable"] is None and player["top"] == "0px", (where, player)


KEYBOARD_JS = r"""
const { readKeyboard } = await import("/js/viewport.js");
const math = __CASES__.map(([input]) => readKeyboard(input));
await openApp("#/historico", {width: 375, height: 812});
const doc = appDocument();
const root = doc.documentElement;
const nav = doc.querySelector("nav.tab-bar");
const read = async () => {
  await settle(doc);
  return {visibility: styleOf(nav).visibility, padding: styleOf(doc.body).paddingBottom,
    scroll: styleOf(root).scrollPaddingBottom,
    inset: root.style.getPropertyValue("--keyboard-inset")};
};
await waitFor(() => doc.getElementById("history-q"), "busca do Histórico");
const before = await read();
await openKeyboard(doc, 476);
const open = await read();
await closeKeyboard(doc);
return {math, before, open, closed: await read()};
"""


def _keys(height: int, offset: int = 0, scale: float = 1, typing: bool = True) -> dict[str, Any]:
    return {"innerHeight": 812, "height": height, "offsetTop": offset, "scale": scale,
            "typing": typing}


KEYBOARD_CASES = [
    (_keys(812), {"open": False, "inset": 0}),
    (_keys(476), {"open": True, "inset": 336}),
    (_keys(693), {"open": False, "inset": 0}),  # 119 px cobertos: ainda fechado
    (_keys(692), {"open": True, "inset": 120}),  # 120 px: aberto
    (_keys(476, scale=2), {"open": False, "inset": 0}),  # zoom de pinça, não teclado
    (_keys(476, typing=False), {"open": False, "inset": 0}),  # foco fora de campo de texto
    (_keys(476, offset=100), {"open": True, "inset": 236}),
    (_keys(900), {"open": False, "inset": 0}),
]


def test_keyboard_inset_math(browser: Path) -> None:
    """DC-06.4: a conta do teclado e a barra que sai quando ele abre (H: teclado real)."""
    script = KEYBOARD_HELPERS_JS + KEYBOARD_JS.replace("__CASES__", json.dumps(KEYBOARD_CASES))
    with browser_harness(browser) as harness:
        result = run(harness, script, timeout=60, extra_flags=(REDUCE_MOTION,))

    assert result["math"] == [expected for _, expected in KEYBOARD_CASES]
    shown = {"visibility": "visible", "padding": "104px", "scroll": "96px", "inset": ""}
    assert result["before"] == shown
    assert result["open"] == {"visibility": "hidden", "padding": "0px", "scroll": "auto",
                              "inset": "336px"}
    assert result["closed"] == shown


# --- V9: diálogos, exclusão definitiva e impressão (DC-12, DC-19, DC-09) ------------------------

DIALOGS_JS = r"""
const MEETING = __MEETING__;
const ID = MEETING.meeting.id;
const AI_ON = 'button[data-ai-action="on"][data-ai-provider="claude"]';
// Uma regra de diálogo no celular cita a área segura de baixo (iPhone).
let safeArea = false;
let keyCount = 0;
async function pressEscape(doc) {
  keyCount += 1;
  let trusted = false;
  const arrived = new Promise((resolve, reject) => {
    const down = (event) => { if (event.key === "Escape") trusted = event.isTrusted; };
    const up = (event) => {
      if (event.key !== "Escape") return;
      cleanup();
      resolve();
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error("o Esc não chegou ao app"));
    }, 10000);
    function cleanup() {
      clearTimeout(timer);
      doc.removeEventListener("keydown", down, true);
      doc.removeEventListener("keyup", up, true);
    }
    doc.addEventListener("keydown", down, true);
    doc.addEventListener("keyup", up, true);
  });
  await step(`__KEY_STEP__Escape:${keyCount}`);
  await arrived;
  return trusted;
}
function readSheet(doc, dialog) {
  const win = doc.defaultView;
  const s = styleOf(dialog);
  const back = win.getComputedStyle(dialog, "::backdrop");
  const body = dialog.querySelector(".dialog-body");
  const actions = dialog.querySelector(".dialog-actions");
  const row = actions && actions.querySelector(":scope > .btn-row");
  const buttons = row ? [...row.querySelectorAll(":scope > button")].map((node) => ({
    text: node.textContent.trim(), primary: node.matches(".btn-primary, .btn-danger"),
    ...box(node)})) : [];
  return {modal: dialog.matches(":modal"), box: box(dialog), maxHeight: s.maxHeight,
    radius: [s.borderTopLeftRadius, s.borderTopRightRadius, s.borderBottomRightRadius,
      s.borderBottomLeftRadius],
    backdrop: back.backgroundColor, backdropFilter: back.backdropFilter,
    body: Boolean(body), overflowY: body ? styleOf(body).overflowY : null,
    titleInBody: Boolean(body && body.querySelector("h2")),
    actionsInBody: Boolean(body && actions && body.contains(actions)),
    rowBox: row ? box(row) : null, buttons, direction: row ? styleOf(row).flexDirection : null,
    window: {width: doc.documentElement.clientWidth, height: win.innerHeight}};
}
async function probe(doc, name, dialog, cancel, isOpener) {
  await waitFor(() => dialog.open, `${name} aberto`);
  // A entrada (DC-16) sobe 8 px; mede depois dela, mesmo com a máquina ocupada.
  await Promise.allSettled(dialog.getAnimations().map((item) => item.finished));
  await settle(doc);
  const found = readSheet(doc, dialog);
  const body = dialog.querySelector(".dialog-body");
  const title = dialog.querySelector("h2");
  const actions = dialog.querySelector(".dialog-actions");
  found.tall = null;
  if (body && actions) {
    // Conteúdo bem maior que a janela: só o corpo rola; título e botões ficam na tela.
    const spacer = doc.createElement("div");
    spacer.style.height = "3000px";
    body.append(spacer);
    await settle(doc);
    const before = {title: box(title), actions: box(actions)};
    body.scrollTop = 1000;
    dialog.scrollTop = 1000;
    await settle(doc);
    found.tall = {dialog: box(dialog), before, after: {title: box(title), actions: box(actions)},
      bodyScroll: body.scrollTop, dialogScroll: dialog.scrollTop};
    spacer.remove();
    body.scrollTop = 0;
    await settle(doc);
  }
  if (closeWithEscape) found.escape = await pressEscape(doc);
  else cancel.click();
  await waitFor(() => !dialog.open, `${name} fechado`);
  await sleep(120);
  await settle(doc);
  const active = doc.activeElement;
  return {name, ...found, closed: !dialog.open, focus: Boolean(active && isOpener(active)),
    active: active ? describe(active) : null};
}
async function openWith(doc, opener) {
  opener.focus();
  await settle(doc);
  opener.click();
}
let closeWithEscape;
const out = {};
for (const [width, height] of [[320, 640], [1265, 800]]) {
  for (closeWithEscape of [false, true]) {
    const items = [];
    // Gravar: consentimento, exemplo e conexão (o banner offline aberto à mão).
    await configure({meetings: [MEETING]});
    let win = await openApp("#/gravar", {width, height});
    let doc = appDocument();
    win.focus();
    if (!safeArea) {
      walkRules(doc, (rule) => {
        if (rule.constructor.name === "CSSMediaRule"
          && rule.media.mediaText.includes("max-width: 768px")) {
          for (const inner of rule.cssRules) {
            if (inner.selectorText === "dialog"
              && inner.cssText.includes("safe-area-inset-bottom")) {
              safeArea = true;
            }
          }
        }
      });
    }
    const record = await waitFor(() => {
      const node = doc.getElementById("btn-record");
      return node && !node.disabled ? node : null;
    }, "botão de gravar");
    await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"),
      "/health");
    class FakeRecorder extends win.EventTarget {
      constructor() { super(); this.mimeType = "audio/webm"; this.state = "inactive"; }
      static isTypeSupported(type) { return type.startsWith("audio/webm"); }
      start() { this.state = "recording"; }
      stop() { this.state = "inactive"; this.dispatchEvent(new win.Event("stop")); }
    }
    Object.defineProperty(win, "MediaRecorder", {configurable: true, writable: true,
      value: FakeRecorder});
    Object.defineProperty(win.navigator, "mediaDevices", {configurable: true, value: {
      getUserMedia: async () => new win.MediaStream()}});
    await openWith(doc, record);
    items.push(await probe(doc, "consent", doc.getElementById("consent-dialog"),
      doc.getElementById("consent-cancel"), (node) => node === record));
    const example = doc.getElementById("btn-example");
    await openWith(doc, example);
    items.push(await probe(doc, "example", doc.getElementById("example-dialog"),
      doc.getElementById("btn-example-close"), (node) => node === example));
    const banner = doc.getElementById("offline-banner");
    banner.hidden = false;
    const connection = doc.getElementById("btn-open-connection");
    await openWith(doc, connection);
    items.push(await probe(doc, "connection", doc.getElementById("connection-dialog"),
      doc.getElementById("connection-cancel"), (node) => node === connection));
    banner.hidden = true;
    // Reunião: o pedido de exclusão definitiva.
    await configure({meetings: [MEETING]});
    win = await openApp(`#/reuniao/${ID}`, {width, height});
    doc = appDocument();
    const advanced = await waitFor(() => doc.getElementById("opcoes-avancadas-reuniao"), "opções");
    advanced.open = true;
    const remove = await waitFor(() => doc.querySelector(".danger-footer .btn-tertiary-danger"),
      "excluir");
    await openWith(doc, remove);
    items.push(await probe(doc, "confirm", doc.getElementById("confirm-dialog"),
      doc.querySelector("[data-confirm-cancel]"), (node) => node === remove));
    // Histórico: o 401 da busca abre o pareamento.
    await configure({meetings: [MEETING]});
    win = await openApp("#/historico", {width, height});
    doc = appDocument();
    const search = await waitFor(() => doc.querySelector('#history-search button[type="submit"]'),
      "busca");
    await waitFor(async () => (await apiRequests()).some((item) => item.path === "/meetings"),
      "lista carregada");
    await sleep(150);
    await configure({meetings: [MEETING], failures: [{method: "GET", path: "/meetings",
      status: 401, code: "unauthorized", message: "Pareie o aparelho."}]});
    await openWith(doc, search);
    items.push(await probe(doc, "pair", doc.getElementById("pair-dialog"),
      doc.getElementById("pair-cancel"), (node) => node === search));
    // Ajustes: o aviso antes de ligar a IA (o botão pode ser redesenhado: vale o seletor).
    await configure({meetings: [MEETING]});
    win = await openApp("#/configuracoes", {width, height});
    doc = appDocument();
    const turnOn = await waitFor(() => doc.querySelector(AI_ON), "ligar a IA");
    await openWith(doc, turnOn);
    items.push(await probe(doc, "ai-consent", doc.getElementById("ai-consent-dialog"),
      doc.getElementById("ai-consent-cancel"), (node) => node.matches(AI_ON)));
    out[width] ??= [];
    out[width].push(items);
  }
}
return {safeArea, windows: out};
"""

DIALOG_NAMES = ["consent", "example", "connection", "confirm", "pair", "ai-consent"]
DIALOG_BACKDROP = "rgba(7, 8, 10, 0.48)"


def _assert_dialog(width: int, item: dict[str, Any]) -> None:
    where = f"{width}px {item['name']}"
    win = item["window"]
    frame = item["box"]
    assert item["modal"] and item["closed"], (where, item)
    assert item["focus"], (where, "foco não voltou ao botão que abriu", item["active"])
    assert (item["backdrop"], item["backdropFilter"]) == (DIALOG_BACKDROP, "none"), where
    assert item["body"] and item["overflowY"] == "auto", (where, item)
    assert not item["titleInBody"] and not item["actionsInBody"], (where, item)
    assert abs(float(item["maxHeight"].removesuffix("px")) - 0.9 * win["height"]) <= 1, where
    tall = item["tall"]
    assert tall is not None, where
    # Mais alto que a janela: o diálogo para em 90dvh e só o corpo rola.
    assert tall["dialog"]["height"] <= 0.9 * win["height"] + 1, (where, tall)
    assert tall["bodyScroll"] > 0 and tall["dialogScroll"] == 0, (where, tall)
    assert tall["after"] == tall["before"], (where, "título ou botões andaram", tall)
    title, actions = tall["after"]["title"], tall["after"]["actions"]
    assert title["y"] >= tall["dialog"]["y"] - 0.5 and title["y"] >= -0.5, (where, tall)
    assert actions["bottom"] <= tall["dialog"]["bottom"] + 0.5, (where, tall)
    assert actions["bottom"] <= win["height"] + 0.5, (where, tall)
    buttons = item["buttons"]
    if item["name"] == "example":
        assert [button["text"] for button in buttons] == ["Fechar exemplo"], where
        cancel, primary = buttons[0], None
    else:
        assert len(buttons) == 2, (where, buttons)
        cancel, primary = buttons
        # Ordem no DOM e no Tab: Cancelar (ou Fechar/Agora não) e depois o primário.
        assert not cancel["primary"] and primary["primary"], (where, buttons)
    assert abs(cancel["height"] - 48) <= 0.5, (where, cancel)
    if primary is not None:
        assert abs(primary["height"] - 56) <= 0.5, (where, primary)
    if width > 768:
        assert item["radius"] == ["32px"] * 4, (where, item["radius"])
        assert abs(frame["x"] + frame["width"] / 2 - win["width"] / 2) <= 1, (where, frame)
        assert abs(frame["y"] + frame["height"] / 2 - win["height"] / 2) <= 1, (where, frame)
        assert item["direction"] == "row", where
        if primary is not None:
            # Lado a lado: Cancelar à esquerda, centros na mesma linha.
            assert cancel["right"] <= primary["x"] + 0.5, (where, buttons)
            assert abs((cancel["y"] + cancel["height"] / 2)
                       - (primary["y"] + primary["height"] / 2)) <= 1, (where, buttons)
    else:
        assert item["radius"] == ["32px", "32px", "0px", "0px"], (where, item["radius"])
        assert abs(frame["bottom"] - win["height"]) <= 1, (where, "folha solta do pé", frame)
        assert abs(frame["x"]) <= 1 and abs(frame["width"] - win["width"]) <= 1, (where, frame)
        assert item["direction"] == "column-reverse", where
        row = item["rowBox"]
        for button in buttons:
            assert abs(button["width"] - row["width"]) <= 1, (where, button, row)
        if primary is not None:
            assert primary["bottom"] <= cancel["y"] + 0.5, (where, "primário acima", buttons)


def test_six_dialogs_fit_order_and_return_focus(browser: Path) -> None:
    """DC-12: 90dvh com só o corpo rolando, Cancelar → primário, folha no celular, foco volta."""
    script = (DIALOGS_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
              .replace("__KEY_STEP__", KEY_STEP))
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, script, timeout=180,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    assert keyboard.sent == ["Escape"] * 12
    assert result["safeArea"], "nenhuma regra de diálogo no celular usa safe-area-inset-bottom"
    assert sorted(result["windows"]) == ["1265", "320"]
    for width, rounds in result["windows"].items():
        assert len(rounds) == 2
        for escape, items in zip((False, True), rounds, strict=True):
            assert [item["name"] for item in items] == DIALOG_NAMES
            for item in items:
                assert item.get("escape", False) is escape, item["name"]
                _assert_dialog(int(width), item)


CONNECTION_GEOMETRY_JS = r"""
await configure({meetings: []});
await openApp("#/privacidade", {width: __WIDTH__, height: __HEIGHT__});
const doc = appDocument();
const opener = await waitFor(() => doc.getElementById("btn-privacy-connection"), "configurar");
opener.focus();
opener.click();
const dialog = doc.getElementById("connection-dialog");
const input = doc.getElementById("connection-url");
await waitFor(() => dialog.open && doc.activeElement === input, "foco inicial no endereço");
await Promise.allSettled(dialog.getAnimations().map((animation) => animation.finished));
await settle(doc);
const body = dialog.querySelector(".dialog-body");
const result = {field: box(input), body: box(body), frame: box(dialog)};
result.buttons = [...dialog.querySelectorAll("button")].map(button => {
  const r = box(button);
  return {...r, hit: doc.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === button};
});
body.scrollTop = body.scrollHeight;
await settle(doc);
const reset = doc.getElementById("connection-reset");
const rect = box(reset);
const x = rect.x + rect.width / 2;
const y = rect.y + rect.height / 2;
result.reset = rect;
result.scroll = body.scrollTop;
result.hit = doc.elementFromPoint(x, y) === reset;
if (result.hit) {
  let touch = false;
  reset.addEventListener("touchend", (event) => { touch = event.isTrusted; }, {once: true});
  const outer = frame.getBoundingClientRect();
  await step(`toque:reset:1:${outer.x + frame.clientLeft + x}:${outer.y + frame.clientTop + y}`);
  await waitFor(() => !dialog.open, "toque restaurou a origem e fechou o diálogo");
  result.touch = touch;
  result.back = doc.activeElement === opener;
  opener.click();
  await waitFor(() => dialog.open && doc.activeElement === input, "endereço");
  result.tabs = [];
  for (const [i, id] of ["connection-cancel", "connection-save", "connection-reset"].entries()) {
    await step(`tecla:Tab:${i}`);
    await waitFor(() => doc.activeElement.id === id, id);
    result.tabs.push(id);
  }
  const released = new Promise(resolve => doc.addEventListener("keyup", resolve, {once: true}));
  await step("tecla:Enter:4");
  await released;
  await settle(doc);
  await waitFor(() => !dialog.open, "origem restaurada pelo teclado");
  result.keyBack = doc.activeElement === opener;
}
return result;
"""


@pytest.mark.parametrize(("width", "height"), [
    (320, 240), (375, 240), (479, 240), (667, 240), (769, 240), (1265, 240),
    (195, 320), (195, 361), (320, 361), (195, 421), (195, 422), (640, 400),
])
def test_connection_controls_in_small_windows(browser: Path, width: int, height: int) -> None:
    script = (CONNECTION_GEOMETRY_JS.replace("__WIDTH__", str(width))
              .replace("__HEIGHT__", str(height)))
    port = _free_port()
    with browser_harness(browser) as harness:
        pointer = _RealInput(harness, port)
        pointer.start()
        try:
            result = run(harness, script, timeout=60,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            pointer.join(5)
    assert pointer.error is None, pointer.error
    frame, field, body = (result[key] for key in ("frame", "field", "body"))
    assert body["y"] <= field["y"] and field["bottom"] <= body["bottom"], result
    assert field["height"] == 56 and field["x"] >= 0 and field["right"] <= width, result
    for button in result["buttons"]:
        assert frame["y"] <= button["y"] < button["bottom"] <= frame["bottom"] <= height, result
        assert button["x"] >= 0 and button["right"] <= width and button["hit"], result
    assert result["scroll"] > 0 and result["hit"] and result["touch"] and result["back"], result
    assert result["keyBack"] and pointer.sent == ["toque", "Tab", "Tab", "Tab", "Enter"], result


DELETE_JS = r"""
const MEETING = __MEETING__;
const ID = MEETING.meeting.id;
let keyCount = 0;
async function press(doc, name) {
  const key = name === "Space" ? " " : name;
  keyCount += 1;
  const seen = {trusted: false};
  const arrived = new Promise((resolve, reject) => {
    const down = (event) => { if (event.key === key) seen.trusted = event.isTrusted; };
    const up = (event) => {
      if (event.key !== key) return;
      cleanup();
      resolve();
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new Error(`a tecla ${name} não chegou ao app`));
    }, 10000);
    function cleanup() {
      clearTimeout(timer);
      doc.removeEventListener("keydown", down, true);
      doc.removeEventListener("keyup", up, true);
    }
    doc.addEventListener("keydown", down, true);
    doc.addEventListener("keyup", up, true);
  });
  await step(`__KEY_STEP__${name}:${keyCount}`);
  await arrived;
  await sleep(120);
  await settle(doc);
  return seen.trusted;
}
function okState(doc) {
  const dialog = doc.getElementById("confirm-dialog");
  const ok = dialog.querySelector("[data-confirm-ok]");
  const cancel = dialog.querySelector("[data-confirm-cancel]");
  const use = ok.querySelector(".ui-icon use");
  return {open: dialog.open, danger: ok.classList.contains("btn-danger"),
    primary: ok.classList.contains("btn-primary"), icon: use ? use.getAttribute("href") : null,
    icons: ok.querySelectorAll(".ui-icon").length,
    label: ok.querySelector(".btn-label").textContent.trim(),
    background: styleOf(ok).backgroundColor, color: styleOf(ok).color,
    height: Math.round(box(ok).height), cancelFocused: doc.activeElement === cancel,
    title: dialog.querySelector("[data-confirm-title]").textContent.trim()};
}
const count = async (method, test) => (await apiRequests())
  .filter((item) => item.method === method && test(item.path)).length;
const out = {};
for (const width of [375, 1265]) {
  await configure({meetings: [MEETING], health: __HEALTH__});
  await openApp(`#/reuniao/${ID}`, {width, height: 812});
  const doc = appDocument();
  const dialog = doc.getElementById("confirm-dialog");
  const advanced = await waitFor(() => doc.getElementById("opcoes-avancadas-reuniao"), "opções");
  advanced.open = true;
  const remove = await waitFor(() => doc.querySelector(".danger-footer .btn-tertiary-danger"),
    "excluir");
  const regenerate = await waitFor(() => [...advanced.querySelectorAll("button")]
    .find((node) => node.textContent.trim() === "Gerar ata novamente"), "gerar ata novamente");
  await waitFor(async () => (await apiRequests()).some((item) => item.path === "/health"),
    "/health");
  const openDelete = async () => {
    remove.focus();
    remove.click();
    await waitFor(() => dialog.open, "pedido de exclusão");
    await settle(doc);
    return okState(doc);
  };
  const row = {};
  row.danger = await openDelete();
  row.enterTrusted = await press(doc, "Enter");
  row.afterEnter = {...okState(doc), back: doc.activeElement === remove,
    deletes: await count("DELETE", () => true)};
  row.dangerAgain = await openDelete();
  row.escapeTrusted = await press(doc, "Escape");
  row.afterEscape = {...okState(doc), back: doc.activeElement === remove,
    deletes: await count("DELETE", () => true)};
  // O mesmo diálogo para substituir a ata: primário, sem vermelho nem lixeira.
  await openDelete();
  dialog.querySelector("[data-confirm-cancel]").click();
  await waitFor(() => !dialog.open, "exclusão cancelada");
  row.afterCancel = {...okState(doc), back: doc.activeElement === remove,
    deletes: await count("DELETE", () => true)};
  regenerate.focus();
  regenerate.click();
  await waitFor(() => dialog.open, "substituir a ata");
  await settle(doc);
  row.replace = okState(doc);
  dialog.querySelector("[data-confirm-cancel]").click();
  await waitFor(() => !dialog.open, "substituir cancelado");
  await settle(doc);
  row.afterReplace = {back: doc.activeElement === regenerate,
    regenerates: await count("POST", (path) => path.includes("regenerate"))};
  // Confirmar de verdade: um DELETE só, e o botão volta ao primário.
  await openDelete();
  dialog.querySelector("[data-confirm-ok]").click();
  await waitFor(async () => (await count("DELETE", () => true)) > 0, "DELETE");
  await waitFor(() => !dialog.open, "diálogo fechado");
  await sleep(200);
  row.deleted = {...okState(doc),
    deletes: (await apiRequests()).filter((item) => item.method === "DELETE")
      .map((item) => item.path)};
  out[width] = row;
}
return out;
"""

DANGER_STATE = {"open": True, "danger": True, "primary": False, "icon": "#i-lixeira",
                "icons": 1, "label": "Excluir definitivamente", "background": RECORDING_RED,
                "color": "rgb(242, 245, 247)", "height": 56, "cancelFocused": True,
                "title": "Excluir definitivamente?"}
RESET_STATE = {"open": False, "danger": False, "primary": True, "icon": "#i-ok", "icons": 1,
               "label": "Confirmar"}


def test_delete_confirmation_is_red_safe_and_resets(browser: Path) -> None:
    """DC-19: só a exclusão é vermelha com a lixeira; Enter e Esc cancelam; tudo volta ao fechar."""
    health = {**default_health(), "minutes_provider": "claude", "external_llm_active": True}
    script = (DELETE_JS.replace("__MEETING__", json.dumps(visual_data.curta()))
              .replace("__HEALTH__", json.dumps(health))
              .replace("__KEY_STEP__", KEY_STEP))
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, script, timeout=180,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    assert keyboard.sent == ["Enter", "Escape"] * 2
    meeting_id = visual_data.curta()["meeting"]["id"]
    assert sorted(result) == ["1265", "375"]
    for width, row in result.items():
        where = f"{width}px"
        assert row["danger"] == DANGER_STATE, (where, row["danger"])
        assert row["dangerAgain"] == DANGER_STATE, (where, row["dangerAgain"])
        for key in ("afterEnter", "afterEscape", "afterCancel"):
            found = row[key]
            assert row["enterTrusted"] and row["escapeTrusted"], where
            # Foco inicial em Cancelar: a tecla cancela, nada sai para o servidor.
            assert {name: found[name] for name in RESET_STATE} == RESET_STATE, (where, key, found)
            assert found["back"] and found["deletes"] == 0, (where, key, found)
        replace = row["replace"]
        assert (replace["label"], replace["primary"], replace["danger"]) == (
            "Substituir ata", True, False), (where, replace)
        assert replace["icon"] != "#i-lixeira" and replace["background"] != RECORDING_RED, (
            where, replace)
        assert row["afterReplace"] == {"back": True, "regenerates": 0}, (where, row)
        deleted = row["deleted"]
        assert deleted["deletes"] == [f"/meetings/{meeting_id}"], (where, deleted)
        assert {name: deleted[name] for name in RESET_STATE} == RESET_STATE, (where, deleted)


PRINT_JS = r"""
const CASES = __CASES__;
// Papel de verdade: as regras de impressão valem e as só de tela saem.
function paper(doc) {
  walkRules(doc, (rule) => {
    if (rule.constructor.name !== "CSSMediaRule") return;
    const text = rule.media.mediaText;
    if (text.includes("print")) rule.media.mediaText = "all";
    else if (text.includes("screen")) rule.media.mediaText = "not all";
  });
}
const shown = (node) => node.checkVisibility({visibilityProperty: true, opacityProperty: true})
  && node.getClientRects().length > 0;
const out = [];
for (const [name, meeting] of CASES) {
  for (const transcript of [false, true]) {
    await configure({meetings: [meeting]});
    const win = await openApp(`#/reuniao/${meeting.meeting.id}`, {width: 800, height: 1000});
    const doc = appDocument();
    const check = await waitFor(() => doc.getElementById("include-transcript"),
      "caixa da transcrição");
    await waitFor(() => doc.getElementById("minutes-heading"), "ata");
    if (check.checked !== transcript) check.click();
    win.dispatchEvent(new win.Event("beforeprint"));
    await settle(doc);
    const holder = doc.querySelector(".main-content") || doc.body;
    const probes = [];
    for (const tag of ["p", "span", "div"]) {
      const node = doc.createElement(tag);
      node.className = "print-only";
      node.hidden = true;
      node.textContent = "sonda escondida";
      holder.append(node);
      probes.push(node);
    }
    paper(doc);
    await settle(doc);
    const bad = [];
    const leaks = [];
    for (const node of doc.body.querySelectorAll("*")) {
      if (node.closest("[hidden]") && shown(node)) leaks.push(describe(node));
      if (!shown(node)) continue;
      const s = styleOf(node);
      const problems = [];
      if (!["rgba(0, 0, 0, 0)", "rgb(255, 255, 255)"].includes(s.backgroundColor)) {
        problems.push(`fundo ${s.backgroundColor}`);
      }
      if (s.backgroundImage !== "none") problems.push(`imagem ${s.backgroundImage}`);
      for (const corner of ["borderTopLeftRadius", "borderTopRightRadius",
        "borderBottomRightRadius", "borderBottomLeftRadius"]) {
        if (s[corner] !== "0px") problems.push(`raio ${s[corner]}`);
      }
      if (s.boxShadow !== "none") problems.push(`sombra ${s.boxShadow}`);
      if (s.textShadow !== "none") problems.push(`sombra do texto ${s.textShadow}`);
      if (s.backdropFilter !== "none") problems.push(`desfoque ${s.backdropFilter}`);
      if (s.color !== "rgb(15, 17, 19)") problems.push(`texto ${s.color}`);
      if (node.tagName === "DIALOG") problems.push("diálogo no papel");
      if (problems.length) bad.push(`${describe(node)}: ${problems.join(", ")}`);
    }
    const transcriptText = [...doc.querySelectorAll("#apoio-transcricao .segment")].some(shown);
    out.push({name, transcript, bad: bad.slice(0, 20), leaks: leaks.slice(0, 20),
      probes: probes.map((node) => styleOf(node).display),
      page: [styleOf(doc.documentElement).backgroundColor, styleOf(doc.body).backgroundColor,
        styleOf(doc.body).color],
      title: shown(doc.getElementById("minutes-heading")), transcriptText});
  }
}
return out;
"""


def test_print_is_plain_white(browser: Path) -> None:
    """DC-09: papel branco, texto escuro, sem raio, sombra nem desfoque; nada escondido vaza."""
    cases = [["curta", visual_data.curta()], ["longa", visual_data.longa()]]
    script = PRINT_JS.replace("__CASES__", json.dumps(cases))
    with browser_harness(browser) as harness:
        result = run(harness, script, timeout=180, extra_flags=(REDUCE_MOTION,))
    assert [(item["name"], item["transcript"]) for item in result] == [
        ("curta", False), ("curta", True), ("longa", False), ("longa", True)]
    for item in result:
        where = f"{item['name']} transcrição={item['transcript']}"
        assert item["page"] == ["rgb(255, 255, 255)", "rgb(255, 255, 255)", INK_DARK], (
            where, item["page"])
        assert item["probes"] == ["none"] * 3, (where, item["probes"])
        assert item["leaks"] == [], (where, item["leaks"])
        assert item["bad"] == [], (where, item["bad"])
        assert item["title"], where
        assert item["transcriptText"] is item["transcript"], where


READY_MEETING_JS = r"""
async function ready(meeting, width, share) {
  await configure({meetings: [meeting]});
  const win = await openApp("#/gravar", {width, height: width === 1265 ? 800 : 812});
  Object.defineProperty(win.navigator, "share", {value: share ? async () => {} : undefined});
  win.location.hash = `#/reuniao/${meeting.meeting.id}`;
  const doc = appDocument();
  const bar = await waitFor(() => doc.querySelector(".delivery-actions-bar"), "barra da ata");
  await doc.fonts.ready;
  return {doc, win, bar};
}
"""


def test_ready_meeting_starts_with_the_summary(browser: Path) -> None:
    cases = [["curta", visual_data.curta()], ["longa", visual_data.longa()]]
    script = READY_MEETING_JS + r"""
const out = [];
for (const [name, meeting] of __CASES__) {
  for (const width of [375, 1265]) {
    for (const share of [false, true]) {
      const {doc, win, bar} = await ready(meeting, width, share);
      win.scrollTo(0, 0);
      await settle(doc);
      const heading = [...doc.querySelectorAll(".minutes h3")]
        .find((node) => node.textContent === "Resumo executivo");
      const bounds = (selector) => [...bar.querySelectorAll(selector)]
        .filter((node) => node.checkVisibility()).map(box);
      const primary = bar.querySelector('[data-export-action="' + (width === 375 && share
        ? "share" : "copy") + '"]');
      const badge = box(doc.querySelector(".meeting-ready-badge"));
      const date = box(doc.querySelector(".meeting-meta-compact time"));
      const suffix = bar.querySelector(".delivery-copy .btn-label-suffix");
      out.push({name, width, share, summary: box(heading).y, bar: box(bar),
        primary: box(primary), dark: styleOf(primary).backgroundColor, badge, date,
        fullCopyLabel: suffix ? styleOf(suffix).clipPath === "none" : false,
        copy: bounds('[data-export-action="copy"]'),
        shareButton: bounds('[data-export-action="share"]'),
        edit: bounds("button:not([data-export-action])"), more: bounds("summary")});
    }
  }
}
return out;
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASES__", json.dumps(cases)), timeout=120,
                     extra_flags=(REDUCE_MOTION,))
    assert len(result) == 8
    for row in result:
        assert row["dark"] == INK_DARK, row
        assert len(row["more"]) == len(row["edit"]) == len(row["copy"]) == 1, row
        badge, date = row["badge"], row["date"]
        if row["width"] == 1265:
            assert badge["y"] < date["bottom"] and date["y"] < badge["bottom"], row
        assert row["fullCopyLabel"] is (row["width"] == 1265 or not row["share"]), row
        if row["width"] == 375:
            assert 0 < row["summary"] <= {"curta": 500, "longa": 560}[row["name"]], row
            assert row["primary"]["height"] == pytest.approx(56, abs=0.5), row
            assert row["primary"]["width"] == pytest.approx(row["bar"]["width"], abs=0.5), row
            secondary = row["edit"] + row["more"]
            if row["share"]:
                secondary += row["copy"]
            else:
                assert not row["shareButton"], row
            for button in secondary:
                assert button["height"] == pytest.approx(48, abs=0.5), row
                assert button["y"] == pytest.approx(secondary[0]["y"], abs=0.5), row
                assert row["primary"]["bottom"] <= button["y"], row
        else:
            for button in row["more"] + row["edit"] + row["shareButton"]:
                center = button["y"] + button["height"] / 2
                copy = row["primary"]
                assert center == pytest.approx(copy["y"] + copy["height"] / 2, abs=0.5), row


def test_more_menu_and_transcript_tag(browser: Path) -> None:
    script = READY_MEETING_JS + r"""
const {doc, bar} = await ready(__CASE__, 375, true);
const summary = bar.querySelector("details[id] > summary");
if (!summary) return null;
const details = summary.parentElement;
const check = doc.getElementById("include-transcript");
const tag = () => [...bar.querySelectorAll("span")].some((node) =>
  node.textContent === "Com transcrição" && node.checkVisibility());
const states = [tag()];
summary.focus();
await step("__KEY_STEP__Enter");
await waitFor(() => details.open, "Mais aberto com Enter");
const active = doc.activeElement === summary;
const items = [...details.querySelectorAll("button, label")]
  .map((node) => node.textContent.trim());
check.click();
states.push(tag());
const tagBounds = box(bar.querySelector("#delivery-transcript-tag"));
const primary = box(bar.querySelector('[data-export-action="share"]'));
check.click();
states.push(tag());
await step("__KEY_STEP__Space");
await waitFor(() => !details.open, "Mais fechado com Espaço");
return {states, active, items, text: summary.textContent.trim(),
  beside: tagBounds.x >= primary.right && tagBounds.y < primary.bottom
    && primary.y < tagBounds.bottom};
"""
    port = _free_port()
    script = (script.replace("__CASE__", json.dumps(visual_data.curta()))
              .replace("__KEY_STEP__", KEY_STEP))
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, script,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    assert result == {
        "states": [False, True, False], "active": True,
        "items": ["Baixar arquivo de texto", "Imprimir / PDF",
                  "Incluir a transcrição completa no envio, no arquivo e na impressão"],
        "text": "Mais", "beside": True,
    }
    assert keyboard.sent == ["Enter", "Space"]


def test_actions_show_three_lines_and_times(browser: Path) -> None:
    script = READY_MEETING_JS + r"""
const {doc} = await ready(__CASE__, 375, true);
const section = [...doc.querySelectorAll(".minutes section")].at(-1);
return [...section.querySelectorAll("li")].map((item) => {
  const button = item.querySelector("button[data-play-from]");
  const preceding = button && button.parentElement.firstChild;
  const range = doc.createRange();
  if (preceding?.nodeType === 3) range.selectNodeContents(preceding);
  const word = range.getBoundingClientRect();
  const target = box(button);
  const lines = [...(item.querySelector(".minutes-action") || item).children]
    .filter((node) => node.checkVisibility()).map((node) => node.textContent.trim());
  return {lines, target, name: button.getAttribute("aria-label"),
    tied: range.getClientRects().length === 1 && word.width > 0 && word.y < target.bottom
      && word.bottom > target.y && word.right <= target.x + 1};
});
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASE__", json.dumps(visual_data.curta())),
                     extra_flags=(REDUCE_MOTION,))
    assert len(result) == 2
    for row in result:
        assert len(row["lines"]) == 3, row
        assert row["lines"][1].startswith("Responsável: "), row
        assert row["lines"][2].startswith("Prazo: "), row
        assert row["lines"][2].endswith(row["name"].replace("Ouvir a partir de ", "▶ ")), row
        assert min(row["target"]["width"], row["target"]["height"]) >= 44 and row["tied"], row


def test_copy_export_and_print_text_do_not_change(browser: Path) -> None:
    script = READY_MEETING_JS + r"""
const meeting = __CASE__;
const {doc, win, bar} = await ready(meeting, 1265, false);
let copied;
let file;
let printed = 0;
Object.defineProperty(win.navigator, "clipboard", {
  value: {writeText: async (text) => { copied = text; }},
});
win.URL.createObjectURL = (blob) => { file = blob; return "blob:ata-de-teste"; };
win.HTMLAnchorElement.prototype.click = () => {};
win.print = () => { printed += 1; };
const more = bar.querySelector("details[id]");
const check = doc.getElementById("include-transcript");
const cases = [];
for (const include of [false, true]) {
  if (more) more.open = true;
  if (check.checked !== include) check.click();
  copied = file = undefined;
  bar.querySelector('[data-export-action="copy"]').click();
  await waitFor(() => copied !== undefined, "área de transferência");
  bar.querySelector('[data-export-action="download"]').click();
  await waitFor(() => file, "arquivo de texto");
  const query = `?format=markdown&include_transcript=${include}`;
  const response = await win.fetch(`/api/v1/meetings/${meeting.meeting.id}/export${query}`);
  if (!response.ok) throw new Error(`Exportação de referência: HTTP ${response.status}`);
  const markdown = await response.clone().text();
  const bytes = (data) => [...new Uint8Array(data)];
  bar.querySelector('[data-export-action="print"]').click();
  cases.push({copy: bytes(new TextEncoder().encode(copied).buffer),
    download: bytes(await file.arrayBuffer()), expected: bytes(await response.arrayBuffer()),
    printed,
    expectedCopy: bytes(new TextEncoder().encode(markdown.replace(/^\s{0,3}#+\s+/gm, "")
      .replace(/^\s*-\s+/gm, "• ").trim()).buffer),
    transcript: !doc.getElementById("apoio-transcricao").classList.contains("print-exclude")});
}
walkRules(doc, (rule) => {
  if (rule.constructor.name !== "CSSMediaRule") return;
  if (rule.media.mediaText.includes("print")) rule.media.mediaText = "all";
  else if (rule.media.mediaText.includes("screen")) rule.media.mediaText = "not all";
});
await settle(doc);
const actions = [...doc.querySelectorAll(".minutes section")].at(-1);
return {cases, menuHidden: more?.checkVisibility() === false,
  sentences: [...actions.querySelectorAll("li")].map((item) => item.innerText)};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASE__", json.dumps(visual_data.curta())),
                     extra_flags=(REDUCE_MOTION,))
    assert len(result["cases"]) == 2
    for index, case in enumerate(result["cases"]):
        assert case["copy"] == case["expectedCopy"]
        assert case["download"] == case["expected"]
        assert case["printed"] == index + 1
        assert case["transcript"] is bool(index)
    assert result["cases"][0]["expected"] != result["cases"][1]["expected"]
    assert result["sentences"] == [
        "Montar a escala do segundo caixa. — Responsável: Ana"
        " — Prazo/contexto: sexta-feira (em 00:00)",
        "Preparar o aviso sobre o prazo das encomendas. — Responsável: Bruno"
        " — Prazo/contexto: amanhã (em 00:30)",
    ]
    assert result["menuHidden"]


def test_desktop_bar_stays_single_line_and_more_inside_viewport(browser: Path) -> None:
    cases = [["curta", visual_data.curta()], ["longa", visual_data.longa()]]
    script = READY_MEETING_JS + r"""
const out = [];
for (const [name, meeting] of __CASES__) {
  for (const width of [769, 800, 900, 1024, 1265]) {
    for (const share of [false, true]) {
      const {doc, win, bar} = await ready(meeting, width, share);
      const check = doc.getElementById("include-transcript");
      const more = bar.querySelector("details[id]");
      more.open = true;
      if (!check.checked) check.click();
      await settle(doc);
      const tag = bar.querySelector("#delivery-transcript-tag");
      const popover = bar.querySelector(".delivery-more-options");
      const copy = box(bar.querySelector('[data-export-action="copy"]'));
      const shareBtn = box(bar.querySelector('[data-export-action="share"]'));
      const edit = box(bar.querySelector("button:not([data-export-action])"));
      const summary = box(more.querySelector("summary"));
      const tagBox = box(tag);
      const popBox = box(popover);
      out.push({
        name, width, share,
        tagVisible: tag.checkVisibility(),
        scrollOverflow: doc.documentElement.scrollWidth > win.innerWidth + 1,
        items: {copy, share: shareBtn, edit, summary, tag: tagBox},
        popover: popBox,
        viewport: win.innerWidth,
        primaryCenter: copy.y + copy.height / 2,
      });
    }
  }
}
return out;
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASES__", json.dumps(cases)), timeout=120,
                     extra_flags=(REDUCE_MOTION,))
    assert len(result) == 20
    for row in result:
        assert row["tagVisible"], row
        assert not row["scrollOverflow"], row
        for label, item in row["items"].items():
            center = item["y"] + item["height"] / 2
            assert center == pytest.approx(row["primaryCenter"], abs=1.0), (label, row)
        pop = row["popover"]
        assert pop["x"] >= -0.5, row
        assert pop["right"] <= row["viewport"] + 0.5, row


def test_action_due_trailing_space_keeps_time_buttons(browser: Path) -> None:
    meeting = visual_data.curta()
    meeting["minutes"]["action_items"][0]["due_context"] = "sexta-feira   "
    script = READY_MEETING_JS + r"""
const {doc} = await ready(__CASE__, 375, true);
const section = [...doc.querySelectorAll(".minutes section")].at(-1);
const first = section.querySelector("li");
const buttons = [...first.querySelectorAll(".minutes-action button[data-play-from]")].map(
  (node) => ({
    text: node.textContent.trim(),
    aria: node.getAttribute("aria-label"),
    box: box(node),
  })
);
walkRules(doc, (rule) => {
  if (rule.constructor.name !== "CSSMediaRule") return;
  if (rule.media.mediaText.includes("print")) rule.media.mediaText = "all";
  else if (rule.media.mediaText.includes("screen")) rule.media.mediaText = "not all";
});
await settle(doc);
const printText = first.innerText;
return {buttons, printText};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASE__", json.dumps(meeting)),
                     extra_flags=(REDUCE_MOTION,))
    assert len(result["buttons"]) == 1, result
    assert result["buttons"][0]["text"] == "▶ 00:00", result
    assert result["buttons"][0]["aria"] == "Ouvir a partir de 00:00", result
    assert min(result["buttons"][0]["box"]["width"], result["buttons"][0]["box"]["height"]) >= 44
    assert result["printText"] == (
        "Montar a escala do segundo caixa. — Responsável: Ana"
        " — Prazo/contexto: sexta-feira (em 00:00)"
    ), result


def test_editor_bar_is_short_and_rises_with_the_keyboard(browser: Path) -> None:
    meeting = visual_data.longa()
    script = READY_MEETING_JS + r"""
const out = [];
const viewports = [
  [320, 640, 220],
  [375, 812, 260],
  [768, 800, 220],
  [769, 800, 0],
  [1265, 800, 0],
  [640, 400, 0],
  [195, 422, 0],
];
for (const [width, height, inset] of viewports) {
  await configure({meetings: [__CASE__]});
  const win = await openApp("#/gravar", {width, height});
  win.location.hash = `#/reuniao/${__CASE__.meeting.id}`;
  const doc = appDocument();
  const editButton = await waitFor(
    () => [...doc.querySelectorAll(".delivery-actions-bar button")]
      .find((node) => node.textContent.trim().startsWith("Editar")),
    "botão Editar ata"
  );
  await doc.fonts.ready;
  editButton.click();
  const bar = await waitFor(() => doc.getElementById("editor-sticky-bar"), "barra do editor");
  const cancel = doc.getElementById("btn-cancel-edit");
  const save = doc.getElementById("btn-save-minutes");
  const form = doc.querySelector(".minutes-editor");
  const fields = [...form.querySelectorAll("input, textarea, select")];
  const lastField = fields.at(-1);
  // Aplica no formulário para o ouvinte de viewport em <html> não limpar na simulação de foco.
  form.style.setProperty("--keyboard-inset", `${inset}px`);
  await settle(doc);
  lastField.scrollIntoView({block: "end"});
  lastField.focus();
  await settle(doc);
  const barBox = box(bar);
  const cancelBox = box(cancel);
  const saveBox = box(save);
  const fieldBox = box(lastField);
  const scrollMargin = parseFloat(styleOf(lastField).scrollMarginBottom) || 0;
  const bottom = parseFloat(styleOf(bar).bottom) || 0;
  out.push({
    width, height, inset,
    cancelText: cancel.textContent.trim(),
    saveText: save.textContent.trim(),
    bar: barBox,
    cancel: cancelBox,
    save: saveBox,
    cancelOverflow: cancel.scrollWidth > cancel.clientWidth + 1,
    saveOverflow: save.scrollWidth > save.clientWidth + 1,
    field: fieldBox,
    bottom,
    scrollMargin,
    overflow: doc.documentElement.scrollWidth > win.innerWidth + 1,
    hasIds: Boolean(
      doc.getElementById("editor-sticky-bar") && doc.getElementById("btn-save-minutes")
    ),
  });
}
return out;
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASE__", json.dumps(meeting)), timeout=120,
                     extra_flags=(REDUCE_MOTION,))
    assert len(result) == 7
    for row in result:
        assert row["hasIds"], row
        assert row["cancelText"] == "Cancelar", row
        assert row["saveText"] == "Salvar ata", row
        assert not row["overflow"], row
        assert not row["cancelOverflow"], row
        assert not row["saveOverflow"], row
        assert row["cancel"]["height"] >= 48, row
        assert row["save"]["height"] >= 48, row
        assert row["bottom"] == pytest.approx(row["inset"], abs=0.5), row
        if row["width"] >= 320:
            assert row["bar"]["height"] <= 80.5, row
            assert row["cancel"]["y"] == pytest.approx(row["save"]["y"], abs=1.0), row
            assert row["cancel"]["right"] <= row["save"]["x"] + 1.0, row
        assert row["scrollMargin"] >= row["bar"]["height"] + row["inset"] - 1.0, row
        assert row["field"]["bottom"] <= row["bar"]["y"] + 1.0, row


HISTORY_JS = r"""
async function openHistory(meetings, width = 375, height = 812) {
  await configure({meetings});
  const win = await openApp("#/historico", {width, height});
  const doc = appDocument();
  await waitFor(() => doc.querySelector(".history-item"), "lista do histórico");
  await doc.fonts.ready;
  await settle(doc);
  return {doc, win};
}

async function deleteHistoryRow(doc, item) {
  item.querySelector(".btn-tertiary-danger").click();
  const dialog = await waitFor(() => doc.querySelector("#confirm-dialog[open]"), "diálogo");
  dialog.querySelector("[data-confirm-ok]").click();
  await waitFor(() => !item.isConnected, "item excluído");
}
"""


def test_history_is_one_card_grouped_by_month(browser: Path) -> None:
    meetings = visual_data.historico_23()
    script = HISTORY_JS + r"""
const {doc} = await openHistory(__CASES__, 375, 812);
const list = doc.getElementById("history-list");
const monthsBefore = [...list.querySelectorAll("li.history-month")]
  .map((node) => node.textContent.trim());
const rowsBefore = [...list.querySelectorAll("li.history-item")];
const minRowHeight = Math.min(...rowsBefore.map((node) => box(node).height));
const firstTitle = rowsBefore[0].querySelector(".history-link strong");
const noUnderline = styleOf(firstTitle).textDecorationLine === "none";
const hasArrow = Boolean(rowsBefore[0].querySelector(".history-arrow"));
const hasUnseen = rowsBefore.some((node) => node.textContent.includes("nova"));
const moreBtn = doc.getElementById("history-more");
const moreVisible = !moreBtn.hidden;
moreBtn.click();
await waitFor(() => list.querySelectorAll("li.history-item").length === 23, "23 reuniões");
const monthsAfter = [...list.querySelectorAll("li.history-month")]
  .map((node) => node.textContent.trim());
const uniqueMonths = new Set(monthsAfter).size === monthsAfter.length;
const lastMonthKey = list.querySelectorAll("li.history-month")[monthsAfter.length - 1]
  ?.dataset.monthKey;
const lastMonthItems = [...list.querySelectorAll("li.history-item")]
  .filter((node) => node.dataset.monthKey === lastMonthKey);
for (const item of lastMonthItems) {
  await deleteHistoryRow(doc, item);
}
const monthsAfterDelete = [...list.querySelectorAll("li.history-month")]
  .map((node) => node.dataset.monthKey);
return {
  listBorder: styleOf(list).borderTopWidth,
  monthsBefore, monthsAfter, uniqueMonths,
  minRowHeight, noUnderline, hasArrow, hasUnseen, moreVisible,
  lastMonthRemoved: Boolean(lastMonthKey && !monthsAfterDelete.includes(lastMonthKey)),
};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASES__", json.dumps(meetings)), timeout=120,
                     extra_flags=(REDUCE_MOTION,))
    assert len(result["monthsBefore"]) >= 1, result
    assert result["uniqueMonths"], result
    assert result["minRowHeight"] >= 72, result
    assert result["monthsAfter"] == [
        "Novembro de 2026", "Outubro de 2026", "Setembro de 2026",
    ], result
    assert result["noUnderline"], result
    assert result["hasArrow"], result
    assert result["hasUnseen"], result
    assert result["moreVisible"], result
    assert result["listBorder"] != "0px", result
    assert result["lastMonthRemoved"], result


def test_delete_is_separate_from_the_link(browser: Path) -> None:
    meetings = visual_data.historico_23()
    script = HISTORY_JS + r"""
const {doc, win} = await openHistory(__CASES__, 375, 812);
const row = doc.querySelector("li.history-item");
const link = row.querySelector("a.history-link");
const del = row.querySelector("button.btn-tertiary-danger");
const linkBox = box(link);
const delBox = box(del);
const siblings = link.parentElement === del.parentElement
  && !link.contains(del) && !del.contains(link);
const gap = delBox.x - linkBox.right;
const aria = del.getAttribute("aria-label") || "";
link.click();
await waitFor(() => win.location.hash.startsWith("#/reuniao/"), "navegou para reunião");
const dialogOpened = Boolean(doc.querySelector("#confirm-dialog[open]"));
return {siblings, gap, delW: delBox.width, delH: delBox.height, aria, dialogOpened};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASES__", json.dumps(meetings)),
                     extra_flags=(REDUCE_MOTION,))
    assert result["siblings"], result
    assert result["delW"] >= 44 and result["delH"] >= 44, result
    assert result["gap"] >= 12, result
    assert result["aria"].startswith("Excluir definitivamente: "), result
    assert not result["dialogOpened"], result


def test_search_field_is_compact_and_clearable(browser: Path) -> None:
    meetings = visual_data.historico_23()
    script = HISTORY_JS + r"""
const {doc} = await openHistory(__CASES__, 375, 812);
const capsule = doc.querySelector(".history-search-capsule");
const firstRow = doc.querySelector("li.history-item");
const firstRowY = box(firstRow).y;
const submit = doc.querySelector("#history-search button[type='submit']");
const clearBtn = doc.getElementById("history-clear");
const status = doc.getElementById("history-status");
const input = doc.getElementById("history-q");
const capsuleHeight = capsule ? box(capsule).height : 0;
const hasIcon = Boolean(capsule?.querySelector(".history-search-icon"));
const submitHeight = box(submit).height;
const statusFont = parseFloat(styleOf(status).fontSize);
const statusGap = capsule ? box(status).y - box(capsule).bottom : 0;
input.value = "Revisão";
input.dispatchEvent(new Event("input", {bubbles: true}));
await settle(doc);
const clearColor = styleOf(clearBtn).color;
const clearVisible = !clearBtn.hidden;
submit.click();
await waitFor(() => status.textContent === "5 reuniões.", "busca concluída");
const filteredCount = doc.querySelectorAll("li.history-item").length;
clearBtn.click();
await waitFor(() => status.textContent.includes("23 reuniões"), "lista restaurada");
const focusedAfterClear = doc.activeElement === input;
const viewports = [];
for (const [w, h] of [[195,422],[320,640],[375,812],[640,400],[768,800],[769,800],[1265,800]]) {
  const {doc: d, win: wn} = await openHistory(__CASES__, w, h);
  const list = d.getElementById("history-list");
  const rows = () => [...list.querySelectorAll(".history-item")];
  const months = () => [...list.querySelectorAll(".history-month")];
  const overflow = () => d.documentElement.scrollWidth > d.documentElement.clientWidth;
  const truncation = () => [...d.querySelectorAll("#view-historico button")]
    .some((button) => !button.hidden && button.offsetWidth > 0
      && button.scrollWidth > button.clientWidth);
  const more = d.getElementById("history-more");
  const firstY = box(rows()[0]).y;
  const tab = d.querySelector(".tab-bar");
  const flowingNav = styleOf(tab).position === "static";
  const navBackdrop = styleOf(tab).backdropFilter;
  const navTargets = [...tab.querySelectorAll("a")].every((link) => {
    const rect = box(link);
    return rect.width >= 44 && rect.height >= 44 && link.scrollWidth <= link.clientWidth;
  });
  const focusFits = async (node) => {
    node.focus();
    await settle(d);
    const focus = box(node);
    const tab = d.querySelector(".tab-bar");
    const nav = box(tab);
    return d.activeElement === node && focus.y >= 6 && focus.bottom <= h - 6
      && (styleOf(tab).position !== "fixed"
        || focus.bottom + 6 <= nav.y || focus.y - 6 >= nav.bottom);
  };
  const bad = [overflow(), truncation()];
  bad.push(!await focusFits(rows()[0].querySelector(".history-link")), !await focusFits(more));
  more.click();
  await waitFor(() => rows().length === 23, "carregou 23");
  const deleteGap = Math.min(...rows().map((row) => {
    const link = box(row.querySelector(".history-link"));
    const del = box(row.querySelector(".btn-tertiary-danger"));
    return Math.max(del.x - link.right, del.y - link.bottom);
  }));
  bad.push(overflow(), truncation());
  const query = d.getElementById("history-q");
  query.value = "Revisão";
  query.dispatchEvent(new wn.Event("input", {bubbles: true}));
  const clearVisible = !d.getElementById("history-clear").hidden;
  const textMeasure = d.createElement("canvas").getContext("2d");
  const queryStyle = styleOf(query);
  textMeasure.font = queryStyle.fontSize + " " + queryStyle.fontFamily;
  const textRoom = query.clientWidth - parseFloat(queryStyle.paddingLeft)
    - parseFloat(queryStyle.paddingRight) - textMeasure.measureText(query.value).width;
  const dateRoom = query.clientWidth - parseFloat(queryStyle.paddingLeft)
    - parseFloat(queryStyle.paddingRight) - textMeasure.measureText("15/12/2026").width;
  bad.push(overflow(), truncation());
  d.querySelector("#history-search button[type='submit']").click();
  const count = d.getElementById("history-status");
  await waitFor(() => count.textContent === "5 reuniões.", "filtrou cinco");
  bad.push(overflow(), truncation());
  d.getElementById("history-clear").click();
  await waitFor(() => count.textContent === "23 reuniões.", "limpou busca");
  const focusVisible = d.activeElement === query && await focusFits(query);
  query.value = "zzznada";
  d.getElementById("history-search").requestSubmit();
  const emptyClear = d.getElementById("history-empty-clear");
  await waitFor(() => emptyClear.offsetHeight, "sem resultado");
  bad.push(!await focusFits(emptyClear), overflow(), truncation());
  emptyClear.click();
  await waitFor(() => count.textContent === "23 reuniões.", "restaurou a lista");
  more.click();
  await waitFor(() => rows().length === 23, "carregou página seguinte");
  const monthCount = months().length;
  bad.push(!await focusFits(rows().at(-1).querySelector(".btn-tertiary-danger")));
  await deleteHistoryRow(d, rows()[0]);
  const afterOne = months().length;
  const lastMonth = months().at(-1).dataset.monthKey;
  for (const row of rows().filter((row) => row.dataset.monthKey === lastMonth)) {
    await deleteHistoryRow(d, row);
    bad.push(overflow(), truncation());
  }
  viewports.push({
    w, h, firstY, flowingNav, navBackdrop, navTargets, clearVisible, textRoom, dateRoom,
    fits: !bad.some(Boolean), deleteGap, focusVisible, afterOne, monthCount,
    afterLast: months().length,
  });
}
const dateBreakpoints = [];
for (const [w, h] of [[195,422],[240,422],[259,422],[260,422]]) {
  const {doc: d, win: wn} = await openHistory(__CASES__, w, h);
  const query = d.getElementById("history-q");
  const clearBtn = d.getElementById("history-clear");
  const submitBtn = d.querySelector("#history-search button[type='submit']");
  query.value = "15/12/2026";
  query.dispatchEvent(new wn.Event("input", {bubbles: true}));
  await settle(d);
  const ctx = d.createElement("canvas").getContext("2d");
  const qs = styleOf(query);
  ctx.font = qs.fontSize + " " + qs.fontFamily;
  const dateRoom = query.clientWidth - parseFloat(qs.paddingLeft)
    - parseFloat(qs.paddingRight) - ctx.measureText("15/12/2026").width;
  const clearBox = box(clearBtn);
  const submitBox = box(submitBtn);
  dateBreakpoints.push({
    w, h,
    firstY: box(d.querySelector("li.history-item")).y,
    dateRoom,
    clearActive: !clearBtn.hidden && !clearBtn.disabled,
    submitActive: !submitBtn.hidden && !submitBtn.disabled,
    clearTarget: clearBox.width >= 44 && clearBox.height >= 44,
    submitTarget: submitBox.width >= 44 && submitBox.height >= 44,
    overflow: d.documentElement.scrollWidth > d.documentElement.clientWidth,
    truncation: [...d.querySelectorAll("#history-search button")]
      .some((b) => !b.hidden && b.scrollWidth > b.clientWidth),
  });
}
return {
  capsuleHeight, submitHeight, firstRowY, statusFont, statusGap, hasIcon,
  clearColor, clearVisible, filteredCount, focusedAfterClear,
  viewports, dateBreakpoints,
};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__CASES__", json.dumps(meetings)), timeout=120,
                     extra_flags=(REDUCE_MOTION,))
    assert result["capsuleHeight"] == pytest.approx(56, abs=0.5), result
    assert result["submitHeight"] == pytest.approx(44, abs=0.5), result
    assert result["firstRowY"] <= 300, result
    assert result["statusFont"] == pytest.approx(16, abs=0.5), result
    assert result["statusGap"] == pytest.approx(16, abs=0.5), result
    assert result["hasIcon"], result
    assert result["clearVisible"], result
    assert result["clearColor"] == "rgb(67, 73, 79)", result
    assert result["filteredCount"] == 5, result
    assert result["focusedAfterClear"], result
    layout_failures = [
        (vp["w"], vp["h"], vp["firstY"], vp["textRoom"], vp["dateRoom"])
        for vp in result["viewports"]
        if vp["firstY"] > 300 or vp["textRoom"] < 0 or vp["dateRoom"] < 0
    ]
    assert not layout_failures, layout_failures
    date_failures = [
        row for row in result["dateBreakpoints"]
        if row["dateRoom"] < 0 or row["firstY"] > 300
        or not row["clearActive"] or not row["submitActive"]
        or not row["clearTarget"] or not row["submitTarget"]
        or row["overflow"] or row["truncation"]
    ]
    assert not date_failures, date_failures
    for vp in result["viewports"]:
        assert vp["clearVisible"] and vp["textRoom"] >= 0 and vp["dateRoom"] >= 0, vp
        if vp["w"] < 320 or vp["h"] < 480:
            assert vp["flowingNav"] and vp["navBackdrop"] == "none" and vp["navTargets"], vp
        assert vp["fits"], vp
        assert vp["deleteGap"] >= 12, vp
        assert vp["focusVisible"], vp
        assert vp["afterOne"] == vp["monthCount"], vp
        assert vp["afterLast"] == vp["monthCount"] - 1, vp


def test_empty_search_can_be_cleared(browser: Path) -> None:
    meetings = visual_data.historico_23()
    script = HISTORY_JS + r"""
const {doc} = await openHistory(__CASES__, 375, 812);
const input = doc.getElementById("history-q");
const status = doc.getElementById("history-status");
const emptyBox = doc.getElementById("history-empty");
const emptyClear = doc.getElementById("history-empty-clear");
input.value = "zzznada";
input.dispatchEvent(new Event("input", {bubbles: true}));
input.focus();
await step("__KEY_STEP__Enter:1");
await waitFor(() => status.textContent.includes("Nenhuma reunião encontrada"), "vazio");
const emptyText = emptyBox ? emptyBox.textContent.trim() : "";
const emptyVisible = Boolean(emptyBox && !emptyBox.hidden);
emptyClear.click();
await waitFor(() => status.textContent.includes("23 reuniões"), "restaurou 23");
return {
  emptyText, emptyVisible,
  restoredRows: doc.querySelectorAll("li.history-item").length,
  moreVisible: !doc.getElementById("history-more").hidden,
  focused: doc.activeElement === input,
};
"""
    script = script.replace("__CASES__", json.dumps(meetings)).replace("__KEY_STEP__", KEY_STEP)
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, script,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None, keyboard.error
    assert keyboard.sent == ["Enter"]
    assert result["emptyVisible"], result
    assert "Tente outra palavra ou uma data, como 15/12/2026." in result["emptyText"], result
    assert "Limpar busca" in result["emptyText"], result
    assert result["restoredRows"] == 20, result
    assert result["moreVisible"], result
    assert result["focused"], result


PROCESSING_JS = r"""
async function openMeetingCase(detail, width = 375, height = 812) {
  await configure({meetings: [detail]});
  const win = await openApp(`#/reuniao/${detail.meeting.id}`, {width, height});
  const doc = appDocument();
  await waitFor(() => doc.getElementById("processamento"), "card de processamento");
  await doc.fonts.ready;
  await settle(doc);
  return {doc, win, card: doc.getElementById("processamento")};
}
"""


def test_processing_shows_percentage_and_announces_stage_only(browser: Path) -> None:
    detail = visual_data.processando()
    script = PROCESSING_JS + r"""
const rows = [];
for (const [w, h] of [[195,422],[320,640],[375,812],[640,400],[768,800],[769,800],[1265,800]]) {
  const {doc, card} = await openMeetingCase(__DETAIL__, w, h);
  const pctNode = card.querySelector(".processing-pct");
  const stageNode = card.querySelector("[data-stage]");
  const bar = card.querySelector("progress");
  const backLink = [...card.querySelectorAll("a")]
    .find((node) => node.textContent.trim() === "Voltar ao histórico");
  const liveNodes = [...card.querySelectorAll("[role='status'], [aria-live]")];
  const liveText = liveNodes.map((node) => node.textContent.trim()).join(" ");
  const pctBox = pctNode ? box(pctNode) : null;
  const stageBox = stageNode ? box(stageNode) : null;
  const barBox = bar ? box(bar) : null;
  const barStyle = bar ? styleOf(bar) : null;
  const overflow = doc.documentElement.scrollWidth > doc.documentElement.clientWidth;
  rows.push({
    w, h, overflow,
    pctText: pctNode ? pctNode.textContent.trim() : "",
    pctFont: pctNode ? parseFloat(styleOf(pctNode).fontSize) : 0,
    stageText: stageNode ? stageNode.textContent.trim() : "",
    sameRow: Boolean(pctBox && stageBox && w >= 320
      && pctBox.right <= stageBox.x + 2
      && Math.abs((pctBox.y + pctBox.height / 2) - (stageBox.y + stageBox.height / 2)) < 24),
    barHeight: barBox ? barBox.height : 0,
    barRadius: barStyle ? parseFloat(barStyle.borderRadius) : 0,
    hasBack: Boolean(backLink && backLink.getAttribute("href") === "#/historico"),
    liveHasPct: liveText.includes("%"),
    liveText,
  });
}
const {doc, card} = await openMeetingCase(__DETAIL__, 375, 812);
const views = await import("/js/views.js");
const stageEl = card.querySelector("[data-stage]");
const pctEl = card.querySelector(".processing-pct");
const initialLive = stageEl ? stageEl.textContent.trim() : "";
views.updateProcessingCard(card, {
  status: "transcribing",
  stage_label: "Transcrevendo a fala",
  progress_pct: 46,
  eta: null,
});
await settle(doc);
const afterPctTick = {
  pct: pctEl ? pctEl.textContent.trim() : "",
  pctHidden: pctEl ? pctEl.hidden : true,
  live: stageEl ? stageEl.textContent.trim() : "",
};
views.updateProcessingCard(card, {
  status: "diarizing",
  stage_label: "Identificando participantes",
  progress_pct: 60,
  eta: null,
});
await settle(doc);
const afterStageChange = {
  pct: pctEl ? pctEl.textContent.trim() : "",
  live: stageEl ? stageEl.textContent.trim() : "",
};
views.updateProcessingCard(card, {
  status: "received",
  stage_label: "Na fila",
  progress_pct: null,
  eta: null,
});
await settle(doc);
const afterNullPct = {
  pct: pctEl ? pctEl.textContent.trim() : "",
  pctHidden: pctEl ? pctEl.hidden : false,
  live: stageEl ? stageEl.textContent.trim() : "",
};
return {rows, initialLive, afterPctTick, afterStageChange, afterNullPct};
"""
    with browser_harness(browser) as harness:
        result = run(harness, script.replace("__DETAIL__", json.dumps(detail)), timeout=90,
                     extra_flags=(REDUCE_MOTION,))
    for row in result["rows"]:
        assert not row["overflow"], row
        assert row["pctText"] == "45%", row
        assert row["pctFont"] == pytest.approx(40, abs=0.5), row
        assert row["stageText"] == "Transcrevendo a fala", row
        if row["w"] >= 320:
            assert row["sameRow"], row
        assert row["barHeight"] == pytest.approx(12, abs=0.5), row
        assert row["barRadius"] >= 6, row
        assert row["hasBack"], row
        assert not row["liveHasPct"], row
        assert row["liveText"] == "Transcrevendo a fala", row
    assert result["initialLive"] == "Transcrevendo a fala"
    assert result["afterPctTick"] == {
        "pct": "46%", "pctHidden": False, "live": "Transcrevendo a fala",
    }
    assert result["afterStageChange"] == {
        "pct": "60%", "live": "Identificando participantes",
    }
    assert result["afterNullPct"] == {
        "pct": "", "pctHidden": True, "live": "Na fila",
    }


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    channels = []
    for value in rgb:
        srgb = value / 255.0
        channels.append(srgb / 12.92 if srgb <= 0.03928 else ((srgb + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    def parse(color: str) -> tuple[int, int, int]:
        inner = color[color.index("(") + 1 : color.index(")")]
        r, g, b = (int(float(part.strip())) for part in inner.split(",")[:3])
        return (r, g, b)

    l1 = _relative_luminance(parse(fg))
    l2 = _relative_luminance(parse(bg))
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def test_failure_is_said_once_with_its_actions(browser: Path) -> None:
    falha_default = visual_data.falha()
    falha_default["meeting"]["error_message"] = None
    sem_fala_default = visual_data.sem_fala()
    sem_fala_default["meeting"]["error_message"] = None
    cases = [
        ("falha", falha_default, "Não foi possível transcrever o áudio.",
         ["Processar novamente", "Excluir definitivamente"]),
        ("sem-fala", sem_fala_default, "Não encontramos fala neste áudio.",
         ["Processar novamente", "Gravar ou importar outro áudio", "Excluir definitivamente"]),
        ("falha-msg", visual_data.falha(), visual_data.falha()["meeting"]["error_message"],
         ["Processar novamente", "Excluir definitivamente"]),
    ]
    script = PROCESSING_JS + r"""
const out = [];
for (const [name, detail] of __CASES__) {
  for (const [w, h] of [[195,422],[320,640],[375,812],[640,400],[768,800],[769,800],[1265,800]]) {
    const {doc, card} = await openMeetingCase(detail, w, h);
    const notice = card.querySelector(".notice");
    const heading = card.querySelector("h2");
    const iconUse = notice ? notice.querySelector("svg.ui-icon use") : null;
    const noticeStyle = notice ? styleOf(notice) : null;
    const buttons = [...card.querySelectorAll("button, a.button-link")]
      .map((node) => node.textContent.trim());
    const overflow = doc.documentElement.scrollWidth > doc.documentElement.clientWidth;
    out.push({
      name, w, h, overflow,
      fullText: card.textContent,
      headingText: heading ? heading.textContent.trim() : "",
      noticeText: notice ? notice.textContent.trim() : "",
      noticeRole: notice ? notice.getAttribute("role") : "",
      hasIcon: Boolean(iconUse && iconUse.getAttribute("href") === "#i-aviso"),
      fg: noticeStyle ? noticeStyle.color : "",
      bg: noticeStyle ? noticeStyle.backgroundColor : "",
      buttons,
    });
  }
}
return out;
"""
    payload = [[name, detail] for name, detail, _, _ in cases]
    expected_by_name = {name: (phrase, buttons) for name, _, phrase, buttons in cases}
    with browser_harness(browser) as harness:
        rows = run(harness, script.replace("__CASES__", json.dumps(payload)), timeout=90,
                   extra_flags=(REDUCE_MOTION,))
    for row in rows:
        phrase, required_buttons = expected_by_name[row["name"]]
        assert not row["overflow"], row
        assert row["hasIcon"], row
        assert row["noticeText"] == phrase, row
        assert row["fullText"].count(phrase) == 1, row
        assert phrase not in row["headingText"], row
        assert "O áudio continua guardado no PC." in row["fullText"], row
        for label in required_buttons:
            assert label in row["buttons"], (label, row)
        if row["name"].startswith("falha"):
            assert row["fg"] == "rgb(158, 47, 27)", row
            assert row["bg"] == "rgb(242, 245, 247)", row
            assert _contrast_ratio(row["fg"], row["bg"]) >= 6.66, row
        else:
            assert row["noticeRole"] == "status", row


# --- V14: player em uma linha com range nativo e nomes dos falantes (DC-30, DC-31) ---------------

V14_KEYS = {
    **DEVTOOLS_KEYS,
    "ArrowRight": {"key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39},
    "ArrowLeft": {"key": "ArrowLeft", "code": "ArrowLeft", "windowsVirtualKeyCode": 37},
    "ArrowUp": {"key": "ArrowUp", "code": "ArrowUp", "windowsVirtualKeyCode": 38},
    "ArrowDown": {"key": "ArrowDown", "code": "ArrowDown", "windowsVirtualKeyCode": 40},
    "PageUp": {"key": "PageUp", "code": "PageUp", "windowsVirtualKeyCode": 33},
    "PageDown": {"key": "PageDown", "code": "PageDown", "windowsVirtualKeyCode": 34},
    "Home": {"key": "Home", "code": "Home", "windowsVirtualKeyCode": 36},
    "End": {"key": "End", "code": "End", "windowsVirtualKeyCode": 35},
    "CtrlArrowRight": {
        "key": "ArrowRight", "code": "ArrowRight", "windowsVirtualKeyCode": 39, "modifiers": 2,
    },
}


class _PlayerInput(_RealInput):
    """Estende ``_RealInput`` com arraste real de mouse, toque e teclas de busca do player."""

    def run(self) -> None:
        devtools: _DevTools | None = None
        seen = 0
        try:
            while not self.harness.done.is_set():
                steps = self.harness.steps
                if seen >= len(steps):
                    time.sleep(0.01)
                    continue
                label = steps[seen]
                seen += 1
                if not label.startswith(("tecla:", "arraste:", "toque:")):
                    continue
                if devtools is None:
                    devtools = _DevTools(_page_socket(self.port))
                    devtools.call("Emulation.setFocusEmulationEnabled", enabled=True)
                parts = label.split(":")
                if parts[0] == "arraste":
                    x1, y1, x2, y2 = (float(parts[i]) for i in range(3, 7))
                    devtools.call("Input.dispatchMouseEvent", type="mouseMoved", x=x1, y=y1)
                    devtools.call(
                        "Input.dispatchMouseEvent",
                        type="mousePressed", x=x1, y=y1, button="left", buttons=1, clickCount=1,
                    )
                    for step_idx in (1, 2, 3, 4):
                        mx = x1 + (x2 - x1) * step_idx / 4
                        my = y1 + (y2 - y1) * step_idx / 4
                        devtools.call(
                            "Input.dispatchMouseEvent",
                            type="mouseMoved", x=mx, y=my, button="left", buttons=1,
                        )
                    devtools.call(
                        "Input.dispatchMouseEvent",
                        type="mouseReleased", x=x2, y=y2, button="left", buttons=0, clickCount=1,
                    )
                    self.sent.append("arraste")
                elif parts[0] == "toque":
                    point = {"x": float(parts[3]), "y": float(parts[4])}
                    devtools.call("Emulation.setTouchEmulationEnabled", enabled=True)
                    devtools.call(
                        "Input.dispatchTouchEvent", type="touchStart", touchPoints=[point],
                    )
                    if len(parts) >= 7:
                        end_point = {"x": float(parts[5]), "y": float(parts[6])}
                        devtools.call(
                            "Input.dispatchTouchEvent", type="touchMove", touchPoints=[end_point],
                        )
                    devtools.call("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])
                    self.sent.append("toque")
                else:
                    key = V14_KEYS[parts[1]]
                    devtools.call("Input.dispatchKeyEvent", type="keyDown", **key)
                    up = {k: v for k, v in key.items() if k != "text"}
                    devtools.call("Input.dispatchKeyEvent", type="keyUp", **up)
                    self.sent.append(parts[1])
        except BaseException as error:
            self.error = error
        finally:
            if devtools is not None:
                devtools.close()


def _clock_failures(where: str, snap: dict[str, Any]) -> list[str]:
    """CA-DC30.1/.2 e RNF-06: geometria do player, alvos >= 44 px e transição por L vs M."""
    probs: list[str] = []
    if snap["rootOverflowX"] == "hidden":
        probs.append(f"{where}: root overflow-x hidden")
    if snap["hasVerticalScroll"] and snap["scrollbar"] <= 0:
        probs.append(f"{where}: sem barra clássica ({snap['scrollbar']})")
    if snap["overflow"] > 0:
        probs.append(f"{where}: overflow horizontal {snap['overflow']}")
    if not snap["errorHidden"]:
        probs.append(f"{where}: erro visível sem falha")
    if not snap["rangeFound"] or snap["legacyFound"]:
        probs.append(f"{where}: range={snap['rangeFound']} legacy={snap['legacyFound']}")
    if not 63 <= snap["controlsBox"]["height"] <= 65:
        probs.append(f"{where}: controls height={snap['controlsBox']['height']}")
    if not 64 <= snap["playerBox"]["height"] <= 72:
        probs.append(f"{where}: player height={snap['playerBox']['height']}")
    if snap["slotBox"]["height"] > 72:
        probs.append(f"{where}: slot height={snap['slotBox']['height']}")
    if snap["timeFontSize"] != "14px" or "tabular-nums" not in snap["timeFontVariantNumeric"]:
        probs.append(f"{where}: fonte {snap['timeFontSize']} {snap['timeFontVariantNumeric']}")

    toggle, rbox, tbox = snap["toggleBox"], snap["rangeBox"], snap["timeBox"]
    p_in = snap["playerInner"]
    if abs(toggle["width"] - 44) > 0.5 or abs(toggle["height"] - 44) > 0.5:
        probs.append(f"{where}: toggle={toggle}")
    if rbox["width"] < 44 or rbox["height"] < 44:
        probs.append(f"{where}: range={rbox}")
    if toggle["right"] > rbox["x"] + 0.5:
        probs.append(f"{where}: toggle sobrepõe range ({toggle['right']} > {rbox['x']})")
    toggle_cy = toggle["y"] + toggle["height"] / 2
    range_cy = rbox["y"] + rbox["height"] / 2
    if abs(toggle_cy - range_cy) > 2:
        probs.append(f"{where}: toggle/range desalinhados ({toggle_cy} vs {range_cy})")
    for name, ctrl in (("toggle", toggle), ("range", rbox), ("timeBox", tbox)):
        if (
            ctrl["x"] < p_in["left"] - 0.5
            or ctrl["right"] > p_in["right"] + 0.5
            or ctrl["y"] < p_in["top"] - 0.5
            or ctrl["bottom"] > p_in["bottom"] + 0.5
        ):
            probs.append(f"{where}: {name} fora de playerInner ({ctrl} vs {p_in})")

    if len(snap["textRects"]) != 1:
        probs.append(
            f"{where}: relógio quebrou em {len(snap['textRects'])} linhas: {snap['textRects']}",
        )
    if snap["timeClipped"]:
        probs.append(f"{where}: timeNode cortado")
    if snap["textRects"]:
        for idx, trect in enumerate(snap["textRects"]):
            if (
                trect["x"] < p_in["left"] - 0.5
                or trect["right"] > p_in["right"] + 0.5
                or trect["y"] < p_in["top"] - 0.5
                or trect["bottom"] > p_in["bottom"] + 0.5
            ):
                probs.append(f"{where}: texto[{idx}] fora do player ({trect} vs {p_in})")
    if len(snap["textRects"]) == 1:
        trect = snap["textRects"][0]
        if abs(trect["width"] - snap["naturalClock"]) > 1.0:
            probs.append(
                f"{where}: largura texto {trect['width']} != natural {snap['naturalClock']}",
            )
        if (
            trect["x"] < tbox["x"] - 0.5
            or trect["right"] > tbox["right"] + 0.5
            or trect["y"] < tbox["y"] - 1.5
            or trect["bottom"] > tbox["bottom"] + 1.5
        ):
            probs.append(f"{where}: texto fora de timeBox ({trect} vs {tbox})")

    # Condição de §4.1 calculada por L e M, sem deduzir do número de linhas observado.
    if snap["L"] >= snap["M"]:
        if rbox["right"] > tbox["x"] + 0.5:
            probs.append(
                f"{where}: L={snap['L']}>=M={snap['M']} mas range.right={rbox['right']}>"
                f"time.x={tbox['x']}",
            )
        time_cy = tbox["y"] + tbox["height"] / 2
        if abs(range_cy - time_cy) > 2:
            probs.append(
                f"{where}: L={snap['L']}>=M={snap['M']} mas tempo fora da linha "
                f"({range_cy} vs {time_cy})",
            )
    else:
        targets_bottom = max(toggle["bottom"], rbox["bottom"])
        if tbox["y"] < targets_bottom - 0.25:
            probs.append(
                f"{where}: L={snap['L']}<M={snap['M']} mas timeBox.y={tbox['y']}<"
                f"alvos.bottom={targets_bottom}",
            )
        if snap["textRects"] and snap["textRects"][0]["y"] < targets_bottom - 0.25:
            probs.append(
                f"{where}: L={snap['L']}<M={snap['M']} mas texto.y={snap['textRects'][0]['y']}<"
                f"alvos.bottom={targets_bottom}",
            )
    return probs


def test_player_is_one_line_and_a_native_range(browser: Path) -> None:
    """CA-DC30.1/.2/.5 e RNF-06: player 64-72 px, range nativo, transição L/M e erro 2 h."""
    meeting = visual_data.longa()
    meeting_2h = visual_data.longa()
    meeting_2h["meeting"]["duration_sec"] = 7200.0
    MeetingDetailResponse.model_validate(meeting_2h)
    script = r"""
const MEETING = __MEETING__;
const MEETING_2H = __MEETING_2H__;
let thumbRules = [];
let trackRules = [];
let keySeq = 0;

async function sendKey(doc, name) {
  keySeq += 1;
  const done = new Promise((resolve, reject) => {
    const up = (ev) => {
      if (!ev.isTrusted) return;
      doc.removeEventListener("keyup", up, true);
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(() => reject(new Error(`tecla ${name} não chegou`)), 8000);
    doc.addEventListener("keyup", up, true);
  });
  await step(`tecla:${name}:${keySeq}`);
  await done;
  await settle(doc);
}

function measureNaturalClock(player, timeNode) {
  const probe = timeNode.cloneNode(true);
  probe.style.cssText = [
    "position:fixed", "left:-9999px", "top:0", "visibility:hidden",
    "max-width:none", "width:auto", "min-width:0", "white-space:nowrap",
    "margin:0", "padding:0", "border:0", "flex:none",
  ].join(";");
  player.append(probe);
  const width = probe.getBoundingClientRect().width;
  probe.remove();
  return width;
}

function measureClockLayout(doc, win) {
  const root = doc.documentElement;
  const slot = doc.getElementById("audio-player-slot");
  const player = doc.querySelector(".audio-player");
  const controls = player.querySelector(".audio-player-controls");
  const toggle = controls.querySelector(".audio-player-toggle");
  const track = controls.querySelector(".audio-player-track");
  const range = track.querySelector('input[type="range"]');
  const progress = track.querySelector("progress.audio-player-progress");
  const timeNode = controls.querySelector(".audio-player-time");
  const errorBox = player.querySelector(".audio-player-error");

  const cs = styleOf(controls);
  const ps = styleOf(player);
  const ts = styleOf(timeNode);
  const cRect = controls.getBoundingClientRect();
  const pRect = player.getBoundingClientRect();
  const L = cRect.width
    - (parseFloat(cs.borderLeftWidth) || 0) - (parseFloat(cs.borderRightWidth) || 0)
    - (parseFloat(cs.paddingLeft) || 0) - (parseFloat(cs.paddingRight) || 0);
  const colGap = parseFloat(cs.columnGap) || 0;
  const fixedMargins = [toggle, track].reduce((sum, node) => {
    const s = styleOf(node);
    return sum + (parseFloat(s.marginLeft) || 0) + (parseFloat(s.marginRight) || 0);
  }, 0);
  const naturalClock = measureNaturalClock(player, timeNode);
  const M = 44 + 44 + 2 * colGap + fixedMargins + naturalClock;

  const textRange = doc.createRange();
  textRange.selectNodeContents(timeNode);
  const textRects = [...textRange.getClientRects()]
    .filter((r) => r.width > 0 && r.height > 0)
    .map((r) => ({
      x: r.x, y: r.y, width: r.width, height: r.height, right: r.right, bottom: r.bottom,
    }));
  const playerInner = {
    left: pRect.left + (parseFloat(ps.borderLeftWidth) || 0) + (parseFloat(ps.paddingLeft) || 0),
    right: pRect.right - (parseFloat(ps.borderRightWidth) || 0)
      - (parseFloat(ps.paddingRight) || 0),
    top: pRect.top + (parseFloat(ps.borderTopWidth) || 0) + (parseFloat(ps.paddingTop) || 0),
    bottom: pRect.bottom - (parseFloat(ps.borderBottomWidth) || 0)
      - (parseFloat(ps.paddingBottom) || 0),
  };
  return {
    width: win.innerWidth,
    height: win.innerHeight,
    clientWidth: root.clientWidth,
    scrollbar: win.innerWidth - root.clientWidth,
    hasVerticalScroll: root.scrollHeight > win.innerHeight,
    rootOverflowX: styleOf(root).overflowX,
    overflow: root.scrollWidth - root.clientWidth,
    errorHidden: errorBox ? errorBox.hidden : false,
    L,
    M,
    colGap,
    naturalClock,
    slotBox: box(slot),
    playerBox: box(player),
    playerInner,
    controlsBox: box(controls),
    toggleBox: box(toggle),
    rangeFound: Boolean(range),
    legacyFound: Boolean(player.querySelector('[role="slider"]')),
    rangeFocused: doc.activeElement === range,
    rangeAttrs: range ? {
      min: range.getAttribute("min"),
      max: range.getAttribute("max"),
      step: range.getAttribute("step"),
      value: range.value,
      label: range.getAttribute("aria-label"),
      valuetext: range.getAttribute("aria-valuetext"),
      touchAction: styleOf(range).touchAction,
      bgImage: styleOf(range).backgroundImage,
      shadow: styleOf(range).boxShadow,
    } : null,
    rangeBox: range ? box(range) : null,
    progressBox: progress ? box(progress) : null,
    progressHidden: progress ? progress.getAttribute("aria-hidden") : null,
    timeBox: box(timeNode),
    timeClipped: timeNode.scrollWidth > timeNode.clientWidth + 1,
    timeText: timeNode.textContent.trim(),
    timeFontSize: ts.fontSize,
    timeFontVariantNumeric: ts.fontVariantNumeric,
    textRects,
  };
}

// 1. Matriz original de 2.400 s em WINDOWS.
const rows = [];
for (const [width, height] of __WINDOWS__) {
  await configure({meetings: [MEETING]});
  const win = await openApp(`#/reuniao/${MEETING.meeting.id}`, {width, height});
  const doc = appDocument();
  const transcript = await waitFor(() => doc.getElementById("apoio-transcricao"), "transcrição");
  await doc.fonts.ready;
  transcript.open = true;
  await settle(doc);
  if (!thumbRules.length) {
    walkRules(doc, (rule) => {
      if (!rule.selectorText) return;
      if (rule.selectorText.includes("::-webkit-slider-thumb")) {
        thumbRules.push({
          width: rule.style.width,
          height: rule.style.height,
          shadow: rule.style.boxShadow,
          bgImage: rule.style.backgroundImage,
        });
      }
      if (rule.selectorText.includes("::-webkit-slider-runnable-track")) {
        trackRules.push({
          height: rule.style.height,
          bg: rule.style.backgroundColor || rule.style.background,
          bgImage: rule.style.backgroundImage,
        });
      }
    });
  }
  const slot = doc.getElementById("audio-player-slot");
  const midSpeech = doc.getElementById("trecho-20");
  midSpeech.scrollIntoView({block: "center"});
  await settle(doc);
  const slotStickyTop = box(slot).y;
  win.scrollTo(0, 0);
  await settle(doc);
  rows.push({...measureClockLayout(doc, win), slotStickyTop});
}

// 2. Matriz de 7.200 s após End real pelo teclado: 195x422 + transição adjacente + Home/End/Home.
const endRows = [];
await configure({meetings: [MEETING_2H]});
let win = await openApp(`#/reuniao/${MEETING_2H.meeting.id}`, {width: 195, height: 422});
let doc = appDocument();
win.focus();
let transcript = await waitFor(() => doc.getElementById("apoio-transcricao"), "transcrição 2h");
await doc.fonts.ready;
transcript.open = true;
await settle(doc);
let range = doc.querySelector('.audio-player input[type="range"]');
range.scrollIntoView({block: "center"});
await settle(doc);
range.focus();
await settle(doc);
await sendKey(doc, "End");
endRows.push(measureClockLayout(doc, win));

// Localiza no mesmo frame (altura 422) duas larguras vizinhas (1 px) com sinais opostos de L - M.
async function resizeWidth(w) {
  frame.style.width = `${w}px`;
  frame.style.height = "422px";
  await doc.fonts.ready;
  await settle(doc);
  return measureClockLayout(doc, win);
}
const at195 = endRows[0];
const at320 = await resizeWidth(320);
let low = 195;
let high = 320;
let transition = {at195Sign: at195.L - at195.M, at320Sign: at320.L - at320.M, found: false};
if (at195.L < at195.M && at320.L >= at320.M) {
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    const snap = await resizeWidth(mid);
    if (snap.L < snap.M) low = mid;
    else high = mid;
  }
  const upLow = await resizeWidth(low);
  const upHigh = await resizeWidth(high);
  const downHigh = await resizeWidth(high);
  const downLow = await resizeWidth(low);
  // Já em `low` (logo abaixo do limiar de End): Home -> End -> Home sem redimensionar.
  await sendKey(doc, "Home");
  const home1 = measureClockLayout(doc, win);
  await sendKey(doc, "End");
  const endAgain = measureClockLayout(doc, win);
  await sendKey(doc, "Home");
  const home2 = measureClockLayout(doc, win);
  transition = {
    found: true,
    low,
    high,
    upLow,
    upHigh,
    downHigh,
    downLow,
    cycleAtLow: {beforeEnd: downLow, home1, endAgain, home2},
  };
}

for (const [width, height] of [[320, 640], [375, 812], [640, 400]]) {
  await configure({meetings: [MEETING_2H]});
  win = await openApp(`#/reuniao/${MEETING_2H.meeting.id}`, {width, height});
  doc = appDocument();
  win.focus();
  transcript = await waitFor(() => doc.getElementById("apoio-transcricao"), "transcrição 2h");
  await doc.fonts.ready;
  transcript.open = true;
  await settle(doc);
  range = doc.querySelector('.audio-player input[type="range"]');
  range.scrollIntoView({block: "center"});
  await settle(doc);
  range.focus();
  await settle(doc);
  await sendKey(doc, "End");
  endRows.push(measureClockLayout(doc, win));
}

// 3. Cenário de longa 2 h (195x422 e 640x400): erro tardio ignorado e erro atual com fala 1.
const errorChecks = [];
const statusPath = `/meetings/${MEETING_2H.meeting.id}/status`;
for (const [width, height] of [[195, 422], [640, 400]]) {
  await configure({meetings: [MEETING_2H], hold: [statusPath]});
  win = await openApp(`#/reuniao/${MEETING_2H.meeting.id}`, {width, height});
  doc = appDocument();
  win.focus();
  const root = doc.documentElement;
  transcript = await waitFor(() => doc.getElementById("apoio-transcricao"), "erro 2h");
  await doc.fonts.ready;
  transcript.open = true;
  await settle(doc);

  const used = [];
  const proto = win.HTMLMediaElement.prototype;
  const origPlay = proto.play;
  proto.play = function play() {
    if (!used.includes(this)) used.push(this);
    return origPlay.call(this);
  };

  const slot = doc.getElementById("audio-player-slot");
  const player = doc.querySelector(".audio-player");
  const toggle = doc.querySelector(".audio-player-toggle");
  const slider = doc.querySelector(".audio-player-slider");
  const errorBox = doc.querySelector(".audio-player-error");
  const errorText = errorBox.querySelector(".audio-player-error-text");
  const retry = errorBox.querySelector(".audio-player-retry");
  const speech = doc.getElementById("trecho-1");
  const inWindow = (node) => {
    const r = node.getBoundingClientRect();
    return r.top >= -0.5 && r.bottom <= win.innerHeight + 0.5
      && r.left >= -0.5 && r.right <= root.clientWidth + 0.5;
  };

  // Erro tardio da fonte antiga deve ser ignorado depois de iniciar nova reprodução.
  toggle.click();
  await waitFor(() => toggle.textContent.trim() === "Pausar", "tocando fonte 1");
  used[0].dispatchEvent(new win.Event("error"));
  await waitFor(
    async () => (await apiRequests()).filter((r) => r.path.endsWith("/status")).length === 1,
    "status da fonte 1 retido",
  );
  toggle.click();
  await waitFor(() => toggle.textContent.trim() === "Pausar", "tocando fonte 2");
  await release(statusPath);
  await sleep(350);
  await settle(doc);
  const lateIgnored = {
    errorHidden: errorBox.hidden,
    label: toggle.textContent.trim(),
  };

  // Erro da fonte atual com a fala 1 focada.
  speech.scrollIntoView({block: "start"});
  speech.focus({preventScroll: true});
  await settle(doc);
  const quietTop = styleOf(slot).top;
  used[0].dispatchEvent(new win.Event("error"));
  await waitFor(() => !errorBox.hidden, "erro atual visível");
  await sleep(200);
  await settle(doc);

  const variableRaw = styleOf(transcript).getPropertyValue("--player-controls").trim();
  const variablePx = variableRaw
    ? parseFloat(variableRaw) * parseFloat(styleOf(root).fontSize)
    : null;
  const bar = doc.querySelector(".tab-bar");
  const underBar = styleOf(bar).position === "fixed" && bar.getBoundingClientRect().top > 1
    ? win.innerHeight - bar.getBoundingClientRect().top
    : 0;
  const visibleBottom = win.innerHeight - underBar;
  const segShort = box(speech);
  const playerAtError = box(player);
  const keyboard = {};
  for (const [name, node] of [["Tocar", toggle], ["Posição do áudio", slider]]) {
    node.focus({preventScroll: true, focusVisible: true});
    await settle(doc);
    keyboard[name] = {
      visible: node.matches(":focus-visible"),
      inside: inWindow(node),
      top: styleOf(slot).top,
    };
    speech.focus({preventScroll: true});
    await settle(doc);
  }

  // Fala 1 longa (não cabe inteira): início acessível logo abaixo do player com erro.
  const free = visibleBottom - (parseFloat(styleOf(slot).top) || 0)
    - (player.getBoundingClientRect().bottom - slot.getBoundingClientRect().top);
  const errorMsg = errorText.textContent.trim();
  retry.click();
  await waitFor(() => toggle.textContent.trim() === "Pausar" && errorBox.hidden, "retomou");
  speech.style.boxSizing = "border-box";
  speech.style.height = `${free + 100}px`;
  speech.scrollIntoView({block: "start"});
  speech.focus({preventScroll: true});
  await settle(doc);
  used[0].dispatchEvent(new win.Event("error"));
  await waitFor(() => !errorBox.hidden, "erro com fala longa");
  await sleep(200);
  await settle(doc);
  const segLong = box(speech);
  const playerAtLong = box(player);
  const focusedLong = doc.activeElement === speech;

  errorChecks.push({
    width,
    height,
    lateIgnored,
    quietTop,
    slotTopAtError: variablePx !== null ? `-${variablePx}px` : "0px",
    observedSlotTop: styleOf(slot).top,
    controlsHeight: box(doc.querySelector(".audio-player-controls")).height,
    variablePx,
    overflow: root.scrollWidth - root.clientWidth,
    role: errorBox.getAttribute("role"),
    errorMsg,
    retryLabel: retry.textContent.trim(),
    errorInWindow: inWindow(errorText),
    retryInWindow: inWindow(retry),
    focusedShort: true,
    segShort,
    playerAtError,
    visibleBottom,
    keyboard,
    focusedLong,
    segLong,
    playerAtLong,
  });
}

return {rows, thumbRules, trackRules, endRows, transition, errorChecks};
"""
    payload = (
        script.replace("__MEETING__", json.dumps(meeting))
        .replace("__MEETING_2H__", json.dumps(meeting_2h))
        .replace("__WINDOWS__", json.dumps(WINDOWS))
    )
    port = _free_port()
    with browser_harness(browser) as harness:
        harness.api.audio = silent_wav(120, rate=4000)
        pointer = _PlayerInput(harness, port)
        pointer.start()
        try:
            result = run(
                harness,
                payload,
                timeout=180,
                extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"),
            )
        finally:
            harness.done.set()
            pointer.join(5)

    assert pointer.error is None, pointer.error
    assert result["thumbRules"], result
    assert any(r["width"] == "20px" and r["height"] == "20px" for r in result["thumbRules"]), result
    assert all(r["shadow"] in ("", "none") and r["bgImage"] in ("", "none")
               for r in result["thumbRules"]), result
    assert any(r["height"] == "6px" for r in result["trackRules"]), result

    failures: list[str] = []
    for row in result["rows"]:
        where = f"2400s {row['width']}x{row['height']}"
        failures.extend(_clock_failures(where, row))
        assert row["progressHidden"] == "true", (where, row)
        assert row["progressBox"]["height"] == pytest.approx(6, abs=0.5), (where, row)
        attrs = row["rangeAttrs"]
        assert attrs["min"] == "0" and attrs["max"] == "2400" and attrs["step"] == "1", (where, row)
        assert attrs["label"] == "Posição do áudio", (where, attrs)
        assert attrs["valuetext"] == "0 s de 40 min", (where, attrs)
        assert attrs["touchAction"] == "none", (where, attrs)
        assert attrs["bgImage"] == "none" and attrs["shadow"] == "none", (where, attrs)
        assert row["timeText"] == "00:00 / 40:00", (where, row)
        expected_top = 64 if row["width"] >= 769 and row["height"] >= 480 else 0
        assert row["slotStickyTop"] == pytest.approx(expected_top, abs=1), (where, row)

    assert [(r["width"], r["height"]) for r in result["endRows"]] == [
        (195, 422), (320, 640), (375, 812), (640, 400),
    ]
    for row in result["endRows"]:
        where = f"7200s-End {row['width']}x{row['height']}"
        assert row["rangeFocused"], (where, row)
        attrs = row["rangeAttrs"]
        assert attrs["value"] == "7200" and attrs["max"] == "7200", (where, attrs)
        assert attrs["valuetext"] == "2 h de 2 h", (where, attrs)
        assert row["timeText"] == "02:00:00 / 02:00:00", (where, row)
        failures.extend(_clock_failures(where, row))
    assert result["endRows"][0]["clientWidth"] == 180, result["endRows"][0]
    assert result["endRows"][0]["L"] < result["endRows"][0]["M"], result["endRows"][0]

    tr = result["transition"]
    assert tr["found"] and tr["high"] == tr["low"] + 1 and 195 <= tr["low"] < 320, tr
    assert tr["upLow"]["L"] < tr["upLow"]["M"] and tr["downLow"]["L"] < tr["downLow"]["M"], tr
    assert tr["upHigh"]["L"] >= tr["upHigh"]["M"] and tr["downHigh"]["L"] >= tr["downHigh"]["M"], tr
    for label, snap in (
        (f"up-{tr['low']}", tr["upLow"]),
        (f"up-{tr['high']}", tr["upHigh"]),
        (f"down-{tr['high']}", tr["downHigh"]),
        (f"down-{tr['low']}", tr["downLow"]),
    ):
        failures.extend(_clock_failures(f"transition-{label}", snap))

    cycle = tr["cycleAtLow"]
    assert cycle["home1"]["timeText"] == "00:00 / 02:00:00", cycle["home1"]
    assert cycle["home1"]["rangeAttrs"]["value"] == "0", cycle["home1"]
    assert cycle["endAgain"]["timeText"] == "02:00:00 / 02:00:00", cycle["endAgain"]
    assert cycle["endAgain"]["rangeAttrs"]["value"] == "7200", cycle["endAgain"]
    assert cycle["home2"]["timeText"] == "00:00 / 02:00:00", cycle["home2"]
    assert cycle["home2"]["rangeAttrs"]["value"] == "0", cycle["home2"]
    for step_name in ("beforeEnd", "home1", "endAgain", "home2"):
        snap = cycle[step_name]
        assert snap["rangeFocused"], (step_name, snap)
        failures.extend(_clock_failures(f"low-{tr['low']}-{step_name}", snap))
    # A largura logo abaixo do limiar de End precisa exercitar os dois layouts entre Home e End.
    assert cycle["endAgain"]["L"] < cycle["endAgain"]["M"], cycle["endAgain"]
    assert cycle["home1"]["L"] >= cycle["home1"]["M"], cycle["home1"]
    assert cycle["home2"]["L"] >= cycle["home2"]["M"], cycle["home2"]

    for err in result["errorChecks"]:
        where = f"2h-error {err['width']}x{err['height']}"
        assert err["lateIgnored"] == {"errorHidden": True, "label": "Pausar"}, (where, err)
        assert err["overflow"] <= 0 and err["quietTop"] == "0px", (where, err)
        assert err["role"] == "alert" and err["errorMsg"], (where, err)
        assert err["retryLabel"] == "Tentar de novo", (where, err)
        assert err["errorInWindow"] and err["retryInWindow"], (where, err)
        if err["width"] < 320:
            assert err["variablePx"] is not None, (where, err)
            assert abs(err["controlsHeight"] - err["variablePx"]) <= 1, (where, err)
            assert err["observedSlotTop"] == f"-{err['variablePx']:g}px", (where, err)
        else:
            assert err["variablePx"] is None and err["observedSlotTop"] == "0px", (where, err)
        for ctrl_name, found in err["keyboard"].items():
            assert found == {"visible": True, "inside": True, "top": "0px"}, (
                where, ctrl_name, found,
            )
        p_base = err["playerAtError"]["bottom"]
        seg_s = err["segShort"]
        if seg_s["height"] <= err["visibleBottom"] - p_base:
            assert seg_s["y"] >= p_base - 0.5 and seg_s["bottom"] <= err["visibleBottom"] + 0.5, (
                where, seg_s, p_base, err["visibleBottom"],
            )
        else:
            assert p_base - 1 <= seg_s["y"] <= p_base + 9, (where, seg_s, p_base)
        assert err["focusedLong"], (where, err)
        p_long_base = err["playerAtLong"]["bottom"]
        assert p_long_base - 1 <= err["segLong"]["y"] <= p_long_base + 9, (
            where, err["segLong"], p_long_base,
        )
    assert not failures, "\n".join(failures)


def test_player_moves_by_drag_touch_and_keys(browser: Path) -> None:
    """CA-DC30.3: arrastar com mouse, tocar e teclas (5 s, 30 s, Home/End) movem o áudio."""
    meeting = visual_data.longa()
    script = r"""
const MEETING = __MEETING__;
await configure({meetings: [MEETING]});
const win = await openApp(`#/reuniao/${MEETING.meeting.id}`, {width: 375, height: 812});
const doc = appDocument();
win.focus();
const transcript = await waitFor(() => doc.getElementById("apoio-transcricao"), "transcrição");
await doc.fonts.ready;
transcript.open = true;
await settle(doc);
const range = doc.querySelector('.audio-player input[type="range"]');
if (!range) {
  return {hasRange: false};
}
const progress = doc.querySelector(".audio-player-progress");
const timeNode = doc.querySelector(".audio-player-time");
range.scrollIntoView({block: "center"});
await settle(doc);

const snap = () => ({
  value: Number(range.value),
  progress: Math.round(progress.value),
  valuetext: range.getAttribute("aria-valuetext"),
  clock: timeNode.textContent.trim(),
});
const coords = (ratio) => {
  const r = box(range);
  const outer = frame.getBoundingClientRect();
  const x = outer.x + frame.clientLeft + r.x + 10 + (r.width - 20) * ratio;
  const y = outer.y + frame.clientTop + r.y + r.height / 2;
  return [Math.round(x * 10) / 10, Math.round(y * 10) / 10];
};
let seq = 0;
async function sendKey(name) {
  seq += 1;
  const done = new Promise((resolve, reject) => {
    const up = (ev) => {
      if (!ev.isTrusted) return;
      doc.removeEventListener("keyup", up, true);
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(() => reject(new Error(`tecla ${name} não chegou`)), 8000);
    doc.addEventListener("keyup", up, true);
  });
  await step(`tecla:${name}:${seq}`);
  await done;
  await settle(doc);
  return snap();
}

// 1. Arraste real com mouse (de 20% para 50%).
const [x1, y1] = coords(0.2);
const [x2, y2] = coords(0.5);
const dragged = new Promise((resolve) => doc.addEventListener("pointerup", resolve, {once: true}));
await step(`arraste:range:1:${x1}:${y1}:${x2}:${y2}`);
await dragged;
await settle(doc);
const afterDrag = snap();

// 2. Toque real em 25% do trilho.
const [tx, ty] = coords(0.25);
const touched = new Promise((resolve) => doc.addEventListener("touchend", resolve, {once: true}));
await step(`toque:range:2:${tx}:${ty}`);
await touched;
await settle(doc);
const afterTouch = snap();

// 3. Teclas reais no range focado: 5 s, 30 s, Home, End e atalho com Ctrl ignorado.
range.focus();
await settle(doc);
const keys = {};
keys.home = await sendKey("Home");
keys.right = await sendKey("ArrowRight");
keys.up = await sendKey("ArrowUp");
keys.left = await sendKey("ArrowLeft");
keys.pageUp = await sendKey("PageUp");
keys.pageDown = await sendKey("PageDown");
keys.down = await sendKey("ArrowDown");
keys.ctrlRight = await sendKey("CtrlArrowRight");
keys.end = await sendKey("End");

return {hasRange: true, afterDrag, afterTouch, keys};
"""
    port = _free_port()
    with browser_harness(browser) as harness:
        pointer = _PlayerInput(harness, port)
        pointer.start()
        try:
            result = run(
                harness,
                script.replace("__MEETING__", json.dumps(meeting)),
                timeout=90,
                extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"),
            )
        finally:
            harness.done.set()
            pointer.join(5)

    assert pointer.error is None, pointer.error
    assert result["hasRange"], result
    assert 1150 <= result["afterDrag"]["value"] <= 1250, result["afterDrag"]
    assert abs(result["afterDrag"]["progress"] - result["afterDrag"]["value"]) <= 1, result
    assert 550 <= result["afterTouch"]["value"] <= 650, result["afterTouch"]
    assert abs(result["afterTouch"]["progress"] - result["afterTouch"]["value"]) <= 1, result
    keys = result["keys"]
    assert keys["home"]["value"] == 0 and keys["home"]["clock"] == "00:00 / 40:00", keys
    assert keys["right"]["value"] == 5 and keys["right"]["valuetext"] == "5 s de 40 min", keys
    assert keys["up"]["value"] == 10 and keys["up"]["clock"] == "00:10 / 40:00", keys
    assert keys["left"]["value"] == 5, keys
    assert keys["pageUp"]["value"] == 35, keys
    assert keys["pageDown"]["value"] == 5, keys
    assert keys["down"]["value"] == 0, keys
    assert keys["ctrlRight"]["value"] == 0, keys
    assert keys["end"]["value"] == 2400 and keys["end"]["clock"] == "40:00 / 40:00", keys


def test_played_speech_stays_below_the_player(browser: Path) -> None:
    """CA-DC30.4: fala tocada pela ata ou pela transcrição fica visível abaixo do player."""
    meeting = visual_data.longa()
    script = r"""
const MEETING = __MEETING__;
const out = [];
for (const [width, height] of __WINDOWS__) {
  await configure({meetings: [MEETING]});
  const win = await openApp(`#/reuniao/${MEETING.meeting.id}`, {width, height});
  const doc = appDocument();
  await waitFor(() => doc.querySelector(".minutes"), "ata");
  await doc.fonts.ready;
  await settle(doc);

  const visibleBottom = () => {
    const nav = doc.querySelector(".tab-bar");
    const css = nav && styleOf(nav);
    if (css && css.position === "fixed" && css.visibility === "visible") {
      const bar = box(nav);
      if (bar.y > 0) return Math.min(win.innerHeight, bar.y);
    }
    return win.innerHeight;
  };

  // 1. Clique numa evidência da ata (Decisão 6 -> trecho-6): abre a transcrição e posiciona abaixo.
  const evidenceBtn = [...doc.querySelectorAll('.minutes button[data-play-from]')]
    .find((btn) => btn.dataset.segmentAnchor === "trecho-6");
  evidenceBtn.click();
  const transcript = doc.getElementById("apoio-transcricao");
  const player = doc.querySelector(".audio-player");
  const range = player.querySelector('input[type="range"]');
  const toggle = doc.querySelector(".audio-player-toggle");
  await waitFor(
    () => transcript.open && toggle.textContent.trim() === "Pausar",
    "tocando trecho-6",
  );
  await settle(doc);
  const seg6 = doc.getElementById("trecho-6");
  const fromMinutes = {
    focused: doc.activeElement === seg6,
    seg: box(seg6),
    player: box(player),
    limit: visibleBottom(),
  };

  // 2. Rola até uma fala ficar parcialmente sob o player fixo e clica no tempo da própria fala.
  const seg30 = doc.getElementById("trecho-30");
  seg30.scrollIntoView({block: "start"});
  await settle(doc);
  const overlapDelta = (box(seg30).y - box(player).bottom) + 10;
  if (overlapDelta > 0) {
    win.scrollBy(0, overlapDelta);
    await settle(doc);
  }
  const timeBtn = seg30.querySelector("button.time-link");
  timeBtn.click();
  await settle(doc);
  const fromTranscript = {
    seg: box(seg30),
    player: box(player),
    limit: visibleBottom(),
    rangeValue: range ? Number(range.value) : null,
  };

  out.push({width, height, hasRange: Boolean(range), fromMinutes, fromTranscript});
}
return out;
"""
    payload = (
        script.replace("__MEETING__", json.dumps(meeting))
        .replace("__WINDOWS__", json.dumps(WINDOWS))
    )
    with browser_harness(browser) as harness:
        harness.api.audio = silent_wav(1000, rate=4000)
        rows = run(harness, payload, timeout=120, extra_flags=(REDUCE_MOTION,))

    for row in rows:
        where = f"{row['width']}x{row['height']}"
        assert row["hasRange"], (where, row)
        for source in ("fromMinutes", "fromTranscript"):
            check = row[source]
            assert check["player"]["height"] <= 72, (where, source, check)
            assert check["seg"]["y"] >= check["player"]["bottom"] - 0.5, (where, source, check)
            assert check["seg"]["y"] < check["limit"] - 20, (where, source, check)
        assert row["fromMinutes"]["focused"], (where, row["fromMinutes"])
        assert row["fromTranscript"]["rangeValue"] == int(
            meeting["segments"][29]["start_sec"]
        ), (where, row["fromTranscript"])


def _speaker_preview_failures(
    where: str, width: int, idx: int, expected_sentence: str, expected_word: str,
    expected_btn: str, expected_icon: str, snap: dict[str, Any],
) -> list[str]:
    """CA-DC31.1/.2 e RNF-06: botão >= 44x44, 1ª palavra visível com reserva de … e linha < 320."""
    probs: list[str] = []
    if snap["rootOverflowX"] == "hidden":
        probs.append(f"{where}: root overflow-x hidden")
    if snap["hasVerticalScroll"] and snap["scrollbar"] <= 0:
        probs.append(f"{where}: sem barra clássica ({snap['scrollbar']})")
    if snap["overflow"] > 0:
        probs.append(f"{where}: overflow horizontal {snap['overflow']}")
    if snap["transcriptOpen"]:
        probs.append(f"{where}: transcrição abriu")
    if snap["btnText"] != expected_btn or snap["btnIcon"] != expected_icon:
        probs.append(f"{where}: botão {snap['btnText']} {snap['btnIcon']}")
    if snap["playFrom"] != ("0", "30", "60")[idx]:
        probs.append(f"{where}: playFrom={snap['playFrom']}")

    bbox, qbox = snap["btnBox"], snap["quoteBox"]
    if bbox["width"] < 44 or bbox["height"] < 44:
        probs.append(f"{where}: alvo pequeno {bbox}")
    if snap["quoteText"] != expected_sentence:
        probs.append(f"{where}: frase {snap['quoteText']!r}")
    if snap["firstWord"] != expected_word:
        probs.append(f"{where}: palavra {snap['firstWord']!r}")
    if snap["fontSize"] != "15px":
        probs.append(f"{where}: fontSize={snap['fontSize']}")
    if not (snap["nowrap"] and snap["ellipsis"] and snap["overflowX"] and snap["oneLine"]):
        probs.append(f"{where}: estilo de linha única violado: {snap}")

    if width < 320:
        if qbox["y"] < bbox["bottom"] - 0.5:
            probs.append(
                f"{where}: prévia não ficou abaixo de {expected_btn} "
                f"(quote.y={qbox['y']} < btn.bottom={bbox['bottom']})",
            )
        if abs(qbox["x"] - snap["previewInnerLeft"]) > 1.0:
            probs.append(f"{where}: quote.x={qbox['x']} != {snap['previewInnerLeft']}")
        if abs(qbox["width"] - snap["previewInnerWidth"]) > 1.0:
            probs.append(
                f"{where}: quote.width={qbox['width']} != innerWidth={snap['previewInnerWidth']}",
            )
    else:
        if qbox["x"] < bbox["right"] - 0.5:
            probs.append(f"{where}: quote.x={qbox['x']} < btn.right={bbox['right']}")
        btn_cy = bbox["y"] + bbox["height"] / 2
        quote_cy = qbox["y"] + qbox["height"] / 2
        if abs(btn_cy - quote_cy) > 4:
            probs.append(f"{where}: desalinhado ({btn_cy} vs {quote_cy})")

    if not snap["wordRects"]:
        probs.append(f"{where}: wordRects vazio")
    else:
        wrect = snap["wordBox"]
        same_line = all(
            abs(r["y"] - wrect["y"]) <= 0.5 and abs(r["bottom"] - wrect["bottom"]) <= 0.5
            for r in snap["wordRects"]
        )
        untruncated = all(abs(r["width"] - wrect["width"]) <= 0.5 for r in snap["wordRects"])
        if not same_line:
            probs.append(f"{where}: palavra em mais de uma linha ({snap['wordRects']})")
        if not untruncated:
            probs.append(
                f"{where}: 1ª palavra {expected_word!r} truncada por reticências "
                f"({snap['wordRects']})",
            )
        right_limit = qbox["right"] - (snap["ellipsisWidth"] if snap["isCut"] else 0.0)
        if wrect["x"] < qbox["x"] - 0.5 or wrect["right"] > right_limit + 0.5:
            probs.append(
                f"{where}: 1ª palavra {expected_word!r} cortada "
                f"(word.right={wrect['right']:.2f} > limite={right_limit:.2f}, "
                f"quote.width={qbox['width']:.2f})",
            )
        if wrect["y"] < qbox["y"] - 1.5 or wrect["bottom"] > qbox["bottom"] + 1.5:
            probs.append(f"{where}: palavra fora de quoteBox ({wrect} vs {qbox})")
        overlaps_btn = not (
            wrect["right"] <= bbox["x"] + 0.5
            or wrect["x"] >= bbox["right"] - 0.5
            or wrect["bottom"] <= bbox["y"] + 0.5
            or wrect["y"] >= bbox["bottom"] - 0.5
        )
        if overlaps_btn:
            probs.append(f"{where}: palavra sobrepõe botão ({wrect} vs {bbox})")
    return probs


def test_speakers_can_be_heard_and_named_with_transcript_closed(browser: Path) -> None:
    """CA-DC31.1 a .4 e RNF-06: Ouvir/Pausar, 1ª palavra visível, fronteira 319/320 e reconexão."""
    meeting = visual_data.longa()
    script = r"""
const MEETING = __MEETING__;
const VIEWPORTS = [[195, 422], [319, 640], [320, 640], [375, 812], [640, 400], [1265, 800]];
const FULL_FLOW_WIDTHS = new Set([195, 375, 1265]);
const out = {};

function measureInQuoteFont(doc, quoteNode, sample) {
  const qs = styleOf(quoteNode);
  const probe = doc.createElement("span");
  probe.textContent = sample;
  probe.style.cssText = [
    "position:fixed", "left:-9999px", "top:0", "visibility:hidden",
    "white-space:nowrap", "margin:0", "padding:0", "border:0",
  ].join(";");
  probe.style.fontFamily = qs.fontFamily;
  probe.style.fontSize = qs.fontSize;
  probe.style.fontWeight = qs.fontWeight;
  probe.style.fontStyle = qs.fontStyle;
  probe.style.letterSpacing = qs.letterSpacing;
  doc.body.append(probe);
  const width = probe.getBoundingClientRect().width;
  probe.remove();
  return width;
}

for (const [width, height] of VIEWPORTS) {
  await configure({meetings: [MEETING]});
  const win = await openApp(`#/reuniao/${MEETING.meeting.id}`, {width, height});
  const doc = appDocument();
  const participants = await waitFor(
    () => doc.getElementById("apoio-participantes"), "participantes",
  );
  await doc.fonts.ready;
  participants.open = true;
  await settle(doc);

  const form = () => doc.querySelector("#apoio-participantes form");
  const submit = () => form().querySelector('button[type="submit"]');
  const previews = () => [...form().querySelectorAll(".speaker-preview")];
  const playButtons = () => [...form().querySelectorAll("button[data-play-from]")];
  const quotes = () => [...form().querySelectorAll(".speaker-quote")];
  const inputs = () => [...form().querySelectorAll("input[data-speaker-key]")];
  const labelsOf = () => playButtons().map((btn) => ({
    text: btn.textContent.trim(),
    icon: btn.querySelector("svg.ui-icon use")?.getAttribute("href"),
    playFrom: btn.dataset.playFrom,
    box: box(btn),
  }));

  if (playButtons().length !== 3 || quotes().length !== 3 || previews().length !== 3) {
    return {missingSpeakerPreview: true, count: playButtons().length, quotes: quotes().length};
  }

  const measureSpeaker = (idx) => {
    const root = doc.documentElement;
    const preview = previews()[idx];
    const btn = preview.querySelector("button[data-play-from]");
    const quote = preview.querySelector(".speaker-quote");
    const ps = styleOf(preview);
    const qs = styleOf(quote);
    const pBox = box(preview);
    const bBox = box(btn);
    const qBox = box(quote);
    const previewInnerLeft = pBox.x + (parseFloat(ps.borderLeftWidth) || 0)
      + (parseFloat(ps.paddingLeft) || 0);
    const previewInnerWidth = pBox.width
      - (parseFloat(ps.borderLeftWidth) || 0) - (parseFloat(ps.borderRightWidth) || 0)
      - (parseFloat(ps.paddingLeft) || 0) - (parseFloat(ps.paddingRight) || 0);

    const rawText = quote.textContent;
    const trimmed = rawText.trim();
    const firstWord = trimmed.split(/\s+/)[0];
    const startOffset = rawText.indexOf(firstWord);
    const textNode = quote.firstChild;
    const wordRange = doc.createRange();
    wordRange.setStart(textNode, startOffset);
    wordRange.setEnd(textNode, startOffset + firstWord.length);
    const wordBox = box(wordRange);
    const wordRects = [...wordRange.getClientRects()]
      .filter((r) => r.width > 0 && r.height > 0)
      .map((r) => ({
        x: r.x, y: r.y, width: r.width, height: r.height, right: r.right, bottom: r.bottom,
      }));
    const fullTextWidth = measureInQuoteFont(doc, quote, trimmed);
    const ellipsisWidth = measureInQuoteFont(doc, quote, "\u2026");
    const isCut = fullTextWidth > qBox.width + 0.5 || quote.scrollWidth > quote.clientWidth + 0.5;
    const lh = parseFloat(qs.lineHeight) || 24;

    return {
      overflow: root.scrollWidth - root.clientWidth,
      scrollbar: win.innerWidth - root.clientWidth,
      hasVerticalScroll: root.scrollHeight > win.innerHeight,
      rootOverflowX: styleOf(root).overflowX,
      transcriptOpen: doc.getElementById("apoio-transcricao").open,
      btnText: btn.textContent.trim(),
      btnIcon: btn.querySelector("svg.ui-icon use")?.getAttribute("href"),
      playFrom: btn.dataset.playFrom,
      btnBox: bBox,
      previewBox: pBox,
      previewInnerLeft,
      previewInnerWidth,
      quoteBox: qBox,
      quoteText: trimmed,
      firstWord,
      fontSize: qs.fontSize,
      nowrap: qs.whiteSpace === "nowrap",
      ellipsis: qs.textOverflow === "ellipsis",
      overflowX: qs.overflowX === "hidden",
      oneLine: qBox.height > 0 && qBox.height <= lh * 1.5,
      fullTextWidth,
      ellipsisWidth,
      isCut,
      wordBox,
      wordRects,
    };
  };

  const initialDisabled = submit().disabled;
  const initialButtons = labelsOf();
  const speakerStates = [];
  for (let idx = 0; idx < 3; idx += 1) {
    previews()[idx].scrollIntoView({block: "center"});
    await settle(doc);
    const before = measureSpeaker(idx);

    playButtons()[idx].click();
    await waitFor(
      () => playButtons()[idx].textContent.trim() === "Pausar"
        && playButtons().every((b, j) => j === idx || b.textContent.trim() === "Ouvir"),
      `falante ${idx + 1} tocando`,
    );
    await settle(doc);
    const playing = measureSpeaker(idx);

    playButtons()[idx].click();
    await waitFor(
      () => playButtons()[idx].textContent.trim() === "Ouvir",
      `falante ${idx + 1} pausado`,
    );
    await settle(doc);
    const paused = measureSpeaker(idx);
    speakerStates.push({before, playing, paused});
  }

  // Troca direta entre falantes sem pausar antes (1 -> 2 -> 3 -> pausa).
  playButtons()[0].click();
  await waitFor(() => playButtons()[0].textContent.trim() === "Pausar", "troca 1");
  const playingFirst = labelsOf();
  playButtons()[1].click();
  await waitFor(
    () => playButtons()[1].textContent.trim() === "Pausar"
      && playButtons()[0].textContent.trim() === "Ouvir",
    "troca 2",
  );
  const playingSecond = labelsOf();
  playButtons()[2].click();
  await waitFor(
    () => playButtons()[2].textContent.trim() === "Pausar"
      && playButtons()[1].textContent.trim() === "Ouvir",
    "troca 3",
  );
  const playingThird = labelsOf();
  playButtons()[2].click();
  await waitFor(() => playButtons()[2].textContent.trim() === "Ouvir", "pausa final");
  const afterPause = labelsOf();

  const entry = {
    width,
    height,
    clientWidth: doc.documentElement.clientWidth,
    overflow: doc.documentElement.scrollWidth - doc.documentElement.clientWidth,
    initialDisabled,
    initialButtons,
    speakerStates,
    playingFirst,
    playingSecond,
    playingThird,
    afterPause,
    transcriptClosedAtEnd: !doc.getElementById("apoio-transcricao").open,
  };

  if (FULL_FLOW_WIDTHS.has(width)) {
    const firstInput = inputs()[0];
    const originalFirst = firstInput.value;
    firstInput.value = "Helena Costa";
    firstInput.dispatchEvent(new win.Event("input", {bubbles: true}));
    const activeAfterEdit = !submit().disabled;

    firstInput.value = `  ${originalFirst}  `;
    firstInput.dispatchEvent(new win.Event("input", {bubbles: true}));
    const disabledWhenReverted = submit().disabled;

    firstInput.value = "Helena Costa";
    firstInput.dispatchEvent(new win.Event("input", {bubbles: true}));
    const activeAgain = !submit().disabled;

    const realFetch = win.fetch.bind(win);
    win.fetch = (input, init) => (String(input.url || input).includes("/api/v1/health")
      ? Promise.reject(new win.TypeError("Failed to fetch"))
      : realFetch(input, init));
    win.dispatchEvent(new win.Event("offline"));
    await waitFor(() => !doc.getElementById("offline-banner").hidden, "banner offline");
    const disabledOffline = submit().disabled;

    win.fetch = realFetch;
    doc.getElementById("btn-retry-connection").click();
    await waitFor(() => doc.getElementById("offline-banner").hidden, "reconectado");
    await waitFor(
      () => !participants.isConnected
        && inputs()[0]?.value === "Helena Costa"
        && !submit().disabled,
      "nome e botão restaurados após reconexão",
    );
    const afterReconnect = {
      participantsOpen: doc.getElementById("apoio-participantes").open,
      transcriptOpen: doc.getElementById("apoio-transcricao").open,
      typedValue: inputs()[0].value,
      submitEnabled: !submit().disabled,
    };

    const newNames = ["Helena Costa", "Marcos Lima", "Sofia Alves"];
    inputs().forEach((input, idx) => {
      input.value = newNames[idx];
      input.dispatchEvent(new win.Event("input", {bubbles: true}));
    });
    const transcriptClosedBeforeSave = !doc.getElementById("apoio-transcricao").open;
    const beforeSave = form();
    submit().click();
    await waitFor(
      async () => (await apiRequests()).some(
        (req) => req.method === "PATCH" && req.path.endsWith("/speakers"),
      ),
      "PATCH /speakers",
    );
    await waitFor(
      () => !beforeSave.isConnected && inputs()[2]?.value === "Sofia Alves" && submit().disabled,
      "salvo e botão desativado de novo",
    );
    await settle(doc);

    Object.assign(entry, {
      activeAfterEdit,
      disabledWhenReverted,
      activeAgain,
      disabledOffline,
      afterReconnect,
      transcriptClosedBeforeSave,
      transcriptClosedAtEnd: !doc.getElementById("apoio-transcricao").open,
      savedValues: inputs().map((input) => input.value),
      disabledAfterSave: submit().disabled,
      minutesOwners: doc.querySelector(".minutes").textContent,
    });
  }

  out[`${width}x${height}`] = entry;
}
return out;
"""
    with browser_harness(browser) as harness:
        harness.api.audio = silent_wav(120, rate=4000)
        result = run(
            harness,
            script.replace("__MEETING__", json.dumps(meeting)),
            timeout=180,
            extra_flags=(REDUCE_MOTION,),
        )

    assert not result.get("missingSpeakerPreview"), result
    expected_sentences = list(visual_data.SENTENCES[:3])
    expected_words = ("Vamos", "Pode", "A")
    expected_keys = ("195x422", "319x640", "320x640", "375x812", "640x400", "1265x800")
    assert tuple(result.keys()) == expected_keys, tuple(result.keys())

    failures: list[str] = []
    for key in expected_keys:
        row = result[key]
        width = row["width"]
        assert row["overflow"] <= 0, (key, row)
        assert row["initialDisabled"], (key, row)
        assert [b["playFrom"] for b in row["initialButtons"]] == ["0", "30", "60"], (key, row)
        for idx, states in enumerate(row["speakerStates"]):
            failures.extend(_speaker_preview_failures(
                f"{key} spk{idx + 1} before", width, idx,
                expected_sentences[idx], expected_words[idx], "Ouvir", "#i-tocar",
                states["before"],
            ))
            failures.extend(_speaker_preview_failures(
                f"{key} spk{idx + 1} playing", width, idx,
                expected_sentences[idx], expected_words[idx], "Pausar", "#i-pausar",
                states["playing"],
            ))
            failures.extend(_speaker_preview_failures(
                f"{key} spk{idx + 1} paused", width, idx,
                expected_sentences[idx], expected_words[idx], "Ouvir", "#i-tocar",
                states["paused"],
            ))
        assert [b["text"] for b in row["playingFirst"]] == ["Pausar", "Ouvir", "Ouvir"], (key, row)
        assert row["playingFirst"][0]["icon"] == "#i-pausar", (key, row)
        assert [b["text"] for b in row["playingSecond"]] == ["Ouvir", "Pausar", "Ouvir"], (key, row)
        assert [b["text"] for b in row["playingThird"]] == ["Ouvir", "Ouvir", "Pausar"], (key, row)
        assert [b["text"] for b in row["afterPause"]] == ["Ouvir", "Ouvir", "Ouvir"], (key, row)
        assert row["transcriptClosedAtEnd"], (key, row)

    for key in ("195x422", "375x812", "1265x800"):
        row = result[key]
        assert row["activeAfterEdit"] and row["disabledWhenReverted"] and row["activeAgain"], row
        assert row["disabledOffline"], row
        assert row["afterReconnect"] == {
            "participantsOpen": True,
            "transcriptOpen": False,
            "typedValue": "Helena Costa",
            "submitEnabled": True,
        }, (key, row["afterReconnect"])
        assert row["transcriptClosedBeforeSave"] and row["transcriptClosedAtEnd"], (key, row)
        assert row["savedValues"] == ["Helena Costa", "Marcos Lima", "Sofia Alves"], (key, row)
        assert row["disabledAfterSave"], (key, row)
        for renamed in ("Helena Costa", "Marcos Lima", "Sofia Alves"):
            assert f"Responsável: {renamed}" in row["minutesOwners"], (key, renamed)
    assert not failures, "\n".join(failures)


CAPTURE_V15 = r"""
const win = await openApp("#/gravar", {width: 375, height: 667});
const doc = appDocument();
const byId = id => doc.getElementById(id);
const record = await waitFor(() => !byId("btn-record").disabled && byId("btn-record"), "gravar");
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

"""

@pytest.mark.parametrize("ai", [False, True])
def test_consent_order_height_and_lock(browser: Path, ai: bool) -> None:
    from tests.integration.test_frontend_ai_minutes_browser import ai_health

    health = ai_health("claude" if ai else None)
    setup = f"await configure({{health: {json.dumps(health)}}});\n"
    port = _free_port()
    with browser_harness(browser) as harness:
        keyboard = _Keyboard(harness, port)
        keyboard.start()
        try:
            result = run(harness, setup + CAPTURE_V15 + r"""
record.click();
const dialog = byId("consent-dialog");
await waitFor(() => dialog.open, "aviso");
const check = byId("consent-check");
const cancel = byId("consent-cancel");
const start = byId("consent-start");
const checkHint = byId("consent-check-hint");
const outer = byId("consent-advanced-options").parentElement.closest("details");
const summary = outer.querySelector(":scope > summary");
const readArrow = () => {
  const arrow = summary.querySelector(":scope > svg.ui-icon");
  if (!arrow) return null;
  const a = box(arrow), s = box(summary), css = styleOf(arrow);
  return {visible: arrow.checkVisibility({visibilityProperty: true}),
    href: arrow.querySelector("use")?.getAttribute("href"),
    hidden: arrow.getAttribute("aria-hidden"), focusable: arrow.getAttribute("focusable"),
    width: a.width, height: a.height, last: summary.lastElementChild === arrow,
    rightGap: s.right - a.right - parseFloat(styleOf(summary).paddingRight),
    transform: css.transform};
};
const order = [byId("consent-text"), byId("consent-ai-notice"), check, outer, cancel, start,
  checkHint];
const ordered = order.slice(1).every((node,i) =>
  node && (order[i].compareDocumentPosition(node) & 4));
const row = dialog.querySelector(".dialog-actions > .btn-row");
const hintAfterRow = checkHint.previousElementSibling === row;
await waitFor(() => byId("consent-ai-notice").checkVisibility() === true, "linha IA");
const hint = start.getAttribute("aria-describedby");
const focused = doc.activeElement === check;
const enter = new Promise(resolve => doc.addEventListener("keyup", e => resolve(e.isTrusted),
  {once:true}));
await step("tecla:Enter:1");
const trusted = await enter;
await settle(doc);
start.click();
byId("consent-form").requestSubmit();
const result = {ordered, hintAfterRow, closed: outer && !outer.open, arrowClosed: readArrow(),
  focused, trusted, height: dialog.getBoundingClientRect().height,
  locked: start.disabled && dialog.open,
  visible: [check,start].every(node => {
    const r = node.getBoundingClientRect();
    return r.top >= 0 && r.bottom <= win.innerHeight &&
      node.contains(doc.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
  }), mic: mic.length, hint};
check.click();
result.hintGone = checkHint.hidden &&
  !(start.getAttribute("aria-describedby") || "").includes("consent-check-hint");
summary.click();
await waitFor(() => outer.open, "detalhes abertos");
const arrowNode = summary.querySelector(":scope > svg.ui-icon");
if (arrowNode) {
  await Promise.allSettled(arrowNode.getAnimations().map(item => item.finished));
}
await settle(doc);
result.opened = outer.open;
result.arrowOpened = readArrow();
summary.click();
await waitFor(() => !outer.open, "detalhes fechados");
return result;
""".replace("__AI__", json.dumps(ai)), extra_flags=(f"--remote-debugging-port={port}",))
        finally:
            harness.done.set()
            keyboard.join(timeout=10)
    assert keyboard.error is None and keyboard.sent == ["Enter"]
    assert result["trusted"] and result["visible"] and result["hintGone"], result
    assert result["ordered"] and result["hintAfterRow"] and result["closed"], result
    assert result["focused"] and result["opened"], result
    for state in (result["arrowClosed"], result["arrowOpened"]):
        assert state is not None and state["visible"], result
        assert state["href"] == "#i-seta" and state["hidden"] == "true", state
        assert state["focusable"] == "false" and state["last"], state
        assert (state["width"], state["height"]) == (20, 20), state
        assert abs(state["rightGap"]) < 1, state
    assert result["arrowClosed"]["transform"] == "none", result["arrowClosed"]
    assert result["arrowOpened"]["transform"] in (ROTATED, "matrix(0, 1, -1, 0, 0, 0)"), result
    if not ai:
        # D14.6: linha "Sem IA conectada..." também aparece sem IA (538px < 812px).
        assert result["height"] <= 560, result
    assert result["locked"] and result["mic"] == 0, result
    assert "consent-check-hint" in result["hint"].split()


def test_recording_block_is_opaque_and_steady(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, CAPTURE_V15 + r"""
record.click();
await waitFor(() => byId("consent-dialog").open, "aviso");
byId("consent-check").click();
await waitFor(() => !byId("consent-start").disabled, "liberado");
byId("consent-start").click();
await waitFor(() => !byId("btn-stop").hidden, "gravando");
const css = node => win.getComputedStyle(node);
const tile = css(doc.querySelector(".capture-tile"));
const timer = css(byId("rec-timer"));
const indicator = byId("rec-indicator");
const rect = id => byId(id).getBoundingClientRect();
const gap = rect("btn-discard").top - Math.max(rect("btn-stop").bottom, rect("btn-pause").bottom);
const pulse = win.getComputedStyle(indicator, "::before");
const recording = indicator.textContent;
byId("btn-pause").click();
const dot = win.getComputedStyle(indicator, "::before");
const snapshot = {dot: dot.content !== "none" && parseFloat(dot.width) > 0,
  color: tile.backgroundColor, radius: tile.borderTopLeftRadius,
  size: timer.fontSize, numeric: timer.fontVariantNumeric, gap, recording,
  paused: indicator.textContent, animation: pulse.animationDuration, mic: mic.length};
byId("btn-discard").click();
doc.querySelector("#confirm-dialog [data-confirm-ok]").click();
await waitFor(() => !record.hidden, "descartada");
record.click();
await waitFor(() => byId("consent-dialog").open, "novo aviso");
byId("consent-check").click();
await waitFor(() => !byId("consent-start").disabled, "consentimento");
byId("consent-start").click();
await waitFor(() => !byId("btn-stop").hidden, "segunda gravação");
byId("btn-stop").click();
await waitFor(async () => (await apiRequests()).some(r =>
  r.method === "POST" && r.path === "/meetings"), "envio");
return snapshot;
""", extra_flags=(REDUCE_MOTION,))
    assert (result["radius"], result["size"]) == ("32px", "56px"), result
    assert result["color"] == "rgb(7, 8, 10)" and result["numeric"] == "tabular-nums"
    assert result["dot"] and result["gap"] >= 24 and result["mic"] == 1
    assert "Gravando" in result["recording"] and "Pausad" in result["paused"]
    assert float(result["animation"].removesuffix("s")) <= 0.00001


@pytest.mark.parametrize("width", [320, 375, 1265])
def test_import_without_file_shows_no_fields(browser: Path, width: int) -> None:
    from tests.integration.test_frontend_ai_minutes_browser import ai_health

    setup = f"await configure({{health:{json.dumps(ai_health('claude'))}}});"
    with browser_harness(browser) as harness:
        result = run(harness, setup + r"""
const win = await openApp("#/gravar", {width: __WIDTH__, height: 667});
const doc = appDocument();
const byId = id => doc.getElementById(id);
const fields = ["import-title","import-speakers","import-advanced-options","btn-import"];
const visible = () => fields.filter(id => byId(id).checkVisibility());
await waitFor(() => byId("import-ai-notice").checkVisibility(), "aviso IA sem arquivo");
const before = visible();
function choose(name) {
  const transfer = new win.DataTransfer();
  transfer.items.add(new win.File(["teste"], name, {type: "audio/wav"}));
  byId("import-file").files = transfer.files;
  byId("import-file").dispatchEvent(new win.Event("change", {bubbles:true}));
}
choose("um.wav");
const after = visible();
byId("import-title").value = "Reunião fictícia";
const speakers = doc.querySelector('#import-speakers input[value="2"]');
speakers.click();
choose("dois.wav");
const snapshot = {before, after, title: byId("import-title").value, speakers: speakers.checked,
  file: byId("import-file-name").textContent, ready: !byId("btn-import").disabled};
byId("btn-import").click();
await waitFor(async () => (await apiRequests()).some(r =>
  r.method === "POST" && r.path === "/meetings"), "envio em um clique");
return snapshot;
""".replace("__WIDTH__", str(width)))
    assert result["before"] == [] and len(result["after"]) == 4, result
    assert result["title"] == "Reunião fictícia" and result["speakers"]
    assert "dois.wav" in result["file"] and result["ready"]


# --- V16: conexão, pareamento e aviso sem conexão (DC-21, DC-22, DC-25) -------------------------

CONNECTION_PLAIN_JS = r"""
const out = [];
for (const [width, height] of [[375, 812], [1265, 800]]) {
  await step("conexão:" + width);
  await configure({meetings: []});
  const win = await openApp("#/privacidade", {width, height});
  const doc = appDocument();
  const byId = id => doc.getElementById(id);
  const opener = await waitFor(() => {
    const node = byId("btn-privacy-connection");
    return node && node.checkVisibility({visibilityProperty: true}) ? node : null;
  }, "abrir conexão " + width);
  opener.focus();
  opener.click();
  const dialog = byId("connection-dialog");
  await waitFor(() => dialog.open, "diálogo de conexão " + width);
  await settle(doc);
  const url = byId("connection-url");
  const save = byId("connection-save");
  const cancel = byId("connection-cancel");
  const reset = byId("connection-reset");
  const hint = byId("connection-hint");
  const current = byId("connection-current");
  const button = (node) => {
    const css = styleOf(node);
    return {
      text: node.innerText.trim(),
      height: box(node).height,
      background: css.backgroundColor,
      color: css.color,
      borderWidth: css.borderTopWidth,
      borderStyle: css.borderTopStyle,
      decoration: css.textDecorationLine,
    };
  };
  const read = () => ({
    heading: byId("connection-heading").innerText.trim(),
    currentLabel: current.previousElementSibling.innerText.trim(),
    current: current.innerText.trim(),
    hint: hint.innerText.trim(),
    placeholder: url.placeholder,
    describedBy: url.getAttribute("aria-describedby"),
    save: button(save), cancel: button(cancel), reset: button(reset),
    primary: save.classList.contains("btn-primary"),
    secondary: cancel.classList.contains("btn-secondary"),
    tertiary: reset.classList.contains("btn-tertiary"),
    focus: doc.activeElement === url,
    text: dialog.innerText.replace(/\s+/g, " ").trim(),
  });
  const opened = read();
  save.click();
  const empty = {
    status: byId("connection-status").innerText.trim(),
    invalid: url.getAttribute("aria-invalid"),
    focus: doc.activeElement === url,
    open: dialog.open,
    text: dialog.innerText.replace(/\s+/g, " ").trim(),
  };
  url.value = "nao-e-endereco";
  save.click();
  const invalid = {
    status: byId("connection-status").innerText.trim(),
    invalid: url.getAttribute("aria-invalid"),
    focus: doc.activeElement === url,
    open: dialog.open,
    text: dialog.innerText.replace(/\s+/g, " ").trim(),
  };
  out.push({width, opened, empty, invalid});
  cancel.click();
  await waitFor(() => !dialog.open, "fechar conexão " + width);
}
return out;
"""


def test_connection_dialog_uses_plain_words(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, CONNECTION_PLAIN_JS, extra_flags=(REDUCE_MOTION,))
    assert [item["width"] for item in result] == [375, 1265]
    forbidden = ("origem", "tailnet", "tailscale", "parear", "pareamento", "terminal", "docs/")
    for item in result:
        where = item["width"]
        opened = item["opened"]
        assert opened["heading"] == "Conexão com o PC", where
        assert opened["currentLabel"] == "Servidor em uso", where
        assert opened["current"] == "este computador (padrão)", where
        assert opened["hint"] == (
            "Só preencha se o app foi aberto por outro endereço. "
            "Copie o endereço mostrado no PC."
        ), where
        assert opened["placeholder"] == "https://endereco-do-pc", where
        assert opened["describedBy"].split() == ["connection-hint", "connection-status"], where
        assert (
            opened["focus"] and opened["primary"] and opened["secondary"]
            and opened["tertiary"]
        ), (where, opened)
        assert opened["save"]["text"] == "Testar e salvar", where
        assert opened["cancel"]["text"] == "Fechar", where
        assert opened["reset"]["text"] == "Voltar ao padrão", where
        assert abs(opened["save"]["height"] - 56) <= 0.5, (where, opened["save"])
        assert abs(opened["cancel"]["height"] - 48) <= 0.5, (where, opened["cancel"])
        assert abs(opened["reset"]["height"] - 44) <= 0.5, (where, opened["reset"])
        assert opened["save"]["background"] == "rgb(15, 17, 19)", (where, opened["save"])
        for name in ("cancel", "reset"):
            assert opened[name]["background"] in ("rgba(0, 0, 0, 0)", "transparent"), (
                where, opened[name],
            )
        assert opened["cancel"]["borderWidth"] == "1px", (where, opened["cancel"])
        assert opened["cancel"]["borderStyle"] == "solid", (where, opened["cancel"])
        assert opened["reset"]["borderWidth"] == "0px", (where, opened["reset"])
        assert "underline" in opened["reset"]["decoration"], (where, opened["reset"])
        assert opened["cancel"]["background"] != opened["save"]["background"], where
        for text in (opened["text"], item["empty"]["text"], item["invalid"]["text"]):
            lowered = text.lower()
            for word in forbidden:
                assert word not in lowered, (where, word, text)
        assert item["empty"]["status"] == (
            "Informe o endereço do PC ou use “Voltar ao padrão”."
        ), where
        assert item["empty"]["invalid"] == "true" and item["empty"]["focus"], where
        assert item["empty"]["open"], where
        assert item["invalid"]["status"] == (
            "Informe uma URL http:// ou https:// válida, sem usuário, senha ou caminho adicional."
        ), where
        assert item["invalid"]["invalid"] == "true" and item["invalid"]["focus"], where
        assert item["invalid"]["open"], where


PAIRING_DIALOG_JS = r"""
const MEETING = __MEETING__;
await configure({meetings: [MEETING]});
const width = 375, height = 812;
const win = await openApp("#/historico", {width, height});
const doc = appDocument();
const byId = id => doc.getElementById(id);
const search = await waitFor(() => doc.querySelector('#history-search button[type="submit"]'),
  "busca");
await waitFor(async () => (await apiRequests()).some(item => item.path === "/meetings"),
  "lista carregada");
await sleep(150);
const failure = {meetings: [MEETING], pair_secret: "654321",
  failures: [{method: "GET", path: "/meetings", status: 401, code: "unauthorized",
    message: "Pareie o aparelho."}]};
await configure(failure);
search.focus();
search.click();
const dialog = byId("pair-dialog");
await waitFor(() => dialog.open, "diálogo de pareamento");
await settle(doc);
const token = byId("pair-token");
const error = byId("pair-error");
const toggle = byId("pair-toggle");
const submit = byId("pair-submit");
const announcer = byId("announcer");
const fresh = () => ({
  pressed: toggle.getAttribute("aria-pressed"),
  toggleText: toggle.innerText.trim(),
  type: token.type,
});
const opened = {
  heading: byId("pair-heading").innerText.trim(),
  text: byId("pair-text").innerText.trim(),
  label: doc.querySelector('label[for="pair-token"]').innerText.trim(),
  describedBy: token.getAttribute("aria-describedby"),
  toggleControls: toggle.getAttribute("aria-controls"),
  submit: submit.innerText.trim(),
  cancel: byId("pair-cancel").innerText.trim(),
  errorEmpty: error.innerText.trim() === "",
  errorAfterField: token.nextElementSibling === error,
  dialogText: dialog.innerText.replace(/\s+/g, " ").trim(),
  ...fresh(),
};
toggle.click();
const revealed = fresh();
toggle.click();
const hiddenAgain = fresh();
toggle.click();
const revealedAgain = fresh();
const beforeCancel = { ...fresh(), value: token.value };
byId("pair-cancel").click();
await waitFor(() => !dialog.open, "cancelar pareamento");
search.focus();
search.click();
await waitFor(() => dialog.open, "reabrir pareamento");
await settle(doc);
const reopened = { ...fresh(), value: token.value, open: dialog.open,
  focus: doc.activeElement === token };
token.value = "";
submit.click();
await waitFor(() => error.innerText.trim().startsWith("Digite o código"), "erro de campo vazio");
await settle(doc);
const empty = {
  text: error.innerText.trim(),
  belowField: box(error).y >= box(token).bottom - 0.5,
  adjacent: token.nextElementSibling === error,
  describedBy: token.getAttribute("aria-describedby"),
  visible: error.checkVisibility({visibilityProperty: true}),
  open: dialog.open,
  focus: doc.activeElement === token,
  dialogText: dialog.innerText.replace(/\s+/g, " ").trim(),
  ...fresh(),
};
token.value = "000000";
submit.click();
await waitFor(() => error.innerText.trim().startsWith("Código incorreto."), "erro de código");
await settle(doc);
const wrong = {
  text: error.innerText.trim(),
  belowField: box(error).y >= box(token).bottom - 0.5,
  adjacent: token.nextElementSibling === error,
  describedBy: token.getAttribute("aria-describedby"),
  visible: error.checkVisibility({visibilityProperty: true}),
  background: styleOf(error).backgroundColor,
  height: box(error).height,
  open: dialog.open,
  dialogText: dialog.innerText.replace(/\s+/g, " ").trim(),
  ...fresh(),
};
token.value = "654321";
submit.click();
await waitFor(() => !dialog.open, "conexão concluída");
await waitFor(() => announcer.innerText.trim() === "Aparelho conectado ao PC.", "anúncio");
await settle(doc);
const pairCalls = (await apiRequests()).filter(item => item.path === "/auth/pair");
const stored = [];
for (let index = 0; index < win.localStorage.length; index += 1) {
  const key = win.localStorage.key(index);
  stored.push([key, win.localStorage.getItem(key)]);
}
const done = {
  closed: !dialog.open,
  spoken: announcer.innerText.trim(),
  href: win.location.href,
  hash: win.location.hash,
  stored,
  pairCalls,
};
const privacyAccessText = doc.querySelector("#mobile-access-heading + p")
  .textContent.replace(/\s+/g, " ").trim();
await step("aviso: aparelho ainda não conectado");
await configure({
  meetings: [MEETING],
  health: __HEALTH__,
  failures: [{method: "GET", path: "/meetings", status: 401, code: "unauthorized",
    message: "Pareie o aparelho."}],
});
await openApp("#/historico", {width, height});
const doc2 = appDocument();
const dialog2 = doc2.getElementById("pair-dialog");
await waitFor(() => dialog2.open, "diálogo após recusa");
await settle(doc2);
doc2.getElementById("pair-cancel").click();
const alert = doc2.getElementById("app-alert");
await waitFor(() => alert.innerText.trim().startsWith("Este aparelho ainda não foi conectado."),
  "aviso de aparelho ainda não conectado");
await settle(doc2);
const disconnected = {
  text: alert.innerText.trim(),
  visible: alert.checkVisibility({visibilityProperty: true}),
  dialogClosed: !dialog2.open,
};
return {opened, revealed, hiddenAgain, revealedAgain, beforeCancel, reopened, empty, wrong,
  done, privacyAccessText, disconnected};
"""


def test_pairing_dialog_explains_and_shows_the_code(browser: Path) -> None:
    health = {**default_health(), "auth_required": True}
    script = (
        PAIRING_DIALOG_JS
        .replace("__MEETING__", json.dumps(visual_data.curta()))
        .replace("__HEALTH__", json.dumps(health))
    )
    with browser_harness(browser) as harness:
        result = run(harness, script, extra_flags=(REDUCE_MOTION,))
    wrong_code, right_code = "000000", "654321"
    window_hint = "na janela em que você iniciou o Cras Atas"
    dialog_text = f"No PC, procure o código {window_hint}. Digite o código aqui."
    empty_text = f"Digite o código que aparece no PC, {window_hint}."
    wrong_text = f"Código incorreto. Confira o código que aparece no PC, {window_hint}."
    not_connected_text = (
        f"Este aparelho ainda não foi conectado. Use o código que aparece no PC, {window_hint}."
    )
    opened = result["opened"]
    assert opened["heading"] == "Conectar este celular", opened
    assert opened["text"] == dialog_text, opened
    assert opened["label"] == "Código", opened
    assert opened["describedBy"] == "pair-error", opened
    assert opened["toggleControls"] == "pair-token", opened
    assert opened["submit"] == "Conectar" and opened["cancel"] == "Cancelar", opened
    assert opened["errorEmpty"] and opened["errorAfterField"], opened
    assert (opened["pressed"], opened["toggleText"], opened["type"]) == (
        "false", "Mostrar código", "password",
    ), opened
    assert result["revealed"] == {"pressed": "true", "toggleText": "Esconder código",
                                 "type": "text"}, result["revealed"]
    assert result["hiddenAgain"] == {"pressed": "false", "toggleText": "Mostrar código",
                                    "type": "password"}, result["hiddenAgain"]
    assert result["revealedAgain"]["pressed"] == "true", result["revealedAgain"]
    assert result["beforeCancel"]["type"] == "text", result["beforeCancel"]
    assert result["reopened"] == {"pressed": "false", "toggleText": "Mostrar código",
                                 "type": "password", "value": "", "open": True,
                                 "focus": True}, result["reopened"]
    empty = result["empty"]
    assert empty["text"] == empty_text, empty
    assert empty["belowField"] and empty["adjacent"] and empty["visible"], empty
    assert empty["describedBy"] == "pair-error", empty
    assert empty["open"] and empty["focus"], empty
    assert (empty["pressed"], empty["toggleText"], empty["type"]) == (
        "false", "Mostrar código", "password",
    ), empty
    wrong = result["wrong"]
    assert wrong["text"] == wrong_text, wrong
    assert wrong["belowField"] and wrong["adjacent"] and wrong["visible"], wrong
    assert wrong["describedBy"] == "pair-error", wrong
    assert wrong["background"] == "rgb(242, 245, 247)" and wrong["height"] > 0, wrong
    assert wrong["open"], wrong
    assert wrong["pressed"] == "false" and wrong["type"] == "password", wrong
    disconnected = result["disconnected"]
    assert disconnected["text"] == not_connected_text, disconnected
    assert disconnected["visible"] and disconnected["dialogClosed"], disconnected
    forbidden = ("origem", "tailnet", "tailscale", "parear", "pareamento", "terminal",
                 "console", "prompt", "token", "script", "variável", "docs/")
    for text in (opened["dialogText"], empty["dialogText"], wrong["dialogText"],
                 disconnected["text"]):
        lowered = text.lower()
        for word in forbidden:
            assert word not in lowered, (word, text)
    assert result["privacyAccessText"] == (
        "Para usar no celular, abra o endereço do PC e conecte o aparelho com o QR code "
        f"ou com o código que aparece no PC, {window_hint}."
    ), result["privacyAccessText"]
    done = result["done"]
    assert done["closed"] and done["spoken"] == "Aparelho conectado ao PC.", done
    assert wrong_code not in done["href"] and right_code not in done["href"], done["href"]
    assert all(wrong_code not in value and right_code not in value
               for _, value in done["stored"]), done["stored"]
    assert all(wrong_code not in call["query"] and right_code not in call["query"]
               for call in done["pairCalls"]), done["pairCalls"]
    assert sorted(call["body"]["token"] for call in done["pairCalls"]) == sorted(
        [wrong_code, right_code]
    ), done["pairCalls"]


OFFLINE_BANNER_JS = r"""
const out = [];
for (const [width, height] of [[320, 640], [375, 812], [1265, 800]]) {
  await step("banner:" + width);
  await configure({meetings: []});
  const win = await openApp("#/gravar", {width, height});
  const doc = appDocument();
  const byId = id => doc.getElementById(id);
  await waitFor(() => !byId("btn-record").disabled, "gravar " + width);
  await waitFor(() => byId("health-status").innerText.includes("Conectado ao PC local"),
    "status " + width);
  await settle(doc);
  const banner = byId("offline-banner");
  const health = byId("health-status");
  const retry = byId("btn-retry-connection");
  const open = byId("btn-open-connection");
  const announcer = byId("announcer");
  const before = {hidden: banner.hidden, label: health.innerText.trim(),
    labelClass: health.className};
  const realFetch = win.fetch.bind(win);
  win.fetch = (input, init) => String(input.url || input).includes("/api/v1/health")
    ? Promise.reject(new win.TypeError("Failed to fetch")) : realFetch(input, init);
  win.dispatchEvent(new win.Event("offline"));
  await waitFor(() => !banner.hidden, "banner offline " + width);
  await settle(doc);
  retry.focus({focusVisible: true});
  await settle(doc);
  const rect = box(banner);
  const css = styleOf(banner);
  const icon = banner.querySelector(".offline-banner-message > svg.ui-icon");
  const use = icon && icon.querySelector("use");
  const retryBox = box(retry);
  const openBox = box(open);
  const focusStyle = styleOf(retry);
  const visibleInside = (node, nodeBox) => nodeBox.x >= rect.x - 0.5
    && nodeBox.right <= rect.right + 0.5 && nodeBox.y >= rect.y - 0.5
    && nodeBox.bottom <= rect.bottom + 0.5
    && node.checkVisibility({visibilityProperty: true});
  const offline = {
    role: banner.getAttribute("role"),
    height: rect.height,
    background: css.backgroundColor,
    opacity: css.opacity,
    backdropFilter: css.backdropFilter,
    text: banner.innerText.replace(/\s+/g, " ").trim(),
    icon: icon ? {
      href: use ? use.getAttribute("href") : null,
      hidden: icon.getAttribute("aria-hidden"),
      focusable: icon.getAttribute("focusable"),
      visible: visibleInside(icon, box(icon)),
      width: box(icon).width,
      height: box(icon).height,
    } : null,
    retry: {
      text: retry.innerText.trim(),
      primary: retry.classList.contains("btn-primary"),
      icon: retry.querySelector("use")?.getAttribute("href"),
      height: retryBox.height,
      width: retryBox.width,
      inside: visibleInside(retry, retryBox),
    },
    open: {
      text: open.innerText.trim(),
      tertiary: open.classList.contains("btn-tertiary"),
      haspopup: open.getAttribute("aria-haspopup"),
      background: styleOf(open).backgroundColor,
      height: openBox.height,
      width: openBox.width,
      inside: visibleInside(open, openBox),
    },
    label: health.innerText.trim(),
    labelClass: health.className,
    overflow: banner.scrollWidth > banner.clientWidth + 1,
    pageOverflow: doc.documentElement.scrollWidth > doc.documentElement.clientWidth,
    focus: {
      active: doc.activeElement === retry,
      visible: retry.matches(":focus-visible"),
      outlineWidth: focusStyle.outlineWidth,
      outlineStyle: focusStyle.outlineStyle,
      outlineColor: focusStyle.outlineColor,
      outlineOffset: focusStyle.outlineOffset,
    },
  };
  open.click();
  const connection = byId("connection-dialog");
  await waitFor(() => connection.open, "ajustar conexão " + width);
  const openedConnection = connection.open;
  byId("connection-cancel").click();
  await waitFor(() => !connection.open, "fechar conexão " + width);
  retry.click();
  await waitFor(() => announcer.innerText.trim() === "Ainda sem conexão com o PC local.",
    "aviso offline " + width);
  await waitFor(() => !retry.disabled, "tentar de novo liberado " + width);
  const stillOffline = {hidden: banner.hidden, label: health.innerText.trim()};
  win.fetch = realFetch;
  retry.click();
  await waitFor(() => banner.hidden, "reconectado " + width);
  await waitFor(() => health.innerText.trim().includes("Conectado ao PC local")
    && health.classList.contains("is-ok"), "etiqueta voltou " + width);
  await waitFor(() => !retry.disabled, "reconectado liberado " + width);
  out.push({width, before, offline, openedConnection, stillOffline,
    recovered: {hidden: banner.hidden, label: health.innerText.trim(),
      labelClass: health.className}});
}
return out;
"""


def test_offline_banner_is_compact_and_in_sync(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = run(harness, OFFLINE_BANNER_JS, extra_flags=(REDUCE_MOTION,))
    assert [item["width"] for item in result] == [320, 375, 1265]
    forbidden = ("origem", "tailnet", "tailscale", "parear", "pareamento", "terminal",
                 "docs/", "servidor")
    for item in result:
        where = item["width"]
        before = item["before"]
        assert before["hidden"] and "is-ok" in before["labelClass"], (where, before)
        assert before["label"].startswith("Conectado ao PC local"), (where, before)
        offline = item["offline"]
        assert offline["role"] == "alert", where
        assert offline["height"] <= 150, (where, offline["height"])
        assert offline["background"] == "rgb(242, 245, 247)", (where, offline["background"])
        assert offline["opacity"] == "1" and offline["backdropFilter"] == "none", (
            where, offline["opacity"], offline["backdropFilter"],
        )
        assert not offline["overflow"] and not offline["pageOverflow"], (where, offline)
        text = offline["text"]
        for phrase in ("Sem conexão com o PC",
                       "Veja se o PC está ligado e com o cras.atas aberto.",
                       "Tentar de novo", "Ajustar conexão"):
            assert phrase in text, (where, phrase, text)
        for word in forbidden:
            assert word not in text.lower(), (where, word, text)
        icon = offline["icon"]
        assert icon is not None and icon["href"] == "#i-aviso", (where, icon)
        assert icon["hidden"] == "true" and icon["focusable"] == "false", (where, icon)
        assert icon["visible"] and icon["width"] == 24 and icon["height"] == 24, (where, icon)
        retry = offline["retry"]
        assert retry["text"] == "Tentar de novo" and retry["primary"], (where, retry)
        assert retry["icon"] == "#i-seta" and retry["inside"], (where, retry)
        assert abs(retry["height"] - 44) <= 0.5 and retry["width"] > 0, (where, retry)
        open_button = offline["open"]
        assert open_button["text"] == "Ajustar conexão" and open_button["tertiary"], (
            where, open_button,
        )
        assert open_button["haspopup"] == "dialog" and open_button["inside"], (
            where, open_button,
        )
        assert open_button["background"] in ("rgba(0, 0, 0, 0)", "transparent"), (
            where, open_button,
        )
        assert abs(open_button["height"] - 44) <= 0.5 and open_button["width"] > 0, (
            where, open_button,
        )
        assert offline["label"] == "PC local inacessível. Verifique a conexão.", (
            where, offline["label"],
        )
        assert "is-error" in offline["labelClass"] and "is-ok" not in offline["labelClass"], (
            where, offline["labelClass"],
        )
        focus = offline["focus"]
        assert focus["active"] and focus["visible"], (where, focus)
        assert focus["outlineWidth"] == "2px" and focus["outlineStyle"] == "solid", (
            where, focus,
        )
        assert focus["outlineColor"] == "rgb(15, 17, 19)", (where, focus)
        assert focus["outlineOffset"] == "4px", (where, focus)
        assert item["openedConnection"], where
        assert item["stillOffline"] == {
            "hidden": False, "label": "PC local inacessível. Verifique a conexão.",
        }, (where, item["stillOffline"])
        recovered = item["recovered"]
        assert recovered["hidden"], (where, recovered)
        assert recovered["label"] == "Conectado ao PC local", (where, recovered)
        assert "is-ok" in recovered["labelClass"] and "is-error" not in recovered["labelClass"], (
            where, recovered,
        )


# V17: Ajustes e Privacidade, usando apenas respostas fictícias do servidor local.
def test_settings_has_three_sections(browser: Path) -> None:
    script = r"""
const doc = await openRoutes(375, 812);
await show("#/configuracoes", "view-configuracoes", () => true);
const sections = [...doc.querySelectorAll("#view-configuracoes > section")];
const names = sections.map(section => doc.getElementById(section.getAttribute("aria-labelledby"))
  .innerText);
const opener = sections[1].querySelector("button");
opener.focus();
opener.click();
const dialog = doc.getElementById("connection-dialog");
await waitFor(() => dialog.open, "conexão em Ajustes");
doc.getElementById("connection-cancel").click();
await waitFor(() => doc.activeElement === opener, "retorno a Ajustes");
await show(...ROUTES.at(-1));
const origin = doc.querySelector(".meeting-meta-compact + .minutes-origin");
return {names, origin: origin?.innerText, count: doc.querySelectorAll(".minutes-origin").length};
"""
    with browser_harness(browser) as harness:
        result = run(harness, V7_HELPERS_JS + nav_script(script))
    assert result["names"] == ["Aparência", "Conexão", "Ata com IA"]
    assert result["count"] == 1 and result["origin"].startswith("Gerada")


def test_ai_consent_is_opaque_and_starts_unchecked(browser: Path) -> None:
    script = r"""
await openApp("#/configuracoes", {width: 375, height: 812});
const doc = appDocument();
const byId = id => doc.getElementById(id);
const on = () => doc.querySelector('button[data-ai-action="on"][data-ai-provider="claude"]');
const result = [];
for (let i = 0; i < 2; i++) {
  (await waitFor(on, "ligar Claude")).click();
  await waitFor(() => byId("ai-consent-dialog").open, "aviso");
  const list = byId("ai-consent-items"), check = byId("ai-consent-training");
  result.push({checked: check.checked, disabled: byId("ai-consent-confirm").disabled,
    alpha: parseColor(styleOf(list).backgroundColor)[3],
    contrasts: [...list.querySelectorAll("li, a")].map(n => contrastOnExtremes(n, list))});
  check.click();
  byId("ai-consent-cancel").click();
}
return result;
"""
    with browser_harness(browser) as harness:
        result = run(harness, script)
    for opening in result:
        assert not opening["checked"] and opening["disabled"] and opening["alpha"] == 1
        assert opening["contrasts"] and all(
            min(pair.values()) >= 4.5 for pair in opening["contrasts"])


def test_privacy_opens_with_a_short_card(browser: Path) -> None:
    from tests.integration.browser_harness import default_health

    script = r"""
const health = __HEALTH__;
health.disk_free_mb = 374583;
await configure({health});
await openApp("#/privacidade", {width: 375, height: 812});
const doc = appDocument(), win = doc.defaultView;
const route = doc.getElementById("view-privacidade"), card = route.querySelector(".card");
const details = route.querySelector("details"), summary = details.querySelector("summary");
const dl = details.querySelector("dl"), result = [];
for (const [i, mode] of ["local_extractive","claude","chatgpt","openai_compatible",
  "local_extractive"].entries()) {
  health.minutes_provider = mode;
  health.external_llm_active = mode !== "local_extractive";
  health.version = "teste-" + i;
  await configure({health});
  doc.dispatchEvent(new Event("visibilitychange"));
  await waitFor(() => dl.lastElementChild?.textContent === health.version, "atualizar " + mode);
  win.scrollTo(0,0);
  await settle(doc);
  const closed = !details.open && !dl.checkVisibility();
  const text = card.innerText;
  const complete = box(card).y >= 0 && box(card).bottom <= box(navOf(doc)).y;
  summary.click();
  const rows = Object.fromEntries([...dl.querySelectorAll("dt")].map(dt => {
    const dd = dt.nextElementSibling;
    if (!dd.matches("dd") || !dd.checkVisibility()) throw Error(dt.innerText);
    return [dt.innerText, dd.innerText];
  }));
  summary.click();
  result.push({mode, closed, hiddenAgain: !dl.checkVisibility(), text, complete, rows,
    cards: route.querySelectorAll(":scope > .card").length, visibleText: route.innerText});
}
return result;
"""
    with browser_harness(browser) as harness:
        script = script.replace("__HEALTH__", json.dumps(default_health()))
        result = run(harness, nav_script(script))
    for row in result:
        assert row["cards"] == 5 and row["complete"] and row["closed"] and row["hiddenAgain"], row
        text, rows, mode = row["text"], row["rows"], row["mode"]
        assert "Suas reuniões ficam no seu PC." in text
        engine = rows["Gerador da ata"]
        assert engine not in row["visibleText"] and "Gerador da ata" not in row["visibleText"]
        assert rows["Espaço livre no PC"] == "366 GB livres"
        if mode == "local_extractive":
            assert engine == "Nenhum (sem IA conectada)"
            assert rows["Processamento"] == "100% local no seu PC"
            assert "nenhum áudio, transcrição ou ata é enviado" in text and "vai para" not in text
        else:
            assert "O áudio nunca sai do PC." in text
            assert "100% local no seu PC" not in rows.values()
            if mode == "openai_compatible":
                assert engine == "Serviço compatível com OpenAI configurado no PC"
                assert "o texto de cada reunião sai do PC" in text and "OpenAI" not in text
            else:
                providers = {"claude": ("Claude", "Anthropic"), "chatgpt": ("ChatGPT", "OpenAI")}
                name, company = providers[mode]
                assert engine.startswith(name + ",") and "vai para a " + company in text


def test_final_sweep_scroll_contrast_target_and_focus(browser: Path) -> None:
    from tests.integration.browser_harness import default_health

    script = r"""
const failures = [];
{
  const health = __HEALTH__;
  health.auth_required = true;
  await configure({health});
  await openApp("#/privacidade", {width:195,height:422});
  const doc = appDocument(), win = doc.defaultView;
  const button = doc.getElementById("btn-show-qr"), address = doc.getElementById("qr-base-url");
  await waitFor(() => button.checkVisibility() && !button.disabled, "QR na sessão conectada");
  await doc.fonts.ready;
  win.focus();
  const order = tabbables(doc.body);
  order[0].focus({focusVisible:true});
  for (const [i,node] of order.slice(1).entries()) {
    await step("tecla:Tab:qr"+i);
    await waitFor(() => doc.activeElement === node,"Tab para "+describe(node));
    await settle(doc);
    if (node !== button) continue;
    if (order[i] !== address) throw Error("ordem do endereço ao QR");
    break;
  }
  const r = button.getBoundingClientRect(), css = styleOf(button);
  const pad = parseFloat(css.outlineWidth) + parseFloat(css.outlineOffset);
  const right = r.right+pad, bottom = r.bottom+pad;
  if (doc.activeElement !== button || !button.matches(":focus-visible") ||
      css.outlineWidth !== "2px" || css.outlineOffset !== "4px" ||
      r.width < 44 || r.height < 56 || !doc.getElementById("qr-panel").hidden ||
      r.left-pad < 0 || r.top-pad < 0 || right > doc.documentElement.clientWidth ||
      bottom > win.innerHeight) throw Error("anel QR: "+JSON.stringify({r,bottom,right}));
  await step("anel QR inferior "+bottom);
}
function footerTarget(doc, link) {
  const visual = link.getBoundingClientRect(), win = doc.defaultView;
  const style = win.getComputedStyle(link,"::before");
  if (style.content !== "none" && (style.position !== "absolute" ||
      styleOf(link).position !== "relative" ||
      Math.abs(link.clientWidth-visual.width) > .5)) throw Error("referência do alvo");
  const height = style.content === "none" ? visual.height : parseFloat(style.height);
  const width = style.content === "none" ? visual.width : parseFloat(style.width);
  const bottom = visual.bottom - (parseFloat(style.bottom) || 0);
  const x = visual.left + (parseFloat(style.left) || 0), y = bottom-height;
  const area = new DOMRect(x,y,width,height);
  if (width < 44 || height < 44) throw Error("dimensão " + height);
  if (x < 0 || y < 0 || area.right > doc.documentElement.clientWidth || bottom > win.innerHeight)
    throw Error("fora da janela");
  const axis = (start,end) => {
    const points = [start+.5,end-.5];
    for (let v=start+.5;v<end-.5;v++) points.push(v);
    return points;
  };
  for (const px of axis(x,area.right)) for (const py of axis(y,bottom)) {
    const hit = doc.elementFromPoint(px,py);
    if (hit !== link) throw Error(hit?.id === "obstruction" ? "obstruído" : "recortado");
  }
  for (const [px,py] of [[x-1,y+1],[area.right+1,y+1],[x+1,y-1],[x+1,bottom+1]])
    if (doc.elementFromPoint(px,py) === link) throw Error("fora do alvo");
  for (const node of [...tabbables(doc.body),doc.getElementById("site-footer-text")]) {
    if (node === link) continue;
    const n = node.getBoundingClientRect();
    if (x < n.right && area.right > n.left && y < n.bottom && bottom > n.top)
      throw Error("sobreposição: " + describe(node));
  }
  return area;
}
async function end(doc) {
  await doc.fonts.ready;
  doc.defaultView.scrollTo(0,doc.documentElement.scrollHeight);
  await settle(doc);
  doc.defaultView.scrollTo(0,doc.documentElement.scrollHeight);
  await settle(doc);
}
for (const width of [769,1265]) for (const active of [false,true]) {
  const doc = await openRoutes(width,800);
  const health = __HEALTH__;
  health.minutes_provider = active ? "claude" : "local_extractive";
  health.external_llm_active = active;
  await configure({meetings:[...HISTORY,LONG],health});
  doc.dispatchEvent(new Event("visibilitychange"));
  const link = doc.querySelector(".site-footer-link");
  const footerText = doc.getElementById("site-footer-text");
  await waitFor(() => footerText.innerText.includes("Claude") === active,
    "estado do rodapé");
  for (const args of ROUTES) {
    await show(...args);
    await end(doc);
    footerTarget(doc,link);
    doc.defaultView.focus();
    link.focus({focusVisible:true});
    await settle(doc);
    footerTarget(doc,link);
    const v = link.getBoundingClientRect();
    if (styleOf(link).outlineWidth !== "2px" || styleOf(link).outlineOffset !== "4px"
        || v.bottom+6 > 800.5 || v.top-6 < 0) throw Error("anel cortado "+width+" "+args[0]);
    const footer = link.parentElement.getBoundingClientRect();
    if (footer.height !== 40 || v.y < footer.y-.5 || v.bottom > footer.bottom+.5)
      throw Error("caixa visual fora da linha");
    for (const x of [v.left-5,v.left+v.width/2,v.right+5])
      for (const y of [v.top-5,v.bottom+5]) {
        const hit = doc.elementFromPoint(x,y);
        if (!hit || !(hit === link || hit.contains(link))) throw Error("anel obstruído");
      }
    link.blur();
  }
}
for (const width of [320,375,768]) {
  const doc = await openRoutes(width,812), link = doc.querySelector(".site-footer-link");
  if (styleOf(link.parentElement).display !== "none" || box(link).height || tabbables(doc.body)
      .includes(link)) throw Error("rodapé móvel");
}
for (const [change,cause] of [["content:none","dimensão 39"],["height:43px","dimensão 43"],
    ["clip-path:inset(2px 0 0)","recortado"],["obstruction","obstruído"]]) {
  const doc = await openRoutes(1265,800), link = doc.querySelector(".site-footer-link");
  await end(doc);
  const area = footerTarget(doc,link);
  if (change === "obstruction") {
    const cover = doc.createElement("button");
    cover.id = change;
    cover.style.cssText = "position:fixed;z-index:100;left:"+area.x+"px;top:"+area.y+"px";
    doc.body.append(cover);
  } else {
    const css = doc.createElement("style");
    css.textContent = ".site-footer-link::before{"+change+" !important}";
    doc.head.append(css);
  }
  await settle(doc);
  let reason;
  try { footerTarget(doc,link); } catch(e) { reason = e.message; }
  if (reason !== cause) throw Error(change + ": " + reason);
}
const doc = await openRoutes(1265,800), link = doc.querySelector(".site-footer-link");
for (const fx of [0,.5,1]) for (const fy of [0,.5,1]) {
  await show(...ROUTES[0]);
  await end(doc);
  const r = footerTarget(doc,link), frame = doc.defaultView.frameElement;
  const x = box(frame).x + frame.clientLeft + r.x + .5 + fx*(r.width-1);
  const y = box(frame).y + frame.clientTop + r.y + .5 + fy*(r.height-1);
  await step("clique:rodape:0:"+x+":"+y);
  await waitFor(() => doc.defaultView.location.hash === "#/privacidade" &&
    !doc.getElementById("view-privacidade").hidden,"clique no rodapé");
}
await show(...ROUTES[0]);
const prior = tabbables(doc.body).at(-2);
prior.focus();
for (const [key,node] of [["Tab",link],["ShiftTab",prior],["Tab",link]]) {
  await step("tecla:"+key+":"+Math.random());
  await waitFor(() => doc.activeElement === node,"foco "+key);
}
await step("tecla:Enter:abrir");
await waitFor(() => !doc.getElementById("view-privacidade").hidden,"Enter");

for (const [width,height] of __SIZES__) {
  const doc = await openRoutes(width,height);
  for (const [route,view,ready] of ROUTES) {
    await show(route,view,ready);
    const fail = detail => failures.push([width,height,route,detail]);
    if (doc.documentElement.scrollWidth > doc.documentElement.clientWidth) fail("rolagem lateral");
    const controls = tabbables(doc.body);
    for (const node of controls) {
      if (node.matches(".site-footer-link")) await end(doc);
      const hit = node.matches(".site-footer-link") ? footerTarget(doc,node)
        : box(node.closest("label") || node);
      const minimum = node.matches(".btn-primary") && !node.closest(
        ".editor-sticky-bar, #history-search") && !(width <= 768 &&
        node.matches('.delivery-actions-bar[data-native-share="true"] .delivery-copy')) ? 56 : 44;
      if (hit.width < 44 || hit.height < minimum) fail(["alvo",describe(node),hit]);
      node.focus({focusVisible:true});
      await settle(doc);
      const focus = focusState(node);
      if (!focus.inside || focus.covered || doc.activeElement !== node ||
          styleOf(node).outlineWidth !== "2px") fail(["foco",describe(node),focus]);
    }
    for (const node of doc.querySelectorAll("#" + view + " h2, #" + view + " h3, nav a")) {
      if (!node.checkVisibility()) continue;
      const ratio = contrastOnExtremes(node);
      if (Math.min(ratio.black,ratio.white) < 4.5) fail(["contraste",describe(node),ratio]);
    }
  }
}
return failures;
"""
    port = _free_port()
    script = script.replace("__HEALTH__", json.dumps(default_health()))
    script = script.replace("__SIZES__", json.dumps(WINDOWS))
    with browser_harness(browser) as harness, pytest.MonkeyPatch.context() as patch:
        patch.setitem(DEVTOOLS_KEYS, "ShiftTab", {**DEVTOOLS_KEYS["Tab"], "modifiers": 8})
        pointer = _RealInput(harness, port)
        pointer.start()
        try:
            result = run(harness, V7_HELPERS_JS + nav_script(script), timeout=300,
                         extra_flags=(REDUCE_MOTION, f"--remote-debugging-port={port}"))
        finally:
            harness.done.set()
            pointer.join(timeout=10)
        assert pointer.error is None
    assert result == [], result


# --- V18: .time-link compacto no desktop e título único em falha (DC-10, DC-29, DC-34) ----------


def test_v18_compact_time_links_and_single_failed_title(browser: Path) -> None:
    completed_script = READY_MEETING_JS + r"""
const {doc} = await ready(__CASE__, 1265, true);
const topicSection = [...doc.querySelectorAll(".minutes section")]
  .find((section) => section.querySelector("h3")?.textContent.includes("Tópicos e decisões"));
const topicButtons = topicSection ? [...topicSection.querySelectorAll("button.time-link")] : [];
const transcriptButtons = [...doc.querySelectorAll("#transcricao button.time-link")];
const measure = (btn) => {
  const rect = box(btn);
  return {
    text: btn.textContent.trim(),
    parentText: btn.parentElement ? btn.parentElement.textContent.trim() : "",
    width: rect.width,
    height: rect.height,
  };
};
return {
  topics: topicButtons.map(measure),
  transcript: transcriptButtons.map(measure),
};
"""
    processing_script = PROCESSING_JS + r"""
const out = [];
for (const [name, detail] of __CASES__) {
  const {doc, card} = await openMeetingCase(detail, 1265, 800);
  const title = detail.meeting.title;
  const headerH2 = [...doc.querySelectorAll("header.screen-only h2")]
    .map((node) => node.textContent.trim());
  const cardH2 = [...card.querySelectorAll("h2")]
    .map((node) => node.textContent.trim());
  const allH2WithTitle = [...doc.querySelectorAll("h2")]
    .filter((node) => node.textContent.trim() === title).length;
  out.push({name, title, headerH2, cardH2, allH2WithTitle});
}
return out;
"""
    cases = [
        ("falha", visual_data.falha()),
        ("sem-fala", visual_data.sem_fala()),
        ("processando", visual_data.processando()),
    ]
    with browser_harness(browser) as harness:
        times = run(
            harness,
            completed_script.replace("__CASE__", json.dumps(visual_data.curta())),
            extra_flags=(REDUCE_MOTION,),
        )
        states = run(
            harness,
            processing_script.replace("__CASES__", json.dumps(cases)),
            timeout=60,
            extra_flags=(REDUCE_MOTION,),
        )

    assert times["topics"], times
    assert times["transcript"], times
    for row in times["topics"]:
        assert 44 <= row["width"] < 100, row
        assert row["height"] >= 44, row
        assert re.search(r"\(em \d{2}:\d{2}", row["parentText"]), row
    for row in times["transcript"]:
        assert 44 <= row["width"] < 100, row
        assert row["height"] >= 44, row
        assert re.fullmatch(r"\d{2}:\d{2}", row["text"]), row

    by_name = {row["name"]: row for row in states}
    for name in ("falha", "sem-fala"):
        row = by_name[name]
        assert row["cardH2"] == [], row
        assert row["headerH2"] == [row["title"]], row
        assert row["allH2WithTitle"] == 1, row
    proc = by_name["processando"]
    assert proc["cardH2"] == ["Processando a reunião"], proc
    assert proc["headerH2"] == [proc["title"]], proc
