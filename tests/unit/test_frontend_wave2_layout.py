"""Onda 2 / hierarquia-ata-ui, fatia H3: contratos estáticos da tela da reunião.

- RF-01 (#38): ata no topo em ordem real de DOM e apoio em 3 acordeões fechados.
- RF-02 (#45): barra de ações no topo da ata, sem jargão de formato.
- RF-03 (#47): Salvar/Cancelar numa barra fixa do editor.
- Risco 2: "Incluir transcrição" controla `#apoio-transcricao` na impressão (Chromium e WebKit).
- Nits do review da H2: rótulos com `health`, aviso de download anunciável e modo não pronto
  visível nas opções avançadas.

Sem node no host: as checagens leem o código-fonte servido (mesmo padrão das fatias H1/H2).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
VIEWS_JS = (FRONTEND / "js" / "views.js").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")
PRINT_CSS = (FRONTEND / "css" / "print.css").read_text(encoding="utf-8")

FORMAT_JARGON = (".md", "Markdown", "JSON")


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _string_literals(source: str) -> list[str]:
    """Literais de string e template JS (o texto que pode chegar à tela)."""
    return [
        match.group(2)
        for match in re.finditer(r"([\"'`])((?:\\.|(?!\1).)*)\1", source)
    ]


def _assert_in_order(source: str, markers: tuple[str, ...]) -> None:
    position = 0
    for marker in markers:
        found = source.find(marker, position)
        assert found >= 0, f"fora de ordem ou ausente: {marker!r}"
        position = found + len(marker)


def _inline_print_block() -> str:
    # Bloco que saiu do `index.html` (V3): o último `@media print` do fim do print.css.
    last = PRINT_CSS[PRINT_CSS.rindex("@media print"):]
    block = re.fullmatch(r"@media print\s*\{(.*?)\n\}\s*", last, re.S)
    assert block is not None
    return block.group(1)


# --- RF-01 (#38): ata no topo e apoio recolhido -------------------------------------------------


def test_delivery_surface_is_dynamic_only_inverse_of_h2_contract():
    """Contrato invertido do plan.md §4.4 (substitui test_h2_keeps_delivery_surface_for_h3)."""
    assert 'id="entrega"' not in INDEX_HTML
    assert "#entrega" not in INDEX_HTML
    assert '$("entrega")' not in APP_JS
    main = _function_source(VIEWS_JS, "export function renderMeetingMain(")
    assert 'id: "entrega"' in main
    assert '"delivery-surface"' in main
    assert '"aria-label": "Ata da reunião"' in main
    assert VIEWS_JS.count('id: "entrega"') == 1
    assert main.index('id: "entrega"') < main.index('"support-section"')


def test_index_drops_static_delivery_surface_and_print_order_hack():
    assert 'id="entrega"' not in INDEX_HTML
    print_block = _inline_print_block()
    assert "order" not in print_block
    assert "display: flex" not in print_block
    assert (
        ".tab-bar, .notice, .health-status, #processamento { display: none !important; }"
        in print_block
    )
    # O <main> segue único e a tela da reunião continua dentro dele.
    assert INDEX_HTML.count("<main ") == 1
    assert INDEX_HTML.index('id="view-reuniao"') < INDEX_HTML.index("</main>")


def test_meeting_header_is_compact_with_ready_badge_and_no_engine_name():
    header = _function_source(VIEWS_JS, "function meetingHeader(meeting, { minutes = null } = {})")
    _assert_in_order(header, (
        '"data-meeting-title": ""',
        'if (meeting.status === "completed" && minutes) {',
        'className: "meeting-ready-badge"',
        'minutes.is_edited ? "Ata pronta · editada" : "Ata pronta"',
        'className: "meeting-meta-compact"',
        "formatDateTime(meeting.created_at)",
        "` · ${formatDuration(meeting.duration_sec)} · ${origin}`",
    ))
    assert 'tabindex: "-1"' in header
    for removed in ("asr_provider", "Modo de transcrição", "meta-list", "<dl", '"dl"'):
        assert removed not in header, removed


def test_render_meeting_main_puts_minutes_first_then_three_closed_accordions():
    main = _function_source(VIEWS_JS, "export function renderMeetingMain(")
    assert "{ editing = false, includeTranscript = false, health = null } = {}," in main
    _assert_in_order(main, (
        "container.append(meetingHeader(meeting, { minutes: detail.minutes }));",
        'if (meeting.status !== "completed") {',
        "const processingCard = renderProcessingCard(meeting, handlers);",
        "container.append(processingCard);",
        "return;",
        "renderDelivery(deliveryNode, detail, handlers, { editing, includeTranscript, health });",
        "deliveryNode,",
        'el("div", { className: "support-section" }',
        'supportCard("apoio-participantes"',
        "`Participantes (${speakerCount}) · Renomear falantes`",
        "speakersForm(detail.speakers, detail.segments, handlers)",
        'supportCard("apoio-transcricao"',
        'className: "screen-only"',
        '`Transcrição completa (${segmentCount} ${segmentCount === 1 ? "fala" : "falas"})`',
        "transcriptSection(detail.segments, detail.speakers, { includeTranscript })",
        'className: includeTranscript ? "card support-card" : '
        '"card support-card print-exclude"',
        "open: Boolean(includeTranscript),",
        'supportCard("opcoes-avancadas-reuniao"',
        '"Opções avançadas da reunião"',
    ))
    # Nada de formulário acima da ata: speakers/reprocesso só depois de #entrega.
    assert main.index("deliveryNode,") < main.index('supportCard("apoio-participantes"')
    assert "style" not in main and "order" not in main


def test_support_cards_are_closed_details_and_screen_only_by_default():
    card = _function_source(VIEWS_JS, "function supportCard(")
    assert '{ className = "card support-card screen-only", open = false } = {}' in card
    assert 'el("details", { className, attrs: { id }, props: { open } }' in card
    speakers = _function_source(VIEWS_JS, "function speakersForm(")
    assert '"card' not in speakers, "speakersForm não repete a classe card dentro do acordeão"


def test_advanced_options_hold_reprocess_regenerate_and_danger_footer():
    main = _function_source(VIEWS_JS, "export function renderMeetingMain(")
    _assert_in_order(main, (
        "const advanced = [reprocessWithEngine(meeting, handlers, { health })];",
        "if (detail.minutes) {",
        "text: REGENERATE_BUTTON_LABEL",
        "handlers.onRegenerate(event.currentTarget)",
        'el("div", { className: "danger-footer" }',
        'className: "btn-tertiary-danger"',
        'text: "Excluir definitivamente"',
        "handlers.onDelete(meeting, event.currentTarget)",
    ))
    reprocess = _function_source(VIEWS_JS, "function reprocessWithEngine(")
    assert 'return el("section", { attrs: { id: "reprocessar-motor"' in reprocess
    assert 'el("details"' not in reprocess
    assert 'el("summary"' not in reprocess


def test_minutes_article_moves_header_and_participants_to_print_only():
    article = _function_source(VIEWS_JS, "function minutesArticle(detail)")
    for title in ("Cabeçalho", "Participantes"):
        section = re.search(
            rf'minutesSection\("{title}",.*?\{{ className: "print-only" \}}\)\);', article, re.S
        )
        assert section is not None, title
    for title in ("Resumo executivo", "Tópicos e decisões", "Ações e próximos passos"):
        section = re.search(rf'minutesSection\("{title}",.*?\)\);\n', article, re.S)
        assert section is not None, title
        assert "print-only" not in section.group(0), title
    helper = _function_source(VIEWS_JS, "function minutesSection(")
    assert 'return el("section", { className }' in helper


def test_minutes_title_is_not_repeated_on_screen_and_focus_goes_to_meeting_title():
    article = _function_source(VIEWS_JS, "function minutesArticle(detail)")
    assert (
        'el("h2", { className: "print-only", text: meeting.title || "Ata de reunião", '
        'attrs: { id: "minutes-heading" } })'
    ) in article
    assert 'className: "edited-flag print-only"' in article
    assert '"aria-labelledby": "minutes-heading"' in article
    # O h2 da ata some em tela; o foco volta ao título visível da reunião.
    assert '$("minutes-heading")' not in APP_JS
    helper = _function_source(APP_JS, "function focusMeetingTitle()")
    assert 'focusElement(dom.meetingView.querySelector("[data-meeting-title]"));' in helper
    for name in ("function handleCancelEdit()", "async function handleSaveMinutes(",
                 "async function handleRegenerate("):
        assert "focusMeetingTitle();" in _function_source(APP_JS, name), name


# --- RF-02 (#45): barra de ações no topo da ata -------------------------------------------------


def test_delivery_actions_bar_order_classes_and_plain_labels():
    bar = _function_source(VIEWS_JS, "function deliveryActionsBar(")
    assert (
        'const canNativeShare = typeof navigator !== "undefined" && '
        'typeof navigator.share === "function";'
    ) in bar
    _assert_in_order(bar, (
        'className: "delivery-actions-bar"',
        'el("div", { className: "btn-row" }',
        'exportButton("Compartilhar", "share", "delivery-share")',
        'exportButton("Copiar texto", "copy", "btn-primary delivery-copy")',
        'text: "Editar ata"',
        "handlers.onEditMinutes()",
        'el("details", { className: "delivery-more", attrs: { id: "delivery-more" } }',
        'el("summary", { text: "Mais", icon: "mais" })',
        'exportButton("Baixar arquivo de texto", "download")',
        'exportButton("Imprimir / PDF", "print")',
        'el("label", { className: "check-row", attrs: { for: "include-transcript" } }',
        '"Incluir a transcrição completa no envio, no arquivo e na impressão"',
        "status,",
    ))
    assert '"data-export-action": action' in bar
    assert 'attrs: { role: "status", "aria-live": "polite" }' in bar
    assert "dataset: { nativeShare: canNativeShare }" in bar
    assert "handlers.onToggleTranscript(event.currentTarget.checked)" in bar
    for literal in _string_literals(bar):
        for word in FORMAT_JARGON:
            assert word not in literal, f"{word!r} em {literal!r}"


def test_delivery_renders_actions_bar_before_minutes_and_drops_old_panel():
    delivery = _function_source(VIEWS_JS, "function renderDelivery(")
    _assert_in_order(delivery, (
        "if (editing) {",
        "container.append(minutesEditor(detail, handlers));",
        "deliveryActionsBar(detail, { includeTranscript }, handlers),",
        "minutesArticle(detail),",
    ))
    for removed in ("function exportPanel", "Baixar .md", "Imprimir ou salvar PDF",
                    "Compartilhar a ata", "Excluir esta reunião"):
        assert removed not in VIEWS_JS, removed
    assert "export function renderDelivery" not in VIEWS_JS


def test_export_feedback_messages_have_no_format_jargon():
    export = _function_source(APP_JS, "async function handleExport(")
    assert 'status.textContent = "Arquivo de texto baixado.";' in export
    assert (
        '"Compartilhamento nativo indisponível neste navegador; o texto da ata foi copiado."'
        in export
    )
    assert "const filename = hasMinutes ? `${title}.md` : `transcricao-${title}.md`;" in export
    assert "triggerMarkdownDownload(markdown, filename);" in export
    assert "Arquivo .md gerado." not in APP_JS
    visible = [
        literal for literal in _string_literals(export)
        if " " in literal  # mensagens de tela; nomes de arquivo/ação não têm espaço
    ]
    assert visible, "esperava mensagens de status em handleExport"
    for literal in visible:
        for word in FORMAT_JARGON:
            assert word not in literal, f"{word!r} em {literal!r}"


# --- RF-03 (#47): barra fixa do editor ----------------------------------------------------------


def test_minutes_editor_groups_cancel_save_and_status_in_sticky_bar():
    editor = _function_source(VIEWS_JS, "function minutesEditor(")
    _assert_in_order(editor, (
        "actionsSet,",
        'el("div", { className: "editor-sticky-bar glass", attrs: { id: "editor-sticky-bar" } }, [',
        'el("div", { className: "btn-row" }, [',
        'text: "Cancelar"',
        'attrs: { type: "button", id: "btn-cancel-edit" }',
        "onCancelEdit()",
        'className: "btn-primary"',
        'text: "Salvar ata"',
        'attrs: { type: "submit", id: "btn-save-minutes" }',
        "status,",
    ))
    assert 'attrs: { id: "editor-status", role: "status", "aria-live": "polite" }' in editor
    assert 'className: "minutes-editor"' in editor


# --- app.js: montagem única, acordeões e impressão (Risco 2/3) ---------------------------------


def test_app_renders_meeting_through_render_meeting_main_only():
    assert '$("entrega")' not in APP_JS
    assert "dom.delivery" not in APP_JS
    assert "views.renderDelivery" not in APP_JS
    assert 'importAdvanced: $("import-advanced-options"),' in APP_JS
    assert 'consentAdvanced: $("consent-advanced-options"),' in APP_JS
    render = _function_source(APP_JS, "function renderCurrentMeeting()")
    assert (
        "views.renderMeetingMain(dom.meetingView, detail, meetingHandlers, {\n"
        "    editing: state.editing,\n"
        "    includeTranscript: state.includeTranscript,\n"
        "    health: state.health,\n"
        "  });"
    ) in render
    for name in ("function leaveMeeting()", "function purgeMeetingState(meetingId)"):
        assert "views.clear(dom.meetingView);" in _function_source(APP_JS, name), name


def test_rename_reopens_participants_accordion_before_focus():
    rename = _function_source(APP_JS, "async function handleRename(")
    _assert_in_order(rename, (
        "renderCurrentMeeting();",
        'const participants = $("apoio-participantes");',
        "participants.open = true;",
        'focusElement($("speakers-heading"));',
    ))


def test_include_transcript_syncs_details_on_change_print_button_and_beforeprint():
    toggle = _function_source(APP_JS, "function handleToggleTranscript(checked)")
    _assert_in_order(toggle, (
        "state.includeTranscript = checked;",
        'transcript.classList.toggle("is-hidden", !checked);',
        'const details = $("apoio-transcricao");',
        'details.classList.toggle("print-exclude", !checked);',
        "if (checked) {",
        "details.open = true;",
    ))
    prepare = _function_source(APP_JS, "function prepareTranscriptForPrint()")
    _assert_in_order(prepare, (
        'const details = $("apoio-transcricao");',
        'const transcript = $("transcricao");',
        "if (!details || !transcript) {",
        "const include = Boolean(state.includeTranscript);",
        'transcript.classList.toggle("is-hidden", !include);',
        'details.classList.toggle("print-exclude", !include);',
        "if (include) {",
        "details.open = true;",
    ))
    export = _function_source(APP_JS, "async function handleExport(")
    _assert_in_order(export, (
        'if (action === "print") {',
        "prepareTranscriptForPrint();",
        "triggerPrintPdf();",
    ))
    shell = _function_source(APP_JS, "function bindShell()")
    assert 'window.addEventListener("beforeprint", prepareTranscriptForPrint);' in shell


def test_print_contract_does_not_depend_on_order_or_details_content():
    # WebKit: sem `order` flexbox nem `::details-content`; o <details> é aberto via JS.
    for source in (PRINT_CSS, _inline_print_block()):
        assert "::details-content" not in source
        assert not re.search(r"(?<![-\w])order\s*:", source)
    assert ".support-card.print-exclude" in PRINT_CSS
    assert "#apoio-transcricao:not(.print-exclude)" in PRINT_CSS
    assert ".transcript.is-hidden" in PRINT_CSS


# --- Nits do review da H2 -----------------------------------------------------------------------


def test_reprocess_labels_receive_health():
    reprocess = _function_source(APP_JS, "async function handleReprocess(")
    assert "views.asrProviderLabel(provider || meeting.asr_provider, state.health)" in reprocess
    assert "views.asrProviderLabel(provider, state.health)" in reprocess
    # Nenhuma chamada no app.js sem o estado real dos modos.
    assert not re.search(r"asrProviderLabel\([^,()]*\)", APP_JS)


def test_reprocess_download_warning_is_shown_before_its_text_is_written():
    reprocess = _function_source(VIEWS_JS, "function reprocessWithEngine(")
    assert 'id: "reprocess-download-warning", role: "status", "aria-live": "polite"' in reprocess
    _assert_in_order(reprocess, (
        "const sync = () => {",
        "window.clearTimeout(warningTimer);",
        'warning.textContent = "";',
        "warning.hidden = !needsDownload;",
        "if (message) {",
        "warningTimer = window.setTimeout(() => {",
        "warning.textContent = message;",
    ))


def test_preselected_mode_not_ready_opens_advanced_options():
    sync = _function_source(APP_JS, "function syncAsrSelect(")
    assert "{ reset = false, details = null } = {}" in sync
    _assert_in_order(sync, (
        "if (reset) {",
        "delete select.dataset.userChoice;",
        "details.open = false;",
        "select.value = views.defaultAsrProvider(state.health);",
        "for (const option of Array.from(select.options)) {",
        "option.textContent = views.asrProviderLabel(option.value, state.health);",
        "hint.textContent = views.asrProviderHint(select.value, state.health);",
        "if (details && !select.dataset.userChoice && "
        "views.requiresAsrDownload(select.value, state.health)) {",
        "details.open = true;",
    ))
    controls = _function_source(APP_JS, "function syncAsrControls(")
    assert "details: dom.importAdvanced" in controls
    assert "details: dom.consentAdvanced" in controls


# --- Segurança ----------------------------------------------------------------------------------


def test_no_inner_html_in_meeting_ui():
    for name, source in (("views.js", VIEWS_JS), ("app.js", APP_JS)):
        assert "innerHTML" not in source, name
        assert "insertAdjacentHTML" not in source, name
