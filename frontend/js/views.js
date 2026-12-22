// Renderização da interface do cras.atas.
// Regra de segurança: todo conteúdo vindo do servidor entra no DOM apenas por
// createElement + textContent/append; nenhuma string vira marcação.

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

// Motores de transcrição locais (RF-01/RF-04). Ordem igual a `health.asr_providers`.
export const ASR_PROVIDERS = ["faster_whisper", "cohere_transcribe"];
export const DEFAULT_ASR_PROVIDER = "faster_whisper";
const ASR_PROVIDER_LABELS = {
  faster_whisper: "faster-whisper (padrão local)",
  cohere_transcribe: "Cohere Transcribe 2 Nano (450M · PT-BR)",
};
const COHERE_DOWNLOAD_SIZE_MB = 340;
const PREPARING_MODEL_HINT = "Primeiro uso do Cohere: baixando o modelo (~340 MB) para o PC. Acontece uma única vez; depois tudo roda 100% local.";

const dateTimeFormatter = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
});

const SOURCE_LABELS = {
  recording: "Gravada no navegador",
  upload: "Arquivo importado",
};

export function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  const { className, text, attrs, dataset, props, on } = options;
  if (className) {
    node.className = className;
  }
  if (text !== undefined && text !== null) {
    node.textContent = String(text);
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

export function asrProviderLabel(provider) {
  if (!provider) {
    return ASR_PROVIDER_LABELS[DEFAULT_ASR_PROVIDER];
  }
  return ASR_PROVIDER_LABELS[provider] || String(provider);
}

function asrProviderStatus(provider, health) {
  const list = health && Array.isArray(health.asr_providers) ? health.asr_providers : [];
  return list.find((item) => item && item.id === provider) || null;
}

// Dica curta exibida sob cada seletor de motor, com o estado real informado por /health.
export function asrProviderHint(provider, health) {
  const status = asrProviderStatus(provider, health);
  if (provider === "cohere_transcribe") {
    const size = Number((status && status.download_size_mb) || COHERE_DOWNLOAD_SIZE_MB);
    if (status && status.ready) {
      return "Pronto no PC · 100% local, sem internet. Otimizado para português.";
    }
    return `Baixa ~${size} MB no primeiro uso — 100% local após o download. A primeira reunião passa pela etapa “Preparando modelo de transcrição”.`;
  }
  if (status && !status.ready) {
    return "Indisponível neste PC no momento.";
  }
  return "Pronto no PC · 100% local. Motor padrão, recomendado para a maioria das reuniões.";
}

function statusLabel(meeting) {
  if (meeting.status === "completed") {
    return "Ata pronta";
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

// Disponibilidade de cada motor local (sem caminhos do PC: só rótulo, modelo e estado).
function asrAvailabilityRows(health) {
  const list = Array.isArray(health.asr_providers) ? health.asr_providers : [];
  return list.filter((item) => item && isAsrProvider(item.id)).map((item) => {
    const size = Number(item.download_size_mb || COHERE_DOWNLOAD_SIZE_MB);
    const availability = item.ready
      ? "Pronto no PC, 100% local"
      : `Sob demanda: baixa ~${size} MB no primeiro uso, depois 100% local`;
    return [
      `Motor: ${asrProviderLabel(item.id)}`,
      `${availability}${item.is_default ? " · padrão do servidor" : ""}`,
    ];
  });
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
    ["Processamento", health.external_llm_active
      ? "Ata gerada por um serviço de IA externo configurado no PC (opt-in ativo)"
      : "100% local no seu PC"],
    ["Gerador da ata", health.minutes_provider === "local_extractive"
      ? "Local extrativo (sem internet)"
      : "Serviço compatível com OpenAI configurado no PC"],
    ["Motor de transcrição padrão", `${asrProviderLabel(defaultAsrProvider(health))} · modelo ${health.asr_model}`],
    ...asrAvailabilityRows(health),
    ["Separação de vozes", health.diarization_ready ? "Disponível" : "Indisponível neste PC"],
    ["Acesso", health.auth_required
      ? (paired ? "Protegido por código de pareamento (aparelho pareado)" : "Protegido por código de pareamento")
      : "Aberto na rede privada configurada"],
    ["Espaço livre no PC", `${Number(health.disk_free_mb || 0).toLocaleString("pt-BR")} MB`],
    ["Versão", health.version],
  ];
  for (const [term, value] of rows) {
    dl.append(el("dt", { text: term }), el("dd", { text: value }));
  }
}

// --- Histórico ------------------------------------------------------------------------------

export function renderHistoryItem(meeting, { onDelete }) {
  const meta = [
    formatDateTime(meeting.created_at),
    formatDuration(meeting.duration_sec),
    statusLabel(meeting),
  ].join(" · ");
  const item = el("li", { className: "history-item", dataset: { meetingId: meeting.id } }, [
    el("a", {
      className: "history-link",
      attrs: { href: `#/reuniao/${encodeURIComponent(meeting.id)}` },
    }, [
      el("strong", { text: meeting.title || "Reunião sem título" }),
      el("span", { className: "history-meta", text: meta }),
    ]),
    // Ação destrutiva rebaixada (#44): terciária, à direita, com o mesmo diálogo de confirmação.
    el("button", {
      className: "btn-tertiary-danger",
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
  for (const meeting of items) {
    listNode.append(renderHistoryItem(meeting, { onDelete }));
  }
}

// --- Reunião: processamento -----------------------------------------------------------------

function stageHintText(status) {
  return status === "preparing_model" ? PREPARING_MODEL_HINT : "";
}

export function renderProcessingCard(meeting, { onReprocess, onDelete }) {
  const failed = meeting.status === "failed";
  const cohereFailed = failed && meeting.asr_provider === "cohere_transcribe";
  const pct = Math.max(0, Math.min(100, Number(meeting.progress_pct || 0)));
  const card = el("div", { className: "card", attrs: { id: "processamento" } }, [
    el("h2", { text: failed ? "O processamento falhou" : "Processando a reunião" }),
  ]);
  if (failed) {
    card.append(
      el("p", { className: "notice is-error", attrs: { role: "alert" }, text: meeting.error_message || "Não foi possível processar este áudio." }),
      el("p", {
        text: cohereFailed
          ? "O áudio original continua guardado no PC. Processe agora com o faster-whisper, que já está pronto no PC, ou tente o Cohere de novo."
          : "O áudio original continua guardado no PC. Você pode tentar processar de novo.",
      }),
    );
  } else {
    const hint = stageHintText(meeting.status);
    card.append(
      el("p", {
        attrs: { role: "status", "aria-live": "polite", "aria-atomic": "true" },
        dataset: { stage: "" },
        text: `${meeting.stage_label || "Na fila"} · ${pct}%`,
      }),
      el("progress", {
        attrs: { max: "100", value: String(pct), "aria-label": "Progresso do processamento" },
      }),
      el("p", {
        className: "field-hint",
        dataset: { stageHint: "" },
        attrs: { hidden: !hint },
        text: hint,
      }),
      el("p", {
        className: "field-hint",
        text: "Você pode fechar esta tela; o processamento continua no PC e a ata aparece no Histórico.",
      }),
    );
  }
  const actions = el("div", { className: "btn-row" });
  if (cohereFailed) {
    // Fallback 1-clique (RF-05): o motor padrão já está no PC e reaproveita o áudio preservado.
    actions.append(
      el("button", {
        className: "btn-primary",
        text: "Processar com faster-whisper (padrão)",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => onReprocess(meeting, event.currentTarget, { asrProvider: "faster_whisper" }) },
      }),
      el("button", {
        text: "Tentar novamente com Cohere",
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
  }
  // Ação útil primeiro; a exclusão fica rebaixada num rodapé separado (#44).
  actions.append(el("a", {
    className: "button-link",
    text: "Voltar ao histórico",
    attrs: { href: "#/historico" },
  }));
  card.append(
    actions,
    el("div", { className: "danger-footer" }, el("button", {
      className: "btn-tertiary-danger",
      text: "Excluir definitivamente",
      attrs: { type: "button" },
      dataset: { requiresServer: "" },
      on: { click: (event) => onDelete(meeting, event.currentTarget) },
    })),
  );
  return card;
}

export function updateProcessingCard(card, status) {
  if (!card) {
    return;
  }
  const pct = Math.max(0, Math.min(100, Number(status.progress_pct || 0)));
  const stage = card.querySelector("[data-stage]");
  if (stage) {
    stage.textContent = `${status.stage_label || "Na fila"} · ${pct}%`;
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
}

// --- Reunião: cabeçalho, falantes e transcrição -----------------------------------------------

function meetingHeader(meeting) {
  const consent = meeting.consent_confirmed_at
    ? `Gravação presencial · aviso confirmado em ${formatDateTime(meeting.consent_confirmed_at)}`
    : SOURCE_LABELS[meeting.source_type] || "Arquivo importado";
  return el("header", { className: "screen-only" }, [
    el("h2", { text: meeting.title || "Reunião sem título", attrs: { tabindex: "-1", "data-meeting-title": "" } }),
    el("dl", { className: "meta-list" }, [
      el("dt", { text: "Data" }),
      el("dd", {}, el("time", { attrs: { datetime: meeting.created_at }, text: formatDateTime(meeting.created_at) })),
      el("dt", { text: "Duração" }),
      el("dd", { text: formatDuration(meeting.duration_sec) }),
      el("dt", { text: "Origem" }),
      el("dd", { text: consent }),
      el("dt", { text: "Motor de transcrição" }),
      el("dd", { text: asrProviderLabel(meeting.asr_provider) }),
    ]),
  ]);
}

// Motor pronto no PC (sem download). Sem /health, só o motor padrão é considerado pronto.
function isAsrProviderReady(provider, health) {
  const status = asrProviderStatus(provider, health);
  if (status) {
    return Boolean(status.ready);
  }
  return provider === DEFAULT_ASR_PROVIDER;
}

// Padrão seguro (#42): mantém o motor desta ata se estiver pronto; senão, o padrão local.
// Nunca pré-seleciona um motor que dispararia download de ~340 MB sem a pessoa escolher.
export function safeReprocessProvider(meeting, health) {
  const current = isAsrProvider(meeting.asr_provider) ? meeting.asr_provider : DEFAULT_ASR_PROVIDER;
  return isAsrProviderReady(current, health) ? current : DEFAULT_ASR_PROVIDER;
}

function reprocessButtonLabel(provider, health) {
  if (isAsrProviderReady(provider, health)) {
    return "Reprocessar com este motor";
  }
  const status = asrProviderStatus(provider, health);
  const size = Number((status && status.download_size_mb) || COHERE_DOWNLOAD_SIZE_MB);
  return size === COHERE_DOWNLOAD_SIZE_MB ? "Baixar ~340 MB e reprocessar" : `Baixar ~${size} MB e reprocessar`;
}

// Reunião concluída: reprocessar o áudio preservado com o motor local escolhido (RF-05).
function reprocessWithEngine(meeting, { onReprocess }, { health = null } = {}) {
  const current = isAsrProvider(meeting.asr_provider) ? meeting.asr_provider : DEFAULT_ASR_PROVIDER;
  const preselected = safeReprocessProvider(meeting, health);
  const hint = el("p", {
    className: "field-hint",
    attrs: { id: "reprocess-asr-hint", "aria-live": "polite" },
    text: asrProviderHint(preselected, health),
  });
  const button = el("button", {
    className: "btn-primary",
    text: reprocessButtonLabel(preselected, health),
    attrs: { type: "button" },
    dataset: { requiresServer: "" },
  });
  const select = el("select", {
    attrs: { id: "reprocess-asr-provider", "aria-describedby": "reprocess-asr-hint" },
    on: {
      change: (event) => {
        hint.textContent = asrProviderHint(event.currentTarget.value, health);
        button.textContent = reprocessButtonLabel(event.currentTarget.value, health);
      },
    },
  }, ASR_PROVIDERS.map((provider) => el("option", {
    text: provider === current ? `${asrProviderLabel(provider)} · usado nesta ata` : asrProviderLabel(provider),
    props: { value: provider },
  })));
  select.value = preselected;
  button.addEventListener("click", (event) => onReprocess(meeting, event.currentTarget, {
    asrProvider: select.value,
    confirmIfEdited: true,
  }));
  return el("section", { attrs: { id: "reprocessar-motor", "aria-labelledby": "reprocess-heading" } }, [
    el("h3", { text: "Reprocessar com outro motor de transcrição", attrs: { id: "reprocess-heading" } }),
    el("p", { text: "Refaz a transcrição, a separação de vozes e a ata a partir do áudio guardado no PC. A ata atual é substituída." }),
    el("label", { attrs: { for: "reprocess-asr-provider" }, text: "Motor de transcrição" }),
    select,
    hint,
    el("div", { className: "btn-row" }, button),
  ]);
}

function speakersForm(speakers, { onRename }) {
  const form = el("form", { attrs: { novalidate: true, "aria-labelledby": "speakers-heading" } });
  form.append(
    el("p", { text: "Troque “Falante 1”, “Falante 2”… pelo nome ou função. A troca vale para toda a transcrição e para a ata." }),
  );
  if (speakers.length === 0) {
    form.append(el("p", { text: EMPTY_SECTION_PLACEHOLDER }));
    return form;
  }
  speakers.forEach((speaker, index) => {
    const id = `speaker-name-${index}`;
    form.append(
      el("label", { attrs: { for: id }, text: `${speaker.default_label} · ${speaker.segment_count} ${speaker.segment_count === 1 ? "fala" : "falas"} · ${formatClock(speaker.talk_time_sec)}` }),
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
    })),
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

function transcriptSection(segments, speakers, { includeTranscript }) {
  const names = new Map(speakers.map((speaker) => [speaker.speaker_key, speakerName(speaker)]));
  const section = el("section", {
    className: includeTranscript ? "transcript" : "transcript is-hidden",
    attrs: { "aria-labelledby": "transcript-heading", id: "transcricao" },
  }, [el("h2", { className: "print-only", text: "Transcrição", attrs: { id: "transcript-heading" } })]);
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
        el("span", { text: `${formatClock(segment.start_sec)}–${formatClock(segment.end_sec)}` }),
        el("span", { text: `trecho ${segment.seq_index + 1}` }),
      ]),
      el("p", { text: segment.text }),
    ]));
  }
  section.append(list);
  return section;
}

// Reunião em processamento ou com falha: cabeçalho + cartão de progresso. Reunião concluída
// não usa este bloco (o entregável vem primeiro em `renderDelivery`, sem cabeçalho duplicado).
export function renderMeetingMain(container, detail, handlers) {
  clear(container);
  const { meeting } = detail;
  if (meeting.status === "completed") {
    container.hidden = true;
    return;
  }
  container.hidden = false;
  container.append(meetingHeader(meeting), renderProcessingCard(meeting, handlers));
}

// Painel recolhível; o estado aberto/fechado sobrevive às re-renderizações via `openPanels`.
function supportCard(key, summaryText, summaryId, content, { openPanels, screenOnly = true }) {
  const details = el("details", {
    className: screenOnly ? "card support-card screen-only" : "card support-card",
    dataset: { panel: key },
    props: { open: Boolean(openPanels && openPanels.has(key)) },
  }, [el("summary", { text: summaryText, attrs: { id: summaryId } }), ...content]);
  details.addEventListener("toggle", () => {
    if (!openPanels) {
      return;
    }
    if (details.open) {
      openPanels.add(key);
    } else {
      openPanels.delete(key);
    }
  });
  return details;
}

// Apoio da reunião concluída (#38): Participantes, Transcrição e Opções, depois da ata.
export function renderMeetingSupport(container, detail, handlers, {
  includeTranscript = false,
  health = null,
  openPanels = null,
  editing = false,
} = {}) {
  clear(container);
  const { meeting, minutes } = detail;
  if (meeting.status !== "completed" || editing) {
    container.hidden = true;
    return;
  }
  container.hidden = false;
  const options = [reprocessWithEngine(meeting, handlers, { health })];
  if (minutes) {
    options.push(el("section", { attrs: { "aria-labelledby": "regenerate-heading" } }, [
      el("h3", { text: "Gerar ata novamente", attrs: { id: "regenerate-heading" } }),
      el("p", { text: "Cria uma nova ata a partir da transcrição atual, sem refazer a transcrição." }),
      el("div", { className: "btn-row" }, el("button", {
        text: "Gerar ata novamente",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => handlers.onRegenerate(event.currentTarget) },
      })),
    ]));
  }
  options.push(el("div", { className: "danger-footer" }, el("button", {
    className: "btn-tertiary-danger",
    text: "Excluir definitivamente",
    attrs: { type: "button" },
    dataset: { requiresServer: "" },
    on: { click: (event) => handlers.onDelete(meeting, event.currentTarget) },
  })));

  container.append(
    el("h2", { className: "visually-hidden", text: "Detalhes da reunião" }),
    supportCard("participantes", "Participantes", "speakers-heading", [speakersForm(detail.speakers, handlers)], { openPanels }),
    supportCard("transcricao", "Transcrição", "transcript-summary", [
      transcriptSection(detail.segments, detail.speakers, { includeTranscript }),
    ], { openPanels, screenOnly: false }),
    supportCard("opcoes", "Opções da reunião", "options-summary", options, { openPanels }),
  );
}

// --- Ata: leitura ----------------------------------------------------------------------------

function evidenceNote(ids, segmentIndex) {
  const numbers = (ids || [])
    .map((id) => segmentIndex.get(id))
    .filter((value) => value !== undefined)
    .sort((a, b) => a - b);
  if (numbers.length === 0) {
    return null;
  }
  const label = numbers.length === 1 ? "trecho" : "trechos";
  return el("span", { className: "evidence", text: ` (${label} ${numbers.join(", ")})` });
}

function minutesSection(title, content, { className } = {}) {
  return el("section", { className }, [el("h3", { text: title }), ...content]);
}

function placeholder() {
  return el("p", { text: EMPTY_SECTION_PLACEHOLDER });
}

function originLabel(meeting) {
  return meeting.consent_confirmed_at
    ? "Gravação presencial com aviso confirmado"
    : SOURCE_LABELS[meeting.source_type] || "Arquivo importado";
}

// Topo do entregável: selo, título e metadados compactos (na tela, uma linha "data · duração ·
// origem"; na impressão, a seção "Cabeçalho" da ata com rótulos — ver print.css).
function deliveryHead(meeting, { title, badge = "Ata pronta" }) {
  return [
    el("div", { className: "delivery-head" }, [
      badge ? el("span", { className: "meeting-ready-badge", text: badge }) : null,
      el("h2", { text: title, attrs: { id: "minutes-heading", tabindex: "-1", "data-meeting-title": "" } }),
    ]),
    el("h3", { className: "print-only", text: "Cabeçalho" }),
    el("dl", { className: "meeting-meta-compact", attrs: { "aria-label": "Dados da reunião" } }, [
      el("dt", { text: "Data e hora" }),
      el("dd", {}, el("time", { attrs: { datetime: meeting.created_at }, text: formatDateTime(meeting.created_at) })),
      el("dt", { text: "Duração" }),
      el("dd", { text: formatDuration(meeting.duration_sec) }),
      el("dt", { text: "Origem" }),
      el("dd", { text: originLabel(meeting) }),
    ]),
  ];
}

function minutesArticle(detail) {
  const { speakers, segments, minutes } = detail;
  const segmentIndex = new Map(segments.map((segment) => [segment.id, segment.seq_index + 1]));
  const names = new Map(speakers.map((speaker) => [speaker.speaker_key, speakerName(speaker)]));
  const article = el("article", { className: "minutes", attrs: { "aria-labelledby": "minutes-heading" } });
  if (minutes.is_edited) {
    article.append(el("p", { className: "edited-flag", text: "Ata editada manualmente." }));
  }

  // Na tela, Participantes fica no apoio (editável); a ata impressa mantém as 5 seções.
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
        item.action,
        ` — Responsável: ${owner}`,
        item.due_context ? ` — Prazo/contexto: ${item.due_context}` : null,
        evidenceNote(item.evidence_segment_ids, segmentIndex),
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

  const status = el("p", { className: "field-hint", attrs: { role: "status", "aria-live": "polite" } });
  form.append(
    el("h2", { text: "Editar ata", attrs: { id: "editor-heading", tabindex: "-1" } }),
    el("p", { text: "Corrija o texto gerado. Itens sem texto são descartados ao salvar. A ata editada fica marcada como manual." }),
    el("label", { attrs: { for: "edit-title" }, text: "Título da reunião" }),
    el("input", { attrs: { id: "edit-title", type: "text", maxlength: "200", required: true, autocomplete: "off" }, props: { value: meeting.title || "" } }),
    el("label", { attrs: { for: "edit-summary" }, text: "Resumo executivo" }),
    el("textarea", { attrs: { id: "edit-summary", maxlength: "20000", rows: "6" }, props: { value: minutes.summary || "" } }),
    topicsSet,
    actionsSet,
    status,
    // Barra sticky (#47): salvar/cancelar sempre ao alcance enquanto rola um editor longo.
    el("div", { className: "editor-sticky-bar", attrs: { id: "editor-sticky-bar", role: "group", "aria-label": "Salvar ou cancelar a edição" } }, [
      el("button", { text: "Cancelar edição", attrs: { type: "button" }, on: { click: () => onCancelEdit() } }),
      el("button", {
        className: "btn-primary",
        text: "Salvar ata",
        attrs: { type: "submit" },
        dataset: { requiresServer: "" },
      }),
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

// "Compartilhar" vira a ação primária quando o aparelho tem a folha nativa (Web Share) ou é
// uma tela de celular; no desktop sem Web Share, "Copiar texto" segue como primária (#45).
export function prefersNativeShare() {
  const hasShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  const narrow = typeof window !== "undefined" && typeof window.matchMedia === "function"
    && window.matchMedia("(max-width: 640px)").matches;
  return hasShare || narrow;
}

function deliveryActionsBar(handlers) {
  const status = el("p", {
    className: "field-hint delivery-status",
    attrs: { id: "delivery-status", role: "status", "aria-live": "polite" },
  });
  const exportButton = (label, action, { primary = false, server = true } = {}) => el("button", {
    className: primary ? "btn-primary" : "",
    text: label,
    attrs: { type: "button" },
    dataset: { requiresServer: server ? "" : undefined, action },
    on: { click: (event) => handlers.onExport(action, { status, button: event.currentTarget }) },
  });
  const shareFirst = prefersNativeShare();
  const share = exportButton("Compartilhar", "share", { primary: shareFirst });
  const copy = exportButton("Copiar texto", "copy", { primary: !shareFirst });
  const edit = el("button", {
    text: "Editar ata",
    attrs: { type: "button" },
    on: { click: () => handlers.onEditMinutes() },
  });
  return el("div", {
    className: "delivery-actions-bar screen-only",
    attrs: { role: "group", "aria-label": "Ações da ata" },
  }, [
    ...(shareFirst ? [share, copy] : [copy, share]),
    edit,
    exportButton("Baixar arquivo de texto", "download"),
    exportButton("Imprimir ou salvar PDF", "print", { server: false }),
    status,
  ]);
}

function includeTranscriptRow({ includeTranscript }, handlers) {
  const checkbox = el("input", {
    attrs: { id: "include-transcript", type: "checkbox" },
    props: { checked: Boolean(includeTranscript) },
    on: { change: (event) => handlers.onToggleTranscript(event.currentTarget.checked) },
  });
  return el("label", { className: "check-row screen-only", attrs: { for: "include-transcript" } }, [
    checkbox,
    el("span", { text: "Incluir a transcrição completa no texto, no arquivo e na impressão" }),
  ]);
}

// Superfície de entrega (#38): selo + título + meta, barra sticky de ações, Resumo/Tópicos/Ações
// e a opção de transcrição — nesta ordem real do DOM (foco WCAG 2.4.3), antes do apoio.
export function renderDelivery(container, detail, handlers, { editing = false, includeTranscript = false } = {}) {
  clear(container);
  const { meeting, minutes } = detail;
  if (meeting.status !== "completed") {
    container.hidden = true;
    return;
  }
  container.hidden = false;
  if (!minutes) {
    container.append(
      ...deliveryHead(meeting, { title: meeting.title || "Reunião sem título", badge: "Ata indisponível" }),
      el("p", { text: "A transcrição está pronta, mas a ata ainda não foi gerada." }),
      el("div", { className: "btn-row screen-only" }, el("button", {
        className: "btn-primary",
        text: "Gerar ata",
        attrs: { type: "button" },
        dataset: { requiresServer: "" },
        on: { click: (event) => handlers.onRegenerate(event.currentTarget) },
      })),
    );
    return;
  }
  if (editing) {
    container.append(minutesEditor(detail, handlers));
    return;
  }
  container.append(
    ...deliveryHead(meeting, { title: meeting.title || "Ata de reunião" }),
    deliveryActionsBar(handlers),
    minutesArticle(detail),
    includeTranscriptRow({ includeTranscript }, handlers),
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

export function confirmWithDialog(dialog, { title, message, confirmLabel = "Confirmar", cancelLabel = "Cancelar" }) {
  const opener = document.activeElement;
  const titleNode = dialog.querySelector("[data-confirm-title]");
  const messageNode = dialog.querySelector("[data-confirm-message]");
  const ok = dialog.querySelector("[data-confirm-ok]");
  const cancel = dialog.querySelector("[data-confirm-cancel]");
  titleNode.textContent = title;
  messageNode.textContent = message;
  ok.textContent = confirmLabel;
  cancel.textContent = cancelLabel;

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
      if (opener && typeof opener.focus === "function" && opener.isConnected) {
        opener.focus();
      }
      resolve(value);
    };
    const onOk = () => finish(true);
    const onCancel = () => finish(false);
    const onEscape = (event) => {
      event.preventDefault();
      finish(false);
    };
    const onClose = () => finish(false);
    ok.addEventListener("click", onOk);
    cancel.addEventListener("click", onCancel);
    dialog.addEventListener("cancel", onEscape);
    dialog.addEventListener("close", onClose);
    openDialog(dialog, { focus: cancel });
  });
}
