"""Content-Security-Policy em toda resposta fora de `/api/` (RF-11, SEC-08).

Contrato travado em `intent/ata-ia-assinatura/plan.md` §4.8. `'unsafe-inline'` vale so para
estilo (`index.html` tem um bloco `<style>`); nenhum script embutido e permitido. `data:` e
`blob:` ficam de fora: o app so usa `blob:` em link de baixar, que a CSP nao restringe.
`media-src` e `connect-src` aceitam `http:`/`https:` porque a PWA pode falar com um servidor
configurado em outra origem (ADR-0007).
"""

from __future__ import annotations

import posixpath

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CSP_DIRECTIVES: tuple[str, ...] = (
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self'",
    "media-src 'self' http: https:",
    "font-src 'self'",
    "connect-src 'self' http: https:",
    "worker-src 'self'",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
)
CONTENT_SECURITY_POLICY = "; ".join(CSP_DIRECTIVES)


def is_api_path(path: str) -> bool:
    """`True` so quando o caminho esta em `/api/` antes e depois de resolver `.`, `..` e `\\`.

    Falha fechado: um caminho como `/api/../index.html`, que a montagem estatica resolveria
    para a casca, nao escapa da CSP.
    """
    resolved = posixpath.normpath(path.replace("\\", "/"))
    return path.startswith("/api/") and (resolved == "/api" or resolved.startswith("/api/"))


class ContentSecurityPolicyMiddleware:
    """Anexa a CSP fixa a toda resposta HTTP cujo caminho nao comeca com `/api/`.

    O valor e sempre o do contrato: substitui qualquer CSP que uma rota tenha posto, para que
    nenhuma resposta da casca saia com regra mais frouxa.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or is_api_path(str(scope.get("path", ""))):
            await self.app(scope, receive, send)
            return

        async def send_with_csp(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
            await send(message)

        await self.app(scope, receive, send_with_csp)
