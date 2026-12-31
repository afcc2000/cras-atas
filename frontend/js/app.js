// Orquestração da PWA cras.atas: rotas, gravação com consentimento, importação,
// polling de status, edição, exportação, histórico e exclusão definitiva.

import * as api from "./api.js";
import { createAiSettings } from "./ai-settings.js";
import {
  AI_SETTINGS_TEXT,
  CONNECT_AI_LABEL,
  NO_AI_BEFORE_ACTION_NOTICE,
  REGENERATE_BUTTON_LABEL,
  REGENERATE_DESCRIPTION_NO_AI,
  REGENERATE_DESCRIPTION_WITH_AI,
  REPROCESS_NO_AI_CONFIRM_LABEL,
  REPROCESS_NO_AI_TITLE,
  aiFailureText,
  aiHttpErrorText,
  aiMinutesProvider,
  aiModelUnavailableText,
  aiSendNotice,
  completeReplacePrompt,
  keptMinutesText,
  minutesSkippedText,
  regeneratedText,
  regeneratedWithEditorText,
  reprocessNoAiMessage,
} from "./ai-text.js";
import { createMeetingPlayer } from "./player.js";
import { initPreferences, setReduceTransparency } from "./preferences.js";
import { initViewport } from "./viewport.js";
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
// Observador de conclusão (RF-07, #31): lista a cada 10 s, só com reunião ativa conhecida.
const FINISH_WATCH_INTERVAL_MS = 10000;
const FINISH_WATCH_PAGE_SIZE = 100;
// Mesmo formato validado no sw.js: o id do toque no aviso só vira rota se for UUID minúsculo.
const MEETING_ID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const HISTORY_PAGE_SIZE = 20;
const ALLOWED_EXTENSIONS = [".m4a", ".mp3", ".wav", ".webm", ".ogg"];
// Igual ao <title> do index.html; as outras telas terminam em "· Cras Atas" (RF-05).
const HOME_TITLE = "Cras Atas — transforme a gravação da reunião em ata";
const ROUTE_TITLES = {
  gravar: "Gravar",
  historico: "Histórico",
  privacidade: "Privacidade",
  // A rota segue `configuracoes`; na tela a aba se chama "Ajustes" (plan.md, decisão 13).
  configuracoes: AI_SETTINGS_TEXT.tabName,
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
  btnImportAudio: $("btn-import-audio"),
  btnExample: $("btn-example"),
  exampleDialog: $("example-dialog"),
  btnExampleClose: $("btn-example-close"),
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
  importAiNotice: $("import-ai-notice"),
  historyHeading: $("history-heading"),
  historySearch: $("history-search"),
  historyQuery: $("history-q"),
  historyClear: $("history-clear"),
  historyEmpty: $("history-empty"),
  historyEmptyClear: $("history-empty-clear"),
  historyStatus: $("history-status"),
  historyList: $("history-list"),
  historyMore: $("history-more"),
  meetingView: $("view-reuniao"),
  privacyHeading: $("privacy-heading"),
  privacyRuntime: $("privacy-runtime"),
  privacyIntro: $("privacy-intro"),
  footerText: $("site-footer-text"),
  btnLogout: $("btn-logout"),
  consentDialog: $("consent-dialog"),
  consentAiNotice: $("consent-ai-notice"),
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
  pairToggle: $("pair-toggle"),
  pairSubmit: $("pair-submit"),
  pairCancel: $("pair-cancel"),
  offlineBanner: $("offline-banner"),
  btnRetryConnection: $("btn-retry-connection"),
  btnOpenConnection: $("btn-open-connection"),
  serverOfflineHint: $("server-offline-hint"),
  connectionDialog: $("connection-dialog"),
  connectionForm: $("connection-form"),
  connectionOrigin: $("connection-origin"),
  connectionCurrent: $("connection-current"),
  connectionUrl: $("connection-url"),
  connectionStatus: $("connection-status"),
  connectionCancel: $("connection-cancel"),
  connectionSave: $("connection-save"),
  connectionReset: $("connection-reset"),
  audioMeterWrap: $("audio-meter-wrap"),
  audioMeter: $("audio-meter"),
  audioMeterFill: $("audio-meter-fill"),
  reduceTransparency: $("reduce-transparency"),
  audioMeterUnavailable: $("audio-meter-unavailable"),
  audioSilence: $("audio-silence-alert"),
  captureSecondary: $("capture-secondary"),
  btnChooseFile: $("btn-choose-file"),
  importFileName: $("import-file-name"),
  filePickerActions: $("file-picker-actions"),
  btnChangeFile: $("btn-change-file"),
  btnRemoveFile: $("btn-remove-file"),
  btnPrivacyConnection: $("btn-privacy-connection"),
  qrPairing: $("qr-pairing"),
  qrBaseUrl: $("qr-base-url"),
  btnShowQr: $("btn-show-qr"),
  qrStatus: $("qr-status"),
  qrPanel: $("qr-panel"),
  qrSvgHost: $("qr-svg-host"),
  qrCountdown: $("qr-countdown"),
  btnHideQr: $("btn-hide-qr"),
  settingsHeading: $("settings-heading"),
};

// Texto visível de cada grupo de ações sem o PC (#43, CA-43.1): a captação fala de gravar e
// enviar; os demais grupos usam a frase genérica.
const OFFLINE_CAPTURE_HINT = "Conecte ao PC local para gravar ou enviar";
const OFFLINE_ACTION_HINT = "Conecte ao PC local para usar esta ação.";
const CAPTURE_HINT_IDS = new Set(["capture-offline-hint", "consent-offline-hint"]);
const CONNECTION_TEST_TIMEOUT_MS = 8000;
// Erro de mídia com o PC respondendo (CA-46.4): a ata e a transcrição seguem utilizáveis.
const AUDIO_ERROR_MESSAGE =
  "Não foi possível abrir o áudio desta reunião. A transcrição e a ata continuam disponíveis.";
// Queda de conexão ao gerar a ata de novo (F2, §4.9): a tela consulta a reunião a cada 5 s, por
// até 200 s, antes de mostrar o erro. O servidor pode levar até 180 s com a IA.
const REGENERATE_RECOVERY_INTERVAL_MS = 5000;
const REGENERATE_RECOVERY_LIMIT_MS = 200000;
// F2 (§4.9): o `T1` aparece antes do toque que envia. O consentimento de gravação espera o
// `/health` por até 3 s antes de liberar o confirmar; sem resposta, libera e o envio relê o motor.
const CONSENT_HEALTH_WAIT_MS = 3000;
// Limite da leitura de `GET /ai` dentro do `refreshHealth()`: menor que a espera acima.
const AI_STATE_WAIT_MS = 2000;
const TAP_AGAIN_TEXT = "Confira o aviso de envio e toque de novo.";
const TAP_AGAIN_SOURCE = "ai-send-notice";
// Textos de fábrica da Privacidade e do rodapé (ata escrita no PC), lidos do index.html.
const PRIVACY_INTRO_LOCAL = dom.privacyIntro.textContent;
const FOOTER_TEXT_LOCAL = dom.footerText.textContent;

const state = {
  route: { name: "gravar", id: null },
  firstRoute: true,
  health: null,
  // Motor de IA ativo em teste (§4.12). Muda junto com `health`, em `refreshHealth()`.
  aiExperimental: false,
  paired: false,
  detail: null,
  editing: false,
  includeTranscript: false,
  poll: null,
  // Ids só em memória (RF-07): reuniões ativas conhecidas e já avisadas nesta aba.
  watch: { active: new Set(), notified: new Set(), timer: null, controller: null },
  // Reunião aberta com a aba em segundo plano: o /seen vai no próximo visibilitychange.
  seenPending: null,
  history: { items: [], total: 0, offset: 0, q: "", seq: 0 },
  recordingMeta: null,
  // Consentimento aberto esperando o `/health` (F2, §4.9): o confirmar fica travado.
  consentHealthWait: null,
  pendingUpload: null,
  uploading: false,
  pairing: null,
  // "checking" até o primeiro /health; "offline" só após falha de rede (RF-M07, #43).
  backendStatus: "checking",
  // O arquivo veio de "Importar áudio" na captação: depois da escolha, o foco vai ao card.
  importFromCapture: false,
  qr: null,
  connectionOpener: null,
  connectionController: null,
};

const recorder = new MeetingRecorder();

// Player da ata (RF-10, plan.md §4.8): um só por página, reanexado ao slot a cada render. A
// sessão do áudio vai no cookie; `crossOrigin()` só é verdadeiro com a API em outra origem,
// onde o `Cross-Origin-Resource-Policy: same-origin` da rota bloquearia um pedido sem CORS.
const player = createMeetingPlayer({
  audioUrl: (meetingId) => api.meetingAudioUrl(meetingId),
  crossOrigin: () => api.isCrossOrigin(),
  onMediaError: (meetingId, source) => handlePlayerMediaError(meetingId, source),
  onPlaybackChange: handlePlaybackChange,
});
// Reunião carregada no player e contador de paradas: um erro de mídia que chega depois de
// sair, excluir, reprocessar ou desconectar não aparece em outra tela.
const playerState = { meetingId: null, epoch: 0, playing: false, speakerKey: null };

// Aba Ajustes, seção "Ata com IA" (RF-02 a RF-05, RF-11): estado só em memória, ações pelo
// mesmo `callApi` (pareamento e selo de conexão) e o mesmo bloqueio sem o PC (#43).
const aiSettings = createAiSettings({
  dom: {
    intro: $("ai-settings-intro"),
    error: $("ai-settings-error"),
    status: $("ai-settings-status"),
    panel: $("ai-settings-panel"),
    consentDialog: $("ai-consent-dialog"),
    consentForm: $("ai-consent-form"),
    consentHeading: $("ai-consent-heading"),
    consentItems: $("ai-consent-items"),
    consentTraining: $("ai-consent-training"),
    consentTrainingText: $("ai-consent-training-text"),
    consentError: $("ai-consent-error"),
    consentCancel: $("ai-consent-cancel"),
    consentConfirm: $("ai-consent-confirm"),
  },
  callApi: (operation) => callApi(operation),
  isOffline: () => isOffline(),
  isNetworkError: (error) => isNetworkError(error),
  applyConnectivityLock: () => applyConnectivityLock(),
});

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

// Com um diálogo modal aberto, a página atrás dele fica inerte: o aviso espera ele fechar.
function showMeetingAlert(message) {
  const dialog = document.querySelector("dialog[open]");
  if (dialog) {
    dialog.addEventListener("close", () => showMeetingAlert(message), { once: true });
    return;
  }
  showAlert(message);
}

const quotedTitle = (title) => `“${title || "Reunião sem título"}”`;

// Resultado negativo de um pedido cuja reunião pode já ter saído da tela: o aviso diz o nome
// dela e nunca repete o texto do servidor, que fala em "esta reunião" (#133).
function meetingFailureText(action, title, error) {
  const name = quotedTitle(title);
  const regenerate = action === "regenerate";
  if (error.code === "minutes_edited") {
    return `A ata da reunião ${name} não foi trocada: ela foi editada em outro aparelho ou em outra aba. Se quiser trocar mesmo assim, peça de novo na tela dessa reunião.`;
  }
  if (error.code === "already_processing") {
    return regenerate
      ? `A ata da reunião ${name} não foi gerada: a reunião ainda está em processamento.`
      : `A reunião ${name} já está em processamento.`;
  }
  if (error.code === "ai_busy") {
    return `A ata da reunião ${name} não foi gerada: a IA já está em uso. Tente de novo em instantes.`;
  }
  if (error.code === "minutes_changed") {
    return `A reunião ${name} mudou enquanto a ata era gerada. Nada foi substituído.`;
  }
  if (isNetworkError(error)) {
    const unknown = regenerate
      ? `se a ata da reunião ${name} foi gerada`
      : `se a reunião ${name} foi reprocessada`;
    return `A conexão caiu. Não deu para saber ${unknown}. Abra essa reunião para conferir.`;
  }
  let complement = "Abra essa reunião e tente de novo.";
  if (error.status === 401 || error.status === 429) {
    complement = errorMessage(error);
  } else if (error.status === 404) {
    complement = "Essa reunião não está mais no PC.";
  }
  const failed = regenerate
    ? `A ata da reunião ${name} não foi gerada.`
    : `A reunião ${name} não foi reprocessada.`;
  return `${failed} ${complement}`;
}

function meetingKeptText(title, code, { modelUnavailable = null, hasAppModel = false } = {}) {
  const ending = `A ata da reunião ${quotedTitle(title)} ficou como está.`;
  if (!code) {
    return ending;
  }
  if (code === "unavailable" && modelUnavailable) {
    return `${aiModelUnavailableText(modelUnavailable)} ${ending}`;
  }
  if (code === "unavailable" && hasAppModel) {
    return `${aiFailureText(aiProvider(), code)} ${AI_SETTINGS_TEXT.modelUnavailableTryAnother} ${ending}`;
  }
  return `${aiFailureText(aiProvider(), code)} ${ending}`;
}

function errorMessage(error, fallback = "Algo deu errado. Tente novamente.") {
  if (!error) {
    return fallback;
  }
  if (error.status === 401) {
    return "Este aparelho precisa ser conectado ao PC para continuar.";
  }
  if (error.status === 429) {
    return "Muitas tentativas. Aguarde um minuto e tente de novo.";
  }
  return error.message || fallback;
}

function isNetworkError(error) {
  return Boolean(error && error.code === "network_error");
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

function setPairTokenRevealed(revealed) {
  dom.pairToken.type = revealed ? "text" : "password";
  dom.pairToggle.setAttribute("aria-pressed", revealed ? "true" : "false");
  dom.pairToggle.textContent = revealed ? "Esconder código" : "Mostrar código";
}

function requestPairing() {
  if (state.pairing) {
    return state.pairing;
  }
  const opener = document.activeElement;
  state.pairing = new Promise((resolve) => {
    dom.pairToken.value = "";
    dom.pairError.textContent = "";
    dom.pairSubmit.disabled = false;
    setPairTokenRevealed(false);
    let busy = false;

    const finish = (paired) => {
      dom.pairForm.removeEventListener("submit", onSubmit);
      dom.pairCancel.removeEventListener("click", onCancel);
      dom.pairDialog.removeEventListener("cancel", onEscape);
      dom.pairToggle.removeEventListener("click", onToggle);
      dom.pairToken.value = "";
      setPairTokenRevealed(false);
      views.closeDialog(dom.pairDialog);
      state.pairing = null;
      if (opener && opener.isConnected) {
        focusElement(opener);
      }
      resolve(paired);
    };
    const onToggle = () => setPairTokenRevealed(dom.pairToken.type === "password");
    const onSubmit = async (event) => {
      event.preventDefault();
      if (busy) {
        return;
      }
      const token = dom.pairToken.value.trim();
      if (!token) {
        dom.pairError.textContent = "Digite o código que aparece no PC, na janela em que você iniciou o Cras Atas.";
        focusElement(dom.pairToken);
        return;
      }
      busy = true;
      dom.pairSubmit.disabled = true;
      dom.pairError.textContent = "";
      try {
        await api.pairToken(token);
        state.paired = true;
        announce("Aparelho conectado ao PC.");
        refreshAuthUi();
        refreshAiAfterPairing();
        finish(true);
      } catch (error) {
        dom.pairError.textContent = error.status === 401
          ? "Código incorreto. Confira o código que aparece no PC, na janela em que você iniciou o Cras Atas."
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
    dom.pairToggle.addEventListener("click", onToggle);
    views.openDialog(dom.pairDialog, { focus: dom.pairToken });
  });
  return state.pairing;
}

// Toda resposta HTTP (mesmo de erro) prova que o PC respondeu; só falha de rede conta como
// offline. Assim o banner e o bloqueio de ações seguem o estado real (RF-M07, #43).
function noteBackendResult(error = null) {
  if (isNetworkError(error)) {
    setBackendStatus("offline");
  } else if (!error || (typeof error.status === "number" && error.status > 0)) {
    setBackendStatus("online");
  }
}

async function callApi(operation) {
  try {
    const result = await operation();
    noteBackendResult();
    return result;
  } catch (error) {
    if (!isAbort(error)) {
      noteBackendResult(error);
    }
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
  dom.qrPairing.hidden = !authRequired;
  if (!authRequired) {
    hideQr();
  }
  views.renderPrivacyRuntime(dom.privacyRuntime, state.health, { paired: state.paired });
}

// --- Saúde do servidor e conexão (RF-M02/RF-M07) ---------------------------------------------

async function refreshHealth() {
  const previousConnected = state.health ? state.health.minutes_provider !== "local_extractive" : null;
  let failure = null;
  try {
    const health = await api.getHealth();
    const experimental = await readAiExperimental(health.minutes_provider);
    state.health = health;
    state.aiExperimental = experimental;
    setBackendStatus("online");
    views.renderHealth(dom.health, state.health);
  } catch (error) {
    failure = error;
    state.health = null;
    state.aiExperimental = false;
    if (isNetworkError(error)) {
      setBackendStatus("offline");
    } else if (!isAbort(error)) {
      setBackendStatus("online");
    }
    views.renderHealth(dom.health, null, error);
  }
  const nextConnected = state.health ? state.health.minutes_provider !== "local_extractive" : null;
  refreshAuthUi();
  syncAsrControls();
  if (nextConnected !== previousConnected && state.detail && !state.editing && !dom.meetingView.hidden) {
    syncMeetingAiActions(nextConnected);
  }
  syncAiNotices();
  return failure;
}

// Atualiza os botões dependentes de IA quando `/health` muda. Com ata, altera só `#regenerate-heading`
// sem fechar acordeões nem perder foco, player ou diálogo aberto; sem ata, re-renderiza a tela
// para manter `renderDelivery` como fonte única do estado de `#entrega`.
function syncMeetingAiActions(connected) {
  if (!state.detail) {
    return;
  }
  if (!state.detail.minutes) {
    // Sem IA, troca o botão "Gerar ata" por "Conectar uma IA"; com IA já ligada, preserva o nó
    // focado para o `holdForNotice` manter `aria-describedby` e foco no botão.
    const existingGenerate = dom.meetingView.querySelector("#entrega button[data-requires-server]");
    const existingConnect = dom.meetingView.querySelector('#entrega a[href="#/configuracoes"]');
    if ((connected === false && existingGenerate) || (connected === true && existingConnect)) {
      renderCurrentMeeting();
    }
    return;
  }
  const heading = dom.meetingView.querySelector("#regenerate-heading");
  const section = heading && heading.closest("section");
  const row = section && section.querySelector(".btn-row");
  if (!section || !row) {
    return;
  }
  const description = heading.nextElementSibling;
  if (description) {
    description.textContent = connected === false
      ? REGENERATE_DESCRIPTION_NO_AI
      : REGENERATE_DESCRIPTION_WITH_AI;
  }
  if (connected === false) {
    if (row.querySelector('a[href="#/configuracoes"]')) {
      return;
    }
    const link = views.el("a", {
      className: "button-link",
      attrs: { href: "#/configuracoes" },
      text: CONNECT_AI_LABEL,
    });
    row.replaceChildren(link);
  } else {
    if (row.querySelector("button[data-requires-server]")) {
      return;
    }
    const button = views.el("button", {
      text: REGENERATE_BUTTON_LABEL,
      attrs: { type: "button" },
      dataset: { requiresServer: "" },
      on: { click: (event) => meetingHandlers.onRegenerate(event.currentTarget) },
    });
    row.replaceChildren(button);
  }
}

// --- Avisos da ata com IA (F2, §4.9) -----------------------------------------------------------

// O `/health` diz qual motor está ativo, não se ele está em teste: isso vem de `GET /ai`, lido só
// com a IA ligada. Na dúvida (consulta falhou, demorou ou não trouxe o provedor), vale como em
// teste. O erro fica aqui: não muda o selo de conexão nem abre o pareamento.
async function readAiExperimental(providerId) {
  if (!aiMinutesProvider(providerId)) {
    return false;
  }
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), AI_STATE_WAIT_MS);
  try {
    const { providers } = await api.getAiSettings({ signal: controller.signal });
    const item = providers.find(({ id }) => id === providerId);
    return !item || item.availability === "experimental";
  } catch {
    return true;
  } finally {
    window.clearTimeout(timer);
  }
}

// Empresa e nome do motor da ata, de `/health`. Só Claude e ChatGPT contam como IA ligada.
function aiProvider() {
  const ai = aiMinutesProvider(state.health && state.health.minutes_provider);
  return ai && { ...ai, experimental: state.aiExperimental };
}

// Antes de parear, `GET /ai` é recusado e o motor vale como em teste: pareou, lê de novo.
function refreshAiAfterPairing() {
  if (aiProvider()) {
    refreshHealth();
  }
}

function minutesProviderId() {
  return state.health ? state.health.minutes_provider : null;
}

// Antes de montar o diálogo de gerar de novo ou reprocessar: sem `/health`, lê agora. Falhou,
// não envia e mostra o erro que a tela já usa.
async function ensureHealth() {
  if (state.health) {
    return true;
  }
  const failure = await refreshHealth();
  if (state.health) {
    return true;
  }
  showAlert(errorMessage(failure, "Não foi possível falar com o PC. Tente de novo."));
  return false;
}

// Sem ata não há diálogo (§4.9): com a IA ligada, o `T1` ao lado do botão precisa estar na tela
// antes do toque que envia. Sem `/health` no toque, a linha ainda estava oculta: não envia,
// mostra a linha, pede outro toque (também ao leitor de tela, pelo alerta) e deixa o foco no
// botão. Devolve `true` quando segurou o envio. IA desligada: segue com 1 toque.
function holdForNotice(button, healthAtTap) {
  if (healthAtTap || !aiProvider()) {
    if (dom.alert.dataset.source === TAP_AGAIN_SOURCE) {
      clearAlert();
    }
    return false;
  }
  syncAiNotices();
  showAlert(TAP_AGAIN_TEXT, TAP_AGAIN_SOURCE);
  if (button.isConnected) {
    focusElement(button);
  }
  return true;
}

function setNoticeLine(line, text) {
  if (!line) {
    return;
  }
  if (line.textContent !== text) {
    line.textContent = text;
  }
  line.hidden = !text;
}

// A tela pode ser desenhada antes de `/health` (reunião aberta pelo link): as linhas `T1` e o
// botão `T6` nascem ocultos e esta função os acerta depois de cada desenho da reunião e de cada
// `refreshHealth()`. Com a IA desligada, tudo fica oculto, vazio e sem `aria-describedby`.
function syncAiNotices() {
  const ai = aiProvider();
  const sendNotice = ai ? aiSendNotice(ai) : "";
  const noAi = !ai && state.health && state.health.minutes_provider === "local_extractive";
  const formNotice = ai ? sendNotice : (noAi ? NO_AI_BEFORE_ACTION_NOTICE : "");
  // Na reunião, a linha só vale sem ata: com ata, o `T1` entra no diálogo de confirmação.
  const hasMinutes = Boolean(state.detail && state.detail.minutes);
  for (const line of dom.meetingView.querySelectorAll("[data-ai-send-notice]")) {
    setNoticeLine(line, hasMinutes ? "" : sendNotice);
    const group = line.previousElementSibling;
    const buttons = group ? group.querySelectorAll("button[data-requires-server]") : [];
    for (const button of buttons) {
      toggleDescribedBy(button, line.id, !line.hidden);
    }
  }
  setNoticeLine(dom.importAiNotice, formNotice);
  toggleDescribedBy(dom.importButton, "import-ai-notice", !dom.importAiNotice.hidden);
  setNoticeLine(dom.consentAiNotice, formNotice);
  toggleDescribedBy(dom.consentDialog, "consent-ai-notice", !dom.consentAiNotice.hidden);
  const intro = views.privacyIntroText(state.health) || PRIVACY_INTRO_LOCAL;
  if (dom.privacyIntro.textContent !== intro) {
    dom.privacyIntro.textContent = intro;
  }
  const footer = views.footerText(state.health) || FOOTER_TEXT_LOCAL;
  if (dom.footerText.textContent !== footer) {
    dom.footerText.textContent = footer;
  }
}

// Onde a ata vai ser escrita, para o aviso de envio: sem IA, só sai a transcrição.
function minutesPlaceText() {
  return state.health && state.health.minutes_provider !== "local_extractive"
    ? "A ata está sendo gerada."
    : "A transcrição está sendo gerada.";
}

function isOffline() {
  return state.backendStatus === "offline";
}

function setBackendStatus(status) {
  const previous = state.backendStatus;
  state.backendStatus = status;
  dom.offlineBanner.hidden = status !== "offline";
  applyConnectivityLock();
  if (status === "offline") {
    // O selo do topo acompanha o banner, mesmo quando a queda vem de outra chamada.
    views.renderHealth(dom.health, null, { code: "network_error" });
    // Handlers que reabilitam o próprio botão no `finally` rodam depois desta chamada:
    // reaplica o bloqueio ao fim da fila de microtarefas.
    window.setTimeout(applyConnectivityLock, 0);
    // Sem o PC o observador de conclusão para; volta com a conexão (RF-07).
    stopFinishWatcher();
  }
  if (previous === "offline" && status === "online") {
    views.renderHealth(dom.health, state.health);
    if (!dom.alert.hidden && dom.alert.dataset.source === "poll") {
      clearAlert();
    }
    announce("Conexão com o PC restabelecida.");
    startFinishWatcher();
  }
}

function addDescribedBy(node, id) {
  const ids = (node.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
  if (!ids.includes(id)) {
    ids.push(id);
    node.setAttribute("aria-describedby", ids.join(" "));
  }
}

function removeDescribedBy(node, id) {
  const ids = (node.getAttribute("aria-describedby") || "").split(/\s+/).filter((item) => item && item !== id);
  if (ids.length > 0) {
    node.setAttribute("aria-describedby", ids.join(" "));
  } else {
    node.removeAttribute("aria-describedby");
  }
}

function toggleDescribedBy(node, id, on) {
  if (on) {
    addDescribedBy(node, id);
  } else {
    removeDescribedBy(node, id);
  }
}

// Dica do próprio grupo (#43, CA-43.1): o ancestral mais próximo com um filho direto
// `.offline-action-hint` (captação, reenvio, Histórico, cartões da reunião…).
function groupOfflineHint(node) {
  for (let group = node.parentElement; group; group = group.parentElement) {
    const hint = group.querySelector(":scope > .offline-action-hint");
    if (hint && hint.id) {
      return hint;
    }
  }
  return dom.serverOfflineHint;
}

// Sem PC: bloqueia gravar/enviar e toda ação que escreve no servidor, com texto visível junto
// de cada grupo, ligado por aria-describedby. "Salvar no aparelho" (#btn-save-recording) nunca
// entra nesta lista.
function applyConnectivityLock() {
  const offline = isOffline();
  dom.serverOfflineHint.textContent = offline ? OFFLINE_ACTION_HINT : "";
  for (const hint of document.querySelectorAll(".offline-action-hint")) {
    const text = CAPTURE_HINT_IDS.has(hint.id) ? OFFLINE_CAPTURE_HINT : OFFLINE_ACTION_HINT;
    hint.textContent = offline ? text : "";
  }
  for (const button of document.querySelectorAll("[data-requires-server]")) {
    const hintId = groupOfflineHint(button).id;
    if (offline) {
      if (!button.disabled) {
        button.disabled = true;
        button.dataset.offlineLocked = "1";
      }
      addDescribedBy(button, hintId);
    } else {
      if (button.dataset.offlineLocked) {
        button.disabled = false;
        delete button.dataset.offlineLocked;
      }
      removeDescribedBy(button, hintId);
    }
  }
  syncCaptureLock();
  syncImportLock();
  syncSpeakersLock();
  aiSettings.syncConnectivity();
  // O player nasce e segue travado sem o PC, com a dica visível do slot (CA-43.1).
  player.setDisabled(offline, "audio-player-offline-hint");
}

// Captação, reenvio e o diálogo de aviso travam quando o PC cai, inclusive com o diálogo aberto.
function syncCaptureLock() {
  const offline = isOffline();
  dom.btnRecord.disabled = offline
    || recorder.state === "requesting"
    || state.uploading
    || Boolean(state.pendingUpload);
  toggleDescribedBy(dom.btnRecord, "capture-offline-hint", offline);
  dom.btnRetryUpload.disabled = state.uploading || offline;
  toggleDescribedBy(dom.btnRetryUpload, "upload-offline-hint", offline);
  dom.consentStart.disabled = offline || !dom.consentCheck.checked;
  if (state.consentHealthWait) {
    dom.consentStart.disabled = true;
  }
  $("consent-check-hint").hidden = dom.consentCheck.checked;
  toggleDescribedBy(dom.consentStart, "consent-check-hint", !dom.consentCheck.checked);
  toggleDescribedBy(dom.consentStart, "consent-offline-hint", offline);
}

// "Enviar arquivo" só fica ativo com arquivo escolhido e PC conectado (CA-41.2, CA-43.1).
// Reavaliado ao escolher, trocar e remover o arquivo (updateFilePicker) e depois do envio.
function syncImportLock() {
  const offline = isOffline();
  const hasFile = Boolean(selectedImportFile());
  dom.importButton.disabled = offline || !hasFile || dom.importForm.dataset.busy === "1";
  toggleDescribedBy(dom.importButton, "import-file-name", !hasFile);
  toggleDescribedBy(dom.importButton, "import-offline-hint", offline);
}

// "Tentar de novo": refaz /health e recarrega a tela atual sem recarregar a página (#43).
async function retryConnection({ announceFailure = true } = {}) {
  dom.btnRetryConnection.disabled = true;
  views.setButtonLabel(dom.btnRetryConnection, "Conectando…", { icon: "seta" });
  try {
    await refreshHealth();
  } finally {
    dom.btnRetryConnection.disabled = false;
    views.setButtonLabel(dom.btnRetryConnection, "Tentar de novo", { icon: "seta" });
  }
  if (isOffline()) {
    if (announceFailure) {
      announce("Ainda sem conexão com o PC local.");
    }
    return false;
  }
  await ensurePaired();
  reloadCurrentView();
  return true;
}

function reloadCurrentView() {
  const route = state.route;
  if (route.name === "historico") {
    loadHistory({ reset: true });
  } else if (route.name === "reuniao" && route.id) {
    const keepEditing = state.editing && state.detail && state.detail.meeting.id === route.id;
    if (!keepEditing) {
      stopPolling();
      loadMeeting(route.id, { keepUi: true });
    }
  } else if (route.name === "privacidade") {
    refreshAuthUi();
  } else if (route.name === "configuracoes") {
    aiSettings.load();
  }
}

function describeCurrentBase() {
  const base = api.getApiBase();
  return base || "este computador (padrão)";
}

function openConnectionDialog() {
  const opener = document.activeElement;
  dom.connectionOrigin.textContent = window.location.origin;
  dom.connectionCurrent.textContent = describeCurrentBase();
  dom.connectionUrl.value = api.getApiBase();
  dom.connectionUrl.removeAttribute("aria-invalid");
  dom.connectionStatus.textContent = "";
  dom.connectionSave.disabled = false;
  state.connectionOpener = opener;
  views.openDialog(dom.connectionDialog, { focus: dom.connectionUrl });
}

function closeConnectionDialog({ restoreFocus = true } = {}) {
  if (state.connectionController) {
    state.connectionController.abort();
    state.connectionController = null;
  }
  views.closeDialog(dom.connectionDialog);
  const opener = state.connectionOpener;
  state.connectionOpener = null;
  if (restoreFocus && opener && opener.isConnected) {
    focusElement(opener);
  }
}

// Formato mínimo de GET /api/v1/health do cras.atas (HealthResponse).
function isCrasHealthPayload(payload) {
  return Boolean(payload)
    && typeof payload === "object"
    && (payload.status === "ok" || payload.status === "degraded")
    && typeof payload.auth_required === "boolean"
    && typeof payload.version === "string";
}

async function saveConnection(event) {
  event.preventDefault();
  if (state.connectionController) {
    return;
  }
  const raw = dom.connectionUrl.value.trim();
  dom.connectionUrl.removeAttribute("aria-invalid");
  if (!raw) {
    dom.connectionStatus.textContent = "Informe o endereço do PC ou use “Voltar ao padrão”.";
    dom.connectionUrl.setAttribute("aria-invalid", "true");
    focusElement(dom.connectionUrl);
    return;
  }
  let base;
  try {
    base = api.normalizeApiBase(raw);
  } catch (error) {
    dom.connectionStatus.textContent = errorMessage(error, "Endereço inválido.");
    dom.connectionUrl.setAttribute("aria-invalid", "true");
    focusElement(dom.connectionUrl);
    return;
  }
  const controller = new AbortController();
  state.connectionController = controller;
  const timer = window.setTimeout(() => controller.abort(), CONNECTION_TEST_TIMEOUT_MS);
  dom.connectionSave.disabled = true;
  dom.connectionStatus.textContent = "Testando conexão…";
  try {
    const payload = await api.checkHealthAt(base, { signal: controller.signal });
    if (!isCrasHealthPayload(payload)) {
      // Outro serviço respondendo 200 em JSON não pode ser salvo como o PC.
      throw new api.ApiError("O endereço respondeu, mas não parece ser o cras.atas.", {
        code: "not_cras_health",
      });
    }
    api.setApiBase(base);
    // A fonte do áudio aponta para o endereço antigo: o próximo "Tocar" usa o novo.
    stopPlayer();
    closeConnectionDialog();
    announce("Endereço do PC salvo.");
    await retryConnection();
  } catch (error) {
    if (state.connectionController !== controller) {
      return;
    }
    dom.connectionStatus.textContent = isAbort(error) || isNetworkError(error)
      ? "Não foi possível conectar a esse endereço. Confira se o servidor está rodando e se o celular está na mesma rede do PC."
      : errorMessage(error, "O endereço respondeu, mas não parece ser o cras.atas.");
    dom.connectionUrl.setAttribute("aria-invalid", "true");
    focusElement(dom.connectionUrl);
  } finally {
    window.clearTimeout(timer);
    if (state.connectionController === controller) {
      state.connectionController = null;
    }
    dom.connectionSave.disabled = false;
  }
}

function bindConnection() {
  dom.health.addEventListener("click", openConnectionDialog);
  dom.btnOpenConnection.addEventListener("click", openConnectionDialog);
  $("btn-settings-connection").addEventListener("click", openConnectionDialog);
  dom.btnPrivacyConnection.addEventListener("click", openConnectionDialog);
  dom.btnRetryConnection.addEventListener("click", () => retryConnection());
  dom.connectionForm.addEventListener("submit", saveConnection);
  dom.connectionCancel.addEventListener("click", () => closeConnectionDialog());
  dom.connectionDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeConnectionDialog();
  });
  dom.connectionReset.addEventListener("click", async () => {
    api.resetApiBase();
    stopPlayer();
    closeConnectionDialog();
    announce("Usando este computador (padrão).");
    await retryConnection();
  });
  window.addEventListener("online", () => retryConnection({ announceFailure: false }));
  // `offline` do navegador só diz que a rede caiu, não que o PC parou: em 127.0.0.1 o servidor
  // segue respondendo sem internet. Confirma com /health, que só bloqueia em falha de rede (RF-M04).
  window.addEventListener("offline", () => refreshHealth());
}

// --- QR code de pareamento (RF-M03) ----------------------------------------------------------

function isLoopbackHost(hostname) {
  return hostname === "localhost" || hostname === "[::1]" || hostname === "::1" || /^127\./.test(hostname);
}

function hideQr({ message = "" } = {}) {
  if (state.qr) {
    window.clearInterval(state.qr.timer);
    state.qr = null;
  }
  views.clear(dom.qrSvgHost);
  dom.qrPanel.hidden = true;
  dom.qrStatus.textContent = message;
}

function renderQrCountdown() {
  const qr = state.qr;
  if (!qr) {
    return;
  }
  const remaining = Math.max(0, Math.ceil((qr.expiresAt - Date.now()) / 1000));
  const minutes = Math.floor(remaining / 60);
  const seconds = String(remaining % 60).padStart(2, "0");
  dom.qrCountdown.textContent = `${minutes}:${seconds}`;
  if (remaining === 0) {
    hideQr({ message: "QR code expirado. Gere outro." });
    focusElement(dom.btnShowQr);
  }
}

async function showPairingQr() {
  const raw = dom.qrBaseUrl.value.trim();
  dom.qrBaseUrl.removeAttribute("aria-invalid");
  if (!raw && isLoopbackHost(window.location.hostname)) {
    dom.qrStatus.textContent = "No PC, 127.0.0.1 só funciona no próprio PC. Informe o endereço que o celular usa para abrir o app.";
    dom.qrBaseUrl.setAttribute("aria-invalid", "true");
    focusElement(dom.qrBaseUrl);
    return;
  }
  hideQr();
  dom.btnShowQr.disabled = true;
  dom.qrStatus.textContent = "Gerando QR code…";
  try {
    // Chamada direta (sem callApi): um 401 aqui significa "fora do PC", não "parear de novo".
    const result = await api.requestPairTicket({ baseUrl: raw });
    noteBackendResult();
    views.renderQrSvg(dom.qrSvgHost, {
      size: result.qr_size,
      path: result.qr_svg_path,
      label: "QR code para conectar o celular",
    });
    const expiresInSec = Math.max(1, Number(result.expires_in_sec) || 300);
    state.qr = { expiresAt: Date.now() + expiresInSec * 1000, timer: null };
    state.qr.timer = window.setInterval(renderQrCountdown, 1000);
    renderQrCountdown();
    dom.qrPanel.hidden = false;
    dom.qrStatus.textContent = "Aponte a câmera do celular para o QR code.";
  } catch (error) {
    noteBackendResult(error);
    if (error.status === 400) {
      dom.qrStatus.textContent = errorMessage(error);
      dom.qrBaseUrl.setAttribute("aria-invalid", "true");
      focusElement(dom.qrBaseUrl);
    } else if (error.status === 401) {
      dom.qrStatus.textContent = "Só é possível gerar o QR code no próprio PC (ou em um aparelho já conectado).";
    } else if (isNetworkError(error)) {
      dom.qrStatus.textContent = "Sem conexão com o PC local.";
    } else {
      dom.qrStatus.textContent = errorMessage(error, "Não foi possível gerar o QR code.");
    }
  } finally {
    dom.btnShowQr.disabled = false;
  }
}

function bindQr() {
  if (!isLoopbackHost(window.location.hostname)) {
    dom.qrBaseUrl.value = window.location.origin;
  }
  dom.btnShowQr.addEventListener("click", showPairingQr);
  dom.btnHideQr.addEventListener("click", () => {
    hideQr({ message: "QR code ocultado." });
    focusElement(dom.btnShowQr);
  });
}

// `#pair=<ticket>` vindo do QR: o ticket sai da URL antes de qualquer outra coisa (histórico,
// favoritos e capturas de tela não guardam o segredo) e só depois é trocado pelo cookie.
function takePairTicketFromUrl() {
  const hash = window.location.hash;
  if (!hash.startsWith("#pair=")) {
    return null;
  }
  let ticket = hash.slice("#pair=".length);
  try {
    ticket = decodeURIComponent(ticket);
  } catch {
    ticket = "";
  }
  window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#/gravar`);
  return ticket.trim() || null;
}

async function redeemPairTicket(ticket) {
  let paired = false;
  try {
    await api.pairTicket(ticket);
    noteBackendResult();
    state.paired = true;
    paired = true;
    announce("Aparelho conectado ao PC.");
    refreshAiAfterPairing();
  } catch (error) {
    noteBackendResult(error);
    if (error.status === 401) {
      showAlert("Link de conexão expirado ou já usado. Gere um novo QR code no PC.", "pair-ticket");
    } else if (isNetworkError(error)) {
      showAlert(
        "Sem conexão com o PC local. Confira o servidor e a rede e leia o QR code de novo.",
        "pair-ticket",
      );
    } else {
      showAlert(errorMessage(error, "Não foi possível conectar este aparelho."), "pair-ticket");
    }
  }
  refreshAuthUi();
  return paired;
}

// Resgata o ticket do QR. Se ele falhar (expirado, já usado, sem rede), o aparelho ainda pode
// ter um cookie válido: confere a sessão sem abrir o pedido de pareamento e só mantém o aviso
// do ticket quando a sessão também não vale.
async function pairWithTicket(ticket) {
  if (await redeemPairTicket(ticket)) {
    await ensurePaired();
    return;
  }
  const confirmed = await ensurePaired({ quiet: true });
  if (confirmed && !dom.alert.hidden && dom.alert.dataset.source === "pair-ticket") {
    clearAlert();
    announce("Este aparelho já está conectado ao PC.");
  }
}

// QR lido com o app já aberto nesta aba: o hash muda sem recarregar a página.
async function handlePairHashChange() {
  const ticket = takePairTicketFromUrl();
  applyRoute();
  if (ticket) {
    await pairWithTicket(ticket);
  }
}

// --- Motor de transcrição (RF-01/RF-04) ------------------------------------------------------

// Mantém o seletor no padrão do servidor até a pessoa escolher outro motor (`reset` volta
// ao padrão) e atualiza a dica com o estado real dos motores informado por /health.
// Os rótulos das <option> acompanham o estado real dos modos (ex.: "já pronto no PC").
// `details`: as opções avançadas começam fechadas no reset, mas se o modo pré-selecionado pelo
// servidor ainda exigir download, o <details> abre para a escolha não ficar escondida.
// Essa abertura automática acontece uma vez por ciclo do formulário (carga ou reset), no
// primeiro /health com sucesso; depois, só rótulos e dica mudam (pendência do PR #80, RF-11).
function syncAsrSelect(select, hint, { reset = false, details = null } = {}) {
  if (!select) {
    return;
  }
  if (reset) {
    delete select.dataset.userChoice;
    if (details) {
      details.open = false;
      if (details === dom.consentAdvanced) $("consent-details").open = false;
      delete details.dataset.autoOpenDone;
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
  if (state.health && details && !details.dataset.autoOpenDone) {
    details.dataset.autoOpenDone = "true";
    if (details && !select.dataset.userChoice && views.requiresAsrDownload(select.value, state.health)) {
      details.open = true;
      if (details === dom.consentAdvanced) $("consent-details").open = true;
    }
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

// `quiet`: só confere a sessão (cookie), sem abrir o pedido de pareamento nem trocar o aviso
// que já está na tela (usado após um ticket de QR recusado).
async function ensurePaired({ quiet = false } = {}) {
  if (!state.health || !state.health.auth_required) {
    return false;
  }
  // `true` só quando o servidor confirmou a sessão agora (#147): `state.paired` pode ser antigo.
  let confirmed = false;
  try {
    if (quiet) {
      await api.listMeetings({ limit: 1 });
      noteBackendResult();
    } else {
      await callApi(() => api.listMeetings({ limit: 1 }));
    }
    state.paired = true;
    confirmed = true;
  } catch (error) {
    if (quiet) {
      if (!isAbort(error)) {
        // Sessão recusada: a tela para de afirmar que o aparelho está pareado (RF-09).
        if (error.status === 401) {
          state.paired = false;
        }
        noteBackendResult(error);
      }
    } else if (error.status === 401) {
      showAlert("Este aparelho ainda não foi conectado. Use o código que aparece no PC, na janela em que você iniciou o Cras Atas.");
    }
  }
  refreshAuthUi();
  return confirmed;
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
  if (name === "historico" || name === "privacidade" || name === "configuracoes") {
    return { name, id: null };
  }
  return { name: "gravar", id: null, focusImport: name === "importar" };
}

function updateCaptureVisibility() {
  const busy = recorder.state !== "idle" || Boolean(state.pendingUpload) || state.uploading;
  const onCapture = state.route.name === "gravar";
  dom.capture.hidden = !(onCapture || busy);
  // "Importar áudio" some na gravação (#34, CA-39.4) e fora de Gravar: com envio pendente a
  // captação aparece em qualquer rota, e escolher um arquivo ali trocaria de tela, perdendo a
  // ata em edição sem aviso (Nit 2 do review do PR #92).
  const capturing = ["recording", "paused", "stopping"].includes(recorder.state);
  dom.btnImportAudio.hidden = capturing || !onCapture;
  // "Ver exemplo de ata" (#29) segue a mesma regra e não depende do PC (fica livre offline).
  dom.btnExample.hidden = dom.btnImportAudio.hidden;
}

function leaveMeeting() {
  stopPlayer();
  stopPolling();
  state.detail = null;
  state.editing = false;
  document.documentElement.removeAttribute("data-editing");
  state.seenPending = null;
  views.clear(dom.meetingView);
  // Fora da tela da reunião, quem acompanha uma reunião ativa é o observador (RF-07).
  startFinishWatcher();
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
  // Troca de aba entra em 240 ms (DC-16.1); a primeira rota não anima.
  if (!state.firstRoute && previous.name !== route.name) {
    playViewEnter(dom.views.find((view) => !view.hidden));
  }
  const activeTab = route.name === "reuniao" ? "historico" : route.name;
  for (const tab of dom.tabs) {
    if (tab.dataset.tab === activeTab) {
      tab.setAttribute("aria-current", "page");
    } else {
      tab.removeAttribute("aria-current");
    }
  }
  // QR de pareamento só vive na tela de Privacidade: sai ao trocar de rota (#51, RF-M03).
  if (route.name !== "privacidade") {
    hideQr();
  }
  // Sair de Ajustes fecha o aviso de ligar sem gravar nada (CA-ATA-04).
  if (previous.name === "configuracoes" && route.name !== "configuracoes") {
    aiSettings.leave();
  }
  document.title = route.name === "gravar"
    ? HOME_TITLE
    : `${ROUTE_TITLES[route.name]} · Cras Atas`;
  updateCaptureVisibility();

  const moveFocus = !state.firstRoute;
  state.firstRoute = false;
  // F2 (§4.9): a IA pode ter sido ligada em Ajustes ou em outro aparelho. Na primeira rota, o
  // `init` já lê `/health`.
  if (moveFocus && (route.name === "gravar" || (route.name === "reuniao" && !sameMeeting))) {
    refreshHealth();
  }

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
  } else if (route.name === "configuracoes") {
    aiSettings.load();
    if (moveFocus) {
      focusElement(dom.settingsHeading);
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

// Entrada da aba (DC-16): a classe só anima `opacity` e `transform` e sai ao terminar.
function playViewEnter(view) {
  if (!view) {
    return;
  }
  const done = (event) => {
    if (event.target === view) {
      view.classList.remove("view-enter");
      view.removeEventListener("animationend", done);
    }
  };
  view.classList.remove("view-enter");
  void view.offsetWidth;
  view.addEventListener("animationend", done);
  view.classList.add("view-enter");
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
    history.total = 0;
    history.offset = 0;
    views.clear(dom.historyList);
    dom.historyList.hidden = true;
    dom.historyEmpty.hidden = true;
    dom.historyMore.hidden = true;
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
    applyConnectivityLock();
    updateHistoryStatus();
    syncWatchedMeetings(page.items);
    startFinishWatcher();
  } catch (error) {
    if (seq !== history.seq) {
      return;
    }
    dom.historyStatus.textContent = errorMessage(error, "Não foi possível carregar o histórico.");
  } finally {
    if (seq === history.seq) {
      dom.historyMore.disabled = false;
    }
  }
}

function updateHistoryStatus() {
  const { items, total, q, offset } = state.history;
  dom.historyEmpty.hidden = total !== 0 || !q;
  dom.historyList.hidden = items.length === 0;
  dom.historyMore.hidden = offset >= total;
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
  // `etaState`: último estado do ETA anunciado (RF-06); o número muda sem novo anúncio.
  const poll = { id: meetingId, controller, timer: null, etaState: null };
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
        // O fim desta reunião é tratado aqui; o observador não a acompanha mais (RF-07).
        state.watch.active.delete(meetingId);
        stopPolling();
        await loadMeeting(meetingId, { announceResult: true });
        return;
      }
      views.updateProcessingCard($("processamento"), status);
      announceEtaChange(poll, status);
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

// Leitor de tela (RF-06, D3.2): anuncia só quando `eta.state` muda, não cada número.
function announceEtaChange(poll, status) {
  const etaState = status.eta && typeof status.eta === "object" ? status.eta.state : null;
  if (etaState === poll.etaState) {
    return;
  }
  poll.etaState = etaState;
  const text = views.etaText(status.eta);
  if (text) {
    announce(text);
  }
}

// --- Aviso de conclusão e "não vista" (RF-07, #31) -------------------------------------------

function isTerminal(status) {
  return status === "completed" || status === "failed";
}

function trackActiveMeeting(meeting) {
  if (!meeting || !meeting.id || !views.ACTIVE_STATUSES.has(meeting.status)) {
    return;
  }
  state.watch.active.add(meeting.id);
  // Reprocesso: a reunião volta a ser ativa e merece um novo aviso quando terminar.
  state.watch.notified.delete(meeting.id);
}

// Ativas conhecidas fora da tela da própria reunião: essa já tem o polling de 2 s.
function watchedIds() {
  const openId = state.poll ? state.poll.id : null;
  return [...state.watch.active].filter((id) => id !== openId);
}

function stopFinishWatcher() {
  const watch = state.watch;
  window.clearTimeout(watch.timer);
  watch.timer = null;
  if (watch.controller) {
    watch.controller.abort();
    watch.controller = null;
  }
}

function startFinishWatcher({ immediate = false } = {}) {
  const watch = state.watch;
  if (watch.controller || isOffline() || watchedIds().length === 0) {
    return;
  }
  if (immediate) {
    window.clearTimeout(watch.timer);
    watch.timer = null;
    checkFinishedMeetings();
    return;
  }
  if (!watch.timer) {
    watch.timer = window.setTimeout(checkFinishedMeetings, FINISH_WATCH_INTERVAL_MS);
  }
}

// Fecha o ciclo das reuniões da página: ativas entram na lista; ativas conhecidas que
// chegaram ao fim disparam o aviso (a aberta fica com o polling da própria tela).
function syncWatchedMeetings(items) {
  const openId = state.poll ? state.poll.id : null;
  for (const item of items) {
    if (views.ACTIVE_STATUSES.has(item.status)) {
      trackActiveMeeting(item);
    } else if (isTerminal(item.status) && state.watch.active.has(item.id) && item.id !== openId) {
      handleMeetingFinished(item);
    }
  }
}

async function checkFinishedMeetings() {
  const watch = state.watch;
  watch.timer = null;
  if (watch.controller || isOffline() || watchedIds().length === 0) {
    return;
  }
  const controller = new AbortController();
  watch.controller = controller;
  let page;
  try {
    // Fora de callApi: sem sessão o observador para em silêncio, sem abrir o pareamento.
    page = await api.listMeetings({ limit: FINISH_WATCH_PAGE_SIZE, signal: controller.signal });
  } catch (error) {
    if (watch.controller !== controller) {
      return;
    }
    watch.controller = null;
    if (isNetworkError(error)) {
      setBackendStatus("offline");
      return;
    }
    if (error.status === 401) {
      // Sem sessão: esquece as reuniões acompanhadas; o Histórico recomeça após parear.
      watch.active.clear();
      return;
    }
    startFinishWatcher();
    return;
  }
  if (watch.controller !== controller) {
    return;
  }
  watch.controller = null;
  const items = Array.isArray(page && page.items) ? page.items : [];
  const listed = new Set(items.map((item) => item.id));
  for (const id of watchedIds()) {
    // Excluída em outro aparelho (ou fora da página): deixa de ser acompanhada.
    if (!listed.has(id)) {
      watch.active.delete(id);
    }
  }
  syncWatchedMeetings(items);
  startFinishWatcher();
}

// Fim de uma reunião acompanhada: anúncio, Histórico e aviso do sistema, uma vez por id.
function handleMeetingFinished(meeting, { announced = false } = {}) {
  const watch = state.watch;
  watch.active.delete(meeting.id);
  if (watch.notified.has(meeting.id)) {
    return;
  }
  watch.notified.add(meeting.id);
  if (!announced) {
    announce(`${views.finishNotificationText(meeting)}. Veja no Histórico.`);
  }
  replaceHistoryItem(meeting);
  notifyMeetingFinished(meeting);
}

function replaceHistoryItem(meeting) {
  const items = state.history.items;
  const index = items.findIndex((item) => item.id === meeting.id);
  if (index < 0) {
    return;
  }
  items[index] = meeting;
  for (const node of Array.from(dom.historyList.children)) {
    if (node.dataset.meetingId !== meeting.id) {
      continue;
    }
    const hadFocus = node.contains(document.activeElement);
    // Atualizações de status preservam created_at e o cabeçalho do mês.
    const fresh = views.renderHistoryItem(meeting, { onDelete: handleDelete });
    node.replaceWith(fresh);
    if (hadFocus) {
      focusElement(fresh.querySelector(".history-link"));
    }
  }
  applyConnectivityLock();
}

function notificationsSupported() {
  return "Notification" in window && window.isSecureContext && "serviceWorker" in navigator;
}

// O botão "Avisar quando terminar" só existe enquanto a decisão está em aberto (CA-31.3).
function canAskNotification() {
  return notificationsSupported() && Notification.permission === "default";
}

// Único ponto que pede a permissão: o clique no botão do card de processamento.
async function handleRequestNotification(button) {
  let permission = "default";
  try {
    const result = await Notification.requestPermission();
    permission = typeof result === "string" ? result : Notification.permission;
  } catch {
    permission = "denied";
  }
  if (permission === "default") {
    // Pedido fechado sem resposta: o botão continua para uma nova tentativa.
    return;
  }
  const row = button.closest("[data-notify]");
  if (row) {
    row.hidden = true;
  }
  announce(permission === "granted"
    ? "Combinado: você recebe um aviso quando a reunião terminar."
    : "Sem permissão para avisos. O resultado aparece no Histórico.");
  focusMeetingTitle();
}

async function notifyMeetingFinished(meeting) {
  if (!notificationsSupported() || Notification.permission !== "granted") {
    return;
  }
  try {
    const registration = await navigator.serviceWorker.getRegistration();
    if (!registration) {
      return;
    }
    await registration.showNotification(views.finishNotificationText(meeting), {
      tag: "reuniao-" + meeting.id,
      data: { id: meeting.id },
    });
  } catch {
    // Sem aviso do sistema: o anúncio na tela e o destaque no Histórico continuam.
  }
}

// Reunião terminal aberta: desliga o "nova" só com a tela visível (CA-31.5).
function markSeenWhenVisible(meeting) {
  if (!meeting || meeting.result_unseen !== true || !isTerminal(meeting.status)) {
    return;
  }
  if (document.visibilityState === "visible") {
    sendSeen(meeting.id);
  } else {
    state.seenPending = meeting.id;
  }
}

async function sendSeen(meetingId) {
  if (state.seenPending === meetingId) {
    state.seenPending = null;
  }
  try {
    await api.markMeetingSeen(meetingId);
  } catch {
    // 404 (rota ausente ou reunião excluída), rede ou sessão: ignorado em silêncio; o
    // destaque só continua no Histórico até a próxima abertura.
    return;
  }
  if (state.detail && state.detail.meeting.id === meetingId) {
    state.detail.meeting.result_unseen = false;
  }
  const item = state.history.items.find((entry) => entry.id === meetingId);
  if (item) {
    replaceHistoryItem({ ...item, result_unseen: false });
  }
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
  // Botão "Avisar quando terminar" (CA-31.3): a checagem roda a cada render do card.
  canRequestNotification: canAskNotification,
  onRequestNotification: handleRequestNotification,
};

function renderCurrentMeeting() {
  const detail = state.detail;
  if (!detail) {
    return;
  }
  views.setHasAppModel(aiSettings.hasModelChoice(
    (!detail.minutes && detail.minutes_requested_provider) || minutesProviderId(),
  ));
  views.renderMeetingMain(dom.meetingView, detail, meetingHandlers, {
    editing: state.editing,
    includeTranscript: state.includeTranscript,
    health: state.health,
  });
  // glass.css usa a marca para nunca ter três superfícies de vidro ao mesmo tempo.
  document.documentElement.toggleAttribute("data-editing", state.editing);
  mountPlayer(detail);
  syncSpeakerPlayback();
  // Botões com data-requires-server travam sem o PC (#43); os locais seguem livres.
  applyConnectivityLock();
  syncAiNotices();
  document.title = `${detail.meeting.title || "Reunião"} · Cras Atas`;
}

// --- Player da ata (RF-10, CA-46.1 a CA-46.4) -------------------------------------------------

function stopPlayer() {
  playerState.epoch += 1;
  playerState.playing = false;
  playerState.speakerKey = null;
  player.stop();
  syncSpeakerPlayback();
}

// Depois de cada render: o mesmo elemento volta ao topo de `#apoio-transcricao`. Renomear não
// interrompe o áudio (o `<audio>` nunca entra no DOM); sem slot (reunião em processamento),
// o áudio para.
function mountPlayer(detail) {
  const slot = $("audio-player-slot");
  if (!slot) {
    stopPlayer();
    return;
  }
  playerState.meetingId = detail.meeting.id;
  player.load(detail.meeting.id, detail.meeting.duration_sec);
  slot.prepend(player.element);
}

// O player fica no topo da transcrição: a fala aparece entre a base dele e o fim da janela,
// descontada a navegação fixa e visível (V8): a barra do topo no desktop, a cápsula no celular.
function speechSpace() {
  const playerBase = player.element.getBoundingClientRect().bottom;
  let top = Math.max(0, playerBase);
  let bottom = window.innerHeight;
  const nav = document.querySelector(".tab-bar");
  const css = nav && getComputedStyle(nav);
  if (css && css.position === "fixed" && css.visibility === "visible") {
    const bar = nav.getBoundingClientRect();
    if (bar.top <= 0) {
      top = Math.max(top, bar.bottom);
    } else {
      bottom = Math.min(bottom, bar.top);
    }
  }
  return { top, bottom };
}

// Fala ou tempo da transcrição com o foco e ao menos em parte à vista; senão, null.
function focusedVisibleSpeech() {
  const node = document.activeElement;
  if (!node || !node.matches(".segment, .time-link") || !node.closest("#apoio-transcricao")) {
    return null;
  }
  const box = node.getBoundingClientRect();
  const space = speechSpace();
  return box.bottom > space.top && box.top < space.bottom ? node : null;
}

// Rola até o começo da fala aparecer 8 px abaixo do player; 1 px de diferença não conta.
function uncoverSpeech(speech) {
  const covered = speechSpace().top - speech.getBoundingClientRect().top;
  if (covered >= 1) {
    window.scrollBy(0, -(covered + 8));
  }
}

// A caixa de erro aumenta o player e empurra a fala para baixo (CA-100.1). Rola só quando ela
// deixa de caber, sem animação e sem mexer no foco, para o role="alert" ser anunciado.
// Com o player ainda solto, subir a sobra move também o player: por isso mede de novo.
function keepSpeechVisible(speech) {
  if (!speech || document.activeElement !== speech) {
    return;
  }
  const box = speech.getBoundingClientRect();
  const space = speechSpace();
  if (box.top >= space.top && box.bottom <= space.bottom) {
    return;
  }
  speech.scrollIntoView({ block: "start" });
  uncoverSpeech(speech);
  const overflow = speech.getBoundingClientRect().bottom - space.bottom;
  if (overflow > 0) {
    window.scrollBy(0, overflow);
    uncoverSpeech(speech);
  }
}

function handlePlaybackChange(playing) {
  playerState.playing = Boolean(playing);
  if (!playerState.playing) {
    playerState.speakerKey = null;
  }
  syncSpeakerPlayback();
}

function syncSpeakerPlayback() {
  const activeKey = playerState.playing ? playerState.speakerKey : null;
  for (const button of dom.meetingView.querySelectorAll("button[data-speaker-play]")) {
    const playing = Boolean(activeKey && button.dataset.speakerPlay === activeKey);
    const label = button.dataset.speakerLabel || "falante";
    views.setButtonLabel(button, playing ? "Pausar" : "Ouvir", {
      icon: playing ? "pausar" : "tocar",
    });
    button.setAttribute("aria-label", `${playing ? "Pausar" : "Ouvir"} ${label}`);
    if (playing) {
      button.dataset.playing = "true";
    } else {
      delete button.dataset.playing;
    }
  }
}

function syncSpeakersLock() {
  const participants = $("apoio-participantes");
  const form = participants ? participants.querySelector("form") : null;
  const submit = form ? form.querySelector('button[type="submit"]') : null;
  if (!form || !submit) {
    return;
  }
  const offline = isOffline();
  const speakers = state.detail ? state.detail.speakers : [];
  const saved = new Map(speakers.map((speaker) => [
    speaker.speaker_key,
    (speaker.display_name || speaker.default_label || "").replace(/\s+/g, " ").trim(),
  ]));
  let changed = false;
  for (const input of form.querySelectorAll("input[data-speaker-key]")) {
    const current = input.value.replace(/\s+/g, " ").trim();
    if (current !== (saved.get(input.dataset.speakerKey) || "")) {
      changed = true;
      break;
    }
  }
  delete submit.dataset.offlineLocked;
  submit.disabled = offline || !changed || form.dataset.busy === "1";
  toggleDescribedBy(submit, "speakers-offline-hint", offline);
}

// O elemento de mídia não diz o motivo do erro: o status da reunião diz. 401 abre o
// pareamento; falha de rede fica com o banner offline; o resto mostra a mensagem e
// "Tentar de novo". Reunião, sessão e fonte são conferidas de novo depois de cada espera.
async function handlePlayerMediaError(meetingId, source) {
  const epoch = playerState.epoch;
  const stillShowing = () => epoch === playerState.epoch
    && playerState.meetingId === meetingId
    && isCurrentMeeting(meetingId)
    && Boolean(state.detail)
    && state.detail.meeting.id === meetingId
    && player.isCurrentSource(source);
  let failure = null;
  try {
    await api.getMeetingStatus(meetingId);
  } catch (error) {
    failure = error;
  }
  if (!isAbort(failure)) {
    noteBackendResult(failure);
  }
  if (!stillShowing() || isNetworkError(failure)) {
    return;
  }
  if (failure instanceof api.ApiError && failure.status === 401) {
    state.paired = false;
    const paired = await requestPairing();
    // Pareado de novo: o próximo "Tocar" pede o arquivo outra vez, sem mensagem de erro.
    if (paired || !stillShowing()) {
      return;
    }
  }
  const speech = focusedVisibleSpeech();
  player.showError(AUDIO_ERROR_MESSAGE);
  keepSpeechVisible(speech);
}

// Um só ouvinte para todos os tempos da tela (CA-46.2). Toca no mesmo gesto do clique e não
// redesenha a tela: a ata em edição fica como está. Evidência da ata abre a transcrição e leva
// o foco à fala.
function bindMeetingPlayer() {
  dom.meetingView.addEventListener("click", (event) => {
    const button = event.target instanceof Element ? event.target.closest("[data-play-from]") : null;
    if (!button || !dom.meetingView.contains(button)) {
      return;
    }
    if (button.dataset.speakerPlay && button.dataset.playing === "true") {
      player.toggle();
      return;
    }
    const seconds = Number(button.dataset.playFrom);
    if (!Number.isFinite(seconds)) {
      return;
    }
    playerState.speakerKey = button.dataset.speakerPlay || null;
    player.playFrom(seconds);
    const anchor = button.dataset.segmentAnchor ? $(button.dataset.segmentAnchor) : null;
    if (anchor && !anchor.contains(button)) {
      const transcript = $("apoio-transcricao");
      if (transcript) {
        transcript.open = true;
      }
      focusElement(anchor);
      keepSpeechVisible(anchor);
    } else if (anchor) {
      uncoverSpeech(anchor);
    }
  });
  dom.meetingView.addEventListener("input", (event) => {
    if (event.target instanceof Element && event.target.matches("input[data-speaker-key]")) {
      syncSpeakersLock();
    }
  });
}

function isCurrentMeeting(meetingId) {
  return state.route.name === "reuniao" && state.route.id === meetingId;
}

// Reconexão (#43; nit 2 do review do PR #87): o novo render da reunião mantém os acordeões
// como estavam e os nomes de participantes digitados e ainda não salvos.
function readMeetingUi() {
  const speakers = state.detail ? state.detail.speakers : [];
  const saved = new Map(speakers.map((speaker) => [
    speaker.speaker_key,
    speaker.display_name || speaker.default_label,
  ]));
  const details = new Map();
  for (const node of dom.meetingView.querySelectorAll("details[id]")) {
    details.set(node.id, node.open);
  }
  const names = new Map();
  for (const input of dom.meetingView.querySelectorAll("input[data-speaker-key]")) {
    if (input.value !== saved.get(input.dataset.speakerKey)) {
      names.set(input.dataset.speakerKey, input.value);
    }
  }
  return { details, names };
}

function restoreMeetingUi({ details, names }) {
  for (const node of dom.meetingView.querySelectorAll("details[id]")) {
    if (details.has(node.id)) {
      node.open = details.get(node.id);
    }
  }
  for (const input of dom.meetingView.querySelectorAll("input[data-speaker-key]")) {
    if (names.has(input.dataset.speakerKey)) {
      input.value = names.get(input.dataset.speakerKey);
    }
  }
  syncSpeakersLock();
}

async function loadMeeting(meetingId, { focus = false, announceResult = false, keepUi = false } = {}) {
  if (!state.detail || state.detail.meeting.id !== meetingId) {
    views.clear(dom.meetingView);
    dom.meetingView.append(views.el("p", { attrs: { role: "status" }, text: "Carregando reunião…" }));
  }
  try {
    const detail = await callApi(() => api.getMeeting(meetingId));
    if (!isCurrentMeeting(meetingId)) {
      return;
    }
    // Lido antes de trocar `state.detail`: compara os nomes na tela com os já salvos.
    const ui = keepUi ? readMeetingUi() : null;
    state.detail = detail;
    renderCurrentMeeting();
    if (ui) {
      restoreMeetingUi(ui);
    }
    const status = detail.meeting.status;
    if (views.ACTIVE_STATUSES.has(status)) {
      trackActiveMeeting(detail.meeting);
      startPolling(meetingId);
    }
    if (isTerminal(status) && !announceResult) {
      // Terminou antes do próximo tick e já está na tela: o observador não anuncia nem avisa
      // depois (review do PR #96). Reprocessar a recoloca em `active` via trackActiveMeeting.
      state.watch.active.delete(meetingId);
    }
    if (announceResult) {
      const doneText = detail.minutes ? "Ata pronta." : "Transcrição pronta.";
      announce(status === "completed" ? doneText : "O processamento falhou.");
      if (isTerminal(status)) {
        handleMeetingFinished(detail.meeting, { announced: true });
      }
    }
    markSeenWhenVisible(detail.meeting);
    if (focus || announceResult) {
      focusElement(dom.meetingView.querySelector("[data-meeting-title]"));
    }
  } catch (error) {
    if (!isCurrentMeeting(meetingId)) {
      return;
    }
    if (state.detail && state.detail.meeting.id === meetingId && isNetworkError(error)) {
      // Já há uma ata na tela: mantém o conteúdo e deixa o banner offline explicar.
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
  if (playerState.meetingId === meetingId) {
    stopPlayer();
  }
  if (state.poll && state.poll.id === meetingId) {
    stopPolling();
  }
  state.watch.active.delete(meetingId);
  state.watch.notified.delete(meetingId);
  if (state.seenPending === meetingId) {
    state.seenPending = null;
  }
  if (isCurrentMeeting(meetingId)) {
    document.documentElement.removeAttribute("data-editing");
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
  views.removeHistoryItem(dom.historyList, meetingId);
  if (history.items.length !== before && state.route.name === "historico") {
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
  form.dataset.busy = "1";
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
    delete form.dataset.busy;
    if (form.isConnected) {
      status.textContent = errorMessage(error, "Não foi possível salvar os nomes.");
      syncSpeakersLock();
    }
  }
}

// Decisão única antes de substituir a ata (DC-17, RF-11): toda tela que reprocessa ou gera a
// ata de novo pergunta aqui. Devolve o diálogo `{ title, message, confirmLabel, strong }` ou
// `null` (sem ata nem edição: segue com 1 toque). O forte vem antes do simples; só ele leva o
// regenerate a enviar `force: true`.
function replaceMinutesPrompt(action, detail) {
  const minutes = detail ? detail.minutes : null;
  const edited = Boolean(minutes && minutes.is_edited);
  // Editor aberto conta como edição: o texto ainda não salvo seria perdido.
  const editing = Boolean(detail) && state.editing;
  if (action.type === "reprocess") {
    const renamed = Boolean(detail) && (detail.speakers || []).some(
      (speaker) => speaker.display_name && speaker.display_name !== speaker.default_label,
    );
    const { modeLabel } = action;
    if (edited || renamed || editing) {
      return {
        title: "Descartar as edições e reprocessar?",
        message: `Reprocessar com ${modeLabel} refaz a transcrição a partir do áudio guardado no PC e cria uma nova ata. As edições manuais da ata e os nomes dados aos participantes serão descartados.`,
        confirmLabel: "Reprocessar e descartar edições",
        strong: true,
      };
    }
    if (minutes) {
      return {
        title: "Reprocessar e substituir a ata?",
        message: `Reprocessar com ${modeLabel} refaz tudo a partir do áudio guardado no PC: transcrição, participantes e ata. O resultado atual será substituído e não dá para recuperá-lo.`,
        confirmLabel: "Reprocessar e substituir",
        strong: false,
      };
    }
    return null;
  }
  if (action.editedElsewhere || edited || editing) {
    return {
      title: "Substituir a ata editada?",
      message: "Esta ata tem edições manuais. Gerar novamente descarta essas edições e cria uma nova ata a partir da transcrição.",
      confirmLabel: "Substituir edições",
      strong: true,
    };
  }
  if (minutes) {
    return {
      title: "Substituir a ata atual?",
      message: "Só a ata será refeita, a partir da transcrição. A transcrição e os nomes dos participantes não mudam. A ata atual será substituída e não dá para recuperá-la.",
      confirmLabel: "Substituir ata",
      strong: false,
    };
  }
  return null;
}

async function handleReprocess(meeting, button, { asrProvider = null } = {}) {
  const provider = views.isAsrProvider(asrProvider) ? asrProvider : null;
  // F2 (§4.9): o diálogo diz para onde vai o texto; sem `/health` ainda, lê antes de perguntar.
  // Durante a espera a pessoa pode ter ido para outra reunião: o toque fica como não feito.
  const healthAtTap = Boolean(state.health);
  if (!(await ensureHealth()) || !isCurrentMeeting(meeting.id)) {
    return;
  }
  // Lido depois da espera: a reunião pode ter sido recarregada ou editada nesse meio-tempo.
  const detail = state.detail && state.detail.meeting.id === meeting.id ? state.detail : null;
  const modeLabel = views.asrProviderLabel(provider || meeting.asr_provider, state.health);
  // Reprocessar substitui falantes, transcrição e ata: pergunta antes de qualquer efeito.
  // O botão só é desabilitado depois do diálogo, para o foco voltar a ele ao cancelar;
  // `opener` cobre o toque que não foca o botão (Safari no iPhone). Com a IA ligada, a mensagem
  // ganha o `T1`; título, botão e força são os da Onda 4.
  const basePrompt = completeReplacePrompt(replaceMinutesPrompt({ type: "reprocess", modeLabel }, detail), {
    type: "reprocess",
    provider: minutesProviderId(),
    minutes: detail ? detail.minutes : null,
    experimental: state.aiExperimental,
  });
  const noAi = Boolean(state.health && state.health.minutes_provider === "local_extractive");
  const prompt = basePrompt && noAi
    ? {
      ...basePrompt,
      title: REPROCESS_NO_AI_TITLE,
      message: reprocessNoAiMessage(modeLabel, {
        hasEdits: basePrompt.strong,
        hasMinutes: Boolean(detail && detail.minutes),
      }),
      confirmLabel: REPROCESS_NO_AI_CONFIRM_LABEL,
    }
    : basePrompt;
  if (prompt) {
    const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
      title: prompt.title,
      message: prompt.message,
      confirmLabel: prompt.confirmLabel,
      opener: button,
    });
    if (!confirmed) {
      return;
    }
  } else if (holdForNotice(button, healthAtTap)) {
    return;
  }
  button.disabled = true;
  // O áudio vai ser relido pelo processamento: o player solta o arquivo antes.
  stopPlayer();
  try {
    await callApi(() => api.reprocessMeeting(meeting.id, {
      expectedSpeakers: meeting.expected_speakers ?? null,
      asrProvider: provider,
    }));
    announce(provider
      ? `Processamento reiniciado com ${views.asrProviderLabel(provider, state.health)}.`
      : "Processamento reiniciado.");
    // A pessoa já foi para outra reunião: a tela e a edição abertas são dela, não desta resposta.
    if (!isCurrentMeeting(meeting.id)) {
      return;
    }
    // Aceito pelo servidor: a edição aberta foi descartada junto com a ata antiga.
    state.editing = false;
    state.detail = null;
    await loadMeeting(meeting.id, { focus: true });
  } catch (error) {
    if (!isCurrentMeeting(meeting.id)) {
      showMeetingAlert(meetingFailureText("reprocess", meeting.title, error));
    } else {
      showAlert(error.code === "already_processing"
        ? "Esta reunião já está em processamento."
        : errorMessage(error, "Não foi possível reprocessar."));
    }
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
    // DC-19: só aqui o confirmar fica vermelho, com a lixeira; o foco inicial segue em "Cancelar".
    tone: "danger",
    opener,
  });
  if (!confirmed) {
    return;
  }
  if (opener && opener.isConnected) {
    opener.disabled = true;
  }
  // Antes do DELETE: no Windows um arquivo aberto pela leitura do áudio não sai da pasta.
  stopPlayer();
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
  const engine = "active";
  // F2 (§4.9): o diálogo diz para onde vai o texto; sem `/health` ainda, lê antes de perguntar.
  const healthAtTap = Boolean(state.health);
  if (!(await ensureHealth()) || !state.detail || state.detail.meeting.id !== meetingId) {
    return;
  }
  // Lidos antes do diálogo: voltar no navegador com ele aberto esvazia `state.detail`.
  const { title } = state.detail.meeting;
  let before = state.detail.minutes;
  const completion = () => ({
    type: "regenerate",
    provider: minutesProviderId(),
    minutes: state.detail ? state.detail.minutes : null,
    experimental: state.aiExperimental,
  });
  // Com ata, pergunta antes; sem ata, segue com 1 toque. Só o diálogo forte (edição salva ou
  // aberta) envia `force: true`. O botão só é desabilitado fora do diálogo, para o foco voltar
  // a ele ao cancelar; `opener` cobre o toque que não foca o botão. Com a IA ligada, só a
  // mensagem muda (`completeReplacePrompt`).
  const prompt = completeReplacePrompt(replaceMinutesPrompt({ type: "regenerate" }, state.detail), completion());
  if (prompt) {
    const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
      title: prompt.title,
      message: prompt.message,
      confirmLabel: prompt.confirmLabel,
      opener: button,
    });
    if (!confirmed) {
      return;
    }
  } else if (holdForNotice(button, healthAtTap)) {
    return;
  }
  button.disabled = true;
  try {
    let result;
    try {
      result = await callApi(() => api.regenerateMinutes(meetingId, { force: Boolean(prompt && prompt.strong), engine }));
    } catch (error) {
      // Edição feita em outro aparelho: o servidor responde 409 e a PWA pede o diálogo forte.
      if (error.status !== 409 || error.code !== "minutes_edited") {
        throw error;
      }
      button.disabled = false;
      // Outra reunião ou outro diálogo na tela: nada de diálogo forte por cima; o pedido fica como
      // não feito, e o aviso diz de qual reunião era.
      if (!isCurrentMeeting(meetingId) || !state.detail || document.querySelector("dialog[open]")) {
        showMeetingAlert(meetingFailureText("regenerate", title, error));
        return;
      }
      const elsewhere = completeReplacePrompt(replaceMinutesPrompt({ type: "regenerate", editedElsewhere: true }, state.detail), completion());
      const confirmed = await views.confirmWithDialog(dom.confirmDialog, {
        title: elsewhere.title,
        message: elsewhere.message,
        confirmLabel: elsewhere.confirmLabel,
        opener: button,
      });
      if (!confirmed) {
        return;
      }
      button.disabled = true;
      // A ata da tela não tem a edição do outro aparelho: se a conexão cair no segundo envio, a
      // consulta compara com a ata do PC, relida aqui. Sem a releitura, fica a da tela.
      try {
        before = (await callApi(() => api.getMeeting(meetingId))).minutes;
      } catch {
        // A comparação usa a ata da tela, como antes.
      }
      if (!isCurrentMeeting(meetingId)) {
        showMeetingAlert(meetingFailureText("regenerate", title, error));
        return;
      }
      result = await callApi(() => api.regenerateMinutes(meetingId, { force: true, engine }));
    }
    if (result.outcome === "kept" && !isCurrentMeeting(meetingId)) {
      showMeetingAlert(meetingKeptText(title, result.ai_error, {
        modelUnavailable: result.model_unavailable || null,
        hasAppModel: aiSettings.hasModelChoice(minutesProviderId()),
      }));
      return;
    }
    if (!isCurrentMeeting(meetingId) || !state.detail) {
      return;
    }
    // F2 (§4.9): a IA falhou e a ata atual não mudou. Tratado antes de fechar o editor: aberto,
    // ele continua com o texto digitado.
    if (result.outcome === "kept") {
      state.detail.model_unavailable = result.model_unavailable || null;
      showAlert(keptMinutesText(aiProvider(), result.ai_error, {
        modelUnavailable: result.model_unavailable || null,
        hasAppModel: aiSettings.hasModelChoice(minutesProviderId()),
      }));
      return;
    }
    // D14: sem ata e com falha da IA, a reunião fica só com a transcrição e o motivo.
    if (result.outcome === "not_generated") {
      state.detail.minutes_skip_reason = result.ai_error || null;
      state.detail.minutes_requested_provider = minutesProviderId();
      state.detail.model_unavailable = result.model_unavailable || null;
      renderCurrentMeeting();
      showAlert(minutesSkippedText(state.detail.minutes_requested_provider, result.ai_error, {
        modelUnavailable: result.model_unavailable || null,
        hasAppModel: aiSettings.hasModelChoice(state.detail.minutes_requested_provider),
      }));
      return;
    }
    // IA falhou com o editor aberto e a ata salva foi refeita no PC: o texto digitado fica.
    if (keepOpenEditor(result.minutes)) {
      return;
    }
    // Aceito pelo servidor: a edição aberta foi substituída pela ata nova.
    state.editing = false;
    state.detail.minutes = result.minutes;
    state.detail.model_unavailable = result.model_unavailable || null;
    renderCurrentMeeting();
    announce(regeneratedText(result.minutes));
    focusMeetingTitle();
  } catch (error) {
    if (isNetworkError(error)) {
      // A resposta se perdeu, mas o PC pode ter refeito a ata (§4.9): confere antes do erro.
      await recoverRegenerate(meetingId, before, error);
      if (!isCurrentMeeting(meetingId)) {
        showMeetingAlert(meetingFailureText("regenerate", title, error));
      }
    } else if (!isCurrentMeeting(meetingId)) {
      showMeetingAlert(meetingFailureText("regenerate", title, error));
    } else if (error.code === "ai_busy" || error.code === "minutes_changed" || error.code === "ai_not_connected") {
      showAlert(aiHttpErrorText(error.code));
    } else {
      showAlert(error.code === "already_processing"
        ? "A reunião ainda está em processamento."
        : errorMessage(error, "Não foi possível gerar a ata."));
    }
  } finally {
    if (button.isConnected) {
      button.disabled = false;
    }
  }
}

// Ata nova com a IA em plano B e o editor aberto: guarda a ata nova sem redesenhar a tela, para o
// texto digitado continuar no editor. Devolve `true` quando tratou o caso.
function keepOpenEditor(minutes) {
  if (!state.editing || !minutes || !minutes.fallback_reason) {
    return false;
  }
  state.detail.minutes = minutes;
  showAlert(regeneratedWithEditorText(minutes));
  return true;
}

function sameMinutes(a, b) {
  if (!a || !b) {
    return a === b;
  }
  return a.updated_at === b.updated_at && a.provider === b.provider && a.is_edited === b.is_edited;
}

// Queda de conexão durante a geração (§4.9): consulta a reunião a cada 5 s, por até 200 s. A
// ata mudou: reabre a ata nova. Não mudou: mostra o erro de conexão.
async function recoverRegenerate(meetingId, before, failure) {
  const deadline = Date.now() + REGENERATE_RECOVERY_LIMIT_MS;
  while (Date.now() < deadline) {
    await new Promise((resolve) => window.setTimeout(resolve, REGENERATE_RECOVERY_INTERVAL_MS));
    if (!isCurrentMeeting(meetingId) || !state.detail) {
      return;
    }
    let detail;
    try {
      detail = await callApi(() => api.getMeeting(meetingId));
    } catch {
      continue;
    }
    if (!isCurrentMeeting(meetingId) || !state.detail) {
      return;
    }
    if (!sameMinutes(detail.minutes, before)) {
      if (keepOpenEditor(detail.minutes)) {
        return;
      }
      if (state.editing) {
        // A IA respondeu ou o plano B entrou com a ata editada: o editor fecha como no envio.
        state.editing = false;
      }
      state.detail.minutes = detail.minutes;
      renderCurrentMeeting();
      announce(regeneratedText(detail.minutes));
      focusMeetingTitle();
      return;
    }
  }
  if (isCurrentMeeting(meetingId)) {
    showAlert(errorMessage(failure, "Não foi possível gerar a ata."));
  }
}

// "Incluir transcrição" controla o acordeão #apoio-transcricao na impressão (Risco 2): sem
// `order` nem `::details-content`, o <details> precisa estar aberto e sem .print-exclude.
function handleToggleTranscript(checked) {
  state.includeTranscript = checked;
  const tag = $("delivery-transcript-tag");
  if (tag) {
    tag.hidden = !checked;
  }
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
    const hasMinutes = Boolean(detail.minutes);
    const title = detail.meeting.title || (hasMinutes ? "Ata de reunião" : "Transcrição de reunião");
    let message = "";
    if (action === "copy") {
      await copyMinutesToClipboard(markdown);
      message = hasMinutes
        ? "Ata copiada. Cole no WhatsApp, e-mail ou documento."
        : "Transcrição copiada. Cole no WhatsApp, e-mail ou documento.";
    } else if (action === "share") {
      // Web Share abre a folha nativa (WhatsApp, e-mail…); sem ela, o texto vai para a área de
      // transferência (RF-M05).
      await shareMinutes({ title, text: markdown });
      message = typeof navigator.share === "function"
        ? (hasMinutes ? "Ata compartilhada." : "Transcrição compartilhada.")
        : (hasMinutes
          ? "Compartilhamento nativo indisponível neste navegador; o texto da ata foi copiado."
          : "Compartilhamento nativo indisponível neste navegador; o texto da transcrição foi copiado.");
    } else if (action === "download") {
      try {
        const filename = hasMinutes ? `${title}.md` : `transcricao-${title}.md`;
        triggerMarkdownDownload(markdown, filename);
      } catch {
        // A mensagem técnica de export.js não chega à tela (RF-02: sem jargão de formato).
        throw new Error("Este navegador não permite baixar o arquivo de texto. Use “Copiar texto”.");
      }
      if (hasMinutes) {
        status.textContent = "Arquivo de texto baixado.";
      } else {
        status.textContent = "Arquivo de transcrição baixado.";
      }
    }
    // Mensagem única: só copy/share preenchem `message`; o download já escreveu a sua acima.
    if (message) {
      status.textContent = message;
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

// Participantes (#37, RF-02/RF-03): "1", "2" e "3" enviam o número; "4+" sem número exato e
// "Não sei" devolvem null, e buildMeetingFormData omite expected_speakers (contagem automática).
const SPEAKERS_HINT = "Ajuda a separar as vozes. Se não souber, o app conta sozinho.";
const SPEAKERS_HINT_MANY =
  "Sem o número exato, o app conta as vozes sozinho. Informe o número só se tiver certeza.";

function speakerChoice(fieldset) {
  const checked = fieldset.querySelector('input[type="radio"]:checked');
  return checked ? checked.value : "";
}

function readSpeakers(fieldset) {
  const choice = speakerChoice(fieldset);
  if (choice === "4+") {
    const exact = Number.parseInt($(`${fieldset.id}-exact`).value, 10);
    return Number.isInteger(exact) && exact >= 4 && exact <= 20 ? exact : null;
  }
  const value = Number.parseInt(choice, 10);
  return value === 1 || value === 2 || value === 3 ? value : null;
}

// Em cada `change`: a lista do número exato só aparece com "4+" e volta ao vazio ao sair dele.
// Não move o foco.
function syncSpeakers(fieldset) {
  const many = speakerChoice(fieldset) === "4+";
  const exact = $(`${fieldset.id}-exact`);
  if (!many) {
    exact.value = "";
  }
  $(`${fieldset.id}-exact-row`).hidden = !many;
  $(`${fieldset.id}-hint`).textContent = many ? SPEAKERS_HINT_MANY : SPEAKERS_HINT;
}

function resetSpeakers(fieldset) {
  for (const radio of fieldset.querySelectorAll('input[type="radio"]')) {
    radio.checked = radio.value === "";
  }
  syncSpeakers(fieldset);
}

function askConsent() {
  const opener = document.activeElement;
  dom.consentCheck.checked = false;
  dom.consentStart.disabled = true;
  dom.consentTitle.value = "";
  resetSpeakers(dom.consentSpeakers);
  syncAsrControls({ resetConsent: true });
  // F2 (§4.9): o diálogo abre na hora e relê o motor. O confirmar só libera depois da resposta,
  // já com o `T1` na tela se a IA estiver ligada, ou depois do limite, se o `/health` falhar ou
  // demorar: a gravação nunca trava por ele, e o envio relê o motor (`submitPendingUpload`).
  const wait = {};
  state.consentHealthWait = wait;
  const stopWaiting = () => {
    if (state.consentHealthWait === wait) {
      state.consentHealthWait = null;
      syncCaptureLock();
    }
  };
  window.setTimeout(stopWaiting, CONSENT_HEALTH_WAIT_MS);
  refreshHealth().finally(stopWaiting);
  return new Promise((resolve) => {
    const finish = (value) => {
      if (state.consentHealthWait === wait) {
        state.consentHealthWait = null;
      }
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
      if (isOffline()) {
        // O PC caiu com o diálogo aberto: a dica visível do diálogo explica (CA-43.1).
        return;
      }
      if (state.consentHealthWait) {
        // Ainda lendo o motor: o confirmar está travado e o Enter também espera.
        return;
      }
      // Sem `await` daqui até o pedido de microfone (Safari no iPhone). O `T1` mostrado agora
      // vai junto: o envio compara com o motor do momento.
      finish({
        consentConfirmedAt: new Date().toISOString(),
        title: dom.consentTitle.value.trim(),
        expectedSpeakers: readSpeakers(dom.consentSpeakers),
        asrProvider: readAsrProvider(dom.consentAsr),
        aiNotice: dom.consentAiNotice.hidden ? "" : dom.consentAiNotice.textContent,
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
    // `T1` que a pessoa viu antes de autorizar o envio ("" se nenhum).
    aiNotice: meta.aiNotice || "",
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
  // F2 (§4.9): relê o motor antes de enviar. Sem resposta, não envia e o áudio fica guardado.
  // IA ligada sem este `T1` visto antes (no consentimento ou no aviso abaixo): não envia
  // sozinho; mostra o `T1` e espera o toque em "Tentar enviar novamente".
  const failure = await refreshHealth();
  if (state.pendingUpload !== pending) {
    state.uploading = false;
    updateRecorderUi();
    return;
  }
  if (!state.health) {
    state.uploading = false;
    showUploadRetry(`Não foi possível enviar a gravação (${errorMessage(failure)}). O áudio continua guardado neste aparelho até você enviar ou descartar.`);
    return;
  }
  const ai = aiProvider();
  const notice = ai ? aiSendNotice(ai) : "";
  if (notice && notice !== pending.aiNotice) {
    pending.aiNotice = notice;
    state.uploading = false;
    showUploadRetry(`${notice} Confira o aviso e toque em “Tentar enviar novamente”. O áudio continua guardado neste aparelho.`);
    return;
  }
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
    announce(`Gravação enviada. ${minutesPlaceText()}`);
    navigate(`#/reuniao/${encodeURIComponent(meeting.id)}`);
  } catch (error) {
    state.uploading = false;
    const permanent = error.status === 400 || error.status === 413 || error.status === 415;
    showUploadRetry(permanent
      ? `O PC recusou a gravação: ${errorMessage(error)} Salve o áudio no aparelho para não perdê-lo.`
      : `Não foi possível enviar a gravação (${errorMessage(error)}). O áudio continua guardado neste aparelho até você enviar ou descartar.`, { permanent });
  }
}

// Caixa de reenvio (`role="alert"`): o áudio continua guardado neste aparelho.
function showUploadRetry(message, { permanent = false } = {}) {
  dom.uploadRetryMessage.textContent = message;
  dom.btnRetryUpload.hidden = permanent;
  dom.uploadRetry.hidden = false;
  updateRecorderUi();
  focusElement(permanent ? dom.btnSaveRecording : dom.btnRetryUpload);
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
    text = "Gravando";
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
  // Durante a gravação, "Encerrar e enviar" é o único primário cheio (#34, CA-39.4); o
  // "Importar áudio" é decidido em updateCaptureVisibility, chamada no fim desta função.
  dom.btnRecord.hidden = capturing || recState === "stopping";
  dom.btnPause.hidden = !capturing;
  views.setButtonLabel(dom.btnPause, recState === "paused" ? "Retomar" : "Pausar", {
    icon: recState === "paused" ? "tocar" : "pausar",
  });
  dom.btnStop.hidden = !capturing;
  // "Descartar gravação" fica numa linha própria, discreta, longe de Pausar/Parar (#44).
  dom.captureSecondary.hidden = !capturing;
  dom.wakeLockNote.hidden = !capturing || !dom.wakeLockNote.textContent;
  if (!capturing) {
    resetAudioMeter();
  }
  const meterUnsupported = dom.audioMeterWrap.dataset.unsupported === "1";
  dom.audioMeterWrap.hidden = !capturing || meterUnsupported;
  dom.audioMeterUnavailable.hidden = !capturing || !meterUnsupported;
  if (!state.pendingUpload) {
    dom.uploadRetry.hidden = true;
  }
  // "Salvar no aparelho" (#btn-save-recording) nunca é desabilitado: é a saída segura do áudio
  // quando o PC não responde (RF-M07).
  dom.btnSaveRecording.disabled = false;
  dom.btnDropRecording.disabled = state.uploading;
  syncCaptureLock();
  updateCaptureVisibility();
}

function resetAudioMeter() {
  dom.audioMeterFill.style.transform = "scaleX(0)";
  dom.audioMeter.setAttribute("aria-valuenow", "0");
  dom.audioMeter.setAttribute("aria-valuetext", "Sem som");
  if (dom.audioSilence.textContent) {
    dom.audioSilence.textContent = "";
  }
}

// Medidor de nível (RF-M06): reflete o evento "level" do gravador; o aviso de silêncio só
// muda de texto nas transições, para o leitor de tela não repetir a cada 120 ms.
function renderAudioLevel(detail) {
  const capturing = recorder.state === "recording" || recorder.state === "paused";
  if (!detail || detail.supported === false) {
    // CA-39.3: texto visível no lugar do medidor; a gravação segue, sem erro no console.
    dom.audioMeterWrap.dataset.unsupported = "1";
    dom.audioMeterWrap.hidden = true;
    dom.audioMeterUnavailable.hidden = !capturing;
    // Um `role="status"` que só sai de `hidden` não é lido por vários leitores de tela: o texto
    // vai também para a região viva (Nit 3 do review do PR #92). O gravador emite este nível
    // uma vez por gravação, então o anúncio não se repete.
    announce(dom.audioMeterUnavailable.textContent);
    return;
  }
  delete dom.audioMeterWrap.dataset.unsupported;
  dom.audioMeterUnavailable.hidden = true;
  dom.audioMeterWrap.hidden = !capturing;
  const percent = Math.max(0, Math.min(100, Math.round(Number(detail.percent) || 0)));
  dom.audioMeterFill.style.transform = `scaleX(${percent / 100})`;
  dom.audioMeter.setAttribute("aria-valuenow", String(percent));
  dom.audioMeter.setAttribute("aria-valuetext", detail.isSilent ? "Sem som" : `Nível ${percent} de 100`);
  const silenceText = detail.isSilent ? "Sem captação de áudio — verifique o microfone" : "";
  if (dom.audioSilence.textContent !== silenceText) {
    dom.audioSilence.textContent = silenceText;
  }
}

function renderTimer(elapsedMs) {
  dom.recTimer.textContent = formatElapsed(elapsedMs);
  dom.recTimer.setAttribute("datetime", elapsedToIsoDuration(elapsedMs));
}

function bindRecorder() {
  recorder.addEventListener("statechange", () => updateRecorderUi());
  recorder.addEventListener("tick", (event) => renderTimer(event.detail.elapsedMs));
  recorder.addEventListener("level", (event) => renderAudioLevel(event.detail));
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
  for (const fieldset of [dom.importSpeakers, dom.consentSpeakers]) {
    fieldset.addEventListener("change", () => syncSpeakers(fieldset));
    syncSpeakers(fieldset);
  }
  // O navegador pode devolver os valores do formulário depois do `init` (Voltar, aba restaurada)
  // sem disparar `change`: no `pageshow` a lista e a dica voltam a refletir a escolha.
  window.addEventListener("pageshow", () => {
    [dom.importSpeakers, dom.consentSpeakers].forEach(syncSpeakers);
  });
  // Seletor de arquivo próprio (#40): botão em português no lugar do "Choose File" nativo.
  const openPicker = () => {
    state.importFromCapture = false;
    dom.importFile.click();
  };
  dom.btnChooseFile.addEventListener("click", openPicker);
  dom.btnChangeFile.addEventListener("click", openPicker);
  // "Importar áudio" na captação (#34, CA-34.1): abre o seletor no mesmo gesto do clique, sem
  // `await` antes (Safari e Chrome exigem ativação do usuário). Funciona offline.
  dom.btnImportAudio.addEventListener("click", () => {
    state.importFromCapture = true;
    dom.importFile.click();
  });
  dom.importFile.addEventListener("change", () => {
    const fromCapture = state.importFromCapture;
    state.importFromCapture = false;
    updateFilePicker();
    if (selectedImportFile()) {
      dom.importStatus.textContent = "";
      // F2 (§4.9): a IA pode ter sido ligada depois que a tela abriu; a linha de envio se acerta.
      refreshHealth();
      if (!fromCapture) {
        focusElement(dom.btnChangeFile);
      } else if (state.route.name === "gravar") {
        // O card já mostra nome, tamanho e "Enviar arquivo" (CA-34.3: mesmos passos).
        highlightImport();
      } else {
        navigate("#/importar");
      }
    }
  });
  dom.btnRemoveFile.addEventListener("click", () => {
    dom.importFile.value = "";
    updateFilePicker();
    announce("Arquivo removido.");
    focusElement(dom.btnChooseFile);
  });
  const rejectFile = (message) => {
    dom.importFileName.classList.add("is-invalid");
    dom.btnChooseFile.setAttribute("aria-invalid", "true");
    dom.importStatus.textContent = message;
    focusElement(dom.filePickerActions.hidden ? dom.btnChooseFile : dom.btnChangeFile);
  };
  dom.importForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (isOffline()) {
      dom.importStatus.textContent = OFFLINE_ACTION_HINT;
      return;
    }
    const file = selectedImportFile();
    dom.importFileName.classList.remove("is-invalid");
    dom.btnChooseFile.removeAttribute("aria-invalid");
    if (!file) {
      rejectFile("Escolha um arquivo de áudio.");
      return;
    }
    const lower = file.name.toLowerCase();
    if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      rejectFile("Formato não suportado. Use .m4a, .mp3, .wav, .webm ou .ogg.");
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
    dom.importForm.dataset.busy = "1";
    syncImportLock();
    try {
      // F2 (§4.9): com o botão já travado, confere o motor de novo. Empresa nova na linha: não
      // envia e pede outro toque, com arquivo e campos mantidos. IA desligada: a linha some.
      const shown = dom.importAiNotice.hidden ? "" : dom.importAiNotice.textContent;
      const failure = await refreshHealth();
      if (!state.health) {
        dom.importStatus.textContent = errorMessage(failure, "Não foi possível enviar o arquivo.");
        return;
      }
      const notice = dom.importAiNotice.hidden ? "" : dom.importAiNotice.textContent;
      if (notice && notice !== shown) {
        dom.importStatus.textContent = "Confira o aviso de envio e toque de novo.";
        return;
      }
      dom.importStatus.textContent = "Enviando arquivo…";
      const meeting = await callApi(() => api.createMeeting(form));
      dom.importForm.reset();
      resetSpeakers(dom.importSpeakers);
      updateFilePicker();
      syncAsrControls({ resetImport: true });
      dom.importStatus.textContent = "";
      dom.importCard.classList.remove("is-highlighted");
      announce(`Arquivo enviado. ${minutesPlaceText()}`);
      navigate(`#/reuniao/${encodeURIComponent(meeting.id)}`);
    } catch (error) {
      dom.importStatus.textContent = errorMessage(error, "Não foi possível enviar o arquivo.");
    } finally {
      delete dom.importForm.dataset.busy;
      syncImportLock();
    }
  });
  updateFilePicker();
}

function selectedImportFile() {
  return (dom.importFile.files && dom.importFile.files[0]) || null;
}

function updateFilePicker() {
  const file = selectedImportFile();
  dom.importFileName.classList.remove("is-invalid");
  dom.btnChooseFile.removeAttribute("aria-invalid");
  dom.importFileName.textContent = file
    ? `${file.name} · ${views.formatFileSize(file.size)}`
    : "Nenhum arquivo escolhido";
  dom.btnChooseFile.hidden = Boolean(file);
  dom.filePickerActions.hidden = !file;
  dom.importAdvanced.hidden = !file;
  dom.importFileName.hidden = !file;
  dom.importForm.querySelectorAll(".import-fields").forEach(group => { group.hidden = !file; });
  syncImportLock();
}

// --- Exemplo de ata (#29, RF-01) -------------------------------------------------------------
// Diálogo fixo do index.html: não chama a api, não grava e não muda o hash, então funciona com
// o PC desligado e não entra no Histórico do navegador nem no do app.

function openExample() {
  views.openDialog(dom.exampleDialog, { focus: $("example-heading") });
}

// Atende "Fechar exemplo" e o `cancel` (Esc). Uma troca de rota com o exemplo aberto (toque no
// aviso do sistema) pode esconder o botão: aí o foco vai para o conteúdo, não para o <body>.
function closeExample() {
  views.closeDialog(dom.exampleDialog);
  focusElement(dom.btnExample.hidden ? dom.main : dom.btnExample);
}

function bindExample() {
  dom.btnExample.addEventListener("click", openExample);
  dom.btnExampleClose.addEventListener("click", closeExample);
  dom.exampleDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeExample();
  });
}

// --- Histórico, privacidade e navegação ------------------------------------------------------

function bindHistory() {
  function clearSearch() {
    dom.historyQuery.value = "";
    dom.historyClear.hidden = true;
    dom.historyQuery.focus();
    state.history.q = "";
    loadHistory({ reset: true });
  }

  dom.historyQuery.addEventListener("input", () => {
    dom.historyClear.hidden = !dom.historyQuery.value;
  });
  dom.historyClear.addEventListener("click", clearSearch);
  dom.historyEmptyClear.addEventListener("click", clearSearch);
  dom.historySearch.addEventListener("submit", (event) => {
    event.preventDefault();
    state.history.q = dom.historyQuery.value.trim();
    loadHistory({ reset: true });
  });
  dom.historyMore.addEventListener("click", () => loadHistory({ reset: false }));
}

function purgeAllState() {
  stopPlayer();
  leaveMeeting();
  // Logout: o observador para e os ids acompanhados somem da memória (RF-07).
  stopFinishWatcher();
  state.watch.active.clear();
  state.watch.notified.clear();
  state.seenPending = null;
  state.history = { items: [], total: 0, offset: 0, q: "", seq: state.history.seq + 1 };
  views.clear(dom.historyList);
  dom.historyList.hidden = true;
  dom.historyStatus.textContent = "";
  dom.historyQuery.value = "";
  dom.historyClear.hidden = true;
  dom.historyEmpty.hidden = true;
  dom.historyMore.hidden = true;
  // O último estado da ata com IA também sai da memória.
  aiSettings.reset();
}

function bindPrivacy() {
  dom.btnLogout.addEventListener("click", async () => {
    dom.btnLogout.disabled = true;
    // Desconectar: nenhum áudio segue tocando depois da sessão encerrada.
    stopPlayer();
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
  // "Iniciar gravação" exige o aviso confirmado e o PC conectado (#43, CA-43.1).
  dom.consentCheck.addEventListener("change", () => syncCaptureLock());
  // #pair= (QR da #51) troca o ticket e sai da URL; as demais rotas seguem applyRoute.
  window.addEventListener("hashchange", () => {
    if (window.location.hash.startsWith("#pair=")) {
      handlePairHashChange();
    } else {
      applyRoute();
    }
  });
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
    // Reunião aberta em segundo plano: agora visível, desliga o "nova" (CA-31.5).
    const pendingSeen = state.seenPending;
    if (pendingSeen) {
      state.seenPending = null;
      if (isCurrentMeeting(pendingSeen)) {
        sendSeen(pendingSeen);
      }
    }
    // Timers de aba em segundo plano atrasam: refaz a checagem de conclusão agora (RF-07).
    startFinishWatcher({ immediate: true });
  });
}

// Toque no aviso do sistema (RF-07): o sw.js pede a reunião por mensagem em vez de navegar a
// aba, o que a recarregaria. Só o hash muda: a ata em edição da mesma reunião, a gravação e o
// envio pendente ficam. Registrado antes de qualquer `await` do init, para não perder a
// mensagem de uma aba que ainda está carregando.
function bindOpenMeetingMessages() {
  if (!("serviceWorker" in navigator)) {
    return;
  }
  navigator.serviceWorker.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || typeof data !== "object" || data.type !== "open-meeting") {
      return;
    }
    const id = typeof data.id === "string" && MEETING_ID_PATTERN.test(data.id) ? data.id : null;
    const hash = id ? `#/reuniao/${id}` : "#/historico";
    const port = event.ports && event.ports[0];
    if (port) {
      port.postMessage({ type: "open-meeting-ack" });
    }
    // Já na rota: nada a refazer (o sw.js já focou a aba) e a edição continua aberta.
    if (window.location.hash !== hash) {
      navigate(hash);
    }
  });
  if (typeof navigator.serviceWorker.startMessages === "function") {
    navigator.serviceWorker.startMessages();
  }
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator) || !window.isSecureContext) {
    return;
  }
  navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
    // Sem service worker o app continua funcionando online.
  });
}

// Liga a opção "Reduzir transparência" (que dá a permissão do vidro) e a leitura do teclado.
function bindAppearance() {
  dom.reduceTransparency.checked = initPreferences();
  dom.reduceTransparency.addEventListener("change", () => {
    setReduceTransparency(dom.reduceTransparency.checked);
  });
  initViewport();
}

async function init() {
  // Primeiro de tudo: tira o ticket do QR da barra de endereço (RF-M03).
  const pairTicket = takePairTicketFromUrl();
  if (!window.isSecureContext) {
    dom.secureAlert.hidden = false;
    dom.importCard.classList.add("is-highlighted");
  }
  bindAppearance();
  bindShell();
  bindOpenMeetingMessages();
  bindConnection();
  bindQr();
  bindRecorder();
  bindImport();
  bindExample();
  bindHistory();
  bindPrivacy();
  bindMeetingPlayer();
  updateRecorderUi();
  renderTimer(0);
  syncAsrControls({ resetImport: true, resetConsent: true });
  applyRoute();
  registerServiceWorker();
  await refreshHealth();
  if (pairTicket) {
    await pairWithTicket(pairTicket);
    return;
  }
  await ensurePaired();
}

init();
