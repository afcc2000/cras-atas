"""Configuracao local do Cras Atas (variaveis `CRAS_*`, `.env` ignorado pelo Git).

Segredos (`CRAS_ACCESS_TOKEN`, `CRAS_LLM_API_KEY`) nunca aparecem em `repr()` e nunca devem
ser logados ou devolvidos pela API.
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

WhisperModelName = Literal["tiny", "base", "small", "medium", "large-v3-turbo"]
WhisperComputeType = Literal["int8", "float32"]
MinutesProviderName = Literal["local_extractive", "openai_compatible"]
LogLevelName = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

SEGMENTATION_MODEL_DIRNAME = "sherpa-onnx-pyannote-segmentation-3-0"
SEGMENTATION_MODEL_FILENAME = "model.int8.onnx"
EMBEDDING_MODEL_FILENAME = "nemo_en_titanet_small.onnx"
DIARIZATION_MODEL_NAME = "pyannote-segmentation-3-0+nemo_en_titanet_small"


def shared_models_root() -> Path:
    """Cache de modelos publicos compartilhado entre worktrees (sem PII)."""
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return base / "cras-atas" / "models"
    return Path.home() / ".cache" / "cras-atas" / "models"


def _diarization_files(models_dir: Path) -> tuple[Path, Path]:
    return (
        models_dir / SEGMENTATION_MODEL_DIRNAME / SEGMENTATION_MODEL_FILENAME,
        models_dir / EMBEDDING_MODEL_FILENAME,
    )


def _non_empty_file(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def has_diarization_models(models_dir: Path) -> bool:
    return all(_non_empty_file(p) for p in _diarization_files(models_dir))


class Settings(BaseSettings):
    """Configuracao tipada. Le `CRAS_*` do ambiente e do `.env` local."""

    model_config = SettingsConfigDict(
        env_prefix="CRAS_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
    )

    bind_host: str = "127.0.0.1"
    port: int = Field(default=8420, ge=1024, le=65535)
    data_dir: Path = Path("./data")
    models_dir: str = ""
    access_token: str = Field(default="", repr=False)
    max_upload_mb: int = Field(default=250, ge=1, le=500)
    whisper_model: WhisperModelName = "small"
    whisper_compute_type: WhisperComputeType = "int8"
    cpu_threads: int = Field(default=0, ge=0, le=256)
    diarization_threshold: float = Field(default=0.55, ge=0.1, le=1.5)
    diarization_min_on: float = Field(default=0.3, ge=0.0, le=10.0)
    diarization_min_off: float = Field(default=0.5, ge=0.0, le=10.0)
    minutes_provider: MinutesProviderName = "local_extractive"
    llm_base_url: str = "http://127.0.0.1:11434/v1"
    llm_model: str = ""
    llm_api_key: str = Field(default="", repr=False)
    allow_external_llm: bool = False
    llm_timeout_sec: int = Field(default=45, ge=1, le=600)
    assetlinks_path: str = ""
    log_level: LogLevelName = "INFO"

    # --- Caminhos derivados ---------------------------------------------------
    @property
    def db_path(self) -> Path:
        return self.data_dir / "db" / "cras_atas.sqlite3"

    @property
    def audio_root_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def effective_cpu_threads(self) -> int:
        if self.cpu_threads > 0:
            return self.cpu_threads
        return min(8, os.cpu_count() or 4)

    @property
    def auth_required(self) -> bool:
        return bool(self.access_token)

    @property
    def is_loopback_bind(self) -> bool:
        return self.bind_host.strip().lower() in LOOPBACK_HOSTS

    # --- Modelos ----------------------------------------------------------------
    def resolve_models_dir(self) -> Path:
        """`CRAS_MODELS_DIR` > `./data/models` (se ja populado) > cache compartilhado."""
        if self.models_dir.strip():
            return Path(self.models_dir.strip()).expanduser()
        local = self.data_dir / "models"
        if has_diarization_models(local):
            return local
        return shared_models_root()

    def segmentation_model_path(self) -> Path:
        return _diarization_files(self.resolve_models_dir())[0]

    def embedding_model_path(self) -> Path:
        return _diarization_files(self.resolve_models_dir())[1]

    def whisper_cache_dir(self) -> Path:
        return self.resolve_models_dir() / "whisper"

    def is_diarization_ready(self) -> bool:
        return has_diarization_models(self.resolve_models_dir())

    # --- Guardrails de LLM ------------------------------------------------------
    def is_llm_url_local(self) -> bool:
        try:
            hostname = urlparse(self.llm_base_url).hostname
        except ValueError:
            return False
        return hostname in LOOPBACK_HOSTS

    def is_external_llm_active(self) -> bool:
        return (
            self.minutes_provider == "openai_compatible"
            and not self.is_llm_url_local()
            and self.allow_external_llm
        )

    def secret_values(self) -> tuple[str, ...]:
        """Segredos configurados (para o filtro de redaction dos logs)."""
        return tuple(s for s in (self.access_token, self.llm_api_key) if s)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
