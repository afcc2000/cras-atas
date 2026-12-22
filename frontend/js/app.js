// Orquestração da PWA cras.atas: rotas, gravação com consentimento, importação,
// polling de status, edição, exportação, histórico e exclusão definitiva.

import * as api from "./api.js";
import {
  copyMinutesToClipboard,
  shareMinutes,
  triggerMarkdownDownload,
  triggerPrintPdf,
} from "./export.js";
import {
  MeetingRecorder,
  buildMeetingFormData,
  elapsedToIsoDuration,
  formatElapsed,
  protectUnsavedWork,
  recordingFilename,
  recordingSupport,
  saveBlobLocally,
} from "./recorder.js";
import * as views from "./views.js";

const POLL_INTERVAL_MS = 2000;
const HISTORY_PAGE_SIZE = 20;
const ALLOWED_EXTENSIONS = [".m4a", ".mp3", ".wav", ".webm", ".ogg"];
const ROUTE_TITLES = {
  gravar: "Gravar",
  historico: "Histórico",
  privacidade: "Privacidade",
  reuniao: "Reunião",
};

const $ = (id) => document.getElementById(id);

const dom = {
  health: $("health-status"),
  tabs: Array.from(document.querySelectorAll(".tab-bar a[data-tab]")),
  capture: $("captacao"),
  captureTitle: $("capture-title"),
  secureAlert: $("secure-context-alert"),
  recIndicator: $("rec-indicator"),
  recStateText: $("rec-state-text"),
  recTimer: $("rec-timer"),
  recLive: $("rec-live"),
  btnRecord: $("btn-record"),
  btnPause: $("btn-pause"),
  btnStop: $("btn-stop"),
  btnDiscard: $("btn-discard"),
  wakeLockNote: $("wake-lock-note"),
  uploadRetry: $("upload-retry"),
  uploadRetryMessage: $("upload-retry-message"),
  btnRetryUpload: $("btn-retry-upload"),
  btnSaveRecording: $("btn-save-recording"),
  btnDropRecording: $("btn-drop-recording"),
  main: $("conteudo"),
  alert: $("app-alert"),
  announcer: $("announcer"),
  views: Array.from(document.querySelectorAll("[data-view]")),
  importCard: $("importar"),
  importForm: $("import-form"),
  importFile: $("import-file"),
  importTitle: $("import-title"),
  importSpeakers: $("import-speakers"),
  importAdvanced: $("import-advanced-options"),
  importAsr: $("import-asr-provider"),
  importAsrHint: $("import-asr-hint"),
  importButton: $("btn-import"),
  importStatus: $("import-status"),
  historyHeading: $("history-heading"),
  historySearch: $("history-search"),
  historyQuery: $("history-q"),
  historyStatus: $("history-status"),
  historyList: $("history-list"),
  historyMore: $("history-more"),
  meetingView: $("view-reuniao"),
  privacyHeading: $("privacy-heading"),
  privacyRuntime: $("privacy-runtime"),
  btnLogout: $("btn-logout"),
  consentDialog: $("consent-dialog"),
  consentForm: $("consent-form"),
  consentTitle: $("consent-title"),
  consentSpeakers: $("consent-speakers"),
  consentAdvanced: $("consent-advanced-options"),
  consentAsr: $("consent-asr-provider"),
  consentAsrHint: $("consent-asr-hint"),
  consentCheck: $("consent-check"),
  consentStart: $("consent-start"),
  consentCancel: $("consent-cancel"),
  confirmDialog: $("confirm-dialog"),
  pairDialog: $("pair-dialog"),
  pairForm: $("pair-form"),
  pairToken: $("pair-token"),
  pairError: $("pair-error"),
  pairSubmit: $("pair-submit"),
  pairCancel: $("pair-cancel"),
};

const state = {
  route: { name: "gravar", id: null },
  firstRoute: true,
  health: null,
  paired: false,
  detail: null,
  editing: false,
  includeTranscript: false,
  poll: null,
  history: { items: [], total: 0, offset: 0, q: "", seq: 0 },
  recordingMeta: null,
  pendingUpload: null,
  uploading: false,
  pairing: null,
};

const recorder = new MeetingRecorder();

// --- Utilidades de mensagem ---------------------------------------------------------------------

function announce(message) {
  dom.announcer.textContent = "";
  window.setTimeout(() => {
    dom.announcer.textContent = message;
  }, 60);
}

function announceRecording(message) {
  dom.recLive.textContent = "";
  window.setTimeout(() => {
    dom.recLive.textContent = message;
  }, 60);
}

function showAlert(message, source = "") {
  dom.alert.textContent = message;
  dom.alert.dataset.source = source;
  dom.alert.hidden = false;
}

function clearAlert() {
  dom.alert.textContent = "";
  dom.alert.dataset.source = "";
  dom.alert.hidden = true;
}

function errorMessage(error, fallback = "Algo deu errado. Tente novamente.") {
  if (!error) {
    return fallback;
  }
  if (error.status === 401) {
    return "Este aparelho precisa ser pareado com o PC para continuar.";
  }
  return error.message || fallback;
}

function isAbort(error) {
  return Boolean(error && error.name === "AbortError");
}

function focusElement(node) {
  if (node && typeof node.focus === "function") {
    node.focus({ preventScroll: false });
  }
}

// Depois de salvar, cancelar ou gerar a ata: foco no título visível da reunião, logo acima da
// barra de ações (o título interno da ata é só de impressão, #38).
function focusMeetingTitle() {
  focusElement(dom.meetingView.querySelector("[data-meeting-title]"));
}

// --- Pareamento (401) ------------------------------------------------------------------------

function requestPairing() {
  if (state.pairing) {
    return state.pairing;
  }
  const opener = document.activeElement;
  state.pairing = new Promise((resolve) => {
    dom.pairToken.value = "";
    dom.pairError.textContent = "";
    dom.pairSubmit.disabled = false;
    let busy = false;

    const finish = (paired) => {
      dom.pairForm.removeEventListener("submit", onSubmit);
      dom.pairCancel.removeEventListener("click", onCancel);
      dom.pairDialog.removeEventListener("cancel", onEscape);
      dom.pairToken.value = "";
      views.closeDialog(dom.pairDialog);
      state.pairing = null;
      if (opener && opener.isConnected) {
        focusElement(opener);
      }
      resolve(paired);
    };
    const onSubmit = async (event) => {
      event.preventDefault();
      if (busy) {
        return;
      }
      const token = dom.pairToken.value.trim();
      if (!token) {
        dom.pairError.textContent = "Digite o código de pareamento.";
        focusElement(dom.pairToken);
        return;
      }
      busy = true;
      dom.pairSubmit.disabled = true;
      dom.pairError.textContent = "";
      try {
        await api.pairToken(token);
        state.paired = true;
        announce("Aparelho pareado com o PC.");
        refreshAuthUi();
        finish(true);
      } catch (error) {
        dom.pairError.textContent = error.status === 401
          ? "Código incorreto. Confira o código exibido no terminal do PC."
          : errorMessage(error);
        dom.pairToken.select();
      } finally {
        busy = false;
        dom.pairSubmit.disabled = false;
      }
    };
    const onCancel = () => finish(false);
    const onEscape = (event) => {
      event.preventDefault();
      finish(false);
    };
    dom.pairForm.addEventListener("submit", onSubmit);
    dom.pairCancel.addEventListener("click", onCancel);
    dom.pairDialog.addEventListener("cancel", onEscape);
    views.openDialog(dom.pairDialog, { focus: dom.pairToken });
  });
  return state.pairing;
}

async function callApi(operation) {
  try {
    return await operation();
  } catch (error) {
    if (error instanceof api.ApiError && error.status === 401) {
      state.paired = false;
      const paired = await requestPairing();
      if (paired) {
        return operation();
      }
    }
    throw error;
  }
}

function refreshAuthUi() {
  const authRequired = Boolean(state.health && state.health.auth_required);
  dom.btnLogout.hidden = !(authRequired && state.paired);
  views.renderPrivacyRuntime(dom.privacyRuntime, state.health, { paired: state.paired });
}

// --- Saúde do servidor -----------------------------------------------------------------------

async function refreshHealth() {
  try {
    state.health = await api.getHealth();
    views.renderHealth(dom.health, state.health);
  } catch (error) {
    state.health = null;
    views.renderHealth(dom.health, null, error);
  }
  refreshAuthUi();
  syncAsrControls();
}

// --- Motor de transcrição (RF-01/RF-04) ------------------------------------------------------

// Mantém o seletor no padrão do servidor até a pessoa escolher outro motor (`reset` volta
// ao padrão) e atualiza a dica com o estado real dos motores informado por /health.
// Os rótulos das <option> acompanham o estado real dos modos (ex.: "já pronto no PC").
// `details`: as opções avançadas começam fechadas no reset, mas se o modo pré-selecionado pelo
// servidor ainda exigir download, o <details> abre para a escolha não ficar escondida.
function syncAsrSelect(select, hint, { reset = false, details = null } = {}) {
  if (!select) {
    return;
  }
  if (reset) {
    delete select.dataset.userChoice;
    if (details) {
      details.open = false;
    }
  }
  if (!select.dataset.userChoice || !views.isAsrProvider(select.value)) {
    select.value = views.defaultAsrProvider(state.health);
  }
  for (const option of Array.from(select.options)) {
    option.textContent = views.asrProviderLabel(option.value, state.health);
  }
  if (hint) {
    hint.textContent = views.asrProviderHint(select.value, state.health);
  }
  if (details && !select.dataset.userChoice && views.requiresAsrDownload(select.value, state.health)) {
    details.open = true;
  }
}

function syncAsrControls({ resetImport = false, resetConsent = false } = {}) {
  syncAsrSelect(dom.importAsr, dom.importAsrHint, { reset: resetImport, details: dom.importAdvanced });
  syncAsrSelect(dom.consentAsr, dom.consentAsrHint, { reset: resetConsent, details: dom.consentAdvanced });
}

function readAsrProvider(select) {
  return select && views.isAsrProvider(select.value) ? select.value : null;
}

function bindAsrSelect(select, hint) {
  if (!select) {
    return;
  }
  select.addEventListener("change", () => {
    select.dataset.userChoice = "1";
    syncAsrSelect(select, hint);
  });
}

async function ensurePaired() {
  if (!state.health || !state.health.auth_required) {
    return;
  }
  try {
    await callApi(() => api.listMeetings({ limit: 1 }));
    state.paired = true;
  } catch (error) {
    if (error.status === 401) {
      showAlert("Este aparelho ainda não foi pareado. Use o código exibido no terminal do PC.");
    }
  }
  refreshAuthUi();
}

// --- Rotas -----------------------------------------------------------------------------------

function parseRoute() {
  const raw = window.location.hash.replace(/^#\/?/, "");
  const [name, ...rest] = raw.split("/");
  if (name === "reuniao" && rest.length > 0 && rest[0]) {
    let id = rest[0];
    try {
      id = decodeURIComponent(id);
    } catch {
      // Mantém o valor bruto se a URL estiver malformada.
    }
    return { name: "reuniao", id };
  }
  if (name === "historico" || name === "privacidade") {
    return { name, id: null };
  }
  return { name: "gravar", id: null, focusImport: name === "importar" };
}

function updateCaptureVisibility() {
  const busy = recorder.state !== "idle" || Boolean(state.pendingUpload) || state.uploading;
  dom.capture.hidden = !(state.route.name === "gravar" || busy);
}

function leaveMeeting() {
  stopPolling();
  state.detail = null;
  state.editing = false;
  views.clear(dom.meetingView);
}

function applyRoute() {
  const previous = state.route;
  const route = parseRoute();
  const sameMeeting = previous.name === "reuniao" && route.name === "reuniao" && previous.id === route.id;
  if (!sameMeeting && previous.name === "reuniao") {
    leaveMeeting();
  }
  state.route = route;
  clearAlert();

  for (const view of dom.views) {
    view.hidden = view.dataset.view !== route.name;
  }
  const activeTab = route.name === "reuniao" ? "historico" : route.name;
  for (const tab of dom.tabs) {
    if (tab.dataset.tab === activeTab) {
      tab.setAttribute("aria-current", "page");
    } else {
      tab.removeAttribute("aria-current");
    }
  }
  document.title = `${ROUTE_TITLES[route.name]} · cras.atas`;
  updateCaptureVisibility();

  const moveFocus = !state.firstRoute;
  state.firstRoute = false;

  if (route.name === "historico") {
    loadHistory({ reset: true });
    if (moveFocus) {
      focusElement(dom.historyHeading);
    }
  } else if (route.name === "privacidade") {
    refreshAuthUi();
    if (moveFocus) {
      focusElement(dom.privacyHeading);
    }
  } else if (route.name === "reuniao") {
    if (!sameMeeting) {
      loadMeeting(route.id, { focus: moveFocus });
    }
  } else if (route.focusImport) {
    highlightImport();
  } else if (moveFocus) {
    focusElement(dom.captureTitle);
  }
}

function navigate(hash) {
  if (window.location.hash === hash) {
    applyRoute();
  } else {
    window.location.hash = hash;
  }
}

function highlightImport() {
  dom.importCard.classList.add("is-highlighted");
  dom.importCard.scrollIntoView({ block: "start" });
  focusElement(dom.importCard);
}

// --- Histórico (RF-10) -----------------------------------------------------------------------

async function loadHistory({ reset = true } = {}) {
  const history = state.history;
  const seq = ++history.seq;
  if (reset) {
    history.items = [];
    history.offset = 0;
  }
  dom.historyStatus.textContent = "Carregando reuniões…";
  dom.historyMore.disabled = true;
  try {
    const page = await callApi(() => api.listMeetings({
      q: history.q || undefined,
      limit: HISTORY_PAGE_SIZE,
      offset: history.offset,
    }));
    if (seq !== history.seq) {
      return;
    }
    history.items.push(...page.items);
    history.total = page.total;
    history.offset += page.items.length;
    views.renderHistory(dom.historyList, page.items, { append: !reset, onDelete: handleDelete });
    updateHistoryStatus();
  } catch (error) {
    if (seq !== history.seq) {
      return;
    }
    if (reset) {
      views.clear(dom.historyList);
    }
    dom.historyStatus.textContent = errorMessage(error, "Não foi possível carregar o histórico.");
  } finally {
    if (seq === history.seq) {
      dom.historyMore.disabled = false;
      dom.historyMore.hidden = history.offset >= history.total;
    }
  }
}

function updateHistoryStatus() {
  const { total, q } = state.history;
  if (total === 0) {
    dom.historyStatus.textContent = q
      ? `Nenhuma reunião encontrada para “${q}”.`
      : "Nenhuma reunião ainda. Grave ou importe um áudio na aba Gravar.";
  } else {
    dom.historyStatus.textContent = total === 1 ? "1 reunião." : `${total} reuniões.`;
  }
}

// --- Reunião: detalhe e polling (RF-04) ------------------------------------------------------

function stopPolling() {
  if (!state.poll) {
    return;
  }
  window.clearTimeout(state.poll.timer);
  state.poll.controller.abort();
  state.poll = null;
}

function startPolling(meetingId) {
  stopPolling();
  const controller = new AbortController();
  const poll = { id: meetingId, controller, timer: null };
  state.poll = poll;

  const tick = async () => {
    if (state.poll !== poll) {
      return;
    }
    try {
      const status = await callApi(() => api.getMeetingStatus(meetingId, { signal: controller.signal }));
      if (state.poll !== poll) {
        return;
      }
      if (!dom.alert.hidden && dom.alert.dataset.source === "poll") {
        clearAlert();
      }
      if (status.status === "completed" || status.status === "failed") {
        stopPolling();
        await loadMeeting(meetingId, { announceResult: true });
        return;
      }
      views.updateProcessingCard($("processamento"), status);
    } catch (error) {
      if (isAbort(error) || state.poll !== poll) {
        return;
      }
      if (error.status === 404) {
        purgeMeetingState(meetingId);
        showAlert("Esta reunião não existe mais no PC.");
        navigate("#/historico");
        return;
      }
      showAlert(error.code === "network_error"
        ? "Sem conexão com o PC local. Tentando novamente…"
        : errorMessage(error), "poll");
    }
    if (state.poll === poll) {
      poll.timer = window.setTimeout(tick, POLL_INTERVAL_MS);
    }
  };
  poll.timer = window.setTimeout(tick, POLL_INTERVAL_MS);
}

const meetingHandlers = {
  onRename: handleRename,
  onReprocess: handleReprocess,
  onDelete: handleDelete,
  onEditMinutes: handleEditMinutes,
  onCancelEdit: handleCancelEdit,
  onSaveMinutes: handleSaveMinutes,
  onRegenerate: handleRegenerate,
  onToggleTranscript: handleToggleTranscript,
  onExport: handleExport,
};

function renderCurrentMeeting() {
  const detail = state.detail;
  if (!detail) {
    return;
  }
  views.renderMeetingMain(dom.meetingView, detail, meetingHandlers, {
    editing: state.editing,
    includeTranscript: state.includeTranscript,
    health: state.health,
  });
  document.title = `${detail.meeting.title || "Reunião"} · cras.atas`;
}

function isCurrentMeeting(meetingId) {
  return state.route.name === "reuniao" && state.route.id === meetingId;
}

async function loadMeeting(meetingId, { focus = false, announceResult = false } = {}) {
  if (!state.detail || state.detail.meeting.id !== meetingId) {
    views.clear(dom.meetingView);
    dom.meetingView.append(views.el("p", { attrs: { role: "status" }, text: "Carregando reunião…" }));
  }
  try {
    const detail = await callApi(() => api.getMeeting(meetingId));
    if (!isCurrentMeeting(meetingId)) {
      return;
    }
    state.detail = detail;
    renderCurrentMeeting();
    const status = detail.meeting.status;
    if (views.ACTIVE_STATUSES.has(status)) {
      startPolling(meetingId);
    }
    if (announceResult) {
      announce(status === "completed" ? "Ata pronta." : "O processamento falhou.");
    }
    if (focus || announceResult) {
      focusElement(dom.meetingView.querySelector("[data-meeting-title]"));
    }
  } catch (error) {
    if (!isCurrentMeeting(meetingId)) {
      return;
    }
    views.clear(dom.meetingView);
    if (error.status === 404) {
      purgeMeetingState(meetingId);
      dom.meetingView.append(
        views.el("h2", { text: "Reunião não encontrada", attrs: { tabindex: "-1", "data-meeting-title": "" } }),
        views.el("p", { text: "Ela pode ter sido excluída definitivamente." }),
        views.el("a", { className: "button-link", attrs: { href: "#/historico" }, text: "Voltar ao histórico" }),
      );
    } else {
      dom.meetingView.append(
        views.el("p", { className: "notice is-error", attrs: { role: "alert" }, text: errorMessage(error, "Não foi possível abrir a reunião.") }),
        views.el("div", { className: "btn-row" }, views.el("button", {
          className: "btn-primary",
          text: "Tentar novamente",
          attrs: { type: "button" },
          on: { click: () => loadMeeting(meetingId, { focus: true }) },
        })),
      );
    }
    if (focus) {
      focusElement(dom.meetingView.querySelector("[data-meeting-title]") || dom.main);
    }
  }
}

function purgeMeetingState(meetingId) {
  if (state.poll && state.poll.id === meetingId) {
    stopPolling();
  }
  if (state.detail && state.detail.meeting.id === meetingId) {
    state.detail = null;
    state.editing = false;
    views.clear(dom.meetingView);
  }
  const history = state.history;
  const before = history.items.length;
  history.items = history.items.filter((item) => item.id !== meetingId);
  if (history.items.length !== before) {
    history.total = Math.max(0, history.total - 1);
    history.offset = Math.max(0, history.offset - 1);
  }
  for (const node of Array.from(dom.historyList.children)) {
    if (node.dataset.meetingId === meetingId) {
      node.remove();
    }
  }
  if (state.route.name === "historico") {
    updateHistoryStatus();
  }
}

// --- Ações da reunião ------------------------------------------------------------------------

async function handleRename(updates, { form, status }) {
  const meetingId = state.detail && state.detail.meeting.id;
  if (!meetingId) {
    return;
  }
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  status.textContent = "Salvando nomes…";
  try {
    await callApi(() => api.updateSpeakers(meetingId, updates));
    const detail = await callApi(() => api.getMeeting(meetingId));
    if (!isCurrentMeeting(meetingId)) {
      return;
    }
    state.detail = detail;
    renderCurrentMeeting();
    announce("Nomes atualizados em toda a transcrição e na ata.");
    // O formulário mora num acordeão: reabre antes de focar, senão o foco se perde (Risco 3).
    const participants = $("apoio-participantes");
    if (participants) {
      participants.open = true;
    }
    focusElement($("speakers-heading"));
  } catch (error) {
    if (form.isConnected) {
      status.textContent = errorMessage(error, "Não foi possível salvar os nomes.");
      submit.disabled = false;
    }
  }
}

function hasManualChanges(meetingId) {
  const detail = state.detail;
  if (!detail || detail.meeting.id !== meetingId) {
    return false;
  }
  const edited = Boolean(detail.minutes && detail.minutes.is_edited);
  const renamed = (detail.speakers || []).some(
    (speaker) => speaker.display_name && speaker.display_name !== speaker.default_label,
  );
  return edited || renamed;
}

async function handleReprocess(meeting, button, { asrProvider = null, confirmIfEdited = false } = {}) {
  const provider = views.isAsrProvider(asrProvider) ? asrProvider : null;
  // Reprocessar substitui falantes, transcrição e ata: confirma antes de descartar edições.
  // O botão só é desabilitado depois do diálogo, para o foco voltar a ele ao cancelar.
  if (confirmIfEdited && hasManualChanges(meeting.id)) {
    const engine = views.asrProviderLabel(provider || meeting.asr_provider, state.health);
    const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
      title: "Descartar as edições e reprocessar?",
      message: `Reprocessar com ${engine} refaz a transcrição a partir do áudio guardado no PC e cria uma nova ata. As edições manuais da ata e os nomes dados aos participantes serão descartados.`,
      confirmLabel: "Reprocessar e descartar edições",
    });
    if (!confirmed) {
      return;
    }
  }
  button.disabled = true;
  try {
    await callApi(() => api.reprocessMeeting(meeting.id, {
      expectedSpeakers: meeting.expected_speakers ?? null,
      asrProvider: provider,
    }));
    announce(provider
      ? `Processamento reiniciado com ${views.asrProviderLabel(provider, state.health)}.`
      : "Processamento reiniciado.");
    state.detail = null;
    await loadMeeting(meeting.id, { focus: true });
  } catch (error) {
    showAlert(error.code === "already_processing"
      ? "Esta reunião já está em processamento."
      : errorMessage(error, "Não foi possível reprocessar."));
    if (button.isConnected) {
      button.disabled = false;
    }
  }
}

async function handleDelete(meeting, opener) {
  const title = meeting.title || "Reunião sem título";
  const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
    title: "Excluir definitivamente?",
    message: `“${title}” será apagada do PC: áudio, transcrição e ata. Não há lixeira e não é possível desfazer.`,
    confirmLabel: "Excluir definitivamente",
  });
  if (!confirmed) {
    return;
  }
  if (opener && opener.isConnected) {
    opener.disabled = true;
  }
  try {
    await callApi(() => api.deleteMeeting(meeting.id));
  } catch (error) {
    if (error.status !== 404) {
      showAlert(errorMessage(error, "Não foi possível excluir a reunião."));
      if (opener && opener.isConnected) {
        opener.disabled = false;
      }
      return;
    }
  }
  const wasOpen = isCurrentMeeting(meeting.id);
  purgeMeetingState(meeting.id);
  announce("Reunião excluída definitivamente.");
  if (wasOpen) {
    navigate("#/historico");
  } else if (state.route.name === "historico") {
    focusElement(dom.historyHeading);
    if (state.history.items.length === 0 && state.history.total > 0) {
      loadHistory({ reset: true });
    }
  }
}

function handleEditMinutes() {
  state.editing = true;
  renderCurrentMeeting();
  focusElement($("editor-heading"));
}

function handleCancelEdit() {
  state.editing = false;
  renderCurrentMeeting();
  focusMeetingTitle();
}

async function handleSaveMinutes(payload, { form, status }) {
  const meetingId = state.detail && state.detail.meeting.id;
  if (!meetingId) {
    return;
  }
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  status.textContent = "Salvando ata…";
  try {
    const result = await callApi(() => api.updateMinutes(meetingId, payload));
    if (!isCurrentMeeting(meetingId) || !state.detail) {
      return;
    }
    state.detail.meeting = result.meeting;
    state.detail.minutes = result.minutes;
    state.editing = false;
    renderCurrentMeeting();
    announce("Ata salva.");
    focusMeetingTitle();
  } catch (error) {
    if (form.isConnected) {
      status.textContent = errorMessage(error, "Não foi possível salvar a ata.");
      submit.disabled = false;
    }
  }
}

async function handleRegenerate(button) {
  const meetingId = state.detail && state.detail.meeting.id;
  if (!meetingId) {
    return;
  }
  const confirmReplaceEdits = () => views.confirmWithDialog(dom.confirmDialog, {
    title: "Substituir a ata editada?",
    message: "Esta ata tem edições manuais. Gerar novamente descarta essas edições e cria uma nova ata a partir da transcrição.",
    confirmLabel: "Substituir edições",
  });
  // Ata já sabidamente editada: confirma antes, sem provocar um 409 evitável.
  // O botão só é desabilitado fora do diálogo, para o foco voltar a ele ao cancelar.
  const knownEdited = Boolean(state.detail.minutes && state.detail.minutes.is_edited);
  if (knownEdited && !(await confirmReplaceEdits())) {
    return;
  }
  button.disabled = true;
  try {
    let result;
    try {
      result = await callApi(() => api.regenerateMinutes(meetingId, { force: knownEdited }));
    } catch (error) {
      // Edição feita em outro aparelho: o servidor responde 409 e a PWA pede confirmação.
      if (error.status !== 409 || error.code !== "minutes_edited") {
        throw error;
      }
      button.disabled = false;
      if (!(await confirmReplaceEdits())) {
        return;
      }
      button.disabled = true;
      result = await callApi(() => api.regenerateMinutes(meetingId, { force: true }));
    }
    if (!isCurrentMeeting(meetingId) || !state.detail) {
      return;
    }
    state.detail.minutes = result.minutes;
    renderCurrentMeeting();
    announce("Ata gerada novamente.");
    focusMeetingTitle();
  } catch (error) {
    showAlert(error.code === "already_processing"
      ? "A reunião ainda está em processamento."
      : errorMessage(error, "Não foi possível gerar a ata."));
  } finally {
    if (button.isConnected) {
      button.disabled = false;
    }
  }
}

// "Incluir transcrição" controla o acordeão #apoio-transcricao na impressão (Risco 2): sem
// `order` nem `::details-content`, o <details> precisa estar aberto e sem .print-exclude.
function handleToggleTranscript(checked) {
  state.includeTranscript = checked;
  const transcript = $("transcricao");
  if (transcript) {
    transcript.classList.toggle("is-hidden", !checked);
  }
  const details = $("apoio-transcricao");
  if (details) {
    details.classList.toggle("print-exclude", !checked);
    if (checked) {
      details.open = true;
    }
  }
}

// Reaplica o estado do checkbox logo antes de imprimir (botão "Imprimir / PDF" e Ctrl+P),
// inclusive se a pessoa fechou o acordeão à mão depois de marcar a opção.
function prepareTranscriptForPrint() {
  const details = $("apoio-transcricao");
  const transcript = $("transcricao");
  if (!details || !transcript) {
    return;
  }
  const include = Boolean(state.includeTranscript);
  transcript.classList.toggle("is-hidden", !include);
  details.classList.toggle("print-exclude", !include);
  if (include) {
    details.open = true;
  }
}

async function handleExport(action, { status, button }) {
  const detail = state.detail;
  if (!detail) {
    return;
  }
  status.textContent = "";
  if (action === "print") {
    try {
      prepareTranscriptForPrint();
      triggerPrintPdf();
    } catch (error) {
      status.textContent = errorMessage(error);
    }
    return;
  }
  button.disabled = true;
  try {
    const markdown = await callApi(() => api.exportMeetingMarkdown(detail.meeting.id, {
      includeTranscript: state.includeTranscript,
    }));
    const title = detail.meeting.title || "Ata de reunião";
    if (action === "copy") {
      await copyMinutesToClipboard(markdown);
      status.textContent = "Ata copiada. Cole no WhatsApp, e-mail ou documento.";
    } else if (action === "share") {
      await shareMinutes({ title, text: markdown });
      status.textContent = typeof navigator.share === "function"
        ? "Ata compartilhada."
        : "Compartilhamento nativo indisponível neste navegador; o texto da ata foi copiado.";
    } else if (action === "download") {
      try {
        triggerMarkdownDownload(markdown, `${title}.md`);
      } catch {
        // A mensagem técnica de export.js não chega à tela (RF-02: sem jargão de formato).
        throw new Error("Este navegador não permite baixar o arquivo de texto. Use “Copiar texto”.");
      }
      status.textContent = "Arquivo de texto baixado.";
    }
  } catch (error) {
    if (!isAbort(error)) {
      status.textContent = errorMessage(error, "Não foi possível exportar a ata.");
    }
  } finally {
    if (button.isConnected) {
      button.disabled = false;
    }
  }
}

// --- Gravação (RF-01/RF-02) ------------------------------------------------------------------

function readSpeakers(input) {
  const value = Number.parseInt(input.value, 10);
  return Number.isInteger(value) && value >= 1 && value <= 20 ? value : null;
}

function askConsent() {
  const opener = document.activeElement;
  dom.consentCheck.checked = false;
  dom.consentStart.disabled = true;
  dom.consentTitle.value = "";
  dom.consentSpeakers.value = "";
  syncAsrControls({ resetConsent: true });
  return new Promise((resolve) => {
    const finish = (value) => {
      dom.consentForm.removeEventListener("submit", onSubmit);
      dom.consentCancel.removeEventListener("click", onCancel);
      dom.consentDialog.removeEventListener("cancel", onEscape);
      views.closeDialog(dom.consentDialog);
      if (!value && opener && opener.isConnected) {
        focusElement(opener);
      }
      resolve(value);
    };
    const onSubmit = (event) => {
      event.preventDefault();
      if (!dom.consentCheck.checked) {
        focusElement(dom.consentCheck);
        return;
      }
      finish({
        consentConfirmedAt: new Date().toISOString(),
        title: dom.consentTitle.value.trim(),
        expectedSpeakers: readSpeakers(dom.consentSpeakers),
        asrProvider: readAsrProvider(dom.consentAsr),
      });
    };
    const onCancel = () => finish(null);
    const onEscape = (event) => {
      event.preventDefault();
      finish(null);
    };
    dom.consentForm.addEventListener("submit", onSubmit);
    dom.consentCancel.addEventListener("click", onCancel);
    dom.consentDialog.addEventListener("cancel", onEscape);
    views.openDialog(dom.consentDialog, { focus: dom.consentCheck });
  });
}

function explainUnsupported(reason) {
  if (reason === "insecure_context") {
    dom.secureAlert.hidden = false;
    showAlert("A gravação direta precisa de HTTPS. Importe o áudio gravado no celular.");
  } else {
    showAlert("Este navegador não grava áudio. Importe o arquivo gravado no celular.");
  }
  highlightImport();
}

async function startRecordingFlow() {
  if (state.pendingUpload || state.uploading) {
    showAlert("Envie, salve ou descarte a gravação anterior antes de começar outra.");
    focusElement(dom.uploadRetry.hidden ? dom.btnRecord : dom.btnRetryUpload);
    return;
  }
  const support = recordingSupport();
  if (!support.supported) {
    explainUnsupported(support.reason);
    return;
  }
  clearAlert();
  const consent = await askConsent();
  if (!consent) {
    announce("Gravação cancelada. O microfone não foi ativado.");
    return;
  }
  state.recordingMeta = consent;
  try {
    await recorder.start({ consentConfirmedAt: consent.consentConfirmedAt });
    announceRecording("Gravação iniciada.");
    focusElement(dom.btnPause);
  } catch (error) {
    state.recordingMeta = null;
    dom.recIndicator.className = "recording-indicator is-error";
    dom.recStateText.textContent = "Microfone indisponível";
    showAlert(errorMessage(error, "Não foi possível iniciar a gravação."));
    if (error.code === "permission_denied" || error.code === "no_microphone") {
      highlightImport();
    } else {
      focusElement(dom.btnRecord);
    }
  }
}

async function stopRecording({ reason = "user" } = {}) {
  if (recorder.state !== "recording" && recorder.state !== "paused") {
    return;
  }
  const meta = state.recordingMeta || {};
  const result = await recorder.stop();
  state.recordingMeta = null;
  if (!result.blob || result.blob.size === 0) {
    showAlert("Nenhum áudio foi captado. Verifique o microfone e tente de novo.");
    updateRecorderUi();
    return;
  }
  state.pendingUpload = {
    blob: result.blob,
    filename: recordingFilename(result.extension),
    title: meta.title || "",
    expectedSpeakers: meta.expectedSpeakers ?? null,
    asrProvider: meta.asrProvider ?? null,
    durationSec: result.durationSec,
  };
  announceRecording(reason === "user"
    ? "Gravação encerrada. Enviando para o PC."
    : "Gravação interrompida pelo sistema. O áudio captado foi preservado.");
  await submitPendingUpload();
}

async function submitPendingUpload() {
  const pending = state.pendingUpload;
  if (!pending || state.uploading) {
    return;
  }
  state.uploading = true;
  dom.uploadRetry.hidden = true;
  updateRecorderUi();
  const form = buildMeetingFormData({
    blob: pending.blob,
    filename: pending.filename,
    sourceType: "recording",
    consentConfirmed: true,
    title: pending.title,
    expectedSpeakers: pending.expectedSpeakers,
    asrProvider: pending.asrProvider ?? null,
  });
  try {
    const meeting = await callApi(() => api.createMeeting(form));
    state.pendingUpload = null;
    state.uploading = false;
    updateRecorderUi();
    announce("Gravação enviada. A ata está sendo gerada no PC.");
    navigate(`#/reuniao/${encodeURIComponent(meeting.id)}`);
  } catch (error) {
    state.uploading = false;
    const permanent = error.status === 400 || error.status === 413 || error.status === 415;
    dom.uploadRetryMessage.textContent = permanent
      ? `O PC recusou a gravação: ${errorMessage(error)} Salve o áudio no aparelho para não perdê-lo.`
      : `Não foi possível enviar a gravação (${errorMessage(error)}). O áudio continua guardado neste aparelho até você enviar ou descartar.`;
    dom.btnRetryUpload.hidden = permanent;
    dom.uploadRetry.hidden = false;
    updateRecorderUi();
    focusElement(permanent ? dom.btnSaveRecording : dom.btnRetryUpload);
  }
}

function updateRecorderUi() {
  const recState = recorder.state;
  const indicator = dom.recIndicator;
  indicator.classList.remove("is-active", "is-paused", "is-uploading", "is-error");
  let text = "Pronto para gravar";
  if (recState === "requesting") {
    text = "Aguardando permissão do microfone…";
  } else if (recState === "recording") {
    indicator.classList.add("is-active");
    text = "";
  } else if (recState === "paused") {
    indicator.classList.add("is-paused");
    text = "Pausada";
  } else if (recState === "stopping") {
    text = "Finalizando gravação…";
  } else if (state.uploading) {
    indicator.classList.add("is-uploading");
    text = "Enviando gravação…";
  } else if (state.pendingUpload) {
    indicator.classList.add("is-error");
    text = "Gravação aguardando envio";
  }
  dom.recStateText.textContent = text;

  const capturing = recState === "recording" || recState === "paused";
  dom.btnRecord.hidden = capturing || recState === "stopping";
  dom.btnRecord.disabled = recState === "requesting" || state.uploading || Boolean(state.pendingUpload);
  dom.btnPause.hidden = !capturing;
  dom.btnPause.textContent = recState === "paused" ? "Retomar" : "Pausar";
  dom.btnStop.hidden = !capturing;
  dom.btnDiscard.hidden = !capturing;
  dom.wakeLockNote.hidden = !capturing || !dom.wakeLockNote.textContent;
  if (!state.pendingUpload) {
    dom.uploadRetry.hidden = true;
  }
  const busyButtons = [dom.btnRetryUpload, dom.btnSaveRecording, dom.btnDropRecording];
  for (const button of busyButtons) {
    button.disabled = state.uploading;
  }
  updateCaptureVisibility();
}

function renderTimer(elapsedMs) {
  dom.recTimer.textContent = formatElapsed(elapsedMs);
  dom.recTimer.setAttribute("datetime", elapsedToIsoDuration(elapsedMs));
}

function bindRecorder() {
  recorder.addEventListener("statechange", () => updateRecorderUi());
  recorder.addEventListener("tick", (event) => renderTimer(event.detail.elapsedMs));
  recorder.addEventListener("wakelock", (event) => {
    const { active, supported } = event.detail;
    if (active) {
      dom.wakeLockNote.textContent = "A tela ficará acesa durante a gravação.";
    } else if (!supported) {
      dom.wakeLockNote.textContent = "Este navegador pode apagar a tela. Mantenha o app aberto e a tela ativa.";
    } else {
      dom.wakeLockNote.textContent = "A tela pode apagar. Toque nela se escurecer para não interromper a gravação.";
    }
    updateRecorderUi();
  });
  recorder.addEventListener("interrupted", () => {
    showAlert("A gravação foi interrompida pelo aparelho. O áudio captado até aqui foi preservado.");
    stopRecording({ reason: "interrupted" });
  });

  dom.btnRecord.addEventListener("click", () => startRecordingFlow());
  dom.btnPause.addEventListener("click", () => {
    if (recorder.state === "recording") {
      recorder.pause();
      announceRecording("Gravação pausada.");
    } else if (recorder.state === "paused") {
      recorder.resume();
      announceRecording("Gravação retomada.");
    }
    focusElement(dom.btnPause);
  });
  dom.btnStop.addEventListener("click", () => stopRecording({ reason: "user" }));
  dom.btnDiscard.addEventListener("click", async () => {
    const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
      title: "Descartar a gravação?",
      message: "O áudio gravado até agora será apagado deste aparelho e não será enviado ao PC.",
      confirmLabel: "Descartar gravação",
    });
    if (confirmed) {
      recorder.discard();
      state.recordingMeta = null;
      announceRecording("Gravação descartada.");
      focusElement(dom.btnRecord);
    }
  });
  dom.btnRetryUpload.addEventListener("click", () => submitPendingUpload());
  dom.btnSaveRecording.addEventListener("click", () => {
    const pending = state.pendingUpload;
    if (pending) {
      saveBlobLocally(pending.blob, pending.filename);
      announce("Áudio salvo no aparelho. Você pode importá-lo depois.");
    }
  });
  dom.btnDropRecording.addEventListener("click", async () => {
    const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
      title: "Descartar a gravação?",
      message: "A gravação que não foi enviada será apagada deste aparelho. Não é possível desfazer.",
      confirmLabel: "Descartar gravação",
    });
    if (confirmed) {
      state.pendingUpload = null;
      dom.uploadRetry.hidden = true;
      clearAlert();
      updateRecorderUi();
      renderTimer(0);
      announceRecording("Gravação descartada.");
      focusElement(dom.btnRecord);
    }
  });

  protectUnsavedWork(() => recorder.hasUnsavedAudio || Boolean(state.pendingUpload) || state.uploading);
}

// --- Importação (RF-03) ----------------------------------------------------------------------

function bindImport() {
  bindAsrSelect(dom.importAsr, dom.importAsrHint);
  bindAsrSelect(dom.consentAsr, dom.consentAsrHint);
  dom.importForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const file = dom.importFile.files && dom.importFile.files[0];
    dom.importFile.removeAttribute("aria-invalid");
    if (!file) {
      dom.importFile.setAttribute("aria-invalid", "true");
      dom.importStatus.textContent = "Escolha um arquivo de áudio.";
      focusElement(dom.importFile);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      dom.importFile.setAttribute("aria-invalid", "true");
      dom.importStatus.textContent = "Formato não suportado. Use .m4a, .mp3, .wav, .webm ou .ogg.";
      focusElement(dom.importFile);
      return;
    }
    const form = buildMeetingFormData({
      blob: file,
      filename: file.name,
      sourceType: "upload",
      consentConfirmed: false,
      title: dom.importTitle.value,
      expectedSpeakers: readSpeakers(dom.importSpeakers),
      asrProvider: readAsrProvider(dom.importAsr),
    });
    dom.importButton.disabled = true;
    dom.importStatus.textContent = "Enviando arquivo…";
    try {
      const meeting = await callApi(() => api.createMeeting(form));
      dom.importForm.reset();
      syncAsrControls({ resetImport: true });
      dom.importStatus.textContent = "";
      dom.importCard.classList.remove("is-highlighted");
      announce("Arquivo enviado. A ata está sendo gerada no PC.");
      navigate(`#/reuniao/${encodeURIComponent(meeting.id)}`);
    } catch (error) {
      dom.importStatus.textContent = errorMessage(error, "Não foi possível enviar o arquivo.");
    } finally {
      dom.importButton.disabled = false;
    }
  });
}

// --- Histórico, privacidade e navegação ------------------------------------------------------

function bindHistory() {
  dom.historySearch.addEventListener("submit", (event) => {
    event.preventDefault();
    state.history.q = dom.historyQuery.value.trim();
    loadHistory({ reset: true });
  });
  dom.historyMore.addEventListener("click", () => loadHistory({ reset: false }));
}

function purgeAllState() {
  leaveMeeting();
  state.history = { items: [], total: 0, offset: 0, q: "", seq: state.history.seq + 1 };
  views.clear(dom.historyList);
  dom.historyStatus.textContent = "";
}

function bindPrivacy() {
  dom.btnLogout.addEventListener("click", async () => {
    dom.btnLogout.disabled = true;
    try {
      await api.logout();
      state.paired = false;
      purgeAllState();
      refreshAuthUi();
      announce("Aparelho desconectado do PC.");
      // O botão some após o logout: o foco vai para o título da aba, não para o <body>.
      focusElement($("privacy-heading"));
    } catch (error) {
      showAlert(errorMessage(error, "Não foi possível desconectar."));
    } finally {
      dom.btnLogout.disabled = false;
    }
  });
}

function bindShell() {
  const skip = document.querySelector(".skip-link");
  if (skip) {
    skip.addEventListener("click", (event) => {
      event.preventDefault();
      focusElement(dom.main);
    });
  }
  for (const link of document.querySelectorAll('a[href="#importar"]')) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      if (state.route.name !== "gravar") {
        navigate("#/gravar");
      }
      highlightImport();
    });
  }
  dom.consentCheck.addEventListener("change", () => {
    dom.consentStart.disabled = !dom.consentCheck.checked;
  });
  window.addEventListener("hashchange", applyRoute);
  // Ctrl+P / menu do navegador também respeitam "Incluir transcrição" (Risco 2).
  window.addEventListener("beforeprint", prepareTranscriptForPrint);
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState !== "visible") {
      return;
    }
    refreshHealth();
    const detail = state.detail;
    if (detail && !state.poll && views.ACTIVE_STATUSES.has(detail.meeting.status) && isCurrentMeeting(detail.meeting.id)) {
      startPolling(detail.meeting.id);
    }
  });
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) {
    return;
  }
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
    // Sem service worker o app continua funcionando online.
  });
}

async function init() {
  if (!window.isSecureContext) {
    dom.secureAlert.hidden = false;
    dom.importCard.classList.add("is-highlighted");
  }
  bindShell();
  bindRecorder();
  bindImport();
  bindHistory();
  bindPrivacy();
  updateRecorderUi();
  renderTimer(0);
  syncAsrControls({ resetImport: true, resetConsent: true });
  applyRoute();
  registerServiceWorker();
  await refreshHealth();
  await ensurePaired();
}

init();
