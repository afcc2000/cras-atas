"""A1: avisos tardios, diálogos e confirmação de pareamento com API fictícia."""

import json
import os
from pathlib import Path

import pytest
from tests.integration.browser_harness import browser_harness, find_browser, meeting_detail
from tests.integration.test_frontend_ai_minutes_browser import AiMockApi, ai_health
from tests.integration.test_frontend_wave4_browser import COMMON_JS

A = "reuniao-ficticia-a"
B = "reuniao-ficticia-b"
TITLE = "“Reunião fictícia A”"
N1 = (
    f"A ata da reunião {TITLE} não foi trocada: ela foi editada em outro aparelho ou em outra "
    "aba. Se quiser trocar mesmo assim, peça de novo na tela dessa reunião."
)
N6 = (
    f"A conexão caiu. Não deu para saber se a ata da reunião {TITLE} foi gerada. "
    "Abra essa reunião para conferir."
)
N7 = f"A ata da reunião {TITLE} não foi gerada."
RETRY = "Abra essa reunião e tente de novo."
OFFLINE = "Sem conexão com o PC local. Confira o servidor e a rede e leia o QR code de novo."
EXPIRED = "Link de pareamento expirado ou já usado. Gere um novo QR code no PC."
TYPED = "Texto fictício que ainda não foi salvo."


class PairingApi(AiMockApi):
    def _route(self, method, path, body):
        if method == "POST" and path.strip("/") == "auth/pair":
            return 200, {"paired": True}
        return super()._route(method, path, body)


ACTIONS = COMMON_JS + r"""
const CASES = __CASES__;
const A = __A__;
const B = __B__;
const TYPED = __TYPED__;

async function runCase(spec) {
  await step(spec.name);
  await configure(spec.config);
  const win = await openApp("#/historico", VIEWPORT);
  const doc = appDocument();
  const title = () => doc.querySelector("[data-meeting-title]")?.textContent.trim();
  const alert = () => {
    const node = doc.getElementById("app-alert");
    return node.hidden ? "" : node.textContent;
  };
  const dialog = doc.getElementById("confirm-dialog");
  const ok = () => dialog.querySelector("[data-confirm-ok]").click();
  const cancel = () => dialog.querySelector("[data-confirm-cancel]").click();
  const posts = [];
  const failures = [];
  win.addEventListener("unhandledrejection", (event) => failures.push(String(event.reason)));
  const original = win.fetch.bind(win);
  let releasePost;
  const postGate = new Promise((resolve) => { releasePost = resolve; });
  let releaseRead;
  const readGate = new Promise((resolve) => { releaseRead = resolve; });
  let readStarted = false;
  // Só depois da carga: trocar o hash antes dela substitui a entrada do Histórico, e não há
  // para onde voltar.
  await quiet();
  win.location.hash = "#/reuniao/" + A;
  await waitFor(() => title() === spec.config.meetings[0].meeting.title, "reunião A");
  await quiet();

  win.fetch = async (input, init) => {
    const path = new win.URL(String(input.url || input), win.location.href).pathname;
    if (path.endsWith("/meetings/" + A) && spec.reread && posts.length === 1) {
      readStarted = true;
      await readGate;
    }
    if (REPLACE.test(path) && init?.method === "POST") {
      posts.push({ path, force: JSON.parse(init.body).force ?? false });
      await postGate;
      if (spec.drop) throw new win.TypeError("Falha fictícia de conexão");
      if (spec.status) {
        return new win.Response(JSON.stringify({ error: {
          code: spec.code, message: "Não foi possível nesta reuniao fictícia.",
        } }), { status: spec.status, headers: { "Content-Type": "application/json" } });
      }
    }
    return original(input, init);
  };

  await pressButton(doc, spec.reprocess
    ? { selector: "#btn-reprocess-confirm" } : { text: "Gerar ata novamente" });
  await waitFor(() => dialog.open, "diálogo inicial");
  if (spec.back === "initial") {
    win.history.back();
    await waitFor(() => win.location.hash === "#/historico", "volta antes do envio");
    ok();
  } else {
    ok();
    await waitFor(() => posts.length === 1, "pedido inicial retido");
  }
  let beforeClose = "";
  let dialogKept = true;
  let dialogAfterResponse = false;
  let overflow = false;
  if (spec.overlap) {
    await pressButton(doc, { text: "Excluir definitivamente" });
    await waitFor(() => dialog.open, "diálogo de exclusão");
    const question = dialog.textContent;
    releasePost();
    await quiet();
    beforeClose = alert();
    dialogKept = dialog.open && dialog.textContent === question;
    if (spec.overlap === "delete") {
      ok();
      await waitFor(() => win.location.hash === "#/historico", "exclusão concluída");
    } else {
      cancel();
    }
  } else if (spec.reread || spec.back === "strong") {
    releasePost();
    await waitFor(() => dialog.open, "confirmação forte");
    if (spec.back === "strong") {
      win.history.back();
      await waitFor(() => win.location.hash === "#/historico", "volta com diálogo forte");
      ok();
      // Sem a correção o pedido some calado: segue, e a conferência acusa o aviso que faltou.
      await waitFor(() => alert(), "aviso", 2000).catch(() => false);
    } else {
      ok();
      await waitFor(() => readStarted, "releitura retida");
      win.location.hash = "#/reuniao/" + B;
      await waitFor(() => title() === spec.config.meetings[1].meeting.title, "reunião B");
      releaseRead();
    }
  } else if (spec.back === "initial") {
    releasePost();
  } else if (spec.history) {
    win.location.hash = "#/historico";
    await waitFor(() => !doc.getElementById("view-historico").hidden, "histórico");
    releasePost();
  } else {
    win.location.hash = "#/reuniao/" + B;
    await waitFor(() => title() === spec.config.meetings[1].meeting.title, "reunião B");
    await pressButton(doc, { text: "Editar ata" });
    const editor = await waitFor(() => doc.getElementById("edit-summary"), "editor da B");
    editor.value = TYPED;
    editor.dispatchEvent(new win.Event("input", { bubbles: true }));
    releasePost();
  }

  if (spec.notice) {
    // Aguarda a resposta também no controle sem A1, para coletar o estado que motivou o teste.
    await waitFor(() => alert() === spec.notice || dialog.open, "aviso", spec.drop ? 5300 : 750)
      .catch(() => false);
  }
  await quiet();
  dialogAfterResponse = dialog.open;
  // Barra sobreposta, como no celular: a do desktop tira 15 px (html tem min-width: 320px).
  if (spec.overlayScrollbar) doc.documentElement.style.scrollbarWidth = "none";
  overflow = doc.documentElement.scrollWidth > doc.documentElement.clientWidth;
  return {
    alertSize: (({ scrollWidth, clientWidth }) => ({ scrollWidth, clientWidth }))(
      doc.getElementById("app-alert")),
    name: spec.name, title: title(), hash: win.location.hash, alert: alert(),
    editor: doc.getElementById("edit-summary")?.value ?? null,
    posts, failures, beforeClose, dialogKept, dialogAfterResponse, overflow,
    deletes: (await apiRequests()).filter((item) => item.method === "DELETE").length,
  };
}

const results = [];
for (const spec of CASES) results.push(await runCase(spec));
return results;
"""

PAIRING = COMMON_JS + r"""
const results = [];
for (const spec of __CASES__) {
  await step(spec.name);
  await configure({ health: spec.health, meetings: [] });
  const win = await openApp("#/gravar", VIEWPORT);
  const doc = appDocument();
  const logout = doc.getElementById("btn-logout");
  const announcer = doc.getElementById("announcer");
  const alerts = doc.getElementById("app-alert");
  await waitFor(() => !logout.hidden, "sessão inicial válida");
  await quiet();
  const spoken = [];
  const watcher = new win.MutationObserver(() => spoken.push(announcer.textContent));
  watcher.observe(announcer, { childList: true });
  const original = win.fetch.bind(win);
  let checked = spec.name === "valid";
  const reject = () => new win.Response("{}", {
    status: 401, headers: { "Content-Type": "application/json" },
  });
  win.fetch = async (input, init) => {
    const path = new win.URL(String(input.url || input), win.location.href).pathname;
    if (path.endsWith("/meetings")) checked = true;
    // Rede caída derruba toda chamada, inclusive o /health.
    if (spec.name === "offline") throw new win.TypeError("Rede fictícia fora");
    if (path.endsWith("/auth/pair") && spec.name !== "valid") return reject();
    if (path.endsWith("/meetings") && spec.name === "expired-rejected") return reject();
    return original(input, init);
  };
  win.location.hash = "#pair=ticket-ficticio";
  // Sem rede, o app pode nem chegar a consultar a sessão: o sinal é o aviso ou o anúncio.
  await waitFor(() => win.location.hash === "#/gravar"
    && (spec.name === "offline" ? !alerts.hidden || spoken.length : checked), "ticket verificado");
  await quiet();
  watcher.disconnect();
  results.push({
    name: spec.name, alert: alerts.hidden ? "" : alerts.textContent,
    spoken: spoken.filter(Boolean), paired: !logout.hidden,
  });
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


@pytest.fixture(params=[(390, 844), (1280, 800)], ids=["celular", "desktop"])
def viewport(request: pytest.FixtureRequest) -> dict[str, int]:
    width, height = request.param
    return {"width": width, "height": height}


def _run(browser: Path, viewport: dict[str, int], script: str, cases: list[dict]) -> list[dict]:
    results = []
    with browser_harness(browser) as harness:
        harness.api = PairingApi()
        for start in range(0, len(cases), 3):
            source = script.replace("__VIEWPORT__", json.dumps(viewport))
            source = source.replace("__CASES__", json.dumps(cases[start:start + 3]))
            source = source.replace("__A__", json.dumps(A)).replace("__B__", json.dumps(B))
            results.extend(harness.run(source.replace("__TYPED__", json.dumps(TYPED))))
    assert [result["name"] for result in results] == [case["name"] for case in cases]
    return results


def _case(name: str, notice: str = "", *, status: int = 0, code: str = "", **extra) -> dict:
    config = {
        "health": ai_health("claude"),
        "meetings": [
            meeting_detail(A, title="Reunião fictícia A"),
            meeting_detail(B, title="Reunião fictícia B"),
        ],
    }
    if name in {"kept", "fallback"}:
        config["ai_regenerate"] = {A: {"outcome": name, "ai_error": "usage_limit"}}
    return {
        "name": name, "config": config, "notice": notice,
        "status": status, "code": code, **extra,
    }


def _assert_action(result: dict, expected: str, *, reprocess: bool = False) -> None:
    action = "/reprocess" if reprocess else "/minutes/regenerate"
    assert result["posts"] == [{"path": f"/api/v1/meetings/{A}{action}", "force": False}], result
    assert result["failures"] == [], result
    assert not result["dialogAfterResponse"], result
    assert not result["overflow"], result
    assert result["alert"] == expected, result


def test_late_failure_names_its_meeting(browser: Path, viewport: dict[str, int]) -> None:
    cases = [
        _case("edited", N1, status=409, code="minutes_edited"),
        _case("processing", f"A ata da reunião {TITLE} não foi gerada: a reunião ainda "
              "está em processamento.", status=409, code="already_processing"),
        _case("busy", f"A ata da reunião {TITLE} não foi gerada: a IA já está em uso. "
              "Tente de novo em instantes.", status=409, code="ai_busy"),
        _case("changed", f"A reunião {TITLE} mudou enquanto a ata era gerada. "
              "Nada foi substituído.", status=409, code="minutes_changed"),
        _case("kept", "O Claude não respondeu: o limite de uso da conta foi atingido. "
              f"A ata da reunião {TITLE} ficou como está."),
        _case("drop", N6, drop=True),
        _case("server", f"{N7} {RETRY}", status=500),
        _case("missing", f"{N7} Essa reunião não está mais no PC.", status=404),
        _case("rate", f"{N7} Muitas tentativas. Aguarde um minuto e tente de novo.", status=429),
        _case("reprocess-processing", f"A reunião {TITLE} já está em processamento.",
              status=409, code="already_processing", reprocess=True),
        _case("reprocess-drop", f"A conexão caiu. Não deu para saber se a reunião {TITLE} "
              "foi reprocessada. Abra essa reunião para conferir.", drop=True, reprocess=True),
        _case("reprocess-server", f"A reunião {TITLE} não foi reprocessada. {RETRY}",
              status=500, reprocess=True),
        _case("edited-history", N1, status=409, code="minutes_edited", history=True),
    ]
    problems = []
    for case, result in zip(cases, _run(browser, viewport, ACTIONS, cases), strict=True):
        try:
            _assert_action(result, case["notice"], reprocess=case.get("reprocess", False))
            if case.get("history"):
                assert result["hash"] == "#/historico"
            else:
                assert result["hash"] == f"#/reuniao/{B}"
                assert result["editor"] == TYPED
        except AssertionError as error:
            problems.append(f"{case['name']}: {error}")
    assert not problems, "\n".join(problems)


def test_conflict_waits_for_the_open_dialog(browser: Path, viewport: dict[str, int]) -> None:
    cases = [
        _case("cancel-delete", N1, status=409, code="minutes_edited", overlap="cancel"),
        _case("confirm-delete", status=409, code="minutes_edited", overlap="delete"),
    ]
    for case, result in zip(cases, _run(browser, viewport, ACTIONS, cases), strict=True):
        assert result["beforeClose"] == "" and result["dialogKept"], result
        _assert_action(result, case["notice"])
        assert result["deletes"] == int(case["overlap"] == "delete"), result


def test_leaving_during_the_conflict_reread_names_its_meeting(
    browser: Path, viewport: dict[str, int],
) -> None:
    cases = [
        _case("switch-during-reread", N1, status=409, code="minutes_edited", reread=True),
        _case("back-with-strong-dialog", N1, status=409, code="minutes_edited", back="strong"),
    ]
    for result in _run(browser, viewport, ACTIONS, cases):
        _assert_action(result, N1)


def test_success_elsewhere_stays_silent(browser: Path, viewport: dict[str, int]) -> None:
    cases = [_case("success"), _case("fallback")]
    for result in _run(browser, viewport, ACTIONS, cases):
        _assert_action(result, "")
        assert result["editor"] == TYPED, result


def test_generate_dialog_survives_going_back(browser: Path, viewport: dict[str, int]) -> None:
    case = _case("back-with-initial-dialog", f"{N7} {RETRY}", status=500, back="initial")
    result, = _run(browser, viewport, ACTIONS, [case])
    _assert_action(result, case["notice"])
    assert result["hash"] == "#/historico"


def test_pairing_link_only_confirms_with_the_server(
    browser: Path, viewport: dict[str, int],
) -> None:
    expected = [
        # Sem o /health o app esconde "Desconectar", como já fazia; a sessão não muda por isso.
        {"name": "offline", "alert": OFFLINE, "spoken": [], "paired": False},
        {"name": "valid", "alert": "", "spoken": ["Aparelho pareado com o PC."], "paired": True},
        {"name": "expired-valid", "alert": "",
         "spoken": ["Este aparelho já está pareado com o PC."], "paired": True},
        {"name": "expired-rejected", "alert": EXPIRED, "spoken": [], "paired": False},
    ]
    health = {**ai_health(None), "auth_required": True}
    cases = [{"name": result["name"], "health": health} for result in expected]
    assert _run(browser, viewport, PAIRING, cases) == expected


def test_long_title_without_spaces_fits_320px(browser: Path) -> None:
    title = ("arquivo_ficticio_" * 12)[:200]
    cases = [
        _case("server", f"A ata da reunião “{title}” não foi gerada. {RETRY}", status=500),
        _case("kept", "O Claude não respondeu: o limite de uso da conta foi atingido. "
              f"A ata da reunião “{title}” ficou como está."),
    ]
    for case in cases:
        case["config"]["meetings"][0] = meeting_detail(A, title=title)
        case["overlayScrollbar"] = True
    viewport = {"width": 320, "height": 568}
    for case, result in zip(cases, _run(browser, viewport, ACTIONS, cases), strict=True):
        _assert_action(result, case["notice"])
        size = result["alertSize"]
        assert size["clientWidth"] > 0 and size["scrollWidth"] <= size["clientWidth"], result
