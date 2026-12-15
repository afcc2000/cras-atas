const configuredApiBase = globalThis.CRAS_API_BASE;

export const API_BASE =
  typeof configuredApiBase === "string" ? configuredApiBase.replace(/\/+$/, "") : "";

const API_PREFIX = "/api/v1";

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

function buildUrl(path, query) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) {
      search.set(key, String(value));
    }
  }
  const suffix = search.toString();
  return `${API_BASE}${API_PREFIX}${path}${suffix ? `?${suffix}` : ""}`;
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
  } = {},
) {
  const requestHeaders = new Headers(headers);
  requestHeaders.set("Accept", responseType === "text" ? "text/markdown" : "application/json");

  let requestBody = body;
  if (body !== undefined && !isNativeBody(body)) {
    requestHeaders.set("Content-Type", "application/json");
    requestBody = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers: requestHeaders,
      body: requestBody,
      credentials: "same-origin",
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

export function pairToken(token, { signal } = {}) {
  return request("/auth/pair", {
    method: "POST",
    body: { token },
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

export function getMeetingStatus(meetingId, { signal } = {}) {
  return request(meetingPath(meetingId, "/status"), { signal });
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

export function regenerateMinutes(meetingId, { force = false, signal } = {}) {
  return request(meetingPath(meetingId, "/minutes/regenerate"), {
    method: "POST",
    body: { force },
    signal,
  });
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
