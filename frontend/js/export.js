function requireText(value, operation) {
  if (typeof value !== "string") {
    throw new TypeError(`${operation} expects text.`);
  }
  return value;
}

export function formatMinutesPlainText(markdown) {
  return requireText(markdown, "formatMinutesPlainText")
    .replace(/\r\n?/g, "\n")
    .replace(/\\([\\`*_{}\[\]()#+.!|>~-])/g, "$1")
    .replace(/^\s{0,3}#{1,6}\s+/gm, "")
    .replace(/^\s*[-*+]\s+/gm, "• ")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
    .replace(/[*_`]/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

async function fallbackCopy(text) {
  if (typeof document === "undefined" || !document.body) {
    throw new Error("A cópia para a área de transferência não está disponível.");
  }

  const field = document.createElement("textarea");
  field.value = text;
  field.setAttribute("readonly", "");
  field.setAttribute("aria-hidden", "true");
  field.style.position = "fixed";
  field.style.opacity = "0";
  field.style.pointerEvents = "none";
  document.body.appendChild(field);
  field.select();

  let copied = false;
  try {
    copied = document.execCommand("copy");
  } finally {
    field.remove();
  }
  if (!copied) {
    throw new Error("Não foi possível copiar a ata.");
  }
  return true;
}

export async function copyMinutesToClipboard(markdown) {
  const text = formatMinutesPlainText(markdown);
  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      return fallbackCopy(text);
    }
  }
  return fallbackCopy(text);
}

export async function shareMinutes({ title = "Ata de reunião", text, url } = {}) {
  const plainText = formatMinutesPlainText(text);
  if (typeof navigator !== "undefined" && typeof navigator.share === "function") {
    const shareData = { title, text: plainText };
    if (typeof url === "string" && url) {
      shareData.url = url;
    }
    await navigator.share(shareData);
    return true;
  }
  return copyMinutesToClipboard(plainText);
}

function safeMarkdownFilename(filename) {
  const candidate =
    typeof filename === "string" && filename.trim() ? filename.trim() : "ata.md";
  let safe = candidate
    .replace(/[\u0000-\u001f<>:"/\\|?*]/g, "-")
    .replace(/[. ]+$/g, "")
    .trim();
  if (!safe) {
    safe = "ata";
  }
  if (!/\.md$/i.test(safe)) {
    safe = `${safe.replace(/\.[^.]*$/, "")}.md`;
  }
  return safe;
}

export function triggerMarkdownDownload(markdown, filename = "ata.md") {
  const content = requireText(markdown, "triggerMarkdownDownload");
  if (
    typeof document === "undefined" ||
    !document.body ||
    typeof Blob === "undefined" ||
    typeof URL === "undefined" ||
    typeof URL.createObjectURL !== "function"
  ) {
    throw new Error("O download de Markdown não está disponível neste navegador.");
  }

  const blob = new Blob([content], { type: "text/markdown;charset=utf-8" });
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = safeMarkdownFilename(filename);
  link.style.position = "fixed";
  link.style.left = "-9999px";
  link.style.opacity = "0";
  document.body.appendChild(link);
  try {
    link.click();
  } finally {
    link.remove();
    globalThis.setTimeout(() => URL.revokeObjectURL(objectUrl), 0);
  }
  return true;
}

export function triggerPrintPdf() {
  if (typeof window === "undefined" || typeof window.print !== "function") {
    throw new Error("A impressão não está disponível neste navegador.");
  }
  window.print();
  return true;
}
