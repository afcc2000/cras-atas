// Teclado do celular (DC-06, DC-24). No iPhone e no Chrome para Android o teclado não encolhe a
// área de layout; visualViewport mostra quanto dela ele cobre. A V1 só cria o módulo; quem o
// carrega é a V4.

const TEXT_INPUT_TYPES = new Set([
  "text",
  "search",
  "email",
  "url",
  "tel",
  "password",
  "number",
]);

// Função pura. Escala diferente de 1 é zoom de pinça, não teclado; aberto pede ao menos 120 px
// cobertos e foco num campo de texto.
export function readKeyboard({ innerHeight, height, offsetTop, scale, typing }) {
  const occupied = scale !== 1 ? 0 : Math.max(0, innerHeight - height - offsetTop);
  const open = occupied >= 120 && typing === true;
  return { open, inset: open ? occupied : 0 };
}

function isTextField(element) {
  if (!element || element.disabled || element.readOnly) {
    return false;
  }
  if (element.isContentEditable || element.tagName === "TEXTAREA") {
    return true;
  }
  if (element.tagName !== "INPUT") {
    return false;
  }
  return TEXT_INPUT_TYPES.has((element.getAttribute("type") || "text").toLowerCase());
}

// Devolve a função que desliga os ouvintes. Sem visualViewport, nada muda.
export function initViewport() {
  const viewport = window.visualViewport;
  if (!viewport) {
    return () => {};
  }
  const root = document.documentElement;
  const update = () => {
    const state = readKeyboard({
      innerHeight: window.innerHeight,
      height: viewport.height,
      offsetTop: viewport.offsetTop,
      scale: scaleSafe(viewport.scale),
      typing: isTextField(document.activeElement),
    });
    if (state.open) {
      root.setAttribute("data-keyboard", "open");
      root.style.setProperty("--keyboard-inset", `${Math.round(state.inset)}px`);
    } else {
      root.removeAttribute("data-keyboard");
      root.style.removeProperty("--keyboard-inset");
    }
  };
  viewport.addEventListener("resize", update);
  viewport.addEventListener("scroll", update);
  document.addEventListener("focusin", update);
  document.addEventListener("focusout", update);
  update();
  return () => {
    viewport.removeEventListener("resize", update);
    viewport.removeEventListener("scroll", update);
    document.removeEventListener("focusin", update);
    document.removeEventListener("focusout", update);
    root.removeAttribute("data-keyboard");
    root.style.removeProperty("--keyboard-inset");
  };
}

function scaleSafe(scale) {
  return typeof scale === "number" && Number.isFinite(scale) ? scale : 1;
}
