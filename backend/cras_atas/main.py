"""Aplicacao FastAPI do Cras Atas: API `/api/v1`, PWA estatica e worker na mesma origem.

Uso: `uvicorn cras_atas.main:app` (ver `scripts/start-local.ps1`). `app` e criado sob demanda
(PEP 562) para que importar este modulo, por exemplo nos testes, nao leia `.env` nem crie
arquivos.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from hashlib import sha256
from mimetypes import guess_type
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import Headers, MutableHeaders
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.staticfiles import NotModifiedResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from cras_atas import __version__
from cras_atas.auth import (
    TOKEN_HEADER_NAME,
    LocalTokenAuthMiddleware,
    PairingRateLimiter,
    PairingTicketStore,
)
from cras_atas.config import Settings, get_settings
from cras_atas.db import Database
from cras_atas.logging_utils import (
    LOGGER_NAME,
    log_event,
    setup_logging,
    shutdown_logging,
)
from cras_atas.routes.ai import router as ai_router
from cras_atas.routes.auth import router as auth_router
from cras_atas.routes.health import router as health_router
from cras_atas.routes.meeting_audio import router as meeting_audio_router
from cras_atas.routes.meetings import ApiError
from cras_atas.routes.meetings import router as meetings_router
from cras_atas.schemas import ErrorCode, error_payload
from cras_atas.security_headers import ContentSecurityPolicyMiddleware
from cras_atas.services.ai.runtime import AiRuntime
from cras_atas.services.worker import MeetingWorker

if TYPE_CHECKING:
    from collections.abc import Mapping

    from cras_atas.services.ai.contracts import AIProvider, MinutesConnector, ProviderProfile
    from cras_atas.services.asr import ASRProtocol
    from cras_atas.services.diarization import DiarizerProtocol
    from cras_atas.services.minutes import MinutesGeneratorProtocol
    from cras_atas.services.worker import ASRFactory

REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend"
ASSETLINKS_ROUTE = "/.well-known/assetlinks.json"
ASSETLINKS_MAX_BYTES = 64 * 1024

# CORS opt-in (`CRAS_CORS_ORIGINS`, ADR-0007): lista exata, credenciais, sem curinga.
CORS_ALLOW_METHODS = ("GET", "POST", "PATCH", "DELETE", "OPTIONS")
CORS_ALLOW_HEADERS = ("Content-Type", "Accept", TOKEN_HEADER_NAME)
CORS_MAX_AGE_SEC = 600

VALIDATION_MESSAGE = "Requisicao invalida. Confira os campos enviados."
INTERNAL_ERROR_MESSAGE = "Erro interno. Tente novamente."
_STATUS_CODES: dict[int, ErrorCode] = {
    401: ErrorCode.UNAUTHORIZED,
    404: ErrorCode.NOT_FOUND,
}
_STATUS_MESSAGES: dict[int, str] = {
    404: "Recurso nao encontrado.",
    405: "Metodo nao permitido.",
}

logger = logging.getLogger(f"{LOGGER_NAME}.app")


class ApiNoStoreMiddleware:
    """Respostas de `/api/` nunca vao para o cache HTTP do navegador (transcricoes e atas)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not str(scope.get("path", "")).startswith("/api/"):
            await self.app(scope, receive, send)
            return

        async def send_with_header(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if "cache-control" not in headers:
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_with_header)


# Referências a CSS/JS que o servidor versiona: `href`/`src` no HTML, `@import` no CSS e
# `import` entre módulos.
_ASSET_REF = re.compile(
    rb'((?:(?:href|src)="/(?:css|js)/|@import url\("\./|(?:from|import) "\./)'
    rb'[\w.-]+\.(?:css|js))(?=")'
)


class RevalidatedStaticFiles(StaticFiles):
    """Frontend que nunca mistura arquivos de duas versões depois de uma atualização (#207).

    - ``Cache-Control: no-cache``: o navegador pode guardar, mas pergunta antes de usar.
    - HTML, CSS e JS saem com ``?v=<hash do frontend>`` nas referências a CSS/JS. O cabeçalho
      não alcança o que o navegador já guardou de uma versão sem ele; a URL nova alcança.

    O conteúdo reescrito tem ``ETag`` próprio e não leva ``Last-Modified``: a data do arquivo
    não muda quando só a versão de outro muda.
    """

    def __init__(self, *, directory: Path) -> None:
        super().__init__(directory=directory, html=True)
        digest = sha256()
        for path in sorted(directory.glob("*/*")):
            if path.suffix in {".css", ".js"}:
                digest.update(path.read_bytes())
        self.asset_query = b"?v=" + digest.hexdigest()[:12].encode()

    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        path = Path(full_path)
        if path.suffix not in {".html", ".css", ".js"}:
            response = super().file_response(full_path, stat_result, scope, status_code)
            response.headers["Cache-Control"] = "no-cache"
            return response
        body = _ASSET_REF.sub(rb"\g<1>" + self.asset_query, path.read_bytes())
        response = Response(
            body,
            status_code,
            headers={"Cache-Control": "no-cache", "ETag": f'"{sha256(body).hexdigest()[:32]}"'},
            media_type=guess_type(path)[0] or "text/plain",
        )
        if self.is_not_modified(response.headers, Headers(scope=scope)):
            return NotModifiedResponse(response.headers)
        return response

def _error_response(status_code: int, code: ErrorCode | str, message: str) -> JSONResponse:
    return JSONResponse(error_payload(code, message), status_code=status_code)


def _validation_message(exc: RequestValidationError) -> str:
    # Somente a localizacao dos campos; nunca ecoa o valor enviado (pode conter dados pessoais).
    fields = sorted(
        {".".join(str(p) for p in err.get("loc", ()) if p != "body") for err in exc.errors()}
        - {""}
    )
    if not fields:
        return VALIDATION_MESSAGE
    return f"{VALIDATION_MESSAGE} Campos: {', '.join(fields[:5])}."


def _register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return _error_response(400, ErrorCode.VALIDATION_ERROR, _validation_message(exc))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, ErrorCode.VALIDATION_ERROR)
        if exc.status_code >= 500:
            code = ErrorCode.INTERNAL_ERROR
        message = _STATUS_MESSAGES.get(exc.status_code, VALIDATION_MESSAGE)
        response = _error_response(exc.status_code, code, message)
        for key, value in (exc.headers or {}).items():
            response.headers[key] = value
        return response

    @app.exception_handler(Exception)
    async def _unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        log_event(logger, "unhandled_error", logging.ERROR, exc_info=True, status_code=500)
        return _error_response(500, ErrorCode.INTERNAL_ERROR, INTERNAL_ERROR_MESSAGE)


def _read_assetlinks(settings: Settings) -> Any | None:
    """Conteudo JSON de `CRAS_ASSETLINKS_PATH` (arquivo local fora do Git) ou `None`."""
    raw_path = settings.assetlinks_path.strip()
    if not raw_path:
        return None
    path = Path(raw_path).expanduser()
    try:
        if not path.is_file() or path.stat().st_size > ASSETLINKS_MAX_BYTES:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def create_app(
    settings: Settings | None = None,
    *,
    asr: ASRProtocol | None = None,
    diarizer: DiarizerProtocol | None = None,
    minutes_generator: MinutesGeneratorProtocol | None = None,
    configure_logging: bool = True,
    frontend_dir: Path | None = FRONTEND_DIR,
    asr_factory: ASRFactory | None = None,
    ai_connectors: Mapping[AIProvider, MinutesConnector] | None = None,
    ai_profiles: Mapping[AIProvider, ProviderProfile] | None = None,
) -> FastAPI:
    """Monta a aplicacao. `asr`/`diarizer`/`minutes_generator` permitem fakes nos testes.

    `asr_factory(provider, settings)` substitui `create_asr` no worker (multi-provider); `asr`
    injetado tem precedencia e atende qualquer provider. `ai_connectors`/`ai_profiles` trocam
    o CLI e o perfil da IA por fakes nos testes.
    """
    settings = settings or get_settings()
    db = Database(settings.db_path)
    ai_runtime = AiRuntime(settings, db, connectors=ai_connectors, profiles=ai_profiles)
    worker = MeetingWorker(
        settings,
        db,
        asr=asr,
        diarizer=diarizer,
        minutes_generator=minutes_generator,
        asr_factory=asr_factory,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if configure_logging:
            setup_logging(settings)
        settings.audio_root_dir.mkdir(parents=True, exist_ok=True)
        db.init_db()
        recovered = db.recover_interrupted_jobs()
        worker.start()
        log_event(
            logger,
            "app_started",
            version=__version__,
            count=recovered,
            auth_required=settings.auth_required,
            external_llm_active=settings.is_external_llm_active(),
        )
        if settings.cors_origins_list:
            log_event(logger, "cors_enabled", count=len(settings.cors_origins_list))
        try:
            yield
        finally:
            # Regra 7 de 4.6: encerra a chamada de IA antes de esperar o worker.
            ai_runtime.shutdown()
            worker.shutdown(wait=True)
            log_event(logger, "app_stopped", version=__version__)
            if configure_logging:
                shutdown_logging()

    app = FastAPI(
        title="Cras Atas",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.db = db
    app.state.worker = worker
    app.state.ai_runtime = ai_runtime
    app.state.pairing_store = PairingTicketStore()
    app.state.pairing_rate_limiter = PairingRateLimiter()

    _register_error_handlers(app)
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(meetings_router)
    app.include_router(meeting_audio_router)
    app.include_router(ai_router)

    @app.get(ASSETLINKS_ROUTE, include_in_schema=False)
    def assetlinks() -> Response:
        content = _read_assetlinks(settings)
        if content is None:
            return _error_response(404, ErrorCode.NOT_FOUND, _STATUS_MESSAGES[404])
        return JSONResponse(content)

    # Middlewares: o ultimo adicionado roda primeiro. CORS (opt-in) e o mais externo para
    # responder preflights e anexar cabecalhos inclusive no 401; depois auth antes de tudo.
    # A CSP envolve o auth para valer tambem nas respostas que ele encerra fora de `/api/`.
    app.add_middleware(ApiNoStoreMiddleware)
    app.add_middleware(LocalTokenAuthMiddleware, access_token=settings.access_token)
    app.add_middleware(ContentSecurityPolicyMiddleware)
    cors_origins = list(settings.cors_origins_list)
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=list(CORS_ALLOW_METHODS),
            allow_headers=list(CORS_ALLOW_HEADERS),
            expose_headers=["Content-Disposition"],
            max_age=CORS_MAX_AGE_SEC,
        )

    # PWA na mesma origem; montado por ultimo para nao sombrear `/api` nem `/.well-known`.
    if frontend_dir is not None and frontend_dir.is_dir():
        app.mount("/", RevalidatedStaticFiles(directory=frontend_dir), name="frontend")
    return app


_app: FastAPI | None = None


def __getattr__(name: str) -> Any:
    """`cras_atas.main:app` sob demanda (PEP 562), criado uma unica vez."""
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
