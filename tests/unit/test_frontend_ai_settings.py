"""Aba Ajustes, seção "Ata com IA" (F1; plan.md §4.9; RF-02 a RF-05, RF-11, RF-13).

Leitura estática do código da PWA (sem Node no CI), como os demais testes do frontend.
A rota continua `configuracoes`; na tela a aba se chama "Ajustes" (decisão 13 do plano).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_EXPERIMENTAL_CONSENT_VERSION,
)

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _read(relative: str) -> str:
    # O checkout no Windows pode trazer CRLF (core.autocrlf): compara sempre em LF.
    return (FRONTEND / relative).read_text(encoding="utf-8").replace("\r\n", "\n")


AI_TEXT = _read("js/ai-text.js")
AI_SETTINGS = _read("js/ai-settings.js")
API_JS = _read("js/api.js")
APP_JS = _read("js/app.js")
INDEX = _read("index.html")
APP_CSS = _read("css/app.css")
SW_JS = _read("sw.js")

# SHA-256 do trecho entre `// aviso:inicio` e `// aviso:fim` por versão do aviso. Mudou o texto?
# Suba AI_CONSENT_VERSION no front e no backend e acrescente a linha nova: nunca troque a antiga.
NOTICE_SHA256_BY_VERSION = {
    "2026-12": "fe39b09dc3955e248545e7c6800c8c752ecba7d7e1fd6095fe1d41ee2f157643",
    "2026-12-exp": "dad0c240280c353217951105a653733d71888f94d480dca27881d996569da7de",
}

# F1b (review do PR #126, ai-text.js:95): resumo com o `.env` valendo, verdadeiro com e sem
# `CRAS_ALLOW_EXTERNAL_LLM`.
ENV_SUMMARY = (
    "Definida no arquivo de configuração do PC. A IA desta aba não é usada; o arquivo decide"
    " se a ata é escrita por um serviço externo ou se fica só a transcrição."
)

STATUS_CODES = (
    "unknown",
    "connected",
    "cli_missing",
    "cli_unsupported",
    "not_logged_in",
    "session_expired",
    "auth_method_mismatch",
    "usage_limit",
    "refused",
    "timeout",
    "unavailable",
    "network",
    "invalid_output",
    "input_too_large",
    "turned_off",
)

HTTP_ERROR_CODES = (
    "ai_pc_only",
    "ai_consent_required",
    "ai_not_available",
    "ai_managed_by_env",
    "ai_busy",
    "minutes_changed",
    "ai_test_too_soon",
    "rate_limited",
    "ai_already_connected",
    "ai_login_in_progress",
    "ai_login_disabled",
    "ai_login_not_pending",
)


def _notice_excerpt() -> str:
    match = re.search(r"// aviso:inicio\n(.*?)// aviso:fim\n", AI_TEXT, re.S)
    assert match, "trecho do aviso sem os marcadores // aviso:inicio e // aviso:fim"
    return match.group(1)


def _object_block(name: str) -> str:
    match = re.search(rf"export const {name} = Object\.freeze\(\{{\n(.*?)\n\}}\);", AI_TEXT, re.S)
    assert match, f"{name} não encontrado em ai-text.js"
    return match.group(1)


def _function_body(source: str, signature: str) -> str:
    start = source.index(signature)
    depth = 0
    # A chave do corpo é a de ") {" no fim da assinatura, não a de um parâmetro `{ signal }`.
    for index in range(source.index(") {\n", start) + 2, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"corpo de {signature!r} sem fim")


def _element(markup: str, element_id: str) -> str:
    match = re.search(rf'<[a-z0-9]+ [^>]*id="{element_id}"[^>]*>', markup)
    assert match, f"#{element_id} não encontrado"
    return match.group(0)


# --- Textos por estado (RF-05, CA-ATA-13) ---------------------------------------------------


def test_every_status_has_portuguese_text() -> None:
    statuses = _object_block("AI_STATUS_TEXT")
    for code in STATUS_CODES:
        match = re.search(rf'^  {code}: "([^"]+)",$', statuses, re.M)
        assert match, f"estado {code} sem texto na tela"
        text = match.group(1)
        assert text[0].isupper() and text.endswith("."), f"{code}: frase em português completa"
        assert code not in text, f"{code}: a tela nunca mostra o código cru"
    errors = _object_block("AI_HTTP_ERROR_TEXT")
    for code in HTTP_ERROR_CODES:
        assert re.search(rf'^  {code}: "[^"]+\.",$', errors, re.M), f"erro {code} sem texto"
    # Código desconhecido cai num texto genérico, nunca no código vindo do servidor.
    assert "Object.hasOwn(AI_STATUS_TEXT, code)" in AI_TEXT
    assert ": AI_SETTINGS_TEXT.unknownStatus;" in AI_TEXT
    assert ": AI_SETTINGS_TEXT.actionFailed;" in AI_TEXT
    assert 'AI_NOT_EVALUATED_TEXT = "Ainda não disponível."' in AI_TEXT
    # A tela só usa esses textos: nunca a mensagem que veio na resposta do servidor.
    assert ".message" not in AI_SETTINGS
    assert "error.payload" not in AI_SETTINGS


def test_get_failure_explains_and_offers_no_action() -> None:
    load = _function_body(AI_SETTINGS, "async function load()")
    assert "renderExplanation(T.notFound)" in load
    assert "renderExplanation(T.loadFailed)" in load
    assert "renderExplanation(T.offline)" in load
    explanation = _function_body(AI_SETTINGS, "function renderExplanation(message)")
    assert 'dom.panel.replaceChildren(el("p"' in explanation
    assert "button" not in explanation
    # Resposta sem o formato do contrato também vira explicação, sem botões.
    assert 'throw new TypeError("Resposta da ata com IA inválida.")' in AI_SETTINGS
    assert "notFound:" in AI_TEXT and "loadFailed:" in AI_TEXT


def test_phone_sees_pc_only_hint_and_keeps_turn_off() -> None:
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    manage = item.index("if (data.canManage) {")
    blocked = item.index("text: T.manageBlocked[data.manageBlockedReason] || T.pcOnly,")
    turn_off = item.index('buttons.push(actionButton("off", provider));')
    # "Desligar" fica fora do `if (canManage)`: o celular pareado também desliga (D8).
    assert manage < blocked < turn_off
    assert item.index("if (active) {") > blocked
    assert 'pcOnly: "Faça isso no PC' in AI_TEXT
    # D11: o motivo vem do servidor; sem motivo reconhecido, o aviso antigo fica de reserva.
    assert "T.manageBlocked[data.manageBlockedReason] || T.pcOnly" in _after(
        item, "if (data.canManage) {", 'buttons.push(actionButton("off", provider));'
    )


def test_blocked_reason_has_text() -> None:
    """CA-ATA-26 (tela): os cinco motivos e o fallback têm texto próprio; só eles passam."""
    texts = _object_block("AI_SETTINGS_TEXT")
    blocked = re.search(r"  manageBlocked: Object\.freeze\(\{\n(.*?)\n  \}\),", texts, re.S)
    assert blocked, "manageBlocked sem os textos por motivo"
    expected = {
        "remote_disabled": (
            "Para ligar pelo celular, ative uma vez no PC (veja o guia) e reinicie o app."
        ),
        "pairing_required": "Configure o pareamento no PC para ligar pelo celular.",
        "public_access": "Pela internet pública, só dá para desligar.",
        "https_required": "Para ligar pelo celular, abra o app pelo endereço https do PC.",
        "cross_origin": "Para ligar, abra o app direto pelo endereço do PC.",
    }
    for reason, text in expected.items():
        assert f'    {reason}: "{text}"' in blocked.group(1), reason
    normalize = _function_body(AI_SETTINGS, "function normalizeSettings(raw)")
    assert (
        "const manageBlockedReason = BLOCKED_REASONS.includes(raw.manage_blocked_reason)"
        in normalize
    )
    assert "? raw.manage_blocked_reason\n    : null;" in normalize
    assert (
        'const BLOCKED_REASONS = Object.freeze([\n'
        '  "remote_disabled",\n'
        '  "pairing_required",\n'
        '  "public_access",\n'
        '  "https_required",\n'
        '  "cross_origin",\n'
        "]);"
    ) in AI_SETTINGS
    assert "manageBlockedReason," in normalize
    # O texto do motivo aparece no cartão; "Desligar" continua fora do `if (canManage)`.
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    assert "text: T.manageBlocked[data.manageBlockedReason] || T.pcOnly," in item
    assert item.index("if (data.canManage) {") < item.index("T.manageBlocked") < item.index(
        'buttons.push(actionButton("off", provider));'
    )
    # O limite remoto tem texto próprio, nunca o texto genérico nem a mensagem do servidor.
    errors = _object_block("AI_HTTP_ERROR_TEXT")
    assert (
        '  rate_limited: "Muitas ações seguidas. Espere um minuto e tente de novo."' in errors
    )


def test_phone_dialog_line_is_outside_notice() -> None:
    """CA-ATA-26 (tela): no celular, a explicação de "este PC" fica fora do aviso versionado."""
    line = 'No celular: onde o aviso diz "este PC", é o computador onde o app roda.'
    assert line not in _notice_excerpt(), "a linha do celular fora dos marcadores aviso:"
    assert line not in _experimental_excerpt()
    assert f"  phoneNotice: '{line}'," in AI_TEXT
    assert AI_TEXT.count("onde o aviso diz") == 1
    # Fora do loopback (PC direto): 127.0.0.1, localhost ou [::1] não mostram a linha.
    assert (
        'const LOCAL_HOSTNAMES = Object.freeze(["127.0.0.1", "localhost", "[::1]"]);'
        in AI_SETTINGS
    )
    origin = _function_body(AI_SETTINGS, "function isPhoneOrigin()")
    assert "return !LOCAL_HOSTNAMES.includes(location.hostname);" in origin
    bind = _function_body(AI_SETTINGS, "function bind()")
    assert (
        'dom.consentItems.before(el("p", { className: "ai-phone-note", text: T.phoneNotice }));'
        in bind
    )
    # O texto entra antes da lista do aviso e não como item `data-notice`.
    assert "data-notice" not in bind and "_notice" not in bind
    assert "if (isPhoneOrigin()) {" in bind
    # O aviso versionado e o hash continuam os mesmos.
    assert "No celular" not in _notice_excerpt()


def test_paired_consent_is_shown() -> None:
    """CA-006/CA-ATA-26: aceite pelo celular aparece em qualquer aparelho, com hora local."""
    assert "  pairedConsent: (when) => `Ligada pelo celular em ${when}`,\n" in AI_TEXT
    normalize = _function_body(AI_SETTINGS, "function normalizeSettings(raw)")
    assert (
        'const consentAt = typeof raw.consent_at === "string" ? raw.consent_at : null;'
        in normalize
    )
    assert (
        'const consentOrigin = raw.consent_origin === "pc" || raw.consent_origin === "paired"'
        in normalize
    )
    assert "consentAt," in normalize and "consentOrigin," in normalize
    # Formatação local: dd/mm às hh:mm, sem UTC e sem armazenar nada.
    formatted = _function_body(AI_SETTINGS, "function formatPairedConsent(consentAt)")
    for piece in (
        "new Date(consentAt)",
        "Number.isNaN(date.getTime())",
        "date.getDate()",
        "date.getMonth() + 1",
        "date.getHours()",
        "date.getMinutes()",
        "padStart(2, \"0\")",
        "return `${day} às ${time}`;",
    ):
        assert piece in formatted, piece
    # Aparece no cartão do provedor ligado, com ou sem `canManage` (PC e celular pareado).
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    paired = _after(item, 'if (active && data.consentOrigin === "paired") {', "const buttons = [];")
    assert "formatPairedConsent(data.consentAt)" in paired
    assert "T.pairedConsent(pairedAt)" in paired
    assert 'className: "ai-consent-origin"' in paired
    manage = item.index("if (data.canManage) {")
    turn_off = item.index('buttons.push(actionButton("off", provider));')
    assert item.index('if (active && data.consentOrigin === "paired") {') < manage
    assert item.index('if (active && data.consentOrigin === "paired") {') < turn_off
    # Nada de consentAt/consentOrigin em armazenamento do navegador.
    for storage in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
        assert storage not in AI_SETTINGS


def test_turn_on_only_when_ready_and_not_managed_by_env() -> None:
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    assert "const canTurnOn = available && !active && !data.managedByEnv" in item
    assert "&& item.consentVersion === expectedConsentVersion(item.availability);" in item
    assert 'managedByEnv: "Definido no arquivo de configuração do PC."' in AI_TEXT


# --- Diálogo de ligar (RF-03, CA-ATA-04) ----------------------------------------------------


def test_turn_on_button_needs_training_box() -> None:
    assert re.search(
        r'<button type="submit" id="ai-consent-confirm" class="btn-primary" disabled>', INDEX
    )
    checkbox = _element(INDEX, "ai-consent-training")
    assert 'type="checkbox"' in checkbox and "checked" not in checkbox
    sync = _function_body(AI_SETTINGS, "function syncConnectivity()")
    assert "dom.consentConfirm.disabled = !dom.consentTraining.checked || offline" in sync
    opened = _function_body(AI_SETTINGS, "function openConsent(providerId)")
    assert "dom.consentTraining.checked = false;" in opened
    confirm = _function_body(AI_SETTINGS, "async function confirmConsent()")
    assert "!dom.consentTraining.checked" in confirm.split("\n")[2]
    assert 'dom.consentTraining.addEventListener("change", syncConnectivity);' in AI_SETTINGS


def test_not_now_has_no_side_effect() -> None:
    give_up = _function_body(AI_SETTINGS, "function giveUpConsent()")
    assert "api." not in give_up and "callApi" not in give_up
    assert "closeDialog(dom.consentDialog);" in give_up
    assert 'dom.consentCancel.addEventListener("click", giveUpConsent);' in AI_SETTINGS
    # Esc fecha pelo mesmo caminho; sair da aba também.
    assert 'dom.consentDialog.addEventListener("cancel", (event) => {' in AI_SETTINGS
    leave = _function_body(AI_SETTINGS, "function leave()")
    assert "giveUpConsent();" in leave
    assert "aiSettings.leave();" in APP_JS
    # Só o envio do formulário grava, e só pelo PUT com a versão do aviso.
    assert AI_SETTINGS.count("api.turnOnAi(") == 1
    confirm = _function_body(AI_SETTINGS, "async function confirmConsent()")
    assert "api.turnOnAi(consent.providerId, consent.version)" in confirm
    opened = _function_body(AI_SETTINGS, "function openConsent(providerId)")
    assert "openDialog(dom.consentDialog, { focus: dom.consentCancel });" in opened
    assert "AI_NOTICE_NOT_NOW" in opened


def test_turn_on_sends_full_consent_body_with_pc_header() -> None:
    turn_on = _function_body(API_JS, "export function turnOnAi(provider, consentVersion,")
    for field in (
        '"/ai/active"',
        'method: "PUT"',
        "headers: PC_ONLY_HEADERS",
        "consent_version: consentVersion",
        "consent_accepted: true",
        "training_setting_checked: true",
    ):
        assert field in turn_on
    assert 'PC_ONLY_HEADERS = Object.freeze({ "X-Cras-Local": "1" })' in API_JS
    for name in ("checkAiProvider", "testAiProvider"):
        assert "headers: PC_ONLY_HEADERS" in _function_body(API_JS, f"export function {name}(")
    # Ler e desligar valem também no celular pareado: sem o cabeçalho do PC.
    assert "PC_ONLY_HEADERS" not in _function_body(API_JS, "export function getAiSettings(")
    assert "PC_ONLY_HEADERS" not in _function_body(API_JS, "export function turnOffAi(")


def test_consent_notice_has_every_required_item() -> None:
    notice = _notice_excerpt()
    for item in ("N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8"):
        assert f'{{ id: "{item}",' in notice, f"item {item} do aviso ausente"
    for text in (
        "O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC"
        " e vão para a ${provider.company}.",
        "Política de privacidade da ${provider.company}",
        "O áudio nunca sai do PC.",
        "Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar"
        " este uso.",
        "Celulares pareados também usam a sua conta. Pareie só aparelhos seus.",
        "Desligar não recolhe o que já foi enviado.",
        "A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode"
        " treinar modelos. Confira antes de ligar.",
        "https://www.anthropic.com/legal/privacy",
        "https://openai.com/policies/privacy-policy/",
        "https://claude.ai/settings/data-privacy-controls",
        "https://help.openai.com/en/articles/"
        "5722486-how-your-data-is-used-to-improve-model-performance",
        "Settings > Data controls > Improve the model for everyone",
        # N9 e N10
        'AI_NOTICE_TRAINING_CHECK = "Conferi a opção de treino da minha conta"',
        'AI_NOTICE_NOT_NOW = "Agora não"',
        'AI_NOTICE_TURN_ON = "Ligar"',
    ):
        assert text in notice, f"texto do aviso ausente: {text!r}"
    # Links externos abrem fora do app, sem passar a página de origem.
    assert 'target: "_blank", rel: "noopener noreferrer"' in AI_SETTINGS


def test_notice_text_is_tied_to_consent_version() -> None:
    notice = _notice_excerpt()
    match = re.search(r'^export const AI_CONSENT_VERSION = "([^"]+)";$', notice, re.M)
    assert match, "AI_CONSENT_VERSION fica dentro do trecho do aviso"
    version = match.group(1)
    assert version == AI_CONSENT_VERSION, "front e backend com a mesma versão do aviso"
    assert version in NOTICE_SHA256_BY_VERSION, "versão nova do aviso sem hash registrado"
    digest = hashlib.sha256(notice.encode("utf-8")).hexdigest()
    assert digest == NOTICE_SHA256_BY_VERSION[version], (
        "o texto do aviso mudou: suba AI_CONSENT_VERSION e registre o novo hash"
    )


# --- Rota, acessibilidade e casca -----------------------------------------------------------


def test_settings_route_is_named_ajustes_on_screen() -> None:
    # V8 (DC-06): ícone antes do rótulo, que continua "Ajustes".
    assert (
        '<a href="#/configuracoes" data-tab="configuracoes"><svg class="ui-icon" '
        'aria-hidden="true" focusable="false"><use href="#i-ajustes"></use></svg>'
        '<span class="tab-label">Ajustes</span></a>'
    ) in INDEX
    assert re.search(
        r'<section id="view-configuracoes" data-view="configuracoes" '
        r'aria-labelledby="settings-heading" hidden>',
        INDEX,
    )
    assert '<h2 id="settings-heading" tabindex="-1">Ajustes</h2>' in INDEX
    assert 'tabName: "Ajustes"' in AI_TEXT
    assert "configuracoes: AI_SETTINGS_TEXT.tabName," in APP_JS
    assert 'name === "configuracoes"' in APP_JS
    assert "Configurações" not in INDEX


def test_settings_view_is_accessible() -> None:
    sections = re.findall(
        r'<section id="([a-z-]+-settings)" class="card" aria-labelledby="([^"]+)"', INDEX)
    assert sections == [(name, name + "-heading") for name in (
        "appearance-settings", "connection-settings", "ai-settings")]
    assert re.search(r'id="ai-settings-error" class="notice is-error" role="alert" hidden', INDEX)
    assert re.search(r'id="ai-settings-status" class="field-hint" role="status"', INDEX)
    # Ações travam sem o PC como as demais, com a dica visível do grupo (#43).
    assert '<p id="ai-settings-offline-hint" class="offline-action-hint"></p>' in INDEX
    assert '<p id="ai-consent-offline-hint" class="offline-action-hint"></p>' in INDEX
    assert '"data-requires-server": true' in AI_SETTINGS
    assert "aiSettings.syncConnectivity();" in APP_JS
    # Cada botão diz o provedor no nome acessível; o foco nunca cai no <body>.
    assert '"aria-label": label' in AI_SETTINGS
    assert '`ai-provider-${item.id}-name`, tabindex: "-1"' in AI_SETTINGS
    assert "focusElement(dom.settingsHeading);" in APP_JS
    assert (
        '<dialog id="ai-consent-dialog" class="ai-consent-dialog glass-sheet" aria-labelledby='
        in INDEX
    )
    assert '<label class="check-row" for="ai-consent-training">' in INDEX
    # Alvos de 44px: links do aviso e abas no celular.
    assert re.search(r"\.ai-notice-link \{[^}]*min-height: var\(--target-min\);", APP_CSS)
    assert "--target-min: 44px" in _read("css/tokens.css")
    # CSP: nada de HTML montado como texto.
    for source in (AI_TEXT, AI_SETTINGS):
        for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "javascript:"):
            assert forbidden not in source


def test_settings_never_shows_account_details() -> None:
    # A frase obrigatória do aviso da D13 (plan.md §9.4) e os textos exatos da M3
    # (`intent/escolher-modelo-ia/plan.md`) citam "assinatura" sem expor dados da conta.
    allowed = (
        (
            "A Anthropic não permite que outro app abra este login. "
            "Sua conta pode ser bloqueada e você pode perder a assinatura."
        ),
        (
            "Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer "
            "todos. O consumo da conta muda conforme o modelo."
        ),
        (
            "não está disponível para esta conta ou assinatura. Escolha outro modelo ou Padrão "
            "da conta em Ajustes."
        ),
        (
            "não está disponível para esta conta ou assinatura."
        ),
    )
    texts = AI_TEXT + AI_SETTINGS
    for phrase in allowed:
        texts = texts.replace(phrase, "")
    for forbidden in ("senha", "token", "e-mail", "email", "assinatura", "plano "):
        assert forbidden not in texts.lower(), f"a aba não fala de {forbidden}"


def _after(source: str, start: str, end: str) -> str:
    """Trecho de `source` entre `start` (incluso) e `end` (fora)."""
    begin = source.index(start)
    return source[begin : source.index(end, begin)]


# --- Correções da review do PR #126 ---------------------------------------------------------


def test_giving_up_after_turn_on_was_sent_turns_it_off() -> None:
    # Review C1: desistir com o PUT já enviado vale como "não quero".
    give_up = _function_body(AI_SETTINGS, "function giveUpConsent()")
    busy = _after(give_up, "if (consent.busy) {", "} else if (consent.unsure) {")
    assert "consent.gaveUp = true;" in busy
    assert "render();" in busy  # "Ligar" segue travado até desfazer
    assert "undoTurnOn(consent, null);" in give_up.split("} else if (consent.unsure) {")[1]
    confirm = _function_body(AI_SETTINGS, "async function confirmConsent()")
    # O reenvio depois de parear (401) não sai se já desistiu.
    assert "consent.gaveUp\n        ? Promise.reject(GAVE_UP)" in confirm
    success = confirm.split("consent.busy = false;")[-1]
    assert success.index("if (consent.gaveUp) {") < success.index("applyState(raw);")
    assert "undoTurnOn(consent, raw);" in success
    network = _after(confirm, "if (isNetworkError(error)) {", "// Recusa do servidor")
    assert "consent.unsure = true;" in network
    assert "undoTurnOn(consent, null);" in network
    assert "T.turnOnUnconfirmed" in network
    # DELETE falhou: a tela mostra a IA ligada, com "Desligar", e diz isso.
    undo = _function_body(AI_SETTINGS, "async function undoTurnOn(consent, turnedOn)")
    assert "callApi(() => api.turnOffAi())" in undo
    failed = _after(undo, "} catch (error) {", "} finally {")
    assert "applyState(turnedOn);" in failed
    assert "active: consent.providerId" in failed
    assert "showError(T.gaveUpOffFailed);" in failed
    assert "T.gaveUpTurnedOff" in undo
    # Com o PUT em andamento, "Ligar" não reabre o aviso: um segundo PUT correria contra o DELETE.
    assert "state.turningOn = consent.providerId;" in confirm
    assert 'if (action === "on") {\n      return state.turningOn === providerId;' in AI_SETTINGS
    assert "state.turningOn !== null" in _function_body(AI_SETTINGS, "function isLocked(action)")
    texts = _object_block("AI_SETTINGS_TEXT")
    for key in ("turnOnUnconfirmed", "gaveUpTurnedOff", "gaveUpOffFailed"):
        assert re.search(rf'^  {key}: "(?:[^"\\]|\\.)+\.",$', texts, re.M), f"{key} sem texto"
    assert 'Ela pode estar ligada: toque em \\"Desligar\\".' in texts


def test_turn_off_is_never_locked_by_check_or_test() -> None:
    # Review I1: "Desligar" vale durante verificar e testar, também depois de sair e voltar.
    locked = _function_body(AI_SETTINGS, "function isLocked(action)")
    off = _after(locked, 'if (action === "off") {', "}")
    assert "return state.turningOff !== null;" in off
    assert "working" not in off and "turningOn" not in off
    run = _function_body(AI_SETTINGS, "function runAction(action, providerId)")
    assert "isLocked(action)" in run and "state.working" not in run
    turn_off = _function_body(AI_SETTINGS, "async function turnOff(providerId)")
    assert "state.working" not in turn_off
    # Sair da aba não cancela nem esquece a ação em andamento; só desparear zera.
    leave = _function_body(AI_SETTINGS, "function leave()")
    assert "state.working" not in leave and "state.turningOff" not in leave
    reset = _function_body(AI_SETTINGS, "function reset()")
    for field in ("working", "turningOff", "turningOn"):
        assert f"state.{field} = null;" in reset
    # Um teste atrasado só troca o estado daquele provedor, nunca o provedor ligado.
    check = _function_body(AI_SETTINGS, "async function checkOrTest(action, providerId)")
    assert "(item.id === providerId ? result : item)" in check
    assert "state.data.active" not in check and "applyState" not in check
    assert "setBusy" not in AI_SETTINGS


def test_old_settings_read_never_overwrites_newer_action() -> None:
    # Review I2: cada ação aplicada avança `loadSeq`; um GET mais antigo é descartado.
    apply = _function_body(AI_SETTINGS, "function applyState(raw)")
    assert apply.index("state.loadSeq += 1;") < apply.index("state.data = normalizeSettings(raw);")
    load = _function_body(AI_SETTINGS, "async function load()")
    assert "const seq = ++state.loadSeq;" in load
    assert load.count("if (seq !== state.loadSeq) {") == 2
    for signature in (
        "async function turnOff(providerId)",
        "async function confirmConsent()",
        "async function undoTurnOn(consent, turnedOn)",
    ):
        body = _function_body(AI_SETTINGS, signature)
        assert "applyState(" in body, f"{signature}: resposta da ação sem applyState"
        assert "state.data = normalizeSettings" not in body
        assert "session !== state.session" in body
    check = _function_body(AI_SETTINGS, "async function checkOrTest(action, providerId)")
    assert check.index("state.loadSeq += 1;") < check.index("state.data.providers =")
    assert "session !== state.session" in check
    assert "state.session += 1;" in _function_body(AI_SETTINGS, "function reset()")
    assert "state.loadSeq += 1;" in _function_body(AI_SETTINGS, "function leave()")


def test_env_managed_summary_never_promises_local_minutes() -> None:
    # Review I3: com o `.env` valendo, a tela não promete ata neste PC nem por um provedor da aba.
    normalize = _function_body(AI_SETTINGS, "function normalizeSettings(raw)")
    assert "const managedByEnv = raw.managed_by_env === true;" in normalize
    assert "active: !managedByEnv && AI_PROVIDER_ORDER.includes(raw.active_provider)" in normalize
    summary = _function_body(AI_SETTINGS, "function summaryText(data)")
    assert summary.index("if (data.managedByEnv) {") < summary.index("T.summaryOn(")
    assert "return T.summaryEnv;" in summary
    match = re.search(r'^  summaryEnv: "([^"]+)",$', _object_block("AI_SETTINGS_TEXT"), re.M)
    assert match, "summaryEnv sem texto"
    # F1b: o texto deixa o `.env` decidir; não diz que a ata fica só neste PC.
    assert match.group(1) == ENV_SUMMARY
    render = _function_body(AI_SETTINGS, "function render()")
    assert "!data.managedByEnv && data.canManage && data.consentVersion" in render


def test_env_summary_is_true_with_or_without_external_service() -> None:
    # Com o `.env` em openai_compatible e o serviço externo desligado, a ata sai neste PC:
    # nenhum texto da aba pode afirmar que o serviço do arquivo escreve a ata.
    settings_text = _object_block("AI_SETTINGS_TEXT")
    assert f'  summaryEnv: "{ENV_SUMMARY}",\n' in settings_text
    for claim in ("escritas pelo serviço", "escrita pelo serviço", "serviço indicado"):
        assert claim not in AI_TEXT, claim
    # O detalhe de cada provedor gerenciado pelo `.env` continua neutro.
    assert '  managedByEnv: "Definido no arquivo de configuração do PC.",\n' in settings_text
    assert 'ai_managed_by_env: "Definido no arquivo de configuração do PC.",' in AI_TEXT


def test_focus_survives_rerender_and_returns_by_key() -> None:
    # Review M1: o foco volta ao botão pela chave (ação, provedor), nunca a um nó fora do DOM.
    render = _function_body(AI_SETTINGS, "function render()")
    assert "const focusKey = state.focusKey || focusedKey();" in render
    assert render.rstrip("}").rstrip().endswith("restoreFocus(focusKey);")
    restore = _function_body(AI_SETTINGS, "function restoreFocus(key)")
    assert "button && !button.disabled" in restore
    assert '[data-ai-heading="${key.provider}"]' in restore
    give_up = _function_body(AI_SETTINGS, "function giveUpConsent()")
    assert 'restoreFocus({ action: "on", provider: consent.providerId });' in give_up
    assert "opener: document.activeElement" not in AI_SETTINGS
    # Com o aviso aberto, o foco não cai no <body> quando "Ligar" trava.
    keep = _function_body(AI_SETTINGS, "function keepConsentFocus()")
    assert "!dom.consentDialog.contains(active) || active.disabled" in keep
    assert "dom.consentCancel.focus();" in keep
    confirm = _function_body(AI_SETTINGS, "async function confirmConsent()")
    assert confirm.count("keepConsentFocus();") == 3


def test_pressed_button_says_wait_and_stays_focusable() -> None:
    # Review M2: o botão tocado mostra "Aguarde…" e continua focável enquanto a chamada corre.
    button = _function_body(AI_SETTINGS, "function actionButton(action, provider,")
    assert "text: pressed ? T.working : text," in button
    assert 'button.setAttribute("aria-disabled", "true");' in button
    assert button.index("if (pressed) {") < button.index("} else if (isLocked(action)) {")
    assert 'working: "Aguarde…"' in AI_TEXT
    # "Aguarde…" agendado nunca entra depois do resultado.
    for signature in ("function showStatus(message)", "function showError(message)"):
        assert "cancelPendingStatus();" in _function_body(AI_SETTINGS, signature)


def test_shell_cache_lists_the_new_files() -> None:
    for path in ("/js/ai-settings.js", "/js/ai-text.js"):
        assert f'  "{path}",\n' in SW_JS
    assert (FRONTEND / "js" / "ai-settings.js").is_file()
    assert (FRONTEND / "js" / "ai-text.js").is_file()


# --- Teste experimental (X3; RF-02, CA-ATA-16) ------------------------------------------------

EXPERIMENTAL_LABEL = "Em teste — qualidade não avaliada"


def _experimental_excerpt() -> str:
    match = re.search(
        r"// aviso-experimental:inicio\n(.*?)// aviso-experimental:fim\n", AI_TEXT, re.S)
    assert match, "bloco experimental sem os marcadores próprios"
    return match.group(1)


def test_experimental_notice_has_n1_to_n8_and_test_item() -> None:
    # Fora do trecho oficial: o texto e o hash de `2026-12` não mudam.
    assert AI_TEXT.index("// aviso:fim") < AI_TEXT.index("// aviso-experimental:inicio")
    notice = _experimental_excerpt()
    assert (
        '{ id: "X0", text: `${AI_EXPERIMENTAL_LABEL}. O ${provider.name} ainda não passou na '
        "avaliação de qualidade; as atas podem conter erros e servem só para teste.` },\n"
        "    ...aiNoticeItems(provider),"
    ) in notice
    assert f'AI_EXPERIMENTAL_LABEL = "{EXPERIMENTAL_LABEL}";' in notice
    opened = _function_body(AI_SETTINGS, "function openConsent(providerId)")
    assert "experimental ? aiExperimentalNoticeItems(provider) : aiNoticeItems(provider)" in opened


def test_experimental_notice_is_tied_to_its_own_version() -> None:
    notice = _experimental_excerpt()
    match = re.search(
        r'^export const AI_EXPERIMENTAL_CONSENT_VERSION = "([^"]+)";$', notice, re.M)
    assert match, "a versão experimental fica dentro do bloco experimental"
    version = match.group(1)
    assert version == AI_EXPERIMENTAL_CONSENT_VERSION, "front e backend com a mesma versão"
    # O aviso em teste repete N1 a N8: a versão oficial nova obriga uma versão de teste nova.
    assert version == f"{AI_CONSENT_VERSION}-exp"
    digest = hashlib.sha256(notice.encode("utf-8")).hexdigest()
    assert digest == NOTICE_SHA256_BY_VERSION[version], (
        "o texto do aviso em teste mudou: suba a versão e registre o novo hash"
    )


def test_experimental_provider_uses_its_own_consent_version() -> None:
    normalize = _function_body(AI_SETTINGS, "function normalizeProvider(id, raw, fallbackVersion)")
    assert 'AVAILABILITIES.includes(item.availability) ? item.availability : "not_evaluated"' in (
        normalize)
    assert "item.consent_version" in normalize
    # Sem versão no provedor em teste, não vale a do topo: "Ligar" não aparece.
    assert 'availability === "experimental" ? "" : fallbackVersion' in normalize
    expected = _function_body(AI_SETTINGS, "function expectedConsentVersion(availability)")
    assert '"experimental" ? AI_EXPERIMENTAL_CONSENT_VERSION : AI_CONSENT_VERSION' in expected
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    assert "text: AI_EXPERIMENTAL_LABEL" in item
    assert "T.consentOutdated" in item
    assert "AI_EXPERIMENTAL_SENTENCE" in _function_body(AI_SETTINGS, "function summaryText(data)")


# --- Login do ChatGPT por código (D12, RF-15, RF-16; CA-ATA-28, CA-ATA-33) ------------------


def test_login_button_follows_can_login() -> None:
    """CA-ATA-33: a tela decide por `can_login`, nunca pelo id do provedor."""
    normalize = _function_body(AI_SETTINGS, "function normalizeProvider(id, raw, fallbackVersion)")
    assert "canLogin: item.can_login === true," in normalize
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    for piece in (
        "const loginPending = Boolean(item.canLogin && currentLogin "
        '&& currentLogin.state === "pending");',
        "const canLoginNow = item.canLogin && data.canManage && available && !data.managedByEnv",
        '&& (item.status === "not_logged_in" || item.status === "session_expired");',
        'buttons.push(loginButton("login-start", provider));',
        'buttons.push(loginButton("login-cancel", provider));',
    ):
        assert piece in item, piece
    # A condição usa `can_login`, não o id do provedor (`chatgpt` não aparece no cartão).
    assert '"chatgpt"' not in item
    assert 'loginStart: (provider) => `Entrar no ${provider.name}`' in AI_TEXT
    # Sem "no PC" nesses dois estados, quando há login pelo app; AI_STATUS_TEXT não muda.
    status = _function_body(AI_SETTINGS, "function providerStatusText(item)")
    assert "if (item.canLogin) {" in status
    assert (
        'return item.status === "not_logged_in" ? T.loginNoAccount : T.loginSessionExpired;'
        in status
    )
    assert 'loginNoAccount: "Falta entrar na conta.",' in AI_TEXT
    assert 'loginSessionExpired: "A sessão expirou. Entre de novo.",' in AI_TEXT
    assert 'not_logged_in: "Falta entrar na conta, no PC.",' in AI_TEXT
    assert 'session_expired: "A sessão expirou. Entre de novo no PC.",' in AI_TEXT
    assert (
        'ai_already_connected: "Já há uma conta conectada. Para trocar, saia no PC.",'
        in AI_TEXT
    )
    assert 'ai_login_in_progress: "Já há um login em andamento.",' in AI_TEXT
    # API: POST com cabeçalho do PC; GET e DELETE sem (celular pareado também consulta/cancela).
    for name, method, pc_header in (
        ("startAiLogin", "POST", True),
        ("getAiLogin", "GET", False),
        ("cancelAiLogin", "DELETE", False),
    ):
        body = _function_body(API_JS, f"export function {name}(")
        assert '"/ai/chatgpt/login"' in body, name
        if method != "GET":
            assert f'method: "{method}"' in body, name
        assert ("headers: PC_ONLY_HEADERS" in body) is pc_header, name
    # `pending` tira o "Ligar" do cartão e não mostra o aviso de versão mudada.
    assert "const canTurnOn = available && !active && !data.managedByEnv && !loginPending" in item
    assert "} else if (available && !active && !data.managedByEnv && !loginPending" in item


def test_claude_card_explains_pc_login() -> None:
    """CA-ATA-33: Claude (`can_login` falso) explica o Claude Code no PC; só ChatGPT tem login."""
    exact = (
        "Entrar no Claude é feito no Claude Code, no PC. "
        "De longe, use o acesso remoto ao PC (veja o guia)."
    )
    assert f'claudeLoginPc: "{exact}",' in AI_TEXT
    status = _function_body(AI_SETTINGS, "function providerStatusText(item)")
    claude = _after(status, "if (item.canLogin) {", "return aiStatusText(item.status);")
    assert 'if (item.id === "claude") {' in claude
    assert "return T.claudeLoginPc;" in claude
    # Sem `can_login`, o botão não aparece: a condição do botão exige item.canLogin.
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    assert "const canLoginNow = item.canLogin && data.canManage" in item


def test_login_code_is_never_stored() -> None:
    """CA-ATA-28 (tela): link e código só em memória; nada de armazenamento, URL ou console."""
    for storage in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
        assert storage not in AI_SETTINGS, storage
    for leak in ("console.", "history.", "pushState", "replaceState", "URLSearchParams"):
        assert leak not in AI_SETTINGS, leak
    # Link só o endereço oficial exato; código e link só para quem controla.
    pending = _function_body(AI_SETTINGS, "function loginPendingLines(data, login)")
    assert 'const OFFICIAL_LOGIN_URL = "https://auth.openai.com/codex/device";' in AI_SETTINGS
    assert (
        "const showLink = data.canManage && login.verificationUrl === OFFICIAL_LOGIN_URL;"
        in pending
    )
    assert (
        'const showCode = data.canManage && typeof login.userCode === "string" '
        '&& login.userCode !== "";' in pending
    )
    assert "externalLink({ text: T.loginLinkText, href: login.verificationUrl })" in pending
    assert 'el("strong", { text: login.userCode })' in pending
    for text in (
        "Digite este código só se você acabou de tocar em Entrar. Não envie a ninguém.",
        "Válido até ${when}.",
        "Conta conectada. Falta ligar.",
        "Não deu para abrir o login. Confira se o login por código está ativado na "
        "segurança do ChatGPT.",
    ):
        assert text in AI_TEXT, text
    # O estado do login vive em `state.login`, só em memória, e reset o apaga.
    normalize = _function_body(AI_SETTINGS, "function normalizeLogin(raw)")
    assert 'const pending = state === "pending";' in normalize
    assert "verificationUrl: pending && typeof item.verification_url" in normalize
    assert "userCode: pending && typeof item.user_code" in normalize
    reset = _function_body(AI_SETTINGS, "function reset()")
    assert "state.login = null;" in reset
    # Link e código nunca viram URL da página nem entrada do cache do Service Worker.
    assert "/ai/chatgpt/login" not in SW_JS


def test_login_polling_stops_outside_settings() -> None:
    """CA-ATA-28 (tela): GET a cada 3 s só na aba Ajustes aberta e com login pendente."""
    assert "const LOGIN_POLL_MS = 3000;" in AI_SETTINGS
    sync = _function_body(AI_SETTINGS, "function syncLoginPolling()")
    assert 'const pending = Boolean(state.login) && state.login.state === "pending";' in sync
    assert "if (!state.viewOpen || !pending) {" in sync
    assert "stopLoginPolling();" in sync
    assert "state.loginTimer = window.setInterval(pollLogin, LOGIN_POLL_MS);" in sync
    render = _function_body(AI_SETTINGS, "function render()")
    assert "|| state.loginStarting || state.loginCanceling) {" in render
    stop = _function_body(AI_SETTINGS, "function stopLoginPolling()")
    assert "window.clearInterval(state.loginTimer);" in stop
    assert "state.loginTimer = null;" in stop
    poll = _function_body(AI_SETTINGS, "async function pollLogin()")
    assert 'if (!state.viewOpen || !state.login || state.login.state !== "pending") {' in poll
    assert "api.getAiLogin()" in poll
    # Ao abrir a aba, um GET recupera o login em andamento.
    load = _function_body(AI_SETTINGS, "async function load()")
    assert "state.viewOpen = true;" in load
    assert "syncLoginPolling();" in load
    assert "recoverLogin();" in load
    recover = _function_body(AI_SETTINGS, "async function recoverLogin()")
    assert "api.getAiLogin()" in recover
    # Para ao sair da aba, ao desconectar e fora de `pending`.
    leave = _function_body(AI_SETTINGS, "function leave()")
    assert "state.viewOpen = false;" in leave
    assert "stopLoginPolling();" in leave
    assert "state.loginSeq += 1;" in leave
    reset = _function_body(AI_SETTINGS, "function reset()")
    assert "stopLoginPolling();" in reset
    apply = _function_body(AI_SETTINGS, "function applyLogin(raw)")
    assert "syncLoginPolling();" in apply
    succeeded = _after(
        apply, 'if (next.state === "succeeded") {', "if (sameLogin(previous, next)) {"
    )
    assert "showStatus(T.loginSucceeded);" in succeeded
    assert "reloadState();" in succeeded
    # QA #255: só a entrada em Ajustes (`load`) marca `viewOpen`; releituras tardias de ações
    # não reabrem a tela nem religam a consulta depois de `leave()`.
    reload = _function_body(AI_SETTINGS, "async function reloadState()")
    assert "if (!state.viewOpen) {" in reload
    assert "await load();" in reload
    for signature in (
        'async function startLogin(providerId = "chatgpt")',
        "async function turnOff(providerId)",
        "async function checkOrTest(action, providerId)",
        "async function confirmConsent()",
        "async function undoTurnOn(consent, turnedOn)",
    ):
        body = _function_body(AI_SETTINGS, signature)
        assert "reloadState();" in body, signature
        assert "await load();" not in body and "load();" not in body.replace(
            "reloadState();", ""
        ), signature
    assert _function_body(AI_SETTINGS, "async function load()").count("state.viewOpen = true;") == 1
    # Texto próprio de cada estado final e do erro sem login disponível.
    for key, text in (
        ("loginCancel", "Cancelar"),
        ("loginFailed", "Não deu para entrar na conta. Tente de novo."),
        ("loginExpired", "O código expirou. Toque em Entrar no ChatGPT para começar de novo."),
        ("loginCanceled", "Login cancelado."),
    ):
        assert f'{key}: "{text}",' in AI_TEXT, key
    login_error = _function_body(AI_TEXT, "export function aiLoginErrorText(code)")
    assert 'if (code === "login_unavailable") {' in login_error
    assert "return AI_SETTINGS_TEXT.loginUnavailable;" in login_error


# --- Login do Claude pelo CLI oficial (D13, C2; RF-16, RF-17; CA-ATA-33, 37, 39) -------------


def test_claude_login_follows_can_login() -> None:
    """CA-ATA-33: desligado mostra texto da D12 sem botão; ligado mostra botão nos dois estados."""
    # Desligado: texto da D12 e sem botão (exige `item.canLogin`).
    status = _function_body(AI_SETTINGS, "function providerStatusText(item)")
    assert "if (item.canLogin) {" in status
    assert 'if (item.id === "claude") {' in status
    assert "return T.claudeLoginPc;" in status
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    assert (
        "const canLoginNow = item.canLogin && data.canManage && available && !data.managedByEnv"
        in item
    )
    assert '&& (item.status === "not_logged_in" || item.status === "session_expired");' in item
    assert "const canTurnOn = available && !active && !data.managedByEnv && !loginPending" in item

    # API: POSTs com cabeçalho do PC; GET e DELETE sem cabeçalho do PC.
    for name, method, pc_header in (
        ("startClaudeLogin", "POST", True),
        ("sendClaudeLoginCode", "POST", True),
        ("getClaudeLogin", "GET", False),
        ("cancelClaudeLogin", "DELETE", False),
    ):
        body = _function_body(API_JS, f"export function {name}(")
        path = '"/ai/claude/login/code"' if name == "sendClaudeLoginCode" else '"/ai/claude/login"'
        assert path in body, name
        if method != "GET":
            assert f'method: "{method}"' in body, name
        assert ("headers: PC_ONLY_HEADERS" in body) is pc_header, name

    # Erros HTTP novos em ai-text.js.
    errors = _object_block("AI_HTTP_ERROR_TEXT")
    assert 'ai_login_disabled: "O login do Claude pelo app está desligado neste PC.",' in errors
    assert 'ai_login_not_pending: "Este login não está mais esperando um código.",' in errors

    # Textos de fim sem sucesso.
    for key, text in (
        ("claudeLoginExpired", "O prazo acabou. Toque em Entrar de novo."),
        ("claudeLoginCodeRejected", "O código não foi aceito. Toque em Entrar e tente de novo."),
        ("claudeLoginCliUnsupported", "Para entrar pelo app, o PC precisa do Claude Code 2.1.332."),
        ("claudeLoginCliMissing", "Claude Code não encontrado no PC."),
        ("claudeLoginNetwork", "Sem conexão com a Anthropic. Tente de novo."),
        ("claudeLoginFailed", "Não deu para abrir o login. Entre pelo Claude Code, no PC."),
        ("claudeLoginInvalidCode", "Confira o código: cole inteiro, como aparece na página."),
        ("claudeLoginChecking", "Conferindo o código…"),
        ("claudeLoginLinkText", "Abrir a página da Anthropic"),
        ("claudeLoginCodeLabel", "Cole aqui o código que a página mostrar"),
        (
            "claudeLoginCodeWarning",
            "Use só o link que o app mostrar. Não envie o código a ninguém.",
        ),
    ):
        assert f'{key}: "{text}",' in AI_TEXT, key


def test_claude_login_code_is_never_stored() -> None:
    """CA-ATA-37: sem localStorage, sessionStorage nem console; polling para em leave/reset."""
    for storage in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
        assert storage not in AI_SETTINGS, storage
    for leak in ("console.", "history.", "pushState", "replaceState", "URLSearchParams"):
        assert leak not in AI_SETTINGS, leak
    assert "/ai/claude/login" not in SW_JS

    # Validação de URL oficial no cliente.
    url_check = _function_body(AI_SETTINGS, "function isOfficialClaudeLoginUrl(raw)")
    for piece in (
        'url.protocol !== "https:"',
        "url.username",
        "url.password",
        "url.port",
        "url.hash",
        'url.hostname === "claude.ai" && url.pathname === "/oauth/authorize"',
        'url.hostname === "claude.com" && url.pathname === "/cai/oauth/authorize"',
    ):
        assert piece in url_check, piece

    # Atributos seguros no campo de código e trim antes do envio.
    pending = _function_body(AI_SETTINGS, "function claudeLoginPendingLines(data, login)")
    for piece in (
        'autocomplete: "off"',
        'autocapitalize: "off"',
        'spellcheck: "false"',
        "isOfficialClaudeLoginUrl(login.verificationUrl)",
        "T.claudeLoginFailed",
        "if (showLink)",
        "T.claudeLoginCodeWarning",
        "T.claudeLoginChecking",
    ):
        assert piece in pending, piece
    assert "font-size: max(1rem, 16px);" in APP_CSS

    submit = _function_body(AI_SETTINGS, "async function submitClaudeCode()")
    assert "const code = claudeLoginCode.trim();" in submit
    assert "clearClaudeLoginCode();" in submit
    assert "error.status === 422" in submit
    assert 'error.code === "ai_login_not_pending"' in submit
    assert "claudeLoginSubmitSeq" in submit
    assert "claudeLoginSeq" not in submit
    assert "recoverClaudeLogin()" not in submit

    # Polling do Claude para em leave() e reset() e não apaga o que foi digitado.
    leave = _function_body(AI_SETTINGS, "function leave()")
    assert "stopClaudeLoginPolling();" in leave
    assert "clearClaudeLoginCode();" in leave
    assert "state.claudeLoginSubmitSeq += 1;" in leave
    assert "state.claudeLoginSubmitting = false;" in leave
    reset = _function_body(AI_SETTINGS, "function reset()")
    assert "stopClaudeLoginPolling();" in reset
    assert "clearClaudeLoginCode();" in reset
    assert "state.claudeLogin = null;" in reset
    assert "state.claudeLoginSubmitSeq += 1;" in reset
    apply_claude = _function_body(AI_SETTINGS, "function applyClaudeLogin(raw)")
    assert "previous.loginId !== next.loginId" in apply_claude
    assert "clearClaudeLoginCode();" in apply_claude
    assert "syncLoginPolling();" in apply_claude


def test_claude_warning_comes_before_button() -> None:
    """CA-ATA-39: texto exato do aviso de risco da Anthropic aparece antes do botão Entrar."""
    exact_warning = (
        "A Anthropic não permite que outro app abra este login. "
        "Sua conta pode ser bloqueada e você pode perder a assinatura."
    )
    assert f'claudeLoginWarning: "{exact_warning}",' in AI_TEXT
    item = _function_body(AI_SETTINGS, "function providerItem(data, item)")
    warning_pos = item.index("text: T.claudeLoginWarning")
    button_pos = item.index('loginButton("login-start", provider)')
    assert warning_pos < button_pos
    assert "if (isClaude && canLoginNow) {" in item
