"""Settings, redaction de logs, schemas de borda e `LocalTokenAuthMiddleware`.

Cobre RNF-02 (pareamento por token) e RNF-06 (sem segredos/PII em logs e no repositorio).
Tokens usados aqui sao valores sinteticos gerados no proprio teste.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import secrets
import threading
from importlib.metadata import version
from pathlib import Path

import pytest
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route
from starlette.testclient import TestClient

from cras_atas import __version__
from cras_atas import auth as auth_module
from cras_atas import config as config_module
from cras_atas.auth import (
    PAIR_TICKET_MAX_FUTURE_SEC,
    PAIR_TICKET_PATH,
    PAIR_TICKET_TTL_SEC,
    PUBLIC_API_PATHS,
    SESSION_COOKIE_NAME,
    TOKEN_HEADER_NAME,
    LocalTokenAuthMiddleware,
    PairingTicketStore,
    create_pair_ticket,
    is_allowed_cross_origin_https,
    is_direct_loopback_request,
    is_https_request,
    normalize_path,
    requires_auth,
    session_cookie_params,
    session_cookie_value,
    verify_session_cookie,
    verify_token,
)
from cras_atas.config import Settings, get_settings, normalize_origin, parse_cors_origins
from cras_atas.logging_utils import (
    LOG_FILE_NAME,
    REDACTED,
    SAFE_FIELDS,
    log_event,
    redact_text,
    setup_logging,
    shutdown_logging,
)
from cras_atas.schemas import (
    ACTIVE_STATUSES,
    EMPTY_SECTION_PLACEHOLDER,
    STAGE_LABELS,
    STAGE_PROGRESS,
    ASRProvider,
    ASRProviderStatusOut,
    ErrorCode,
    HealthResponse,
    MeetingStatus,
    MeetingSummaryOut,
    PairRequest,
    PairTicketRequest,
    PairTicketResponse,
    ReprocessRequest,
    SpeakersPatchRequest,
    SpeakerUpdateItem,
    error_payload,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

PLAN_DEFAULTS = {
    "CRAS_BIND_HOST": "127.0.0.1",
    "CRAS_PORT": "8420",
    "CRAS_CORS_ORIGINS": "",
    "CRAS_DATA_DIR": "./data",
    "CRAS_MODELS_DIR": "",
    "CRAS_ACCESS_TOKEN": "",
    "CRAS_MAX_UPLOAD_MB": "250",
    "CRAS_ASR_PROVIDER": "faster_whisper",
    "CRAS_COHERE_TRANSCRIPT_MODE": "verbatim",
    "CRAS_COHERE_AUTO_DOWNLOAD": "true",
    "CRAS_WHISPER_MODEL": "small",
    "CRAS_WHISPER_COMPUTE_TYPE": "int8",
    "CRAS_CPU_THREADS": "0",
    "CRAS_DIARIZATION_THRESHOLD": "0.55",
    "CRAS_DIARIZATION_MIN_ON": "0.3",
    "CRAS_DIARIZATION_MIN_OFF": "0.5",
    "CRAS_MINUTES_PROVIDER": "local_extractive",
    "CRAS_LLM_BASE_URL": "http://127.0.0.1:11434/v1",
    "CRAS_LLM_MODEL": "",
    "CRAS_LLM_API_KEY": "",
    "CRAS_ALLOW_EXTERNAL_LLM": "false",
    "CRAS_LLM_TIMEOUT_SEC": "45",
    "CRAS_ASSETLINKS_PATH": "",
    "CRAS_LOG_LEVEL": "INFO",
    "CRAS_AI_TIMEOUT_SEC": "180",
    "CRAS_AI_CLAUDE_CLI_PATH": "",
    "CRAS_AI_CODEX_CLI_PATH": "",
    "CRAS_AI_EXPERIMENTAL": "false",
    "CRAS_AI_REMOTE_CONTROL": "true",
    "CRAS_AI_CLAUDE_LOGIN": "false",
    "CRAS_AI_CLAUDE_MODEL": "",
    "CRAS_AI_CHATGPT_MODEL": "",
}


def _read_env_example() -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip()
    return values


# --- Settings ---------------------------------------------------------------------------------


def test_settings_defaults_match_plan() -> None:
    s = Settings(_env_file=None)
    for env_key, expected in PLAN_DEFAULTS.items():
        field = env_key.removeprefix("CRAS_").lower()
        value = getattr(s, field)
        if isinstance(value, bool):
            rendered = str(value).lower()
        elif isinstance(value, Path):
            rendered = "./" + value.as_posix()
        else:
            rendered = str(value)
        assert rendered == expected, env_key
    assert s.auth_required is False
    assert s.is_loopback_bind is True
    assert s.max_upload_bytes == 250 * 1024 * 1024


def test_env_example_matches_settings_without_secrets() -> None:
    example = _read_env_example()
    assert example == PLAN_DEFAULTS
    expected_keys = {f"CRAS_{name.upper()}" for name in Settings.model_fields}
    assert set(example) == expected_keys
    assert example["CRAS_ACCESS_TOKEN"] == ""
    assert example["CRAS_LLM_API_KEY"] == ""


def test_settings_reads_env_and_dotenv(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("CRAS_WHISPER_MODEL=tiny\nCRAS_PORT=9001\n", encoding="utf-8")
    monkeypatch.setenv("CRAS_PORT", "9100")
    monkeypatch.setenv("CRAS_CPU_THREADS", "")
    s = Settings()
    assert s.whisper_model == "tiny"
    assert s.port == 9100
    assert s.cpu_threads == 0
    assert get_settings() is get_settings()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("port", 80),
        ("port", 70000),
        ("max_upload_mb", 0),
        ("max_upload_mb", 501),
        ("whisper_model", "huge"),
        ("minutes_provider", "cloud"),
        ("diarization_threshold", 2.0),
        ("log_level", "TRACE"),
        ("asr_provider", "invalido"),
        ("cohere_transcript_mode", "outro"),
    ],
)
def test_settings_rejects_out_of_range_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})


def test_settings_never_expose_secrets_in_repr() -> None:
    token = secrets.token_hex(16)
    api_key = "sk-" + secrets.token_hex(12)
    s = Settings(_env_file=None, access_token=token, llm_api_key=api_key)
    for text in (repr(s), str(s)):
        assert token not in text
        assert api_key not in text
    assert s.auth_required is True
    assert set(s.secret_values()) == {token, api_key}


def test_settings_derived_paths_and_threads(tmp_path: Path) -> None:
    s = Settings(_env_file=None, data_dir=tmp_path / "d", cpu_threads=3)
    assert s.db_path == tmp_path / "d" / "db" / "cras_atas.sqlite3"
    assert s.audio_root_dir == tmp_path / "d" / "audio"
    assert s.logs_dir == tmp_path / "d" / "logs"
    assert s.effective_cpu_threads == 3
    auto = Settings(_env_file=None).effective_cpu_threads
    assert 1 <= auto <= 8


def test_models_dir_resolution_and_diarization_readiness(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    shared = tmp_path / "shared"
    monkeypatch.setattr(config_module, "shared_models_root", lambda: shared)
    data_dir = tmp_path / "data"

    s = Settings(_env_file=None, data_dir=data_dir)
    assert s.resolve_models_dir() == shared
    assert s.whisper_cache_dir() == shared / "whisper"
    assert s.segmentation_model_path() == (
        shared / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"
    )
    assert s.embedding_model_path() == shared / "nemo_en_titanet_small.onnx"
    assert s.is_diarization_ready() is False

    local = data_dir / "models"
    seg = local / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"
    seg.parent.mkdir(parents=True)
    seg.write_bytes(b"onnx")
    (local / "nemo_en_titanet_small.onnx").write_bytes(b"")
    assert s.resolve_models_dir() == shared
    (local / "nemo_en_titanet_small.onnx").write_bytes(b"onnx")
    assert s.resolve_models_dir() == local
    assert s.is_diarization_ready() is True

    explicit = Settings(_env_file=None, data_dir=data_dir, models_dir=str(tmp_path / "x"))
    assert explicit.resolve_models_dir() == tmp_path / "x"
    assert explicit.is_diarization_ready() is False


@pytest.mark.parametrize(
    ("provider", "url", "allow", "is_local", "external"),
    [
        ("openai_compatible", "http://127.0.0.1:11434/v1", False, True, False),
        ("openai_compatible", "http://localhost:8080/v1", True, True, False),
        ("openai_compatible", "http://[::1]:8080/v1", False, True, False),
        ("openai_compatible", "https://api.example.com/v1", False, False, False),
        ("openai_compatible", "https://api.example.com/v1", True, False, True),
        ("local_extractive", "https://api.example.com/v1", True, False, False),
    ],
)
def test_llm_external_guardrail(
    provider: str, url: str, allow: bool, is_local: bool, external: bool
) -> None:
    s = Settings(
        _env_file=None, minutes_provider=provider, llm_base_url=url, allow_external_llm=allow
    )
    assert s.is_llm_url_local() is is_local
    assert s.is_external_llm_active() is external


def test_gitignore_blocks_private_and_generated_paths() -> None:
    lines = {
        line.strip()
        for line in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }
    required = {"data/", ".env", "!.env.example", ".venv/", ".tools/", "*.sqlite3", "*.onnx",
                "*.wav", "*.webm", "*.m4a", "*.log", "*.onnx.data", "*.bsgz", "*.f32"}
    assert required <= lines


# --- Motor ASR alternativo Cohere (ADR-0006) ------------------------------------------------


def _write_cohere_bundle(root: Path, *, skip: str | None = None, empty: str | None = None) -> None:
    for rel_path in config_module.COHERE_REQUIRED_FILES:
        if rel_path == skip:
            continue
        target = root / config_module.COHERE_MODEL_DIRNAME / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"" if rel_path == empty else b"synthetic marker")


def test_cohere_settings_defaults_and_overrides() -> None:
    s = Settings(_env_file=None)
    assert s.asr_provider == "faster_whisper"
    assert s.cohere_transcript_mode == "verbatim"
    assert s.cohere_auto_download is True

    custom = Settings(
        _env_file=None,
        asr_provider="cohere_transcribe",
        cohere_transcript_mode="clean",
        cohere_auto_download=False,
    )
    assert custom.asr_provider == "cohere_transcribe"
    assert custom.cohere_transcript_mode == "clean"
    assert custom.cohere_auto_download is False


def test_cohere_settings_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CRAS_ASR_PROVIDER", "cohere_transcribe")
    monkeypatch.setenv("CRAS_COHERE_TRANSCRIPT_MODE", "clean")
    monkeypatch.setenv("CRAS_COHERE_AUTO_DOWNLOAD", "false")
    s = Settings(_env_file=None)
    assert (s.asr_provider, s.cohere_transcript_mode, s.cohere_auto_download) == (
        "cohere_transcribe", "clean", False,
    )


def test_cohere_constants_match_plan() -> None:
    assert config_module.COHERE_MODEL_DIRNAME == "cohere-transcribe-2.0-nano"
    assert config_module.COHERE_MODEL_NAME == "cohere-transcribe-2.0-nano"
    assert config_module.COHERE_DOWNLOAD_SIZE_MB == 340
    files = config_module.COHERE_REQUIRED_FILES
    assert len(files) == 13
    assert len(set(files)) == 13
    assert {"LICENSE", "NOTICE.md"}.isdisjoint(files)
    for rel_path in files:
        assert not Path(rel_path).is_absolute()
        assert ".." not in Path(rel_path).parts


def test_cohere_model_dir_and_readiness(tmp_path: Path) -> None:
    models = tmp_path / "models"
    s = Settings(_env_file=None, data_dir=tmp_path / "data", models_dir=str(models))
    assert s.cohere_model_dir() == models / "cohere-transcribe-2.0-nano"
    assert s.is_cohere_ready() is False
    assert config_module.has_cohere_model(models) is False

    _write_cohere_bundle(models, skip="decoder/model.onnx.data")
    assert s.is_cohere_ready() is False

    _write_cohere_bundle(models, empty="frontend.f32")
    assert s.is_cohere_ready() is False

    _write_cohere_bundle(models)
    assert s.is_cohere_ready() is True
    assert config_module.has_cohere_model(models) is True


def test_effective_asr_model_follows_provider() -> None:
    default = Settings(_env_file=None, whisper_model="tiny")
    assert default.effective_asr_model() == "tiny"
    assert default.effective_asr_model("faster_whisper") == "tiny"
    assert default.effective_asr_model("cohere_transcribe") == "cohere-transcribe-2.0-nano"

    cohere = Settings(_env_file=None, asr_provider="cohere_transcribe", whisper_model="base")
    assert cohere.effective_asr_model() == "cohere-transcribe-2.0-nano"
    assert cohere.effective_asr_model(None) == "cohere-transcribe-2.0-nano"
    assert cohere.effective_asr_model("faster_whisper") == "base"


def test_runtime_has_no_pyav_or_torch_and_onnxruntime_is_recent() -> None:
    assert importlib.util.find_spec("av") is None
    assert importlib.util.find_spec("torch") is None
    major, minor = (int(part) for part in version("onnxruntime").split(".")[:2])
    assert (major, minor) >= (1, 28)


# --- Logs (RNF-06) -----------------------------------------------------------------------------


def _log_lines(settings: Settings) -> list[dict[str, object]]:
    text = (settings.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def test_logs_are_json_and_redact_secrets_and_pii(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    token = secrets.token_hex(16)
    api_key = "sk-" + secrets.token_hex(12)
    s = Settings(
        _env_file=None, data_dir=tmp_path / "data", access_token=token, llm_api_key=api_key
    )
    logger = setup_logging(s)
    try:
        log_event(
            logger,
            "meeting_completed",
            meeting_id="m-1",
            stage="completed",
            duration_ms=1500,
            model="small",
            transcript="frase falada sigilosa",
            speaker_name="Maria Sigilosa",
        )
        logger.warning("falha ao parear token=%s chave %s", token, api_key)
        logger.info("cabecalho X-Cras-Token: %s", "valor-arbitrario")
        try:
            raise RuntimeError("texto falado sigiloso")
        except RuntimeError:
            log_event(logger, "stage_failed", logging.ERROR, exc_info=True, error_code="x")
    finally:
        shutdown_logging(logger)

    entries = _log_lines(s)
    raw = (s.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8") + capsys.readouterr().out
    for forbidden in (token, api_key, "frase falada", "Maria Sigilosa", "valor-arbitrario",
                      "texto falado"):
        assert forbidden not in raw
    first = entries[0]
    assert first["event"] == "meeting_completed"
    assert first["meeting_id"] == "m-1"
    assert first["duration_ms"] == 1500
    assert first["transcript"] == REDACTED
    assert first["speaker_name"] == REDACTED
    assert entries[-1]["exc_type"] == "RuntimeError"
    assert "Traceback" not in raw


def test_safe_fields_allow_asr_metadata_but_still_redact_pii(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert {"asr_provider", "asr_model"} <= SAFE_FIELDS
    for pii_field in ("transcript", "text", "speaker_name", "display_name", "title", "summary"):
        assert pii_field not in SAFE_FIELDS
    s = Settings(_env_file=None, data_dir=tmp_path / "data")
    logger = setup_logging(s)
    try:
        log_event(
            logger,
            "asr_started",
            meeting_id="m-2",
            asr_provider="cohere_transcribe",
            asr_model="cohere-transcribe-2.0-nano",
            transcript="frase falada sigilosa",
            speaker_name="Maria Sigilosa",
        )
    finally:
        shutdown_logging(logger)

    entry = _log_lines(s)[0]
    raw = (s.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8") + capsys.readouterr().out
    assert entry["asr_provider"] == "cohere_transcribe"
    assert entry["asr_model"] == "cohere-transcribe-2.0-nano"
    assert entry["transcript"] == REDACTED
    assert entry["speaker_name"] == REDACTED
    assert "frase falada" not in raw
    assert "Maria Sigilosa" not in raw


def test_redact_text_patterns() -> None:
    hex_token = secrets.token_hex(16)
    assert hex_token not in redact_text(f"pair {hex_token}")
    assert "abc" not in redact_text("Authorization: Bearer abc.def")
    assert "segredo" not in redact_text("api_key=segredo&x=1")
    assert "fixo" not in redact_text("valor fixo", secrets=["fixo"])
    assert redact_text("reuniao m-1 concluida") == "reuniao m-1 concluida"


# --- Schemas de borda --------------------------------------------------------------------------


def test_schema_contract_constants_and_validation() -> None:
    assert EMPTY_SECTION_PLACEHOLDER == "Nenhuma registrada na transcrição"
    assert set(HealthResponse.model_fields) == {
        "status", "version", "auth_required", "asr_model", "diarization_ready",
        "minutes_provider", "external_llm_active", "queue_depth", "disk_free_mb",
        "asr_provider", "asr_providers",
    }
    assert set(ASRProviderStatusOut.model_fields) == {
        "id", "label", "model", "ready", "is_default", "download_size_mb",
    }
    assert [p.value for p in ASRProvider] == ["faster_whisper", "cohere_transcribe"]
    assert MeetingStatus.PREPARING_MODEL.value == "preparing_model"
    assert MeetingStatus.PREPARING_MODEL in ACTIVE_STATUSES
    assert STAGE_LABELS[MeetingStatus.PREPARING_MODEL] == "Preparando modelo de transcrição"
    assert STAGE_PROGRESS[MeetingStatus.PREPARING_MODEL] == 25
    statuses = list(MeetingStatus)
    assert statuses.index(MeetingStatus.DECODING) + 1 == statuses.index(
        MeetingStatus.PREPARING_MODEL
    )
    assert statuses.index(MeetingStatus.PREPARING_MODEL) + 1 == statuses.index(
        MeetingStatus.TRANSCRIBING
    )
    assert ErrorCode.ASR_MODEL_UNAVAILABLE.value == "asr_model_unavailable"
    assert ErrorCode.ASR_FAILED.value == "asr_failed"
    assert ErrorCode.RATE_LIMITED.value == "rate_limited"
    assert ReprocessRequest().asr_provider is None
    assert ReprocessRequest(asr_provider="cohere_transcribe").asr_provider is (
        ASRProvider.COHERE_TRANSCRIBE
    )
    with pytest.raises(ValidationError):
        ReprocessRequest(asr_provider="invalido")
    assert MeetingSummaryOut.model_fields["asr_provider"].default is ASRProvider.FASTER_WHISPER
    assert error_payload("not_found", "x") == {"error": {"code": "not_found", "message": "x"}}
    assert SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="  Ana \t Lu ").display_name \
        == "Ana Lu"
    for bad in ({"speaker_key": "SPEAKER_1", "display_name": "A"},
                {"speaker_key": "SPEAKER_01", "display_name": "   "},
                {"speaker_key": "SPEAKER_01", "display_name": "x" * 81}):
        with pytest.raises(ValidationError):
            SpeakerUpdateItem(**bad)
    with pytest.raises(ValidationError):
        SpeakersPatchRequest(
            speakers=[
                SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="A"),
                SpeakerUpdateItem(speaker_key="SPEAKER_01", display_name="B"),
            ]
        )
    assert __version__


# --- LocalTokenAuthMiddleware (RNF-02) -----------------------------------------------------


def _build_app(token: str) -> Starlette:
    async def ok(request: Request) -> Response:
        return PlainTextResponse("ok")

    async def pair(request: Request) -> Response:
        response = JSONResponse({"paired": True})
        response.set_cookie(
            value=session_cookie_value(token),
            **session_cookie_params(secure=is_https_request(request.scope)),
        )
        return response

    app = Starlette(
        routes=[
            Route("/api/v1/health", ok),
            Route("/api/v1/auth/pair", pair, methods=["POST"]),
            Route("/api/v1/auth/logout", ok, methods=["POST"]),
            Route("/api/v1/meetings", ok, methods=["GET", "POST"]),
            Route("/index.html", ok),
        ]
    )
    app.add_middleware(LocalTokenAuthMiddleware, access_token=token)
    return app


@pytest.fixture
def token() -> str:
    return secrets.token_hex(32)


def test_auth_disabled_when_token_not_configured() -> None:
    client = TestClient(_build_app(""))
    assert client.get("/api/v1/meetings").status_code == 200


def test_auth_rejects_api_without_credentials(token: str) -> None:
    client = TestClient(_build_app(token))
    response = client.get("/api/v1/meetings")
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": response.json()["error"]["message"]}
    }
    assert response.headers["cache-control"] == "no-store"
    assert token not in response.text
    assert client.post("/api/v1/meetings").status_code == 401
    wrong = client.get("/api/v1/meetings", headers={TOKEN_HEADER_NAME: token[:-1] + "x"})
    assert wrong.status_code == 401


def test_auth_public_paths_and_static_stay_open(token: str) -> None:
    client = TestClient(_build_app(token))
    assert client.get("/api/v1/health").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200
    assert client.get("/index.html").status_code == 200
    expected_public = {"/api/v1/health", "/api/v1/auth/pair", "/api/v1/auth/logout"}
    assert expected_public == PUBLIC_API_PATHS


def test_auth_header_token_grants_access(token: str) -> None:
    client = TestClient(_build_app(token))
    assert client.get("/api/v1/meetings", headers={TOKEN_HEADER_NAME: token}).status_code == 200


def test_auth_pair_cookie_is_httponly_strict_and_not_raw_token(token: str) -> None:
    client = TestClient(_build_app(token), base_url="http://127.0.0.1")
    response = client.post("/api/v1/auth/pair")
    cookie_header = response.headers["set-cookie"]
    assert f"{SESSION_COOKIE_NAME}=" in cookie_header
    assert "HttpOnly" in cookie_header
    assert "samesite=strict" in cookie_header.lower()
    assert "secure" not in cookie_header.lower()
    assert token not in cookie_header
    assert client.get("/api/v1/meetings").status_code == 200

    raw_cookie = TestClient(_build_app(token), cookies={SESSION_COOKIE_NAME: token})
    assert raw_cookie.get("/api/v1/meetings").status_code == 401

    https = TestClient(_build_app(token), base_url="http://127.0.0.1")
    behind_proxy = https.post("/api/v1/auth/pair", headers={"X-Forwarded-Proto": "https"})
    assert "secure" in behind_proxy.headers["set-cookie"].lower()


def test_auth_rotated_token_invalidates_old_session(token: str) -> None:
    old_cookie = session_cookie_value(token)
    client = TestClient(
        _build_app(secrets.token_hex(32)), cookies={SESSION_COOKIE_NAME: old_cookie}
    )
    assert client.get("/api/v1/meetings").status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/meetings",
        "//api/v1/meetings",
        "/API/v1/Meetings",
        "/api/v1/meetings/",
        "/api/v1/health/../meetings",
        "/api/v1/health/x",
        "\\api\\v1\\meetings",
        "/api",
    ],
)
def test_auth_path_tricks_fail_closed(path: str) -> None:
    assert requires_auth(path) is True


@pytest.mark.parametrize(
    "path", ["/api/v1/health", "/api/v1/health/", "//api//v1//auth/pair", "/", "/index.html"]
)
def test_auth_public_or_static_paths(path: str) -> None:
    assert requires_auth(path) is False


def test_auth_uppercase_api_path_is_blocked_end_to_end(token: str) -> None:
    client = TestClient(_build_app(token))
    assert client.get("/API/v1/meetings").status_code == 401
    assert normalize_path("//API//v1/") == "/api/v1"


def test_auth_helpers_constant_time_and_https_detection(token: str) -> None:
    assert verify_token(token, token) is True
    assert verify_token("", token) is False
    assert verify_token(token, "") is False
    assert verify_session_cookie(session_cookie_value(token), token) is True
    assert verify_session_cookie(token, token) is False
    assert is_https_request({"type": "http", "scheme": "https", "headers": []}) is True
    assert is_https_request(
        {"type": "http", "scheme": "http", "headers": [(b"x-forwarded-proto", b"https, http")]}
    ) is True
    assert is_https_request({"type": "http", "scheme": "http", "headers": []}) is False
    params = session_cookie_params(secure=True)
    assert params["httponly"] is True
    assert params["samesite"] == "strict"
    assert params["secure"] is True


# --- CORS opt-in (RF-M02, MOB-SEC-01) --------------------------------------------------------


def test_cors_origins_default_is_off_and_normalizes_exact_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert Settings(_env_file=None).cors_origins_list == ()
    s = Settings(
        _env_file=None,
        cors_origins=" HTTPS://Celular.Example/ , http://localhost:5173,https://celular.example:443",
    )
    assert s.cors_origins_list == ("https://celular.example", "http://localhost:5173")
    assert s.cors_origins == "https://celular.example,http://localhost:5173"
    monkeypatch.setenv("CRAS_CORS_ORIGINS", "https://app.example:8443")
    assert Settings(_env_file=None).cors_origins_list == ("https://app.example:8443",)
    assert normalize_origin("http://[::1]:80") == "http://[::1]"
    assert parse_cors_origins("") == ()


@pytest.mark.parametrize(
    "raw",
    [
        "*",
        "https://*.example",
        "null",
        "ftp://celular.example",
        "celular.example",
        "https://",
        "https://celular.example/app",
        "https://celular.example?x=1",
        "https://celular.example#x",
        "https://usuario@celular.example",
        "https://celular.example:99999",
        "https://celular.example,,https://outro.example",
        "https://celular.example, *",
    ],
)
def test_cors_origins_reject_wildcard_and_non_origins(raw: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=raw)


def test_cors_wildcard_from_env_blocks_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CRAS_CORS_ORIGINS", "*")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


# --- Ticket efemero de pareamento (RF-M03, MOB-SEC-02) ----------------------------------------

NOW = 1_800_000_000


def test_pair_ticket_format_never_contains_token(token: str) -> None:
    ticket = create_pair_ticket(token, now=NOW)
    version_tag, exp, nonce, signature = ticket.split(".")
    assert version_tag == "v1"
    assert int(exp) == NOW + PAIR_TICKET_TTL_SEC == NOW + 300
    assert len(nonce) == 16
    assert len(signature) == 32
    assert token not in ticket
    assert token[:16] not in ticket
    assert create_pair_ticket(token, now=NOW) != ticket  # nonce aleatorio
    assert PAIR_TICKET_PATH not in PUBLIC_API_PATHS


@pytest.mark.parametrize("ttl", [0, -1, PAIR_TICKET_MAX_FUTURE_SEC + 1])
def test_pair_ticket_rejects_bad_ttl(token: str, ttl: int) -> None:
    with pytest.raises(ValueError, match="ttl_sec"):
        create_pair_ticket(token, ttl_sec=ttl, now=NOW)


def test_pair_ticket_requires_configured_token() -> None:
    with pytest.raises(ValueError, match="CRAS_ACCESS_TOKEN"):
        create_pair_ticket("", now=NOW)


def test_pair_ticket_is_single_use_and_expires(token: str) -> None:
    store = PairingTicketStore()
    ticket = create_pair_ticket(token, now=NOW)
    assert store.consume(ticket, token, now=NOW + 10) is True
    assert store.consume(ticket, token, now=NOW + 11) is False  # reuso

    late = create_pair_ticket(token, now=NOW)
    assert store.consume(late, token, now=NOW + PAIR_TICKET_TTL_SEC) is True  # limite inclusivo
    expired = create_pair_ticket(token, now=NOW)
    assert store.consume(expired, token, now=NOW + PAIR_TICKET_TTL_SEC + 1) is False
    assert store.consume(expired, "", now=NOW) is False


def test_pair_ticket_rejects_far_future_expiry(token: str) -> None:
    store = PairingTicketStore()
    ticket = create_pair_ticket(token, ttl_sec=PAIR_TICKET_MAX_FUTURE_SEC, now=NOW)
    assert store.consume(ticket, token, now=NOW - 1) is False  # exp > agora + 600
    assert store.consume(ticket, token, now=NOW) is True


def test_pair_ticket_rejects_forgery_and_tampering(token: str) -> None:
    store = PairingTicketStore()
    ticket = create_pair_ticket(token, now=NOW)
    version_tag, exp, nonce, signature = ticket.split(".")
    flipped = "0" if signature[0] != "0" else "1"
    forged = [
        create_pair_ticket(secrets.token_hex(32), now=NOW),  # outro token
        f"{version_tag}.{int(exp) + 60}.{nonce}.{signature}",  # validade estendida
        f"{version_tag}.{exp}.{nonce[::-1]}.{signature}",  # outro nonce
        f"{version_tag}.{exp}.{nonce}.{flipped}{signature[1:]}",
        f"{version_tag}.{exp}.{nonce}.{signature.upper()}",
        f"v2.{exp}.{nonce}.{signature}",
        f"{ticket}.extra",
        f" {ticket}",
        ticket[:-1],
        "",
        "v1...",
        token,
    ]
    for candidate in forged:
        assert store.consume(candidate, token, now=NOW + 1) is False, candidate
    assert len(store) == 0  # nada invalido entra no registro
    assert store.consume(ticket, token, now=NOW + 1) is True


def test_pair_ticket_store_purges_expired_and_fails_closed_when_full(token: str) -> None:
    store = PairingTicketStore(max_entries=2)
    first = create_pair_ticket(token, ttl_sec=10, now=NOW)
    second = create_pair_ticket(token, ttl_sec=10, now=NOW)
    third = create_pair_ticket(token, ttl_sec=10, now=NOW)
    assert store.consume(first, token, now=NOW) is True
    assert store.consume(second, token, now=NOW) is True
    assert store.consume(third, token, now=NOW) is False  # cheio: falha fechado
    fresh = create_pair_ticket(token, ttl_sec=10, now=NOW + 20)
    assert store.consume(fresh, token, now=NOW + 20) is True  # expirados purgados
    assert len(store) == 1
    with pytest.raises(ValueError, match="max_entries"):
        PairingTicketStore(max_entries=0)


def test_pairing_rate_limiter_uses_bounded_sliding_windows() -> None:
    limiter = auth_module.PairingRateLimiter()

    for now in range(100, 110):
        assert limiter.check_pair("192.0.2.10", now=now) == 0
        limiter.record_pair_failure("192.0.2.10", now=now)

    assert limiter.check_pair("192.0.2.10", now=110) == 50
    assert limiter.check_pair("192.0.2.10", now=160) == 0

    global_limiter = auth_module.PairingRateLimiter()
    for index in range(30):
        client_ip = f"192.0.2.{index + 1}"
        now = 200 + index
        assert global_limiter.check_pair(client_ip, now=now) == 0
        global_limiter.record_pair_failure(client_ip, now=now)

    assert global_limiter.check_pair("198.51.100.1", now=229) == 31
    assert global_limiter.check_pair("198.51.100.1", now=260) == 0


def test_pairing_rate_limiter_limits_ticket_issuance_and_key_cardinality() -> None:
    limiter = auth_module.PairingRateLimiter(max_keys=2)

    for now in range(100, 110):
        assert limiter.check_and_record_pair_ticket("192.0.2.10", now=now) == 0
    assert limiter.check_and_record_pair_ticket("192.0.2.10", now=110) == 50
    assert limiter.check_and_record_pair_ticket("192.0.2.10", now=160) == 0

    assert limiter.check_and_record_pair_ticket("198.51.100.1", now=160) == 0
    assert limiter.check_and_record_pair_ticket("203.0.113.1", now=161) == 60
    assert len(limiter) == 2
    assert limiter.check_and_record_pair_ticket("203.0.113.1", now=220) == 0
    assert len(limiter) == 1

    with pytest.raises(ValueError, match="max_keys"):
        auth_module.PairingRateLimiter(max_keys=0)


def test_rate_limited_response_has_retry_and_no_store_headers() -> None:
    response = auth_module.rate_limited_response(0)

    assert response.status_code == 429
    assert json.loads(response.body) == {
        "error": {
            "code": "rate_limited",
            "message": "Muitas tentativas em pouco tempo. Aguarde antes de tentar novamente.",
        }
    }
    assert response.headers["retry-after"] == "1"
    assert response.headers["cache-control"] == "no-store"


def test_pair_ticket_concurrent_consumption_accepts_exactly_once(token: str) -> None:
    store = PairingTicketStore()
    ticket = create_pair_ticket(token)
    results: list[bool] = []
    barrier = threading.Barrier(8)

    def worker() -> None:
        barrier.wait()
        results.append(store.consume(ticket, token))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [False] * 7 + [True]


def test_pair_ticket_is_redacted_from_logs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], token: str
) -> None:
    ticket = create_pair_ticket(token)
    assert ticket not in redact_text(f"link https://celular.example/#pair={ticket}")
    assert ticket not in redact_text(f"ticket={ticket}")
    assert "pair_method" in SAFE_FIELDS
    assert "ticket" not in SAFE_FIELDS
    s = Settings(_env_file=None, data_dir=tmp_path / "data", access_token=token)
    logger = setup_logging(s)
    try:
        log_event(logger, "pair_failed", pair_method="ticket", ticket=ticket)
        logger.warning("ticket recebido %s", ticket)
    finally:
        shutdown_logging(logger)
    raw = (s.logs_dir / LOG_FILE_NAME).read_text(encoding="utf-8") + capsys.readouterr().out
    assert ticket not in raw
    assert ticket.split(".")[3] not in raw
    assert _log_lines(s)[0]["pair_method"] == "ticket"


# --- Loopback direto, cross-origin e cookie (MOB-SEC-03/04) -----------------------------------


def _scope(
    client: tuple[str, int] | None = ("127.0.0.1", 50000),
    headers: dict[str, str] | None = None,
    scheme: str = "http",
) -> dict[str, object]:
    raw = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return {"type": "http", "scheme": scheme, "client": client, "headers": raw}


@pytest.mark.parametrize(
    ("client", "headers", "expected"),
    [
        (("127.0.0.1", 1), {"host": "127.0.0.1:8420"}, True),
        (("::1", 1), {"host": "[::1]:8420"}, True),
        (("127.0.0.1", 1), {"host": "localhost:8420"}, True),
        (("127.0.0.1", 1), {"host": "localhost"}, True),
        (("127.0.0.1", 1), {"host": "127.0.0.1", "x-forwarded-for": "203.0.113.9"}, False),
        (("127.0.0.1", 1), {"host": "127.0.0.1", "x-forwarded-host": "pc.example"}, False),
        (("127.0.0.1", 1), {"host": "127.0.0.1", "x-forwarded-proto": "https"}, False),
        (("127.0.0.1", 1), {"host": "127.0.0.1", "forwarded": "for=1.2.3.4"}, False),
        (("127.0.0.1", 1), {"host": "rebind.example:8420"}, False),
        (("127.0.0.1", 1), {}, False),
        (("127.0.0.2", 1), {"host": "127.0.0.1"}, False),
        (("203.0.113.7", 1), {"host": "127.0.0.1"}, False),
        (None, {"host": "127.0.0.1"}, False),
    ],
)
def test_direct_loopback_request(
    client: tuple[str, int] | None, headers: dict[str, str], expected: bool
) -> None:
    assert is_direct_loopback_request(_scope(client, headers)) is expected


@pytest.mark.parametrize(
    ("headers", "scheme", "expected"),
    [
        # Navegador na propria origem loopback ou navegacao direta: segue loopback.
        ({"host": "127.0.0.1:8420", "origin": "http://127.0.0.1:8420"}, "http", True),
        ({"host": "localhost:8420", "origin": "http://LOCALHOST:8420/"}, "http", True),
        ({"host": "[::1]:8420", "origin": "http://[::1]:8420"}, "http", True),
        ({"host": "127.0.0.1", "origin": "http://127.0.0.1:80"}, "http", True),
        ({"host": "127.0.0.1:8420", "sec-fetch-site": "same-origin"}, "http", True),
        ({"host": "127.0.0.1:8420", "sec-fetch-site": "none"}, "http", True),
        (
            {"host": "127.0.0.1:8420", "origin": "http://127.0.0.1:8420",
             "sec-fetch-site": "same-origin"},
            "http",
            True,
        ),
        # CSRF/CORS de outra pagina aberta no PC: nunca e loopback direto.
        ({"host": "127.0.0.1:8420", "origin": "https://celular.example"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": "http://localhost:5173"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": "http://localhost:8420"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": "http://127.0.0.1:8421"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": "https://127.0.0.1:8420"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": "null"}, "http", False),
        ({"host": "127.0.0.1:8420", "origin": ""}, "http", False),
        ({"host": "127.0.0.1:8420", "sec-fetch-site": "cross-site"}, "http", False),
        ({"host": "127.0.0.1:8420", "sec-fetch-site": "same-site"}, "http", False),
        ({"host": "127.0.0.1:8420", "sec-fetch-site": ""}, "http", False),
        (
            {"host": "127.0.0.1:8420", "origin": "http://127.0.0.1:8420",
             "sec-fetch-site": "cross-site"},
            "http",
            False,
        ),
    ],
)
def test_direct_loopback_blocks_cross_origin_browser_requests(
    headers: dict[str, str], scheme: str, expected: bool
) -> None:
    scope = _scope(("127.0.0.1", 1), headers, scheme=scheme)
    assert is_direct_loopback_request(scope) is expected


@pytest.mark.parametrize(
    "host",
    [
        "[::1]evil.example",
        "[::1]:8420x",
        "[::1]:",
        "[::1]:123456",
        "[::1",
        "::1",
        "127.0.0.1:abc",
        "127.0.0.1:",
        "localhost:8420:1",
        "localhost:\uff18\uff14\uff12\uff10",  # digitos full-width
    ],
)
def test_direct_loopback_rejects_malformed_host(host: str) -> None:
    assert is_direct_loopback_request(_scope(("::1", 1), {"host": host})) is False


@pytest.mark.parametrize(
    "raw",
    [
        "https://celular.example?",
        "https://celular.example#",
        "https://celular.example\\app",
        "https://celular.example\\",
        "https://celular.example//",
        "https://celular.example///",
    ],
)
def test_normalize_origin_rejects_raw_separators_and_extra_slashes(raw: str) -> None:
    with pytest.raises(ValueError, match="Origem invalida"):
        normalize_origin(raw)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=raw)


@pytest.mark.parametrize(
    ("scheme", "headers", "expected"),
    [
        ("https", {"host": "pc.example", "origin": "https://celular.example"}, True),
        ("http", {"host": "pc.example", "origin": "https://celular.example",
                  "x-forwarded-proto": "https"}, True),
        ("http", {"host": "pc.example", "origin": "https://celular.example"}, False),
        ("https", {"host": "pc.example", "origin": "https://outro.example"}, False),
        ("https", {"host": "celular.example", "origin": "https://celular.example"}, False),
        ("https", {"host": "celular.example:443", "origin": "https://celular.example"}, False),
        ("https", {"host": "pc.example"}, False),
    ],
)
def test_allowed_cross_origin_https(
    scheme: str, headers: dict[str, str], expected: bool
) -> None:
    scope = _scope(headers=headers, scheme=scheme)
    assert is_allowed_cross_origin_https(scope, ("https://celular.example",)) is expected
    assert is_allowed_cross_origin_https(scope, ()) is False


def test_session_cookie_samesite_none_only_for_cross_origin_https() -> None:
    cross = session_cookie_params(secure=True, cross_origin_https=True)
    assert (cross["samesite"], cross["secure"], cross["httponly"]) == ("none", True, True)
    plain = session_cookie_params(secure=False, cross_origin_https=True)
    assert (plain["samesite"], plain["secure"]) == ("strict", False)
    same = session_cookie_params(secure=True, cross_origin_https=False)
    assert (same["samesite"], same["secure"]) == ("strict", True)


def _build_pair_ticket_app(token: str) -> Starlette:
    async def ok(request: Request) -> Response:
        return PlainTextResponse("ok")

    app = Starlette(routes=[Route(PAIR_TICKET_PATH, ok, methods=["POST"])])
    app.add_middleware(LocalTokenAuthMiddleware, access_token=token)
    return app


def test_middleware_lets_pair_ticket_through_only_for_direct_loopback(token: str) -> None:
    app = _build_pair_ticket_app(token)
    local = TestClient(app, base_url="http://127.0.0.1:8420", client=("127.0.0.1", 50000))
    assert local.post(PAIR_TICKET_PATH).status_code == 200
    proxied = local.post(PAIR_TICKET_PATH, headers={"X-Forwarded-For": "203.0.113.9"})
    assert proxied.status_code == 401
    rebind = TestClient(app, base_url="http://rebind.example:8420", client=("127.0.0.1", 50000))
    assert rebind.post(PAIR_TICKET_PATH).status_code == 401
    remote = TestClient(app, base_url="http://127.0.0.1:8420", client=("203.0.113.7", 50000))
    assert remote.post(PAIR_TICKET_PATH).status_code == 401
    assert remote.post(PAIR_TICKET_PATH, headers={TOKEN_HEADER_NAME: token}).status_code == 200
    other = TestClient(_build_app(token), base_url="http://127.0.0.1", client=("127.0.0.1", 1))
    assert other.get("/api/v1/meetings").status_code == 401  # bypass so vale para pair-ticket


def test_pair_request_requires_exactly_one_credential(token: str) -> None:
    assert PairRequest(token=token).ticket is None
    assert PairRequest(ticket="v1.1.a.b").token is None
    for bad in ({}, {"token": token, "ticket": "v1.1.a.b"}, {"token": ""}, {"ticket": "x" * 513},
                {"token": token, "extra": 1}):
        with pytest.raises(ValidationError):
            PairRequest(**bad)
    assert PairTicketRequest().base_url == ""
    assert PairTicketRequest(base_url="HTTPS://PC.Example/").base_url == "https://pc.example"
    for bad_url in ("https://pc.example/app", "javascript:alert(1)", "*"):
        with pytest.raises(ValidationError):
            PairTicketRequest(base_url=bad_url)
    assert set(PairTicketResponse.model_fields) == {
        "ticket", "expires_in_sec", "qr_size", "qr_svg_path",
    }


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, True),
        ("", True),
        ("false", False),
        ("0", False),
        ("talvez", False),
        ("verdadeiro", False),
        ("FALSE", False),
        ("no", False),
        ("off", False),
        ("true", True),
        (" TRUE ", True),
        ("1", True),
        ("yes", True),
        ("on", True),
    ],
)
def test_ai_remote_control_fails_closed(
    monkeypatch: pytest.MonkeyPatch, raw: str | None, expected: bool
) -> None:
    if raw is None:
        monkeypatch.delenv("CRAS_AI_REMOTE_CONTROL", raising=False)
    else:
        monkeypatch.setenv("CRAS_AI_REMOTE_CONTROL", raw)
    assert Settings(_env_file=None).ai_remote_control is expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(None, False), ("", False), ("0", False), ("xyz", False),
     ("true", True), ("1", True), ("yes", True), ("on", True)],
)
def test_ai_claude_login_fails_closed(
    monkeypatch: pytest.MonkeyPatch, raw: str | None, expected: bool
) -> None:
    if raw is None:
        monkeypatch.delenv("CRAS_AI_CLAUDE_LOGIN", raising=False)
    else:
        monkeypatch.setenv("CRAS_AI_CLAUDE_LOGIN", raw)
    assert Settings(_env_file=None).ai_claude_login is expected
