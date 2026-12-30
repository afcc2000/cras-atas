"""Rotas da ata com IA (D5, plano 4.6, fatia B1).

| Rota | Quem |
| --- | --- |
| `GET /api/v1/ai` | PC e celular pareado |
| `POST /api/v1/ai/{provider}/check` | PC; celular pareado se permitido |
| `POST /api/v1/ai/{provider}/test` | PC; celular pareado se permitido |
| `PUT /api/v1/ai/active` | PC; celular pareado se permitido |
| `DELETE /api/v1/ai/active` | PC e celular pareado |
| `POST /api/v1/ai/chatgpt/login` | PC; celular pareado se permitido |
| `GET`/`DELETE /api/v1/ai/chatgpt/login` | PC e celular pareado; link e codigo so p/ quem age |

Quem pode agir sai de uma funcao so (`manage_access`, plano 8.3): o PC
(`is_direct_loopback_request` **e** `X-Cras-Local: 1`) ou o celular pareado, com
`CRAS_AI_REMOTE_CONTROL` ligado, token, sem Funnel, HTTPS, mesma origem e o mesmo
cabecalho. Ordem das respostas: `401` (middleware de auth), `403 ai_pc_only`,
`429 rate_limited` (so celular), `400`, `ai_managed_by_env`, `ai_not_available`,
`ai_consent_required`. Para manter essa ordem, o provedor do caminho e
o corpo do `PUT` sao validados aqui, depois do `403`, e nao pelo FastAPI antes da rota.

As rotas sao sincronas: `check` e `test` podem levar ate o prazo da IA e rodam no
threadpool, sem travar o loop. Respostas so com codigos; nunca texto do CLI.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Mapping
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse

from cras_atas.auth import is_direct_loopback_request, rate_limited_response
from cras_atas.config import normalize_origin
from cras_atas.db import DatabaseError
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.routes.meetings import ApiError
from cras_atas.schemas import AI_HTTP_ERRORS, ErrorCode
from cras_atas.services.ai.codex_login import LoginSnapshot
from cras_atas.services.ai.contracts import (
    AI_PROVIDERS,
    AiBusyError,
    AiCancelledError,
    AIProvider,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import (
    AiAlreadyConnectedError,
    AiConsentRequiredError,
    AiLoginInProgressError,
    AiNotAvailableError,
    AiRuntime,
    AiTestTooSoonError,
)
from cras_atas.services.ai.settings import (
    AILoginOut,
    AIProviderOut,
    AIStateOut,
    AITurnOnRequest,
    expected_consent_version,
    is_managed_by_env,
    is_usable,
)

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])

logger = logging.getLogger(f"{LOGGER_NAME}.ai")

Origin = Literal["pc", "paired"]

FUNNEL_HEADER = "Tailscale-Funnel-Request"
LOCAL_HEADER = "X-Cras-Local"
LOCAL_HEADER_VALUE = "1"
MAX_BODY_BYTES = 4096
INVALID_PROVIDER_MESSAGE = "Requisicao invalida. Confira os campos enviados. Campos: provider."
INVALID_BODY_MESSAGE = "Requisicao invalida. Confira os campos enviados."


def _ai_error(code: ErrorCode) -> ApiError:
    status, message = AI_HTTP_ERRORS[code]
    return ApiError(status, code, message)


def _runtime(request: Request) -> AiRuntime:
    runtime = getattr(request.app.state, "ai_runtime", None)
    if not isinstance(runtime, AiRuntime):
        raise ApiError(404, ErrorCode.NOT_FOUND, "Recurso nao encontrado.")
    return runtime


def _same_origin(request: Request, *, write: bool) -> bool:
    """`Origin` e `Sec-Fetch-Site` do proprio app; na leitura, so valem se presentes."""
    origin = request.headers.get("origin")
    if origin is None:
        if write:
            return False
    else:
        try:
            own = normalize_origin(f"https://{request.headers.get('host', '')}")
            if normalize_origin(origin) != own:
                return False
        except ValueError:
            return False
    return request.headers.get("sec-fetch-site") in (None, "same-origin")


def manage_access(request: Request, *, write: bool) -> tuple[Origin | None, str | None]:
    """`(origem, motivo)`: quem pode gerenciar a IA. `write` e um `POST`/`PUT` de acao.

    O HTTPS vem so de `scope["scheme"]`, que o uvicorn ajusta apenas para o proxy local;
    `X-Forwarded-Proto` nunca e lido aqui.
    """
    has_header = request.headers.get(LOCAL_HEADER) == LOCAL_HEADER_VALUE
    if is_direct_loopback_request(request.scope):
        return ("pc" if has_header or not write else None), None
    settings = request.app.state.settings
    if not settings.ai_remote_control:
        return None, "remote_disabled"
    if not settings.access_token:
        return None, "pairing_required"
    if FUNNEL_HEADER in request.headers:
        return None, "public_access"
    if request.scope.get("scheme") != "https":
        return None, "https_required"
    if not _same_origin(request, write=write):
        return None, "cross_origin"
    if write and not has_header:
        return None, None
    return "paired", None


def _require_manage(request: Request, runtime: AiRuntime) -> tuple[Origin, JSONResponse | None]:
    """`403` se nao pode; para o celular, `429` pronto quando passa do limite."""
    origin, _reason = manage_access(request, write=True)
    if origin is None:
        raise _ai_error(ErrorCode.AI_PC_ONLY)
    if origin == "paired":
        retry_after = runtime.remote_limiter.acquire()
        if retry_after:
            return origin, rate_limited_response(retry_after)
    return origin, None


def _provider(value: str) -> str:
    if value not in AI_PROVIDERS:
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, INVALID_PROVIDER_MESSAGE)
    return value


def _state(
    request: Request,
    runtime: AiRuntime,
    profiles: Mapping[AIProvider, ProviderProfile] | None = None,
) -> AIStateOut:
    origin, reason = manage_access(request, write=False)
    return runtime.state(
        can_manage=origin is not None, manage_blocked_reason=reason, profiles=profiles
    )


def _active_saved(runtime: AiRuntime) -> str | None:
    """Provedor ligado antes do `DELETE`; erro de leitura nunca impede desligar."""
    try:
        return runtime.saved_provider()
    except (sqlite3.Error, DatabaseError, OSError, ValueError):
        return None


@router.get("", response_model=AIStateOut)
def get_ai(request: Request) -> AIStateOut:
    """Estado salvo. Nao executa CLI nem chama a rede."""
    return _state(request, _runtime(request))


@router.post("/{provider}/check", response_model=AIProviderOut)
def check_provider(provider: str, request: Request) -> AIProviderOut | JSONResponse:
    """Atualiza o estado sem chamar o modelo. Aceito em `not_evaluated`."""
    runtime = _runtime(request)
    origin, limited = _require_manage(request, runtime)
    if limited is not None:
        return limited
    name = _provider(provider)
    try:
        result = runtime.check(name)  # type: ignore[arg-type]
    except AiBusyError:
        raise _ai_error(ErrorCode.AI_BUSY) from None
    except AiCancelledError:
        raise _ai_error(ErrorCode.AI_BUSY) from None
    log_event(
        logger,
        "ai_check_finished",
        provider=name,
        status=result.status.value,
        origin=origin,
    )
    return result


@router.post("/{provider}/test", response_model=AIProviderOut)
def test_provider(provider: str, request: Request) -> AIProviderOut | JSONResponse:
    """Uma chamada minima com frase ficticia. So `ready` ou `experimental`; 30 s entre testes."""
    runtime = _runtime(request)
    _origin, limited = _require_manage(request, runtime)
    if limited is not None:
        return limited
    name = _provider(provider)
    profiles = runtime.profiles
    if not is_usable(profiles, name):
        raise _ai_error(ErrorCode.AI_NOT_AVAILABLE)
    try:
        return runtime.test(name, profiles=profiles)  # type: ignore[arg-type]
    except AiNotAvailableError:
        raise _ai_error(ErrorCode.AI_NOT_AVAILABLE) from None
    except AiConsentRequiredError:
        raise _ai_error(ErrorCode.AI_CONSENT_REQUIRED) from None
    except AiTestTooSoonError:
        raise _ai_error(ErrorCode.AI_TEST_TOO_SOON) from None
    except (AiBusyError, AiCancelledError):
        raise _ai_error(ErrorCode.AI_BUSY) from None


async def _turn_on_body(request: Request) -> AITurnOnRequest:
    raw = await request.body()
    if len(raw) > MAX_BODY_BYTES:
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, INVALID_BODY_MESSAGE)
    try:
        return AITurnOnRequest.model_validate(json.loads(raw or b"null"))
    except (ValueError, ValidationError, RecursionError):
        # Nunca ecoa o valor enviado. JSON muito aninhado levanta `RecursionError`.
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, INVALID_BODY_MESSAGE) from None


@router.put("/active", response_model=AIStateOut)
async def turn_on(request: Request) -> AIStateOut | JSONResponse:
    """Liga a IA escolhida. Exige `ready`/`experimental`, aceite e treino na versao esperada."""
    runtime = _runtime(request)
    origin, limited = _require_manage(request, runtime)
    if limited is not None:
        return limited
    body = await _turn_on_body(request)
    if is_managed_by_env(request.app.state.settings):
        raise _ai_error(ErrorCode.AI_MANAGED_BY_ENV)
    profiles = await run_in_threadpool(lambda: runtime.profiles)
    if not is_usable(profiles, body.provider):
        raise _ai_error(ErrorCode.AI_NOT_AVAILABLE)
    if not body.has_consent(expected_consent_version(profiles, body.provider)):
        raise _ai_error(ErrorCode.AI_CONSENT_REQUIRED)
    await run_in_threadpool(
        runtime.turn_on, body.provider, body.consent_version, consent_origin=origin
    )
    log_event(logger, "ai_enabled", provider=body.provider, origin=origin)
    return await run_in_threadpool(_state, request, runtime, profiles)


@router.delete("/active", response_model=AIStateOut)
def turn_off(request: Request) -> AIStateOut:
    """Desliga na hora, inclusive com chamada em andamento. Pode repetir sem erro."""
    runtime = _runtime(request)
    previous = _active_saved(runtime)
    runtime.turn_off()
    if previous is not None:
        origin = "pc" if is_direct_loopback_request(request.scope) else "paired"
        log_event(logger, "ai_disabled", provider=previous, origin=origin)
    return _state(request, runtime)


def _login_out(snapshot: LoginSnapshot, *, reveal: bool) -> AILoginOut:
    """Link e codigo so enquanto `pending` e so para quem pode gerenciar."""
    show = reveal and snapshot.state == "pending"
    return AILoginOut(
        state=snapshot.state,
        login_id=snapshot.login_id,
        verification_url=snapshot.verification_url if show else None,
        user_code=snapshot.user_code if show else None,
        expires_at=snapshot.expires_at,
        error_code=snapshot.error_code,
    )


@router.post("/chatgpt/login", response_model=AILoginOut)
def start_chatgpt_login(request: Request) -> AILoginOut | JSONResponse:
    """Comeca o login por codigo de dispositivo. Espera o codigo (ou a falha)."""
    runtime = _runtime(request)
    origin, limited = _require_manage(request, runtime)
    if limited is not None:
        return limited
    if is_managed_by_env(request.app.state.settings):
        raise _ai_error(ErrorCode.AI_MANAGED_BY_ENV)
    try:
        snapshot = runtime.start_login(origin)
    except AiNotAvailableError:
        raise _ai_error(ErrorCode.AI_NOT_AVAILABLE) from None
    except AiAlreadyConnectedError:
        raise _ai_error(ErrorCode.AI_ALREADY_CONNECTED) from None
    except AiLoginInProgressError:
        raise _ai_error(ErrorCode.AI_LOGIN_IN_PROGRESS) from None
    except (AiBusyError, AiCancelledError):
        raise _ai_error(ErrorCode.AI_BUSY) from None
    return _login_out(snapshot, reveal=True)


@router.get("/chatgpt/login", response_model=AILoginOut)
def get_chatgpt_login(request: Request) -> AILoginOut:
    runtime = _runtime(request)
    origin, _reason = manage_access(request, write=False)
    return _login_out(runtime.login.snapshot(), reveal=origin is not None)


@router.delete("/chatgpt/login", response_model=AILoginOut)
def cancel_chatgpt_login(request: Request) -> AILoginOut:
    """Cancela o login pendente. Pode repetir sem erro."""
    return _login_out(_runtime(request).login.cancel(), reveal=False)
