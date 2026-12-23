// Aba Ajustes, seção "Ata com IA" (RF-02 a RF-05, RF-11; plan.md §4.9). A rota é
// `configuracoes`; o nome na tela vem de ai-text.js. Texto sempre por textContent.

import * as api from "./api.js";
import { closeDialog, el, formatDateTime, openDialog } from "./views.js";
import {
  AI_CONSENT_VERSION,
  AI_NOT_EVALUATED_TEXT,
  AI_NOTICE_NOT_NOW,
  AI_NOTICE_TRAINING_CHECK,
  AI_NOTICE_TURN_ON,
  AI_PROVIDER_ORDER,
  AI_PROVIDERS,
  AI_SETTINGS_TEXT as T,
  aiHttpErrorText,
  aiNoticeItems,
  aiNoticeTitle,
  aiStatusText,
} from "./ai-text.js";

// Só o que a tela usa, com tipos conferidos. Campo desconhecido não chega à tela (RF-05).
function normalizeProvider(id, raw) {
  const item = raw && typeof raw === "object" ? raw : {};
  return {
    id,
    availability: item.availability === "ready" ? "ready" : "not_evaluated",
    status: typeof item.status === "string" ? item.status : "unknown",
    checkedAt: typeof item.checked_at === "string" ? item.checked_at : null,
  };
}

function normalizeSettings(raw) {
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.providers)) {
    throw new TypeError("Resposta da ata com IA inválida.");
  }
  return {
    active: AI_PROVIDER_ORDER.includes(raw.active_provider) ? raw.active_provider : null,
    managedByEnv: raw.managed_by_env === true,
    canManage: raw.can_manage === true,
    consentVersion: typeof raw.consent_version === "string" ? raw.consent_version : "",
    providers: AI_PROVIDER_ORDER.map((id) => normalizeProvider(
      id,
      raw.providers.find((item) => item && item.id === id),
    )),
  };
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

export function createAiSettings({ dom, callApi, isOffline, isNetworkError, applyConnectivityLock }) {
  const state = {
    data: null,
    stale: false,
    loadSeq: 0,
    busy: false,
    focusKey: null,
    consent: null,
  };

  // --- Mensagens: resultado em role="status", erro em role="alert" (spec D8) ------------------

  function showStatus(message) {
    dom.error.hidden = true;
    dom.error.textContent = "";
    dom.status.textContent = "";
    window.setTimeout(() => {
      dom.status.textContent = message;
    }, 60);
  }

  function showError(message) {
    dom.status.textContent = "";
    dom.error.textContent = message;
    dom.error.hidden = false;
  }

  function clearMessages() {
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
    return el("button", {
      className: primary ? "btn-primary" : "",
      text,
      attrs: { type: "button", "aria-label": label, "data-requires-server": true },
      dataset: { aiAction: action, aiProvider: provider.id },
      on: { click: () => runAction(action, provider.id) },
    });
  }

  function providerItem(data, item) {
    const provider = AI_PROVIDERS[item.id];
    const active = data.active === item.id;
    const ready = item.availability === "ready";
    const heading = el("h4", {
      attrs: { id: `ai-provider-${item.id}-name`, tabindex: "-1" },
      dataset: { aiHeading: item.id },
    }, [provider.name, active ? el("span", { className: "ai-badge", text: T.activeBadge }) : null]);

    const lines = [];
    if (!ready) {
      lines.push(el("p", { className: "ai-availability", text: AI_NOT_EVALUATED_TEXT }));
    }
    lines.push(el("p", { className: "ai-status", text: aiStatusText(item.status) }));
    lines.push(el("p", {
      className: "field-hint",
      text: item.checkedAt ? T.checkedAt(formatDateTime(item.checkedAt)) : T.neverChecked,
    }));

    const buttons = [];
    if (data.canManage) {
      buttons.push(actionButton("check", provider));
      if (ready) {
        buttons.push(actionButton("test", provider));
      }
      const canTurnOn = ready && !active && !data.managedByEnv
        && data.consentVersion === AI_CONSENT_VERSION;
      if (canTurnOn) {
        buttons.push(actionButton("on", provider, { primary: true }));
      }
    } else {
      // Celular pareado (RF-11): vê o estado e desliga; o resto só no PC.
      lines.push(el("p", { className: "ai-pc-only", text: T.pcOnly }));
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

  function render() {
    const data = state.data;
    if (!data) {
      return;
    }
    const nodes = [el("p", { className: "ai-summary" }, [
      el("strong", { text: data.active ? T.summaryOn(AI_PROVIDERS[data.active]) : T.summaryOff }),
    ])];
    if (state.stale) {
      nodes.push(el("p", { className: "notice", text: T.staleOffline }));
    }
    if (data.managedByEnv) {
      nodes.push(el("p", { className: "notice", text: T.managedByEnv }));
    } else if (data.canManage && data.consentVersion !== AI_CONSENT_VERSION) {
      nodes.push(el("p", { className: "notice", text: T.consentOutdated }));
    }
    nodes.push(el("ul", { className: "ai-provider-list" },
      data.providers.map((item) => providerItem(data, item))));
    dom.panel.replaceChildren(...nodes);
    dom.panel.removeAttribute("aria-busy");
    // Botões novos travam sem o PC como os demais `data-requires-server` (#43).
    applyConnectivityLock();
    restoreFocus();
  }

  // O botão tocado é recriado no novo desenho: o foco volta a ele ou, se sumiu, ao nome do
  // provedor. Nunca fica no <body>.
  function restoreFocus() {
    const key = state.focusKey;
    state.focusKey = null;
    if (!key) {
      return;
    }
    const button = dom.panel.querySelector(
      `button[data-ai-action="${key.action}"][data-ai-provider="${key.provider}"]`,
    );
    const target = button && !button.disabled
      ? button
      : dom.panel.querySelector(`[data-ai-heading="${key.provider}"]`);
    if (target) {
      target.focus();
    }
  }

  function setBusy(busy) {
    state.busy = busy;
    for (const button of dom.panel.querySelectorAll("button[data-ai-action]")) {
      button.disabled = busy;
    }
    if (busy) {
      dom.panel.setAttribute("aria-busy", "true");
    } else {
      dom.panel.removeAttribute("aria-busy");
    }
  }

  // --- Leitura do estado -----------------------------------------------------------------------

  async function load() {
    const seq = ++state.loadSeq;
    if (!state.data) {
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

  async function runAction(action, providerId) {
    if (state.busy || !state.data) {
      return;
    }
    if (action === "on") {
      openConsent(providerId);
      return;
    }
    const provider = AI_PROVIDERS[providerId];
    state.focusKey = { action, provider: providerId };
    clearMessages();
    setBusy(true);
    let reload = false;
    try {
      if (action === "off") {
        state.data = normalizeSettings(await callApi(() => api.turnOffAi()));
        state.stale = false;
        showStatus(T.turnedOff);
      } else {
        const call = action === "check" ? api.checkAiProvider : api.testAiProvider;
        const result = normalizeProvider(providerId, await callApi(() => call(providerId)));
        state.data.providers = state.data.providers.map(
          (item) => (item.id === providerId ? result : item),
        );
        const text = aiStatusText(result.status);
        if (action === "check") {
          showStatus(T.checkResult(provider, text));
        } else if (result.status === "connected") {
          showStatus(T.testOk(provider));
        } else {
          showStatus(T.testFailed(provider, text));
        }
      }
    } catch (error) {
      showError(errorText(error));
      // Recusa do servidor (409, 403…): o estado pode ter mudado; relê sem apagar o erro.
      reload = Boolean(error && typeof error.status === "number" && error.status > 0
        && error.status !== 401);
    } finally {
      state.busy = false;
      render();
    }
    if (reload) {
      await load();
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
    state.consent = { providerId, busy: false, opener: document.activeElement };
    dom.consentHeading.textContent = aiNoticeTitle(provider);
    dom.consentItems.replaceChildren(...aiNoticeItems(provider).map(noticeItem));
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

  // "Agora não", Esc ou sair da aba: fecha e não grava nada (CA-ATA-04).
  function giveUpConsent() {
    const consent = state.consent;
    state.consent = null;
    dom.consentTraining.checked = false;
    syncConnectivity();
    closeDialog(dom.consentDialog);
    if (consent && consent.opener && consent.opener.isConnected) {
      consent.opener.focus();
    }
  }

  async function confirmConsent() {
    const consent = state.consent;
    if (!consent || consent.busy || !dom.consentTraining.checked || isOffline()) {
      return;
    }
    consent.busy = true;
    dom.consentError.textContent = "";
    syncConnectivity();
    try {
      const raw = await callApi(() => api.turnOnAi(consent.providerId, AI_CONSENT_VERSION));
      if (state.consent !== consent) {
        return;
      }
      state.data = normalizeSettings(raw);
      state.stale = false;
      state.consent = null;
      dom.consentTraining.checked = false;
      closeDialog(dom.consentDialog);
      showStatus(T.turnedOn(AI_PROVIDERS[consent.providerId]));
      state.focusKey = { action: "off", provider: consent.providerId };
      render();
    } catch (error) {
      if (state.consent === consent) {
        dom.consentError.textContent = errorText(error);
      }
      if (error && typeof error.status === "number" && error.status > 0 && error.status !== 401) {
        load();
      }
    } finally {
      consent.busy = false;
      if (state.consent === consent) {
        syncConnectivity();
      }
    }
  }

  function bind() {
    dom.intro.textContent = T.intro;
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
  function leave() {
    if (state.consent) {
      giveUpConsent();
    }
    state.loadSeq += 1;
    clearMessages();
  }

  // Desconectar o aparelho: o último estado some da memória.
  function reset() {
    leave();
    state.data = null;
    state.stale = false;
    clearMessages();
    dom.panel.replaceChildren();
  }

  bind();
  return { load, leave, reset, syncConnectivity };
}
