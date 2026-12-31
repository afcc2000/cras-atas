"""Onda 3 / confianca-e-ergonomia-ui, fatia F1: captação, importar, offline, foco e PR #80.

- RF-02 (CA-39.3, CA-39.4): medidor indisponível em texto visível; "Importar áudio" some na
  gravação.
- RF-03 (CA-43.1): explicação offline visível junto de cada grupo, ligada por aria-describedby;
  reenvio e "Iniciar gravação" travam sem o PC.
- RF-04 (CA-40.1): foco do banner offline no grupo de superfície clara.
- RF-05 (CA-41.2): "Enviar arquivo" desabilitado sem arquivo, explicado pelo nome do arquivo.
- RF-08 (CA-34.1 a 34.3): "Importar áudio" primário na captação, abrindo o seletor no mesmo
  gesto; "Nova gravação" contornado.
- RF-11 (CA-P80.1 a P80.3): opções avançadas abrem sozinhas uma vez por ciclo do formulário.
- Nit 2 do review do PR #87: reconectar não fecha acordeões nem perde nomes não salvos.
- Nits do review do PR #92: dica de "Gerar ata" só no ramo sem ata; "Importar áudio" só em
  Gravar; medidor indisponível também anunciado ao leitor de tela.

Sem node no host: as checagens leem o código-fonte servido (padrão das Ondas 2 e 3).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
VIEWS_JS = (FRONTEND / "js" / "views.js").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")
APP_CSS = (FRONTEND / "css" / "app.css").read_text(encoding="utf-8")

CAPTURE_HINT = "Conecte ao PC local para gravar ou enviar"
ACTION_HINT = "Conecte ao PC local para usar esta ação."
METER_UNAVAILABLE = (
    "Medidor de nível indisponível neste navegador. A gravação continua normalmente."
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
    match = re.search(rf'<[a-z]+\b[^>]*\bid="{element_id}"[^>]*>', INDEX_HTML)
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


# --- CA-39.3 / CA-39.4 ---------------------------------------------------------------------


def test_meter_unavailable_message_is_visible_text():
    tag = _tag("audio-meter-unavailable")
    assert 'role="status"' in tag
    assert "visually-hidden" not in tag
    assert f">{METER_UNAVAILABLE}</p>" in INDEX_HTML
    # No lugar do medidor: logo depois de #audio-meter-wrap, dentro da captação.
    assert INDEX_HTML.index('id="audio-meter-wrap"') < INDEX_HTML.index(
        'id="audio-meter-unavailable"'
    ) < INDEX_HTML.index('id="audio-silence-alert"')
    assert "captacao" in _ancestors("audio-meter-unavailable")

    level = _function_source(APP_JS, "function renderAudioLevel(")
    unsupported = level[level.index('if (!detail || detail.supported === false) {'):]
    unsupported = unsupported[:unsupported.index("return;")]
    assert "dom.audioMeterWrap.hidden = true;" in unsupported
    assert "dom.audioMeterUnavailable.hidden = !capturing;" in unsupported
    assert "dom.audioMeterUnavailable.hidden = true;" in level
    assert "console.error" not in level
    assert "console.error" not in _function_source(APP_JS, "function updateRecorderUi(")

    ui = _function_source(APP_JS, "function updateRecorderUi(")
    assert "dom.audioMeterWrap.hidden = !capturing || meterUnsupported;" in ui
    assert "dom.audioMeterUnavailable.hidden = !capturing || !meterUnsupported;" in ui
    assert re.search(r"\.audio-meter-unavailable\s*\{[^}]*color:\s*var\(--ink-on-dark\)", APP_CSS)


def test_meter_unavailable_message_is_announced():
    """Nit 3 do review do PR #92: sair de `hidden` não é anunciado por vários leitores de tela;
    o mesmo texto vai para a região viva existente, no ramo sem medidor e só nele."""
    level = _function_source(APP_JS, "function renderAudioLevel(")
    opener = "if (!detail || detail.supported === false) {"
    unsupported = _balanced(level, level.index(opener) + len(opener) - 1)
    call = "announce(dom.audioMeterUnavailable.textContent);"
    assert call in unsupported
    assert level.count("announce(") == 1
    _assert_in_order(
        unsupported, ("dom.audioMeterUnavailable.hidden = !capturing;", call, "return;")
    )
    # A região viva é a do announce(): visualmente oculta, polida e presente no shell.
    announcer = _tag("announcer")
    assert 'aria-live="polite"' in announcer
    assert "visually-hidden" in announcer
    announce = _function_source(APP_JS, "function announce(")
    assert "dom.announcer.textContent = message;" in announce


def test_import_is_hidden_while_recording():
    ui = _function_source(APP_JS, "function updateRecorderUi(")
    # A decisão do "Importar áudio" fica num lugar só, chamado no fim de updateRecorderUi.
    assert "dom.btnImportAudio.hidden" not in ui
    assert ui.rstrip().endswith("updateCaptureVisibility();\n}")
    visibility = _function_source(APP_JS, "function updateCaptureVisibility(")
    assert (
        'const capturing = ["recording", "paused", "stopping"].includes(recorder.state);'
        in visibility
    )
    assert "dom.btnImportAudio.hidden = capturing || !onCapture;" in visibility
    assert 'dom.btnRecord.hidden = capturing || recState === "stopping";' in ui
    assert "dom.btnStop.hidden = !capturing;" in ui
    # Na gravação, "Encerrar e enviar" segue como o único primário cheio.
    assert "btn-primary" in _tag("btn-stop")
    assert "btn-primary" not in _tag("btn-pause")


def test_import_is_hidden_outside_capture_route():
    """Nit 2 do review do PR #92: com envio pendente a captação aparece em qualquer rota; ali,
    "Importar áudio" levaria a #/importar e leaveMeeting() perderia a ata em edição."""
    visibility = _function_source(APP_JS, "function updateCaptureVisibility(")
    assert 'const onCapture = state.route.name === "gravar";' in visibility
    assert "dom.capture.hidden = !(onCapture || busy);" in visibility
    assert "dom.btnImportAudio.hidden = capturing || !onCapture;" in visibility
    # Toda troca de rota reavalia o botão, antes de qualquer carga da nova tela.
    route = _function_source(APP_JS, "function applyRoute(")
    _assert_in_order(route, ("state.route = route;", "updateCaptureVisibility();", "loadMeeting("))
    # Em Gravar, o seletor continua com os mesmos passos (CA-34.3): só destaca o card.
    change = _listener_body(APP_JS, 'dom.importFile.addEventListener("change", ')
    _assert_in_order(change, ('state.route.name === "gravar"', "highlightImport();"))


# --- CA-34.1 a CA-34.3 ---------------------------------------------------------------------


def test_import_is_first_and_primary_and_record_is_outlined():
    tag = _tag("btn-import-audio")
    assert 'type="button"' in tag
    assert 'class="capture-action btn-primary"' in tag
    assert re.search(
        r'id="btn-import-audio"[^>]*><svg[^>]*><use href="#i-seta"></use></svg>'
        r'<span class="btn-label">Importar áudio</span></button>', INDEX_HTML,
    )
    assert "captacao" in _ancestors("btn-import-audio")
    # Antes de "Nova gravação", que vira contornado no mesmo bloco.
    assert INDEX_HTML.index('id="btn-import-audio"') < INDEX_HTML.index('id="btn-record"')
    record = _tag("btn-record")
    assert 'class="capture-action btn-secondary"' in record
    assert "btn-primary" not in record
    # O aviso de manter a tela aberta continua no bloco de captação (CA-34.2).
    hint = INDEX_HTML.index('class="capture-hint">Mantenha esta tela aberta')
    assert INDEX_HTML.index('id="captacao"') < hint < INDEX_HTML.index('id="btn-record"')
    # "Escolher arquivo de áudio" continua no card (#41) e o card recebe o foco.
    assert 'id="btn-choose-file"' in INDEX_HTML
    assert re.search(r'<div id="importar" class="card" tabindex="-1">', INDEX_HTML)


def test_import_click_opens_picker_in_same_gesture():
    bind = _function_source(APP_JS, "function bindImport(")
    click = _listener_body(bind, 'dom.btnImportAudio.addEventListener("click", () => {')
    assert "dom.importFile.click();" in click
    assert "await" not in click
    assert "async" not in bind[bind.index("dom.btnImportAudio.addEventListener"):][:80]
    assert "state.importFromCapture = true;" in click

    picker = bind[bind.index("const openPicker = () => {"):]
    picker = picker[:picker.index("};")]
    assert "state.importFromCapture = false;" in picker

    change = _listener_body(bind, 'dom.importFile.addEventListener("change", () => {')
    _assert_in_order(change, (
        "const fromCapture = state.importFromCapture;",
        "state.importFromCapture = false;",
        "updateFilePicker();",
        "if (selectedImportFile()) {",
        "if (!fromCapture) {",
        "focusElement(dom.btnChangeFile);",
        'state.route.name === "gravar"',
        "highlightImport();",
        'navigate("#/importar");',
    ))
    highlight = _function_source(APP_JS, "function highlightImport(")
    assert "focusElement(dom.importCard);" in highlight

    # O seletor funciona offline: o botão nunca é travado nem marcado como dependente do PC.
    assert "btnImportAudio.disabled" not in APP_JS
    assert "data-requires-server" not in _tag("btn-import-audio")


# --- CA-41.2 -------------------------------------------------------------------------------


def test_submit_is_disabled_without_file_and_explains():
    assert "group.hidden = !file" in _function_source(APP_JS, "function updateFilePicker(")
    lock = _function_source(APP_JS, "function syncImportLock(")
    _assert_in_order(lock, (
        "const hasFile = Boolean(selectedImportFile());",
        'dom.importButton.disabled = offline || !hasFile || dom.importForm.dataset.busy === "1";',
        'toggleDescribedBy(dom.importButton, "import-file-name", !hasFile);',
        'toggleDescribedBy(dom.importButton, "import-offline-hint", offline);',
    ))
    toggle = _function_source(APP_JS, "function toggleDescribedBy(")
    _assert_in_order(
        toggle, ("if (on) {", "addDescribedBy(node, id);", "removeDescribedBy(node, id);")
    )
    assert 'id="import-file-name"' in INDEX_HTML

    # Reavaliado ao escolher, trocar e remover (todos passam por updateFilePicker) e após o envio.
    picker = _function_source(APP_JS, "function updateFilePicker(")
    assert picker[:picker.index("\n}\n")].rstrip().endswith("syncImportLock();")
    bind = _function_source(APP_JS, "function bindImport(")
    change = _listener_body(bind, 'dom.importFile.addEventListener("change", () => {')
    assert "updateFilePicker();" in change
    remove = _listener_body(bind, 'dom.btnRemoveFile.addEventListener("click", () => {')
    assert "updateFilePicker();" in remove
    _assert_in_order(bind, (
        'dom.importForm.addEventListener("submit"',
        'dom.importForm.dataset.busy = "1";',
        "syncImportLock();",
        "dom.importForm.reset();",
        "updateFilePicker();",
        "} finally {",
        "delete dom.importForm.dataset.busy;",
        "syncImportLock();",
    ))


# --- CA-43.1 -------------------------------------------------------------------------------

SHELL_HINTS = {
    # id da dica: (ancestral que delimita o grupo, botão travado do grupo)
    "capture-offline-hint": ("captacao", "btn-record"),
    "upload-offline-hint": ("upload-retry", "btn-retry-upload"),
    "import-offline-hint": ("import-form", "btn-import"),
    "history-offline-hint": ("view-historico", "history-list"),
    "consent-offline-hint": ("consent-form", "consent-start"),
}
VIEW_HINTS = {
    # id da dica: (função de views.js que monta o grupo, botão do grupo, bloco `{...}` que
    # precisa conter os dois, ou None para a função inteira)
    "processing-offline-hint": (
        "export function renderProcessingCard(", 'text: "Processar novamente"', None
    ),
    "speakers-offline-hint": ("function speakersForm(", 'text: "Salvar nomes"', None),
    "advanced-offline-hint": (
        "export function renderMeetingMain(", "text: REGENERATE_BUTTON_LABEL", None
    ),
    "editor-offline-hint": ("function minutesEditor(", 'id: "btn-save-minutes"', None),
    "delivery-offline-hint": (
        "function deliveryActionsBar(", 'exportButton("Compartilhar"', None
    ),
    # Nit 1 do review do PR #92: a dica de "Gerar ata" vive no ramo sem ata, não em outro.
    "minutes-offline-hint": ("function renderDelivery(", 'text: "Gerar ata"', "if (!minutes) {"),
}


def test_offline_hints_are_visible_and_linked():
    # Shell: um parágrafo visível (nunca visually-hidden) dentro de cada grupo.
    for hint_id, (group, button) in SHELL_HINTS.items():
        tag = _tag(hint_id)
        assert 'class="offline-action-hint"' in tag, hint_id
        assert "visually-hidden" not in tag, hint_id
        assert group in _ancestors(hint_id), hint_id
        assert group in _ancestors(button), hint_id
    # Histórico: a dica é filha direta da seção que contém a lista dos botões "Excluir".
    assert _ancestors("history-offline-hint")[-1] == "view-historico"

    # Tela da reunião: cada grupo com botão travado traz a própria dica (ids sem colisão).
    helper = _function_source(VIEWS_JS, "function offlineHint(")
    assert 'el("p", { className: "offline-action-hint screen-only", attrs: { id } })' in helper
    for hint_id, (signature, marker, block) in VIEW_HINTS.items():
        body = _function_source(VIEWS_JS, signature)
        if block is not None:
            body = _balanced(body, body.index(block) + len(block) - 1)
        assert f'offlineHint("{hint_id}")' in body, hint_id
        assert marker in body, hint_id
        assert f'id="{hint_id}"' not in INDEX_HTML, hint_id
        assert VIEWS_JS.count(f'"{hint_id}"') == 1, hint_id
    advanced = _function_source(VIEWS_JS, "export function renderMeetingMain(")
    assert 'advanced.unshift(offlineHint("advanced-offline-hint"));' in advanced

    # Vazio = oculto; offline, o texto aparece com contraste de superfície.
    assert ".offline-action-hint:empty { display: none; }" in APP_CSS
    assert re.search(r"\.offline-action-hint\s*\{[^}]*color:\s*var\(--ink-muted-light\)", APP_CSS)
    assert ".capture-tile .offline-action-hint { color: var(--ink-muted-dark); }" in APP_CSS

    # app.js escreve o texto em todas as dicas e liga cada botão à dica do próprio grupo.
    assert f'const OFFLINE_CAPTURE_HINT = "{CAPTURE_HINT}";' in APP_JS
    assert f'const OFFLINE_ACTION_HINT = "{ACTION_HINT}";' in APP_JS
    assert (
        'const CAPTURE_HINT_IDS = new Set(["capture-offline-hint", "consent-offline-hint"]);'
        in APP_JS
    )
    lock = _function_source(APP_JS, "function applyConnectivityLock(")
    _assert_in_order(lock, (
        'for (const hint of document.querySelectorAll(".offline-action-hint")) {',
        "CAPTURE_HINT_IDS.has(hint.id) ? OFFLINE_CAPTURE_HINT : OFFLINE_ACTION_HINT",
        'hint.textContent = offline ? text : "";',
        'for (const button of document.querySelectorAll("[data-requires-server]")) {',
        "const hintId = groupOfflineHint(button).id;",
        "addDescribedBy(button, hintId);",
        "removeDescribedBy(button, hintId);",
        "syncCaptureLock();",
        "syncImportLock();",
    ))
    assert '"server-offline-hint"' not in lock
    group = _function_source(APP_JS, "function groupOfflineHint(")
    _assert_in_order(group, (
        "for (let group = node.parentElement; group; group = group.parentElement) {",
        'group.querySelector(":scope > .offline-action-hint")',
        "return hint;",
        "return dom.serverOfflineHint;",
    ))
    capture = _function_source(APP_JS, "function syncCaptureLock(")
    assert 'toggleDescribedBy(dom.btnRecord, "capture-offline-hint", offline);' in capture
    # Reaplicado depois de cada render da reunião e do Histórico (dicas novas no DOM).
    meeting = _function_source(APP_JS, "function renderCurrentMeeting(")
    assert "applyConnectivityLock();" in meeting


def test_consent_start_and_retry_upload_lock_offline():
    hint = 'toggleDescribedBy(dom.consentStart, "consent-check-hint", !dom.consentCheck.checked);'
    assert hint in APP_JS
    capture = _function_source(APP_JS, "function syncCaptureLock(")
    _assert_in_order(capture, (
        "const offline = isOffline();",
        "dom.btnRetryUpload.disabled = state.uploading || offline;",
        'toggleDescribedBy(dom.btnRetryUpload, "upload-offline-hint", offline);',
        "dom.consentStart.disabled = offline || !dom.consentCheck.checked;",
        'toggleDescribedBy(dom.consentStart, "consent-offline-hint", offline);',
    ))
    # Com o diálogo aberto: a queda do PC passa por setBackendStatus → applyConnectivityLock.
    status = _function_source(APP_JS, "function setBackendStatus(")
    assert "applyConnectivityLock();" in status
    shell = _function_source(APP_JS, "function bindShell(")
    assert 'dom.consentCheck.addEventListener("change", () => syncCaptureLock());' in shell
    assert "dom.consentStart.disabled = !dom.consentCheck.checked" not in APP_JS
    consent = _function_source(APP_JS, "function askConsent(")
    _assert_in_order(consent, (
        "const onSubmit = (event) => {",
        "if (!dom.consentCheck.checked) {",
        "if (isOffline()) {",
        "return;",
        "finish({",
    ))
    # "Salvar áudio no aparelho" segue livre offline (CA-43.3).
    assert "dom.btnSaveRecording.disabled = false;" in APP_JS


# --- CA-40.1 -------------------------------------------------------------------------------


def test_offline_banner_focus_uses_light_surface_color():
    light = _css_rule(".offline-banner :focus-visible")
    assert "outline: 2px solid var(--ink-dark);" in light
    assert "outline-offset: 4px;" in light
    for selector in (".main-content :focus-visible", "dialog :focus-visible"):
        assert _css_rule(selector) == light, selector
    # O contorno do link de pular cai sobre o cabeçalho escuro.
    skip = _css_rule(".skip-link:focus-visible")
    assert "outline: 2px solid var(--ink-on-dark);" in skip
    # Regra base literal preservada (Onda 2 e verificador estático).
    assert re.search(
        r"\n:focus-visible\s*\{\s*outline:\s*2px solid currentColor;\s*outline-offset:\s*4px;\s*\}",
        APP_CSS,
    )
    assert "offline-banner" in _ancestors("btn-retry-connection")
    assert "conteudo" not in _ancestors("offline-banner")


# --- CA-P80.1 a CA-P80.3 -------------------------------------------------------------------


def test_advanced_options_auto_open_once_per_form_cycle():
    assert 'if (details === dom.consentAdvanced) $("consent-details").open = true;' in APP_JS
    sync = _function_source(APP_JS, "function syncAsrSelect(")
    _assert_in_order(sync, (
        "if (reset) {",
        "delete select.dataset.userChoice;",
        "details.open = false;",
        "delete details.dataset.autoOpenDone;",
        "select.value = views.defaultAsrProvider(state.health);",
        "hint.textContent = views.asrProviderHint(select.value, state.health);",
        "if (state.health && details && !details.dataset.autoOpenDone) {",
        'details.dataset.autoOpenDone = "true";',
        "if (details && !select.dataset.userChoice && "
        "views.requiresAsrDownload(select.value, state.health)) {",
        "details.open = true;",
    ))
    # Só uma abertura automática, e só dentro da trava do ciclo.
    assert sync.count("details.open = true;") == 1
    guard = sync.index("if (state.health && details && !details.dataset.autoOpenDone) {")
    assert sync.index("details.open = true;") > guard
    assert sync.count("autoOpenDone") == 3  # apaga no reset, confere e marca

    # Novos ciclos: carga (init), envio do arquivo e cada abertura do diálogo de aviso.
    init = _function_source(APP_JS, "async function init(")
    assert "syncAsrControls({ resetImport: true, resetConsent: true });" in init
    assert init.index("syncAsrControls({ resetImport: true") < init.index("await refreshHealth();")
    consent = _function_source(APP_JS, "function askConsent(")
    assert "syncAsrControls({ resetConsent: true });" in consent
    bind = _function_source(APP_JS, "function bindImport(")
    assert "syncAsrControls({ resetImport: true });" in bind
    # /health seguinte (visibilitychange, online, "Tentar de novo") só atualiza rótulo e dica.
    health = _function_source(APP_JS, "async function refreshHealth(")
    assert "syncAsrControls();" in health
    # Escolher outro modo encerra a abertura automática: a troca não passa `details`.
    select = _function_source(APP_JS, "function bindAsrSelect(")
    assert 'select.dataset.userChoice = "1";' in select
    assert "syncAsrSelect(select, hint);" in select


# --- Nit 2 do review do PR #87 -------------------------------------------------------------


def test_reconnect_keeps_open_details_and_unsaved_speaker_names():
    reload = _function_source(APP_JS, "function reloadCurrentView(")
    assert "loadMeeting(route.id, { keepUi: true });" in reload
    retry = _function_source(APP_JS, "async function retryConnection(")
    assert "reloadCurrentView();" in retry
    assert 'window.addEventListener("online", () => retryConnection(' in APP_JS

    load = _function_source(APP_JS, "async function loadMeeting(")
    assert "keepUi = false } = {}) {" in load
    _assert_in_order(load, (
        "const detail = await callApi(() => api.getMeeting(meetingId));",
        "const ui = keepUi ? readMeetingUi() : null;",
        "state.detail = detail;",
        "renderCurrentMeeting();",
        "if (ui) {",
        "restoreMeetingUi(ui);",
    ))
    # Fora da reconexão (rota, polling, ações), o render segue como antes.
    assert load.count("readMeetingUi()") == 1

    read = _function_source(APP_JS, "function readMeetingUi(")
    _assert_in_order(read, (
        "const speakers = state.detail ? state.detail.speakers : [];",
        "speaker.display_name || speaker.default_label",
        'dom.meetingView.querySelectorAll("details[id]")',
        "details.set(node.id, node.open);",
        'dom.meetingView.querySelectorAll("input[data-speaker-key]")',
        "if (input.value !== saved.get(input.dataset.speakerKey)) {",
        "names.set(input.dataset.speakerKey, input.value);",
    ))
    restore = _function_source(APP_JS, "function restoreMeetingUi(")
    _assert_in_order(restore, (
        'dom.meetingView.querySelectorAll("details[id]")',
        "if (details.has(node.id)) {",
        "node.open = details.get(node.id);",
        'dom.meetingView.querySelectorAll("input[data-speaker-key]")',
        "input.value = names.get(input.dataset.speakerKey);",
        "syncSpeakersLock();",
    ))
    # Os acordeões e os campos de nome têm a chave que o restauro usa.
    support = _function_source(VIEWS_JS, "function supportCard(")
    assert 'el("details", { className, attrs: { id }' in support
    speakers = _function_source(VIEWS_JS, "function speakersForm(")
    assert "dataset: { speakerKey: speaker.speaker_key }" in speakers
