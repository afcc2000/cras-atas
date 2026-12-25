// Captação de áudio no navegador (RF-01/RF-02).
// O microfone só é solicitado por MeetingRecorder.start(), que exige o
// instante em que a pessoa confirmou o aviso de gravação.

const MIME_CANDIDATES = [
  { mimeType: "audio/webm;codecs=opus", extension: ".webm" },
  { mimeType: "audio/webm", extension: ".webm" },
  { mimeType: "audio/mp4;codecs=mp4a.40.2", extension: ".m4a" },
  { mimeType: "audio/mp4", extension: ".m4a" },
  { mimeType: "audio/ogg;codecs=opus", extension: ".ogg" },
];

const AUDIO_BITS_PER_SECOND = 64000;
const TIMESLICE_MS = 1000;
const TICK_MS = 250;
const LEVEL_INTERVAL_MS = 120;
const SILENCE_THRESHOLD_RMS = 0.015;
const SILENCE_ALERT_MS = 4000;

export class ConsentRequiredError extends Error {
  constructor() {
    super("Confirme o aviso de gravação antes de ativar o microfone.");
    this.name = "ConsentRequiredError";
    this.code = "consent_required";
  }
}

export class RecorderError extends Error {
  constructor(code, message, { cause } = {}) {
    super(message);
    this.name = "RecorderError";
    this.code = code;
    if (cause !== undefined) {
      this.cause = cause;
    }
  }
}

export function extensionForMime(mimeType) {
  const base = String(mimeType || "").split(";")[0].trim().toLowerCase();
  if (base === "audio/mp4" || base === "video/mp4" || base === "audio/x-m4a") {
    return ".m4a";
  }
  if (base === "audio/ogg") {
    return ".ogg";
  }
  return ".webm";
}

export function pickRecordingFormat(Recorder = globalThis.MediaRecorder) {
  if (!Recorder) {
    return null;
  }
  if (typeof Recorder.isTypeSupported !== "function") {
    return { mimeType: "", extension: ".webm" };
  }
  for (const candidate of MIME_CANDIDATES) {
    if (Recorder.isTypeSupported(candidate.mimeType)) {
      return { ...candidate };
    }
  }
  // Deixa o navegador escolher; a extensão é corrigida pelo blob final.
  return { mimeType: "", extension: ".webm" };
}

export function recordingSupport(env = globalThis) {
  if (!env.isSecureContext) {
    return { supported: false, reason: "insecure_context" };
  }
  const media = env.navigator && env.navigator.mediaDevices;
  if (!media || typeof media.getUserMedia !== "function") {
    return { supported: false, reason: "no_media_devices" };
  }
  if (typeof env.MediaRecorder !== "function") {
    return { supported: false, reason: "no_media_recorder" };
  }
  return { supported: true, reason: null };
}

export function formatElapsed(ms) {
  const totalSeconds = Math.max(0, Math.floor(Number(ms || 0) / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return [hours, minutes, seconds].map((part) => String(part).padStart(2, "0")).join(":");
}

export function elapsedToIsoDuration(ms) {
  const totalSeconds = Math.max(0, Math.floor(Number(ms || 0) / 1000));
  return `PT${totalSeconds}S`;
}

function mapGetUserMediaError(error) {
  const name = error && error.name;
  if (name === "NotAllowedError" || name === "SecurityError") {
    return new RecorderError(
      "permission_denied",
      "O acesso ao microfone foi negado. Libere o microfone nas permissões do navegador ou importe um arquivo de áudio.",
      { cause: error },
    );
  }
  if (name === "NotFoundError" || name === "OverconstrainedError") {
    return new RecorderError(
      "no_microphone",
      "Nenhum microfone foi encontrado neste aparelho. Importe um arquivo de áudio.",
      { cause: error },
    );
  }
  return new RecorderError(
    "microphone_error",
    "Não foi possível acessar o microfone. Feche outros apps que usam o microfone e tente de novo.",
    { cause: error },
  );
}

export class MeetingRecorder extends EventTarget {
  constructor({ env = globalThis } = {}) {
    super();
    this._env = env;
    this._state = "idle";
    this._stream = null;
    this._recorder = null;
    this._chunks = [];
    this._format = null;
    this._elapsedBeforePause = 0;
    this._segmentStartedAt = 0;
    this._tickTimer = null;
    this._audioContext = null;
    this._audioSource = null;
    this._analyser = null;
    this._levelBuffer = null;
    this._levelTimer = null;
    this._lastLevelAt = 0;
    this._silentMs = 0;
    this._wakeLock = null;
    this._stopPromise = null;
    this._onVisibility = () => {
      if (this._env.document && this._env.document.visibilityState === "visible") {
        this._acquireWakeLock();
      }
    };
  }

  get state() {
    return this._state;
  }

  get elapsedMs() {
    if (this._state === "recording") {
      return this._elapsedBeforePause + (Date.now() - this._segmentStartedAt);
    }
    return this._elapsedBeforePause;
  }

  get hasUnsavedAudio() {
    return this._state === "recording" || this._state === "paused" || this._state === "stopping";
  }

  get wakeLockActive() {
    return Boolean(this._wakeLock && !this._wakeLock.released);
  }

  async start({ consentConfirmedAt } = {}) {
    if (!consentConfirmedAt) {
      throw new ConsentRequiredError();
    }
    if (this._state !== "idle") {
      throw new RecorderError("invalid_state", "Já existe uma gravação em andamento.");
    }
    const support = recordingSupport(this._env);
    if (!support.supported) {
      throw new RecorderError(support.reason, "Este navegador não permite gravar daqui. Importe um arquivo de áudio.");
    }

    this._setState("requesting");
    let stream;
    try {
      stream = await this._env.navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
        video: false,
      });
    } catch (error) {
      this._setState("idle");
      throw mapGetUserMediaError(error);
    }

    const Recorder = this._env.MediaRecorder;
    const format = pickRecordingFormat(Recorder);
    const options = { audioBitsPerSecond: AUDIO_BITS_PER_SECOND };
    if (format && format.mimeType) {
      options.mimeType = format.mimeType;
    }

    let recorder;
    try {
      recorder = new Recorder(stream, options);
    } catch (error) {
      try {
        recorder = new Recorder(stream);
      } catch {
        stopStream(stream);
        this._setState("idle");
        throw new RecorderError("microphone_error", "Este navegador não conseguiu iniciar a gravação.", { cause: error });
      }
    }

    this._stream = stream;
    this._recorder = recorder;
    this._format = format || { mimeType: "", extension: ".webm" };
    this._chunks = [];
    this._elapsedBeforePause = 0;

    recorder.addEventListener("dataavailable", (event) => {
      if (event.data && event.data.size > 0) {
        this._chunks.push(event.data);
      }
    });
    recorder.addEventListener("error", (event) => {
      this._emit("interrupted", { reason: "recorder_error", error: event.error || null });
    });

    for (const track of stream.getAudioTracks()) {
      track.addEventListener("ended", () => {
        if (this._state === "recording" || this._state === "paused") {
          this._emit("interrupted", { reason: "track_ended" });
        }
      });
    }

    recorder.start(TIMESLICE_MS);
    this._segmentStartedAt = Date.now();
    this._setState("recording");
    this._setupLevelMeter(stream);
    this._startTicking();
    if (this._env.document) {
      this._env.document.addEventListener("visibilitychange", this._onVisibility);
    }
    await this._acquireWakeLock();
    return { mimeType: recorder.mimeType || this._format.mimeType, extension: this._format.extension };
  }

  pause() {
    if (this._state !== "recording" || !this._recorder) {
      return false;
    }
    this._recorder.pause();
    this._stopLevelSampling();
    this._elapsedBeforePause += Date.now() - this._segmentStartedAt;
    this._stopTicking();
    this._setState("paused");
    this._emitTick();
    return true;
  }

  resume() {
    if (this._state !== "paused" || !this._recorder) {
      return false;
    }
    this._recorder.resume();
    this._segmentStartedAt = Date.now();
    this._silentMs = 0;
    this._setState("recording");
    if (this._analyser) {
      this._startLevelSampling();
    }
    this._startTicking();
    return true;
  }

  stop() {
    if (this._stopPromise) {
      return this._stopPromise;
    }
    const recorder = this._recorder;
    if (!recorder || (this._state !== "recording" && this._state !== "paused")) {
      return Promise.reject(new RecorderError("invalid_state", "Nenhuma gravação em andamento."));
    }
    if (this._state === "recording") {
      this._elapsedBeforePause += Date.now() - this._segmentStartedAt;
    }
    this._stopTicking();
    this._setState("stopping");

    this._stopPromise = new Promise((resolve) => {
      const finish = () => {
        const mimeType = (recorder.mimeType || this._format.mimeType || "audio/webm").trim();
        const blob = new Blob(this._chunks, { type: mimeType });
        const result = {
          blob,
          mimeType,
          extension: extensionForMime(mimeType),
          durationSec: Math.round(this._elapsedBeforePause / 1000),
        };
        this._teardown();
        this._setState("idle");
        resolve(result);
      };
      if (recorder.state === "inactive") {
        finish();
        return;
      }
      recorder.addEventListener("stop", finish, { once: true });
      try {
        recorder.stop();
      } catch {
        finish();
      }
    });
    return this._stopPromise;
  }

  discard() {
    const recorder = this._recorder;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        // O gravador já parou; nada a liberar além do stream.
      }
    }
    this._chunks = [];
    this._elapsedBeforePause = 0;
    this._stopTicking();
    this._teardown();
    this._setState("idle");
    this._emitTick();
  }

  _teardown() {
    this._stopLevelSampling();
    this._disconnectAudioNodes();
    stopStream(this._stream);
    this._stream = null;
    this._recorder = null;
    this._stopPromise = null;
    if (this._env.document) {
      this._env.document.removeEventListener("visibilitychange", this._onVisibility);
    }
    this._releaseWakeLock();
  }

  async _acquireWakeLock() {
    const wakeLock = this._env.navigator && this._env.navigator.wakeLock;
    if (!wakeLock || typeof wakeLock.request !== "function") {
      this._emit("wakelock", { active: false, supported: false });
      return;
    }
    if (this._state !== "recording" && this._state !== "paused") {
      return;
    }
    if (this.wakeLockActive) {
      return;
    }
    try {
      this._wakeLock = await wakeLock.request("screen");
      this._wakeLock.addEventListener("release", () => {
        this._emit("wakelock", { active: false, supported: true });
      });
      this._emit("wakelock", { active: true, supported: true });
    } catch {
      this._wakeLock = null;
      this._emit("wakelock", { active: false, supported: true });
    }
  }

  _releaseWakeLock() {
    const lock = this._wakeLock;
    this._wakeLock = null;
    if (lock && !lock.released) {
      lock.release().catch(() => {});
    }
  }

  _startTicking() {
    this._stopTicking();
    this._emitTick();
    this._tickTimer = setInterval(() => this._emitTick(), TICK_MS);
  }

  _stopTicking() {
    if (this._tickTimer !== null) {
      clearInterval(this._tickTimer);
      this._tickTimer = null;
    }
  }

  _emitTick() {
    this._emit("tick", { elapsedMs: this.elapsedMs });
  }

  _setupLevelMeter(stream) {
    this._silentMs = 0;
    const AudioContext = this._env.AudioContext || this._env.webkitAudioContext;
    if (typeof AudioContext !== "function") {
      this._emitUnsupportedLevel();
      return;
    }

    try {
      this._audioContext = new AudioContext();
      this._audioSource = this._audioContext.createMediaStreamSource(stream);
      this._analyser = this._audioContext.createAnalyser();
      this._analyser.fftSize = 256;
      this._audioSource.connect(this._analyser);
      this._levelBuffer = new Uint8Array(this._analyser.fftSize);
      if (this._audioContext.state === "suspended") {
        this._audioContext.resume().catch(() => {});
      }
      this._startLevelSampling();
    } catch {
      this._disconnectAudioNodes();
      this._emitUnsupportedLevel();
    }
  }

  _startLevelSampling() {
    this._stopLevelSampling();
    if (!this._analyser || !this._levelBuffer) {
      return;
    }
    this._lastLevelAt = Date.now();
    this._levelTimer = setInterval(() => this._sampleLevel(), LEVEL_INTERVAL_MS);
  }

  _stopLevelSampling() {
    if (this._levelTimer !== null) {
      clearInterval(this._levelTimer);
      this._levelTimer = null;
    }
    this._lastLevelAt = 0;
  }

  _sampleLevel() {
    if (this._state !== "recording" || !this._analyser || !this._levelBuffer) {
      return;
    }
    try {
      this._analyser.getByteTimeDomainData(this._levelBuffer);
    } catch {
      this._stopLevelSampling();
      this._disconnectAudioNodes();
      this._emitUnsupportedLevel();
      return;
    }

    let sumSquares = 0;
    for (const value of this._levelBuffer) {
      const sample = (value - 128) / 128;
      sumSquares += sample * sample;
    }
    const rms = Math.sqrt(sumSquares / this._levelBuffer.length);
    const now = Date.now();
    const elapsedMs = this._lastLevelAt ? Math.max(0, now - this._lastLevelAt) : 0;
    this._lastLevelAt = now;
    this._silentMs = rms < SILENCE_THRESHOLD_RMS ? this._silentMs + elapsedMs : 0;
    this._emit("level", {
      supported: true,
      rms,
      percent: Math.min(100, Math.round(rms * 350)),
      silentMs: this._silentMs,
      isSilent: this._silentMs >= SILENCE_ALERT_MS,
    });
  }

  _emitUnsupportedLevel() {
    this._emit("level", {
      supported: false,
      rms: 0,
      percent: 0,
      silentMs: 0,
      isSilent: false,
    });
  }

  _disconnectAudioNodes() {
    for (const node of [this._audioSource, this._analyser]) {
      if (node && typeof node.disconnect === "function") {
        try {
          node.disconnect();
        } catch {
          // A node may already be disconnected by the browser.
        }
      }
    }
    this._audioSource = null;
    this._analyser = null;
    this._levelBuffer = null;

    const context = this._audioContext;
    this._audioContext = null;
    if (context && typeof context.close === "function") {
      try {
        context.close().catch(() => {});
      } catch {
        // Audio cleanup must not interrupt stopping or discarding a recording.
      }
    }
  }

  _setState(state) {
    if (this._state === state) {
      return;
    }
    this._state = state;
    this._emit("statechange", { state });
  }

  _emit(type, detail) {
    this.dispatchEvent(new CustomEvent(type, { detail }));
  }
}

function stopStream(stream) {
  if (!stream) {
    return;
  }
  for (const track of stream.getTracks()) {
    track.stop();
  }
}

export function protectUnsavedWork(hasUnsavedWork, target = globalThis) {
  const handler = (event) => {
    if (!hasUnsavedWork()) {
      return undefined;
    }
    event.preventDefault();
    event.returnValue = "";
    return "";
  };
  target.addEventListener("beforeunload", handler);
  return () => target.removeEventListener("beforeunload", handler);
}

export function recordingFilename(extension, date = new Date()) {
  const pad = (value) => String(value).padStart(2, "0");
  const stamp = [
    date.getFullYear(),
    pad(date.getMonth() + 1),
    pad(date.getDate()),
    "-",
    pad(date.getHours()),
    pad(date.getMinutes()),
    pad(date.getSeconds()),
  ].join("");
  return `gravacao-${stamp}${extension || ".webm"}`;
}

export function buildMeetingFormData({
  blob,
  filename,
  sourceType,
  consentConfirmed = false,
  title = "",
  expectedSpeakers = null,
  asrProvider = null,
}) {
  const form = new FormData();
  form.append("audio", blob, filename);
  form.append("source_type", sourceType);
  form.append("consent_confirmed", consentConfirmed ? "true" : "false");
  const cleanTitle = String(title || "").trim();
  if (cleanTitle) {
    form.append("title", cleanTitle);
  }
  const speakers = Number.parseInt(String(expectedSpeakers ?? ""), 10);
  if (Number.isInteger(speakers) && speakers >= 1 && speakers <= 20) {
    form.append("expected_speakers", String(speakers));
  }
  if (asrProvider !== null && asrProvider !== undefined && String(asrProvider).trim()) {
    form.append("asr_provider", asrProvider);
  }
  return form;
}

export function saveBlobLocally(blob, filename, doc = globalThis.document) {
  const url = URL.createObjectURL(blob);
  const link = doc.createElement("a");
  link.href = url;
  link.download = filename;
  link.rel = "noopener";
  link.hidden = true;
  doc.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
