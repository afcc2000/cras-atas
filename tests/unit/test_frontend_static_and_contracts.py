from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
API_SOURCE = (FRONTEND / "js" / "api.js").read_text(encoding="utf-8")
EXPORT_SOURCE = (FRONTEND / "js" / "export.js").read_text(encoding="utf-8")


def _exported_names(source: str) -> set[str]:
    matches = re.findall(
        r"\bexport\s+(?:async\s+)?(?:function|class|const|let|var)\s+([A-Za-z_$][\w$]*)",
        source,
    )
    return set(matches)


def test_manifest_is_installable_and_uses_cras_icon_contract():
    manifest = json.loads((FRONTEND / "manifest.webmanifest").read_text(encoding="utf-8"))

    assert manifest["display"] == "standalone"
    assert manifest["orientation"] == "portrait"
    assert manifest["start_url"] == "/"
    assert manifest["theme_color"] == "#07080A"
    icon_contract = {(icon["src"], icon["sizes"], icon["purpose"]) for icon in manifest["icons"]}
    assert ("/icons/icon-192.png", "192x192", "any") in icon_contract
    assert ("/icons/icon-512.png", "512x512", "any") in icon_contract
    assert ("/icons/icon-maskable-512.png", "512x512", "maskable") in icon_contract


def test_service_worker_bypasses_cache_for_api_and_non_get_requests():
    service_worker = (FRONTEND / "sw.js").read_text(encoding="utf-8")

    api_guard = service_worker.index('url.pathname.startsWith("/api/")')
    early_return = service_worker.index("return;", api_guard)
    cache_response = service_worker.index("event.respondWith(", early_return)
    guard_start = service_worker.rfind("if (", 0, api_guard)
    guard = service_worker[guard_start:early_return]
    assert 'request.method !== "GET"' in guard
    assert api_guard < early_return < cache_response
    assert '"/api/v1/' not in service_worker
    assert "SHELL_PATHS.has(url.pathname)" in service_worker


def test_cras_tokens_and_print_stylesheet_are_present():
    tokens = (FRONTEND / "css" / "tokens.css").read_text(encoding="utf-8")
    print_css = (FRONTEND / "css" / "print.css").read_text(encoding="utf-8")

    expected_tokens = {
        "--bg-void": "#07080A",
        "--bg-ice": "#E4E8EB",
        "--bg-snow": "#F2F5F7",
        "--ink-dark": "#0F1113",
        "--ink-body": "#2A2F34",
        "--ink-muted-light": "#43494F",
        "--ink-on-dark": "#F2F5F7",
        "--ink-muted-dark": "#BFC6CC",
        "--border-light": "rgba(15, 17, 19, 0.16)",
        "--border-dark": "rgba(242, 245, 247, 0.18)",
        "--state-recording-light": "#9E2F1B",
        "--state-recording-dark": "#E86A54",
    }
    for token, value in expected_tokens.items():
        assert re.search(rf"{re.escape(token)}\s*:\s*{re.escape(value)}\s*;", tokens)
    for token in (
        "--glass-light",
        "--glass-dark",
        "--glass-sheet",
        "--glass-blur",
        "--glass-edge-light",
        "--glass-edge-dark",
        "--glass-shine",
        "--shadow-float",
        "--shadow-card",
        "--radius-field",
        "--radius-sheet",
        "--radius-pill",
        "--motion-fast",
        "--motion-base",
    ):
        assert token in tokens
    assert "@media print" in print_css
    assert "prefers-reduced-motion" in (FRONTEND / "css" / "app.css").read_text(
        encoding="utf-8"
    )


def test_api_module_exports_the_complete_rest_client_and_error_type():
    expected = {
        "API_BASE",
        "ApiError",
        "getHealth",
        "pairToken",
        "logout",
        "createMeeting",
        "listMeetings",
        "getMeeting",
        "getMeetingStatus",
        "reprocessMeeting",
        "updateSpeakers",
        "updateMinutes",
        "regenerateMinutes",
        "exportMeetingMarkdown",
        "deleteMeeting",
    }

    assert expected <= _exported_names(API_SOURCE)
    assert 'const API_PREFIX = "/api/v1"' in API_SOURCE
    assert "globalThis.CRAS_API_BASE" in API_SOURCE
    assert "class ApiError extends Error" in API_SOURCE
    assert 'code: "network_error"' in API_SOURCE
    assert 'credentials: "same-origin"' in API_SOURCE
    assert 'cache: "no-store"' in API_SOURCE
    assert "instanceof FormData" in API_SOURCE
    assert 'requestHeaders.set("Content-Type", "application/json")' in API_SOURCE
    assert "explicit retry after a failed upload" in API_SOURCE
    for route in (
        '"/health"',
        '"/auth/pair"',
        '"/auth/logout"',
        '"/meetings"',
        '"/status"',
        '"/reprocess"',
        '"/speakers"',
        '"/minutes"',
        '"/minutes/regenerate"',
        '"/export"',
    ):
        assert route in API_SOURCE
    assert 'method: "PATCH"' in API_SOURCE
    assert 'method: "DELETE"' in API_SOURCE
    assert "include_transcript" in API_SOURCE
    assert "expected_speakers" in API_SOURCE
    assert "asrProvider = null" in API_SOURCE
    assert "body.asr_provider = asrProvider" in API_SOURCE
    assert "String(asrProvider).trim()" in API_SOURCE


def test_api_base_is_configurable_and_mobile_pairing_helpers_are_exported():
    expected = {
        "getApiBase",
        "setApiBase",
        "resetApiBase",
        "normalizeApiBase",
        "isCrossOrigin",
        "checkHealthAt",
        "pairTicket",
        "requestPairTicket",
    }

    assert expected <= _exported_names(API_SOURCE)
    assert 'const API_BASE_STORAGE_KEY = "cras_api_base"' in API_SOURCE
    assert 'globalThis.CRAS_API_BASE' in API_SOURCE
    assert "localStorage?.getItem(API_BASE_STORAGE_KEY)" in API_SOURCE
    assert "url.protocol !== \"http:\"" in API_SOURCE
    assert 'code: "invalid_api_base"' in API_SOURCE
    assert 'credentials: isCrossOrigin(base) ? "include" : "same-origin"' in API_SOURCE
    assert '"/auth/pair-ticket"' in API_SOURCE
    assert 'body: { base_url: normalizedBaseUrl }' in API_SOURCE
    assert 'body: { ticket }' in API_SOURCE
    assert "apiBase: base" in API_SOURCE


def test_recorder_exposes_graceful_web_audio_level_and_silence_meter():
    recorder_source = (FRONTEND / "js" / "recorder.js").read_text(encoding="utf-8")

    assert "const LEVEL_INTERVAL_MS = 120" in recorder_source
    assert "const SILENCE_THRESHOLD_RMS = 0.015" in recorder_source
    assert "const SILENCE_ALERT_MS = 4000" in recorder_source
    assert "createMediaStreamSource(stream)" in recorder_source
    assert "createAnalyser()" in recorder_source
    assert "getByteTimeDomainData(this._levelBuffer)" in recorder_source
    assert 'this._emit("level"' in recorder_source
    assert "silentMs >= SILENCE_ALERT_MS" in recorder_source
    assert "context.close().catch(() => {})" in recorder_source


def test_recorder_form_data_includes_asr_provider_only_when_non_empty():
    recorder_source = (FRONTEND / "js" / "recorder.js").read_text(encoding="utf-8")

    assert "asrProvider = null" in recorder_source
    assert 'form.append("asr_provider", asrProvider)' in recorder_source
    assert "String(asrProvider).trim()" in recorder_source


def test_export_module_has_clipboard_share_download_and_print_helpers():
    expected = {
        "formatMinutesPlainText",
        "copyMinutesToClipboard",
        "shareMinutes",
        "triggerMarkdownDownload",
        "triggerPrintPdf",
    }

    assert expected <= _exported_names(EXPORT_SOURCE)
    assert "navigator.clipboard.writeText" in EXPORT_SOURCE
    assert "navigator.share" in EXPORT_SOURCE
    assert 'text/markdown;charset=utf-8' in EXPORT_SOURCE
    assert "window.print()" in EXPORT_SOURCE
    assert "document.createElement(" in EXPORT_SOURCE


def test_frontend_sources_never_use_unsafe_html_rendering():
    inspected_files = [
        path
        for path in FRONTEND.rglob("*")
        if path.is_file() and path.suffix.lower() in {".js", ".html"}
    ]
    assert inspected_files
    forbidden = re.compile(
        r"\binnerHTML\b|\bouterHTML\b|insertAdjacentHTML\s*\(|document\.write\s*\(|\beval\s*\("
    )
    for path in inspected_files:
        source = path.read_text(encoding="utf-8")
        assert not forbidden.search(source), path.relative_to(ROOT)
