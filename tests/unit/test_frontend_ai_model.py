"""M3 (RF-06, RF-07, RF-09, RF-10): seletor de modelo e rótulo do modelo na ata.

Leitura estática e conferência dos contratos da tela da M3 (`intent/escolher-modelo-ia/plan.md`).
O comportamento interativo no navegador é provado em
`tests/integration/test_frontend_ai_minutes_browser.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _read(relative: str) -> str:
    return (FRONTEND / relative).read_text(encoding="utf-8").replace("\r\n", "\n")


API_JS = _read("js/api.js")
AI_SETTINGS = _read("js/ai-settings.js")
AI_TEXT = _read("js/ai-text.js")
VIEWS_JS = _read("js/views.js")
APP_JS = _read("js/app.js")
SW_JS = _read("sw.js")


def _function_body(source: str, signature: str) -> str:
    start = source.index(signature)
    depth = 0
    for index in range(source.index(") {\n", start) + 2, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"corpo de {signature!r} sem fim")


def test_minutes_origin_shows_model_or_not_recorded() -> None:
    """RF-06: quatro sufixos de modelo em Claude, ChatGPT e serviço externo; local intacta."""
    label_fn = _function_body(AI_TEXT, "export function minutesModelLabel(minutes)")
    assert 'if (reported) {\n    return reported;\n  }' in label_fn
    assert 'if (requested === "default") {\n    return "padrão da conta";\n  }' in label_fn
    assert 'if (requested) {\n    return `modelo pedido: ${requested}`;\n  }' in label_fn
    assert 'return "modelo não registrado";' in label_fn

    origin = _function_body(AI_TEXT, "export function minutesOriginText(minutes)")
    assert "const label = minutesModelLabel(minutes);" in origin
    assert (
        "return `Gerada por ${ai.name} (${lowerFirst(AI_EXPERIMENTAL_LABEL)}) "
        "· ${label}${edited}`;"
    ) in origin
    assert "return `Gerada por ${ai.name} · ${label}${edited}`;" in origin
    assert "return `${MINUTES_ORIGIN_EXTERNAL} · ${minutesModelLabel(minutes)}${edited}`;" in origin
    assert "return `${MINUTES_ORIGIN_LOCAL}${edited}`;" in origin
    assert (
        "return `${MINUTES_ORIGIN_LOCAL}${edited}. "
        "${aiFailureText(requested, minutes.fallback_reason)}`;"
    ) in origin


def test_api_has_set_ai_model_put_endpoint() -> None:
    """RF-09: setAiModel envia PUT /ai/{provider}/model com X-Cras-Local e corpo { model }."""
    body = _function_body(API_JS, "export function setAiModel(provider, model,")
    assert 'aiProviderPath(provider, "/model")' in body
    assert 'method: "PUT"' in body
    assert "headers: PC_ONLY_HEADERS" in body
    assert "body: { model }" in body


def test_exact_plan_texts_and_error_code() -> None:
    """Contratos de texto exatos da tabela Textos (M3) e código ai_model_invalid."""
    exact_snippets = (
        'ai_model_invalid: "Este modelo não está na lista. Atualize a tela."',
        'modelLabel: "Modelo"',
        'modelDefault: "Padrão da conta"',
        (
            'modelHint: "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode '
            'não oferecer todos. O consumo da conta muda conforme o modelo."'
        ),
        "modelReadOnly: (model) => `Modelo: ${model}`",
        "modelOptionUnavailable: (model) => `${model} (não disponível nesta versão)`",
        'modelManagedByEnv: "Definido no arquivo de configuração do PC."',
        (
            'modelManagedByEnvExperimental: " No teste experimental, deixe a variável do modelo '
            'vazia."'
        ),
        (
            "modelUnavailableNamed: (model) => `O modelo ${model} não está disponível para esta "
            "conta ou assinatura. Escolha outro modelo ou Padrão da conta em Ajustes.`"
        ),
        (
            'modelUnavailableDefault: "O modelo padrão desta conta não está disponível. Escolha '
            'um modelo em Ajustes."'
        ),
        (
            'modelUnavailableEnv: "O modelo definido no arquivo de configuração do PC não está '
            'disponível para esta conta ou assinatura."'
        ),
        (
            'modelUnavailableTryAnother: "Se continuar, escolha outro modelo ou Padrão da '
            'conta."'
        ),
    )
    for snippet in exact_snippets:
        assert snippet in AI_TEXT, f"texto ausente: {snippet}"


def test_ai_settings_renders_model_selector_from_data_only() -> None:
    """RF-06/RF-09/RF-10: seletor, somente leitura e .env decididos só pelos campos da API."""
    normalize = _function_body(AI_SETTINGS, "function normalizeProvider(id, raw, fallbackVersion)")
    for piece in (
        'model: typeof item.model === "string" && item.model ? item.model : null,',
        "modelOptions: Array.isArray(item.model_options)",
        "modelManagedByEnv: item.model_managed_by_env === true,",
        "modelUnavailable:",
    ):
        assert piece in normalize, piece

    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    model_block = item[item.index("const showModel ="):item.index("const buttons = [];")]
    assert "const showModel = !data.managedByEnv" in model_block
    assert (
        "item.modelManagedByEnv || item.modelOptions.length > 0 || item.model !== null"
        in model_block
    )
    assert '"claude"' not in model_block
    assert '"chatgpt"' not in model_block
    assert 'aiAction: "model"' in model_block
    assert '"data-requires-server": true' in model_block
    assert "T.modelOptionUnavailable(item.model)" in model_block
    assert "T.modelReadOnly(item.model || T.modelDefault)" in model_block
    assert "T.modelManagedByEnvExperimental" in model_block
    assert "T.modelHint" in model_block

    restore = _function_body(AI_SETTINGS, "function restoreFocus(key)")
    assert 'select[data-ai-action="${key.action}"][data-ai-provider="${key.provider}"]' in restore

    check = _function_body(AI_SETTINGS, "async function checkOrTest(action, providerId)")
    assert "aiModelUnavailableText(result.modelUnavailable)" in check

    has_choice = _function_body(AI_SETTINGS, "function hasModelChoice(providerId)")
    assert "item && item.model" in has_choice

    for source in (API_JS, AI_SETTINGS, AI_TEXT, VIEWS_JS, APP_JS):
        assert "innerHTML" not in source


def test_unavailable_texts_wired_in_views_and_app() -> None:
    """RF-07: views.js e app.js repassam model_unavailable e hasAppModel."""
    skipped = _function_body(AI_TEXT, "export function minutesSkippedText(provider, code,")
    assert 'if (code === "unavailable" && modelUnavailable) {' in skipped
    assert "A ata não foi gerada. ${aiModelUnavailableText(modelUnavailable)}" in skipped
    assert "A transcrição está salva." in skipped
    assert 'if (code === "unavailable" && hasAppModel) {' in skipped
    assert "${AI_SETTINGS_TEXT.modelUnavailableTryAnother}" in skipped

    kept = _function_body(AI_TEXT, "export function keptMinutesText(provider, code,")
    assert 'if (code === "unavailable" && modelUnavailable) {' in kept
    assert "${aiModelUnavailableText(modelUnavailable)} ${KEPT_MINUTES_ENDING}" in kept
    assert 'if (code === "unavailable" && hasAppModel) {' in kept

    delivery = _function_body(VIEWS_JS, "function renderDelivery(container, detail, handlers,")
    assert "modelUnavailable: detail.model_unavailable || null" in delivery
    assert "hasAppModel" in delivery

    regenerate = _function_body(APP_JS, "async function handleRegenerate(button)")
    assert "state.detail.minutes_skip_model_unavailable" not in regenerate
    assert "state.detail.model_unavailable = result.model_unavailable || null;" in regenerate
    assert "aiSettings.hasModelChoice(minutesProviderId())" in regenerate
    assert "aiSettings.hasModelChoice(state.detail.minutes_requested_provider)" in regenerate

    render_meeting = _function_body(APP_JS, "function renderCurrentMeeting()")
    assert "(!detail.minutes && detail.minutes_requested_provider) || minutesProviderId()" in (
        render_meeting
    )

    assert re.search(r'const CACHE_NAME = "cras-atas-shell-v43";', SW_JS)
