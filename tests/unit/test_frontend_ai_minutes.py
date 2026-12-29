"""F2 (RF-06, RF-07, RF-10, RF-13): a tela da ata e os avisos de envio (plano §4.9).

O projeto não tem Node: estes testes leem o código e conferem os textos exatos, os pontos de
chamada e a ordem das decisões. O comportamento na tela, com a IA ligada, é provado no navegador
por `tests/integration/test_frontend_ai_minutes_browser.py`; com a IA desligada, pelos testes da
Onda 4, que não mudam.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _read(relative: str) -> str:
    return (FRONTEND / relative).read_text(encoding="utf-8").replace("\r\n", "\n")


AI_TEXT = _read("js/ai-text.js")
AI_SETTINGS = _read("js/ai-settings.js")
APP_JS = _read("js/app.js")
VIEWS_JS = _read("js/views.js")
INDEX = _read("index.html")
ENV_EXAMPLE = (ROOT / ".env.example").read_text(encoding="utf-8")

T1 = "O texto desta reunião será enviado à ${provider.company} para escrever a ata."
T5 = ("Seu texto será substituído por uma ata nova do ${provider.name}. Se a IA falhar, seu "
      "texto fica como está.")
ONDA4_ENDING = "A ata atual será substituída e não dá para recuperá-la."
AI_ENDING = "Se a IA falhar, a ata atual fica como está."
LOCAL_ENDING = "A ata será refeita neste PC."
KEPT_ENDING = "A ata atual ficou como está."
IMPORT_DESCRIBED = (
    'toggleDescribedBy(dom.importButton, "import-ai-notice", !dom.importAiNotice.hidden);')


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _const(name: str) -> str:
    match = re.search(rf'export const {name} = "([^"]*)";', AI_TEXT)
    assert match, f"{name} não encontrado em ai-text.js"
    return match.group(1)


def _element(markup: str, element_id: str) -> str:
    match = re.search(rf'<[a-z0-9]+ [^>]*id="{element_id}"[^>]*>(?:[^<]*</[a-z0-9]+>)?', markup)
    assert match, f"#{element_id} não encontrado"
    return match.group(0)


# --- CA-ATA-01 e CA-ATA-05: textos locais e rótulos do motor ------------------------------------


def test_privacy_text_is_local_when_ai_is_off() -> None:
    """IA desligada: Privacidade, rodapé e avisos de envio continuam dizendo "no seu PC"."""
    assert (
        '<p id="privacy-intro">O cras.atas processa as reuniões no seu PC. Por padrão, nenhum '
        "áudio, transcrição ou ata é enviado para a internet.</p>"
    ) in INDEX
    assert (
        '<p id="site-footer-text">Processamento local no seu PC · Exclusão definitiva disponível '
        "no Histórico</p>"
    ) in INDEX
    # Sem IA nem serviço externo, as funções devolvem `null` e a tela mantém o texto do HTML.
    for name in ("privacyIntroText", "footerText"):
        body = _function_source(VIEWS_JS, f"export function {name}(health)")
        assert "aiMinutesProvider(health.minutes_provider)" in body
        assert "health.external_llm_active" in body
        assert body.rstrip().endswith("return null;\n}")
    sync = _function_source(APP_JS, "function syncAiNotices()")
    assert "views.privacyIntroText(state.health) || PRIVACY_INTRO_LOCAL" in sync
    assert "views.footerText(state.health) || FOOTER_TEXT_LOCAL" in sync
    assert "const PRIVACY_INTRO_LOCAL = dom.privacyIntro.textContent;" in APP_JS
    assert "const FOOTER_TEXT_LOCAL = dom.footerText.textContent;" in APP_JS
    # Linha de runtime da Privacidade: os textos de hoje valem com o motor local.
    assert '"100% local no seu PC"' in VIEWS_JS
    assert '"Local extrativo (sem internet)"' in VIEWS_JS
    place = _function_source(APP_JS, "function minutesPlaceText()")
    assert 'state.health.minutes_provider !== "local_extractive"' in place
    assert '"A ata está sendo gerada no PC."' in place
    assert APP_JS.count("${minutesPlaceText()}") == 2


def test_engine_labels() -> None:
    """T2 e T4: "Gerada no PC", "Gerada por Claude/ChatGPT", ", editada por você" e conferir."""
    assert _const("MINUTES_ORIGIN_LOCAL") == "Gerada no PC"
    assert _const("MINUTES_EDITED_SUFFIX") == ", editada por você"
    assert _const("MINUTES_CHECK_NOTICE") == "Confira com a transcrição antes de compartilhar."
    origin = _function_source(AI_TEXT, "export function minutesOriginText(minutes)")
    assert "return `Gerada por ${ai.name}${edited}`;" in origin
    assert "return `${MINUTES_ORIGIN_LOCAL}${edited}`;" in origin
    assert 'AI_PROVIDER_ORDER = Object.freeze(["claude", "chatgpt"])' in AI_TEXT
    assert 'claude: Object.freeze({\n    id: "claude",\n    name: "Claude",' in AI_TEXT
    assert 'name: "ChatGPT",' in AI_TEXT
    # T4 em toda ata que não é a local.
    written = _function_source(AI_TEXT, "export function isAiWrittenMinutes(minutes)")
    assert 'minutes.provider !== "local_extractive"' in written
    article = _function_source(VIEWS_JS, "function minutesArticle(detail)")
    header = _function_source(VIEWS_JS, "function meetingHeader(")
    assert 'className: "minutes-origin screen-only", text: minutesOriginText(minutes)' in header
    assert "minutesOriginText(minutes)" not in article
    assert "if (isAiWrittenMinutes(minutes)) {" in article
    assert "MINUTES_CHECK_NOTICE" in article
    # A Privacidade não chama mais o Claude ou o ChatGPT de "Serviço compatível com OpenAI".
    engine = _function_source(VIEWS_JS, "function minutesEngineRuntimeText(health)")
    assert engine.index("if (ai) {") < engine.index("Serviço compatível com OpenAI")
    assert "`${ai.name}, com a sua conta, ligado na aba Ajustes`" in engine


def test_fallback_reason_is_shown() -> None:
    """T3: "Gerada no PC. O Claude não respondeu: <motivo>", só pelo código, nunca o texto."""
    failure = _function_source(AI_TEXT, "export function aiFailureText(provider, code)")
    assert "`${who} não respondeu: ${lowerFirst(aiStatusText(code))}`" in failure
    assert "const who = provider ? `O ${provider.name}` : \"A IA\";" in failure
    origin = _function_source(AI_TEXT, "export function minutesOriginText(minutes)")
    assert "aiMinutesProvider(minutes.requested_provider)" in origin
    assert "if (requested && minutes.fallback_reason) {" in origin
    assert (
        "return `${MINUTES_ORIGIN_LOCAL}${edited}. ${aiFailureText(requested, "
        "minutes.fallback_reason)}`;"
    ) in origin
    regenerated = _function_source(AI_TEXT, "export function regeneratedText(minutes)")
    assert "`Ata gerada novamente no PC. ${aiFailureText(requested, minutes.fallback_reason)}`" in (
        regenerated)
    assert 'return "Ata gerada novamente.";' in regenerated
    # `kept`: o motivo e a frase fixa, tratados antes de fechar o editor (§4.9).
    assert _const("KEPT_MINUTES_ENDING") == KEPT_ENDING
    kept = _function_source(AI_TEXT, "export function keptMinutesText(provider, code)")
    assert "`${aiFailureText(provider, code)} ${KEPT_MINUTES_ENDING}`" in kept
    regenerate = _function_source(APP_JS, "async function handleRegenerate(")
    kept_at = regenerate.index('if (result.outcome === "kept") {')
    assert kept_at < regenerate.index("keepOpenEditor(result.minutes)")
    assert kept_at < regenerate.index("state.editing = false;")
    assert "showAlert(keptMinutesText(aiProvider(), result.ai_error));" in regenerate
    # Plano B com o editor aberto: a ata nova é guardada sem redesenhar, e o texto fica.
    keep = _function_source(APP_JS, "function keepOpenEditor(minutes)")
    assert "!state.editing || !minutes || !minutes.fallback_reason" in keep
    assert "renderCurrentMeeting" not in keep
    assert "state.editing = false" not in keep


# --- CA-ATA-07: a confirmação da Onda 4, completada por fora ------------------------------------


def test_edited_minutes_need_confirmation() -> None:
    """Ata editada: o diálogo forte da Onda 4, com T5 + T1, e `force` só depois dele."""
    assert f"return `{T5}`;" in AI_TEXT
    complete = _function_source(AI_TEXT, "export function completeReplacePrompt(")
    assert (
        '} else if (type === "regenerate" && prompt.strong) {\n'
        "    message = `${aiReplaceEditedText(ai)} ${aiSendNotice(ai)}`;"
    ) in complete
    # T5 só no gerar de novo: no reprocessar, a ata local entra no lugar (§4.7).
    assert AI_TEXT.count("aiReplaceEditedText(") == 2
    regenerate = _function_source(APP_JS, "async function handleRegenerate(")
    sends = re.findall(r"api\.regenerateMinutes\(meetingId, \{ force: ([^}]*) \}\)", regenerate)
    assert sends == ["Boolean(prompt && prompt.strong), engine", "true, engine"]
    # O 409 abre o forte completado, também com T1, antes do envio com `force: true`.
    order = [
        'error.code !== "minutes_edited"',
        "completeReplacePrompt(replaceMinutesPrompt({ type: \"regenerate\", editedElsewhere: "
        "true }, state.detail), completion())",
        "views.confirmWithDialog(",
        "if (!confirmed) {",
        "api.regenerateMinutes(meetingId, { force: true, engine })",
    ]
    tail = regenerate[regenerate.index("} catch (error) {"):]
    positions = [tail.index(item) for item in order]
    assert positions == sorted(positions)


def test_existing_minutes_get_one_dialog_with_provider_notice() -> None:
    """Um toque, no máximo um diálogo: as 3 chamadas da Onda 4 só ganham `T1` na mensagem."""
    assert f"return `{T1}`;" in AI_TEXT
    assert len(re.findall(r"\breplaceMinutesPrompt\(", APP_JS)) == 4
    wrapped = re.findall(r"completeReplacePrompt\(replaceMinutesPrompt\(\{ type: \"(\w+)\"", APP_JS)
    assert sorted(wrapped) == ["regenerate", "regenerate", "reprocess"]
    regenerate = _function_source(APP_JS, "async function handleRegenerate(")
    reprocess = _function_source(APP_JS, "async function handleReprocess(")
    assert regenerate.count("views.confirmWithDialog(") == 2
    assert reprocess.count("views.confirmWithDialog(") == 1
    # Sem `/health`, lê antes de montar o diálogo; falhou, não envia (§4.9).
    pairs = ((regenerate, "api.regenerateMinutes("), (reprocess, "replaceMinutesPrompt("))
    for body, send in pairs:
        assert body.index("await ensureHealth()") < body.index(send)
    ensure = _function_source(APP_JS, "async function ensureHealth()")
    assert "const failure = await refreshHealth();" in ensure
    assert "showAlert(errorMessage(failure," in ensure
    assert "return false;" in ensure
    # Sem ata não há diálogo: a linha T1 fica ao lado do botão, oculta até saber o motor.
    assert VIEWS_JS.count("aiSendNoticeLine(\"ai-send-notice-") == 3
    line = _function_source(VIEWS_JS, "function aiSendNoticeLine(id)")
    assert "hidden: true" in line
    assert "aiSendNotice: \"\"" in line
    sync = _function_source(APP_JS, "function syncAiNotices()")
    assert "setNoticeLine(line, hasMinutes ? \"\" : notice);" in sync
    assert "toggleDescribedBy(button, line.id, !line.hidden);" in sync
    assert "button.hidden = !ai;" in sync
    # Depois de cada desenho da reunião e de cada `refreshHealth()`.
    assert "syncAiNotices();" in _function_source(APP_JS, "function renderCurrentMeeting()")
    assert "syncAiNotices();\n  return failure;" in _function_source(
        APP_JS, "async function refreshHealth()")
    route = _function_source(APP_JS, "function applyRoute()")
    assert 'route.name === "reuniao" && !sameMeeting' in route


def test_completion_only_changes_the_message() -> None:
    """`completeReplacePrompt` é pura: sem prompt ou IA devolve o próprio; senão só `message`."""
    complete = _function_source(AI_TEXT, "export function completeReplacePrompt(")
    assert complete.startswith(
        'export function completeReplacePrompt(prompt, { type, engine = "active", provider = '
        "null, minutes = null, experimental = false } = {}) {")
    assert "const ai = aiMinutesProvider(provider);" in complete
    assert "if (!prompt || !ai) {\n    return prompt;\n  }" in complete
    assert complete.count("return ") == 2
    assert "return { ...prompt, message };" in complete
    for field in ("title", "confirmLabel", "strong"):
        assert not re.search(rf"\b{field}\s*[:=][^=]", complete.replace("prompt.strong", "")), field
    assert "prompt.message =" not in complete
    # Só Claude e ChatGPT contam como IA ligada; o serviço do `.env` fica com os textos de hoje.
    provider = _function_source(AI_TEXT, "export function aiMinutesProvider(id)")
    assert "AI_PROVIDER_ORDER.includes(id) ? AI_PROVIDERS[id] : null" in provider
    # A função da Onda 4 não mudou de assinatura nem ganhou campos novos.
    assert "function replaceMinutesPrompt(action, detail) {" in APP_JS
    assert "engine" not in _function_source(APP_JS, "function replaceMinutesPrompt(")


def test_replaced_ending_exists_in_onda4_text() -> None:
    """O fim trocado na ata de IA depende da frase literal da Onda 4 em `app.js`."""
    assert _const("ONDA4_REPLACED_ENDING") == ONDA4_ENDING
    assert _const("AI_KEEPS_CURRENT_ENDING") == AI_ENDING
    assert _const("LOCAL_ENGINE_ENDING") == LOCAL_ENDING
    onda4 = _function_source(APP_JS, "function replaceMinutesPrompt(")
    regenerate_part = onda4[onda4.index("if (action.editedElsewhere"):]
    assert regenerate_part.count(ONDA4_ENDING) == 1
    reprocess_part = onda4[:onda4.index("if (action.editedElsewhere")]
    assert ONDA4_ENDING not in reprocess_part
    complete = _function_source(AI_TEXT, "export function completeReplacePrompt(")
    branch = (
        '} else if (type === "regenerate" && isAiWrittenMinutes(minutes)) {\n'
        "    message = `${prompt.message.replace(ONDA4_REPLACED_ENDING, AI_KEEPS_CURRENT_ENDING)} "
        "${aiSendNotice(ai)}`;"
    )
    assert branch in complete
    # T6 vem antes: com o motor local, a ata é refeita no PC e não há T1.
    local = (
        'if (type === "regenerate" && engine === "local") {\n'
        "    message = `${prompt.message} ${LOCAL_ENGINE_ENDING}`;"
    )
    assert complete.index(local) < complete.index(branch)
    assert AI_TEXT.count("AI_KEEPS_CURRENT_ENDING") == 2


# --- CA-ATA-13: avisos de envio ------------------------------------------------------------------


def test_recording_consent_names_company() -> None:
    """T1 no consentimento de gravação, ligado ao diálogo por `aria-describedby`."""
    dialog = INDEX[INDEX.index('<dialog id="consent-dialog"'):]
    dialog = dialog[:dialog.index("</dialog>")]
    text_at = dialog.index('<p id="consent-text">')
    notice = '<p id="consent-ai-notice" class="field-hint" hidden></p>'
    assert dialog.index(notice) > text_at
    assert dialog.index(notice) < dialog.index("<button")
    sync = _function_source(APP_JS, "function syncAiNotices()")
    assert "const notice = ai ? aiSendNotice(ai) : \"\";" in sync
    assert "setNoticeLine(dom.consentAiNotice, notice);" in sync
    assert (
        'toggleDescribedBy(dom.consentDialog, "consent-ai-notice", !dom.consentAiNotice.hidden);'
    ) in sync
    assert 'consentAiNotice: $("consent-ai-notice"),' in APP_JS
    route = _function_source(APP_JS, "function applyRoute()")
    assert 'route.name === "gravar"' in route


def test_import_form_names_company_before_upload() -> None:
    """T1 no importar, antes do botão de enviar, conferido de novo ao tocar em enviar."""
    form = INDEX[INDEX.index('id="import-form"'):]
    form = form[:form.index("</form>")]
    notice = '<p id="import-ai-notice" class="field-hint" hidden></p>'
    assert form.index("</details>") < form.index(notice) < form.index('id="btn-import"')
    assert form[form.index('<details id="import-advanced-options"'):].index("</details>") < (
        form[form.index('<details id="import-advanced-options"'):].index(notice))
    sync = _function_source(APP_JS, "function syncAiNotices()")
    assert "setNoticeLine(dom.importAiNotice, notice);" in sync
    assert IMPORT_DESCRIBED in sync
    bind = _function_source(APP_JS, "function bindImport()")
    change = bind[bind.index("if (selectedImportFile()) {"):]
    assert change.index("refreshHealth();") < change.index("} else")
    submit = bind[bind.index('dom.importForm.addEventListener("submit"'):]
    order = [
        "syncImportLock();",
        "const shown = dom.importAiNotice.hidden ? \"\" : dom.importAiNotice.textContent;",
        "const failure = await refreshHealth();",
        "if (!state.health) {",
        "if (notice && notice !== shown) {",
        'dom.importStatus.textContent = "Confira o aviso de envio e toque de novo.";',
        'dom.importStatus.textContent = "Enviando arquivo…";',
        "api.createMeeting(form)",
    ]
    positions = [submit.index(item) for item in order]
    assert positions == sorted(positions)
    # Os dois `return` antes do envio caem no `finally`, que destrava o formulário.
    guard = submit[submit.index("try {"):submit.index("api.createMeeting(form)")]
    assert guard.count("return;") == 2
    assert "dom.importForm.reset()" not in guard


def test_import_form_is_unchanged_when_ai_is_off() -> None:
    """IA desligada: parágrafo oculto e vazio, botão sem a descrição da linha, envio direto."""
    assert _element(INDEX, "import-ai-notice") == (
        '<p id="import-ai-notice" class="field-hint" hidden></p>')
    assert _element(INDEX, "btn-import").startswith(
        '<button type="submit" id="btn-import" class="btn-primary">')
    assert "aria-describedby" not in _element(INDEX, "btn-import")
    set_line = _function_source(APP_JS, "function setNoticeLine(line, text)")
    assert "line.hidden = !text;" in set_line
    assert "line.textContent = text;" in set_line
    # Com o texto vazio, a linha some e o botão perde o `aria-describedby`; nada mais muda.
    assert APP_JS.count(IMPORT_DESCRIBED) == 1
    bind = _function_source(APP_JS, "function bindImport()")
    submit = bind[bind.index('dom.importForm.addEventListener("submit"'):]
    # Sem linha na tela e sem IA, `notice` fica vazio e o envio segue como antes.
    assert "if (notice && notice !== shown) {" in submit


def test_env_example_names_the_ajustes_tab() -> None:
    """Pendência da review do PR #143: o comentário do `.env.example` cita a aba "Ajustes"."""
    assert "# A IA comeca desligada e so liga pela aba Ajustes, no PC." in ENV_EXAMPLE
    assert "Configuracoes" not in ENV_EXAMPLE


def test_settings_never_promise_local_minutes() -> None:
    """Pendência da review do PR #131: nada de "continuam sendo escritas no PC" e convite oculto."""
    assert "continuam sendo escritas no PC" not in AI_TEXT
    assert 'notFound: "A ata com IA ainda não existe neste servidor.",' in AI_TEXT
    assert (
        'loadFailed: "Não foi possível ler o estado da ata com IA. Abra esta aba de novo mais '
        'tarde.",'
    ) in AI_TEXT
    # Com o serviço do `.env` valendo, a introdução some; volta nos outros estados.
    assert AI_SETTINGS.count("dom.intro.hidden = data.managedByEnv;") == 1
    assert AI_SETTINGS.count("dom.intro.hidden = false;") == 3
    explanation = AI_SETTINGS[AI_SETTINGS.index("function renderExplanation(message) {"):]
    assert explanation.index("dom.intro.hidden = false;") < explanation.index("}")
    reset = AI_SETTINGS[AI_SETTINGS.index("function reset() {"):]
    assert "dom.intro.hidden = false;" in reset[:reset.index("\n  }")]


# --- CA-ATA-14: resultado anunciado e acessível --------------------------------------------------


def test_results_are_announced() -> None:
    """Ata nova anunciada; `kept`, plano B com editor e erro de conexão em `role=alert`."""
    assert '<div id="app-alert" class="notice is-error" role="alert" hidden></div>' in INDEX
    assert ('<p id="announcer" class="visually-hidden" role="status" aria-live="polite"></p>'
            in INDEX)
    regenerate = _function_source(APP_JS, "async function handleRegenerate(")
    assert "announce(regeneratedText(result.minutes));" in regenerate
    assert regenerate.index("announce(regeneratedText(result.minutes));") < regenerate.index(
        "focusMeetingTitle();")
    assert "showAlert(regeneratedWithEditorText(minutes));" in _function_source(
        APP_JS, "function keepOpenEditor(minutes)")
    # Queda de conexão: a cada 5 s, por até 200 s; reabre e anuncia, ou mostra o erro.
    assert "const REGENERATE_RECOVERY_INTERVAL_MS = 5000;" in APP_JS
    assert "const REGENERATE_RECOVERY_LIMIT_MS = 200000;" in APP_JS
    recover = _function_source(APP_JS, "async function recoverRegenerate(")
    assert "announce(regeneratedText(detail.minutes));" in recover
    assert 'showAlert(errorMessage(failure, "Não foi possível gerar a ata."));' in recover
    assert "await recoverRegenerate(meetingId, before, error);" in regenerate
    last_catch = regenerate[regenerate.rindex("} catch (error) {"):]
    assert "state.editing" not in last_catch
    # T6: botão de verdade, 44 px pelo CSS de botões, travado sem o PC.
    t6 = VIEWS_JS[VIEWS_JS.index("text: AI_LOCAL_ENGINE_LABEL,"):]
    t6 = t6[:t6.index("}),")]
    assert 'attrs: { type: "button", hidden: true }' in t6
    assert 'dataset: { requiresServer: "", aiLocalEngine: "" }' in t6
    assert "onRegenerate(event.currentTarget, { engine: \"local\" })" in t6
    assert _const("AI_LOCAL_ENGINE_LABEL") == "Gerar com o motor local"
    # Sem `innerHTML` em nenhum texto novo.
    for source in (AI_TEXT, APP_JS, VIEWS_JS, AI_SETTINGS):
        assert "innerHTML" not in source


# --- Teste experimental (X3; CA-ATA-16 a CA-ATA-18) ----------------------------------------------

TEST_LABEL = "Em teste — qualidade não avaliada"


def test_experimental_origin_label_and_send_line() -> None:
    """X2-L e X3-A: a frase de teste segue o T1 e o rótulo da ata vem do registro dela."""
    assert _const("AI_EXPERIMENTAL_LABEL") == TEST_LABEL
    assert "export const AI_EXPERIMENTAL_SENTENCE = `${AI_EXPERIMENTAL_LABEL}.`;" in AI_TEXT
    # A frase de T1 não muda: em teste, a frase entra depois dela.
    send = _function_source(AI_TEXT, "export function aiSendNotice(provider)")
    assert "provider.experimental" in send
    assert "`${text} ${AI_EXPERIMENTAL_SENTENCE}`" in send
    # O rótulo da ata depende só de `provider_experimental`, nunca do estado atual do provedor.
    origin = _function_source(AI_TEXT, "export function minutesOriginText(minutes)")
    assert "if (minutes.provider_experimental === true) {" in origin
    assert (
        "return `Gerada por ${ai.name} (${lowerFirst(AI_EXPERIMENTAL_LABEL)})${edited}`;") in origin
    assert "availability" not in origin
    # Confirmação: a frase fecha a mensagem, menos com o motor local (T6, sem envio).
    complete = _function_source(AI_TEXT, "export function completeReplacePrompt(")
    assert (
        'if (experimental && engine !== "local") {\n'
        "    message = `${message} ${AI_EXPERIMENTAL_SENTENCE}`;\n  }\n"
        "  return { ...prompt, message };"
    ) in complete


def test_experimental_state_comes_from_ai_settings() -> None:
    """Só com IA ativa consulta `GET /ai`; falha ou provedor ausente vale como em teste."""
    refresh = _function_source(APP_JS, "async function refreshHealth()")
    order = [
        "const health = await api.getHealth();",
        "const experimental = await readAiExperimental(health.minutes_provider);",
        "state.health = health;",
        "state.aiExperimental = experimental;",
        "syncAiNotices();",
    ]
    positions = [refresh.index(item) for item in order]
    assert positions == sorted(positions)
    read = _function_source(APP_JS, "async function readAiExperimental(providerId)")
    assert read.index("if (!aiMinutesProvider(providerId)) {\n    return false;") < read.index(
        "api.getAiSettings({ signal: ")
    assert "} catch {" in read
    assert "return true;" in read[read.index("} catch {"):]
    # O erro desta consulta não muda o selo de conexão nem abre o pareamento.
    assert "callApi" not in read and "setBackendStatus" not in read
    assert "experimental: state.aiExperimental" in _function_source(APP_JS, "function aiProvider()")
    for signature in ("async function handleRegenerate(", "async function handleReprocess("):
        assert "experimental: state.aiExperimental," in _function_source(APP_JS, signature)
