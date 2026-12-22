"""Onda 3 / confianca-e-ergonomia-ui, fatia O0: integração da #51 (acesso-mobile) por área.

- RF-01, RF-12 / CA-43.4 (spec D1.2-D1.4, ADR-0009): nada da tela da reunião da #51 sobra no
  `frontend/`; a Onda 2 segue dona da reunião e a #51 de conexão, pareamento e impressão livre.
- Botões que chamam a API carregam `data-requires-server` (travam offline); os locais, não.
- Um só banner offline e um só diálogo de conexão; ids do shell únicos.
- `bindShell` com os dois ouvintes: `hashchange` (#pair= da #51) e `beforeprint` (Onda 2).

Sem node no host: as checagens leem o código-fonte servido (mesmo padrão das fatias H1-H3).
"""

from __future__ import annotations

import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
VIEWS_JS = (FRONTEND / "js" / "views.js").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")

# plan.md §4.1.2 / spec-kit.yaml `o0_forbidden_terms`.
FORBIDDEN_TERMS = (
    r"<<<<<<<", r"^=======", r">>>>>>>", r"meeting-main", r"meeting-support",
    r"deliveryHead", r"originLabel", r"renderMeetingSupport", r"openPanels", r"data-panel",
    r"safeReprocessProvider", r"isAsrProviderReady", r"reprocessButtonLabel",
    r"dom\.delivery", r"dom\.meetingMain", r"dom\.meetingSupport", r"afterprint",
    r"openedForPrint", r"cras-atas-shell-v3",
)
MUST_REMAIN = (
    "offline-banner", "btn-retry-connection", "retryConnection", "applyConnectivityLock",
    "handlePairHashChange", "hideQr", "connection-dialog", "audio-meter",
    "audio-silence-alert", "btn-choose-file", "renderMeetingMain",
    "prepareTranscriptForPrint", "safeDefaultReprocessProvider", "requiresAsrDownload",
    "editor-sticky-bar", "meeting-ready-badge",
)
SERVER_FLAG = 'dataset: { requiresServer: "" }'
TEXT_SUFFIXES = {".html", ".js", ".css", ".webmanifest", ".svg"}


def _frontend_text_files() -> list[Path]:
    return sorted(
        path for path in FRONTEND.rglob("*")
        if path.is_file() and path.suffix in TEXT_SUFFIXES
    )


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _balanced(source: str, open_index: int) -> str:
    """Trecho de `source` do `{` em `open_index` até a `}` que o fecha."""
    assert source[open_index] == "{", source[open_index:open_index + 20]
    depth = 0
    for index in range(open_index, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[open_index:index + 1]
    raise AssertionError("objeto JS sem fechamento")


def _button_options(source: str, marker: str) -> list[str]:
    """Objeto de opções de cada `el("button", {...})` que contém `marker`."""
    found = []
    for match in re.finditer(r'el\("button",\s*\{', source):
        options = _balanced(source, match.end() - 1)
        if marker in options:
            found.append(options)
    return found


def test_no_conflict_marker_or_orphan_symbol_left():
    files = _frontend_text_files()
    assert FRONTEND / "index.html" in files
    for path in files:
        text = path.read_text(encoding="utf-8")
        for term in FORBIDDEN_TERMS:
            hit = re.search(term, text, flags=re.MULTILINE)
            assert hit is None, f"{term!r} sobrou em {path.relative_to(ROOT)}"
    # `#entrega` é montado por views.js (Onda 2); o shell não traz a seção estática da #51.
    assert not re.search(r"id=.entrega.", INDEX_HTML)
    assert 'id: "entrega"' in VIEWS_JS

    joined = "\n".join(path.read_text(encoding="utf-8") for path in files)
    for term in MUST_REMAIN:
        assert term in joined, f"{term} sumiu do frontend"

    # Conferência a olho do plano, automatizada: sem `meeting` solto e um só "Voltar".
    delivery = _function_source(VIEWS_JS, "function renderDelivery(")
    assert not re.search(r"(?<![\w.])meeting(?![\w])", delivery)
    card = _function_source(VIEWS_JS, "function renderProcessingCard(")
    assert card.count('"Voltar ao histórico"') == 1


def test_server_buttons_are_marked_and_local_ones_are_free():
    history_item = _function_source(VIEWS_JS, "export function renderHistoryItem(")
    card = _function_source(VIEWS_JS, "function renderProcessingCard(")
    server_buttons = (
        (history_item, 'text: "Excluir"', 1),
        (card, 'text: "Processar novamente"', 2),
        (card, 'text: "Processar no modo padrão (já pronto no PC)"', 1),
        (card, 'text: "Tentar novamente no modo alternativo"', 1),
        (card, 'text: "Excluir definitivamente"', 1),
        (VIEWS_JS, 'id: "btn-reprocess-confirm"', 1),
        (VIEWS_JS, 'text: "Salvar nomes"', 1),
        (VIEWS_JS, 'text: "Gerar ata novamente"', 1),
        (VIEWS_JS, 'text: "Excluir definitivamente"', 2),
        (VIEWS_JS, 'id: "btn-save-minutes"', 1),
        (VIEWS_JS, 'text: "Gerar ata"', 1),
    )
    for source, marker, expected in server_buttons:
        options = _button_options(source, marker)
        assert len(options) == expected, (marker, len(options))
        for body in options:
            assert SERVER_FLAG in body, marker
            assert "requiresServer" not in re.sub(r"dataset:\s*\{[^{}]*\}", "", body), marker

    # Barra da ata: Compartilhar, Copiar e Baixar chamam /export; "Imprimir / PDF" fica livre.
    bar = _function_source(VIEWS_JS, "function deliveryActionsBar(")
    helper = _button_options(bar, "text: label")
    assert len(helper) == 1
    assert 'dataset: { requiresServer: action === "print" ? undefined : "" }' in helper[0]
    for label, action in (("Compartilhar", "share"), ("Copiar texto", "copy"),
                          ("Baixar arquivo de texto", "download"), ("Imprimir / PDF", "print")):
        assert f'exportButton("{label}", "{action}"' in bar, label

    local_buttons = (
        'text: "Editar ata"', 'text: "Cancelar edição"', 'text: "Adicionar tópico"',
        'text: "Adicionar ação"', 'text: "Remover tópico"', 'text: "Remover ação"',
    )
    for marker in local_buttons:
        options = _button_options(VIEWS_JS, marker)
        assert options, marker
        for body in options:
            assert "requiresServer" not in body, marker
    # "Voltar ao histórico" é um link (`<a>`), nunca travado offline.
    back = [
        _balanced(VIEWS_JS, match.end() - 1)
        for match in re.finditer(r'el\("a",\s*\{', VIEWS_JS)
    ]
    back = [body for body in back if 'text: "Voltar ao histórico"' in body]
    assert back
    for body in back:
        assert "requiresServer" not in body
    for button_id in ("btn-save-recording", "btn-discard"):
        tag = re.search(rf'<button[^>]*id="{button_id}"[^>]*>', INDEX_HTML)
        assert tag is not None, button_id
        assert "data-requires-server" not in tag.group(0), button_id
    assert "data-requires-server" not in INDEX_HTML
    assert 'attrs: { "data-requires-server"' not in VIEWS_JS

    # applyConnectivityLock() roda depois de cada render da reunião e do Histórico.
    meeting = _function_source(APP_JS, "function renderCurrentMeeting(")
    assert meeting.index("views.renderMeetingMain(dom.meetingView") < meeting.index(
        "applyConnectivityLock();"
    )
    history = _function_source(APP_JS, "async function loadHistory(")
    render = history.index("views.renderHistory(dom.historyList")
    assert render < history.index("applyConnectivityLock();", render)


class _IdCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name == "id" and value:
                self.ids.append(value)


def test_shell_ids_are_unique():
    collector = _IdCollector()
    collector.feed(INDEX_HTML)
    counts = Counter(collector.ids)
    duplicated = sorted(name for name, total in counts.items() if total > 1)
    assert not duplicated, duplicated
    # Um só banner offline e um só diálogo de conexão (CA-43.4).
    assert counts["offline-banner"] == 1
    assert counts["connection-dialog"] == 1
    assert INDEX_HTML.count('class="offline-banner"') == 1
    assert INDEX_HTML.count("<dialog") == len(re.findall(r"<dialog\b[^>]*\bid=", INDEX_HTML))

    # Ids montados pela tela da reunião não colidem com o shell.
    dynamic = set(re.findall(r'\bid: "([\w-]+)"', VIEWS_JS))
    assert {"entrega", "editor-sticky-bar", "btn-save-minutes"} <= dynamic
    assert not dynamic & set(counts), sorted(dynamic & set(counts))


def test_hashchange_and_beforeprint_coexist():
    shell = _function_source(APP_JS, "function bindShell(")
    assert shell.count('window.addEventListener("hashchange"') == 1
    assert APP_JS.count('addEventListener("hashchange"') == 1
    hashchange = shell[shell.index('window.addEventListener("hashchange"'):]
    hashchange = hashchange[:hashchange.index("});") + 3]
    assert 'window.location.hash.startsWith("#pair=")' in hashchange
    assert hashchange.index("handlePairHashChange();") < hashchange.index("applyRoute();")

    assert shell.count('window.addEventListener("beforeprint", prepareTranscriptForPrint);') == 1
    assert APP_JS.count('addEventListener("beforeprint"') == 1
    assert "afterprint" not in APP_JS
    # QR some ao sair de Privacidade (#51) e o ticket sai da URL na hora.
    route = _function_source(APP_JS, "function applyRoute(")
    assert 'if (route.name !== "privacidade") {' in route
    assert "hideQr();" in route
    assert "history.replaceState" in APP_JS
