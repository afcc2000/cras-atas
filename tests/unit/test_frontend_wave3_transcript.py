"""Onda 3 / confianca-e-ergonomia-ui, fatia F3: player na ata, tempos e evidências (RF-10).

Contrato do plan.md §4.8 (spec CA-46.1 a CA-46.4):

- `api.meetingAudioUrl(id)` com o mesmo `buildUrl` das outras rotas, sem token na URL;
- tempo inicial de cada fala vira `<button class="time-link">` "Ouvir a partir de mm:ss";
  "trecho N" some; o título conta falas; ids `trecho-N` ficam como âncora;
- evidência da ata "(trecho 3)" vira "(em 01:05)", com o tempo clicável;
- um só ouvinte de clique em `dom.meetingView` para `[data-play-from]`, sem redesenhar a tela;
- na tela o player fica fixo no topo da transcrição ao rolar (spec D4.3), e a fala focada
  para abaixo dele;
- no PDF o botão some e um `<span class="print-only">` leva o mesmo tempo; o player não imprime;
- erro de mídia consulta o status antes de falar: 401 → pareamento, rede → banner, resto →
  mensagem + "Tentar de novo", conferindo reunião e sessão depois de cada espera;
- `player.stop()` antes do DELETE e ao sair, limpar, desconectar e reprocessar;
- credenciais no `<audio>` só com a API em outra origem; player travado sem o PC.

Sem Node no host: as checagens leem o código-fonte servido (padrão das Ondas 2 e 3). Os passos
de navegador do plano (§5.2) ficam registrados no PR.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
JS_DIR = FRONTEND / "js"
APP_JS = (JS_DIR / "app.js").read_text(encoding="utf-8")
VIEWS_JS = (JS_DIR / "views.js").read_text(encoding="utf-8")
API_JS = (JS_DIR / "api.js").read_text(encoding="utf-8")
PLAYER_JS = (JS_DIR / "player.js").read_text(encoding="utf-8")
PRINT_CSS = (FRONTEND / "css" / "print.css").read_text(encoding="utf-8")
APP_CSS = (FRONTEND / "css" / "app.css").read_text(encoding="utf-8")

AUDIO_ERROR = (
    "Não foi possível abrir o áudio desta reunião. A transcrição e a ata continuam disponíveis."
)


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _balanced(source: str, open_index: int) -> str:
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
    start = source.index(opener)
    return _balanced(source, source.index("{", start + len(opener) - 1))


def _assert_in_order(source: str, markers: tuple[str, ...]) -> None:
    position = 0
    for marker in markers:
        found = source.find(marker, position)
        assert found >= 0, f"fora de ordem ou ausente: {marker!r}"
        position = found + len(marker)


def _code(source: str) -> str:
    """Código sem linhas de comentário, para não casar com a documentação."""
    return "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("//", "/**", "*"))
    )


# --- CA-46.2: tempos que tocam -----------------------------------------------------------------


def test_segment_times_are_buttons_with_accessible_name() -> None:
    link = _code(_function_source(VIEWS_JS, "function timeLink(segment, { action = false } = {})"))
    _assert_in_order(link, (
        "const clock = formatClock(segment.start_sec);",
        'el("button", {',
        'className: "time-link",',
        "text: action ? `▶ ${clock}` : clock,",
        'attrs: { type: "button", "aria-label": `Ouvir a partir de ${clock}` },',
        "playFrom: String(segment.start_sec),",
        "segmentAnchor: `trecho-${segment.seq_index + 1}`,",
    ))
    # O botão só carrega dados: quem toca é o ouvinte único de app.js.
    assert "on:" not in link and "addEventListener" not in link

    # Assinaturas travadas pela Onda 2 continuam iguais.
    assert "function transcriptSection(segments, speakers, { includeTranscript }) {" in VIEWS_JS
    assert "function minutesArticle(detail) {" in VIEWS_JS
    transcript = _code(_function_source(VIEWS_JS, "function transcriptSection("))
    _assert_in_order(transcript, (
        'attrs: { id: `trecho-${segment.seq_index + 1}`, tabindex: "-1" },',
        'el("strong", { text: names.get(segment.speaker_key) || segment.speaker_name }),',
        "...timeLink(segment),",
        "`\u2013${formatClock(segment.end_sec)}`,",
        'el("p", { text: segment.text }),',
    ))
    # Evidência: o mesmo tempo clicável, só para falas desta reunião.
    segments = _code(_function_source(VIEWS_JS, "function evidenceSegments(ids, segmentIndex)"))
    _assert_in_order(segments, (
        ".map((id) => segmentIndex.get(id))",
        ".filter((segment) => segment !== undefined)",
    ))
    note = _code(_function_source(VIEWS_JS, "function evidenceNote(ids, segmentIndex)"))
    _assert_in_order(note, (
        "const found = evidenceSegments(ids, segmentIndex);",
        "if (found.length === 0) {",
        "return null;",
        '" (em "',
        "parts.push(...timeLink(segment));",
        'parts.push(")");',
    ))
    article = _function_source(VIEWS_JS, "function minutesArticle(detail)")
    assert "new Map(segments.map((segment) => [segment.id, segment]))" in article
    assert article.count("evidenceNote(item.evidence_segment_ids, segmentIndex)") == 2

    # Rota do áudio: mesmo buildUrl das outras chamadas, sem token nem query string.
    audio_url = _function_source(API_JS, "export function meetingAudioUrl(meetingId)")
    assert 'return buildUrl(meetingPath(meetingId, "/audio"));' in audio_url
    assert not re.search(r"token|\?|query|getAuth", _code(audio_url), flags=re.IGNORECASE)
    assert "audioUrl: (meetingId) => api.meetingAudioUrl(meetingId)," in APP_JS


def test_time_button_is_a_44px_target_aligned_with_the_speaker() -> None:
    # Alvo de toque de 44 px (CA-46.2) sem desalinhar o nome da fala nem a evidência.
    assert re.search(
        r"\.time-link \{[^}]*min-width: var\(--target-min\);[^}]*"
        r"min-height: var\(--target-min\);", APP_CSS)
    assert re.search(r"\.segment-head \{[^}]*display: flex;[^}]*align-items: center;", APP_CSS)
    assert re.search(r"\.segment-time \{[^}]*display: inline-flex;[^}]*align-items: center;",
                     APP_CSS)


def _css_rule(css: str, selector: str) -> str:
    """Corpo de uma regra CSS sem aninhamento, a partir do seletor exato."""
    start = css.index(f"{selector} {{")
    return _balanced(css, start + len(selector) + 1)


def test_player_sticks_to_the_top_of_the_transcript_on_screen() -> None:
    # Spec D4.3: topo do acordeão "Transcrição completa", fixo dentro dele ao rolar.
    opener = "@media screen {"
    screen = _balanced(APP_CSS, APP_CSS.index(opener) + len(opener) - 1)
    slot = _css_rule(screen, "#audio-player-slot:has(.audio-player)")
    for declaration in ("position: sticky;", "top: var(--nav-top-space, 0px);",
                        "background: var(--bg-ice);"):
        assert declaration in slot, declaration
    # V8: no desktop o player para logo abaixo da barra fixa de 64 px; no celular, no topo.
    desktop = "@media screen and (min-width: 769px) and (min-height: 480px) {"
    top_bar = _balanced(APP_CSS, APP_CSS.index(desktop) + len(desktop) - 1)
    assert "--nav-top-space: 64px;" in top_bar
    assert APP_CSS.count("--nav-top-space:") == 1
    # Fundo opaco: nada da fala aparece por trás do player.
    assert re.search(r"--bg-ice: #[0-9A-Fa-f]{6};", (FRONTEND / "css" / "tokens.css").read_text(
        encoding="utf-8"))
    # Abaixo da barra do editor, que também é sticky e não pode ficar coberta.
    slot_layer = int(re.search(r"z-index: (\d+);", slot).group(1))
    editor_layer = int(re.search(r"z-index: (\d+);",
                                 _css_rule(APP_CSS, ".editor-sticky-bar")).group(1))
    assert 0 < slot_layer < editor_layer
    # `sticky` vale dentro do `<details>`: o seletor não sai do slot nem prende outra coisa.
    assert "position: sticky;" not in screen.replace(slot, "")

    # Fala focada por evidência, tempo ou teclado para abaixo do player no pior caso (duas
    # linhas, dica offline, erro aberto), com teto em `vh` para o zoom de 200%.
    clearance = _css_rule(
        screen, "#apoio-transcricao:has(.audio-player) :is(.segment, .time-link)")
    assert "scroll-margin-top: min(16rem, 55vh);" in clearance

    # Só na tela: fora do `@media screen` nada toca no slot, e o PDF não ganha faixa nem espaço.
    assert "audio-player-slot" not in APP_CSS.replace(screen, "")
    assert "audio-player-slot" not in PRINT_CSS


def test_single_delegated_click_listener() -> None:
    assert APP_JS.count('"[data-play-from]"') == 1
    assert APP_JS.count('dom.meetingView.addEventListener("click"') == 1
    views = _code(VIEWS_JS)
    assert "playFrom: String(first.start_sec)" in views
    assert "data-play-from" not in views and "playFrom(" not in views
    # views.js não conhece o player: só cria os botões e o slot.
    assert not re.search(r"(?<![\w-])player\b|createMeetingPlayer|player\.js", views)
    init = _function_source(APP_JS, "async function init()")
    assert re.search(r"\n  bindMeetingPlayer\(\);\n", init)
    assert APP_JS.count("bindMeetingPlayer();") == 1

    handler = _listener_body(
        _function_source(APP_JS, "function bindMeetingPlayer()"),
        'dom.meetingView.addEventListener("click", (event) => {',
    )
    _assert_in_order(handler, (
        'event.target.closest("[data-play-from]")',
        "if (!button || !dom.meetingView.contains(button)) {",
        "const seconds = Number(button.dataset.playFrom);",
        "if (!Number.isFinite(seconds)) {",
        # Toca no mesmo gesto do clique, antes de qualquer outra coisa.
        "player.playFrom(seconds);",
        "button.dataset.segmentAnchor ? $(button.dataset.segmentAnchor) : null",
        # Evidência da ata: abre a transcrição e leva o foco à fala; na própria fala, não.
        "if (anchor && !anchor.contains(button)) {",
        'const transcript = $("apoio-transcricao");',
        "transcript.open = true;",
        "focusElement(anchor);",
    ))
    # Nada de redesenhar nem esperar: a ata em edição e o texto digitado ficam como estão.
    for forbidden in ("render", "await", "loadMeeting", "state.editing", "navigate("):
        assert forbidden not in handler, forbidden


def test_player_is_mounted_after_each_render_and_locked_offline() -> None:
    main = _function_source(VIEWS_JS, "export function renderMeetingMain(")
    _assert_in_order(main, (
        'supportCard("apoio-transcricao"',
        "audioPlayerSlot(),",
        "transcriptSection(detail.segments, detail.speakers, { includeTranscript }),",
    ))
    slot = _function_source(VIEWS_JS, "function audioPlayerSlot()")
    _assert_in_order(slot, (
        'el("div", { attrs: { id: "audio-player-slot" } }, [',
        'offlineHint("audio-player-offline-hint"),',
    ))

    render = _function_source(APP_JS, "function renderCurrentMeeting()")
    _assert_in_order(render, (
        "views.renderMeetingMain(dom.meetingView, detail, meetingHandlers, {",
        "mountPlayer(detail);",
        "applyConnectivityLock();",
    ))
    mount = _function_source(APP_JS, "function mountPlayer(detail)")
    _assert_in_order(mount, (
        'const slot = $("audio-player-slot");',
        "if (!slot) {",
        "stopPlayer();",
        "return;",
        "playerState.meetingId = detail.meeting.id;",
        "player.load(detail.meeting.id, detail.meeting.duration_sec);",
        "slot.prepend(player.element);",
    ))
    # Nasce travado sem o PC e acompanha a conexão: setBackendStatus → applyConnectivityLock.
    lock = _function_source(APP_JS, "function applyConnectivityLock()")
    assert 'player.setDisabled(offline, "audio-player-offline-hint");' in lock
    assert "applyConnectivityLock();" in _function_source(APP_JS, "function setBackendStatus(")


def test_audio_credentials_only_for_cross_origin_api() -> None:
    # Mesma origem: pedido de mídia comum, com o cookie da página. Outra origem: CORS com
    # credenciais; sem isso o `Cross-Origin-Resource-Policy: same-origin` da rota bloqueia.
    assert "crossOrigin: () => api.isCrossOrigin()," in APP_JS
    assert APP_JS.count("createMeetingPlayer({") == 1
    cross = _code(_function_source(API_JS, "export function isCrossOrigin("))
    _assert_in_order(cross, (
        "const base = normalizeApiBase(baseUrl);",
        "const currentOrigin = globalThis.location?.origin;",
        "return Boolean(base && currentOrigin && new URL(base).origin !== currentOrigin);",
    ))
    # API base vazia (mesma origem, o padrão) nunca liga as credenciais.
    assert "export function isCrossOrigin(baseUrl = getApiBase()) {" in API_JS
    ensure = _code(PLAYER_JS)
    _assert_in_order(ensure, (
        "if (wantsCredentials()) {",
        'audio.crossOrigin = "use-credentials";',
        "} else {",
        'audio.removeAttribute("crossorigin");',
        "audio.src = audioUrl(meetingId);",
    ))
    # Trocar o endereço do PC solta a fonte antiga: o próximo tocar usa a nova origem.
    for opener in ("api.setApiBase(base);", "api.resetApiBase();"):
        after = APP_JS[APP_JS.index(opener):]
        assert after.index("stopPlayer();") < after.index("closeConnectionDialog();"), opener


# --- CA-46.3: leitura e PDF ---------------------------------------------------------------------


def test_no_visible_trecho_label_and_natural_count() -> None:
    code = _code(VIEWS_JS)
    assert "`trecho ${" not in code
    assert '"trecho"' not in code and '"trechos"' not in code
    assert re.search(r"\(\$\{label\} \$\{numbers", code) is None
    assert (
        '`Transcrição completa (${segmentCount} ${segmentCount === 1 ? "fala" : "falas"})`'
        in code
    )
    # A âncora continua `trecho-N` (links e foco), só que não aparece como texto.
    assert code.count("`trecho-${segment.seq_index + 1}`") == 2


def test_print_keeps_times_as_text() -> None:
    link = _code(_function_source(VIEWS_JS, "function timeLink(segment, { action = false } = {})"))
    _assert_in_order(link, (
        'el("button", {',
        "text: action ? `▶ ${clock}` : clock,",
        'action ? null : el("span", { className: "print-only", text: clock }),',
    ))
    sentence = _code(_function_source(
        VIEWS_JS, "function actionPrintSentence(item, owner, evidence)"
    ))
    _assert_in_order(sentence, (
        'el("span", { className: "print-only" }',
        "item.action,",
        "` — Responsável: ${owner}`",
        "` — Prazo/contexto: ${item.due_context}`",
        "evidence,",
    ))
    # No PDF: todo botão some, o span do tempo fica em linha com o texto.
    hidden = PRINT_CSS[:PRINT_CSS.index("display: none !important;")]
    assert re.search(r"\n\s+\.screen-only,\n", hidden) and re.search(r"\n\s+button,\n", hidden)
    assert re.search(r"span\.print-only \{\s*display: inline !important;\s*\}", PRINT_CSS)
    _assert_in_order(PRINT_CSS, (".print-only {", "display: block !important;",
                                 "span.print-only {", "display: inline !important;"))
    assert re.search(r"\.print-only \{\s*display: none;\s*\}", APP_CSS)
    # O player é só de tela.
    assert 'className: "audio-player glass screen-only"' in PLAYER_JS
    assert "audio-player" not in PRINT_CSS


# --- CA-46.4: erro de mídia e descarte ----------------------------------------------------------


def test_media_error_checks_status_before_message() -> None:
    assert f'const AUDIO_ERROR_MESSAGE =\n  "{AUDIO_ERROR}";' in APP_JS
    assert ("onMediaError: (meetingId, source) => handlePlayerMediaError(meetingId, source),"
            in APP_JS)
    handler = _function_source(APP_JS, "async function handlePlayerMediaError(meetingId, source)")
    _assert_in_order(handler, (
        "const epoch = playerState.epoch;",
        "await api.getMeetingStatus(meetingId);",
        "noteBackendResult(failure);",
        # Reunião e sessão conferidas depois da espera, antes de qualquer mensagem.
        "if (!stillShowing() || isNetworkError(failure)) {",
        "return;",
        "failure instanceof api.ApiError && failure.status === 401",
        "state.paired = false;",
        "const paired = await requestPairing();",
        "if (paired || !stillShowing()) {",
        "return;",
        "player.showError(AUDIO_ERROR_MESSAGE);",
    ))
    showing = handler[handler.index("const stillShowing"):handler.index("let failure")]
    for check in ("epoch === playerState.epoch", "playerState.meetingId === meetingId",
                  "isCurrentMeeting(meetingId)", "state.detail.meeting.id === meetingId",
                  "player.isCurrentSource(source)"):
        assert check in showing, check
    # Sem callApi: ele repetiria a chamada sozinho e esconderia o 401 do fluxo do player.
    assert "callApi" not in handler
    assert handler.count("player.showError(") == 1
    assert APP_JS.count("player.showError(") == 1


def test_player_stops_before_delete_and_route_change() -> None:
    stop = _function_source(APP_JS, "function stopPlayer()")
    _assert_in_order(stop, ("playerState.epoch += 1;", "player.stop();"))
    assert APP_JS.count("player.stop();") == 1

    delete = _function_source(APP_JS, "async function handleDelete(meeting, opener)")
    _assert_in_order(delete, (
        "await views.confirmWithDialog(",
        "if (!confirmed) {",
        "stopPlayer();",
        "await callApi(() => api.deleteMeeting(meeting.id));",
    ))
    reprocess = _function_source(APP_JS, "async function handleReprocess(")
    _assert_in_order(reprocess, (
        "await views.confirmWithDialog(",
        "button.disabled = true;",
        "stopPlayer();",
        "await callApi(() => api.reprocessMeeting(meeting.id, {",
    ))
    leave = _function_source(APP_JS, "function leaveMeeting()")
    assert leave.split("{", 1)[1].lstrip().startswith("stopPlayer();"), leave
    purge = _function_source(APP_JS, "function purgeMeetingState(meetingId)")
    _assert_in_order(purge, ("if (playerState.meetingId === meetingId) {", "stopPlayer();",
                             "views.clear(dom.meetingView);"))
    purge_all = _function_source(APP_JS, "function purgeAllState()")
    _assert_in_order(purge_all, ("stopPlayer();", "leaveMeeting();"))
    logout = _function_source(APP_JS, "function bindPrivacy()")
    _assert_in_order(logout, ("dom.btnLogout.disabled = true;", "stopPlayer();",
                              "await api.logout();", "purgeAllState();"))
