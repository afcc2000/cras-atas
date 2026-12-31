// Renderização da interface do cras.atas.
// Regra de segurança: todo conteúdo vindo do servidor entra no DOM apenas por
// createElement + textContent/append; nenhuma string vira marcação.

import {
  CONNECT_AI_LABEL,
  MINUTES_CHECK_NOTICE,
  MINUTES_FROM_PREVIOUS_TRANSCRIPT,
  NO_MINUTES_AFTER_CONNECT_HINT,
  NO_MINUTES_NO_AI_TEXT,
  NO_MINUTES_WITH_AI_TEXT,
  REGENERATE_BUTTON_LABEL,
  REGENERATE_DESCRIPTION_NO_AI,
  REGENERATE_DESCRIPTION_WITH_AI,
  REPROCESS_DESCRIPTION_NO_AI,
  REPROCESS_DESCRIPTION_WITH_AI,
  aiMinutesProvider,
  isAiWrittenMinutes,
  minutesOriginText,
  minutesSkippedText,
} from "./ai-text.js";

export const EMPTY_SECTION_PLACEHOLDER = "Nenhuma registrada na transcrição";
export const DEFAULT_OWNER_LABEL = "A definir";
export const ACTIVE_STATUSES = new Set([
  "received",
  "decoding",
  "preparing_model",
  "transcribing",
  "diarizing",
  "generating_minutes",
]);

// Modos de transcrição locais (RF-01/RF-04). Ordem igual a `health.asr_providers`.
// Os ids internos ficam só no código; a interface descreve cada modo pelo benefício (RF-06, #29).
export const ASR_PROVIDERS = ["faster_whisper", "cohere_transcribe"];
export const DEFAULT_ASR_PROVIDER = "faster_whisper";
const DEFAULT_MODE_LABEL = "Padrão rápido (já pronto no PC)";
const ALTERNATIVE_MODE_READY_LABEL = "Alternativo para português (já pronto no PC)";
const COHERE_DOWNLOAD_SIZE_MB = 340;
const PREPARING_MODEL_HINT = "Primeiro uso do modo alternativo: baixando o modelo (~340 MB) para o PC. Acontece uma única vez; depois tudo roda 100% local.";

const dateTimeFormatter = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
});
const historyMonthFormatter = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" });
// Aviso de conclusão (RF-07, #31): "22/12" e "10:00" no fuso do aparelho.
const notifyDateFormatter = new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "2-digit" });
const notifyTimeFormatter = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", minute: "2-digit" });
export const NOTIFY_HELP = "Funciona com o Cras Atas aberto. No iPhone, só com o app instalado na Tela de Início.";

// Tempo restante (RF-06, #31). Estados sem número têm texto explícito; `preparing_model` fica
// vazio porque o PREPARING_MODEL_HINT já aparece. Estado desconhecido não mostra nada.
const ETA_TEXTS = {
  queued: "Na fila. A estimativa aparece quando o processamento começar.",
  preparing_model: "",
  measuring: "Calculando a estimativa…",
  learning: "Ainda sem estimativa neste PC. Ela aparece depois das primeiras reuniões.",
  overrun: "Está demorando mais que o previsto. O processamento continua.",
};

const SOURCE_LABELS = {
  recording: "Gravada no navegador",
  upload: "Arquivo importado",
};

export function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "ui-icon");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}

export function setButtonLabel(button, text, { icon: name, short } = {}) {
  let label = button.querySelector(".btn-label");
  if (!label) {
    label = document.createElement("span");
    label.className = "btn-label";
    button.append(label);
  }
  if (name) {
    const use = button.querySelector(".ui-icon use");
    if (use) use.setAttribute("href", "#i-" + name);
    else button.prepend(icon(name));
  }
  label.textContent = short || text;
  if (short) {
    const suffix = document.createElement("span");
    suffix.className = "btn-label-suffix";
    suffix.textContent = text.slice(short.length);
    label.append(suffix);
  }
}

export function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  const { className, text, attrs, dataset, props, on } = options;
  if (className) {
    node.className = className;
  }
  if (text !== undefined && text !== null) {
    if (options.icon || options.short) setButtonLabel(node, String(text), options);
    else node.textContent = String(text);
  }
  for (const [name, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) {
      continue;
    }
    node.setAttribute(name, value === true ? "" : String(value));
  }
  for (const [name, value] of Object.entries(dataset || {})) {
    if (value !== undefined && value !== null) {
      node.dataset[name] = String(value);
    }
  }
  for (const [name, value] of Object.entries(props || {})) {
    node[name] = value;
  }
  for (const [type, listener] of Object.entries(on || {})) {
    node.addEventListener(type, listener);
  }
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child === null || child === undefined || child === false) {
      continue;
    }
    node.append(child instanceof Node ? child : String(child));
  }
  return node;
}

export function clear(node) {
  if (node) {
    node.replaceChildren();
  }
}

export function formatDateTime(iso) {
  if (!iso) {
    return "data desconhecida";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return String(iso);
  }
  return dateTimeFormatter.format(date);
}

export function formatClock(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds || 0)));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value) => String(value).padStart(2, "0");
  return hours > 0 ? `${pad(hours)}:${pad(minutes)}:${pad(secs)}` : `${pad(minutes)}:${pad(secs)}`;
}

export function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) {
    return "duração em cálculo";
  }
  const total = Math.max(0, Math.round(Number(seconds)));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  if (hours > 0) {
    return `${hours} h ${String(minutes).padStart(2, "0")} min`;
  }
  if (minutes > 0) {
    return `${minutes} min ${String(secs).padStart(2, "0")} s`;
  }
  return `${secs} s`;
}

export function isoDuration(seconds) {
  const total = Math.max(0, Math.round(Number(seconds || 0)));
  return `PT${total}S`;
}

export function speakerName(speaker) {
  return (speaker && (speaker.display_name || speaker.default_label)) || "Falante";
}

export function isAsrProvider(value) {
  return ASR_PROVIDERS.includes(value);
}

export function defaultAsrProvider(health) {
  return health && isAsrProvider(health.asr_provider) ? health.asr_provider : DEFAULT_ASR_PROVIDER;
}

function asrProviderStatus(provider, health) {
  const list = health && Array.isArray(health.asr_providers) ? health.asr_providers : [];
  return list.find((item) => item && item.id === provider) || null;
}

function asrDownloadSizeMb(status) {
  return Number(status?.download_size_mb || COHERE_DOWNLOAD_SIZE_MB);
}

// Rótulo do modo de transcrição em linguagem de benefício (RF-06, #29). Retrocompatível com
// `asrProviderLabel(provider)`: sem `health`, o modo alternativo é tratado como não baixado.
export function asrProviderLabel(provider, health = null) {
  if (!provider || provider === "faster_whisper") {
    return DEFAULT_MODE_LABEL;
  }
  if (provider === "cohere_transcribe") {
    const status = asrProviderStatus("cohere_transcribe", health);
    if (status?.ready === true) {
      return ALTERNATIVE_MODE_READY_LABEL;
    }
    return `Alternativo para português (baixa ~${asrDownloadSizeMb(status)} MB no 1º uso)`;
  }
  return String(provider);
}

// Verdadeiro quando escolher este modo dispara um download antes da transcrição (RF-04, #42).
export function requiresAsrDownload(provider, health = null) {
  const status = asrProviderStatus(provider, health);
  if (status && !status.ready) {
    return true;
  }
  return provider === "cohere_transcribe" && status?.ready !== true;
}

// Modo pré-selecionado ao reprocessar: nunca escolhe sozinho uma opção que exige download
// (RF-04, #42). Sem `health`, só o modo padrão é assumido como pronto.
export function safeDefaultReprocessProvider(meeting, health = null) {
  const providers = Array.isArray(health?.asr_providers) ? health.asr_providers : [];
  const isReady = (id) => {
    const entry = providers.find((item) => item && item.id === id);
    if (entry) {
      return Boolean(entry.ready);
    }
    return id === DEFAULT_ASR_PROVIDER;
  };
  const current = isAsrProvider(meeting?.asr_provider) ? meeting.asr_provider : DEFAULT_ASR_PROVIDER;
  if (isReady(current)) {
    return current;
  }
  const readyDefault = providers.find((item) => item && isAsrProvider(item.id) && item.is_default && item.ready);
  if (readyDefault) {
    return readyDefault.id;
  }
  const anyReady = providers.find((item) => item && isAsrProvider(item.id) && item.ready);
  return anyReady ? anyReady.id : DEFAULT_ASR_PROVIDER;
}

// Dica curta exibida sob cada seletor de modo, com o estado real informado por /health.
export function asrProviderHint(provider, health) {
  const status = asrProviderStatus(provider, health);
  if (provider === "cohere_transcribe") {
    if (status && status.ready) {
      return "Pronto no PC · 100% local, sem internet. Pensado para reuniões em português.";
    }
    return `Baixa ~${asrDownloadSizeMb(status)} MB no primeiro uso, uma única vez. Depois roda 100% local, sem internet.`;
  }
  if (status && !status.ready) {
    return "Indisponível neste PC no momento.";
  }
  return "Pronto no PC · 100% local. Recomendado para a maioria das reuniões.";
}

function statusLabel(meeting) {
  if (meeting.status === "completed") {
    return meeting.has_minutes === false ? "Transcrição pronta" : "Ata pronta";
  }
  if (meeting.status === "failed" && meeting.error_code === "no_speech_detected") {
    return "Nenhuma fala detectada";
  }
  if (meeting.status === "failed") {
    return "Falhou";
  }
  return meeting.stage_label || "Processando";
}

// --- Cabeçalho e privacidade ---------------------------------------------------------------

export function renderHealth(node, health, error = null) {
  if (!node) {
    return;
  }
  node.classList.remove("is-ok", "is-error");
  if (error) {
    node.classList.add("is-error");
    node.textContent = error.code === "network_error"
      ? "PC local inacessível. Verifique a conexão."
      : "Servidor local com problema.";
    return;
  }
  if (!health) {
    node.textContent = "Verificando conexão com o PC local…";
    return;
  }
  const parts = [];
  if (health.status === "ok") {
    node.classList.add("is-ok");
    parts.push("Conectado ao PC local");
    if (health.queue_depth > 0) {
      parts.push(`${health.queue_depth} na fila`);
    }
  } else {
    // Degradado não é erro: acento carmim fica reservado a gravação ativa e falhas reais.
    parts.push("Conectado, com recursos limitados");
  }
  if (health.external_llm_active) {
    parts.push("ata via IA externa ativada no PC");
  }
  node.textContent = parts.join(" · ");
}

// Disponibilidade de cada modo local (sem caminhos do PC: só rótulo e estado; RF-06, #29).
function asrAvailabilityRows(health) {
  const list = Array.isArray(health.asr_providers) ? health.asr_providers : [];
  return list.filter((item) => item && isAsrProvider(item.id)).map((item) => {
    const size = asrDownloadSizeMb(item);
    const availability = item.ready
      ? "Pronto no PC, 100% local"
      : `Sob demanda: baixa ~${size} MB no primeiro uso, depois 100% local`;
    return [
      asrProviderLabel(item.id, health),
      `${availability}${item.is_default ? " · padrão do servidor" : ""}`,
    ];
  });
}

// F2 (§4.9): com o Claude ou o ChatGPT ligado, a Privacidade diz para onde vai o texto.
function processingRuntimeText(health) {
  const ai = aiMinutesProvider(health.minutes_provider);
  if (ai) {
    return `Áudio e transcrição no seu PC; o texto da reunião vai para a ${ai.company} para escrever a ata`;
  }
  return health.external_llm_active
    ? "Ata gerada por um serviço de IA externo configurado no PC (opt-in ativo)"
    : "100% local no seu PC";
}

function minutesEngineRuntimeText(health) {
  const ai = aiMinutesProvider(health.minutes_provider);
  if (ai) {
    return `${ai.name}, com a sua conta, ligado na aba Ajustes`;
  }
  return health.minutes_provider === "local_extractive"
    ? "Nenhum (sem IA conectada)"
    : "Serviço compatível com OpenAI configurado no PC";
}

// F2 (§4.9): frase inicial da Privacidade e rodapé. `null` mantém o texto do index.html, que vale
// com a ata escrita no PC.
export function privacyIntroText(health) {
  const ai = health ? aiMinutesProvider(health.minutes_provider) : null;
  if (ai) {
    return `O cras.atas processa as reuniões no seu PC. A ata com IA está ligada: o texto de cada reunião vai para a ${ai.company} para escrever a ata. O áudio nunca sai do PC.`;
  }
  if (health && health.external_llm_active) {
    return "O cras.atas processa as reuniões no seu PC. A ata é escrita por um serviço externo configurado no PC: o texto de cada reunião sai do PC para isso. O áudio nunca sai do PC.";
  }
  return null;
}

export function footerText(health) {
  const ai = health ? aiMinutesProvider(health.minutes_provider) : null;
  if (ai) {
    return `Áudio e transcrição no seu PC · Ata escrita pelo ${ai.name} · Exclusão definitiva disponível no Histórico`;
  }
  if (health && health.external_llm_active) {
    return "Áudio e transcrição no seu PC · Ata escrita por um serviço externo · Exclusão definitiva disponível no Histórico";
  }
  return null;
}

export function renderPrivacyRuntime(dl, health, { paired = false } = {}) {
  if (!dl) {
    return;
  }
  clear(dl);
  if (!health) {
    dl.append(el("dt", { text: "Servidor" }), el("dd", { text: "Sem conexão no momento" }));
    return;
  }
  const rows = [
    ["Processamento", processingRuntimeText(health)],
    ["Gerador da ata", minutesEngineRuntimeText(health)],
    ["Transcrição padrão", asrProviderLabel(defaultAsrProvider(health), health)],
    ...asrAvailabilityRows(health),
    ["Separação de vozes", health.diarization_ready ? "Disponível" : "Indisponível neste PC"],
    ["Acesso", health.auth_required
      ? (paired ? "Protegido por código (aparelho conectado)" : "Protegido por código")
      : "Aberto na rede privada configurada"],
    ["Espaço livre no PC", `${Math.round(Number(health.disk_free_mb || 0) / 1024).toLocaleString("pt-BR")} GB livres`],
    ["Guia de acesso pelo celular", "Como rodar e acessar do celular (ACESSO-MOBILE.md)"],
    ["Versão", health.version],
  ];
  for (const [term, value] of rows) {
    dl.append(el("dt", { text: term }), el("dd", { text: value }));
  }
}

// --- Histórico ------------------------------------------------------------------------------

// Selo "nova" (RF-07, CA-31.4/31.5): texto, não só cor; falha nunca usa o selo de ata pronta.
// `result_unseen` ausente (B1 revertida) vale como "vista".
export function unseenBadgeText(meeting) {
  if (!meeting || meeting.result_unseen !== true) {
    return "";
  }
  if (meeting.status === "completed") {
    return meeting.has_minutes === false ? "Transcrição pronta · nova" : "Ata pronta · nova";
  }
  return meeting.status === "failed" ? "Falhou · nova" : "";
}

const statusIcons = { ready: "ok", failed: "aviso", silent: "gravar", unseen: "historico" };

function statusTag(kind, { className, text }) {
  const tag = el("span", { className: "status-tag " + className, text, dataset: { status: kind } });
  const marker = kind === "processing"
    ? el("span", { className: "status-dot", attrs: { "aria-hidden": "true" } })
    : icon(statusIcons[kind]);
  tag.prepend(marker);
  return tag;
}

function historyStatus(meeting, badge) {
  if (badge) return "unseen";
  if (meeting.status === "completed") return "ready";
  if (meeting.status === "failed") return meeting.error_code === "no_speech_detected" ? "silent" : "failed";
  return "processing";
}

function historyMonth(meeting) {
  const date = new Date(meeting.created_at);
  if (!meeting.created_at || Number.isNaN(date.getTime())) {
    return "";
  }
  const month = historyMonthFormatter.format(date);
  return month[0].toLocaleUpperCase("pt-BR") + month.slice(1);
}

export function renderHistoryItem(meeting, { onDelete }) {
  const badge = unseenBadgeText(meeting);
  // O estado fica escrito na etiqueta (DC-14): a linha de detalhes não o repete.
  const meta = [
    formatDateTime(meeting.created_at),
    formatDuration(meeting.duration_sec),
  ].filter(Boolean).join(" · ");
  const item = el("li", {
    className: badge ? "history-item history-item-unseen" : "history-item",
    dataset: { meetingId: meeting.id, monthKey: historyMonth(meeting) },
  }, [
    el("a", {
      className: "history-link",
      attrs: { href: `#/reuniao/${encodeURIComponent(meeting.id)}` },
    }, [
      el("strong", { text: meeting.title || "Reunião sem título" }),
      el("span", { className: "history-meta", text: meta }),
      statusTag(historyStatus(meeting, badge), {
        className: "history-badge", text: badge || statusLabel(meeting),
      }),
      el("span", { className: "history-arrow" }, [icon("seta")]),
    ]),
    // Ação destrutiva discreta: terciária, sem competir com o link da reunião (RF-05, #44).
    el("button", {
      className: "btn-tertiary-danger", icon: "lixeira",
      text: "Excluir",
      attrs: { type: "button", "aria-label": `Excluir definitivamente: ${meeting.title || "reunião"}` },
      dataset: { requiresServer: "" },
      on: { click: (event) => onDelete(meeting, event.currentTarget) },
    }),
  ]);
  return item;
}

export function renderHistory(listNode, items, { append = false, onDelete }) {
  if (!append) {
    clear(listNode);
  }
  let lastMonth = listNode.lastElementChild?.dataset.monthKey;
  for (const meeting of items) {
    const item = renderHistoryItem(meeting, { onDelete });
    const month = item.dataset.monthKey;
    if (month && month !== lastMonth) {
      listNode.append(el("li", { className: "history-month", dataset: { monthKey: month } }, [
        el("h3", { text: month }),
      ]));
    }
    listNode.append(item);
    lastMonth = month;
  }
}

export function removeHistoryItem(listNode, meetingId) {
  const row = Array.from(listNode.children).find((node) => node.dataset.meetingId === meetingId);
  if (!row) {
    return;
  }
  const previous = row.previousElementSibling;
  const next = row.nextElementSibling;
  if (previous?.matches(".history-month") && next?.dataset.monthKey !== row.dataset.monthKey) {
    previous.remove();
  }
  row.remove();
}

// --- Reunião: processamento -----------------------------------------------------------------

// Texto visível de um grupo de ações quando o PC cai (#43, CA-43.1). Vazio fica oculto;
// app.js (`applyConnectivityLock`) escreve o texto e liga os botões do grupo por
// aria-describedby. Fora da impressão.
function offlineHint(id) {
  return el("p", { className: "offline-action-hint screen-only", attrs: { id } });
}

// T1 (§4.9) ao lado dos botões que enviam o texto: nasce oculta e vazia. `syncAiNotices`, em
// app.js, escreve, mostra e liga a linha aos botões do grupo depois de saber o motor.
function aiSendNoticeLine(id) {
  return el("p", { className: "field-hint ai-send-notice", attrs: { id, hidden: true }, dataset: { aiSendNotice: "" } });
}

function stageHintText(status) {
  return status === "preparing_model" ? PREPARING_MODEL_HINT : "";
}

// `eta` ausente ou nulo (job sem relógio, reunião terminal ou B1 revertida): linha escondida.
export function etaText(eta) {
  if (!eta || typeof eta !== "object") {
    return "";
  }
  if (eta.state === "estimated") {
    const seconds = Number(eta.remaining_sec);
    if (!Number.isFinite(seconds) || seconds <= 0) {
      return "";
    }
    if (seconds >= 61) {
      return `Faltam cerca de ${Math.ceil(seconds / 60)} min`;
    }
    return seconds >= 30 ? "Falta cerca de 1 min" : "Terminando";
  }
  return Object.prototype.hasOwnProperty.call(ETA_TEXTS, eta.state) ? ETA_TEXTS[eta.state] : "";
}

// Texto do aviso do sistema (RF-07, CA-31.3): data e hora locais de `created_at`, nunca o
// título, que apareceria na tela de bloqueio.
export function finishNotificationText(meeting) {
  const prefix = meeting.status === "completed"
    ? (meeting.has_minutes === false ? "Transcrição pronta" : "Ata pronta")
    : "Falha no processamento";
  const created = new Date(meeting.created_at || "");
  if (Number.isNaN(created.getTime())) {
    return `${prefix}: reunião sem data`;
  }
  const day = notifyDateFormatter.format(created);
  return `${prefix}: reunião de ${day} às ${notifyTimeFormatter.format(created)}`;
}

// Erros de transcrição escolhidos pelo código (RF-08): mesmos textos do worker, também para
// reunião que falhou quando a mensagem gravada no banco era outra.
const TRANSCRIPTION_ERROR_TEXTS = {
  asr_model_unavailable: "O modo alternativo de transcrição não está disponível neste PC. Processe de novo no modo padrão.",
  asr_failed: "Não foi possível transcrever este áudio no modo alternativo. Processe de novo no modo padrão ou tente o modo alternativo outra vez.",
};

function hasProgressPct(value) {
  return value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
}

export function renderProcessingCard(
  meeting,
  { onReprocess, onDelete, canRequestNotification = null, onRequestNotification = null },
) {
  const failed = meeting.status === "failed";
  const noSpeech = failed && meeting.error_code === "no_speech_detected";
  const cohereFailed = failed && meeting.asr_provider === "cohere_transcribe";
  const hasPct = hasProgressPct(meeting.progress_pct);
  const pct = hasPct ? Math.max(0, Math.min(100, Number(meeting.progress_pct))) : 0;
  const stageLabel = meeting.stage_label || "Na fila";
  const card = el(
    "div",
    { className: "card", attrs: { id: "processamento" } },
    failed ? [] : [el("h2", { text: "Processando a reunião" })],
  );
  if (failed) {
    if (noSpeech) {
      card.append(
        el("p", {
          className: "notice",
          attrs: { role: "status", "aria-live": "polite", "aria-atomic": "true" },
        }, [
          icon("aviso"),
          el("span", { text: meeting.error_message || "Não encontramos fala neste áudio." }),
        ]),
        el("p", {
          text: "O áudio continua guardado no PC.",
        }),
      );
    } else {
      const codedText = TRANSCRIPTION_ERROR_TEXTS[meeting.error_code];
      card.append(
        el("p", { className: "notice is-error", attrs: { role: "alert" } }, [
          icon("aviso"),
          el("span", {
            text: codedText || meeting.error_message || "Não foi possível transcrever o áudio.",
          }),
        ]),
        el("p", {
          text: codedText
            ? "O áudio continua guardado no PC."
            : cohereFailed
              ? "O áudio continua guardado no PC. Processe agora no modo padrão, que já está pronto no PC, ou tente o modo alternativo de novo."
              : "O áudio continua guardado no PC.",
        }),
      );
    }
  } else {
    const hint = stageHintText(meeting.status);
    const eta = etaText(meeting.eta);
    card.append(
      el("p", { className: "processing-status-row" }, [
        el("span", {
          className: "processing-pct",
          dataset: { progressPct: "" },
          attrs: { hidden: !hasPct },
          text: hasPct ? `${pct}%` : "",
        }),
        el("span", {
          className: "processing-stage",
          attrs: { role: "status", "aria-live": "polite", "aria-atomic": "true" },
          dataset: { stage: "" },
          text: stageLabel,
        }),
      ]),
      el("progress", {
        attrs: { max: "100", value: String(pct), "aria-label": "Progresso do processamento" },
      }),
      // Sem aria-live: o número muda a cada consulta; app.js anuncia só a troca de estado.
      el("p", {
        className: "processing-eta",
        attrs: { id: "processing-eta", hidden: !eta },
        text: eta,
      }),
      el("p", {
        className: "field-hint",
        dataset: { stageHint: "" },
        attrs: { hidden: !hint },
        text: hint,
      }),
      el("p", {
        className: "field-hint",
        dataset: { processingExitHint: "" },
        text: "Você pode fechar esta tela; o processamento continua no PC e a ata aparece no Histórico.",
      }),
    );
    // Aviso do sistema (RF-07, CA-31.3): botão só com suporte e permissão ainda não decidida
    // (checagem em app.js); a permissão é pedida no clique, nunca na carga.
    const offerNotification = typeof canRequestNotification === "function"
      && typeof onRequestNotification === "function"
      && canRequestNotification();
    if (offerNotification) {
      card.append(el("div", { className: "notify-row", dataset: { notify: "" } }, [
        el("button", {
          text: "Avisar quando terminar",
          attrs: { type: "button", "aria-describedby": "notify-hint" },
          on: { click: (event) => onRequestNotification(event.currentTarget) },
        }),
        el("p", { className: "field-hint", attrs: { id: "notify-hint" }, text: NOTIFY_HELP }),
      ]));
    }
  }
  const actions = el("div", { className: "btn-row" });
  if (noSpeech) {
    actions.append(
      el("button", {
        className: "btn-primary",
        text: "Processar novamente",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => onReprocess(meeting, event.currentTarget) },
      }),
      el("a", {
        className: "button-link",
        attrs: { href: "#/gravar" },
        text: "Gravar ou importar outro áudio",
      }),
    );
  } else if (cohereFailed) {
    // Fallback 1-clique (RF-05): o modo padrão já está no PC e reaproveita o áudio preservado.
    actions.append(
      el("button", {
        className: "btn-primary",
        text: "Processar no modo padrão (já pronto no PC)",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => onReprocess(meeting, event.currentTarget, { asrProvider: "faster_whisper" }) },
      }),
      el("button", {
        text: "Tentar novamente no modo alternativo",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => onReprocess(meeting, event.currentTarget, { asrProvider: "cohere_transcribe" }) },
      }),
    );
  } else if (failed) {
    actions.append(el("button", {
      className: "btn-primary",
      text: "Processar novamente",
      attrs: { type: "button" },
      dataset: { requiresServer: "" },
      on: { click: (event) => onReprocess(meeting, event.currentTarget) },
    }));
  } else {
    // Em processamento: a saída segura é voltar ao Histórico; o PC continua trabalhando.
    actions.append(el("a", {
      className: "button-link",
      attrs: { href: "#/historico" },
      text: "Voltar ao histórico",
    }));
  }
  card.append(actions);
  if (failed) {
    card.append(aiSendNoticeLine("ai-send-notice-processing"));
  }
  card.append(offlineHint("processing-offline-hint"));
  // Ação destrutiva discreta, separada das ações principais (RF-05, #44).
  card.append(el("div", { className: "danger-footer" }, [
    el("span", { className: "field-hint", text: "Apaga áudio e dados do PC." }),
    el("button", {
      className: "btn-tertiary-danger", icon: "lixeira",
      text: "Excluir definitivamente",
      attrs: { type: "button" },
      dataset: { requiresServer: "" },
      on: { click: (event) => onDelete(meeting, event.currentTarget) },
    }),
  ]));
  return card;
}

export function updateProcessingCard(card, status) {
  if (!card) {
    return;
  }
  const hasPct = hasProgressPct(status.progress_pct);
  const pct = hasPct ? Math.max(0, Math.min(100, Number(status.progress_pct))) : 0;
  const pctNode = card.querySelector("[data-progress-pct]");
  if (pctNode) {
    pctNode.hidden = !hasPct;
    pctNode.textContent = hasPct ? `${pct}%` : "";
  }
  const stage = card.querySelector("[data-stage]");
  if (stage) {
    const stageLabel = status.stage_label || "Na fila";
    if (stage.textContent !== stageLabel) {
      stage.textContent = stageLabel;
    }
  }
  const bar = card.querySelector("progress");
  if (bar) {
    bar.value = pct;
  }
  const hintNode = card.querySelector("[data-stage-hint]");
  if (hintNode) {
    const hint = stageHintText(status.status);
    hintNode.textContent = hint;
    hintNode.hidden = !hint;
  }
  const etaNode = card.querySelector("#processing-eta");
  if (etaNode) {
    const eta = etaText(status.eta);
    etaNode.textContent = eta;
    etaNode.hidden = !eta;
  }
}

// --- Reunião: cabeçalho, falantes e transcrição -----------------------------------------------

// Cabeçalho compacto (RF-01, #38): título, selo da ata e uma linha "data · duração · origem",
// sem nome de modo de transcrição. Data/duração completas ficam no PDF (.print-only da ata).
function meetingHeader(meeting, { minutes = null } = {}) {
  const origin = meeting.consent_confirmed_at
    ? "Gravação presencial com aviso confirmado"
    : SOURCE_LABELS[meeting.source_type] || "Arquivo importado";
  const header = el("header", { className: "screen-only" }, [
    el("h2", { text: meeting.title || "Reunião sem título", attrs: { tabindex: "-1", "data-meeting-title": "" } }),
  ]);
  if (meeting.status === "completed" && minutes) {
    header.append(statusTag("ready", {
      className: "meeting-ready-badge",
      text: minutes.is_edited ? "Ata pronta · editada" : "Ata pronta",
    }));
  } else if (meeting.status === "completed") {
    header.append(statusTag("ready", {
      className: "meeting-ready-badge",
      text: "Transcrição pronta",
    }));
  }
  header.append(el("p", { className: "meeting-meta-compact" }, [
    el("time", { attrs: { datetime: meeting.created_at }, text: formatDateTime(meeting.created_at) }),
    ` · ${formatDuration(meeting.duration_sec)} · ${origin}`,
  ]));
  if (minutes) {
    header.append(el("p", { className: "minutes-origin screen-only", text: minutesOriginText(minutes) }));
  }
  return header;
}

// Reunião concluída: reprocessar o áudio preservado (RF-04, #42). Pré-seleciona sempre um modo
// já pronto no PC; o download de ~340 MB só acontece com escolha explícita e aviso visível.
function reprocessWithEngine(meeting, { onReprocess }, { health = null } = {}) {
  const current = isAsrProvider(meeting.asr_provider) ? meeting.asr_provider : DEFAULT_ASR_PROVIDER;
  const hint = el("p", {
    className: "field-hint",
    attrs: { id: "reprocess-asr-hint", "aria-live": "polite" },
  });
  const warning = el("p", {
    className: "notice",
    attrs: { id: "reprocess-download-warning", role: "status", "aria-live": "polite" },
  });
  const confirm = el("button", {
    attrs: { type: "button", id: "btn-reprocess-confirm" },
    dataset: { requiresServer: "" },
  });
  const select = el("select", {
    attrs: { id: "reprocess-asr-provider", "aria-describedby": "reprocess-asr-hint" },
  }, ASR_PROVIDERS.map((provider) => el("option", {
    text: provider === current
      ? `${asrProviderLabel(provider, health)} · usado nesta ata`
      : asrProviderLabel(provider, health),
    props: { value: provider },
  })));
  select.value = safeDefaultReprocessProvider(meeting, health);
  let warningTimer = null;
  const sync = () => {
    const needsDownload = requiresAsrDownload(select.value, health);
    const size = asrDownloadSizeMb(asrProviderStatus(select.value, health));
    const message = needsDownload
      ? `Atenção: esta opção ainda não está baixada neste PC. Ao confirmar, será feito um download único de ~${size} MB antes da transcrição.`
      : "";
    hint.textContent = asrProviderHint(select.value, health);
    // Leitor de tela só anuncia texto novo numa região já exibida: mostra o aviso vazio e
    // escreve o texto no ciclo seguinte (mesmo padrão de `announce()` em app.js).
    window.clearTimeout(warningTimer);
    warning.textContent = "";
    warning.hidden = !needsDownload;
    if (message) {
      warningTimer = window.setTimeout(() => {
        warning.textContent = message;
      }, 100);
    }
    confirm.textContent = needsDownload ? `Baixar (~${size} MB) e reprocessar` : "Reprocessar reunião";
  };
  select.addEventListener("change", sync);
  confirm.addEventListener("click", (event) => onReprocess(meeting, event.currentTarget, {
    asrProvider: select.value,
  }));
  sync();
  const connected = health ? health.minutes_provider !== "local_extractive" : null;
  return el("section", { attrs: { id: "reprocessar-motor", "aria-labelledby": "reprocess-heading" } }, [
    el("h3", { text: "Reprocessar a reunião", attrs: { id: "reprocess-heading" } }),
    el("p", {
      text: connected === false ? REPROCESS_DESCRIPTION_NO_AI : REPROCESS_DESCRIPTION_WITH_AI,
    }),
    el("label", { attrs: { for: "reprocess-asr-provider" }, text: "Modo de transcrição" }),
    select,
    hint,
    warning,
    el("div", { className: "btn-row" }, confirm),
    aiSendNoticeLine("ai-send-notice-reprocess"),
  ]);
}

function speakersForm(speakers, segments, { onRename }) {
  // O título "Participantes (n)" é o <h2 id="speakers-heading"> do <summary> (DC-07.3).
  const form = el("form", { attrs: { novalidate: true, "aria-labelledby": "speakers-heading" } });
  form.append(
    el("p", { text: "Troque “Falante 1”, “Falante 2”… pelo nome ou função. A troca vale para toda a transcrição e para a ata." }),
  );
  if (speakers.length === 0) {
    form.append(el("p", { text: EMPTY_SECTION_PLACEHOLDER }));
    return form;
  }
  const firstSegments = new Map();
  for (const segment of segments || []) {
    const previous = firstSegments.get(segment.speaker_key);
    if (!previous || segment.seq_index < previous.seq_index) {
      firstSegments.set(segment.speaker_key, segment);
    }
  }
  speakers.forEach((speaker, index) => {
    const id = `speaker-name-${index}`;
    const first = firstSegments.get(speaker.speaker_key);
    form.append(
      el("label", { attrs: { for: id }, text: `${speaker.default_label} · ${speaker.segment_count} ${speaker.segment_count === 1 ? "fala" : "falas"} · ${formatClock(speaker.talk_time_sec)}` }),
    );
    if (first) {
      form.append(
        el("div", { className: "speaker-preview" }, [
          el("button", {
            className: "speaker-play",
            text: "Ouvir",
            icon: "tocar",
            attrs: {
              type: "button",
              "aria-label": `Ouvir ${speaker.default_label}`,
            },
            dataset: {
              playFrom: String(first.start_sec),
              speakerPlay: speaker.speaker_key,
              speakerLabel: speaker.default_label,
              requiresServer: "",
            },
          }),
          el("span", { className: "speaker-quote", text: first.text.split(/(?<=[.!?])\s+/, 1)[0] }),
        ]),
      );
    }
    form.append(
      el("input", {
        attrs: {
          id,
          type: "text",
          maxlength: "80",
          autocomplete: "off",
          required: true,
        },
        dataset: { speakerKey: speaker.speaker_key },
        props: { value: speaker.display_name || speaker.default_label },
      }),
    );
  });
  const status = el("p", { className: "field-hint", attrs: { role: "status", "aria-live": "polite" } });
  form.append(
    el("div", { className: "btn-row" }, el("button", {
      className: "btn-primary",
      text: "Salvar nomes",
      attrs: { type: "submit" },
      dataset: { requiresServer: "" },
      props: { disabled: true },
    })),
    offlineHint("speakers-offline-hint"),
    status,
  );
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const updates = [];
    let invalid = null;
    for (const input of form.querySelectorAll("input[data-speaker-key]")) {
      const name = input.value.replace(/\s+/g, " ").trim();
      input.removeAttribute("aria-invalid");
      if (name.length < 1 || name.length > 80) {
        input.setAttribute("aria-invalid", "true");
        invalid = invalid || input;
        continue;
      }
      updates.push({ speaker_key: input.dataset.speakerKey, display_name: name });
    }
    if (invalid) {
      status.textContent = "Cada participante precisa de um nome com 1 a 80 caracteres.";
      invalid.focus();
      return;
    }
    onRename(updates, { form, status });
  });
  return form;
}

// Tempo que toca o áudio (RF-10, CA-46.2). O botão some no PDF (`print.css` esconde `button`);
// o `<span class="print-only">` ao lado leva o mesmo tempo para o papel (CA-46.3). Quem toca
// é o único ouvinte de clique de app.js em `[data-play-from]`.
function timeLink(segment, { action = false } = {}) {
  const clock = formatClock(segment.start_sec);
  return [
    el("button", {
      className: "time-link",
      text: action ? `▶ ${clock}` : clock,
      attrs: { type: "button", "aria-label": `Ouvir a partir de ${clock}` },
      dataset: {
        playFrom: String(segment.start_sec),
        segmentAnchor: `trecho-${segment.seq_index + 1}`,
      },
    }),
    action ? null : el("span", { className: "print-only", text: clock }),
  ];
}

// Lugar do player no topo de `#apoio-transcricao`: app.js põe `player.element` antes da dica.
function audioPlayerSlot() {
  return el("div", { attrs: { id: "audio-player-slot" } }, [
    offlineHint("audio-player-offline-hint"),
  ]);
}

function transcriptSection(segments, speakers, { includeTranscript }) {
  const names = new Map(speakers.map((speaker) => [speaker.speaker_key, speakerName(speaker)]));
  const section = el("section", {
    className: includeTranscript ? "transcript" : "transcript is-hidden",
    attrs: { "aria-labelledby": "transcript-heading", id: "transcricao" },
    // Em tela o título é o do <summary> (DC-07.3); este só abre a transcrição no PDF.
  }, [el("h2", { className: "print-only", text: "Transcrição" })]);
  if (segments.length === 0) {
    section.append(el("p", { text: EMPTY_SECTION_PLACEHOLDER }));
    return section;
  }
  const list = el("ol", { className: "segment-list" });
  for (const segment of segments) {
    list.append(el("li", {
      className: "segment",
      attrs: { id: `trecho-${segment.seq_index + 1}`, tabindex: "-1" },
    }, [
      el("div", { className: "segment-head" }, [
        el("strong", { text: names.get(segment.speaker_key) || segment.speaker_name }),
        el("span", { className: "segment-time" }, [
          ...timeLink(segment),
          `–${formatClock(segment.end_sec)}`,
        ]),
      ]),
      el("p", { text: segment.text }),
    ]));
  }
  section.append(list);
  return section;
}

function supportCard(id, summary, content, { className = "card support-card screen-only", open = false } = {}) {
  summary.append(icon("seta"));
  const card = el("details", { className, attrs: { id }, props: { open } }, [summary, ...content]);
  // A seção do acordeão leva o nome do título que está no <summary> (DC-07.3).
  const heading = summary.querySelector("h2[id]");
  if (heading) {
    card.setAttribute("aria-labelledby", heading.id);
  }
  return card;
}

let currentHasAppModel = false;

export function setHasAppModel(value) {
  currentHasAppModel = Boolean(value);
}

// Tela da reunião em ordem real de DOM (RF-01, #38): cabeçalho compacto → ata (#entrega) →
// apoio com 3 acordeões fechados. Sem `order` em CSS: foco de teclado = ordem visual.
export function renderMeetingMain(
  container,
  detail,
  handlers,
  { editing = false, includeTranscript = false, health = null } = {},
) {
  clear(container);
  const { meeting } = detail;
  container.append(meetingHeader(meeting, { minutes: detail.minutes }));
  const deliveryNode = el("section", {
    className: "delivery-surface",
    attrs: { id: "entrega", "aria-label": "Ata da reunião" },
  });
  const connected = health ? health.minutes_provider !== "local_extractive" : null;
  if (meeting.status !== "completed") {
    const processingCard = renderProcessingCard(meeting, handlers);
    if (connected === false) {
      const exitHint = processingCard.querySelector("[data-processing-exit-hint]");
      if (exitHint) {
        exitHint.textContent = "Você pode fechar esta tela; o processamento continua no PC e a transcrição aparece no Histórico.";
      }
    }
    container.append(processingCard);
    // D14.5: se o reprocessamento falhou mas já havia ata, mostra também a ata (sem gerar).
    if (meeting.status === "failed" && detail.minutes) {
      renderDelivery(deliveryNode, detail, handlers, { editing, includeTranscript, health });
      container.append(deliveryNode);
    }
    return;
  }

  renderDelivery(deliveryNode, detail, handlers, { editing, includeTranscript, health });

  const speakerCount = detail.speakers.length;
  const segmentCount = detail.segments.length;
  const advanced = [reprocessWithEngine(meeting, handlers, { health })];
  // Dica offline no topo do acordeão: vale para reprocessar, gerar a ata e excluir (#43).
  advanced.unshift(offlineHint("advanced-offline-hint"));
  if (detail.minutes) {
    advanced.push(el("section", { attrs: { "aria-labelledby": "regenerate-heading" } }, [
      el("h3", { text: "Gerar a ata de novo", attrs: { id: "regenerate-heading" } }),
      el("p", {
        text: connected === false ? REGENERATE_DESCRIPTION_NO_AI : REGENERATE_DESCRIPTION_WITH_AI,
      }),
      el("div", { className: "btn-row" }, [
        connected === false
          ? el("a", {
            className: "button-link",
            attrs: { href: "#/configuracoes" },
            text: CONNECT_AI_LABEL,
          })
          : el("button", {
            text: REGENERATE_BUTTON_LABEL,
            attrs: { type: "button" },
            dataset: { requiresServer: "" },
            on: { click: (event) => handlers.onRegenerate(event.currentTarget) },
          }),
      ]),
    ]));
  }
  advanced.push(el("div", { className: "danger-footer" }, [
    el("span", { className: "field-hint", text: "Apaga áudio, transcrição e ata do PC, sem lixeira." }),
    el("button", {
      className: "btn-tertiary-danger", icon: "lixeira",
      text: "Excluir definitivamente",
      attrs: { type: "button" },
      dataset: { requiresServer: "" },
      on: { click: (event) => handlers.onDelete(meeting, event.currentTarget) },
    }),
  ]));

  container.append(
    deliveryNode,
    el("div", { className: "support-section" }, [
      // Título de cada acordeão no <summary>, sem repetir dentro (DC-07.3).
      supportCard("apoio-participantes", el("summary", {}, el("h2", {
        text: `Participantes (${speakerCount}) · Renomear falantes`,
        attrs: { id: "speakers-heading", tabindex: "-1" },
      })), [speakersForm(detail.speakers, detail.segments, handlers)]),
      supportCard("apoio-transcricao", el("summary", { className: "screen-only" }, el("h2", {
        text: `Transcrição completa (${segmentCount} ${segmentCount === 1 ? "fala" : "falas"})`,
        attrs: { id: "transcript-heading" },
      })), [
        audioPlayerSlot(),
        transcriptSection(detail.segments, detail.speakers, { includeTranscript }),
      ], {
        className: includeTranscript ? "card support-card" : "card support-card print-exclude",
        open: Boolean(includeTranscript),
      }),
      supportCard("opcoes-avancadas-reuniao", el("summary", {}, el("h2", {
        text: "Opções avançadas da reunião",
        attrs: { id: "advanced-heading" },
      })), advanced),
    ]),
  );
}

// --- Ata: leitura ----------------------------------------------------------------------------

// Evidência que não aponta para uma fala desta reunião não vira botão nem texto.
function evidenceSegments(ids, segmentIndex) {
  return (ids || [])
    .map((id) => segmentIndex.get(id))
    .filter((segment) => segment !== undefined)
    .sort((a, b) => a.seq_index - b.seq_index);
}

// Evidência da ata: "(em 01:05, 02:10)", cada tempo toca a fala (CA-46.2).
function evidenceNote(ids, segmentIndex) {
  const found = evidenceSegments(ids, segmentIndex);
  if (found.length === 0) {
    return null;
  }
  const parts = [" (em "];
  found.forEach((segment, position) => {
    if (position > 0) {
      parts.push(", ");
    }
    parts.push(...timeLink(segment));
  });
  parts.push(")");
  return el("span", { className: "evidence" }, parts);
}

function actionPrintSentence(item, owner, evidence) {
  return el("span", { className: "print-only" }, [
    item.action,
    ` — Responsável: ${owner}`,
    item.due_context ? ` — Prazo/contexto: ${item.due_context}` : null,
    evidence,
  ]);
}

function actionDueLine(due, segments) {
  const label = due || "Não informado";
  const trimmed = label.trimEnd();
  const match = trimmed.match(/\S+$/u);
  if (!segments.length || !match) {
    return el("span", { className: "minutes-action-due" }, `Prazo: ${label}`);
  }
  // O primeiro tempo acompanha a última palavra. Os demais seguem em grupos de dois.
  const firstCount = segments.length % 2 ? 1 : 2;
  const groups = [el("span", { className: "minutes-action-times" }, [
    match[0],
    ...segments.slice(0, firstCount).flatMap((segment) => timeLink(segment, { action: true })),
  ])];
  for (let index = firstCount; index < segments.length; index += 2) {
    groups.push(" ", el("span", { className: "minutes-action-times" },
      segments.slice(index, index + 2).flatMap((segment) => timeLink(segment, { action: true }))));
  }
  return el("span", { className: "minutes-action-due" }, [
    `Prazo: ${trimmed.slice(0, match.index)}`,
    ...groups,
  ]);
}

function minutesSection(title, content, { className = "" } = {}) {
  return el("section", { className }, [el("h3", { text: title }), ...content]);
}

function placeholder() {
  return el("p", { text: EMPTY_SECTION_PLACEHOLDER });
}

function minutesArticle(detail) {
  const { meeting, speakers, segments, minutes } = detail;
  const segmentIndex = new Map(segments.map((segment) => [segment.id, segment]));
  const names = new Map(speakers.map((speaker) => [speaker.speaker_key, speakerName(speaker)]));
  const article = el("article", { className: "minutes", attrs: { "aria-labelledby": "minutes-heading" } });
  // Em tela o título já está no cabeçalho compacto (#38, sem cabeçalho duplicado); no PDF ele abre a ata.
  article.append(el("h2", { className: "print-only", text: meeting.title || "Ata de reunião", attrs: { id: "minutes-heading" } }));
  if (minutes.is_edited) {
    article.append(el("p", { className: "edited-flag print-only", text: "Ata editada manualmente." }));
  }
  if (minutes.from_previous_transcript) {
    article.append(el("p", { className: "notice minutes-previous-transcript", text: MINUTES_FROM_PREVIOUS_TRANSCRIPT }));
  }
  // T2/T3 e T4 (§4.9): de onde veio a ata e, se veio de IA, o lembrete de conferir.
  if (isAiWrittenMinutes(minutes)) {
    article.append(el("p", { className: "field-hint minutes-check screen-only", text: MINUTES_CHECK_NOTICE }));
  }

  // Em tela, data/duração já estão no cabeçalho compacto e os participantes no acordeão de
  // apoio; no PDF (`.print-only`) a ata sai completa (RF-01, CA-38.4).
  article.append(minutesSection("Cabeçalho", [
    el("ul", {}, [
      el("li", { text: `Data e hora: ${formatDateTime(meeting.created_at)}` }),
      el("li", { text: `Duração: ${meeting.duration_sec === null ? EMPTY_SECTION_PLACEHOLDER : formatClock(meeting.duration_sec)}` }),
    ]),
  ], { className: "print-only" }));

  article.append(minutesSection("Participantes", speakers.length
    ? [el("ul", {}, speakers.map((speaker) => el("li", { text: speakerName(speaker) })))]
    : [placeholder()], { className: "print-only" }));

  article.append(minutesSection("Resumo executivo", [
    minutes.summary ? el("p", { text: minutes.summary }) : placeholder(),
  ]));

  article.append(minutesSection("Tópicos e decisões", minutes.topics_and_decisions.length
    ? [el("ul", {}, minutes.topics_and_decisions.map((item) => el("li", {}, [
      item.text,
      evidenceNote(item.evidence_segment_ids, segmentIndex),
    ])))]
    : [placeholder()]));

  article.append(minutesSection("Ações e próximos passos", minutes.action_items.length
    ? [el("ul", {}, minutes.action_items.map((item) => {
      const owner = item.owner_speaker_key && names.has(item.owner_speaker_key)
        ? names.get(item.owner_speaker_key)
        : item.owner_label || DEFAULT_OWNER_LABEL;
      return el("li", {}, [
        el("div", { className: "minutes-action screen-only" }, [
          el("span", { className: "minutes-action-task", text: item.action }),
          el("span", { text: `Responsável: ${owner}` }),
          actionDueLine(item.due_context, evidenceSegments(item.evidence_segment_ids, segmentIndex)),
        ]),
        actionPrintSentence(item, owner, evidenceNote(item.evidence_segment_ids, segmentIndex)),
      ]);
    }))]
    : [placeholder()]));

  return article;
}

// --- Ata: editor manual (RF-08) ---------------------------------------------------------------

function topicRow(item, index) {
  const id = `topic-${index}-${Math.random().toString(36).slice(2, 8)}`;
  const row = el("div", { className: "editor-row", dataset: { row: "topic" } });
  row.evidence = Array.isArray(item.evidence_segment_ids) ? [...item.evidence_segment_ids] : [];
  row.append(
    el("label", { attrs: { for: id }, text: "Tópico ou decisão" }),
    el("textarea", { attrs: { id, maxlength: "2000", rows: "3" }, props: { value: item.text || "" } }),
    el("div", { className: "btn-row" }, el("button", {
      text: "Remover tópico",
      attrs: { type: "button" },
      on: { click: () => removeRow(row) },
    })),
  );
  return row;
}

function actionRow(item, speakers) {
  const suffix = Math.random().toString(36).slice(2, 8);
  const row = el("div", { className: "editor-row", dataset: { row: "action" } });
  row.evidence = Array.isArray(item.evidence_segment_ids) ? [...item.evidence_segment_ids] : [];
  const owner = el("select", { attrs: { id: `action-owner-${suffix}` } }, [
    el("option", { text: DEFAULT_OWNER_LABEL, props: { value: "" } }),
    ...speakers.map((speaker) => el("option", { text: speakerName(speaker), props: { value: speaker.speaker_key } })),
  ]);
  owner.value = item.owner_speaker_key && speakers.some((s) => s.speaker_key === item.owner_speaker_key)
    ? item.owner_speaker_key
    : "";
  row.append(
    el("label", { attrs: { for: `action-text-${suffix}` }, text: "Ação" }),
    el("textarea", { attrs: { id: `action-text-${suffix}`, maxlength: "2000", rows: "2" }, props: { value: item.action || "" } }),
    el("label", { attrs: { for: owner.id }, text: "Responsável" }),
    owner,
    el("label", { attrs: { for: `action-due-${suffix}` }, text: "Prazo ou contexto (opcional)" }),
    el("input", { attrs: { id: `action-due-${suffix}`, type: "text", maxlength: "500", autocomplete: "off" }, props: { value: item.due_context || "" } }),
    el("div", { className: "btn-row" }, el("button", {
      text: "Remover ação",
      attrs: { type: "button" },
      on: { click: () => removeRow(row) },
    })),
  );
  return row;
}

function removeRow(row) {
  const fieldset = row.closest("fieldset");
  row.remove();
  const addButton = fieldset && fieldset.querySelector("[data-add]");
  if (addButton) {
    addButton.focus();
  }
}

function collectMinutes(form, speakers) {
  const names = new Map(speakers.map((speaker) => [speaker.speaker_key, speakerName(speaker)]));
  const title = form.querySelector("#edit-title").value.replace(/\s+/g, " ").trim();
  const summary = form.querySelector("#edit-summary").value.trim();
  const topics = [];
  for (const row of form.querySelectorAll('[data-row="topic"]')) {
    const text = row.querySelector("textarea").value.trim();
    if (text) {
      topics.push({ text, evidence_segment_ids: row.evidence || [] });
    }
  }
  const actions = [];
  for (const row of form.querySelectorAll('[data-row="action"]')) {
    const action = row.querySelector("textarea").value.trim();
    if (!action) {
      continue;
    }
    const ownerKey = row.querySelector("select").value || null;
    const due = row.querySelector('input[type="text"]').value.trim();
    actions.push({
      action,
      owner_speaker_key: ownerKey,
      owner_label: ownerKey ? names.get(ownerKey) || DEFAULT_OWNER_LABEL : DEFAULT_OWNER_LABEL,
      due_context: due || null,
      evidence_segment_ids: row.evidence || [],
    });
  }
  return { title, summary, topics_and_decisions: topics, action_items: actions };
}

function minutesEditor(detail, { onSaveMinutes, onCancelEdit }) {
  const { meeting, speakers, minutes } = detail;
  const form = el("form", { className: "minutes-editor", attrs: { novalidate: true, "aria-labelledby": "editor-heading" } });
  const topicsSet = el("fieldset", {}, [el("legend", { text: "Tópicos e decisões" })]);
  minutes.topics_and_decisions.forEach((item, index) => topicsSet.append(topicRow(item, index)));
  topicsSet.append(el("div", { className: "btn-row" }, el("button", {
    text: "Adicionar tópico",
    attrs: { type: "button", "data-add": "topic" },
    on: {
      click: (event) => {
        const row = topicRow({ text: "", evidence_segment_ids: [] }, topicsSet.children.length);
        event.currentTarget.parentElement.before(row);
        row.querySelector("textarea").focus();
      },
    },
  })));

  const actionsSet = el("fieldset", {}, [el("legend", { text: "Ações e próximos passos" })]);
  minutes.action_items.forEach((item) => actionsSet.append(actionRow(item, speakers)));
  actionsSet.append(el("div", { className: "btn-row" }, el("button", {
    text: "Adicionar ação",
    attrs: { type: "button", "data-add": "action" },
    on: {
      click: (event) => {
        const row = actionRow({ action: "", evidence_segment_ids: [] }, speakers);
        event.currentTarget.parentElement.before(row);
        row.querySelector("textarea").focus();
      },
    },
  })));

  const status = el("p", {
    className: "field-hint",
    attrs: { id: "editor-status", role: "status", "aria-live": "polite" },
  });
  form.append(
    el("h2", { text: "Editar ata", attrs: { id: "editor-heading", tabindex: "-1" } }),
    el("p", { text: "Corrija o texto gerado. Itens sem texto são descartados ao salvar. A ata editada fica marcada como manual." }),
    el("label", { attrs: { for: "edit-title" }, text: "Título da reunião" }),
    el("input", { attrs: { id: "edit-title", type: "text", maxlength: "200", required: true, autocomplete: "off" }, props: { value: meeting.title || "" } }),
    el("label", { attrs: { for: "edit-summary" }, text: "Resumo executivo" }),
    el("textarea", { attrs: { id: "edit-summary", maxlength: "20000", rows: "6" }, props: { value: minutes.summary || "" } }),
    topicsSet,
    actionsSet,
    // Barra fixa no rodapé da viewport (RF-03, #47): Salvar/Cancelar sempre ao alcance.
    el("div", { className: "editor-sticky-bar glass", attrs: { id: "editor-sticky-bar" } }, [
      el("div", { className: "btn-row" }, [
        el("button", {
          text: "Cancelar",
          attrs: { type: "button", id: "btn-cancel-edit" },
          on: { click: () => onCancelEdit() },
        }),
        el("button", {
          className: "btn-primary",
          text: "Salvar ata",
          attrs: { type: "submit", id: "btn-save-minutes" },
          dataset: { requiresServer: "" },
        }),
      ]),
      offlineHint("editor-offline-hint"),
      status,
    ]),
  );
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const payload = collectMinutes(form, speakers);
    const titleInput = form.querySelector("#edit-title");
    titleInput.removeAttribute("aria-invalid");
    if (!payload.title) {
      titleInput.setAttribute("aria-invalid", "true");
      status.textContent = "Informe um título para a reunião.";
      titleInput.focus();
      return;
    }
    onSaveMinutes(payload, { form, status });
  });
  return form;
}

// --- Ata: superfície de entrega + exportação (RF-09) -------------------------------------------

// No celular, "Compartilhar" é o destaque quando há menu nativo. No desktop e como
// alternativa no celular, "Copiar texto" assume o destaque primário (RF-17).
function deliveryActionsBar(detail, { includeTranscript }, handlers) {
  const canNativeShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  const status = el("p", { className: "field-hint", attrs: { role: "status", "aria-live": "polite" } });
  // Compartilhar, Copiar e Baixar chamam /export e travam offline; "Imprimir / PDF" fica livre.
  const exportButton = (label, action, className = "") => el("button", {
    className,
    text: label,
    icon: { share: "compartilhar", copy: "copiar" }[action],
    short: action === "copy" ? "Copiar" : undefined,
    attrs: { type: "button", "data-export-action": action },
    dataset: { requiresServer: action === "print" ? undefined : "" },
    on: { click: (event) => handlers.onExport(action, { status, button: event.currentTarget }) },
  });
  const checkbox = el("input", {
    attrs: { id: "include-transcript", type: "checkbox" },
    props: { checked: Boolean(includeTranscript) },
    on: { change: (event) => handlers.onToggleTranscript(event.currentTarget.checked) },
  });
  return el("div", {
    className: "delivery-actions-bar",
    attrs: { role: "group", "aria-label": "Ações da ata" },
    dataset: { nativeShare: canNativeShare },
  }, [
    el("div", { className: "btn-row" }, [
      exportButton("Compartilhar", "share", "delivery-share"),
      exportButton("Copiar texto", "copy", "btn-primary delivery-copy"),
      el("span", {
        className: "delivery-transcript-tag",
        text: "Com transcrição",
        attrs: { id: "delivery-transcript-tag" },
        props: { hidden: !includeTranscript },
      }),
      el("button", {
        text: "Editar ata", icon: "editar", short: "Editar",
        attrs: { type: "button" },
        on: { click: () => handlers.onEditMinutes() },
      }),
      el("details", { className: "delivery-more", attrs: { id: "delivery-more" } }, [
        el("summary", { text: "Mais", icon: "mais" }),
        el("div", { className: "delivery-more-options" }, [
          exportButton("Baixar arquivo de texto", "download"),
          exportButton("Imprimir / PDF", "print"),
          el("label", { className: "check-row", attrs: { for: "include-transcript" } }, [
            checkbox,
            el("span", { text: "Incluir a transcrição completa no envio, no arquivo e na impressão" }),
          ]),
        ]),
      ]),
    ]),
    offlineHint("delivery-offline-hint"),
    status,
  ]);
}

function renderDelivery(container, detail, handlers, { editing = false, includeTranscript = false, health = null, hasAppModel = currentHasAppModel } = {}) {
  clear(container);
  const { minutes, segments } = detail;
  if (!minutes) {
    const connected = health ? health.minutes_provider !== "local_extractive" : null;
    const skipReason = detail.minutes_skip_reason;
    const requestedProvider = detail.minutes_requested_provider;
    const status = el("p", { className: "field-hint", attrs: { role: "status", "aria-live": "polite" } });
    const message = skipReason && skipReason !== "ai_not_connected"
      ? minutesSkippedText(requestedProvider, skipReason, {
        modelUnavailable: detail.model_unavailable || null,
        hasAppModel,
      })
      : (connected === false ? NO_MINUTES_NO_AI_TEXT : NO_MINUTES_WITH_AI_TEXT);
    const buttons = [];
    if (connected === false) {
      buttons.push(el("a", {
        className: "btn-primary button-link",
        attrs: { href: "#/configuracoes" },
        text: CONNECT_AI_LABEL,
      }));
    } else {
      buttons.push(el("button", {
        className: "btn-primary",
        text: "Gerar ata",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => handlers.onRegenerate(event.currentTarget) },
      }));
    }
    if (Array.isArray(segments) && segments.length > 0) {
      buttons.push(
        el("button", {
          text: "Copiar transcrição",
          icon: "copiar",
          attrs: { type: "button", "data-export-action": "copy" },
          dataset: { requiresServer: "" },
          on: { click: (event) => handlers.onExport("copy", { status, button: event.currentTarget }) },
        }),
        el("button", {
          text: "Exportar transcrição",
          attrs: { type: "button", "data-export-action": "download" },
          dataset: { requiresServer: "" },
          on: { click: (event) => handlers.onExport("download", { status, button: event.currentTarget }) },
        }),
      );
    }
    const deliveryChildren = [
      el("h2", { text: "Transcrição pronta" }),
      el("p", { text: message }),
      el("div", { className: "btn-row screen-only" }, buttons),
    ];
    if (connected === false) {
      deliveryChildren.push(
        el("p", { className: "field-hint", text: NO_MINUTES_AFTER_CONNECT_HINT }),
      );
    }
    deliveryChildren.push(
      aiSendNoticeLine("ai-send-notice-delivery"),
      offlineHint("minutes-offline-hint"),
      status,
    );
    container.append(...deliveryChildren);
    return;
  }
  if (editing) {
    container.append(minutesEditor(detail, handlers));
    return;
  }
  container.append(
    deliveryActionsBar(detail, { includeTranscript }, handlers),
    minutesArticle(detail),
  );
}

// --- Arquivo escolhido e QR de pareamento ------------------------------------------------------

const fileSizeFormatter = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });

export function formatFileSize(bytes) {
  const value = Math.max(0, Number(bytes || 0));
  if (value >= 1024 * 1024) {
    return `${fileSizeFormatter.format(value / (1024 * 1024))} MB`;
  }
  if (value >= 1024) {
    return `${fileSizeFormatter.format(value / 1024)} KB`;
  }
  return `${fileSizeFormatter.format(value)} bytes`;
}

// QR do pareamento (RF-M03): SVG montado por createElementNS a partir do `qr_svg_path` do
// servidor — o atributo `d` é um valor de atributo, nunca marcação interpretada.
export function renderQrSvg(host, { size, path, label }) {
  clear(host);
  const svgNs = "http://www.w3.org/2000/svg";
  const dimension = Math.max(1, Number.parseInt(size, 10) || 1);
  const svg = document.createElementNS(svgNs, "svg");
  svg.setAttribute("class", "qr-svg");
  svg.setAttribute("viewBox", `0 0 ${dimension} ${dimension}`);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", label);
  svg.setAttribute("shape-rendering", "crispEdges");
  const shape = document.createElementNS(svgNs, "path");
  shape.setAttribute("d", String(path || ""));
  svg.append(shape);
  host.append(svg);
  return svg;
}

// --- Diálogos ---------------------------------------------------------------------------------

export function openDialog(dialog, { focus } = {}) {
  if (!dialog) {
    return;
  }
  if (!dialog.open) {
    // Só o corpo rola (DC-12): cada abertura começa do topo, como a rolagem do diálogo antes.
    for (const body of dialog.querySelectorAll(".dialog-body")) {
      body.scrollTop = 0;
    }
    if (typeof dialog.showModal === "function") {
      dialog.showModal();
    } else {
      dialog.setAttribute("open", "");
    }
  }
  if (focus) {
    focus.focus();
  }
}

export function closeDialog(dialog) {
  if (!dialog || !dialog.open) {
    return;
  }
  if (typeof dialog.close === "function") {
    dialog.close();
  } else {
    dialog.removeAttribute("open");
  }
}

// Botão de confirmar no estado do HTML: o diálogo é um só para todos os pedidos.
const CONFIRM_DEFAULT = { label: "Confirmar", icon: "ok" };

function resetConfirmButton(ok) {
  ok.classList.remove("btn-danger");
  ok.classList.add("btn-primary");
  setButtonLabel(ok, CONFIRM_DEFAULT.label, { icon: CONFIRM_DEFAULT.icon });
}

// `opener`: para onde o foco volta ao fechar. Sem ele, o elemento focado ao abrir; um toque
// pode não focar o botão (Safari no iPhone), então quem abre pelo botão o informa.
// `tone: "danger"` (só a exclusão definitiva, DC-19): confirmar vermelho com a lixeira. O foco
// inicial continua em "Cancelar", e todo fim (confirmar, cancelar, Esc, fechar) volta o botão ao
// primário com o ícone de ok antes de responder: o próximo pedido nunca herda o vermelho.
export function confirmWithDialog(dialog, { title, message, confirmLabel = "Confirmar", tone = "default", cancelLabel = "Cancelar", opener = null }) {
  // Já há um diálogo aberto: ele continua valendo e este pedido conta como não confirmado.
  if (dialog.open) {
    return Promise.resolve(false);
  }
  const returnTo = opener || document.activeElement;
  const titleNode = dialog.querySelector("[data-confirm-title]");
  const messageNode = dialog.querySelector("[data-confirm-message]");
  const ok = dialog.querySelector("[data-confirm-ok]");
  const cancel = dialog.querySelector("[data-confirm-cancel]");
  titleNode.textContent = title;
  messageNode.textContent = message;
  resetConfirmButton(ok);
  if (tone === "danger") {
    ok.classList.replace("btn-primary", "btn-danger");
    setButtonLabel(ok, confirmLabel, { icon: "lixeira" });
  } else {
    setButtonLabel(ok, confirmLabel);
  }
  setButtonLabel(cancel, cancelLabel);

  return new Promise((resolve) => {
    let settled = false;
    const finish = (value) => {
      if (settled) {
        return;
      }
      settled = true;
      ok.removeEventListener("click", onOk);
      cancel.removeEventListener("click", onCancel);
      dialog.removeEventListener("cancel", onEscape);
      dialog.removeEventListener("close", onClose);
      closeDialog(dialog);
      resetConfirmButton(ok);
      if (returnTo && typeof returnTo.focus === "function" && returnTo.isConnected) {
        returnTo.focus();
      }
      resolve(value);
    };
    const onOk = () => finish(true);
    const onCancel = () => finish(false);
    const onEscape = (event) => {
      event.preventDefault();
      finish(false);
    };
    // `close` chega numa tarefa depois do `close()`: se um diálogo anterior acabou de fechar e
    // este já abriu (gerar de novo → 409 → diálogo forte), o evento atrasado não é deste.
    const onClose = () => {
      if (!dialog.open) {
        finish(false);
      }
    };
    ok.addEventListener("click", onOk);
    cancel.addEventListener("click", onCancel);
    dialog.addEventListener("cancel", onEscape);
    dialog.addEventListener("close", onClose);
    openDialog(dialog, { focus: cancel });
  });
}
