"""Contratos HTTP sinteticos para health e pareamento local."""

from __future__ import annotations

import secrets
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from cras_atas import __version__
from cras_atas.auth import SESSION_COOKIE_NAME, session_cookie_value
from cras_atas.config import Settings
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
