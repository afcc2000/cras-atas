"""Contratos HTTP sinteticos para health e pareamento local."""

from __future__ import annotations

import json
import logging
import secrets
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from cras_atas import __version__
from cras_atas import auth as auth_module
from cras_atas import config as config_module
from cras_atas.auth import (
    PAIR_TICKET_TTL_SEC,
    SESSION_COOKIE_NAME,
    PairingTicketStore,
    create_pair_ticket,
    session_cookie_value,
)
from cras_atas.config import Settings
from cras_atas.main import create_app
from cras_atas.pairing import render_qr_svg_path
from cras_atas.routes.auth import router as auth_router
from cras_atas.routes.health import router as health_router


def _client(
    settings: Settings,
    queue_depth: int = 0,
    base_url: str = "http://testserver",
) -> TestClient:
    app = FastAPI()
    app.include_router(health_router)
    app.include_router(auth_router)
    app.state.settings = settings
    app.state.worker = SimpleNamespace(queue_depth=queue_depth)
    return TestClient(app, base_url=base_url)


def _settings(tmp_path: Path, access_token: str = "") -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "synthetic-data",
        models_dir=str(tmp_path / "synthetic-models"),
        access_token=access_token,
    )


def test_health_reports_public_status_without_secrets_or_paths(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    llm_key = secrets.token_hex(24)
    settings = _settings(tmp_path, access_token=access_token)
    settings.llm_api_key = llm_key
    response = _client(settings, queue_depth=3).get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "status": "degraded",
        "version": __version__,
        "auth_required": True,
        "asr_model": settings.whisper_model,
        "diarization_ready": False,
        "minutes_provider": settings.minutes_provider,
        "external_llm_active": False,
        "queue_depth": 3,
        "disk_free_mb": payload["disk_free_mb"],
        "asr_provider": "faster_whisper",
        "asr_providers": [
            {
                "id": "faster_whisper",
                "label": f"faster-whisper ({settings.whisper_model})",
                "model": settings.whisper_model,
                "ready": True,
                "is_default": True,
                "download_size_mb": None,
            },
            {
                "id": "cohere_transcribe",
                "label": "Cohere Transcribe 2 Nano (450M)",
                "model": "cohere-transcribe-2.0-nano",
                "ready": False,
                "is_default": False,
                "download_size_mb": 340,
            },
        ],
    }
    assert payload["disk_free_mb"] >= 0
    assert access_token not in response.text
    assert llm_key not in response.text
    assert str(tmp_path) not in response.text
    assert str(settings.data_dir) not in response.text
    assert str(settings.models_dir) not in response.text


def test_health_reports_ready_models_and_sanitized_queue_depth(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    segmentation_model = (
        Path(settings.models_dir)
        / "sherpa-onnx-pyannote-segmentation-3-0"
        / "model.int8.onnx"
    )
    segmentation_model.parent.mkdir(parents=True)
    segmentation_model.write_bytes(b"synthetic model marker")
    (Path(settings.models_dir) / "nemo_en_titanet_small.onnx").write_bytes(
        b"synthetic model marker"
    )
    client = _client(settings, queue_depth=-9)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["diarization_ready"] is True
    assert response.json()["queue_depth"] == 0


def _write_diarization_models(models_dir: Path) -> None:
    segmentation_model = models_dir / "sherpa-onnx-pyannote-segmentation-3-0" / "model.int8.onnx"
    segmentation_model.parent.mkdir(parents=True, exist_ok=True)
    segmentation_model.write_bytes(b"synthetic model marker")
    (models_dir / "nemo_en_titanet_small.onnx").write_bytes(b"synthetic model marker")


def _write_cohere_bundle(models_dir: Path) -> None:
    for rel_path in config_module.COHERE_REQUIRED_FILES:
        target = models_dir / config_module.COHERE_MODEL_DIRNAME / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"synthetic model marker")


def _provider(payload: dict[str, object], provider_id: str) -> dict[str, object]:
    providers = payload["asr_providers"]
    assert isinstance(providers, list)
    matches = [item for item in providers if item["id"] == provider_id]
    assert len(matches) == 1
    return matches[0]


def test_health_faster_whisper_default_is_ok_without_cohere_weights(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _write_diarization_models(Path(settings.models_dir))

    payload = _client(settings).get("/api/v1/health").json()

    assert payload["status"] == "ok"
    assert payload["asr_provider"] == "faster_whisper"
    assert payload["asr_model"] == settings.whisper_model
    assert [item["id"] for item in payload["asr_providers"]] == [
        "faster_whisper", "cohere_transcribe",
    ]
    assert _provider(payload, "faster_whisper")["is_default"] is True
    cohere = _provider(payload, "cohere_transcribe")
    assert cohere["ready"] is False
    assert cohere["is_default"] is False


def test_health_cohere_default_requires_weights_when_auto_download_is_off(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    settings.asr_provider = "cohere_transcribe"
    settings.cohere_auto_download = False
    models_dir = Path(settings.models_dir)
    _write_diarization_models(models_dir)
    client = _client(settings)

    degraded = client.get("/api/v1/health").json()
    assert degraded["status"] == "degraded"
    assert degraded["asr_provider"] == "cohere_transcribe"
    assert degraded["asr_model"] == "cohere-transcribe-2.0-nano"
    assert _provider(degraded, "cohere_transcribe")["ready"] is False
    assert _provider(degraded, "cohere_transcribe")["is_default"] is True
    assert _provider(degraded, "faster_whisper")["is_default"] is False

    _write_cohere_bundle(models_dir)
    ready = client.get("/api/v1/health").json()
    assert ready["status"] == "ok"
    cohere = _provider(ready, "cohere_transcribe")
    assert cohere["ready"] is True
    assert cohere["is_default"] is True
    assert cohere["model"] == "cohere-transcribe-2.0-nano"
    assert cohere["download_size_mb"] == 340


def test_health_cohere_default_with_auto_download_is_ok_before_weights(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    settings.asr_provider = "cohere_transcribe"
    settings.cohere_auto_download = True
    _write_diarization_models(Path(settings.models_dir))

    payload = _client(settings).get("/api/v1/health").json()

    assert payload["status"] == "ok"
    assert _provider(payload, "cohere_transcribe")["ready"] is False
    assert _provider(payload, "cohere_transcribe")["is_default"] is True


def test_health_asr_providers_never_expose_disk_paths(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.asr_provider = "cohere_transcribe"
    models_dir = Path(settings.models_dir)
    _write_diarization_models(models_dir)
    _write_cohere_bundle(models_dir)

    response = _client(settings).get("/api/v1/health")

    assert response.status_code == 200
    for private in (
        str(tmp_path),
        str(settings.data_dir),
        str(settings.models_dir),
        str(settings.cohere_model_dir()),
        str(settings.cohere_model_dir()).replace("\\", "\\\\"),
        config_module.COHERE_MODEL_DIRNAME + "/",
        "onnx",
    ):
        assert private not in response.text


def test_pair_rejects_invalid_token_without_echoing_it(tmp_path: Path) -> None:
    expected_token = secrets.token_hex(32)
    invalid_token = secrets.token_hex(32)
    response = _client(_settings(tmp_path, access_token=expected_token)).post(
        "/api/v1/auth/pair",
        json={"token": invalid_token},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert invalid_token not in response.text
    assert expected_token not in response.text
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers


def test_pair_rejects_token_when_pairing_is_disabled(tmp_path: Path) -> None:
    submitted_token = secrets.token_hex(32)
    response = _client(_settings(tmp_path)).post(
        "/api/v1/auth/pair",
        json={"token": submitted_token},
    )

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_pair_sets_hmac_cookie_without_secure_on_http(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    response = _client(_settings(tmp_path, access_token=access_token)).post(
        "/api/v1/auth/pair",
        json={"token": access_token},
    )

    cookie = response.headers["set-cookie"]
    assert response.status_code == 200
    assert response.json() == {"paired": True}
    assert f"{SESSION_COOKIE_NAME}={session_cookie_value(access_token)}" in cookie
    assert "httponly" in cookie.lower()
    assert "samesite=strict" in cookie.lower()
    assert "secure" not in cookie.lower()
    assert access_token not in cookie
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    ("base_url", "headers", "secure_expected"),
    [
        ("https://testserver", {}, True),
        ("http://testserver", {"X-Forwarded-Proto": "https"}, True),
    ],
)
def test_pair_sets_secure_cookie_for_https(
    tmp_path: Path,
    base_url: str,
    headers: dict[str, str],
    secure_expected: bool,
) -> None:
    access_token = secrets.token_hex(32)
    client = _client(
        _settings(tmp_path, access_token=access_token),
        base_url=base_url,
    )
    response = client.post(
        "/api/v1/auth/pair",
        json={"token": access_token},
        headers=headers,
    )

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 200
    assert ("secure" in cookie) is secure_expected


def test_logout_returns_204_and_expires_cookie(tmp_path: Path) -> None:
    response = _client(_settings(tmp_path)).post("/api/v1/auth/logout")

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 204
    assert response.content == b""
    assert cookie.startswith(f"{SESSION_COOKIE_NAME}=")
    assert "max-age=0" in cookie
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert response.headers["cache-control"] == "no-store"


def test_logout_marks_cookie_secure_for_https(tmp_path: Path) -> None:
    response = _client(_settings(tmp_path), base_url="https://testserver").post(
        "/api/v1/auth/logout"
    )

    assert response.status_code == 204
    assert "secure" in response.headers["set-cookie"].lower()


# --- Ticket efemero, QR e CORS opt-in no app completo (RF-M02, RF-M03) ------------------------

PHONE_ORIGIN = "https://celular.example"
LOCAL_BASE = "http://127.0.0.1:8420"
LOOPBACK = ("127.0.0.1", 50000)
REMOTE = ("203.0.113.7", 50000)


def _app(tmp_path: Path, access_token: str = "", cors_origins: str = "") -> FastAPI:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "synthetic-data",
        models_dir=str(tmp_path / "synthetic-models"),
        access_token=access_token,
        cors_origins=cors_origins,
    )
    return create_app(settings, configure_logging=False, frontend_dir=None)


def _issue_ticket(app: FastAPI, **kwargs: object) -> dict[str, object]:
    local = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK)
    response = local.post("/api/v1/auth/pair-ticket", **kwargs)  # type: ignore[arg-type]
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_pair_ticket_issued_on_loopback_and_consumed_once(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token)
    payload = _issue_ticket(app, json={"base_url": "https://pc.example/"})

    ticket = str(payload["ticket"])
    assert set(payload) == {"ticket", "expires_in_sec", "qr_size", "qr_svg_path"}
    assert payload["expires_in_sec"] == PAIR_TICKET_TTL_SEC
    assert access_token not in json.dumps(payload)
    expected_size, expected_path = render_qr_svg_path(f"https://pc.example/#pair={ticket}")
    assert (payload["qr_size"], payload["qr_svg_path"]) == (expected_size, expected_path)

    phone = TestClient(app, base_url="https://pc.example", client=REMOTE)
    assert phone.get("/api/v1/meetings").status_code == 401
    paired = phone.post("/api/v1/auth/pair", json={"ticket": ticket})
    assert paired.status_code == 200
    assert paired.json() == {"paired": True}
    cookie = paired.headers["set-cookie"].lower()
    assert "samesite=strict" in cookie
    assert "secure" in cookie
    assert access_token not in cookie

    other = TestClient(app, base_url="https://pc.example", client=REMOTE)
    reused = other.post("/api/v1/auth/pair", json={"ticket": ticket})
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "unauthorized"
    assert ticket not in reused.text
    assert "set-cookie" not in reused.headers


def test_pair_ticket_default_base_url_comes_from_request(tmp_path: Path) -> None:
    app = _app(tmp_path, access_token=secrets.token_hex(32))
    payload = _issue_ticket(app)
    size, path = render_qr_svg_path(f"{LOCAL_BASE}/#pair={payload['ticket']}")
    assert (payload["qr_size"], payload["qr_svg_path"]) == (size, path)


def test_pair_ticket_requires_loopback_or_session(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token)

    remote = TestClient(app, base_url="https://pc.example", client=REMOTE)
    denied = remote.post("/api/v1/auth/pair-ticket")
    assert denied.status_code == 401
    assert "ticket" not in denied.json()

    proxied = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK).post(
        "/api/v1/auth/pair-ticket", headers={"X-Forwarded-For": "203.0.113.9"}
    )
    assert proxied.status_code == 401
    rebinding = TestClient(app, base_url="http://rebind.example:8420", client=LOOPBACK)
    assert rebinding.post("/api/v1/auth/pair-ticket").status_code == 401

    assert remote.post("/api/v1/auth/pair", json={"token": access_token}).status_code == 200
    allowed = remote.post("/api/v1/auth/pair-ticket", json={"base_url": "https://pc.example"})
    assert allowed.status_code == 200
    assert allowed.json()["ticket"].startswith("v1.")


@pytest.mark.parametrize("cors_origins", ["", PHONE_ORIGIN])
def test_pair_ticket_blocks_csrf_and_cors_from_other_pages_on_the_pc(
    tmp_path: Path, cors_origins: str
) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token, cors_origins=cors_origins)
    local = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK)

    attacks = [
        {"Origin": PHONE_ORIGIN},  # origem da allowlist sem sessao
        {"Origin": PHONE_ORIGIN, "Sec-Fetch-Site": "cross-site"},
        {"Origin": "https://malicioso.example", "Sec-Fetch-Site": "cross-site"},  # no-cors
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "http://localhost:5173", "Sec-Fetch-Site": "same-site"},
    ]
    for headers in attacks:
        response = local.post("/api/v1/auth/pair-ticket", headers=headers)
        assert response.status_code == 401, headers
        assert response.json()["error"]["code"] == "unauthorized"
        assert "ticket" not in response.json()
        assert "v1." not in response.text

    same_origin = local.post(
        "/api/v1/auth/pair-ticket",
        headers={"Origin": LOCAL_BASE, "Sec-Fetch-Site": "same-origin"},
    )
    assert same_origin.status_code == 200
    direct = local.post("/api/v1/auth/pair-ticket", headers={"Sec-Fetch-Site": "none"})
    assert direct.status_code == 200

    # A origem da allowlist continua podendo emitir ticket depois de parear com o token.
    remote = TestClient(app, base_url="https://pc.example", client=REMOTE)
    origin = {"Origin": PHONE_ORIGIN, "Sec-Fetch-Site": "cross-site"}
    assert remote.post("/api/v1/auth/pair-ticket", headers=origin).status_code == 401
    assert remote.post(
        "/api/v1/auth/pair", json={"token": access_token}, headers=origin
    ).status_code == 200
    authorized = remote.post(
        "/api/v1/auth/pair-ticket", json={"base_url": "https://pc.example"}, headers=origin
    )
    assert authorized.status_code == 200


def test_pair_ticket_base_url_too_long_for_qr_is_validation_error(tmp_path: Path) -> None:
    app = _app(tmp_path, access_token=secrets.token_hex(32))
    long_base = "https://" + ".".join(["a" * 60] * 4) + ".example"
    assert 201 < len(long_base) <= 512
    response = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK).post(
        "/api/v1/auth/pair-ticket", json={"base_url": long_base}
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert "v1." not in response.text


def test_pair_ticket_disabled_without_access_token(tmp_path: Path) -> None:
    app = _app(tmp_path)
    response = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK).post(
        "/api/v1/auth/pair-ticket"
    )
    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "validation_error",
            "message": "Pareamento não está ativo neste servidor.",
        }
    }


@pytest.mark.parametrize(
    "body",
    [{"base_url": "https://pc.example/app"}, {"base_url": "*"}, {"outro": 1}],
)
def test_pair_ticket_rejects_invalid_body(tmp_path: Path, body: dict[str, object]) -> None:
    app = _app(tmp_path, access_token=secrets.token_hex(32))
    response = TestClient(app, base_url=LOCAL_BASE, client=LOOPBACK).post(
        "/api/v1/auth/pair-ticket", json=body
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def test_pair_rejects_expired_forged_or_ambiguous_ticket(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token)
    client = TestClient(app, base_url="https://pc.example", client=REMOTE)
    expired = create_pair_ticket(access_token, now=int(time.time()) - PAIR_TICKET_TTL_SEC - 5)
    forged = create_pair_ticket(secrets.token_hex(32))

    auth_logger = logging.getLogger("cras_atas.auth")
    handler = _ListHandler()
    previous_level = auth_logger.level
    auth_logger.addHandler(handler)
    auth_logger.setLevel(logging.INFO)
    try:
        for ticket in (expired, forged):
            response = client.post("/api/v1/auth/pair", json={"ticket": ticket})
            assert response.status_code == 401
            assert ticket not in response.text
            assert "set-cookie" not in response.headers
    finally:
        auth_logger.removeHandler(handler)
        auth_logger.setLevel(previous_level)
    failed = [r for r in handler.records if r.getMessage() == "pair_failed"]
    assert len(failed) == 2
    for record in handler.records:
        assert expired not in str(record.__dict__)
        assert forged not in str(record.__dict__)

    both = client.post("/api/v1/auth/pair", json={"token": access_token, "ticket": expired})
    assert both.status_code == 400
    assert access_token not in both.text
    assert client.post("/api/v1/auth/pair", json={}).status_code == 400


def test_pair_with_ticket_when_pairing_disabled_is_rejected(tmp_path: Path) -> None:
    app = _app(tmp_path)
    ticket = create_pair_ticket(secrets.token_hex(32))
    response = TestClient(app, client=REMOTE).post("/api/v1/auth/pair", json={"ticket": ticket})
    assert response.status_code == 401


def test_cors_disabled_by_default_sends_no_cors_headers(tmp_path: Path) -> None:
    app = _app(tmp_path, access_token=secrets.token_hex(32))
    client = TestClient(app, base_url="https://pc.example")
    preflight = client.options(
        "/api/v1/meetings",
        headers={"Origin": PHONE_ORIGIN, "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in preflight.headers
    health = client.get("/api/v1/health", headers={"Origin": PHONE_ORIGIN})
    assert "access-control-allow-origin" not in health.headers


def test_cors_allowlist_preflight_and_headers(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token, cors_origins=PHONE_ORIGIN)
    client = TestClient(app, base_url="https://pc.example", client=REMOTE)

    preflight = client.options(
        "/api/v1/meetings",
        headers={
            "Origin": PHONE_ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type, x-cras-token",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == PHONE_ORIGIN
    assert preflight.headers["access-control-allow-credentials"] == "true"
    assert preflight.headers["access-control-max-age"] == "600"
    assert "PATCH" in preflight.headers["access-control-allow-methods"]

    blocked = client.options(
        "/api/v1/meetings",
        headers={"Origin": "https://malicioso.example", "Access-Control-Request-Method": "POST"},
    )
    assert blocked.status_code == 400
    assert "access-control-allow-origin" not in blocked.headers

    unauthorized = client.get("/api/v1/meetings", headers={"Origin": PHONE_ORIGIN})
    assert unauthorized.status_code == 401
    assert unauthorized.headers["access-control-allow-origin"] == PHONE_ORIGIN
    assert "content-disposition" in unauthorized.headers["access-control-expose-headers"].lower()

    other = client.get("/api/v1/health", headers={"Origin": "https://malicioso.example"})
    assert other.status_code == 200
    assert "access-control-allow-origin" not in other.headers
    assert "*" not in other.headers.get("access-control-allow-origin", "")


def test_cross_origin_https_pair_uses_samesite_none_and_logout_matches(tmp_path: Path) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token, cors_origins=PHONE_ORIGIN)
    client = TestClient(app, base_url="https://pc.example", client=REMOTE)
    origin = {"Origin": PHONE_ORIGIN}

    cross = client.post("/api/v1/auth/pair", json={"token": access_token}, headers=origin)
    cookie = cross.headers["set-cookie"].lower()
    assert cross.status_code == 200
    assert "samesite=none" in cookie
    assert "secure" in cookie
    assert "httponly" in cookie
    assert cross.headers["access-control-allow-origin"] == PHONE_ORIGIN
    authorized = client.post(
        "/api/v1/auth/pair-ticket", json={"base_url": "https://pc.example"}, headers=origin
    )
    assert authorized.status_code == 200
    assert authorized.headers["access-control-allow-origin"] == PHONE_ORIGIN

    logout = client.post("/api/v1/auth/logout", headers=origin)
    logout_cookie = logout.headers["set-cookie"].lower()
    assert "samesite=none" in logout_cookie
    assert "secure" in logout_cookie
    assert "max-age=0" in logout_cookie

    same_origin = TestClient(app, base_url="https://pc.example", client=REMOTE).post(
        "/api/v1/auth/pair", json={"token": access_token}
    )
    assert "samesite=strict" in same_origin.headers["set-cookie"].lower()
    plain_http = TestClient(app, base_url="http://pc.example", client=REMOTE).post(
        "/api/v1/auth/pair", json={"token": access_token}, headers=origin
    )
    assert "samesite=strict" in plain_http.headers["set-cookie"].lower()


def test_create_app_has_pairing_store(tmp_path: Path) -> None:
    app = _app(tmp_path, access_token=secrets.token_hex(32))
    assert isinstance(app.state.pairing_store, PairingTicketStore)
    assert isinstance(app.state.pairing_rate_limiter, auth_module.PairingRateLimiter)


def test_pair_rate_limiter_returns_429_without_trusting_forwarded_for(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    access_token = secrets.token_hex(32)
    invalid_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token)
    client = TestClient(app, base_url="https://pc.example", client=REMOTE)

    with caplog.at_level(logging.WARNING, logger="cras_atas.auth"):
        for attempt in range(9):
            response = client.post(
                "/api/v1/auth/pair",
                json={"token": invalid_token},
                headers={"X-Forwarded-For": f"198.51.100.{attempt + 1}"},
            )
            assert response.status_code == 401

        paired = client.post(
            "/api/v1/auth/pair",
            json={"token": access_token},
            headers={"X-Forwarded-For": "198.51.100.200"},
        )
        assert paired.status_code == 200

        tenth_failure = client.post(
            "/api/v1/auth/pair",
            json={"token": invalid_token},
            headers={"X-Forwarded-For": "198.51.100.201"},
        )
        assert tenth_failure.status_code == 401

        blocked = client.post(
            "/api/v1/auth/pair",
            json={"token": access_token},
            headers={"X-Forwarded-For": "198.51.100.202"},
        )

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert blocked.headers["retry-after"].isdigit()
    assert int(blocked.headers["retry-after"]) >= 1
    assert blocked.headers["cache-control"] == "no-store"
    assert "set-cookie" not in blocked.headers
    limited_events = [
        record for record in caplog.records if record.getMessage() == "pair_rate_limited"
    ]
    assert len(limited_events) == 1
    assert limited_events[0].cras_fields == {
        "pair_method": "token",
        "status_code": 429,
    }
    assert access_token not in caplog.text
    assert invalid_token not in caplog.text


def test_pair_ticket_rate_limiter_returns_429_for_authorized_host(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    access_token = secrets.token_hex(32)
    app = _app(tmp_path, access_token=access_token)
    client = TestClient(app, base_url="https://pc.example", client=REMOTE)
    paired = client.post("/api/v1/auth/pair", json={"token": access_token})
    assert paired.status_code == 200
    issued_tickets: list[str] = []

    with caplog.at_level(logging.WARNING, logger="cras_atas.auth"):
        for attempt in range(10):
            response = client.post(
                "/api/v1/auth/pair-ticket",
                json={"base_url": "https://pc.example"},
                headers={"X-Forwarded-For": f"203.0.113.{attempt + 1}"},
            )
            assert response.status_code == 200, response.text
            issued_tickets.append(response.json()["ticket"])

        blocked = client.post(
            "/api/v1/auth/pair-ticket",
            json={"base_url": "https://pc.example"},
            headers={"X-Forwarded-For": "203.0.113.200"},
        )

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert blocked.headers["retry-after"].isdigit()
    assert int(blocked.headers["retry-after"]) >= 1
    assert blocked.headers["cache-control"] == "no-store"
    assert "ticket" not in blocked.json()
    assert len(
        [record for record in caplog.records if record.getMessage() == "pair_rate_limited"]
    ) == 1
    assert access_token not in caplog.text
    assert all(ticket not in caplog.text for ticket in issued_tickets)
