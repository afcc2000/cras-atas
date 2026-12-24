// Opção "Reduzir transparência" (DC-01, DC-32). Fica só neste aparelho: não vai ao servidor,
// à exportação nem ao log. A V1 só cria o módulo; quem o carrega é a V4.
//
// A raiz recebe data-glass="on" quando a opção está desligada. Sem esse atributo, glass.css
// mantém tudo opaco; por isso, antes deste script e sem script, a tela já nasce opaca.

const REDUCE_TRANSPARENCY_KEY = "cras_reduce_transparency";

let reduceTransparency = false;

function applyToRoot() {
  const root = document.documentElement;
  if (reduceTransparency) {
    root.removeAttribute("data-glass");
  } else {
    root.setAttribute("data-glass", "on");
  }
}

export function initPreferences() {
  try {
    reduceTransparency = localStorage.getItem(REDUCE_TRANSPARENCY_KEY) === "1";
  } catch {
    // Sem localStorage, vale o padrão (desligada) nesta visita, sem erro na tela.
    reduceTransparency = false;
  }
  applyToRoot();
  return reduceTransparency;
}

export function getReduceTransparency() {
  return reduceTransparency;
}

export function setReduceTransparency(value) {
  reduceTransparency = value === true;
  try {
    if (reduceTransparency) {
      localStorage.setItem(REDUCE_TRANSPARENCY_KEY, "1");
    } else {
      localStorage.removeItem(REDUCE_TRANSPARENCY_KEY);
    }
  } catch {
    // Falha ao guardar: a escolha vale só durante esta visita, sem erro na tela.
  }
  applyToRoot();
  return reduceTransparency;
}
