const API_PREFIX = "/api/v1";
const API_BASE_STORAGE_KEY = "cras_api_base";

export class ApiError extends Error {
  constructor(message, { status = 0, code = "request_failed", payload = null, cause } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.payload = payload;
    if (cause !== undefined) {
      this.cause = cause;
    }
  }
}

function invalidApiBase() {
  return new ApiError(
    "Informe uma URL http:// ou https:// válida, sem usuário, senha ou caminho adicional.",
    { code: "invalid_api_base" },
  );
}

export function normalizeApiBase(raw) {
  if (raw === null || raw === undefined || raw === "") {
    return "";
  }
  if (typeof raw !== "string" || raw !== raw.trim() || /\s/.test(raw)) {
    throw invalidApiBase();
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw invalidApiBase();
  }

  if (
    (url.protocol !== "http:" && url.protocol !== "https:") ||
    !url.hostname ||
    url.username ||
    url.password ||
    url.search ||
    url.hash
  ) {
    throw invalidApiBase();
  }

  let pathname = url.pathname.replace(/\/+$/, "");
  if (pathname.endsWith(API_PREFIX)) {
    pathname = pathname.slice(0, -API_PREFIX.length);
  }
  if (pathname) {
    throw invalidApiBase();
  }
  return url.origin;
}

function readStoredApiBase() {
  try {
    const raw = globalThis.localStorage?.getItem(API_BASE_STORAGE_KEY);
    if (raw === null || raw === undefined) {
      return null;
    }
    return normalizeApiBase(raw);
  } catch {
    return null;
  }
}

function configuredGlobalApiBase() {
  try {
    return normalizeApiBase(globalThis.CRAS_API_BASE);
  } catch {
    return "";
  }
}

let volatileApiBase = null;

export function getApiBase() {
  const stored = readStoredApiBase();
  if (stored !== null) {
    return stored;
  }
  if (volatileApiBase !== null) {
    return volatileApiBase;
  }
  return configuredGlobalApiBase();
}

export function setApiBase(raw) {
  const base = normalizeApiBase(raw);
  volatileApiBase = base;
  try {
    if (base) {
      globalThis.localStorage?.setItem(API_BASE_STORAGE_KEY, base);
    } else {
      globalThis.localStorage?.removeItem(API_BASE_STORAGE_KEY);
    }
  } catch {
    // Keep the selected base for this page when browser storage is unavailable.
  }
  return base;
}

export function resetApiBase() {
  volatileApiBase = null;
  try {
    globalThis.localStorage?.removeItem(API_BASE_STORAGE_KEY);
  } catch {
    // Reset remains safe when browser storage is unavailable.
  }
}

export function isCrossOrigin(baseUrl = getApiBase()) {
  const base = normalizeApiBase(baseUrl);
  const currentOrigin = globalThis.location?.origin;
  return Boolean(base && currentOrigin && new URL(base).origin !== currentOrigin);
}

export const API_BASE = getApiBase();
function isFormData(value) {
  return typeof FormData !== "undefined" && value instanceof FormData;
}

function isNativeBody(value) {
  return (
    isFormData(value) ||
    (typeof Blob !== "undefined" && value instanceof Blob) ||
    (typeof URLSearchParams !== "undefined" && value instanceof URLSearchParams) ||
    typeof value === "string"
  );
}

function buildUrl(path, query, base = getApiBase()) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) {
      search.set(key, String(value));
    }
  }
  const suffix = search.toString();
  return `${base}${API_PREFIX}${path}${suffix ? `?${suffix}` : ""}`;
}

async function readPayload(response) {
  const contentType = response.headers.get("content-type") ?? "";
  try {
    if (contentType.includes("application/json") || contentType.includes("+json")) {
      return await response.json();
    }
    return await response.text();
  } catch {
    return null;
  }
}

function responseError(response, payload) {
  const envelope = payload && typeof payload === "object" ? payload.error : null;
  const detail = payload && typeof payload === "object" ? payload.detail : null;
  const message =
    (envelope && typeof envelope.message === "string" && envelope.message) ||
    (typeof detail === "string" && detail) ||
    (typeof payload === "string" && payload.trim()) ||
    `A solicitação falhou (HTTP ${response.status}).`;
  const code =
    (envelope && typeof envelope.code === "string" && envelope.code) || "http_error";
  return new ApiError(message, { status: response.status, code, payload });
}

async function request(
  path,
  {
    method = "GET",
    body,
    query,
    signal,
    responseType = "json",
    headers = {},
    apiBase,
  } = {},
) {
  const base = apiBase === undefined ? getApiBase() : normalizeApiBase(apiBase);
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", responseType === "text" ? "text/markdown" : "application/json");

  let requestBody = body;
  if (body !== undefined && !isNativeBody(body)) {
    requestHeaders.set("Content-Type", "application/json");
    requestBody = JSON.stringify(body);
  }

  let response;
  try {
    // Same-origin requests retain credentials: "same-origin"; cross-origin
    // requests opt into cookies only when the configured backend differs.
    response = await fetch(buildUrl(path, query, base), {
      method,
      headers: requestHeaders,
      body: requestBody,
      credentials: isCrossOrigin(base) ? "include" : "same-origin",
      cache: "no-store",
      signal,
    });
  } catch (cause) {
    if (cause && cause.name === "AbortError") {
      throw cause;
    }
    throw new ApiError(
      "Não foi possível conectar ao backend local. Verifique a conexão e tente novamente.",
      { code: "network_error", cause },
    );
  }

  if (!response.ok) {
    throw responseError(response, await readPayload(response));
  }
  if (response.status === 204) {
    return null;
  }
  if (responseType === "text") {
    return response.text();
  }
  try {
    return await response.json();
  } catch (cause) {
    throw new ApiError("O backend retornou uma resposta inválida.", {
      status: response.status,
      code: "invalid_response",
      cause,
    });
  }
}

function meetingPath(meetingId, suffix = "") {
  return `/meetings/${encodeURIComponent(meetingId)}${suffix}`;
}

export function getHealth({ signal } = {}) {
  return request("/health", { signal });
}

export function checkHealthAt(baseUrl, { signal } = {}) {
  const base = normalizeApiBase(baseUrl);
  return request("/health", { signal, apiBase: base });
}

export function pairToken(token, { signal } = {}) {
  return request("/auth/pair", {
    method: "POST",
    body: { token },
    signal,
  });
}

export function pairTicket(ticket, { signal } = {}) {
  return request("/auth/pair", {
    method: "POST",
    body: { ticket },
    signal,
  });
}

export function requestPairTicket({ baseUrl = "", signal } = {}) {
  const normalizedBaseUrl = normalizeApiBase(baseUrl);
  return request("/auth/pair-ticket", {
    method: "POST",
    body: { base_url: normalizedBaseUrl },
    signal,
  });
}

export function logout({ signal } = {}) {
  return request("/auth/logout", { method: "POST", signal });
}

/**
 * Submits caller-owned FormData without consuming or mutating it. The UI can
 * offer an explicit retry after a failed upload instead of silently replaying
 * a POST whose server-side outcome may be unknown.
 */
export function createMeeting(formData, { signal } = {}) {
  if (!isFormData(formData)) {
    throw new TypeError("createMeeting expects a FormData instance.");
  }
  return request("/meetings", {
    method: "POST",
    body: formData,
    signal,
  });
}

export function listMeetings({ q, limit, offset, signal } = {}) {
  return request("/meetings", {
    query: { q, limit, offset },
    signal,
  });
}

export function getMeeting(meetingId, { signal } = {}) {
  return request(meetingPath(meetingId), { signal });
}

/**
 * URL do áudio original para o elemento de mídia do player (RF-10). A sessão vai no cookie,
 * como nas demais chamadas: nada de token na URL, que ficaria no histórico e nos logs.
 */
export function meetingAudioUrl(meetingId) {
  return buildUrl(meetingPath(meetingId, "/audio"));
}

export function getMeetingStatus(meetingId, { signal } = {}) {
  return request(meetingPath(meetingId, "/status"), { signal });
}

// Desliga o destaque "nova" no Histórico (RF-07, #31). 204 sem corpo; idempotente.
export function markMeetingSeen(meetingId, { signal } = {}) {
  return request(meetingPath(meetingId, "/seen"), { method: "POST", signal });
}

export function reprocessMeeting(
  meetingId,
  { expectedSpeakers = null, asrProvider = null, signal } = {},
) {
  const body = { expected_speakers: expectedSpeakers };
  if (asrProvider !== null && asrProvider !== undefined && String(asrProvider).trim()) {
    body.asr_provider = asrProvider;
  }
  return request(meetingPath(meetingId, "/reprocess"), {
    method: "POST",
    body,
    signal,
  });
}

export function updateSpeakers(meetingId, speakers, { signal } = {}) {
  return request(meetingPath(meetingId, "/speakers"), {
    method: "PATCH",
    body: { speakers },
    signal,
  });
}

export function updateMinutes(meetingId, updates, { signal } = {}) {
  return request(meetingPath(meetingId, "/minutes"), {
    method: "PATCH",
    body: updates,
    signal,
  });
}

// `engine` é opcional (spec D5/D14): sem ele o servidor usa o motor ativo; `local` não existe mais.
export function regenerateMinutes(meetingId, { force = false, engine = null, signal } = {}) {
  const body = { force };
  if (engine === "active") {
    body.engine = engine;
  }
  return request(meetingPath(meetingId, "/minutes/regenerate"), {
    method: "POST",
    body,
    signal,
  });
}

// --- Ata com IA (spec D5, plan.md §4.6) -------------------------------------------------------

const AI_PROVIDER_IDS = new Set(["claude", "chatgpt"]);
// Ligar, verificar e testar: só no PC. O servidor exige o acesso direto pelo PC **e** este
// cabeçalho; sozinho ele não libera nada.
const PC_ONLY_HEADERS = Object.freeze({ "X-Cras-Local": "1" });

function aiProviderPath(provider, suffix) {
  if (!AI_PROVIDER_IDS.has(provider)) {
    throw new TypeError("Provedor de IA desconhecido.");
  }
  return `/ai/${provider}${suffix}`;
}

export function getAiSettings({ signal } = {}) {
  return request("/ai", { signal });
}

export function checkAiProvider(provider, { signal } = {}) {
  return request(aiProviderPath(provider, "/check"), {
    method: "POST",
    headers: PC_ONLY_HEADERS,
    signal,
  });
}

export function testAiProvider(provider, { signal } = {}) {
  return request(aiProviderPath(provider, "/test"), {
    method: "POST",
    headers: PC_ONLY_HEADERS,
    signal,
  });
}

export function setAiModel(provider, model, { signal } = {}) {
  return request(aiProviderPath(provider, "/model"), {
    method: "PUT",
    headers: PC_ONLY_HEADERS,
    body: { model },
    signal,
  });
}

// Só depois do aviso lido e da caixa da opção de treino marcada (RF-03).
export function turnOnAi(provider, consentVersion, { signal } = {}) {
  aiProviderPath(provider, "");
  return request("/ai/active", {
    method: "PUT",
    headers: PC_ONLY_HEADERS,
    body: {
      provider,
      consent_version: consentVersion,
      consent_accepted: true,
      training_setting_checked: true,
    },
    signal,
  });
}

// Desligar vale também no celular pareado e pode ser repetido (RF-04, RF-11).
export function turnOffAi({ signal } = {}) {
  return request("/ai/active", { method: "DELETE", signal });
}

// D12: login do ChatGPT por código (RF-15). O `POST` só vale no PC ou no celular pareado
// nas condições da D11; o cabeçalho do PC é o mesmo das outras ações de escrita.
export function startAiLogin({ signal } = {}) {
  return request("/ai/chatgpt/login", {
    method: "POST",
    headers: PC_ONLY_HEADERS,
    signal,
  });
}

export function getAiLogin({ signal } = {}) {
  return request("/ai/chatgpt/login", { signal });
}

export function cancelAiLogin({ signal } = {}) {
  return request("/ai/chatgpt/login", { method: "DELETE", signal });
}

// D13: login do Claude pelo CLI oficial (RF-16, RF-17). Só funciona com CRAS_AI_CLAUDE_LOGIN=true.
// Os POST exigem PC ou celular pareado nas condições da D11.
export function startClaudeLogin({ signal } = {}) {
  return request("/ai/claude/login", {
    method: "POST",
    headers: PC_ONLY_HEADERS,
    signal,
  });
}

export function sendClaudeLoginCode(loginId, code, { signal } = {}) {
  return request("/ai/claude/login/code", {
    method: "POST",
    headers: PC_ONLY_HEADERS,
    body: { login_id: loginId, code },
    signal,
  });
}

export function getClaudeLogin({ signal } = {}) {
  return request("/ai/claude/login", { signal });
}

export function cancelClaudeLogin({ signal } = {}) {
  return request("/ai/claude/login", { method: "DELETE", signal });
}

export function exportMeetingMarkdown(meetingId, { includeTranscript = false, signal } = {}) {
  return request(meetingPath(meetingId, "/export"), {
    query: { format: "markdown", include_transcript: includeTranscript },
    responseType: "text",
    signal,
  });
}

export function deleteMeeting(meetingId, { signal } = {}) {
  return request(meetingPath(meetingId), {
    method: "DELETE",
    signal,
  });
}
