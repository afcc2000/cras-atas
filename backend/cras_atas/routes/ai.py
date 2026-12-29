"""Rotas da ata com IA (D5, plano 4.6, fatia B1).

| Rota | Quem |
| --- | --- |
| `GET /api/v1/ai` | PC e celular pareado |
| `POST /api/v1/ai/{provider}/check` | so PC |
| `POST /api/v1/ai/{provider}/test` | so PC |
| `PUT /api/v1/ai/active` | so PC |
| `DELETE /api/v1/ai/active` | PC e celular pareado |

"So PC" = `is_direct_loopback_request(scope)` **e** `X-Cras-Local: 1`. Ordem das respostas
(regra 5): `401` (middleware de auth), `403 ai_pc_only`, `400`, `ai_managed_by_env`,
`ai_not_available`, `ai_consent_required`. Para manter essa ordem, o provedor do caminho e
o corpo do `PUT` sao validados aqui, depois do `403`, e nao pelo FastAPI antes da rota.

As rotas sao sincronas: `check` e `test` podem levar ate o prazo da IA e rodam no
threadpool, sem travar o loop. Respostas so com codigos; nunca texto do CLI.
"""

from __future__ import annotations

import json
from collections.abc import Mapping

from fastapi import APIRouter, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from cras_atas.auth import is_direct_loopback_request
from cras_atas.routes.meetings import ApiError
from cras_atas.schemas import AI_HTTP_ERRORS, ErrorCode
from cras_atas.services.ai.contracts import (
    AI_PROVIDERS,
    AiBusyError,
    AiCancelledError,
    AIProvider,
    ProviderProfile,
)
from cras_atas.services.ai.runtime import (
    AiConsentRequiredError,
    AiNotAvailableError,
    AiRuntime,
    AiTestTooSoonError,
)
from cras_atas.services.ai.settings import (
    AIProviderOut,
    AIStateOut,
    AITurnOnRequest,
    expected_consent_version,
    is_managed_by_env,
    is_usable,
)

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])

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


def is_pc_request(request: Request) -> bool:
    """Acesso direto pelo PC (Host, Origem, proxy) e cabecalho proprio que forca preflight."""
    return (
        is_direct_loopback_request(request.scope)
        and request.headers.get(LOCAL_HEADER) == LOCAL_HEADER_VALUE
    )


def _require_pc(request: Request) -> None:
    if not is_pc_request(request):
        raise _ai_error(ErrorCode.AI_PC_ONLY)


def _provider(value: str) -> str:
    if value not in AI_PROVIDERS:
        raise ApiError(400, ErrorCode.VALIDATION_ERROR, INVALID_PROVIDER_MESSAGE)
    return value


def _state(
    request: Request,
    runtime: AiRuntime,
    profiles: Mapping[AIProvider, ProviderProfile] | None = None,
) -> AIStateOut:
    return runtime.state(
        can_manage=is_direct_loopback_request(request.scope), profiles=profiles
    )


@router.get("", response_model=AIStateOut)
def get_ai(request: Request) -> AIStateOut:
    """Estado salvo. Nao executa CLI nem chama a rede."""
    return _state(request, _runtime(request))


@router.post("/{provider}/check", response_model=AIProviderOut)
def check_provider(provider: str, request: Request) -> AIProviderOut:
    """Atualiza o estado sem chamar o modelo. Aceito em `not_evaluated`."""
    runtime = _runtime(request)
    _require_pc(request)
    name = _provider(provider)
    try:
        return runtime.check(name)  # type: ignore[arg-type]
    except AiBusyError:
        raise _ai_error(ErrorCode.AI_BUSY) from None
    except AiCancelledError:
        raise _ai_error(ErrorCode.AI_BUSY) from None


@router.post("/{provider}/test", response_model=AIProviderOut)
def test_provider(provider: str, request: Request) -> AIProviderOut:
    """Uma chamada minima com frase ficticia. So `ready` ou `experimental`; 30 s entre testes."""
    runtime = _runtime(request)
    _require_pc(request)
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
async def turn_on(request: Request) -> AIStateOut:
    """Liga a IA escolhida. Exige `ready`/`experimental`, aceite e treino na versao esperada."""
    runtime = _runtime(request)
    _require_pc(request)
    body = await _turn_on_body(request)
    if is_managed_by_env(request.app.state.settings):
        raise _ai_error(ErrorCode.AI_MANAGED_BY_ENV)
    profiles = await run_in_threadpool(lambda: runtime.profiles)
    if not is_usable(profiles, body.provider):
        raise _ai_error(ErrorCode.AI_NOT_AVAILABLE)
    if not body.has_consent(expected_consent_version(profiles, body.provider)):
        raise _ai_error(ErrorCode.AI_CONSENT_REQUIRED)
    await run_in_threadpool(runtime.turn_on, body.provider, body.consent_version)
    return await run_in_threadpool(_state, request, runtime, profiles)


@router.delete("/active", response_model=AIStateOut)
def turn_off(request: Request) -> AIStateOut:
    """Desliga na hora, inclusive com chamada em andamento. Pode repetir sem erro."""
    runtime = _runtime(request)
    runtime.turn_off()
    return _state(request, runtime)
