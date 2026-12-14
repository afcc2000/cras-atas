"""Rotas publicas de pareamento e encerramento de sessao."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from cras_atas.auth import (
    SESSION_COOKIE_NAME,
    is_https_request,
    session_cookie_params,
    session_cookie_value,
    unauthorized_response,
    verify_token,
)
from cras_atas.config import Settings, get_settings
from cras_atas.schemas import PairRequest, PairResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _settings_for(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


@router.post("/pair", response_model=PairResponse)
def pair_device(
    payload: PairRequest,
    request: Request,
    response: Response,
) -> PairResponse | Response:
    """Troca o codigo de pareamento por um cookie de sessao derivado por HMAC."""
    settings = _settings_for(request)
    if not verify_token(payload.token, settings.access_token):
        return unauthorized_response()

    response.set_cookie(
        value=session_cookie_value(settings.access_token),
        **session_cookie_params(secure=is_https_request(request.scope)),
    )
    response.headers["Cache-Control"] = "no-store"
    return PairResponse()


@router.post("/logout", status_code=204, response_class=Response)
def logout(request: Request) -> Response:
    """Expira o cookie de sessao sem retornar conteudo."""
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_https_request(request.scope),
        samesite="strict",
    )
    return response
