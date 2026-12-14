"""Health check public sem segredos ou caminhos locais."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from cras_atas import __version__
from cras_atas.config import Settings, get_settings
from cras_atas.schemas import HealthResponse

router = APIRouter(prefix="/api/v1", tags=["health"])


def _settings_for(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


def _free_disk_mb(path: Path) -> int:
    candidate = path
    while not candidate.exists() and candidate != candidate.parent:
        candidate = candidate.parent
    try:
        return max(0, shutil.disk_usage(candidate).free // (1024 * 1024))
    except OSError:
        return 0


def _queue_depth(request: Request) -> int:
    worker: Any = getattr(request.app.state, "worker", None)
    try:
        return max(0, int(getattr(worker, "queue_depth", 0)))
    except (TypeError, ValueError):
        return 0


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Retorna estado de prontidao sem serializar Settings nem expor caminhos."""
    settings = _settings_for(request)
    try:
        diarization_ready = settings.is_diarization_ready()
    except OSError:
        diarization_ready = False

    disk_free_mb = _free_disk_mb(settings.data_dir)
    return HealthResponse(
        status="ok" if diarization_ready and disk_free_mb > 0 else "degraded",
        version=__version__,
        auth_required=settings.auth_required,
        asr_model=settings.whisper_model,
        diarization_ready=diarization_ready,
        minutes_provider=settings.minutes_provider,
        external_llm_active=settings.is_external_llm_active(),
        queue_depth=_queue_depth(request),
        disk_free_mb=disk_free_mb,
    )
