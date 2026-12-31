// Aba Ajustes, seção "Ata com IA" (RF-02 a RF-05, RF-11; plan.md §4.9). A rota é
// `configuracoes`; o nome na tela vem de ai-text.js. Texto sempre por textContent.

import * as api from "./api.js";
import { closeDialog, el, formatDateTime, openDialog } from "./views.js";
import {
  AI_CONSENT_VERSION,
  AI_EXPERIMENTAL_CONSENT_VERSION,
  AI_EXPERIMENTAL_LABEL,
  AI_EXPERIMENTAL_SENTENCE,
  AI_NOT_EVALUATED_TEXT,
  AI_NOTICE_NOT_NOW,
  AI_NOTICE_TRAINING_CHECK,
  AI_NOTICE_TURN_ON,
  AI_PROVIDER_ORDER,
  AI_PROVIDERS,
  AI_SETTINGS_TEXT as T,
  aiClaudeLoginErrorText,
  aiExperimentalNoticeItems,
  aiHttpErrorText,
  aiLoginErrorText,
  aiModelUnavailableText,
  aiNoticeItems,
  aiNoticeTitle,
  aiStatusText,
} from "./ai-text.js";

const AVAILABILITIES = Object.freeze(["ready", "experimental", "not_evaluated"]);
// D11: únicos motivos que a tela reconhece; qualquer outro vira `null` e cai em `pcOnly`.
const BLOCKED_REASONS = Object.freeze([
  "remote_disabled",
  "pairing_required",
  "public_access",
  "https_required",
  "cross_origin",
]);
const LOCAL_HOSTNAMES = Object.freeze(["127.0.0.1", "localhost", "[::1]"]);
// D12: só o endereço oficial exato ganha link na tela (o servidor já recusa outro).
const OFFICIAL_LOGIN_URL = "https://auth.openai.com/codex/device";
const LOGIN_STATES = Object.freeze([
  "idle",
  "pending",
  "succeeded",
  "failed",
  "expired",
  "canceled",
]);
const LOGIN_POLL_MS = 3000;

// D13: a tela confere o endereço oficial da Anthropic antes de virar link (plan.md §9.4).
function isOfficialClaudeLoginUrl(raw) {
  if (typeof raw !== "string" || !raw || raw.length > 2048 || raw.includes("#")) {
    return false;
  }
  let url;
  try {
    url = new URL(raw);
  } catch {
    return false;
  }
  if (url.protocol !== "https:" || url.username || url.password || url.port || url.hash) {
    return false;
  }
  return (url.hostname === "claude.ai" && url.pathname === "/oauth/authorize")
    || (url.hostname === "claude.com" && url.pathname === "/cai/oauth/authorize");
}

// Versão do aviso que esta tela sabe mostrar. Provedor em teste tem aviso próprio (§4.12).
function expectedConsentVersion(availability) {
  return availability === "experimental" ? AI_EXPERIMENTAL_CONSENT_VERSION : AI_CONSENT_VERSION;
}

// Só o que a tela usa, com tipos conferidos. Campo desconhecido não chega à tela (RF-05).
// `fallbackVersion` é a versão do topo, de um servidor que ainda não manda a do provedor. Em
// teste ela não vale: sem a versão do próprio provedor, "Ligar" não aparece.
function normalizeProvider(id, raw, fallbackVersion) {
  const item = raw && typeof raw === "object" ? raw : {};
  const availability = AVAILABILITIES.includes(item.availability) ? item.availability : "not_evaluated";
  return {
    id,
    availability,
    consentVersion: typeof item.consent_version === "string"
      ? item.consent_version
      : (availability === "experimental" ? "" : fallbackVersion),
    status: typeof item.status === "string" ? item.status : "unknown",
    checkedAt: typeof item.checked_at === "string" ? item.checked_at : null,
    canLogin: item.can_login === true,
    model: typeof item.model === "string" && item.model ? item.model : null,
    modelOptions: Array.isArray(item.model_options)
      ? item.model_options.filter((value) => typeof value === "string" && value !== "")
      : [],
    modelManagedByEnv: item.model_managed_by_env === true,
    modelUnavailable: typeof item.model_unavailable === "string" && item.model_unavailable
      ? item.model_unavailable
      : null,
  };
}

// D12: só os campos que a tela usa; link e código ficam em memória, nunca em armazenamento.
function normalizeLogin(raw) {
  const item = raw && typeof raw === "object" ? raw : {};
  const state = LOGIN_STATES.includes(item.state) ? item.state : "idle";
  const pending = state === "pending";
  return {
    state,
    loginId: typeof item.login_id === "string" ? item.login_id : null,
    // Fora de `pending`, link, código e prazo não são guardados nem que venham na resposta.
    verificationUrl: pending && typeof item.verification_url === "string"
      ? item.verification_url : null,
    userCode: pending && typeof item.user_code === "string" ? item.user_code : null,
    expiresAt: pending && typeof item.expires_at === "string" ? item.expires_at : null,
    errorCode: typeof item.error_code === "string" ? item.error_code : null,
  };
}

function sameLogin(a, b) {
  if (!a || !b) {
    return a === b;
  }
  return a.state === b.state && a.loginId === b.loginId
    && a.verificationUrl === b.verificationUrl && a.userCode === b.userCode
    && a.expiresAt === b.expiresAt && a.errorCode === b.errorCode;
}

function normalizeSettings(raw) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.providers)) {
    throw new TypeError("Resposta da ata com IA inválida.");
  }
  const managedByEnv = raw.managed_by_env === true;
  const consentVersion = typeof raw.consent_version === "string" ? raw.consent_version : "";
  const manageBlockedReason = BLOCKED_REASONS.includes(raw.manage_blocked_reason)
    ? raw.manage_blocked_reason
    : null;
  const consentAt = typeof raw.consent_at === "string" ? raw.consent_at : null;
  const consentOrigin = raw.consent_origin === "pc" || raw.consent_origin === "paired"
    ? raw.consent_origin
    : null;
  return {
    // Com o `.env` valendo, nenhum provedor desta aba escreve a ata (§4.6, regra 1).
    active: !managedByEnv && AI_PROVIDER_ORDER.includes(raw.active_provider)
      ? raw.active_provider
      : null,
    managedByEnv,
    canManage: raw.can_manage === true,
    manageBlockedReason,
    consentAt,
    consentOrigin,
    consentVersion,
    providers: AI_PROVIDER_ORDER.map((id) => normalizeProvider(
      id,
      raw.providers.find((item) => item && item.id === id),
      consentVersion,
    )),
  };
}

// D11: `consent_at` vem em ISO com fuso; a tela mostra dd/mm e hh:mm no horário local.
function formatPairedConsent(consentAt) {
  if (typeof consentAt !== "string" || !consentAt) {
    return null;
  }
  const date = new Date(consentAt);
  if (Number.isNaN(date.getTime())) {
    return null;
  }
  const pad = (value) => String(value).padStart(2, "0");
  const day = `${pad(date.getDate())}/${pad(date.getMonth() + 1)}`;
  const time = `${pad(date.getHours())}:${pad(date.getMinutes())}`;
  return `${day} às ${time}`;
}

// D11: em qualquer host que não seja o loopback do PC, o aviso precisa da explicação.
function isPhoneOrigin() {
  return !LOCAL_HOSTNAMES.includes(location.hostname);
}

function externalLink({ text, href }) {
  return el("a", {
    className: "ai-notice-link",
    attrs: { href, target: "_blank", rel: "noopener noreferrer" },
  }, [text, el("span", { className: "visually-hidden", text: ` ${T.externalLinkHint}` })]);
}

function noticeItem(item) {
  const li = el("li", { dataset: { notice: item.id } });
  if (item.text) {
    li.append(item.text);
  }
  if (item.link) {
    li.append(externalLink(item.link));
  }
  if (item.path) {
    li.append(el("span", { className: "ai-notice-path", text: T.trainingPath(item.path) }));
  }
  return li;
}

// D12: estado sem "no PC" quando o provedor tem login pelo app; o Claude sem login explica
// como entrar pelo Claude Code (CA-ATA-33).
function providerStatusText(item) {
  if (item.status === "not_logged_in" || item.status === "session_expired") {
    if (item.canLogin) {
      return item.status === "not_logged_in" ? T.loginNoAccount : T.loginSessionExpired;
    }
    if (item.id === "claude") {
      return T.claudeLoginPc;
    }
  }
  return aiStatusText(item.status);
}

// D12: link oficial, código em destaque, aviso contra golpe e prazo, só para quem controla.
function loginPendingLines(data, login) {
  const nodes = [];
  const showLink = data.canManage && login.verificationUrl === OFFICIAL_LOGIN_URL;
  const showCode = data.canManage && typeof login.userCode === "string" && login.userCode !== "";
  if (showLink) {
    nodes.push(el("p", { className: "ai-login-link" }, [
      externalLink({ text: T.loginLinkText, href: login.verificationUrl }),
    ]));
  }
  if (showCode) {
    nodes.push(el("p", { className: "ai-login-code" }, [
      `${T.loginCodeLabel} `,
      el("strong", { text: login.userCode }),
    ]));
  }
  if (!showLink && !showCode) {
    nodes.push(el("p", { className: "field-hint", text: T.loginWaiting }));
  }
  nodes.push(el("p", { className: "ai-login-warning", text: T.loginCodeWarning }));
  if (login.expiresAt) {
    nodes.push(el("p", {
      className: "field-hint",
      text: T.loginExpires(formatDateTime(login.expiresAt)),
    }));
  }
  return nodes;
}

// D12/D13: texto do resultado de um login que não segue `pending`.
function loginResultText(login, providerId = "chatgpt") {
  if (!login) {
    return null;
  }
  if (login.state === "expired") {
    return providerId === "claude" ? T.claudeLoginExpired : T.loginExpired;
  }
  if (login.state === "canceled") {
    return T.loginCanceled;
  }
  if (login.state === "failed") {
    return providerId === "claude"
      ? aiClaudeLoginErrorText(login.errorCode)
      : aiLoginErrorText(login.errorCode);
  }
  return null;
}

// D13: o código do Claude só existe no campo e nesta variável de módulo, em memória.
let claudeLoginCode = "";

// Desistiu antes do reenvio que `callApi` faz depois de parear (401): o PUT não sai de novo.
const GAVE_UP = Object.freeze({ gaveUp: true });

export function createAiSettings({ dom, callApi, isOffline, isNetworkError, applyConnectivityLock }) {
  const state = {
    data: null,
    stale: false,
    // Cada leitura e cada ação aplicada avançam `loadSeq`: um GET mais antigo nunca
    // sobrescreve o resultado de uma ação mais nova (review I2).
    loadSeq: 0,
    // Desparear avança `session`: resposta de antes não volta a encher a tela.
    session: 0,
    // Verificar ou testar em andamento ({ action, provider }). "Desligar" fica fora (RF-04).
    working: null,
    turningOff: null, // provedor do DELETE em andamento
    turningOn: null, // provedor do PUT em andamento, também depois de desistir
    modelSaving: null, // provedor do PUT /model em andamento
    focusKey: null,
    consent: null,
    // D12: último estado do login do ChatGPT, só em memória; link e código nunca são salvos.
    login: null,
    loginTimer: null,
    loginSeq: 0,
    loginStarting: false,
    loginCanceling: false,
    // D13: último estado do login do Claude, só em memória; link e código nunca são salvos.
    claudeLogin: null,
    claudeLoginTimer: null,
    claudeLoginSeq: 0,
    claudeLoginSubmitSeq: 0,
    claudeLoginStarting: false,
    claudeLoginCanceling: false,
    claudeLoginSubmitting: false,
    viewOpen: false,
  };

  // --- Mensagens: resultado em role="status", erro em role="alert" (spec D8) ------------------

  // O texto entra um instante depois de limpar, para o leitor de tela anunciar de novo. Uma
  // mensagem nova cancela a que ainda não entrou ("Aguarde…" nunca chega depois do resultado).
  let statusTimer = null;
  // D12/D13: evita duas consultas de login ao mesmo tempo quando o GET demora mais que o intervalo.
  let loginPollBusy = false;
  let claudeLoginPollBusy = false;

  function cancelPendingStatus() {
    if (statusTimer !== null) {
      window.clearTimeout(statusTimer);
      statusTimer = null;
    }
  }

  function showStatus(message) {
    cancelPendingStatus();
    dom.error.hidden = true;
    dom.error.textContent = "";
    dom.status.textContent = "";
    statusTimer = window.setTimeout(() => {
      statusTimer = null;
      dom.status.textContent = message;
    }, 60);
  }

  function showError(message) {
    cancelPendingStatus();
    dom.status.textContent = "";
    dom.error.textContent = message;
    dom.error.hidden = false;
  }

  function clearMessages() {
    cancelPendingStatus();
    dom.status.textContent = "";
    dom.error.textContent = "";
    dom.error.hidden = true;
  }

  function errorText(error) {
    if (isNetworkError(error)) {
      return T.actionOffline;
    }
    if (error && error.status === 401) {
      return T.notPaired;
    }
    return aiHttpErrorText(error && error.code);
  }

  // --- Desenho da aba --------------------------------------------------------------------------

  // Sem estado legível: só a explicação, nenhuma ação (spec-kit `consumer_tolerance`).
  function renderExplanation(message) {
    dom.intro.hidden = false;
    dom.panel.replaceChildren(el("p", { className: "notice", text: message }));
    dom.panel.removeAttribute("aria-busy");
  }

  function actionButton(action, provider, { primary = false } = {}) {
    const labels = {
      check: [T.check, T.checkLabel(provider)],
      test: [T.test, T.testLabel(provider)],
      on: [T.turnOn, T.turnOnLabel(provider)],
      off: [T.turnOff, T.turnOffLabel(provider)],
    };
    const [text, label] = labels[action];
    const pressed = isPressed(action, provider.id);
    const button = el("button", {
      className: primary ? "btn-primary" : "",
      // "Aguarde…" visível no botão tocado enquanto a chamada corre (review M2).
      text: pressed ? T.working : text,
      attrs: { type: "button", "aria-label": label, "data-requires-server": true },
      dataset: { aiAction: action, aiProvider: provider.id },
      on: { click: () => runAction(action, provider.id) },
    });
    if (pressed) {
      // Continua focável: o foco não cai no <body> enquanto espera.
      button.setAttribute("aria-disabled", "true");
    } else if (isLocked(action)) {
      button.disabled = true;
    }
    return button;
  }

  // D12/D13: "Entrar no <provedor>" e "Cancelar" usam a mesma chave de foco das demais ações.
  function loginButton(action, provider, { primary = false } = {}) {
    const isClaude = provider.id === "claude";
    const cancel = action === "login-cancel";
    const text = cancel ? T.loginCancel : T.loginStart(provider);
    const label = cancel ? T.loginCancelLabel : T.loginStartLabel(provider);
    const starting = isClaude ? state.claudeLoginStarting : state.loginStarting;
    const canceling = isClaude ? state.claudeLoginCanceling : state.loginCanceling;
    const pressed = cancel ? canceling : starting;
    const busy = state.loginStarting || state.loginCanceling
      || state.claudeLoginStarting || state.claudeLoginCanceling;
    const button = el("button", {
      className: primary ? "btn-primary" : "",
      text: pressed ? T.working : text,
      attrs: { type: "button", "aria-label": label, "data-requires-server": true },
      dataset: { aiAction: action, aiProvider: provider.id },
      on: { click: () => (cancel ? cancelLogin(provider.id) : startLogin(provider.id)) },
    });
    if (pressed) {
      button.setAttribute("aria-disabled", "true");
    } else if (busy) {
      button.disabled = true;
    }
    return button;
  }

  // D13: link oficial, campo para colar o código, aviso contra golpe e prazo, só para quem controla.
  function claudeLoginPendingLines(data, login) {
    const nodes = [];
    const showLink = data.canManage && isOfficialClaudeLoginUrl(login.verificationUrl);
    if (showLink) {
      nodes.push(el("p", { className: "ai-login-link" }, [
        externalLink({ text: T.claudeLoginLinkText, href: login.verificationUrl }),
      ]));
    } else if (!data.canManage) {
      nodes.push(el("p", { className: "field-hint", text: T.claudeLoginWaiting }));
    } else {
      // Se o link oficial não passou na conferência do cliente, não abre o campo sem destino.
      nodes.push(el("p", { className: "field-hint", text: T.claudeLoginFailed }));
    }
    if (showLink) {
      const inputId = "ai-claude-login-code";
      const input = el("input", {
        className: "ai-login-code-input",
        attrs: {
          id: inputId,
          type: "text",
          autocomplete: "off",
          autocapitalize: "off",
          spellcheck: "false",
          "data-requires-server": true,
        },
        on: {
          input: (event) => {
            claudeLoginCode = event.target.value;
          },
        },
      });
      input.value = claudeLoginCode;
      if (state.claudeLoginSubmitting) {
        input.disabled = true;
      }
      const submitBtn = el("button", {
        className: "btn-primary",
        text: state.claudeLoginSubmitting ? T.claudeLoginChecking : T.claudeLoginSubmit,
        attrs: {
          type: "submit",
          "aria-label": T.claudeLoginSubmitLabel,
          "data-requires-server": true,
        },
        dataset: { aiAction: "login-submit", aiProvider: "claude" },
      });
      if (state.claudeLoginSubmitting) {
        submitBtn.disabled = true;
      }
      const form = el("form", {
        className: "ai-login-code-form",
        on: {
          submit: (event) => {
            event.preventDefault();
            submitClaudeCode();
          },
        },
      }, [
        el("label", { className: "field-label", attrs: { for: inputId }, text: T.claudeLoginCodeLabel }),
        input,
        el("div", { className: "btn-row" }, [submitBtn]),
      ]);
      nodes.push(form);
    }
    nodes.push(el("p", { className: "ai-login-warning", text: T.claudeLoginCodeWarning }));
    if (login.expiresAt) {
      nodes.push(el("p", {
        className: "field-hint",
        text: T.loginExpires(formatDateTime(login.expiresAt)),
      }));
    }
    return nodes;
  }

  function isPressed(action, providerId) {
    if (action === "off") {
      return state.turningOff === providerId;
    }
    if (action === "on") {
      return state.turningOn === providerId;
    }
    return Boolean(state.working && state.working.action === action
      && state.working.provider === providerId);
  }

  // Verificar, testar e ligar não travam "Desligar"; só o próprio DELETE trava (RF-04, review I1).
  function isLocked(action) {
    if (action === "off") {
      return state.turningOff !== null;
    }
    return state.working !== null || state.turningOff !== null
      || state.turningOn !== null || state.modelSaving !== null;
  }

  function providerItem(data, item) {
    const provider = AI_PROVIDERS[item.id];
    const active = data.active === item.id;
    const experimental = item.availability === "experimental";
    const available = experimental || item.availability === "ready";
    // D12/D13: `can_login` vem do servidor (por provedor).
    const isClaude = item.id === "claude";
    const currentLogin = isClaude ? state.claudeLogin : state.login;
    const loginPending = Boolean(item.canLogin && currentLogin && currentLogin.state === "pending");
    const canLoginNow = item.canLogin && data.canManage && available && !data.managedByEnv
      && !loginPending
      && (item.status === "not_logged_in" || item.status === "session_expired");
    const heading = el("h4", {
      attrs: { id: `ai-provider-${item.id}-name`, tabindex: "-1" },
      dataset: { aiHeading: item.id },
    }, [provider.name, active ? el("span", { className: "ai-badge", text: T.activeBadge }) : null]);

    const lines = [];
    if (experimental) {
      lines.push(el("p", { className: "ai-availability" }, [
        el("strong", { text: AI_EXPERIMENTAL_LABEL }),
      ]));
    } else if (!available) {
      lines.push(el("p", { className: "ai-availability", text: AI_NOT_EVALUATED_TEXT }));
    }
    lines.push(el("p", { className: "ai-status", text: providerStatusText(item) }));
    if (isClaude && canLoginNow) {
      // D13: aviso fixo de risco sempre antes do botão Entrar no Claude.
      lines.push(el("p", { className: "ai-login-warning", text: T.claudeLoginWarning }));
    }
    if (loginPending) {
      lines.push(...(isClaude
        ? claudeLoginPendingLines(data, currentLogin)
        : loginPendingLines(data, currentLogin)));
    }
    lines.push(el("p", {
      className: "field-hint",
      text: item.checkedAt ? T.checkedAt(formatDateTime(item.checkedAt)) : T.neverChecked,
    }));
    if (active && data.consentOrigin === "paired") {
      const pairedAt = formatPairedConsent(data.consentAt);
      if (pairedAt) {
        lines.push(el("p", { className: "ai-consent-origin", text: T.pairedConsent(pairedAt) }));
      }
    }
    const showModel = !data.managedByEnv
      && (item.modelManagedByEnv || item.modelOptions.length > 0 || item.model !== null);
    if (showModel) {
      if (item.modelManagedByEnv) {
        const envText = item.availability === "ready"
          ? T.modelManagedByEnv
          : `${T.modelManagedByEnv}${T.modelManagedByEnvExperimental}`;
        lines.push(el("p", { className: "field-hint ai-model-env", text: envText }));
      } else if (data.canManage) {
        const selectId = `ai-model-${item.id}`;
        const options = [el("option", { attrs: { value: "" }, text: T.modelDefault })];
        for (const optionName of item.modelOptions) {
          options.push(el("option", { attrs: { value: optionName }, text: optionName }));
        }
        if (item.model !== null && !item.modelOptions.includes(item.model)) {
          options.push(el("option", {
            attrs: { value: item.model },
            text: T.modelOptionUnavailable(item.model),
          }));
        }
        const select = el("select", {
          className: "ai-model-select",
          attrs: { id: selectId, "data-requires-server": true },
          dataset: { aiAction: "model", aiProvider: item.id },
          on: { change: (event) => changeModel(item.id, event.target.value || null) },
        }, options);
        select.value = item.model || "";
        if (state.modelSaving === item.id) {
          // Continua focável: o foco não cai no nome do provedor enquanto o PUT corre.
          select.setAttribute("aria-disabled", "true");
        } else if (state.modelSaving !== null || isLocked("model")) {
          select.disabled = true;
        }
        lines.push(el("div", { className: "ai-model-field" }, [
          el("label", { className: "field-label", attrs: { for: selectId }, text: T.modelLabel }),
          select,
          el("p", { className: "field-hint ai-model-hint", text: T.modelHint }),
        ]));
      } else {
        lines.push(el("p", {
          className: "ai-model-readonly",
          text: T.modelReadOnly(item.model || T.modelDefault),
        }));
      }
    }

    const buttons = [];
    if (data.canManage) {
      buttons.push(actionButton("check", provider));
      if (available) {
        buttons.push(actionButton("test", provider));
      }
      // Sem "Ligar" no cartão enquanto o login está pendente (D12).
      const canTurnOn = available && !active && !data.managedByEnv && !loginPending
        && item.consentVersion === expectedConsentVersion(item.availability);
      if (canTurnOn) {
        buttons.push(actionButton("on", provider, { primary: true }));
      } else if (available && !active && !data.managedByEnv && !loginPending
        && data.consentVersion === AI_CONSENT_VERSION) {
        // Só o aviso deste provedor mudou; quando muda o do topo, `render` avisa uma vez só.
        lines.push(el("p", { className: "notice", text: T.consentOutdated }));
      }
      if (canLoginNow) {
        buttons.push(loginButton("login-start", provider));
      }
    } else {
      // Celular pareado (RF-11): vê o estado e desliga; o motivo vem do servidor (D11).
      lines.push(el("p", {
        className: "ai-pc-only",
        text: T.manageBlocked[data.manageBlockedReason] || T.pcOnly,
      }));
    }
    if (loginPending) {
      buttons.push(loginButton("login-cancel", provider));
    }
    if (active) {
      buttons.push(actionButton("off", provider));
    }

    return el("li", { className: "ai-provider", attrs: { "aria-labelledby": heading.id } }, [
      heading,
      ...lines,
      buttons.length > 0 ? el("div", { className: "btn-row" }, buttons) : null,
    ]);
  }

  // Com o `.env` valendo, o texto pode sair do PC: o resumo não promete ata local (review I3).
  function summaryText(data) {
    if (data.managedByEnv) {
      return T.summaryEnv;
    }
    if (!data.active) {
      return T.summaryOff;
    }
    const summary = T.summaryOn(AI_PROVIDERS[data.active]);
    const item = data.providers.find(({ id }) => id === data.active);
    return item.availability === "experimental" ? `${summary} ${AI_EXPERIMENTAL_SENTENCE}` : summary;
  }

  function render() {
    const data = state.data;
    if (!data) {
      return;
    }
    // Todo redesenho guarda o foco que estava no painel, também o de uma releitura (review M1).
    const focusKey = state.focusKey || focusedKey();
    state.focusKey = null;
    const nodes = [el("p", { className: "ai-summary" }, [
      el("strong", { text: summaryText(data) }),
    ])];
    if (state.stale) {
      nodes.push(el("p", { className: "notice", text: T.staleOffline }));
    }
    if (!data.managedByEnv && data.canManage && data.consentVersion !== AI_CONSENT_VERSION) {
      nodes.push(el("p", { className: "notice", text: T.consentOutdated }));
    }
    nodes.push(el("ul", { className: "ai-provider-list" },
      data.providers.map((item) => providerItem(data, item))));
    // D14.6: quando nenhum provedor pode ser ligado, mostra os três passos de "Como conectar".
    const canTurnOnAny = data.providers.some(
      (item) => item.availability === "ready" || item.availability === "experimental",
    );
    if (!data.managedByEnv && !data.active && !canTurnOnAny) {
      nodes.push(el("section", {
        className: "ai-how-to-connect",
        attrs: { "aria-labelledby": "ai-how-to-connect-heading" },
      }, [
        el("h4", { attrs: { id: "ai-how-to-connect-heading" }, text: T.howToConnectTitle }),
        el("ol", {}, T.howToConnectSteps.map((step) => el("li", { text: step }))),
      ]));
    }
    dom.panel.replaceChildren(...nodes);
    // F2 (review do PR #131): com o `.env` valendo, a IA da aba não é usada; o convite some.
    dom.intro.hidden = data.managedByEnv;
    if (state.working || state.turningOff || state.turningOn || state.modelSaving
      || state.claudeLoginStarting || state.claudeLoginCanceling || state.claudeLoginSubmitting
      || state.loginStarting || state.loginCanceling) {
      dom.panel.setAttribute("aria-busy", "true");
    } else {
      dom.panel.removeAttribute("aria-busy");
    }
    // Botões novos travam sem o PC como os demais `data-requires-server` (#43).
    applyConnectivityLock();
    restoreFocus(focusKey);
  }

  function focusedKey() {
    const active = document.activeElement;
    if (!active || !dom.panel.contains(active)) {
      return null;
    }
    if (active.dataset.aiAction) {
      return { action: active.dataset.aiAction, provider: active.dataset.aiProvider };
    }
    return active.dataset.aiHeading ? { action: null, provider: active.dataset.aiHeading } : null;
  }

  // O foco vai ao botão pela chave (ação, provedor), nunca a um nó que saiu do DOM; se o botão
  // sumiu ou travou, vai ao nome do provedor. Nunca fica no <body>.
  function restoreFocus(key) {
    if (!key) {
      return;
    }
    const button = key.action
      ? dom.panel.querySelector(
        `button[data-ai-action="${key.action}"][data-ai-provider="${key.provider}"], `
        + `select[data-ai-action="${key.action}"][data-ai-provider="${key.provider}"]`,
      )
      : null;
    const target = button && !button.disabled
      ? button
      : dom.panel.querySelector(`[data-ai-heading="${key.provider}"]`);
    if (target) {
      target.focus();
    }
  }

  // Resposta de PUT ou DELETE: vira o estado da tela e invalida leituras mais antigas.
  function applyState(raw) {
    state.loadSeq += 1;
    state.data = normalizeSettings(raw);
    state.stale = false;
  }

  // --- Login do ChatGPT (D12) e do Claude (D13) ------------------------------------------------

  function stopLoginPolling() {
    if (state.loginTimer !== null) {
      window.clearInterval(state.loginTimer);
      state.loginTimer = null;
    }
  }

  function stopClaudeLoginPolling() {
    if (state.claudeLoginTimer !== null) {
      window.clearInterval(state.claudeLoginTimer);
      state.claudeLoginTimer = null;
    }
  }

  function syncLoginPolling() {
    const pending = Boolean(state.login) && state.login.state === "pending";
    if (!state.viewOpen || !pending) {
      stopLoginPolling();
    } else if (state.loginTimer === null) {
      state.loginTimer = window.setInterval(pollLogin, LOGIN_POLL_MS);
    }
    const claudePending = Boolean(state.claudeLogin) && state.claudeLogin.state === "pending";
    if (!state.viewOpen || !claudePending) {
      stopClaudeLoginPolling();
    } else if (state.claudeLoginTimer === null) {
      state.claudeLoginTimer = window.setInterval(pollClaudeLogin, LOGIN_POLL_MS);
    }
  }

  function clearClaudeLoginCode() {
    claudeLoginCode = "";
  }

  function applyClaudeLogin(raw) {
    const next = normalizeLogin(raw);
    const previous = state.claudeLogin;
    state.claudeLogin = next;
    if (next.state !== "pending") {
      clearClaudeLoginCode();
      state.claudeLoginSubmitting = false;
    }
    syncLoginPolling();
    if (next.state === "pending") {
      // Só atualiza o cartão se mudou o estado ou a tentativa: o polling não apaga o código digitado.
      if (!previous || previous.state !== next.state || previous.loginId !== next.loginId) {
        render();
      }
      return;
    }
    if (next.state === "succeeded") {
      if (previous && previous.state === "pending") {
        showStatus(T.loginSucceeded);
        reloadState();
      }
      return;
    }
    if (sameLogin(previous, next)) {
      return;
    }
    const result = loginResultText(next, "claude");
    if (result) {
      if (next.state === "failed") {
        showError(result);
      } else {
        showStatus(result);
      }
    }
    render();
  }

  // Link e código ficam só em `state.login` (memória); nada de armazenamento, URL ou console
  function applyLogin(raw) {
    const next = normalizeLogin(raw);
    const previous = state.login;
    state.login = next;
    syncLoginPolling();
    if (next.state === "pending") {
      if (!sameLogin(previous, next)) {
        render();
      }
      return;
    }
    if (next.state === "succeeded") {
      if (previous && previous.state === "pending") {
        showStatus(T.loginSucceeded);
        reloadState();
      }
      return;
    }
    if (sameLogin(previous, next)) {
      return;
    }
    const result = loginResultText(next, "chatgpt");
    if (result) {
      if (next.state === "failed") {
        showError(result);
      } else {
        showStatus(result);
      }
    }
    render();
  }

  // Ao abrir a aba, um GET recupera um login em andamento no servidor.
  async function recoverLogin() {
    if (!state.viewOpen) {
      return;
    }
    const session = state.session;
    const seq = ++state.loginSeq;
    try {
      const raw = await callApi(() => api.getAiLogin());
      if (session !== state.session || seq !== state.loginSeq || !state.viewOpen) {
        return;
      }
      applyLogin(raw);
    } catch (error) {
      // Sem login legível (rede, servidor antigo): a tela segue sem o bloco de login.
    }
  }

  async function recoverClaudeLogin() {
    if (!state.viewOpen) {
      return;
    }
    const claudeItem = state.data && state.data.providers.find((item) => item.id === "claude");
    if (!claudeItem || !claudeItem.canLogin) {
      return;
    }
    const session = state.session;
    const seq = ++state.claudeLoginSeq;
    try {
      const raw = await callApi(() => api.getClaudeLogin());
      if (session !== state.session || seq !== state.claudeLoginSeq || !state.viewOpen) {
        return;
      }
      applyClaudeLogin(raw);
    } catch (error) {
      // Sem login legível (rede, servidor antigo): a tela segue sem o bloco de login.
    }
  }

  async function pollLogin() {
    if (!state.viewOpen || !state.login || state.login.state !== "pending") {
      stopLoginPolling();
      return;
    }
    if (loginPollBusy) {
      return;
    }
    loginPollBusy = true;
    const session = state.session;
    const seq = ++state.loginSeq;
    try {
      const raw = await callApi(() => api.getAiLogin());
      if (session !== state.session || seq !== state.loginSeq || !state.viewOpen) {
        return;
      }
      applyLogin(raw);
    } catch (error) {
      // Falha passageira: o estado segue `pending` e a próxima consulta tenta de novo.
    } finally {
      loginPollBusy = false;
    }
  }

  async function pollClaudeLogin() {
    if (!state.viewOpen || !state.claudeLogin || state.claudeLogin.state !== "pending") {
      stopClaudeLoginPolling();
      return;
    }
    if (claudeLoginPollBusy) {
      return;
    }
    claudeLoginPollBusy = true;
    const session = state.session;
    const seq = ++state.claudeLoginSeq;
    try {
      const raw = await callApi(() => api.getClaudeLogin());
      if (session !== state.session || seq !== state.claudeLoginSeq || !state.viewOpen) {
        return;
      }
      applyClaudeLogin(raw);
    } catch (error) {
      // Falha passageira: o estado segue `pending` e a próxima consulta tenta de novo.
    } finally {
      claudeLoginPollBusy = false;
    }
  }

  async function startLogin(providerId = "chatgpt") {
    const isClaude = providerId === "claude";
    if (state.loginStarting || state.loginCanceling
      || state.claudeLoginStarting || state.claudeLoginCanceling
      || !state.data || isLocked("check")) {
      return;
    }
    const session = state.session;
    const seq = isClaude ? ++state.claudeLoginSeq : ++state.loginSeq;
    if (isClaude) {
      state.claudeLoginStarting = true;
      state.claudeLoginSubmitSeq += 1;
      state.claudeLoginSubmitting = false;
      clearClaudeLoginCode();
    } else {
      state.loginStarting = true;
    }
    clearMessages();
    render();
    try {
      const raw = await callApi(() => (isClaude ? api.startClaudeLogin() : api.startAiLogin()));
      if (session !== state.session || seq !== (isClaude ? state.claudeLoginSeq : state.loginSeq)) {
        return;
      }
      if (isClaude) {
        applyClaudeLogin(raw);
      } else {
        applyLogin(raw);
      }
    } catch (error) {
      if (session !== state.session || seq !== (isClaude ? state.claudeLoginSeq : state.loginSeq)) {
        return;
      }
      showError(errorText(error));
      if (refusedByServer(error)) {
        reloadState();
      }
    } finally {
      if (session === state.session) {
        if (isClaude) {
          state.claudeLoginStarting = false;
        } else {
          state.loginStarting = false;
        }
        render();
      }
    }
  }

  async function submitClaudeCode() {
    const current = state.claudeLogin;
    if (state.claudeLoginSubmitting || !current || current.state !== "pending" || !current.loginId) {
      return;
    }
    const code = claudeLoginCode.trim();
    if (!code) {
      return;
    }
    const session = state.session;
    const submitSeq = ++state.claudeLoginSubmitSeq;
    state.claudeLoginSubmitting = true;
    clearClaudeLoginCode();
    clearMessages();
    showStatus(T.claudeLoginChecking);
    render();
    try {
      const raw = await callApi(() => api.sendClaudeLoginCode(current.loginId, code));
      if (session !== state.session || submitSeq !== state.claudeLoginSubmitSeq) {
        return;
      }
      applyClaudeLogin(raw);
    } catch (error) {
      if (session !== state.session || submitSeq !== state.claudeLoginSubmitSeq) {
        return;
      }
      state.claudeLoginSubmitting = false;
      const sameAttempt = Boolean(
        state.claudeLogin
        && state.claudeLogin.state === "pending"
        && state.claudeLogin.loginId === current.loginId,
      );
      if (error && error.status === 422) {
        if (sameAttempt) {
          showError(T.claudeLoginInvalidCode);
        }
      } else if (error && error.code === "ai_login_not_pending") {
        showError(errorText(error));
        reloadState();
      } else {
        showError(errorText(error));
      }
    } finally {
      if (session === state.session && submitSeq === state.claudeLoginSubmitSeq) {
        if (!state.claudeLogin || state.claudeLogin.state !== "pending") {
          state.claudeLoginSubmitting = false;
        }
        render();
      }
    }
  }

  async function cancelLogin(providerId = "chatgpt") {
    const isClaude = providerId === "claude";
    const current = isClaude ? state.claudeLogin : state.login;
    if (state.loginCanceling || state.loginStarting
      || state.claudeLoginCanceling || state.claudeLoginStarting
      || !current || current.state !== "pending") {
      return;
    }
    const session = state.session;
    const seq = isClaude ? ++state.claudeLoginSeq : ++state.loginSeq;
    if (isClaude) {
      state.claudeLoginCanceling = true;
      state.claudeLoginSubmitSeq += 1;
      state.claudeLoginSubmitting = false;
      clearClaudeLoginCode();
    } else {
      state.loginCanceling = true;
    }
    clearMessages();
    render();
    try {
      const raw = await callApi(() => (isClaude ? api.cancelClaudeLogin() : api.cancelAiLogin()));
      if (session !== state.session || seq !== (isClaude ? state.claudeLoginSeq : state.loginSeq)) {
        return;
      }
      if (isClaude) {
        applyClaudeLogin(raw);
      } else {
        applyLogin(raw);
      }
    } catch (error) {
      if (session !== state.session || seq !== (isClaude ? state.claudeLoginSeq : state.loginSeq)) {
        return;
      }
      showError(errorText(error));
    } finally {
      if (session === state.session) {
        if (isClaude) {
          state.claudeLoginCanceling = false;
        } else {
          state.loginCanceling = false;
        }
        render();
      }
    }
  }

  // --- Leitura do estado -----------------------------------------------------------------------

  // Releitura pedida por uma ação em andamento (recusa do servidor, login que conectou).
  // Se a aba já foi deixada, não reabre a tela nem religa a consulta do login: só `load()`,
  // chamado ao entrar em Ajustes, marca `viewOpen`.
  async function reloadState() {
    if (!state.viewOpen) {
      return;
    }
    await load();
  }

  async function load() {
    state.viewOpen = true;
    syncLoginPolling();
    recoverLogin();
    const seq = ++state.loadSeq;
    if (!state.data) {
      dom.intro.hidden = false;
      dom.panel.setAttribute("aria-busy", "true");
      dom.panel.replaceChildren(el("p", { className: "field-hint", text: T.loading }));
    }
    try {
      const raw = await callApi(() => api.getAiSettings());
      if (seq !== state.loadSeq) {
        return;
      }
      state.data = normalizeSettings(raw);
      state.stale = false;
      recoverClaudeLogin();
      render();
    } catch (error) {
      if (seq !== state.loadSeq) {
        return;
      }
      // Offline: mostra o último estado lido, com as ações travadas (plan.md §4.9).
      if (isNetworkError(error)) {
        if (state.data) {
          state.stale = true;
          render();
        } else {
          renderExplanation(T.offline);
        }
        return;
      }
      state.data = null;
      state.stale = false;
      if (error && error.status === 404) {
        renderExplanation(T.notFound);
      } else if (error && error.status === 401) {
        renderExplanation(T.notPaired);
      } else {
        renderExplanation(T.loadFailed);
      }
    }
  }

  // --- Verificar, testar e desligar -----------------------------------------------------------

  // Recusa do servidor (409, 403…): o estado pode ter mudado; relê sem apagar o erro.
  function refusedByServer(error) {
    return Boolean(error && typeof error.status === "number" && error.status > 0
      && error.status !== 401);
  }

  function runAction(action, providerId) {
    if (!state.data || isPressed(action, providerId) || isLocked(action)) {
      return;
    }
    if (action === "on") {
      openConsent(providerId);
    } else if (action === "off") {
      turnOff(providerId);
    } else {
      checkOrTest(action, providerId);
    }
  }

  // "Desligar" vale na hora, também com verificar ou testar em andamento (RF-04, review I1).
  async function turnOff(providerId) {
    const session = state.session;
    state.turningOff = providerId;
    clearMessages();
    showStatus(T.working);
    render();
    let reload = false;
    try {
      const raw = await callApi(() => api.turnOffAi());
      if (session !== state.session) {
        return;
      }
      applyState(raw);
      showStatus(T.turnedOff);
    } catch (error) {
      if (session !== state.session) {
        return;
      }
      showError(errorText(error));
      reload = refusedByServer(error);
    } finally {
      if (session === state.session) {
        state.turningOff = null;
        render();
      }
    }
    if (reload) {
      await reloadState();
    }
  }

  async function changeModel(providerId, model) {
    if (!state.data || state.modelSaving !== null || isLocked("model")) {
      render();
      return;
    }
    const session = state.session;
    state.modelSaving = providerId;
    state.focusKey = { action: "model", provider: providerId };
    clearMessages();
    showStatus(T.working);
    render();
    let reload = false;
    try {
      const raw = await callApi(() => api.setAiModel(providerId, model));
      if (session !== state.session) {
        return;
      }
      applyState(raw);
      showStatus(T.modelSaved(AI_PROVIDERS[providerId], model || T.modelDefault));
    } catch (error) {
      if (session !== state.session) {
        return;
      }
      showError(errorText(error));
      reload = refusedByServer(error);
    } finally {
      if (session === state.session) {
        state.modelSaving = null;
        render();
      }
    }
    if (reload) {
      await reloadState();
    }
  }

  function hasModelChoice(providerId) {
    if (!state.data || !providerId) {
      return false;
    }
    const item = state.data.providers.find(({ id }) => id === providerId);
    return Boolean(item && item.model);
  }

  async function checkOrTest(action, providerId) {
    const provider = AI_PROVIDERS[providerId];
    const session = state.session;
    state.working = { action, provider: providerId };
    clearMessages();
    showStatus(T.working);
    render();
    let reload = false;
    try {
      const call = action === "check" ? api.checkAiProvider : api.testAiProvider;
      const result = normalizeProvider(
        providerId,
        await callApi(() => call(providerId)),
        state.data ? state.data.consentVersion : "",
      );
      if (session !== state.session || !state.data) {
        return;
      }
      // Só o estado do provedor muda: um teste atrasado não religa nada que foi desligado.
      state.loadSeq += 1;
      state.data.providers = state.data.providers.map(
        (item) => (item.id === providerId ? result : item),
      );
      const text = result.modelUnavailable && result.status !== "connected"
        ? aiModelUnavailableText(result.modelUnavailable)
        : aiStatusText(result.status);
      if (action === "check") {
        showStatus(T.checkResult(provider, text));
      } else if (result.status === "connected") {
        showStatus(T.testOk(provider));
      } else {
        showStatus(T.testFailed(provider, text));
      }
    } catch (error) {
      if (session !== state.session) {
        return;
      }
      showError(errorText(error));
      reload = refusedByServer(error);
    } finally {
      if (session === state.session) {
        state.working = null;
        render();
      }
    }
    if (reload) {
      await reloadState();
    }
  }

  // --- Diálogo de ligar (N1 a N10) -------------------------------------------------------------

  function syncConnectivity() {
    const consentBusy = Boolean(state.consent && state.consent.busy);
    // "Ligar" só com N9 marcada e o PC conectado (RF-03, CA-ATA-04).
    const offline = isOffline();
    dom.consentConfirm.disabled = !dom.consentTraining.checked || offline || consentBusy;
    // Sem o PC, o motivo aparece na dica visível do diálogo (#43, CA-43.1).
    if (offline) {
      dom.consentConfirm.setAttribute("aria-describedby", "ai-consent-offline-hint");
    } else {
      dom.consentConfirm.removeAttribute("aria-describedby");
    }
  }

  function openConsent(providerId) {
    const provider = AI_PROVIDERS[providerId];
    const { availability } = state.data.providers.find(({ id }) => id === providerId);
    const experimental = availability === "experimental";
    // `version`: a do aviso que a pessoa lê aqui, mesmo que o estado mude com ele aberto.
    // `sent`: o PUT saiu. `unsure`: o PUT caiu sem resposta e pode ter ligado. `gaveUp`: desistiu
    // com o PUT em andamento.
    state.consent = {
      providerId,
      version: expectedConsentVersion(availability),
      busy: false,
      sent: false,
      unsure: false,
      gaveUp: false,
    };
    dom.consentHeading.textContent = aiNoticeTitle(provider);
    const items = experimental ? aiExperimentalNoticeItems(provider) : aiNoticeItems(provider);
    dom.consentItems.replaceChildren(...items.map(noticeItem));
    dom.consentTraining.checked = false;
    dom.consentTrainingText.textContent = AI_NOTICE_TRAINING_CHECK;
    dom.consentCancel.textContent = AI_NOTICE_NOT_NOW;
    dom.consentConfirm.textContent = AI_NOTICE_TURN_ON;
    dom.consentError.textContent = "";
    syncConnectivity();
    dom.consentDialog.scrollTop = 0;
    // Foco inicial em "Agora não" (N10, spec D8).
    openDialog(dom.consentDialog, { focus: dom.consentCancel });
  }

  // "Agora não", Esc ou sair da aba. Antes de "Ligar": fecha e não grava nada (CA-ATA-04).
  // Depois de "Ligar", desistir vale como "não quero" (review C1): com o PUT em andamento,
  // `confirmConsent` desliga quando ele terminar; com o PUT caído sem resposta, desliga já.
  function giveUpConsent() {
    const consent = state.consent;
    state.consent = null;
    dom.consentTraining.checked = false;
    syncConnectivity();
    closeDialog(dom.consentDialog);
    if (!consent) {
      return;
    }
    // Foco de volta ao "Ligar" pela chave: o botão de antes pode ter saído do DOM (review M1).
    restoreFocus({ action: "on", provider: consent.providerId });
    if (consent.busy) {
      consent.gaveUp = true;
      render(); // "Ligar" segue em "Aguarde…" até o PUT terminar e ser desfeito
    } else if (consent.unsure) {
      undoTurnOn(consent, null);
    }
  }

  async function confirmConsent() {
    const consent = state.consent;
    if (!consent || consent.busy || !dom.consentTraining.checked || isOffline()) {
      return;
    }
    consent.busy = true;
    consent.sent = true;
    const session = state.session;
    // Até o PUT terminar, "Ligar" fica em "Aguarde…" e não reabre o aviso, nem depois de
    // desistir: um segundo "Ligar" correria contra o DELETE que desfaz o primeiro (review C1).
    state.turningOn = consent.providerId;
    dom.consentError.textContent = "";
    syncConnectivity();
    keepConsentFocus(); // "Ligar" travou: o foco vai a "Agora não", a única ação agora
    render();
    let raw;
    try {
      // O reenvio depois de parear (401) também respeita a desistência.
      raw = await callApi(() => (consent.gaveUp
        ? Promise.reject(GAVE_UP)
        : api.turnOnAi(consent.providerId, consent.version)));
    } catch (error) {
      consent.busy = false;
      if (session !== state.session) {
        return;
      }
      endTurnOn();
      if (error === GAVE_UP) {
        return;
      }
      if (isNetworkError(error)) {
        // Sem resposta: o PC pode ter ligado. Nunca dizer "Nada foi alterado" aqui.
        consent.unsure = true;
        if (consent.gaveUp) {
          undoTurnOn(consent, null);
        } else if (state.consent === consent) {
          dom.consentError.textContent = T.turnOnUnconfirmed;
          syncConnectivity();
          keepConsentFocus();
        }
        return;
      }
      // Recusa do servidor: nada foi ligado.
      if (state.consent === consent) {
        dom.consentError.textContent = errorText(error);
        syncConnectivity();
        keepConsentFocus();
      }
      if (refusedByServer(error)) {
        reloadState();
      }
      return;
    }
    consent.busy = false;
    if (session !== state.session) {
      return;
    }
    state.turningOn = null;
    if (consent.gaveUp) {
      undoTurnOn(consent, raw);
      return;
    }
    applyState(raw);
    state.consent = null;
    dom.consentTraining.checked = false;
    closeDialog(dom.consentDialog);
    showStatus(T.turnedOn(AI_PROVIDERS[consent.providerId]));
    state.focusKey = { action: "off", provider: consent.providerId };
    render();
  }

  function endTurnOn() {
    state.turningOn = null;
    render();
  }

  // Com o aviso aberto, o foco não cai no <body> quando "Ligar" trava sem o PC (review M1).
  function keepConsentFocus() {
    const active = document.activeElement;
    if (!active || !dom.consentDialog.contains(active) || active.disabled) {
      dom.consentCancel.focus();
    }
  }

  // Desistiu depois de "Ligar": desliga e mostra o estado que o DELETE devolve. Se não der, a
  // tela mostra a IA ligada, com "Desligar", e diz isso (review C1). `turnedOn` é a resposta do
  // PUT, quando chegou.
  async function undoTurnOn(consent, turnedOn) {
    const session = state.session;
    state.turningOff = consent.providerId;
    render();
    let reload = false;
    try {
      const raw = await callApi(() => api.turnOffAi());
      if (session !== state.session) {
        return;
      }
      applyState(raw);
      showStatus(T.gaveUpTurnedOff);
    } catch (error) {
      if (session !== state.session) {
        return;
      }
      if (turnedOn) {
        applyState(turnedOn);
      } else if (state.data) {
        state.loadSeq += 1;
        state.data = { ...state.data, active: consent.providerId };
      }
      showError(T.gaveUpOffFailed);
      reload = refusedByServer(error);
    } finally {
      if (session === state.session) {
        state.turningOff = null;
        render();
      }
    }
    if (reload) {
      await reloadState();
    }
  }

  function bind() {
    dom.intro.textContent = T.intro;
    if (isPhoneOrigin()) {
      dom.consentItems.before(el("p", { className: "ai-phone-note", text: T.phoneNotice }));
    }
    dom.consentTraining.addEventListener("change", syncConnectivity);
    dom.consentCancel.addEventListener("click", giveUpConsent);
    dom.consentDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      giveUpConsent();
    });
    dom.consentForm.addEventListener("submit", (event) => {
      event.preventDefault();
      confirmConsent();
    });
  }

  // Saiu da aba: nada fica aberto nem pela metade.
  // Verificar ou testar em andamento seguem; na volta, o botão deles aparece em "Aguarde…" e
  // "Desligar" continua valendo (review I1).
  function leave() {
    if (state.consent) {
      giveUpConsent();
    }
    state.viewOpen = false;
    state.loginSeq += 1;
    state.claudeLoginSeq += 1;
    state.claudeLoginSubmitSeq += 1;
    state.claudeLoginSubmitting = false;
    clearClaudeLoginCode();
    stopLoginPolling();
    stopClaudeLoginPolling();
    state.loadSeq += 1;
    state.focusKey = null;
    clearMessages();
  }

  // Desconectar o aparelho: o último estado some da memória, e respostas pendentes também.
  function reset() {
    leave();
    stopLoginPolling();
    stopClaudeLoginPolling();
    clearClaudeLoginCode();
    state.session += 1;
    state.working = null;
    state.turningOff = null;
    state.turningOn = null;
    state.modelSaving = null;
    state.login = null;
    state.loginStarting = false;
    state.loginCanceling = false;
    state.loginSeq += 1;
    state.claudeLogin = null;
    state.claudeLoginStarting = false;
    state.claudeLoginCanceling = false;
    state.claudeLoginSubmitting = false;
    state.claudeLoginSeq += 1;
    state.claudeLoginSubmitSeq += 1;
    state.data = null;
    state.stale = false;
    clearMessages();
    dom.intro.hidden = false;
    dom.panel.replaceChildren();
  }

  bind();
  return { load, leave, reset, syncConnectivity, hasModelChoice };
}
