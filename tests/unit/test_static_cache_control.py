"""Cabeçalhos de cache do frontend e preservação dos cabeçalhos de `/api/` (#207)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cras_atas.config import Settings
from cras_atas.main import FRONTEND_DIR, create_app
from cras_atas.security_headers import CONTENT_SECURITY_POLICY

VERSIONED = ("/", "/index.html", "/css/app.css", "/css/glass.css", "/js/app.js", "/js/views.js",
             "/sw.js")
UNCHANGED = ("/manifest.webmanifest", "/icons/favicon.svg", "/icons/icon-192.png")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings, configure_logging=False)) as test_client:
        yield test_client


@pytest.mark.parametrize("path", VERSIONED + UNCHANGED)
def test_static_file_is_revalidated_on_every_reload(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY

    again = client.get(path, headers={"If-None-Match": response.headers["etag"]})
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["cache-control"] == "no-cache"
    assert again.headers["content-security-policy"] == CONTENT_SECURITY_POLICY


@pytest.mark.parametrize("path", UNCHANGED)
def test_other_files_are_served_byte_for_byte(client: TestClient, path: str) -> None:
    assert client.get(path).content == (FRONTEND_DIR / path.lstrip("/")).read_bytes()


def test_every_css_and_js_reference_carries_the_same_version(client: TestClient) -> None:
    sources = ["/", *(f"/{p.parent.name}/{p.name}" for p in FRONTEND_DIR.glob("*/*")
                      if p.suffix in {".css", ".js"})]
    reference = re.compile(
        r'(?:(?:href|src)="/(?:css|js)/|@import url\("|(?:from|import) "\.)[^"]*"'
    )
    found = [match for path in sources for match in reference.findall(client.get(path).text)]
    assert found
    versions = {re.search(r'\?v=([0-9a-f]{12})"$', match) for match in found}
    assert None not in versions, found
    assert len({match[1] for match in versions if match}) == 1


def test_content_types_are_kept(client: TestClient) -> None:
    assert client.get("/").headers["content-type"].startswith("text/html")
    assert client.get("/css/app.css").headers["content-type"].startswith("text/css")
    assert "javascript" in client.get("/js/app.js").headers["content-type"]
    assert client.head("/js/app.js").headers["cache-control"] == "no-cache"


def test_new_frontend_version_changes_urls_and_etag_of_unchanged_files(
    settings: Settings, tmp_path: Path
) -> None:
    root = tmp_path / "frontend"
    (root / "js").mkdir(parents=True)
    (root / "index.html").write_text('<script src="/js/a.js"></script>', encoding="utf-8")
    script = root / "js" / "a.js"
    script.write_text("1;", encoding="utf-8")

    def shell() -> tuple[str, str]:
        app = create_app(settings, frontend_dir=root, configure_logging=False)
        response = TestClient(app).get("/")
        assert "last-modified" not in response.headers
        return response.text, response.headers["etag"]

    before = shell()
    script.write_text("2;", encoding="utf-8")
    after = shell()
    assert before[0] != after[0]
    assert before[1] != after[1]


@pytest.mark.parametrize("path", ["/api/v1/health", "/api/v1/meetings", "/api/v1/nao-existe"])
def test_api_keeps_no_store_and_no_shell_policy(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.headers["cache-control"] == "no-store"
    assert "content-security-policy" not in response.headers
    assert "etag" not in response.headers
