"""Health check public sem segredos ou caminhos locais."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Request

from cras_atas import __version__
from cras_atas.config import (
    COHERE_DOWNLOAD_SIZE_MB,
    COHERE_MODEL_NAME,
    Settings,
    get_settings,
)
from cras_atas.schemas import (
    ASRProvider,
    ASRProviderStatusOut,
    HealthResponse,
    MinutesProvider,
)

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


def _minutes_engine(request: Request, settings: Settings) -> tuple[MinutesProvider, bool]:
    """Motor ativo de verdade (D5): o do runtime de IA, que le o banco a cada pedido.

    So o nome publico do motor e um booleano; nada sobre conta, versao ou erro.
    """
    runtime: Any = getattr(request.app.state, "ai_runtime", None)
    if runtime is None:
        engine = MinutesProvider(settings.minutes_provider)
    else:
        active, _epoch = runtime.active()
        engine = MinutesProvider(active)
        if engine in (MinutesProvider.CLAUDE, MinutesProvider.CHATGPT):
            return engine, True
    # `openai_compatible` so conta quando o `.env` e utilizavel (D14).
    if engine == MinutesProvider.OPENAI_COMPATIBLE and settings.is_llm_usable():
        return engine, settings.is_external_llm_active()
    return MinutesProvider.LOCAL_EXTRACTIVE, False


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

    try:
        cohere_ready = settings.is_cohere_ready()
    except OSError:
        cohere_ready = False

    default_provider = ASRProvider(settings.asr_provider)
    # `faster_whisper` baixa sob demanda e nunca degrada por falta do Cohere; com Cohere como
    # padrao, so degrada se os pesos faltam e o download automatico esta desligado.
    asr_ready = default_provider == ASRProvider.FASTER_WHISPER or (
        cohere_ready or settings.cohere_auto_download
    )
    disk_free_mb = _free_disk_mb(settings.data_dir)
    minutes_provider, external_llm_active = _minutes_engine(request, settings)
    return HealthResponse(
        status="ok" if diarization_ready and asr_ready and disk_free_mb > 0 else "degraded",
        version=__version__,
        auth_required=settings.auth_required,
        asr_model=settings.effective_asr_model(),
        diarization_ready=diarization_ready,
        minutes_provider=minutes_provider,
        external_llm_active=external_llm_active,
        queue_depth=_queue_depth(request),
        disk_free_mb=disk_free_mb,
        asr_provider=default_provider,
        asr_providers=[
            ASRProviderStatusOut(
                id=ASRProvider.FASTER_WHISPER,
                label=f"faster-whisper ({settings.whisper_model})",
                model=settings.whisper_model,
                ready=True,
                is_default=default_provider == ASRProvider.FASTER_WHISPER,
                download_size_mb=None,
            ),
            ASRProviderStatusOut(
                id=ASRProvider.COHERE_TRANSCRIBE,
                label="Cohere Transcribe 2 Nano (450M)",
                model=COHERE_MODEL_NAME,
                ready=cohere_ready,
                is_default=default_provider == ASRProvider.COHERE_TRANSCRIBE,
                download_size_mb=COHERE_DOWNLOAD_SIZE_MB,
            ),
        ],
    )
