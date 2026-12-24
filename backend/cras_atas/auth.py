"""Autenticacao local por token de pareamento (ADR-0004, RNF-02).

- Ativa somente quando `CRAS_ACCESS_TOKEN` esta definido.
- Protege tudo sob `/api/` exceto `PUBLIC_API_PATHS` (health, pair, logout).
- Aceita o header `X-Cras-Token` ou o cookie `cras_session`. O cookie guarda um HMAC derivado
  do token (nunca o token bruto), entao trocar o token invalida todas as sessoes.
- Comparacoes em tempo constante (`hmac.compare_digest`).
- Rejeicao: `401` com envelope `{"error": {"code": "unauthorized", "message"}}`.
- Ticket efemero de pareamento (ADR-0007, MOB-SEC-02/03): `v1.<exp>.<nonce>.<sig>`, HMAC-SHA256
  com o token como chave, TTL 300 s e uso unico em `PairingTicketStore` (memoria). O token
  permanente nunca entra no ticket, na URL ou no QR.
- Sem token (modo local), `LocalHostGuardMiddleware` so aceita `Host` com nome de acesso local
  e recusa pedidos que alteram dados vindos de outra origem, antes de qualquer rota.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import re
import secrets
import threading
import time
from collections import deque
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.requests import cookie_parser
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from cras_atas.config import normalize_origin
from cras_atas.schemas import ErrorCode, error_payload

SESSION_COOKIE_NAME = "cras_session"
TOKEN_HEADER_NAME = "X-Cras-Token"  # noqa: S105 - nome do header, nao segredo
SESSION_MAX_AGE_SEC = 180 * 24 * 60 * 60
API_PREFIX = "/api"
PUBLIC_API_PATHS = frozenset({"/api/v1/health", "/api/v1/auth/pair", "/api/v1/auth/logout"})
UNAUTHORIZED_MESSAGE = "Acesso nao autorizado. Pareie este aparelho com o codigo do computador."

# Emissao de ticket: fora de PUBLIC_API_PATHS; liberado so para loopback direto ou sessao valida.
PAIR_TICKET_PATH = "/api/v1/auth/pair-ticket"
PAIR_TICKET_TTL_SEC = 300
PAIR_TICKET_MAX_FUTURE_SEC = 600
PAIR_TICKET_STORE_MAX_ENTRIES = 4096
PAIR_RATE_WINDOW_SEC = 60
PAIR_FAIL_LIMIT_PER_IP = 10
PAIR_FAIL_LIMIT_GLOBAL = 30
PAIR_TICKET_LIMIT_PER_IP = 10
PAIR_RATE_MAX_KEYS = 4096
RATE_LIMITED_MESSAGE = "Muitas tentativas em pouco tempo. Aguarde antes de tentar novamente."

_SESSION_CONTEXT = b"cras-session-v1"
_PAIR_TICKET_CONTEXT = "cras-pair-v1"
_PAIR_TICKET_RE = re.compile(r"^v1\.(\d{1,12})\.([0-9a-f]{16})\.([0-9a-f]{32})$")
_MULTI_SLASH = re.compile(r"/{2,}")
_LOOPBACK_CLIENTS = frozenset({"127.0.0.1", "::1"})
_LOOPBACK_HOSTNAMES = frozenset({"127.0.0.1", "::1", "localhost"})
_PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "forwarded")
_LOOPBACK_FETCH_SITES = frozenset({"same-origin", "none"})
_HOST_PORT_SUFFIX = re.compile(r"(?::[0-9]{1,5})?")
_DEFAULT_PORTS = {"http": "80", "https": "443"}
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
INVALID_HOST_MESSAGE = "Endereco de acesso invalido. Abra o app pelo endereco local do computador."
CROSS_ORIGIN_MESSAGE = "Pedido de outra origem recusado."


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


def session_cookie_params(secure: bool, *, cross_origin_https: bool = False) -> dict[str, Any]:
    """Parametros para `Response.set_cookie(value=..., **params)`.

    `SameSite=None; Secure` somente para cross-origin HTTPS autorizado (ADR-0007); em todos os
    outros casos `SameSite=Strict` e `Secure` conforme o transporte.
    """
    cross_site = bool(cross_origin_https and secure)
    return {
        "key": SESSION_COOKIE_NAME,
        "max_age": SESSION_MAX_AGE_SEC,
        "path": "/",
        "httponly": True,
        "samesite": "none" if cross_site else "strict",
        "secure": True if cross_site else secure,
    }


def _host_origin_netloc(host: str, scheme: str) -> str:
    """`Host` sem a porta padrao do esquema, em minusculas (para comparar com `Origin`)."""
    value = host.strip().lower()
    default_port = _DEFAULT_PORTS.get(scheme)
    if default_port and value.endswith(f":{default_port}") and not value.endswith("]"):
        value = value[: -(len(default_port) + 1)]
    return value


def is_allowed_cross_origin_https(
    scope: Mapping[str, Any], allowed_origins: Sequence[str]
) -> bool:
    """`True` so para HTTPS com `Origin` na allowlist e diferente da origem do `Host` atual."""
    if not allowed_origins or not is_https_request(scope):
        return False
    headers = Headers(scope=scope)
    origin = headers.get("origin", "").strip().lower().rstrip("/")
    if not origin or origin not in {item.lower() for item in allowed_origins}:
        return False
    try:
        origin_parts = urlsplit(origin)
    except ValueError:
        return False
    host = _host_origin_netloc(headers.get("host", ""), "https")
    origin_netloc = _host_origin_netloc(origin_parts.netloc, origin_parts.scheme)
    return not (origin_parts.scheme == "https" and origin_netloc == host)


def _hostname_from_host_header(host: str) -> str:
    """Hostname do `Host`; vazio (falha fechado) se a porta ou o literal IPv6 forem malformados."""
    value = host.strip().lower()
    if value.startswith("["):
        end = value.find("]")
        if end < 0 or not _HOST_PORT_SUFFIX.fullmatch(value[end + 1 :]):
            return ""
        return value[1:end]
    if value.count(":") > 1:
        return ""  # IPv6 sem colchetes nao e um `Host` valido
    name, sep, port = value.partition(":")
    if sep and not _HOST_PORT_SUFFIX.fullmatch(sep + port):
        return ""
    return name


def _is_same_loopback_origin(origin: str, scope: Mapping[str, Any], host: str) -> bool:
    """`Origin` igual a propria origem loopback `scheme://Host` (rejeita `null` e outras)."""
    scheme = "https" if scope.get("scheme") in {"https", "wss"} else "http"
    try:
        return normalize_origin(origin) == normalize_origin(f"{scheme}://{host.strip()}")
    except ValueError:
        return False


def is_direct_loopback_request(scope: Mapping[str, Any]) -> bool:
    """Loopback real, sem proxy e sem navegador cross-origin (MOB-SEC-01/03).

    `True` somente quando:
    - o cliente TCP e `127.0.0.1`/`::1`;
    - nenhum cabecalho de proxy (`X-Forwarded-For/Host/Proto`, `Forwarded`) esta presente (o
      Tailscale Serve sempre envia `X-Forwarded-*`, entao nunca passa como loopback direto);
    - o `Host` tambem e loopback (defesa contra DNS rebinding);
    - `Sec-Fetch-Site`, se presente, e `same-origin` ou `none`, e `Origin`, se presente, e a
      propria origem loopback `scheme://Host` (bloqueia CSRF/CORS de outra pagina aberta no PC,
      inclusive `Origin: null`). Chamadas cross-origin legitimas usam sessao (`is_authorized`).
    """
    client = scope.get("client")
    if not client or client[0] not in _LOOPBACK_CLIENTS:
        return False
    headers = Headers(scope=scope)
    if any(name in headers for name in _PROXY_HEADERS):
        return False
    host = headers.get("host", "")
    if _hostname_from_host_header(host) not in _LOOPBACK_HOSTNAMES:
        return False
    fetch_site = headers.get("sec-fetch-site")
    if fetch_site is not None and fetch_site.strip().lower() not in _LOOPBACK_FETCH_SITES:
        return False
    origin = headers.get("origin")
    return origin is None or _is_same_loopback_origin(origin, scope, host)


# --- Ticket efemero de pareamento (RF-M03) ----------------------------------------------------


def _pair_ticket_signature(access_token: str, exp: int, nonce: str) -> str:
    message = f"{_PAIR_TICKET_CONTEXT}:{exp}:{nonce}".encode()
    return hmac.new(access_token.encode("utf-8"), message, hashlib.sha256).hexdigest()[:32]


def create_pair_ticket(
    access_token: str, *, ttl_sec: int = PAIR_TICKET_TTL_SEC, now: int | None = None
) -> str:
    """Ticket `v1.<exp>.<nonce>.<sig>` assinado com o token (que nunca aparece no ticket)."""
    if not access_token:
        raise ValueError("Pareamento desativado: CRAS_ACCESS_TOKEN nao configurado.")
    if not 1 <= ttl_sec <= PAIR_TICKET_MAX_FUTURE_SEC:
        raise ValueError(f"ttl_sec deve estar entre 1 e {PAIR_TICKET_MAX_FUTURE_SEC}.")
    issued_at = int(time.time()) if now is None else int(now)
    exp = issued_at + ttl_sec
    nonce = secrets.token_hex(8)
    return f"v1.{exp}.{nonce}.{_pair_ticket_signature(access_token, exp, nonce)}"


class PairingTicketStore:
    """Registro em memoria dos `nonce` ja consumidos (uso unico, thread-safe).

    So tickets com assinatura valida e dentro da validade entram no registro; entradas expiradas
    sao purgadas a cada consumo. Com o registro cheio, falha fechado (nunca permite reuso).
    """

    def __init__(self, max_entries: int = PAIR_TICKET_STORE_MAX_ENTRIES) -> None:
        if max_entries < 1:
            raise ValueError("max_entries deve ser >= 1.")
        self._max_entries = max_entries
        self._used: dict[str, int] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._used)

    def consume(self, ticket: str, access_token: str, *, now: int | None = None) -> bool:
        """`True` uma unica vez para ticket valido; `False` para formato, assinatura,
        expiracao, validade longa demais ou reuso."""
        if not access_token or not isinstance(ticket, str):
            return False
        match = _PAIR_TICKET_RE.fullmatch(ticket)
        if match is None:
            return False
        exp, nonce, signature = int(match.group(1)), match.group(2), match.group(3)
        current = int(time.time()) if now is None else int(now)
        if not current <= exp <= current + PAIR_TICKET_MAX_FUTURE_SEC:
            return False
        expected = _pair_ticket_signature(access_token, exp, nonce)
        if not hmac.compare_digest(signature.encode("ascii"), expected.encode("ascii")):
            return False
        with self._lock:
            self._purge_expired(current)
            if nonce in self._used or len(self._used) >= self._max_entries:
                return False
            self._used[nonce] = exp
        return True

    def _purge_expired(self, now: int) -> None:
        expired = [nonce for nonce, exp in self._used.items() if exp < now]
        for nonce in expired:
            del self._used[nonce]


class PairingRateLimiter:
    """Rate limits em janelas deslizantes, com estado limitado e operações thread-safe."""

    def __init__(self, max_keys: int = PAIR_RATE_MAX_KEYS) -> None:
        if max_keys < 1:
            raise ValueError("max_keys deve ser >= 1.")
        self._max_keys = max_keys
        self._pair_failures: dict[str, deque[float]] = {}
        self._global_pair_failures: deque[float] = deque()
        self._ticket_issuances: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._tracked_keys())

    def check_pair(self, client_ip: str, *, now: float | None = None) -> int:
        current = time.monotonic() if now is None else float(now)
        with self._lock:
            self._purge(current)
            retry_after = self._retry_after(
                self._global_pair_failures, PAIR_FAIL_LIMIT_GLOBAL, current
            )
            if retry_after:
                return retry_after
            failures = self._pair_failures.get(client_ip)
            if failures is not None:
                retry_after = self._retry_after(failures, PAIR_FAIL_LIMIT_PER_IP, current)
                if retry_after:
                    return retry_after
            elif not self._has_capacity(client_ip):
                # Sem espaço para acompanhar um host novo, negar sem ampliar o estado.
                return PAIR_RATE_WINDOW_SEC
            return 0

    def record_pair_failure(self, client_ip: str, *, now: float | None = None) -> None:
        current = time.monotonic() if now is None else float(now)
        with self._lock:
            self._purge(current)
            self._global_pair_failures.append(current)
            failures = self._pair_failures.get(client_ip)
            if failures is None:
                if not self._has_capacity(client_ip):
                    return
                failures = self._pair_failures[client_ip] = deque()
            failures.append(current)

    def check_and_record_pair_ticket(
        self, client_ip: str, *, now: float | None = None
    ) -> int:
        current = time.monotonic() if now is None else float(now)
        with self._lock:
            self._purge(current)
            issuances = self._ticket_issuances.get(client_ip)
            if issuances is not None:
                retry_after = self._retry_after(
                    issuances, PAIR_TICKET_LIMIT_PER_IP, current
                )
                if retry_after:
                    return retry_after
            elif not self._has_capacity(client_ip):
                return PAIR_RATE_WINDOW_SEC
            if issuances is None:
                issuances = self._ticket_issuances[client_ip] = deque()
            issuances.append(current)
            return 0

    def _tracked_keys(self) -> set[str]:
        return self._pair_failures.keys() | self._ticket_issuances.keys()

    def _has_capacity(self, client_ip: str) -> bool:
        return client_ip in self._tracked_keys() or len(self._tracked_keys()) < self._max_keys

    def _purge(self, now: float) -> None:
        cutoff = now - PAIR_RATE_WINDOW_SEC
        self._purge_queue(self._global_pair_failures, cutoff)
        for buckets in (self._pair_failures, self._ticket_issuances):
            for client_ip, events in list(buckets.items()):
                self._purge_queue(events, cutoff)
                if not events:
                    del buckets[client_ip]

    @staticmethod
    def _purge_queue(events: deque[float], cutoff: float) -> None:
        while events and events[0] <= cutoff:
            events.popleft()

    @staticmethod
    def _retry_after(events: deque[float], limit: int, now: float) -> int:
        if len(events) < limit:
            return 0
        return max(1, math.ceil(events[0] + PAIR_RATE_WINDOW_SEC - now))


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


def rate_limited_response(retry_after_sec: int) -> JSONResponse:
    return JSONResponse(
        error_payload(ErrorCode.RATE_LIMITED, RATE_LIMITED_MESSAGE),
        status_code=429,
        headers={
            "Retry-After": str(max(1, int(retry_after_sec))),
            "Cache-Control": "no-store",
        },
    )


class LocalTokenAuthMiddleware:
    """Middleware ASGI puro (nao bufferiza corpo nem streaming de upload)."""

    def __init__(self, app: ASGIApp, access_token: str = "") -> None:
        self.app = app
        self._access_token = access_token or ""

    @property
    def enabled(self) -> bool:
        return bool(self._access_token)

    @staticmethod
    def _is_loopback_pair_ticket(scope: Scope) -> bool:
        """`/auth/pair-ticket` passa sem sessao so em loopback direto (a rota revalida)."""
        return (
            scope["type"] == "http"
            and normalize_path(scope.get("path", "/")) == PAIR_TICKET_PATH
            and is_direct_loopback_request(scope)
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Preflights CORS sao respondidos antes, pelo CORSMiddleware externo (opt-in).
        if (
            not self.enabled
            or scope["type"] not in {"http", "websocket"}
            or not requires_auth(scope.get("path", "/"))
            or is_authorized(scope, self._access_token)
            or self._is_loopback_pair_ticket(scope)
        ):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        await unauthorized_response()(scope, receive, send)


def _error_response(status_code: int, code: ErrorCode, message: str) -> JSONResponse:
    return JSONResponse(
        error_payload(code, message),
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


def is_local_host_header(scope: Scope) -> bool:
    """Exatamente um `Host`, bem formado, com nome local (`127.0.0.1`, `localhost`, `[::1]`)."""
    hosts = Headers(scope=scope).getlist("host")
    return len(hosts) == 1 and _hostname_from_host_header(hosts[0]) in _LOOPBACK_HOSTNAMES


def is_allowed_write_origin(scope: Scope, allowed_origins: Sequence[str]) -> bool:
    """Origem aceita para pedido que altera dados quando nao ha token.

    - `Origin` presente: a propria origem local `scheme://Host` ou uma origem de
      `CRAS_CORS_ORIGINS` (ja normalizada); `null` e qualquer outra sao recusadas.
    - Sem `Origin`: `Sec-Fetch-Site`, se presente, precisa ser `same-origin` ou `none`.
      Clientes fora do navegador (sem nenhum dos dois) continuam aceitos.
    """
    headers = Headers(scope=scope)
    origin = headers.get("origin")
    if origin is not None:
        if _is_same_loopback_origin(origin, scope, headers.get("host", "")):
            return True
        try:
            return normalize_origin(origin) in set(allowed_origins)
        except ValueError:
            return False
    fetch_site = headers.get("sec-fetch-site")
    return fetch_site is None or fetch_site.strip().lower() in _LOOPBACK_FETCH_SITES


class LocalHostGuardMiddleware:
    """Modo local sem token: valida `Host` e origem antes de qualquer rota (ASGI puro).

    Com `CRAS_ACCESS_TOKEN` nao faz nada: os modos de rede (`-ExposeLan`, `-ExposeTailscale`)
    usam outros nomes de host e ja exigem sessao ou token em `LocalTokenAuthMiddleware`.
    Sem token, o servidor so atende pelos nomes locais; um pedido com `Host` ausente, repetido,
    malformado ou de outro nome recebe `400`, e um pedido que altera dados vindo de outra
    origem recebe `403`.
    """

    def __init__(
        self, app: ASGIApp, access_token: str = "", allowed_origins: Sequence[str] = ()
    ) -> None:
        self.app = app
        self._enabled = not access_token
        self._allowed_origins = tuple(allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._enabled or scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        if not is_local_host_header(scope):
            await self._reject(scope, receive, send, 400, ErrorCode.VALIDATION_ERROR,
                               INVALID_HOST_MESSAGE)
            return
        is_write = scope["type"] == "websocket" or scope.get("method", "GET") not in _SAFE_METHODS
        if is_write and not is_allowed_write_origin(scope, self._allowed_origins):
            await self._reject(scope, receive, send, 403, ErrorCode.UNAUTHORIZED,
                               CROSS_ORIGIN_MESSAGE)
            return
        await self.app(scope, receive, send)

    @staticmethod
    async def _reject(
        scope: Scope, receive: Receive, send: Send, status_code: int, code: ErrorCode,
        message: str,
    ) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        await _error_response(status_code, code, message)(scope, receive, send)
