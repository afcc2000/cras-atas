"""Rotas de pareamento (token ou ticket efemero), emissao de ticket/QR e encerramento de sessao."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from cras_atas.auth import (
    PAIR_TICKET_TTL_SEC,
    SESSION_COOKIE_NAME,
    PairingRateLimiter,
    PairingTicketStore,
    create_pair_ticket,
    is_allowed_cross_origin_https,
    is_authorized,
    is_direct_loopback_request,
    is_https_request,
    rate_limited_response,
    session_cookie_params,
    session_cookie_value,
    unauthorized_response,
    verify_token,
)
from cras_atas.config import Settings, get_settings, normalize_origin
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.pairing import pair_link, render_qr_svg_path
from cras_atas.schemas import (
    ErrorCode,
    PairRequest,
    PairResponse,
    PairTicketRequest,
    PairTicketResponse,
    error_payload,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
logger = logging.getLogger(f"{LOGGER_NAME}.auth")

PAIRING_DISABLED_MESSAGE = "Pareamento não está ativo neste servidor."
INVALID_BASE_URL_MESSAGE = "Endereco base invalido para o QR Code."


def _settings_for(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


def _pairing_store(request: Request) -> PairingTicketStore:
    store = getattr(request.app.state, "pairing_store", None)
    if store is None:
        store = PairingTicketStore()
        request.app.state.pairing_store = store
    return store


def _pairing_rate_limiter(request: Request) -> PairingRateLimiter:
    limiter = getattr(request.app.state, "pairing_rate_limiter", None)
    if limiter is None:
        limiter = PairingRateLimiter()
        request.app.state.pairing_rate_limiter = limiter
    return limiter


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _cookie_params(request: Request, settings: Settings) -> dict[str, Any]:
    return session_cookie_params(
        secure=is_https_request(request.scope),
        cross_origin_https=is_allowed_cross_origin_https(
            request.scope, settings.cors_origins_list
        ),
    )


def _validation_error(message: str) -> JSONResponse:
    return JSONResponse(error_payload(ErrorCode.VALIDATION_ERROR, message), status_code=400)


@router.post("/pair", response_model=PairResponse)
def pair_device(
    payload: PairRequest,
    request: Request,
    response: Response,
) -> PairResponse | Response:
    """Troca o token (ou um ticket efemero de uso unico) por um cookie de sessao HMAC."""
    settings = _settings_for(request)
    method = "ticket" if payload.ticket is not None else "token"
    limiter = _pairing_rate_limiter(request)
    client_ip = _client_ip(request)
    retry_after = limiter.check_pair(client_ip)
    if retry_after:
        log_event(
            logger,
            "pair_rate_limited",
            logging.WARNING,
            pair_method=method,
            status_code=429,
        )
        return rate_limited_response(retry_after)

    if payload.ticket is not None:
        accepted = bool(settings.access_token) and _pairing_store(request).consume(
            payload.ticket, settings.access_token
        )
    else:
        accepted = verify_token(payload.token, settings.access_token)
    if not accepted:
        log_event(logger, "pair_failed", logging.WARNING, pair_method=method, status_code=401)
        limiter.record_pair_failure(client_ip)
        return unauthorized_response()

    response.set_cookie(
        value=session_cookie_value(settings.access_token),
        **_cookie_params(request, settings),
    )
    response.headers["Cache-Control"] = "no-store"
    log_event(logger, "pair_succeeded", pair_method=method)
    return PairResponse()


@router.post("/pair-ticket", response_model=PairTicketResponse)
def issue_pair_ticket(
    request: Request,
    response: Response,
    payload: PairTicketRequest | None = None,
) -> PairTicketResponse | Response:
    """Emite ticket de 5 min/uso unico + QR (SVG path) de `<base>/#pair=<ticket>`.

    So para loopback direto (o proprio PC, sem proxy) ou sessao ja autorizada (MOB-SEC-03).
    """
    settings = _settings_for(request)
    if not settings.auth_required:
        return _validation_error(PAIRING_DISABLED_MESSAGE)
    if not (
        is_direct_loopback_request(request.scope)
        or is_authorized(request.scope, settings.access_token)
    ):
        return unauthorized_response()

    retry_after = _pairing_rate_limiter(request).check_and_record_pair_ticket(
        _client_ip(request)
    )
    if retry_after:
        log_event(
            logger,
            "pair_rate_limited",
            logging.WARNING,
            pair_method="ticket",
            status_code=429,
        )
        return rate_limited_response(retry_after)

    raw_base = payload.base_url if payload is not None else ""
    if not raw_base:
        scheme = "https" if is_https_request(request.scope) else request.url.scheme
        raw_base = f"{scheme}://{request.headers.get('host', '')}"
    try:
        link_base = normalize_origin(raw_base)
    except ValueError:
        return _validation_error(INVALID_BASE_URL_MESSAGE)

    ticket = create_pair_ticket(settings.access_token, ttl_sec=PAIR_TICKET_TTL_SEC)
    try:
        qr_size, qr_svg_path = render_qr_svg_path(pair_link(link_base, ticket))
    except ValueError:  # base valida, mas longa demais para o QR v10
        return _validation_error(INVALID_BASE_URL_MESSAGE)
    response.headers["Cache-Control"] = "no-store"
    log_event(logger, "pair_ticket_issued", count=1)
    return PairTicketResponse(
        ticket=ticket,
        expires_in_sec=PAIR_TICKET_TTL_SEC,
        qr_size=qr_size,
        qr_svg_path=qr_svg_path,
    )


@router.post("/logout", status_code=204, response_class=Response)
def logout(request: Request) -> Response:
    """Expira o cookie de sessao (mesmos `Secure`/`SameSite` do pareamento), sem conteudo."""
    params = _cookie_params(request, _settings_for(request))
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=bool(params["secure"]),
        samesite=params["samesite"],
    )
    return response
