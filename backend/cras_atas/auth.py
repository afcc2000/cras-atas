"""Autenticacao local por token de pareamento (ADR-0004, RNF-02).

- Ativa somente quando `CRAS_ACCESS_TOKEN` esta definido.
- Protege tudo sob `/api/` exceto `PUBLIC_API_PATHS` (health, pair, logout).
- Aceita o header `X-Cras-Token` ou o cookie `cras_session`. O cookie guarda um HMAC derivado
  do token (nunca o token bruto), entao trocar o token invalida todas as sessoes.
- Comparacoes em tempo constante (`hmac.compare_digest`).
- Rejeicao: `401` com envelope `{"error": {"code": "unauthorized", "message"}}`.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Mapping
from typing import Any

from starlette.datastructures import Headers
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from cras_atas.schemas import ErrorCode, error_payload

SESSION_COOKIE_NAME = "cras_session"
TOKEN_HEADER_NAME = "X-Cras-Token"  # noqa: S105 - nome do header, nao segredo
SESSION_MAX_AGE_SEC = 180 * 24 * 60 * 60
API_PREFIX = "/api"
PUBLIC_API_PATHS = frozenset({"/api/v1/health", "/api/v1/auth/pair", "/api/v1/auth/logout"})
UNAUTHORIZED_MESSAGE = "Acesso nao autorizado. Pareie este aparelho com o codigo do computador."

_SESSION_CONTEXT = b"cras-session-v1"
_MULTI_SLASH = re.compile(r"/{2,}")


def normalize_path(path: str) -> str:
    """Normaliza para decidir autorizacao: `\\`->`/`, barras repetidas, caixa e barra final."""
    normalized = _MULTI_SLASH.sub("/", (path or "/").replace("\\", "/")).lower()
    if len(normalized) > 1:
        normalized = normalized.rstrip("/") or "/"
    return normalized


def requires_auth(path: str) -> bool:
    """`True` para qualquer caminho de API nao publico (falha fechado em truques de caminho)."""
    normalized = normalize_path(path)
    is_api = normalized == API_PREFIX or normalized.startswith(API_PREFIX + "/")
    return is_api and normalized not in PUBLIC_API_PATHS


def verify_token(candidate: str | None, expected: str) -> bool:
    if not expected or not candidate:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def session_cookie_value(access_token: str) -> str:
    """Valor do cookie de sessao: HMAC-SHA256 do contexto com o token como chave."""
    return hmac.new(access_token.encode("utf-8"), _SESSION_CONTEXT, hashlib.sha256).hexdigest()


def verify_session_cookie(candidate: str | None, access_token: str) -> bool:
    if not access_token or not candidate:
        return False
    expected = session_cookie_value(access_token)
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def is_https_request(scope: Mapping[str, Any]) -> bool:
    """HTTPS direto ou atras do Tailscale Serve (`X-Forwarded-Proto: https`)."""
    if scope.get("scheme") in {"https", "wss"}:
        return True
    forwarded = Headers(scope=scope).get("x-forwarded-proto", "")
    return forwarded.split(",")[0].strip().lower() == "https"


def session_cookie_params(secure: bool) -> dict[str, Any]:
    """Parametros para `Response.set_cookie(value=..., **params)`."""
    return {
        "key": SESSION_COOKIE_NAME,
        "max_age": SESSION_MAX_AGE_SEC,
        "path": "/",
        "httponly": True,
        "samesite": "strict",
        "secure": secure,
    }


def is_authorized(scope: Scope, access_token: str) -> bool:
    if not access_token:
        return True
    headers = Headers(scope=scope)
    if verify_token(headers.get(TOKEN_HEADER_NAME), access_token):
        return True
    cookies = cookie_parser(headers.get("cookie", ""))
    return verify_session_cookie(cookies.get(SESSION_COOKIE_NAME), access_token)


def unauthorized_response() -> JSONResponse:
    return JSONResponse(
        error_payload(ErrorCode.UNAUTHORIZED, UNAUTHORIZED_MESSAGE),
        status_code=401,
        headers={"Cache-Control": "no-store"},
    )


class LocalTokenAuthMiddleware:
    """Middleware ASGI puro (nao bufferiza corpo nem streaming de upload)."""

    def __init__(self, app: ASGIApp, access_token: str = "") -> None:
        self.app = app
        self._access_token = access_token or ""

    @property
    def enabled(self) -> bool:
        return bool(self._access_token)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            not self.enabled
            or scope["type"] not in {"http", "websocket"}
            or not requires_auth(scope.get("path", "/"))
            or is_authorized(scope, self._access_token)
        ):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        await unauthorized_response()(scope, receive, send)
