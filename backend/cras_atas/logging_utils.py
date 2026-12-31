"""Logs JSON estruturados com redaction obrigatoria (RNF-06 / SEC-06).

Regras:
- Cada linha e um objeto JSON com `ts`, `level`, `logger`, `event` e apenas campos permitidos
  (`SAFE_FIELDS`). Qualquer outro campo extra e substituido por `[REDACTED]`.
- Mensagens e valores passam por redaction de segredos configurados e de padroes de token.
- Excecoes registram somente o tipo (a mensagem pode conter texto falado ou nomes).
- Nunca logar transcricao, ata, nomes de participantes, `CRAS_ACCESS_TOKEN` ou `CRAS_LLM_API_KEY`.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import sys
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from cras_atas.config import Settings

LOGGER_NAME = "cras_atas"
REDACTED = "[REDACTED]"
FIELDS_ATTR = "cras_fields"
LOG_FILE_NAME = "app.log"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 3

SAFE_FIELDS = frozenset(
    {
        "meeting_id",
        "job_id",
        "stage",
        "status",
        "duration_ms",
        "model",
        "model_source",
        "model_unavailable",
        "provider",
        "error_code",
        "count",
        "queue_depth",
        "progress_pct",
        "audio_bytes",
        "audio_mime",
        "duration_sec",
        "segment_count",
        "speaker_count",
        "method",
        "path",
        "status_code",
        "external_llm_active",
        "auth_required",
        "version",
        "asr_provider",
        "asr_model",
        "pair_method",
        "processing_ms",
        "origin",
    }
)

_TOKEN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # Ticket efemero de pareamento `v1.<exp>.<nonce>.<sig>` (MOB-SEC-02).
    (re.compile(r"\bv1\.\d+\.[0-9a-fA-F]{16}\.[0-9a-fA-F]{32}\b"), REDACTED),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]+"), "Bearer " + REDACTED),
    (
        re.compile(
            r"(?i)\b(x-cras-token|cras_session|access[_-]?token|api[_-]?key|pair[_-]?ticket"
            r"|ticket|token|password|secret)"
            r"(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&]+)"
        ),
        r"\1\2" + REDACTED,
    ),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}"), REDACTED),
    (re.compile(r"\b[0-9a-fA-F]{32,}\b"), REDACTED),
)


def redact_text(value: str, secrets: Iterable[str] = ()) -> str:
    """Remove segredos conhecidos e padroes de token de um texto."""
    out = value
    for secret in sorted({s for s in secrets if s}, key=len, reverse=True):
        out = out.replace(secret, REDACTED)
    for pattern, replacement in _TOKEN_PATTERNS:
        out = pattern.sub(replacement, out)
    return out


def _sanitize_value(value: Any, secrets: Iterable[str]) -> Any:
    if value is None or isinstance(value, bool | int | float):
        return value
    return redact_text(str(value), secrets)


def sanitize_fields(fields: Mapping[str, Any], secrets: Iterable[str] = ()) -> dict[str, Any]:
    """Mantem apenas campos permitidos; o resto vira `[REDACTED]`."""
    secrets = tuple(secrets)
    clean: dict[str, Any] = {}
    for key, value in fields.items():
        if key in SAFE_FIELDS:
            clean[key] = _sanitize_value(value, secrets)
        else:
            clean[key] = REDACTED
    return clean


class RedactionFilter(logging.Filter):
    """Filtro obrigatorio: aplica redaction na mensagem e nos campos estruturados."""

    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = tuple(s for s in secrets if s)

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except (TypeError, ValueError):
            message = str(record.msg)
        record.msg = redact_text(message, self._secrets)
        record.args = None
        fields = getattr(record, FIELDS_ATTR, None)
        if isinstance(fields, Mapping):
            setattr(record, FIELDS_ATTR, sanitize_fields(fields, self._secrets))
        return True


class JsonFormatter(logging.Formatter):
    """Uma linha JSON por evento, sem stack trace nem mensagem de excecao."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        fields = getattr(record, FIELDS_ATTR, None)
        if isinstance(fields, Mapping):
            for key, value in fields.items():
                if key not in payload:
                    payload[key] = value
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, default=str)


def log_event(
    logger: logging.Logger,
    event: str,
    level: int = logging.INFO,
    *,
    exc_info: bool = False,
    **fields: Any,
) -> None:
    """Registra um evento estruturado. Campos fora de `SAFE_FIELDS` sao redigidos."""
    logger.log(level, event, extra={FIELDS_ATTR: dict(fields)}, exc_info=exc_info)


def _close_handlers(logger: logging.Logger) -> None:
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        with contextlib.suppress(OSError):
            handler.close()


def setup_logging(settings: Settings, *, to_stdout: bool = True) -> logging.Logger:
    """Configura o logger `cras_atas` (stdout + `<data_dir>/logs/app.log` rotacionado)."""
    logger = logging.getLogger(LOGGER_NAME)
    _close_handlers(logger)
    logger.setLevel(settings.log_level)
    logger.propagate = False

    redaction = RedactionFilter(settings.secret_values())
    formatter = JsonFormatter()

    handlers: list[logging.Handler] = []
    if to_stdout:
        handlers.append(logging.StreamHandler(sys.stdout))
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    handlers.append(
        RotatingFileHandler(
            settings.logs_dir / LOG_FILE_NAME,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
            delay=True,
        )
    )
    for handler in handlers:
        handler.addFilter(redaction)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


def shutdown_logging(logger: logging.Logger | None = None) -> None:
    """Fecha os handlers (libera `app.log` no Windows)."""
    _close_handlers(logger or logging.getLogger(LOGGER_NAME))
