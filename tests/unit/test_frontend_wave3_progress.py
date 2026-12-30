"""Onda 3 / confianca-e-ergonomia-ui, fatia F2: ETA na tela, aviso de conclusão e destaque.

- RF-06 (CA-31.1, CA-31.2): texto do tempo restante para cada estado do `eta`, linha escondida
  sem `eta`, anúncio ao leitor de tela só quando o estado muda.
- RF-07 (CA-31.3): permissão pedida só no clique; sem suporte ou negada, nada aparece; aviso
  sem o título da reunião; `notificationclick` valida o id antes de abrir a reunião.
- RF-07 (CA-31.4, CA-31.5): selo textual "nova" no Histórico; `/seen` só com a tela visível e
  404 ignorado; observador só com reunião ativa; ids só em memória.

Sem node no host: as checagens leem o código-fonte servido (padrão das Ondas 2 e 3). Os passos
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
SW_JS = (FRONTEND / "sw.js").read_text(encoding="utf-8")
APP_CSS = (FRONTEND / "css" / "app.css").read_text(encoding="utf-8")

ETA_EXPECTED = {
    "queued": "Na fila. A estimativa aparece quando o processamento começar.",
    "preparing_model": "",
    "measuring": "Calculando a estimativa…",
    "learning": "Ainda sem estimativa neste PC. Ela aparece depois das primeiras reuniões.",
    "overrun": "Está demorando mais que o previsto. O processamento continua.",
}
NOTIFY_HELP = (
    "Funciona com o Cras Atas aberto. No iPhone, só com o app instalado na Tela de Início."
)
# Ids fictícios: só o formato importa.
VALID_MEETING_ID = "3f2b8c1e-0000-4000-8000-00000000abcd"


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


def _eta_texts() -> dict[str, str]:
    start = VIEWS_JS.index("const ETA_TEXTS = {")
    block = _balanced(VIEWS_JS, VIEWS_JS.index("{", start))
    return dict(re.findall(r'^\s*(\w+): "([^"]*)",$', block, flags=re.MULTILINE))


# --- RF-06: tempo restante -------------------------------------------------------------------


def test_eta_text_covers_every_state():
    assert _eta_texts() == ETA_EXPECTED

    eta = _function_source(VIEWS_JS, "export function etaText(")
    estimated = _balanced(eta, eta.index("{", eta.index('if (eta.state === "estimated")')))
    _assert_in_order(estimated, (
        "const seconds = Number(eta.remaining_sec);",
        "if (!Number.isFinite(seconds) || seconds <= 0) {",
        'return "";',
        "if (seconds >= 61) {",
        "return `Faltam cerca de ${Math.ceil(seconds / 60)} min`;",
        'return seconds >= 30 ? "Falta cerca de 1 min" : "Terminando";',
    ))
    # Estado desconhecido: nada na tela (sem cair em `undefined` nem em texto de outro estado).
    assert (
        'return Object.prototype.hasOwnProperty.call(ETA_TEXTS, eta.state) '
        '? ETA_TEXTS[eta.state] : "";\n}'
    ) in eta

    # A linha fica junto da barra, com id e classe do plano, e `update` só troca o texto.
    card = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    _assert_in_order(card, (
        "const eta = etaText(meeting.eta);",
        'el("progress", {',
        'className: "processing-eta",',
        'attrs: { id: "processing-eta", hidden: !eta },',
        "text: eta,",
        "dataset: { stageHint: \"\" },",
    ))
    update = _function_source(VIEWS_JS, "export function updateProcessingCard(")
    eta_update = update[update.index('const etaNode = card.querySelector("#processing-eta");'):]
    _assert_in_order(eta_update, (
        "if (etaNode) {",
        "const eta = etaText(status.eta);",
        "etaNode.textContent = eta;",
        "etaNode.hidden = !eta;",
    ))
    assert "innerHTML" not in eta_update
    assert ".processing-eta {" in APP_CSS


def test_missing_eta_is_tolerated():
    eta = _function_source(VIEWS_JS, "export function etaText(")
    guard = 'if (!eta || typeof eta !== "object") {\n    return "";\n  }'
    assert guard in eta
    assert eta.index(guard) < eta.index("eta.state")
    # Sem `eta` (B1 revertida, reunião terminal ou corrida do polling): linha escondida.
    card = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    assert "hidden: !eta" in card
    # app.js não lê `eta.state` sem checar o objeto antes.
    announce_change = _function_source(APP_JS, "function announceEtaChange(")
    assert (
        'const etaState = status.eta && typeof status.eta === "object" ? status.eta.state : null;'
    ) in announce_change
    assert "status.eta.remaining_sec" not in APP_JS
    # `result_unseen` ausente vale "vista": nada de selo nem de /seen.
    badge = _function_source(VIEWS_JS, "export function unseenBadgeText(")
    assert 'if (!meeting || meeting.result_unseen !== true) {\n    return "";' in badge
    seen = _function_source(APP_JS, "function markSeenWhenVisible(")
    assert "meeting.result_unseen !== true" in seen


def test_eta_is_announced_only_on_state_change():
    announce_change = _function_source(APP_JS, "function announceEtaChange(")
    _assert_in_order(announce_change, (
        "if (etaState === poll.etaState) {",
        "return;",
        "poll.etaState = etaState;",
        "const text = views.etaText(status.eta);",
        "if (text) {",
        "announce(text);",
    ))
    polling = _function_source(APP_JS, "function startPolling(")
    assert "const poll = { id: meetingId, controller, timer: null, etaState: null };" in polling
    _assert_in_order(polling, (
        'views.updateProcessingCard($("processamento"), status);',
        "announceEtaChange(poll, status);",
    ))
    assert APP_JS.count("announceEtaChange(") == 2  # definição + uma chamada no polling
    # A linha do ETA não é região viva: o número muda a cada 2 s sem ser lido de novo.
    card = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    eta_node = card[card.index('className: "processing-eta",'):]
    eta_node = eta_node[:eta_node.index("}),")]
    assert "aria-live" not in eta_node
    assert "role" not in eta_node
    # O anúncio fica só em app.js; views.js não chama `announce` (só um comentário o cita).
    assert not re.search(r"(?<![`\w])announce\(", VIEWS_JS)
    update = _function_source(VIEWS_JS, "export function updateProcessingCard(")
    assert "announce" not in update


# --- RF-07: aviso do sistema (CA-31.3) ---------------------------------------------------------


def test_permission_is_requested_only_on_click():
    sources = {"app.js": APP_JS, "views.js": VIEWS_JS, "api.js": API_JS, "sw.js": SW_JS}
    for name, source in sources.items():
        expected = 1 if name == "app.js" else 0
        assert source.count("requestPermission") == expected, name
    handler = _function_source(APP_JS, "async function handleRequestNotification(")
    assert "await Notification.requestPermission();" in handler
    # O handler só chega à tela pelo card; nenhuma outra chamada (carga, rota, polling).
    assert APP_JS.count("handleRequestNotification") == 2
    assert "  onRequestNotification: handleRequestNotification,\n" in APP_JS
    assert "  canRequestNotification: canAskNotification,\n" in APP_JS
    init = _function_source(APP_JS, "async function init(")
    assert "Notification" not in init

    card = _function_source(VIEWS_JS, "export function renderProcessingCard(")
    calls = [m.start() for m in re.finditer(r"onRequestNotification\(", card)]
    assert len(calls) == 1
    click = card[card.rfind("on: { click:", 0, calls[0]):calls[0]]
    assert click.startswith("on: { click: (event) => ")
    _assert_in_order(card, (
        "const offerNotification = typeof canRequestNotification === \"function\"",
        "&& canRequestNotification();",
        "if (offerNotification) {",
        'text: "Avisar quando terminar",',
        'text: NOTIFY_HELP }',
    ))
    assert f'export const NOTIFY_HELP = "{NOTIFY_HELP}";' in VIEWS_JS
    # Pedir permissão é local: o botão não trava sem o PC.
    button = card[card.index('text: "Avisar quando terminar",'):]
    button = button[:button.index("}),")]
    assert "requiresServer" not in button
    assert "btn-primary" not in button


def test_notification_denied_or_unsupported_is_silent():
    supported = _function_source(APP_JS, "function notificationsSupported(")
    for check in ('"Notification" in window', "window.isSecureContext",
                  '"serviceWorker" in navigator'):
        assert check in supported, check
    ask = _function_source(APP_JS, "function canAskNotification(")
    assert 'notificationsSupported() && Notification.permission === "default"' in ask

    handler = _function_source(APP_JS, "async function handleRequestNotification(")
    _assert_in_order(handler, (
        "try {",
        "await Notification.requestPermission();",
        "} catch {",
        'permission = "denied";',
        'if (permission === "default") {',
        "return;",
        'const row = button.closest("[data-notify]");',
        "row.hidden = true;",
    ))

    notify = _function_source(APP_JS, "async function notifyMeetingFinished(")
    _assert_in_order(notify, (
        'if (!notificationsSupported() || Notification.permission !== "granted") {',
        "return;",
        "try {",
        "await navigator.serviceWorker.getRegistration();",
        "if (!registration) {",
        "await registration.showNotification(",
        "} catch {",
    ))
    # `serviceWorker.ready` nunca resolve sem registro: travaria o fluxo em HTTP de LAN.
    assert "serviceWorker.ready" not in APP_JS
    for name in ("async function handleRequestNotification(",
                 "async function notifyMeetingFinished("):
        body = _function_source(APP_JS, name)
        assert "showAlert" not in body, name
        assert "console." not in body, name


def test_notification_body_has_no_title():
    text = _function_source(VIEWS_JS, "export function finishNotificationText(")
    assert "title" not in text
    _assert_in_order(text, (
        'meeting.status === "completed"',
        'meeting.has_minutes === false ? "Transcrição pronta" : "Ata pronta"',
        '"Falha no processamento"',
        'const created = new Date(meeting.created_at || "");',
        "return `${prefix}: reunião de ${day} às ${notifyTimeFormatter.format(created)}`;",
    ))
    assert (
        'const notifyDateFormatter = new Intl.DateTimeFormat("pt-BR", '
        '{ day: "2-digit", month: "2-digit" });'
    ) in VIEWS_JS
    assert (
        'const notifyTimeFormatter = new Intl.DateTimeFormat("pt-BR", '
        '{ hour: "2-digit", minute: "2-digit" });'
    ) in VIEWS_JS

    notify = _function_source(APP_JS, "async function notifyMeetingFinished(")
    show = notify[notify.index("registration.showNotification("):]
    show = show[:show.index("});") + 3]
    assert show == (
        "registration.showNotification(views.finishNotificationText(meeting), {\n"
        '      tag: "reuniao-" + meeting.id,\n'
        "      data: { id: meeting.id },\n"
        "    });"
    )
    # O anúncio na tela de um fim fora da reunião também não usa o título.
    finished = _function_source(APP_JS, "function handleMeetingFinished(")
    assert "title" not in finished
    assert "views.finishNotificationText(meeting)" in finished


def test_notification_click_opens_meeting():
    pattern = re.search(r"const MEETING_ID_PATTERN = /(.+)/;", SW_JS)
    assert pattern is not None
    meeting_id = re.compile(pattern.group(1))
    assert meeting_id.fullmatch(VALID_MEETING_ID)
    for bad in ("", "abc", "../privacidade", "javascript:alert(1)",
                VALID_MEETING_ID.upper(), VALID_MEETING_ID + "/x", "x" + VALID_MEETING_ID,
                "00000000-0000-4000-8000-00000000000g"):
        assert meeting_id.search(bad) is None, bad

    click = _listener_body(SW_JS, 'self.addEventListener("notificationclick", (event) => {')
    _assert_in_order(click, (
        "event.notification.close();",
        'typeof data.id === "string" && MEETING_ID_PATTERN.test(data.id) ? data.id : null',
        "id ? `/#/reuniao/${id}` : \"/#/historico\"",
        "event.waitUntil(",
        'self.clients.matchAll({ type: "window" })',
        "client.focus()",
        "askPageToOpen(focused, id)",
        "self.clients.openWindow(target)",
    ))
    assert ".navigate(" not in click
    assert "event.notification.title" not in click
    # Id inválido também é barrado na página, com o mesmo formato do sw.js.
    page_pattern = re.search(r"^const MEETING_ID_PATTERN = /(.+)/;$", APP_JS, flags=re.MULTILINE)
    assert page_pattern is not None
    assert page_pattern.group(1) == pattern.group(1)
    # Cache e guardas da casca intactos (CA-31.3 não muda a política de rede).
    assert re.search(r'const CACHE_NAME = "cras-atas-shell-v\d+";', SW_JS)
    assert (
        'if (request.method !== "GET" || url.origin !== self.location.origin || '
        'url.pathname.startsWith("/api/")) {\n    return;\n  }'
    ) in SW_JS
    assert SW_JS.count("addEventListener(") == 4


def test_notification_click_keeps_open_page():
    """Review do PR #96 (Important): tocar no aviso não recarrega a aba aberta.

    `client.navigate()` para a URL já aberta recarrega a página e perde a ata em edição. O
    sw.js pede a rota por mensagem; a página troca só o hash. Na F3 a reserva com
    `navigate()` saiu: com a página travada, a mensagem fica na fila e é tratada ao destravar
    (provado no navegador com a ata em edição). Uma falha do `focus()` não impede a mensagem.
    """
    click = _listener_body(SW_JS, 'self.addEventListener("notificationclick", (event) => {')
    _assert_in_order(click, (
        "let focused = client;",
        "try {",
        "focused = (await client.focus()) || client;",
        "} catch {",
        "}",
        "await askPageToOpen(focused, id);",
        "return;",
        "self.clients.openWindow(target)",
    ))
    assert ".navigate(" not in SW_JS
    focus = click[click.index("let focused = client;"):click.index("await askPageToOpen(")]
    assert re.search(
        r"try \{\s*focused = \(await client\.focus\(\)\) \|\| client;\s*\} catch \{", focus
    ), focus
    # `client.url` fica desatualizado depois de trocas de hash: não serve de critério.
    assert "client.url" not in SW_JS
    assert "const OPEN_MEETING_ACK_MS = 3000;" in SW_JS

    ask = _function_source(SW_JS, "function askPageToOpen(")
    _assert_in_order(ask, (
        "const channel = new MessageChannel();",
        "setTimeout(() => {",
        "resolve(false);",
        "}, OPEN_MEETING_ACK_MS);",
        'resolve(Boolean(message.data && message.data.type === "open-meeting-ack"));',
        'client.postMessage({ type: "open-meeting", id }, [channel.port2]);',
        "} catch {",
        "resolve(false);",
    ))

    page = _function_source(APP_JS, "function bindOpenMeetingMessages(")
    _assert_in_order(page, (
        'navigator.serviceWorker.addEventListener("message", (event) => {',
        'data.type !== "open-meeting"',
        'typeof data.id === "string" && MEETING_ID_PATTERN.test(data.id) ? data.id : null',
        'id ? `#/reuniao/${id}` : "#/historico"',
        'port.postMessage({ type: "open-meeting-ack" });',
        "if (window.location.hash !== hash) {",
        "navigate(hash);",
        "navigator.serviceWorker.startMessages();",
    ))
    for forbidden in ("reload", "location.href", "location.assign", "location.replace"):
        assert forbidden not in page, forbidden
    # Ouvinte ligado antes do primeiro `await` do init: a mensagem de uma aba carregando
    # fica na fila até ele existir.
    init = _function_source(APP_JS, "async function init(")
    assert init.count("bindOpenMeetingMessages();") == 1
    assert init.index("bindOpenMeetingMessages();") < init.index("await ")


def test_opened_finished_meeting_is_not_announced_later():
    """Review do PR #96 (Nit): ativa que terminou e foi aberta antes do tick não gera aviso."""
    load = _function_source(APP_JS, "async function loadMeeting(")
    _assert_in_order(load, (
        "trackActiveMeeting(detail.meeting);",
        "startPolling(meetingId);",
        "if (isTerminal(status) && !announceResult) {",
        "state.watch.active.delete(meetingId);",
        "if (announceResult) {",
        "handleMeetingFinished(detail.meeting, { announced: true });",
        "markSeenWhenVisible(detail.meeting);",
    ))
    # Fim acompanhado na tela (polling) segue avisando uma vez; reprocessar rearma o aviso.
    track = _function_source(APP_JS, "function trackActiveMeeting(")
    _assert_in_order(track, ("state.watch.active.add(meeting.id);",
                             "state.watch.notified.delete(meeting.id);"))
    finished = _function_source(APP_JS, "function handleMeetingFinished(")
    _assert_in_order(finished, ("if (watch.notified.has(meeting.id)) {",
                                "notifyMeetingFinished(meeting);"))


# --- RF-07: destaque no Histórico e "vista" (CA-31.4, CA-31.5) ---------------------------------


def test_history_unseen_badges_are_textual():
    badge = _function_source(VIEWS_JS, "export function unseenBadgeText(")
    _assert_in_order(badge, (
        'if (meeting.status === "completed") {',
        'return meeting.has_minutes === false ? "Transcrição pronta · nova" : "Ata pronta · nova";',
        'return meeting.status === "failed" ? "Falhou · nova" : "";',
    ))
    assert badge.count("Ata pronta") == 1  # falha nunca usa o selo de ata pronta

    item = _function_source(VIEWS_JS, "export function renderHistoryItem(")
    _assert_in_order(item, (
        "const badge = unseenBadgeText(meeting);",
        'className: badge ? "history-item history-item-unseen" : "history-item",',
        'el("strong", { text: meeting.title || "Reunião sem título" }),',
        'el("span", { className: "history-meta", text: meta }),',
        'statusTag(historyStatus(meeting, badge), {',
        'className: "history-badge", text: badge || statusLabel(meeting),',
    ))
    assert "btn-primary" not in item
    assert "innerHTML" not in item
    assert ".history-badge {" in APP_CSS
    assert ".history-item-unseen .history-link strong {" in APP_CSS


def test_seen_is_sent_only_when_visible_and_ignores_404():
    assert (
        "export function markMeetingSeen(meetingId, { signal } = {}) {\n"
        '  return request(meetingPath(meetingId, "/seen"), { method: "POST", signal });\n'
        "}"
    ) in API_JS

    when_visible = _function_source(APP_JS, "function markSeenWhenVisible(")
    _assert_in_order(when_visible, (
        "!isTerminal(meeting.status)",
        'if (document.visibilityState === "visible") {',
        "sendSeen(meeting.id);",
        "} else {",
        "state.seenPending = meeting.id;",
    ))
    load = _function_source(APP_JS, "async function loadMeeting(")
    _assert_in_order(load, ("renderCurrentMeeting();", "markSeenWhenVisible(detail.meeting);"))

    send = _function_source(APP_JS, "async function sendSeen(")
    _assert_in_order(send, (
        "try {",
        "await api.markMeetingSeen(meetingId);",
        "} catch {",
        "return;",
        "}",
        "result_unseen = false;",
    ))
    # Fora de callApi: 401 não abre o pareamento e 404/rede não viram erro na tela.
    assert "callApi(" not in send
    assert "showAlert" not in send
    assert APP_JS.count("api.markMeetingSeen(") == 1

    shell = _function_source(APP_JS, "function bindShell(")
    visible = _listener_body(shell, 'document.addEventListener("visibilitychange", () => {')
    _assert_in_order(visible, (
        'if (document.visibilityState !== "visible") {',
        "return;",
        "const pendingSeen = state.seenPending;",
        "state.seenPending = null;",
        "if (isCurrentMeeting(pendingSeen)) {",
        "sendSeen(pendingSeen);",
    ))
    assert "state.seenPending = null;" in _function_source(APP_JS, "function leaveMeeting(")


def test_watcher_runs_only_with_active_meetings():
    assert "const FINISH_WATCH_INTERVAL_MS = 10000;" in APP_JS

    track = _function_source(APP_JS, "function trackActiveMeeting(")
    assert "!views.ACTIVE_STATUSES.has(meeting.status)" in track
    ids = _function_source(APP_JS, "function watchedIds(")
    _assert_in_order(ids, (
        "const openId = state.poll ? state.poll.id : null;",
        "[...state.watch.active].filter((id) => id !== openId)",
    ))
    guard = "if (watch.controller || isOffline() || watchedIds().length === 0) {\n    return;"
    start = _function_source(APP_JS, "function startFinishWatcher(")
    assert guard in start
    _assert_in_order(start, (
        guard,
        "window.setTimeout(checkFinishedMeetings, FINISH_WATCH_INTERVAL_MS)",
    ))

    check = _function_source(APP_JS, "async function checkFinishedMeetings(")
    assert guard in check
    _assert_in_order(check, (
        guard,
        "api.listMeetings({ limit: FINISH_WATCH_PAGE_SIZE, signal: controller.signal })",
        "if (isNetworkError(error)) {",
        'setBackendStatus("offline");',
        "if (error.status === 401) {",
        "watch.active.clear();",
        "return;",
        "syncWatchedMeetings(items);",
        "startFinishWatcher();",
    ))
    assert "callApi(" not in check  # sem sessão para em silêncio, sem pareamento

    status = _function_source(APP_JS, "function setBackendStatus(")
    offline = status[status.index('if (status === "offline") {'):status.index("if (previous")]
    assert "stopFinishWatcher();" in offline
    online = status[status.index('if (previous === "offline" && status === "online") {'):]
    assert "startFinishWatcher();" in online

    purge = _function_source(APP_JS, "function purgeAllState(")
    _assert_in_order(purge, (
        "leaveMeeting();",
        "stopFinishWatcher();",
        "state.watch.active.clear();",
        "state.watch.notified.clear();",
    ))
    shell = _function_source(APP_JS, "function bindShell(")
    visible = _listener_body(shell, 'document.addEventListener("visibilitychange", () => {')
    assert "startFinishWatcher({ immediate: true });" in visible
    assert "startFinishWatcher();" in _function_source(APP_JS, "function leaveMeeting(")
    history = _function_source(APP_JS, "async function loadHistory(")
    _assert_in_order(history, ("syncWatchedMeetings(page.items);", "startFinishWatcher();"))

    # Fim detectado: anúncio, Histórico e aviso, uma vez por reunião.
    finished = _function_source(APP_JS, "function handleMeetingFinished(")
    _assert_in_order(finished, (
        "watch.active.delete(meeting.id);",
        "if (watch.notified.has(meeting.id)) {",
        "return;",
        "watch.notified.add(meeting.id);",
        "announce(",
        "replaceHistoryItem(meeting);",
        "notifyMeetingFinished(meeting);",
    ))
    sync = _function_source(APP_JS, "function syncWatchedMeetings(")
    assert "item.id !== openId" in sync
    polling = _function_source(APP_JS, "function startPolling(")
    _assert_in_order(polling, ("state.watch.active.delete(meetingId);", "stopPolling();",
                               "await loadMeeting(meetingId, { announceResult: true });"))
    load = _function_source(APP_JS, "async function loadMeeting(")
    _assert_in_order(load, (
        "trackActiveMeeting(detail.meeting);",
        "startPolling(meetingId);",
        "handleMeetingFinished(detail.meeting, { announced: true });",
    ))


def test_no_meeting_data_in_local_storage():
    browser_sources = {path.name: path.read_text(encoding="utf-8")
                       for path in sorted(JS_DIR.glob("*.js"))}
    browser_sources["sw.js"] = SW_JS
    for name, source in browser_sources.items():
        for api in ("sessionStorage", "indexedDB", "document.cookie"):
            assert api not in source, (name, api)
        if name not in {"api.js", "preferences.js"}:
            assert "localStorage" not in source, name
        if name != "sw.js":
            assert "caches." not in source, name
    # Só o endereço do PC e uma preferência local de transparência ficam guardados.
    preferences_js = (JS_DIR / "preferences.js").read_text(encoding="utf-8")
    writes = {
        "api.js": re.findall(r"localStorage\?\.setItem\(([^,]+),", API_JS),
        "preferences.js": re.findall(r"localStorage\.setItem\(([^,]+),", preferences_js),
    }
    assert writes == {
        "api.js": ["API_BASE_STORAGE_KEY"],
        "preferences.js": ["REDUCE_TRANSPARENCY_KEY"],
    }
    assert 'const API_BASE_STORAGE_KEY = "cras_api_base";' in API_JS
    assert 'const REDUCE_TRANSPARENCY_KEY = "cras_reduce_transparency";' in preferences_js
    # Ids acompanhados ficam em Sets da memória da aba.
    assert (
        "watch: { active: new Set(), notified: new Set(), timer: null, controller: null },"
    ) in APP_JS
    # O aviso leva só o id; o service worker não grava nada dele.
    click = _listener_body(SW_JS, 'self.addEventListener("notificationclick", (event) => {')
    assert "cache" not in click.lower()
