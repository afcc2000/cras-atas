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
from urllib.parse import urlparse, urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

WhisperModelName = Literal["tiny", "base", "small", "medium", "large-v3-turbo"]
WhisperComputeType = Literal["int8", "float32"]
MinutesProviderName = Literal["local_extractive", "openai_compatible"]
LogLevelName = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
ASRProviderName = Literal["faster_whisper", "cohere_transcribe"]
CohereTranscriptMode = Literal["verbatim", "clean"]

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

SEGMENTATION_MODEL_DIRNAME = "sherpa-onnx-pyannote-segmentation-3-0"
SEGMENTATION_MODEL_FILENAME = "model.int8.onnx"
EMBEDDING_MODEL_FILENAME = "nemo_en_titanet_small.onnx"
DIARIZATION_MODEL_NAME = "pyannote-segmentation-3-0+nemo_en_titanet_small"

# Motor ASR alternativo (ADR-0006): pesos publicos Apache 2.0 no cache compartilhado.
COHERE_MODEL_DIRNAME = "cohere-transcribe-2.0-nano"
COHERE_MODEL_NAME = "cohere-transcribe-2.0-nano"
COHERE_DOWNLOAD_SIZE_MB = 340
COHERE_REQUIRED_FILES: tuple[str, ...] = (
    "config.json",
    "processor_config.json",
    "frontend.f32",
    "tokenizer.json",
    "encoder/model_with_timestamps.onnx",
    "encoder/model.onnx.data",
    "cache_init/model.onnx",
    "cache_init/model.onnx.data",
    "decoder/model.onnx",
    "decoder/model.onnx.data",
    "alignment/model.onnx",
    "alignment_tokenizer/tokenizer.json",
    "alignment_tokenizer/tokenizer_config.json",
)


_ORIGIN_SCHEMES = frozenset({"http", "https"})
_DEFAULT_PORTS = {"http": 80, "https": 443}


def normalize_origin(raw: str) -> str:
    """Normaliza uma origem exata `http(s)://host[:port]` (ADR-0007, MOB-SEC-04).

    Falha fechado (`ValueError`) para curinga, esquema fora de http/https, host ausente,
    credenciais embutidas, path, query ou fragment (inclusive `\\`, `?` e `#` brutos, que o
    `urlsplit` trataria diferente do navegador). Remove uma unica barra final e a porta padrao
    (o navegador envia `Origin` sem ela) e deixa esquema/host em minusculas.
    """
    value = (raw or "").strip()
    if (
        not value
        or "*" in value
        or any(ch.isspace() for ch in value)
        or any(ch in value for ch in "\\?#")
    ):
        raise ValueError("Origem invalida.")
    value = value.removesuffix("/")
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise ValueError("Origem invalida.") from exc
    scheme = parts.scheme.lower()
    hostname = (parts.hostname or "").lower()
    if (
        scheme not in _ORIGIN_SCHEMES
        or not hostname
        or parts.path
        or parts.query
        or parts.fragment
        or parts.username is not None
        or parts.password is not None
        or "@" in parts.netloc
        or ";" in value
    ):
        raise ValueError("Origem invalida.")
    host = f"[{hostname}]" if ":" in hostname else hostname
    if port is not None and port != _DEFAULT_PORTS[scheme]:
        host = f"{host}:{port}"
    return f"{scheme}://{host}"


def parse_cors_origins(raw: str) -> tuple[str, ...]:
    """Lista explicita separada por virgula; vazio = CORS desligado. Sem duplicatas."""
    text = (raw or "").strip()
    if not text:
        return ()
    origins: list[str] = []
    for item in text.split(","):
        origin = normalize_origin(item)
        if origin not in origins:
            origins.append(origin)
    return tuple(origins)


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


def has_cohere_model(models_dir: Path) -> bool:
    """`True` quando os 13 arquivos de runtime do Cohere existem com tamanho > 0."""
    root = Path(models_dir) / COHERE_MODEL_DIRNAME
    return all(_non_empty_file(root / rel_path) for rel_path in COHERE_REQUIRED_FILES)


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
    cors_origins: str = ""
    data_dir: Path = Path("./data")
    models_dir: str = ""
    access_token: str = Field(default="", repr=False)
    max_upload_mb: int = Field(default=250, ge=1, le=500)
    asr_provider: ASRProviderName = "faster_whisper"
    cohere_transcript_mode: CohereTranscriptMode = "verbatim"
    cohere_auto_download: bool = True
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
    # Ata com IA pela conta do dono do PC (ADR-0013). Sem chave nem senha: o login fica no CLI
    # oficial. Caminho vazio = procurar o `.exe`; preenchido e invalido = `cli_missing` no uso.
    ai_timeout_sec: int = Field(default=180, ge=30, le=600)
    ai_claude_cli_path: str = ""
    ai_codex_cli_path: str = ""
    # O valor nao aparece em Ajustes, erro nem log; a ata gerada registra o modelo pedido.
    ai_experimental: bool = False
    ai_remote_control: bool = True  # CRAS_AI_REMOTE_CONTROL
    ai_claude_login: bool = False  # CRAS_AI_CLAUDE_LOGIN (D13/ADR-0020)
    ai_claude_model: str = Field(default="", repr=False)
    ai_chatgpt_model: str = Field(default="", repr=False)

    @field_validator("ai_remote_control", "ai_claude_login", mode="before")
    @classmethod
    def _opt_in_fails_closed(cls, value: object) -> bool:
        """Valor escrito: so um "sim" explicito liga. Ausente ou vazio: padrao do campo."""
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    @field_validator("cors_origins")
    @classmethod
    def _validate_cors_origins(cls, value: str) -> str:
        """Allowlist estrita: rejeita `*` e origens malformadas na inicializacao (fail-closed)."""
        return ",".join(parse_cors_origins(value))

    @property
    def cors_origins_list(self) -> tuple[str, ...]:
        """Origens CORS autorizadas, ja normalizadas. Vazio = CORS desligado."""
        return tuple(item for item in self.cors_origins.split(",") if item)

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

    def cohere_model_dir(self) -> Path:
        return self.resolve_models_dir() / COHERE_MODEL_DIRNAME

    def is_cohere_ready(self) -> bool:
        return has_cohere_model(self.resolve_models_dir())

    def effective_asr_model(self, provider: str | None = None) -> str:
        """Nome publico do modelo ASR usado por `provider` (ou pelo padrao configurado)."""
        if (provider or self.asr_provider) == "cohere_transcribe":
            return COHERE_MODEL_NAME
        return self.whisper_model

    # --- Guardrails de LLM ------------------------------------------------------
    def is_llm_url_local(self) -> bool:
        try:
            hostname = urlparse(self.llm_base_url).hostname
        except ValueError:
            return False
        return hostname in LOOPBACK_HOSTS

    def is_llm_usable(self) -> bool:
        """O `.env` aponta para um modelo que pode gerar a ata (D14): configurado e nao
        bloqueado. Sem isso nao ha IA por este caminho."""
        return (
            self.minutes_provider == "openai_compatible"
            and bool(self.llm_model.strip())
            and (self.is_llm_url_local() or self.allow_external_llm)
        )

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
