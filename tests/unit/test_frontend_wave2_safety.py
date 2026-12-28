"""Onda 2 / hierarquia-ata-ui, fatia H2: contratos estáticos de segurança da interface.

- RF-06 (#29): seletores de modo de transcrição recolhidos e sem jargão no caminho principal.
- RF-04 (#42): reprocessamento pré-seleciona um modo pronto e avisa antes do download de ~340 MB.
- RF-05 (#44): ações destrutivas discretas, sem apagar os marcadores de #30.
- Service Worker com cache versionado (o número exato fica em test_frontend_shell_cache.py).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")
VIEWS_JS = (FRONTEND / "js" / "views.js").read_text(encoding="utf-8")
SW_JS = (FRONTEND / "sw.js").read_text(encoding="utf-8")

JARGON = ("ASR", "faster-whisper", "Cohere", "Nano", "450M")


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _string_literals(source: str) -> list[str]:
    """Literais de string e template JS (para checar o texto que chega à tela)."""
    return [
        match.group(2)
        for match in re.finditer(r"([\"'`])((?:\\.|(?!\1).)*)\1", source)
    ]


class _AdvancedOptionsParser(HTMLParser):
    """Coleta os `<details>` e a cadeia de ancestrais de cada elemento com `id`."""

    VOID = frozenset({"input", "img", "br", "hr", "meta", "link", "source", "wbr", "col", "area"})

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[tuple[str, dict[str, str | None]]] = []
        self.details: dict[str, dict[str, str | None]] = {}
        self.ancestors: dict[str, list[str]] = {}
        self.text_by_id: dict[str, list[str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        element_id = attributes.get("id")
        if element_id:
            self.ancestors[element_id] = [
                str(parent.get("id")) for _, parent in self.stack if parent.get("id")
            ]
        if tag == "details" and element_id:
            self.details[element_id] = attributes
        if tag not in self.VOID:
            self.stack.append((tag, attributes))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data: str) -> None:
        for _, attributes in self.stack:
            element_id = attributes.get("id")
            if element_id:
                self.text_by_id.setdefault(str(element_id), []).append(data)


def _parsed_index() -> _AdvancedOptionsParser:
    parser = _AdvancedOptionsParser()
    parser.feed(INDEX_HTML)
    return parser


# --- RF-06 (#29): opções avançadas recolhidas e linguagem de benefício -------------------------


def test_engine_selectors_live_inside_closed_advanced_options():
    parsed = _parsed_index()

    for details_id, prefix in (
        ("import-advanced-options", "import"),
        ("consent-advanced-options", "consent"),
    ):
        attributes = parsed.details.get(details_id)
        assert attributes is not None, details_id
        assert "advanced-options" in str(attributes.get("class", "")).split()
        assert "open" not in attributes, f"{details_id} deve iniciar fechado"
        for control in (f"{prefix}-asr-provider", f"{prefix}-asr-hint"):
            assert details_id in parsed.ancestors[control], control

    assert parsed.ancestors["import-advanced-options"][-1] == "import-form"
    assert "consent-details" in parsed.ancestors["consent-advanced-options"]
    assert "open" not in parsed.details["consent-details"]
    assert "consent-form" in parsed.ancestors["consent-advanced-options"]
    assert INDEX_HTML.count("<summary>Opções avançadas de transcrição") == 2


def test_engine_options_keep_api_values_and_use_benefit_labels():
    for select_id in ("import-asr-provider", "consent-asr-provider"):
        block = re.search(rf'<select id="{select_id}"[^>]*>(.*?)</select>', INDEX_HTML, re.S)
        assert block is not None, select_id
        option_re = r'<option value="([^"]+)"( selected)?>([^<]*)</option>'
        options = re.findall(option_re, block.group(1))
        assert options == [
            ("faster_whisper", " selected", "Padrão rápido (já pronto no PC)"),
            ("cohere_transcribe", "", "Alternativo para português (baixa ~340 MB no 1º uso)"),
        ]


def test_main_path_shows_no_engine_jargon():
    hidden_blocks = r"<style>.*?</style>|<script.*?</script>|<!--.*?-->"
    visible_shell = re.sub(hidden_blocks, "", INDEX_HTML, flags=re.S)
    visible_shell = re.sub(r"<[^>]+>", " ", visible_shell)
    for word in JARGON:
        assert word not in visible_shell, word

    for literal in _string_literals(VIEWS_JS):
        for word in JARGON:
            assert word not in literal, f"{word!r} em {literal!r}"


def test_engine_labels_hints_and_preparing_hint_follow_spec():
    label = _function_source(VIEWS_JS, "export function asrProviderLabel(provider, health = null)")
    assert '"Padrão rápido (já pronto no PC)"' in VIEWS_JS
    assert '"Alternativo para português (já pronto no PC)"' in VIEWS_JS
    pending = "`Alternativo para português (baixa ~${asrDownloadSizeMb(status)} MB no 1º uso)`"
    assert pending in label
    assert "status?.ready === true" in label
    assert "COHERE_DOWNLOAD_SIZE_MB = 340" in VIEWS_JS
    assert (
        'const PREPARING_MODEL_HINT = "Primeiro uso do modo alternativo: '
        "baixando o modelo (~340 MB) para o PC. Acontece uma única vez; "
        'depois tudo roda 100% local.";'
    ) in VIEWS_JS
    assert "export function asrProviderHint(provider, health)" in VIEWS_JS


def test_privacy_runtime_uses_plain_labels():
    rows = _function_source(VIEWS_JS, "function asrAvailabilityRows(health)")
    runtime = _function_source(VIEWS_JS, "export function renderPrivacyRuntime(")
    assert '["Transcrição padrão", asrProviderLabel(defaultAsrProvider(health), health)]' in runtime
    assert "asrProviderLabel(item.id, health)" in rows
    assert "GB livres" in runtime and " / 1024" in runtime
    assert "Protegido por código (aparelho conectado)" in runtime
    assert "Motor" not in runtime + rows
    assert "asr_model" not in runtime


# --- RF-04 (#42): reprocessamento seguro --------------------------------------------------------


def test_safe_default_reprocess_provider_matches_spec_order():
    source = _function_source(
        VIEWS_JS, "export function safeDefaultReprocessProvider(meeting, health = null)"
    )
    ordered = (
        "const providers = Array.isArray(health?.asr_providers) ? health.asr_providers : [];",
        "if (entry) {",
        "return Boolean(entry.ready);",
        "return id === DEFAULT_ASR_PROVIDER;",
        "const current = isAsrProvider(meeting?.asr_provider) ? meeting.asr_provider : "
        "DEFAULT_ASR_PROVIDER;",
        "if (isReady(current)) {",
        "return current;",
        "item.is_default && item.ready",
        "return readyDefault.id;",
        "isAsrProvider(item.id) && item.ready);",
        "return anyReady ? anyReady.id : DEFAULT_ASR_PROVIDER;",
    )
    position = 0
    for marker in ordered:
        found = source.find(marker, position)
        assert found >= 0, marker
        position = found + len(marker)


def test_requires_asr_download_flags_unready_and_unconfirmed_alternative():
    source = _function_source(
        VIEWS_JS, "export function requiresAsrDownload(provider, health = null)"
    )
    assert "const status = asrProviderStatus(provider, health);" in source
    assert "if (status && !status.ready) {" in source
    assert 'return provider === "cohere_transcribe" && status?.ready !== true;' in source


def test_reprocess_preselects_ready_mode_and_warns_before_download():
    source = _function_source(VIEWS_JS, "function reprocessWithEngine(")
    assert "select.value = safeDefaultReprocessProvider(meeting, health);" in source
    assert "ASR_PROVIDERS.find((provider) => provider !== current)" not in source
    assert 'id: "reprocess-download-warning", role: "status", "aria-live": "polite"' in source
    assert 'className: "notice"' in source
    assert "const needsDownload = requiresAsrDownload(select.value, health);" in source
    assert "warning.hidden = !needsDownload;" in source
    assert (
        "`Atenção: esta opção ainda não está baixada neste PC. Ao confirmar, "
        "será feito um download único de ~${size} MB antes da transcrição.`"
    ) in source
    assert (
        "confirm.textContent = needsDownload ? `Baixar (~${size} MB) e reprocessar` : "
        '"Reprocessar reunião";'
    ) in source
    assert 'id: "btn-reprocess-confirm"' in source
    assert "btn-primary" not in source
    assert "asrProvider: select.value," in source
    assert "confirmIfEdited" not in VIEWS_JS
    assert 'select.addEventListener("change", sync);' in source
    # O aviso é calculado já na montagem, antes de qualquer clique.
    assert source.index("sync();") < source.index('return el("section"')


# --- RF-05 (#44): ações destrutivas discretas ---------------------------------------------------


def test_history_delete_is_tertiary_and_keeps_accessible_name():
    source = _function_source(VIEWS_JS, "export function renderHistoryItem(")
    button = source[source.index('el("button", {'):]
    assert 'className: "btn-tertiary-danger",' in button
    assert 'text: "Excluir",' in button
    assert '"aria-label": `Excluir definitivamente: ${meeting.title || "reunião"}`' in button
    assert "onDelete(meeting, event.currentTarget)" in button
    assert "btn-primary" not in source


def test_processing_card_moves_delete_to_danger_footer_and_offers_safe_exit():
    source = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    actions_end = source.index("card.append(actions);")
    footer = source[actions_end:]
    assert 'href: "#/historico"' in source[:actions_end]
    assert 'text: "Voltar ao histórico"' in source[:actions_end]
    assert 'className: "button-link"' in source[:actions_end]
    assert 'el("div", { className: "danger-footer" }' in footer
    assert 'el("span", { className: "field-hint", text: "Apaga áudio e dados do PC." })' in footer
    assert 'className: "btn-tertiary-danger",' in footer
    assert 'text: "Excluir definitivamente",' in footer
    assert source.count("Excluir definitivamente") == 1
    assert "onDelete(meeting, event.currentTarget)" in footer


def test_processing_card_cohere_fallback_uses_plain_language():
    source = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    for marker in (
        '"O áudio continua guardado no PC. Processe agora no modo padrão, '
        'que já está pronto no PC, ou tente o modo alternativo de novo."',
        'text: "Processar no modo padrão (já pronto no PC)"',
        'onReprocess(meeting, event.currentTarget, { asrProvider: "faster_whisper" })',
        'text: "Tentar novamente no modo alternativo"',
        'onReprocess(meeting, event.currentTarget, { asrProvider: "cohere_transcribe" })',
    ):
        assert marker in source, marker


def test_processing_card_preserves_wave1_no_speech_markers():
    card_source = VIEWS_JS.partition("export function renderProcessingCard")[2].partition(
        "export function updateProcessingCard"
    )[0]
    for marker in (
        'const noSpeech = failed && meeting.error_code === "no_speech_detected";',
        '"Não encontramos fala neste áudio."',
        'text: "Processar novamente"',
        'text: "Gravar ou importar outro áudio"',
        'href: "#/gravar"',
        'text: "Excluir definitivamente"',
        'className: "notice"',
        'role: "status"',
    ):
        assert marker in card_source, marker
    assert "innerHTML" not in card_source


# --- Service Worker -----------------------------------------------------------------------------


def test_service_worker_cache_is_versioned_and_guards_kept():
    assert re.search(r'const CACHE_NAME = "cras-atas-shell-v\d+";', SW_JS)
    assert "cras-atas-shell-v3" not in SW_JS
    assert "const APP_SHELL = [" in SW_JS
    assert "SHELL_PATHS.has(url.pathname)" in SW_JS
    assert 'url.pathname.startsWith("/api/")' in SW_JS
    assert 'request.method !== "GET"' in SW_JS
