"""Onda 4, W3: exemplo de ata (#29) e escolha rápida de participantes (#37).

- RF-01 (CA-29.1 a CA-29.4): "Ver exemplo de ata" abre um diálogo fixo do `index.html`,
  fictício, somente leitura e rotulado, sem `api`, sem gravação e sem rota.
- RF-02 (CA-37.1, CA-37.3): rádios `1`, `2`, `3`, `4+`, "Não sei" em importar e em gravar,
  com "Não sei" no início e de volta a ele a cada novo envio.
- RF-03 (CA-37.2): `1` a `3` enviam o número; `4+` sem número exato e "Não sei" omitem
  `expected_speakers`; `4+` com número de 4 a 20 envia esse número.

Sem node no host: as checagens leem o código-fonte servido (padrão das Ondas 2 e 3). O
comportamento no navegador (N1 e N2 do plano) fica registrado no PR. A exceção é o estado do
formulário restaurado pelo navegador, que só um navegador de verdade reproduz (§4.2 do plano).
"""

from __future__ import annotations

import os
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from tests.integration.browser_harness import browser_harness, find_browser

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")
RECORDER_JS = (FRONTEND / "js" / "recorder.js").read_text(encoding="utf-8")
APP_CSS = (FRONTEND / "css" / "app.css").read_text(encoding="utf-8")

# Texto literal de D1 (spec), na ordem em que aparece.
EXAMPLE_TEXTS = (
    "Exemplo",
    "Exemplo de ata",
    "Esta ata é inventada: pessoas, empresa e decisões são fictícias. A ata da sua reunião "
    "segue este formato, com o que foi dito nela.",
    "Planejamento da semana na Padaria Exemplo",
    "Participantes",
    "Ana",
    "Bruno",
    "Carla",
    "Resumo executivo",
    "A equipe tratou da fila no balcão pela manhã e do prazo das encomendas. Bruno relatou que "
    "a fila cresce entre 7h e 9h. O grupo decidiu testar um segundo caixa nesse horário e "
    "definir um prazo mínimo para bolos.",
    "Tópicos e decisões",
    "Fila no balcão: abrir um segundo caixa das 7h às 9h, em teste por duas semanas.",
    "Encomendas: aceitar encomendas de bolo com pelo menos dois dias de antecedência.",
    "Cardápio: manter o cardápio atual até o fim do teste.",
    "Ações e próximos passos",
    "Montar a escala do segundo caixa. Responsável: Bruno. Prazo: sexta-feira.",
    "Preparar o aviso sobre o prazo das encomendas. Responsável: Carla. Prazo: amanhã.",
    "Apresentar o resultado do teste. Responsável: Ana. Prazo: daqui a duas semanas.",
    "Em uma ata real, confira nomes, decisões e prazos antes de enviar.",
    "Fechar exemplo",
)

# Termos técnicos que não podem aparecer no exemplo (CA-29.4).
JARGON = (
    "backend", "ASR", "Whisper", "Cohere", "token", "JSON", "Markdown", "LLM", "provider",
    "diarização",
)

# Padrões de dado real que o exemplo não pode ter (CA-29.2): e-mail, telefone e data.
PHONE_PATTERNS = (r"\d{4,}", r"\(\d{2}\)", r"\+\d", r"\d{4,5}-\d{4}")
DATE_PATTERNS = (
    r"\d{1,2}\s*/\s*\d{1,2}",
    r"\d{1,2}-\d{1,2}",
    r"\d{1,2}\.\d{1,2}\.\d{2,4}",
    r"\b(?:19|20)\d{2}\b",
    r"\d{1,2}:\d{2}",
    r"\b\d{1,2}\s+de\s+[a-zç]+",
    r"\b(?:janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro"
    r"|dezembro)\b",
)

HINT_DEFAULT = "Ajuda a separar as vozes. Se não souber, o app conta sozinho."
HINT_MANY = (
    "Sem o número exato, o app conta as vozes sozinho. Informe o número só se tiver certeza."
)
PREFIXES = ("import", "consent")

# Tabela de D2: escolha, número exato na lista e o que vai no envio (None = campo omitido).
D2_ROWS = (
    ("1", "", 1),
    ("2", "", 2),
    ("3", "", 3),
    ("4+", "", None),
    ("4+", "7", 7),
    ("", "", None),
)


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _code(source: str) -> str:
    """Código sem linhas de comentário, para não casar com a documentação."""
    return "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("//", "/**", "*"))
    )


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
    raise AssertionError("bloco JS sem fechamento")


def _listener_body(source: str, opener: str) -> str:
    """Corpo `{...}` do callback de um `addEventListener` que começa com `opener`."""
    start = source.index(opener)
    return _balanced(source, source.index("{", start + len(opener) - 1))


def _assert_in_order(source: str, markers: tuple[str, ...]) -> None:
    position = 0
    for marker in markers:
        found = source.find(marker, position)
        assert found >= 0, f"fora de ordem ou ausente: {marker!r}"
        position = found + len(marker)


def _tag(element_id: str) -> str:
    match = re.search(rf'<[a-z0-9]+\b[^>]*\bid="{element_id}"[^>]*>', INDEX_HTML)
    assert match is not None, element_id
    return match.group(0)


def _element(tag: str, element_id: str) -> str:
    """HTML de um elemento não aninhado em outro do mesmo tipo, da abertura ao fechamento."""
    pattern = rf'<{tag}\b[^>]*\bid="{element_id}"[^>]*>.*?</{tag}>'
    match = re.search(pattern, INDEX_HTML, flags=re.DOTALL)
    assert match is not None, element_id
    return match.group(0)


def _css_rule(selector: str) -> str:
    """Corpo da regra CSS cuja lista de seletores contém `selector`."""
    css = re.sub(r"/\*.*?\*/", "", APP_CSS, flags=re.DOTALL)
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors = [item.strip() for item in match.group(1).split(",")]
        if selector in selectors:
            return match.group(2)
    raise AssertionError(f"regra ausente: {selector}")


class _Text(HTMLParser):
    """Texto visível de um trecho de HTML, um bloco por elemento de texto."""

    BLOCKS = frozenset({"p", "h2", "h3", "h4", "li", "button", "legend", "label", "option"})

    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self._current: list[str] = []
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.BLOCKS:
            self._depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in self.BLOCKS:
            self._depth -= 1
            if self._depth == 0:
                text = " ".join("".join(self._current).split())
                if text:
                    self.blocks.append(text)
                self._current = []

    def handle_data(self, data: str) -> None:
        if self._depth:
            self._current.append(data)


def _blocks(fragment: str) -> list[str]:
    parser = _Text()
    parser.feed(fragment)
    return parser.blocks


class _Tree(HTMLParser):
    """Ancestrais (ids) de cada elemento com id no shell."""

    VOID = frozenset({"input", "meta", "link", "br", "img", "hr", "source", "col", "area", "wbr"})

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.parents: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element_id = dict(attrs).get("id") or ""
        if element_id:
            self.parents[element_id] = [item for item in self.stack if item]
        if tag not in self.VOID:
            self.stack.append(element_id)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.VOID and self.stack:
            self.stack.pop()


def _ancestors(element_id: str) -> list[str]:
    tree = _Tree()
    tree.feed(INDEX_HTML)
    assert element_id in tree.parents, element_id
    return tree.parents[element_id]


def _example() -> str:
    return _element("dialog", "example-dialog")


def _example_text() -> str:
    return "\n".join(_blocks(_example()))


def _radios(prefix: str) -> list[str]:
    fieldset = _element("fieldset", f"{prefix}-speakers")
    return re.findall(r'<input\b[^>]*type="radio"[^>]*>', fieldset)


def _attr(tag: str, name: str) -> str | None:
    match = re.search(rf'\b{name}="([^"]*)"', tag)
    return match.group(1) if match else None


# --- CA-29.1 -------------------------------------------------------------------------------


def test_example_opens_from_first_screen_without_api() -> None:
    # Botão secundário em linha própria, logo abaixo de "Importar áudio" e "Nova gravação".
    button = _tag("btn-example")
    assert 'type="button"' in button
    assert 'aria-haspopup="dialog"' in button
    assert "btn-primary" not in button
    assert "data-requires-server" not in button
    assert re.search(
        r'<div class="btn-row example-row">\s*<button [^>]*id="btn-example"[^>]*>'
        r"Ver exemplo de ata</button>\s*</div>",
        INDEX_HTML,
    ), "o botão fica sozinho na sua linha"
    _assert_in_order(INDEX_HTML, ('id="btn-import-audio"', 'id="btn-record"', 'id="btn-example"'))
    assert "captacao" in _ancestors("btn-example")
    # Mesma regra de visibilidade de "Importar áudio", sem mudar a linha existente.
    visibility = _function_source(APP_JS, "function updateCaptureVisibility(")
    _assert_in_order(visibility, (
        "dom.btnImportAudio.hidden = capturing || !onCapture;",
        "dom.btnExample.hidden = dom.btnImportAudio.hidden;",
    ))
    # Diálogo fixo no shell, rotulado pelo título que recebe o foco.
    dialog = _tag("example-dialog")
    assert dialog.startswith("<dialog ")
    assert 'aria-labelledby="example-heading"' in dialog
    heading = _tag("example-heading")
    assert heading.startswith("<h2 ")
    assert 'tabindex="-1"' in heading
    for entry in (
        'btnExample: $("btn-example"),',
        'exampleDialog: $("example-dialog"),',
        'btnExampleClose: $("btn-example-close"),',
    ):
        assert entry in APP_JS
    open_example = _function_source(APP_JS, "function openExample(")
    assert 'views.openDialog(dom.exampleDialog, { focus: $("example-heading") });' in open_example
    bind = _function_source(APP_JS, "function bindExample(")
    assert 'dom.btnExample.addEventListener("click", openExample);' in bind
    init = _function_source(APP_JS, "async function init(")
    _assert_in_order(init, ("bindImport();", "bindExample();"))
    # Abrir, fechar e ligar o exemplo não toca em rede, gravação nem rota.
    code = _code(
        open_example + _function_source(APP_JS, "function closeExample(") + bind
    )
    for forbidden in (
        "api.", "callApi", "fetch(", "recorder", "askConsent", "startRecording", "navigate(",
        "location", "history", "async ",
    ):
        assert forbidden not in code, forbidden
    # Conteúdo escrito no HTML: nada de script ou carga externa dentro do diálogo.
    for forbidden in ("<script", "<img", "<iframe", "src=", "<link"):
        assert forbidden not in _example(), forbidden


# --- CA-29.2 -------------------------------------------------------------------------------


def test_example_is_labeled_and_fictional() -> None:
    blocks = _blocks(_example())
    position = 0
    for text in EXAMPLE_TEXTS:
        assert text in blocks[position:], f"texto de D1 ausente ou fora de ordem: {text!r}"
        position = blocks.index(text, position) + 1
    assert blocks == list(EXAMPLE_TEXTS), "o exemplo tem só o texto de D1"
    text = _example_text()
    assert "Exemplo" in text
    assert "fictícias" in text
    # O rótulo vem antes do título e tem borda: não depende só de cor.
    assert re.search(
        r'<p class="example-badge">Exemplo</p>\s*<h2 id="example-heading"', _example()
    )
    badge = _css_rule(".example-badge")
    assert "border: var(--border-width) solid var(--ink-dark);" in badge
    # Nada que pareça dado real: e-mail, endereço, telefone ou data.
    assert "@" not in _example()
    for forbidden in ("http", "www.", ".com"):
        assert forbidden not in text.lower(), forbidden
    for pattern in PHONE_PATTERNS + DATE_PATTERNS:
        assert re.search(pattern, text, flags=re.IGNORECASE) is None, pattern
    assert "<time" not in _example()


# --- CA-29.3 -------------------------------------------------------------------------------


def test_example_is_read_only_and_returns_focus() -> None:
    dialog = _example()
    buttons = re.findall(r"<button\b[^>]*>.*?</button>", dialog, flags=re.DOTALL)
    assert buttons == ['<button type="button" id="btn-example-close">Fechar exemplo</button>']
    for forbidden in (
        "data-play-from", "<a ", "href=", "<input", "<select", "<textarea", "<form",
        "<audio", "<video", "contenteditable", "data-",
    ):
        assert forbidden not in dialog, forbidden
    # Fechar pelo botão e por Esc passa pela mesma função, que devolve o foco ao botão.
    close = _function_source(APP_JS, "function closeExample(")
    _assert_in_order(close, (
        "views.closeDialog(dom.exampleDialog);",
        "focusElement(dom.btnExample.hidden ? dom.main : dom.btnExample);",
    ))
    bind = _function_source(APP_JS, "function bindExample(")
    assert 'dom.btnExampleClose.addEventListener("click", closeExample);' in bind
    escape = _listener_body(bind, 'dom.exampleDialog.addEventListener("cancel", ')
    _assert_in_order(escape, ("event.preventDefault();", "closeExample();"))
    # Definição, botão e Esc: nenhum outro caminho fecha o exemplo.
    assert len(re.findall(r"\bcloseExample\b", _code(APP_JS))) == 3


# --- CA-29.4 -------------------------------------------------------------------------------


def test_example_has_no_jargon() -> None:
    dialog = _example().lower()
    for term in JARGON:
        assert re.search(rf"\b{re.escape(term.lower())}\b", dialog) is None, term
    # Sem rolagem lateral no celular: o texto quebra dentro do diálogo.
    assert "overflow-wrap: anywhere;" in _css_rule(".example-minutes h4")
    # O resto do exemplo (p, li, h2, h3) quebra pela regra geral do shell.
    assert "h1, h2, h3, p, li, label, a, dd, dt { overflow-wrap: anywhere; }" in INDEX_HTML


# --- CA-37.1 -------------------------------------------------------------------------------


def test_speaker_choice_markup() -> None:
    assert re.search(r'<input\b[^>]*\btype="number"', INDEX_HTML) is None
    for prefix in PREFIXES:
        radios = _radios(prefix)
        assert len(radios) == 5, prefix
        assert [_attr(radio, "name") for radio in radios] == [f"{prefix}-speakers-choice"] * 5
        assert [_attr(radio, "value") for radio in radios] == ["1", "2", "3", "4+", ""]
        assert ["checked" in radio for radio in radios] == [False, False, False, False, True]
        # Cada rádio nativo fica dentro do seu rótulo: o rótulo inteiro é o alvo do toque.
        fieldset = _element("fieldset", f"{prefix}-speakers")
        labels = re.findall(
            r'<label class="speaker-option"><input [^>]*><span>([^<]+)</span></label>', fieldset
        )
        assert labels == ["1", "2", "3", "4+", "Não sei"], prefix
        # Número exato só por lista, de 4 a 20, começando em "Não sei o número exato".
        row = _tag(f"{prefix}-speakers-exact-row")
        assert row.startswith("<div ")
        assert row.endswith(" hidden>")
        assert f'<label for="{prefix}-speakers-exact">Número exato (opcional)</label>' in fieldset
        select = _element("select", f"{prefix}-speakers-exact")
        options = re.findall(r'<option value="([^"]*)"[^>]*>([^<]*)</option>', select)
        assert options[0] == ("", "Não sei o número exato")
        assert options[1:] == [(str(number), str(number)) for number in range(4, 21)]
    assert "import-form" in _ancestors("import-speakers")
    assert "consent-form" in _ancestors("consent-speakers")
    # Alvo de 44 px, linha que quebra e seleção visível sem depender de cor.
    assert "flex-wrap: wrap;" in _css_rule(".speaker-options")
    option = _css_rule(".speaker-option")
    assert "min-width: var(--target-min);" in option
    assert "min-height: var(--target-min);" in option
    radio = _css_rule('.speaker-option input[type="radio"]')
    for hidden_radio in ("appearance: none", "opacity: 0", "display: none", "visibility"):
        assert hidden_radio not in radio, hidden_radio
    checked = _css_rule(".speaker-option:has(input:checked)")
    assert "box-shadow: inset 0 0 0 2px var(--ink-dark);" in checked


# --- CA-37.2 -------------------------------------------------------------------------------


def test_read_speakers_mapping_and_both_submissions() -> None:
    read = _code(_function_source(APP_JS, "function readSpeakers("))
    assert read.startswith("function readSpeakers(fieldset) {")
    choice = _function_source(APP_JS, "function speakerChoice(")
    assert "fieldset.querySelector('input[type=\"radio\"]:checked')" in choice
    assert 'return checked ? checked.value : "";' in choice
    # Linhas de D2: cada escolha existe nos rádios e tem o seu ramo em readSpeakers.
    values = [_attr(radio, "value") for radio in _radios("import")]
    for selected, exact, _sent in D2_ROWS:
        assert selected in values, selected
        assert exact == "" or exact in [str(number) for number in range(4, 21)]
    _assert_in_order(read, (
        "const choice = speakerChoice(fieldset);",
        'if (choice === "4+") {',
        "const exact = Number.parseInt($(`${fieldset.id}-exact`).value, 10);",
        "return Number.isInteger(exact) && exact >= 4 && exact <= 20 ? exact : null;",
        "const value = Number.parseInt(choice, 10);",
        "return value === 1 || value === 2 || value === 3 ? value : null;",
    ))
    # Importar e gravar leem o grupo de cada formulário.
    assert 'importSpeakers: $("import-speakers"),' in APP_JS
    assert 'consentSpeakers: $("consent-speakers"),' in APP_JS
    submit = _listener_body(APP_JS, 'dom.importForm.addEventListener("submit", ')
    assert "expectedSpeakers: readSpeakers(dom.importSpeakers)," in submit
    consent = _function_source(APP_JS, "function askConsent(")
    assert "expectedSpeakers: readSpeakers(dom.consentSpeakers)," in consent
    assert len(re.findall(r"\breadSpeakers\(", _code(APP_JS))) == 3, "definição e dois envios"
    # Contrato sem mudança: null omite expected_speakers no envio da gravação e da importação.
    stop = _function_source(APP_JS, "async function stopRecording(")
    assert "expectedSpeakers: meta.expectedSpeakers ?? null," in stop
    build = _function_source(RECORDER_JS, "export function buildMeetingFormData(")
    _assert_in_order(build, (
        'const speakers = Number.parseInt(String(expectedSpeakers ?? ""), 10);',
        "if (Number.isInteger(speakers) && speakers >= 1 && speakers <= 20) {",
        'form.append("expected_speakers", String(speakers));',
    ))


# --- CA-37.3 -------------------------------------------------------------------------------


def test_speaker_choice_accessible_and_resets() -> None:
    for prefix in PREFIXES:
        fieldset = _element("fieldset", f"{prefix}-speakers")
        assert fieldset.startswith(
            f'<fieldset id="{prefix}-speakers" class="speaker-choice" '
            f'aria-describedby="{prefix}-speakers-hint">'
        )
        assert re.search(
            r"^<fieldset[^>]*>\s*<legend>Quantas pessoas falam\? \(opcional\)</legend>", fieldset
        )
        assert (
            f'<p id="{prefix}-speakers-hint" class="field-hint">{HINT_DEFAULT}</p>' in fieldset
        )
    assert f'const SPEAKERS_HINT = "{HINT_DEFAULT}";' in APP_JS
    assert f'"{HINT_MANY}";' in APP_JS
    # A lista aparece só com "4+", volta ao vazio ao sair dele e a dica acompanha.
    sync = _code(_function_source(APP_JS, "function syncSpeakers("))
    _assert_in_order(sync, (
        'const many = speakerChoice(fieldset) === "4+";',
        "if (!many) {",
        'exact.value = "";',
        "$(`${fieldset.id}-exact-row`).hidden = !many;",
        "$(`${fieldset.id}-hint`).textContent = many ? SPEAKERS_HINT_MANY : SPEAKERS_HINT;",
    ))
    reset = _code(_function_source(APP_JS, "function resetSpeakers("))
    _assert_in_order(reset, ('radio.checked = radio.value === "";', "syncSpeakers(fieldset);"))
    for source in (sync, reset):
        assert "focus" not in source, "trocar a escolha não move o foco"
    bind = _function_source(APP_JS, "function bindImport(")
    _assert_in_order(bind, (
        "for (const fieldset of [dom.importSpeakers, dom.consentSpeakers]) {",
        'fieldset.addEventListener("change", () => syncSpeakers(fieldset));',
        "syncSpeakers(fieldset);",
    ))
    # Volta a "Não sei" depois do envio do arquivo e a cada abertura do aviso de gravação,
    # inclusive depois de cancelar ou de gravar.
    submit = _listener_body(APP_JS, 'dom.importForm.addEventListener("submit", ')
    _assert_in_order(submit, (
        "await callApi(() => api.createMeeting(form));",
        "dom.importForm.reset();",
        "resetSpeakers(dom.importSpeakers);",
        "updateFilePicker();",
    ))
    consent = _function_source(APP_JS, "function askConsent(")
    _assert_in_order(consent, (
        "resetSpeakers(dom.consentSpeakers);",
        "views.openDialog(dom.consentDialog, { focus: dom.consentCheck });",
    ))
    assert "dom.consentSpeakers.value" not in APP_JS


# --- Estado restaurado pelo navegador (review do PR #137) ----------------------------------

# Escolhe "4+" e 8 nos dois formulários, vai para outro documento e volta: o navegador devolve
# os valores depois do `init`, sem disparar `change`.
RESTORE_JS = r"""
await configure({});
const nextLoad = () =>
  new Promise((resolve) => frame.addEventListener("load", resolve, { once: true }));
await openApp("#gravar", { width: 390, height: 844 });
const prefixes = ["import", "consent"];
const checked = (prefix) =>
  appDocument().querySelector(`input[name="${prefix}-speakers-choice"]:checked`);
for (const prefix of prefixes) {
  appDocument().querySelector(`input[name="${prefix}-speakers-choice"][value="4+"]`).click();
  appDocument().getElementById(`${prefix}-speakers-exact`).value = "8";
}
await step("saindo para outro documento");
let loaded = nextLoad();
appWindow().location.assign("/css/app.css");
await loaded;
await step("voltando");
loaded = nextLoad();
appWindow().history.back();
await loaded;
await waitFor(() => checked("import").value === "4+", "o navegador devolver a escolha");
await sleep(200);
return {
  navigation: appWindow().performance.getEntriesByType("navigation")[0].type,
  forms: prefixes.map((prefix) => ({
    prefix,
    choice: checked(prefix).value,
    exact: appDocument().getElementById(`${prefix}-speakers-exact`).value,
    rowHidden: appDocument().getElementById(`${prefix}-speakers-exact-row`).hidden,
    hint: appDocument().getElementById(`${prefix}-speakers-hint`).textContent,
  })),
};
"""


@pytest.fixture(scope="module")
def browser() -> Path:
    found = find_browser()
    if found is None:
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI sem Edge nem Chrome: o teste de navegador é obrigatório no CI.")
        pytest.skip("Edge ou Chrome não encontrado neste PC.")
    return found


def test_restored_speaker_choice_is_shown(browser: Path) -> None:
    with browser_harness(browser) as harness:
        result = harness.run(RESTORE_JS)
    assert result["navigation"] == "back_forward"
    assert result["forms"] == [
        {"prefix": prefix, "choice": "4+", "exact": "8", "rowHidden": False, "hint": HINT_MANY}
        for prefix in PREFIXES
    ]
