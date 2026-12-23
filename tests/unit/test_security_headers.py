"""CSP fora de `/api/` e casca sem script embutido (S1; RF-11, CA-ATA-11, CA-ATA-14).

O valor esperado e copiado do contrato (`intent/ata-ia-assinatura/plan.md` §4.8 e
`spec-kit.yaml` `csp_contract.header`), nao importado do modulo: mudar a regra no codigo sem
mudar o contrato quebra este teste.
"""

from __future__ import annotations

import asyncio
import re
import secrets
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from cras_atas.config import Settings
from cras_atas.main import create_app
from cras_atas.security_headers import (
    CONTENT_SECURITY_POLICY,
    ContentSecurityPolicyMiddleware,
    is_api_path,
)

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
INDEX_HTML = (FRONTEND / "index.html").read_text(encoding="utf-8")

EXPECTED_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; "
    "media-src 'self' http: https:; font-src 'self'; connect-src 'self' http: https:; "
    "worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)

SHELL_PATHS = (
    "/",
    "/index.html",
    "/sw.js",
    "/manifest.webmanifest",
    "/css/tokens.css",
    "/css/app.css",
    "/css/print.css",
    "/js/app.js",
    "/js/api.js",
    "/js/recorder.js",
    "/js/views.js",
    "/js/export.js",
    "/js/player.js",
    "/icons/favicon.svg",
    "/icons/icon-192.png",
    "/icons/icon-512.png",
)


def _settings(tmp_path: Path, access_token: str = "") -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "synthetic-data",
        models_dir=str(tmp_path / "synthetic-models"),
        access_token=access_token,
    )


def test_policy_constant_matches_the_contract() -> None:
    assert CONTENT_SECURITY_POLICY == EXPECTED_CSP
    assert "unsafe-eval" not in CONTENT_SECURITY_POLICY
    assert "data:" not in CONTENT_SECURITY_POLICY
    assert "blob:" not in CONTENT_SECURITY_POLICY
    # `'unsafe-inline'` so em estilo, nunca em script.
    script_src = re.search(r"script-src ([^;]*)", CONTENT_SECURITY_POLICY)
    assert script_src is not None
    assert script_src.group(1) == "'self'"


def test_shell_responses_have_csp(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path), configure_logging=False)
    with TestClient(app) as client:
        for path in SHELL_PATHS:
            response = client.get(path)
            assert response.status_code == 200, path
            assert response.headers.get("content-security-policy") == EXPECTED_CSP, path
            assert response.headers.get_list("content-security-policy") == [EXPECTED_CSP], path

        head = client.head("/index.html")
        assert head.status_code == 200
        assert head.headers.get("content-security-policy") == EXPECTED_CSP

        # Erros fora de `/api/` tambem levam a CSP.
        for path in ("/nao-existe.html", "/.well-known/assetlinks.json"):
            response = client.get(path)
            assert response.status_code == 404, path
            assert response.headers.get("content-security-policy") == EXPECTED_CSP, path

        # `/api/` fica de fora e mantem o `no-store` de antes.
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert "content-security-policy" not in health.headers
        assert health.headers.get("cache-control") == "no-store"


def test_csp_also_covers_shell_when_pairing_is_on(tmp_path: Path) -> None:
    settings = _settings(tmp_path, access_token=secrets.token_hex(32))
    app = create_app(settings, configure_logging=False)
    with TestClient(app) as client:
        shell = client.get("/")
        assert shell.status_code == 200
        assert shell.headers.get("content-security-policy") == EXPECTED_CSP

        denied = client.get("/api/v1/meetings")
        assert denied.status_code == 401
        assert "content-security-policy" not in denied.headers


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/api/v1/health", True),
        ("/api/v1/meetings/x/audio", True),
        ("/api/", True),
        ("/", False),
        ("/index.html", False),
        ("/api", False),
        ("/apix/v1", False),
        ("/API/v1/health", False),
        ("//api/v1/health", False),
        ("/api/../index.html", False),
        ("/api/v1/../../sw.js", False),
        ("/api/..\\index.html", False),
    ],
)
def test_api_path_check_fails_closed(path: str, expected: bool) -> None:
    assert is_api_path(path) is expected


def _run_middleware(path: str, route_headers: list[tuple[bytes, bytes]]) -> list[Message]:
    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        await send({"type": "http.response.start", "status": 200, "headers": list(route_headers)})
        await send({"type": "http.response.body", "body": b"ok"})

    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    scope: Scope = {"type": "http", "method": "GET", "path": path, "headers": []}
    asyncio.run(ContentSecurityPolicyMiddleware(inner)(scope, receive, send))
    return sent


def _csp_values(messages: list[Message]) -> list[str]:
    start = messages[0]
    assert start["type"] == "http.response.start"
    return [
        v.decode("latin-1")
        for k, v in start["headers"]
        if k.lower() == b"content-security-policy"
    ]


def test_middleware_replaces_looser_route_policy_and_skips_api() -> None:
    looser = [(b"content-security-policy", b"default-src *"), (b"x-other", b"1")]

    shell = _run_middleware("/index.html", looser)
    assert _csp_values(shell) == [EXPECTED_CSP]
    assert (b"x-other", b"1") in shell[0]["headers"]
    assert shell[1] == {"type": "http.response.body", "body": b"ok"}

    escaped = _run_middleware("/api/../index.html", [])
    assert _csp_values(escaped) == [EXPECTED_CSP]

    api = _run_middleware("/api/v1/health", [])
    assert _csp_values(api) == []


def test_middleware_ignores_non_http_scopes() -> None:
    calls: list[str] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        calls.append(scope["type"])

    async def receive() -> Message:
        return {"type": "lifespan.startup"}

    async def send(message: Message) -> None:
        raise AssertionError("nada deve ser enviado")

    asyncio.run(ContentSecurityPolicyMiddleware(inner)({"type": "lifespan"}, receive, send))
    assert calls == ["lifespan"]


class _ShellAudit(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: list[dict[str, str | None]] = []
        self.inline_script_text: list[str] = []
        self.handlers: list[str] = []
        self.js_urls: list[str] = []
        self.external_resources: list[str] = []
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        for name, value in attrs:
            if name.startswith("on"):
                self.handlers.append(f"<{tag} {name}>")
            if value and value.strip().lower().startswith("javascript:"):
                self.js_urls.append(f"<{tag} {name}>")
        if tag == "script":
            self.scripts.append(values)
            self._in_script = True
        if tag in {"script", "img", "audio", "video", "source", "iframe", "embed", "object"}:
            src = values.get("src") or values.get("data") or ""
            if src and not src.startswith("/"):
                self.external_resources.append(f"<{tag} {src}>")
        if tag == "link":
            href = values.get("href") or ""
            if href and not href.startswith("/"):
                self.external_resources.append(f"<link {href}>")

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False

    def handle_data(self, data: str) -> None:
        if self._in_script and data.strip():
            self.inline_script_text.append(data.strip()[:60])


def test_index_has_no_inline_script_or_handler() -> None:
    audit = _ShellAudit()
    audit.feed(INDEX_HTML)
    audit.close()

    assert audit.scripts, "index.html precisa carregar o app por <script src>"
    for attrs in audit.scripts:
        assert (attrs.get("src") or "").startswith("/js/"), attrs
    assert audit.inline_script_text == []
    assert audit.handlers == []
    assert audit.js_urls == []
    # Recursos so da propria origem: `img-src`, `script-src` e `style-src` sao `'self'`.
    assert audit.external_resources == []


def test_frontend_code_needs_no_eval_or_inline_handlers() -> None:
    # `script-src 'self'` sem `'unsafe-eval'`: nenhuma avaliacao de texto como codigo.
    forbidden = (
        re.compile(r"\beval\s*\("),
        re.compile(r"\bnew\s+Function\s*\("),
        re.compile(r"\bset(?:Timeout|Interval)\s*\(\s*[\"'`]"),
        re.compile(r"setAttribute\(\s*[\"']on", re.IGNORECASE),
        re.compile(r"javascript:", re.IGNORECASE),
    )
    sources = [FRONTEND / "sw.js", *sorted((FRONTEND / "js").glob("*.js"))]
    assert len(sources) > 1
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for pattern in forbidden:
            assert not pattern.search(text), f"{source.name}: {pattern.pattern}"
