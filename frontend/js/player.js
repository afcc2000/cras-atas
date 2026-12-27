// Player do áudio da reunião (Onda 3, fatia P1; plan.md §4.6, spec D4.3, RF-10).
//
// Módulo isolado: recebe por injeção a URL do áudio, a política de cross-origin e o tratamento
// de erro de mídia. Não importa api.js nem app.js; quem liga o player na ata é app.js (F3).
//
// - O elemento de áudio é criado com `new Audio()` e nunca entra no DOM: a tela da reunião é
//   recriada ao renomear e tirar um elemento de mídia do DOM pausa a reprodução. Só `element`
//   é reanexado pela tela.
// - Nada é baixado antes de tocar: `preload = "none"` e a fonte só é definida no primeiro
//   tocar ou `playFrom`.
// - A duração total vem do backend (`durationSec`): a duração do elemento de mídia é
//   `Infinity` em `webm` gravado no navegador e por isso é ignorada.
// - `stop()` solta o arquivo (pause, remove a fonte, recarrega vazio) antes de excluir a
//   reunião, sair da tela ou desconectar.

import { el, formatClock, setButtonLabel } from "./views.js";

const SEEK_STEP_SEC = 5;
const SEEK_PAGE_SEC = 30;
const HAVE_METADATA = 1;
const PLAY_LABEL = "Tocar";
const PAUSE_LABEL = "Pausar";
const RETRY_LABEL = "Tentar de novo";

/** Tempo falado para leitores de tela: 65 -> "1 min 05 s"; 720 -> "12 min"; 7 -> "7 s". */
export function spokenClock(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value) => String(value).padStart(2, "0");
  if (hours > 0) {
    const parts = [`${hours} h`];
    if (minutes > 0 || secs > 0) {
      parts.push(`${pad(minutes)} min`);
    }
    if (secs > 0) {
      parts.push(`${pad(secs)} s`);
    }
    return parts.join(" ");
  }
  if (minutes > 0) {
    return secs > 0 ? `${minutes} min ${pad(secs)} s` : `${minutes} min`;
  }
  return `${secs} s`;
}

function finiteSeconds(value) {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? number : 0;
}

export function createMeetingPlayer({ audioUrl, crossOrigin, onMediaError, onPlaybackChange } = {}) {
  if (typeof audioUrl !== "function") {
    throw new TypeError("createMeetingPlayer: audioUrl(meetingId) é obrigatório.");
  }
  const wantsCredentials = typeof crossOrigin === "function" ? crossOrigin : () => false;
  const reportMediaError = typeof onMediaError === "function" ? onMediaError : () => {};
  const reportPlaybackChange = typeof onPlaybackChange === "function" ? onPlaybackChange : () => {};

  const audio = new Audio();
  audio.preload = "none";

  let meetingId = null;
  let durationSec = 0;
  let position = 0;
  let pendingSeek = null;
  let sourceSet = false;
  let errorReported = false;
  let disabled = false;
  let dragging = false;
  let dragPointerId = null;
  let modifierKey = false;
  let generation = 0;

  const toggleButton = el("button", {
    className: "audio-player-toggle",
    text: PLAY_LABEL, icon: "tocar",
    attrs: { type: "button" },
    on: { click: () => toggle() },
  });
  const progress = el("progress", {
    className: "audio-player-progress",
    attrs: { "aria-hidden": "true", max: "1", value: "0" },
  });
  const slider = el("input", {
    className: "audio-player-slider",
    attrs: {
      type: "range",
      min: "0",
      max: "0",
      step: "1",
      value: "0",
      "aria-label": "Posição do áudio",
      "aria-valuetext": spokenClock(0),
    },
    on: {
      input: handleSliderInput,
      keydown: handleSliderKey,
      keyup: clearModifier,
      blur: clearModifier,
      pointerdown: handlePointerDown,
      pointermove: handlePointerMove,
      pointerup: handlePointerEnd,
      pointercancel: handlePointerEnd,
    },
  });
  const track = el("div", { className: "audio-player-track" }, [progress, slider]);
  const timeText = el("span", { className: "audio-player-time", attrs: { "aria-hidden": "true" } });
  const errorText = el("p", { className: "audio-player-error-text" });
  const retryButton = el("button", {
    className: "audio-player-retry",
    text: RETRY_LABEL,
    attrs: { type: "button" },
    on: { click: () => retry() },
  });
  const errorBox = el(
    "div",
    { className: "audio-player-error", attrs: { role: "alert", hidden: true } },
    [errorText, retryButton],
  );
  const element = el(
    "section",
    { className: "audio-player glass screen-only", attrs: { "aria-label": "Áudio da reunião" } },
    [el("div", { className: "audio-player-controls" }, [toggleButton, track, timeText]), errorBox],
  );

  audio.addEventListener("loadedmetadata", () => {
    if (pendingSeek !== null) {
      audio.currentTime = pendingSeek;
      pendingSeek = null;
    }
  });
  audio.addEventListener("timeupdate", () => {
    if (!sourceSet || dragging || pendingSeek !== null) {
      return;
    }
    position = clamp(audio.currentTime);
    render();
  });
  audio.addEventListener("play", () => setPlayingLabel(true));
  audio.addEventListener("pause", () => setPlayingLabel(false));
  audio.addEventListener("ended", () => {
    setPlayingLabel(false);
    if (durationSec > 0) {
      position = durationSec;
    }
    render();
  });
  audio.addEventListener("error", () => {
    if (sourceSet) {
      mediaFailed();
    }
  });

  function clamp(seconds) {
    const value = Math.max(0, Number(seconds) || 0);
    return durationSec > 0 ? Math.min(value, durationSec) : value;
  }

  function setPlayingLabel(playing) {
    setButtonLabel(toggleButton, playing ? PAUSE_LABEL : PLAY_LABEL, { icon: playing ? "pausar" : "tocar" });
    reportPlaybackChange(playing, position);
  }

  function render() {
    const max = Math.floor(durationSec);
    slider.max = String(max);
    slider.value = String(Math.floor(position));
    slider.setAttribute(
      "aria-valuetext",
      durationSec > 0
        ? `${spokenClock(position)} de ${spokenClock(durationSec)}`
        : spokenClock(position),
    );
    progress.max = durationSec > 0 ? durationSec : 1;
    progress.value = durationSec > 0 ? position : 0;
    timeText.textContent = `${formatClock(position)} / ${formatClock(durationSec)}`;
  }

  // A fonte só existe a partir do primeiro tocar; o modo de credenciais vem antes dela.
  function ensureSource() {
    if (sourceSet) {
      return;
    }
    if (wantsCredentials()) {
      audio.crossOrigin = "use-credentials";
    } else {
      audio.removeAttribute("crossorigin");
    }
    generation += 1;
    audio.src = audioUrl(meetingId);
    sourceSet = true;
    errorReported = false;
  }

  function releaseSource() {
    generation += 1;
    sourceSet = false;
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    pendingSeek = null;
    errorReported = false;
    setPlayingLabel(false);
  }

  function mediaFailed() {
    if (errorReported) {
      return;
    }
    errorReported = true;
    // Número da fonte que falhou: quem trata o erro confere se ela ainda é a carregada.
    const source = generation;
    audio.pause();
    setPlayingLabel(false);
    reportMediaError(meetingId, source);
  }

  // Falso depois de outro tocar, "Tentar de novo", troca de reunião ou stop().
  function isCurrentSource(source) {
    return sourceSet && source === generation;
  }

  function startPlayback() {
    const source = generation;
    const attempt = audio.play();
    if (attempt && typeof attempt.catch === "function") {
      attempt.catch((error) => {
        // AbortError: a reprodução foi interrompida de propósito (pausa, troca ou stop()).
        // Rejeição de uma fonte que já foi solta também não é erro desta reunião.
        if ((error && error.name === "AbortError") || source !== generation || !sourceSet) {
          return;
        }
        mediaFailed();
      });
    }
  }

  // Depois de um erro de mídia, o próximo tocar pede o arquivo de novo.
  function discardFailedSource() {
    if (sourceSet && (audio.error || errorReported)) {
      releaseSource();
    }
  }

  function seekTo(seconds) {
    position = clamp(seconds);
    if (sourceSet) {
      if (audio.readyState >= HAVE_METADATA) {
        audio.currentTime = position;
        pendingSeek = null;
      } else {
        pendingSeek = position;
      }
    }
    render();
  }

  function canPlay() {
    return !disabled && meetingId !== null;
  }

  function hideError() {
    errorBox.hidden = true;
    errorText.textContent = "";
  }

  // Posiciona e toca no mesmo gesto do clique (o navegador exige o gesto para tocar).
  function playFrom(seconds) {
    if (!canPlay()) {
      return;
    }
    hideError();
    discardFailedSource();
    position = clamp(seconds);
    ensureSource();
    if (audio.readyState >= HAVE_METADATA) {
      audio.currentTime = position;
      pendingSeek = null;
    } else {
      pendingSeek = position;
    }
    render();
    startPlayback();
    if (!audio.paused) {
      setPlayingLabel(true);
    }
  }

  function resume() {
    if (!canPlay()) {
      return;
    }
    hideError();
    discardFailedSource();
    if (!sourceSet) {
      // Posição no fim (End antes do primeiro tocar): tocar recomeça do zero em vez de terminar
      // na hora. `playFrom(seconds)` continua respeitando a posição pedida.
      if (durationSec > 0 && position >= durationSec) {
        position = 0;
        render();
      }
      ensureSource();
      pendingSeek = position > 0 ? position : null;
    }
    startPlayback();
  }

  function toggle() {
    if (!canPlay()) {
      return;
    }
    if (sourceSet && !audio.paused) {
      audio.pause();
      return;
    }
    resume();
  }

  function retry() {
    if (!canPlay()) {
      return;
    }
    releaseSource();
    resume();
    // O botão "Tentar de novo" some junto com o erro; o foco vai para Tocar/Pausar.
    toggleButton.focus();
  }

  // Sair ou excluir: solta o arquivo e some com o erro da tentativa anterior. `load()` com o
  // mesmo id (renomear) não mexe no erro, que continua válido.
  function stop() {
    endDrag();
    releaseSource();
    hideError();
    position = 0;
    render();
  }

  function load(nextMeetingId, nextDurationSec) {
    const id = nextMeetingId === null || nextMeetingId === undefined ? null : String(nextMeetingId);
    if (id !== meetingId) {
      endDrag();
      releaseSource();
      hideError();
      meetingId = id;
      position = 0;
    }
    durationSec = finiteSeconds(nextDurationSec);
    position = clamp(position);
    render();
  }

  function setDisabled(nextDisabled, hintId) {
    disabled = Boolean(nextDisabled);
    if (disabled) {
      // Um arraste em curso termina aqui; reabilitar não o retoma (só um novo pointerdown).
      endDrag();
    }
    if (disabled && sourceSet && !audio.paused) {
      audio.pause();
    }
    toggleButton.disabled = disabled;
    retryButton.disabled = disabled;
    slider.disabled = disabled;
    for (const node of [toggleButton, slider, retryButton]) {
      if (disabled) {
        node.setAttribute("aria-disabled", "true");
      } else {
        node.removeAttribute("aria-disabled");
      }
      if (disabled && hintId) {
        node.setAttribute("aria-describedby", String(hintId));
      } else {
        node.removeAttribute("aria-describedby");
      }
    }
  }

  function showError(message) {
    errorText.textContent = String(message || "");
    errorBox.hidden = false;
    setPlayingLabel(false);
  }

  function clearModifier() {
    modifierKey = false;
  }

  function handleSliderInput() {
    if (disabled || dragging) {
      return;
    }
    if (modifierKey) {
      modifierKey = false;
      render();
      return;
    }
    seekTo(Number(slider.value));
  }

  function handleSliderKey(event) {
    if (disabled) {
      return;
    }
    modifierKey = event.altKey || event.ctrlKey || event.metaKey || event.shiftKey;
    // Atalhos do navegador e do leitor de tela (Alt+Seta, Ctrl+Home...) não movem o áudio.
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
      return;
    }
    const steps = {
      ArrowRight: SEEK_STEP_SEC,
      ArrowUp: SEEK_STEP_SEC,
      ArrowLeft: -SEEK_STEP_SEC,
      ArrowDown: -SEEK_STEP_SEC,
      PageUp: SEEK_PAGE_SEC,
      PageDown: -SEEK_PAGE_SEC,
    };
    if (event.key in steps) {
      seekTo(position + steps[event.key]);
    } else if (event.key === "Home") {
      seekTo(0);
    } else if (event.key === "End") {
      seekTo(durationSec);
    } else {
      return;
    }
    event.preventDefault();
  }

  function positionFromPointer(event) {
    const box = slider.getBoundingClientRect();
    if (!box.width || durationSec <= 0) {
      return position;
    }
    const inset = box.width > 20 ? 10 : 0;
    const usable = Math.max(1, box.width - inset * 2);
    const ratio = Math.min(1, Math.max(0, (event.clientX - (box.left + inset)) / usable));
    return ratio * durationSec;
  }

  function handlePointerDown(event) {
    if (disabled || event.button !== 0) {
      return;
    }
    dragging = true;
    dragPointerId = event.pointerId;
    slider.focus();
    if (typeof slider.setPointerCapture === "function") {
      slider.setPointerCapture(event.pointerId);
    }
    seekTo(positionFromPointer(event));
    event.preventDefault();
  }

  function handlePointerMove(event) {
    if (!dragging || disabled) {
      return;
    }
    // Botão solto fora da janela sem pointerup: o arraste acaba no próximo movimento.
    if (event.buttons === 0) {
      endDrag();
      return;
    }
    seekTo(positionFromPointer(event));
  }

  function handlePointerEnd() {
    endDrag();
  }

  function endDrag() {
    if (!dragging) {
      return;
    }
    dragging = false;
    const pointerId = dragPointerId;
    dragPointerId = null;
    if (typeof slider.hasPointerCapture === "function" && slider.hasPointerCapture(pointerId)) {
      slider.releasePointerCapture(pointerId);
    }
  }

  render();

  return {
    element,
    load,
    playFrom,
    toggle,
    stop,
    setDisabled,
    showError,
    isCurrentSource,
  };
}
