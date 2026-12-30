"""AC-15: ciclo full-stack por HTTP real contra um servidor uvicorn local.

Fluxo exercitado exatamente como a PWA faz (mesmos endpoints de `frontend/js/api.js`):
upload de áudio sintético PT-BR -> polling de `/status` até `completed` -> `PATCH /speakers`
-> `PATCH /minutes` -> `GET /export` -> `DELETE` LGPD sem resíduo (linhas, pasta de áudio,
bytes do SQLite/WAL e log).

- Teste padrão: servidor real (FastAPI + worker + SQLite + decodificação real via
  `imageio-ffmpeg` + gerador de ata `local_extractive` real) com ASR/diarização roteirizados a
  partir dos tempos do áudio sintético, para rodar rápido e deterministicamente.
- Variante `-m ml_e2e`: mesmo fluxo com faster-whisper e sherpa-onnx reais (modelos locais).

O áudio vem do TTS local (SAPI pt-BR no Windows, espeak-ng no Linux); sem TTS, cai para um tom
determinístico com os mesmos tempos do roteiro. Nada é versionado: tudo fica em `tmp_path`.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import secrets
import socket
import threading
import time
import uuid
import wave
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
import uvicorn
from fastapi import FastAPI
from tests.fixtures.generate_synthetic_meeting import (
    FORMAT_CODEC_ARGS,
    MEETING_SCRIPT,
    SyntheticAudioUnavailableError,
    TurnTiming,
    generate_encoded_audio,
    generate_tone_wav,
    synthesize_meeting,
)

from cras_atas.config import (
    COHERE_DOWNLOAD_SIZE_MB,
    COHERE_MODEL_NAME,
    Settings,
    shared_models_root,
)
from cras_atas.main import create_app
from cras_atas.routes.meeting_audio import BLOCK_SIZE
from cras_atas.schemas import (
    ASRProvider,
    JobStatus,
    MeetingSourceType,
    MeetingStatus,
    RawASRSegment,
    RawDiarizationTurn,
)
from cras_atas.services.asr import ASRError, ASRModelUnavailableError
from cras_atas.services.minutes import LocalExtractiveMinutesGenerator
from cras_atas.services.worker import ASR_MODEL_UNAVAILABLE_MESSAGE

API = "/api/v1"
POLL_INTERVAL_SEC = 0.25
SCRIPTED_TIMEOUT_SEC = 90.0
REAL_ML_TIMEOUT_SEC = 900.0
TERMINAL = frozenset({"completed", "failed"})
MARKDOWN_SECTIONS = (
    "## Cabeçalho",
    "## Participantes",
    "## Resumo executivo",
    "## Tópicos e decisões",
    "## Ações e próximos passos",
)
TABLES = ("meetings", "speakers", "segments", "minutes", "processing_jobs")

# Lidas na importação: o fixture autouse `_isolated_env` remove `CRAS_*` do ambiente.
WHISPER_MODEL = os.environ.get("CRAS_TEST_WHISPER_MODEL", "tiny").strip() or "tiny"
MODELS_DIR = Path(os.environ.get("CRAS_MODELS_DIR", "").strip() or shared_models_root())


# --- Áudio sintético e ML roteirizado ----------------------------------------------------------


@dataclass(frozen=True)
class SyntheticUpload:
    path: Path
    duration_sec: float
    turns: tuple[TurnTiming, ...]
    tts: bool


def _tone_fallback(tmp_path: Path) -> SyntheticUpload:
    """Sem TTS: tom determinístico com um intervalo de 4 s por fala do roteiro."""
    turns: list[TurnTiming] = []
    cursor = 0.3
    for turn in MEETING_SCRIPT:
        turns.append(TurnTiming(turn.speaker, cursor, cursor + 4.0, turn.text))
        cursor += 4.8
    wav = generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=cursor,
                            sample_rate=16000, channels=1)
    return SyntheticUpload(wav, cursor, tuple(turns), tts=False)


def _synthetic_upload(tmp_path: Path, *, require_tts: bool = False) -> SyntheticUpload:
    try:
        meeting = synthesize_meeting(tmp_path / "sintetico" / "reuniao.wav")
        source = SyntheticUpload(meeting.path, meeting.duration_sec, meeting.turns, tts=True)
    except SyntheticAudioUnavailableError as exc:
        if require_tts:
            pytest.skip(f"TTS PT-BR indisponível neste host: {exc}")
        source = _tone_fallback(tmp_path)
    ext, codec_args = FORMAT_CODEC_ARGS["webm_opus"]
    encoded = generate_encoded_audio(source.path, tmp_path / "sintetico" / f"gravacao{ext}",
                                     codec_args)
    source.path.unlink()
    return SyntheticUpload(encoded, source.duration_sec, source.turns, source.tts)


class ScriptedASR:
    """ASR determinístico: devolve o texto do roteiro nos tempos reais de cada fala."""

    def __init__(self, turns: tuple[TurnTiming, ...]) -> None:
        self.turns = turns
        self.calls = 0

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.calls += 1
        assert samples.dtype == np.float32
        assert samples.size > sample_rate  # decodificação real do .webm/Opus
        return [
            RawASRSegment(start=turn.start, end=turn.end, text=turn.text, confidence=0.93)
            for turn in self.turns
        ]


class NoSpeechThenScriptedASR:
    """Primeiro áudio sem fala; no reprocessamento, devolve uma transcrição sintética."""

    def __init__(self, turns: tuple[TurnTiming, ...]) -> None:
        self.turns = turns
        self.calls = 0

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.calls += 1
        assert samples.dtype == np.float32
        assert samples.size > sample_rate
        if self.calls == 1:
            return []
        return [
            RawASRSegment(start=turn.start, end=turn.end, text=turn.text, confidence=0.93)
            for turn in self.turns
        ]


class ScriptedDiarizer:
    """Diarizador determinístico: um turno por fala, falantes do roteiro (1 e 2)."""

    def __init__(self, turns: tuple[TurnTiming, ...]) -> None:
        self.turns = turns
        self.expected: list[int | None] = []

    def diarize(
        self, samples: np.ndarray, sample_rate: int = 16000, expected_speakers: int | None = None
    ) -> list[RawDiarizationTurn]:
        self.expected.append(expected_speakers)
        return [
            RawDiarizationTurn(start=turn.start, end=turn.end, speaker=turn.speaker - 1)
            for turn in self.turns
        ]


# --- Servidor uvicorn real em thread --------------------------------------------------------


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@dataclass
class LiveServer:
    app: FastAPI
    base_url: str
    server: uvicorn.Server
    thread: threading.Thread


def _start_server(app: FastAPI) -> LiveServer:
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning",
                            access_log=False, lifespan="on")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="cras-e2e-uvicorn", daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError("uvicorn não iniciou")
        time.sleep(0.05)
    return LiveServer(app, f"http://127.0.0.1:{port}", server, thread)


def _stop_server(live: LiveServer) -> None:
    live.server.should_exit = True
    live.thread.join(timeout=30)
    assert not live.thread.is_alive(), "uvicorn não encerrou"


@pytest.fixture
def live_server_factory() -> Iterator[Any]:
    started: list[LiveServer] = []

    def _factory(app: FastAPI) -> LiveServer:
        live = _start_server(app)
        started.append(live)
        return live

    yield _factory
    for live in started:
        if live.thread.is_alive():
            _stop_server(live)


# --- Helpers HTTP -----------------------------------------------------------------------------


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code


def _upload(client: httpx.Client, audio: Path, **fields: str) -> httpx.Response:
    with audio.open("rb") as fh:
        files = {"audio": (audio.name, fh, "audio/webm")}
        return client.post(f"{API}/meetings", data=fields, files=files)


def _poll_until_terminal(client: httpx.Client, meeting_id: str, timeout_sec: float) -> list[str]:
    """Replica o polling da PWA: só `/status` até `completed`/`failed`."""
    seen: list[str] = []
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        response = client.get(f"{API}/meetings/{meeting_id}/status")
        assert response.status_code == 200, response.text
        assert "no-store" in response.headers.get("cache-control", "")
        payload = response.json()
        assert 0 <= payload["progress_pct"] <= 100
        assert payload["stage_label"]
        if not seen or seen[-1] != payload["status"]:
            seen.append(payload["status"])
        if payload["status"] in TERMINAL:
            return seen
        time.sleep(POLL_INTERVAL_SEC)
    pytest.fail(f"processamento não terminou em {timeout_sec}s (estados: {seen})")


def _residue_bytes(settings: Settings) -> bytes:
    blobs = []
    for suffix in ("", "-wal", "-journal"):
        path = Path(f"{settings.db_path}{suffix}")
        if path.exists():
            blobs.append(path.read_bytes())
    return b"".join(blobs)


# --- Fluxo AC-15 --------------------------------------------------------------------------------


def _run_fullstack_flow(
    live: LiveServer, settings: Settings, upload: SyntheticUpload, *, timeout_sec: float
) -> dict[str, Any]:
    marker = uuid.uuid4().hex[:10]
    title = f"Reunião sintética de equipe {marker}"
    edited_title = f"Ata revisada da equipe {marker}"
    edited_summary = f"Resumo revisado manualmente pela coordenação {marker}."
    role_names = [f"Coordenação {marker}", f"Equipe técnica {marker}"]
    report: dict[str, Any] = {"tts": upload.tts}

    with httpx.Client(base_url=live.base_url, timeout=60.0) as client:
        # A PWA é servida pelo mesmo servidor (App Shell + módulos).
        shell = client.get("/")
        assert shell.status_code == 200
        assert re.search(r'<script type="module" src="/js/app\.js\?v=\w{12}"></script>', shell.text)
        for asset in ("/js/app.js", "/js/views.js", "/js/recorder.js", "/js/api.js",
                      "/js/export.js", "/sw.js", "/manifest.webmanifest"):
            assert client.get(asset).status_code == 200, asset

        health = client.get(f"{API}/health")
        assert health.status_code == 200
        assert health.json()["auth_required"] is False
        assert health.json()["external_llm_active"] is False

        # RF-01: gravação sem consentimento é recusada no servidor.
        _error(_upload(client, upload.path, source_type="recording", title=title), 400,
               "consent_required")
        assert client.get(f"{API}/meetings").json()["total"] == 0

        created = _upload(client, upload.path, source_type="recording", title=title,
                          consent_confirmed="true", expected_speakers="2")
        assert created.status_code == 201, created.text
        meeting = created.json()
        meeting_id = meeting["id"]
        assert meeting["title"] == title
        assert meeting["source_type"] == "recording"
        assert meeting["consent_confirmed_at"]
        assert meeting["expected_speakers"] == 2
        assert "audio_path" not in created.text
        assert (settings.audio_root_dir / meeting_id).is_dir()

        # RF-04: polling de `/status` até `completed`.
        report["states"] = _poll_until_terminal(client, meeting_id, timeout_sec)
        assert report["states"][-1] == "completed", report["states"]

        detail = client.get(f"{API}/meetings/{meeting_id}").json()
        assert detail["meeting"]["status"] == "completed"
        assert detail["meeting"]["duration_sec"] == pytest.approx(upload.duration_sec, abs=1.0)
        speakers = detail["speakers"]
        segments = detail["segments"]
        assert len(speakers) >= 1
        assert segments, "transcrição vazia"
        assert detail["minutes"] is not None
        segment_ids = {segment["id"] for segment in segments}
        for item in detail["minutes"]["topics_and_decisions"]:
            assert set(item["evidence_segment_ids"]) <= segment_ids
        report["speakers"] = len(speakers)
        report["segments"] = len(segments)

        # RF-06 / CA-03: renomeação global (segmentos + participantes da ata exportada).
        renames = [
            {"speaker_key": speaker["speaker_key"],
             "display_name": role_names[index % len(role_names)]
             + ("" if index < 2 else f" {index}")}
            for index, speaker in enumerate(speakers)
        ]
        renamed = client.patch(f"{API}/meetings/{meeting_id}/speakers", json={"speakers": renames})
        assert renamed.status_code == 200, renamed.text
        new_names = {item["speaker_key"]: item["display_name"] for item in renames}
        renamed_names = {s["speaker_key"]: s["display_name"] for s in renamed.json()["speakers"]}
        assert renamed_names == new_names
        after_rename = client.get(f"{API}/meetings/{meeting_id}").json()
        for segment in after_rename["segments"]:
            assert segment["speaker_name"] == new_names[segment["speaker_key"]]
        _error(client.patch(f"{API}/meetings/{meeting_id}/speakers",
                            json={"speakers": [{"speaker_key": "SPEAKER_99",
                                                "display_name": "Inexistente"}]}),
               400, "unknown_speaker")

        # RF-08 / CA-04: edição manual da ata (título, resumo, tópico e ação com responsável).
        first_key = speakers[0]["speaker_key"]
        first_segment = segments[0]["id"]
        minutes_patch = {
            "title": edited_title,
            "summary": edited_summary,
            "topics_and_decisions": [
                {"text": f"Orçamento da oficina aprovado {marker}.",
                 "evidence_segment_ids": [first_segment]},
            ],
            "action_items": [
                {"action": f"Enviar o cronograma atualizado {marker}.",
                 "owner_speaker_key": first_key,
                 "owner_label": new_names[first_key],
                 "due_context": "até quarta-feira",
                 "evidence_segment_ids": [first_segment]},
            ],
        }
        edited = client.patch(f"{API}/meetings/{meeting_id}/minutes", json=minutes_patch)
        assert edited.status_code == 200, edited.text
        assert edited.json()["meeting"]["title"] == edited_title
        assert edited.json()["minutes"]["is_edited"] is True
        assert edited.json()["minutes"]["summary"] == edited_summary

        # A PWA pede confirmação e só então reenvia com `force=true`.
        _error(client.post(f"{API}/meetings/{meeting_id}/minutes/regenerate",
                           json={"force": False}), 409, "minutes_edited")

        # RF-09: exportação Markdown/JSON reflete edição e renomeação.
        exported = client.get(f"{API}/meetings/{meeting_id}/export",
                              params={"format": "markdown", "include_transcript": "true"})
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"].startswith("text/markdown")
        assert "attachment" in exported.headers["content-disposition"]
        markdown = exported.text
        for section in (*MARKDOWN_SECTIONS, "## Transcrição diarizada"):
            assert section in markdown
        assert markdown.startswith(f"# {edited_title}")
        # O export escapa pontuação Markdown (`.` vira `\.`); compara o trecho sem pontuação.
        assert edited_summary.rstrip(".") in markdown
        assert f"Orçamento da oficina aprovado {marker}" in markdown
        assert f"**Responsável:** {new_names[first_key]}" in markdown
        for name in new_names.values():
            assert f"- {name}" in markdown
        assert "Falante 1" not in markdown
        assert "audio_path" not in markdown

        as_json = client.get(f"{API}/meetings/{meeting_id}/export",
                             params={"format": "json", "include_transcript": "false"})
        assert as_json.status_code == 200
        assert as_json.json()["minutes"]["is_edited"] is True
        assert "segments" not in as_json.json()

        # RF-10: histórico com busca pelo título editado.
        found = client.get(f"{API}/meetings", params={"q": marker}).json()
        assert [item["id"] for item in found["items"]] == [meeting_id]

        # LGPD: exclusão definitiva, sem resíduo.
        deleted = client.delete(f"{API}/meetings/{meeting_id}")
        assert deleted.status_code == 204
        assert deleted.content == b""
        _error(client.get(f"{API}/meetings/{meeting_id}"), 404, "not_found")
        _error(client.get(f"{API}/meetings/{meeting_id}/status"), 404, "not_found")
        _error(client.get(f"{API}/meetings/{meeting_id}/export"), 404, "not_found")
        assert client.get(f"{API}/meetings").json()["total"] == 0
        assert client.get(f"{API}/meetings", params={"q": marker}).json()["total"] == 0

        db = live.app.state.db
        assert set(db.count_rows(meeting_id).values()) == {0}
        with db.connect() as conn:
            for table in TABLES:
                (count,) = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()  # noqa: S608 - nomes fixos de tabela
                assert count == 0, table

    _stop_server(live)

    # Nenhum vestígio em disco: pasta de áudio, bytes do SQLite/WAL e log técnico.
    assert not (settings.audio_root_dir / meeting_id).exists()
    assert not any(settings.audio_root_dir.iterdir())
    residue = _residue_bytes(settings)
    for needle in (marker, edited_summary, *role_names, MEETING_SCRIPT[0].text[:40]):
        assert needle.encode("utf-8") not in residue, f"resíduo no banco: {needle!r}"
    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    events = [json.loads(line) for line in log_text.splitlines() if line.strip()]
    assert [e["meeting_id"] for e in events if e["event"] == "meeting_deleted"] == [meeting_id]
    assert marker not in log_text
    for turn in MEETING_SCRIPT:
        assert turn.text[:30] not in log_text
    report["log_events"] = len(events)
    return report


def test_fullstack_http_cycle_upload_status_rename_edit_export_delete(
    settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    upload = _synthetic_upload(tmp_path)
    asr = ScriptedASR(upload.turns)
    diarizer = ScriptedDiarizer(upload.turns)
    app = create_app(
        settings,
        asr=asr,
        diarizer=diarizer,
        minutes_generator=LocalExtractiveMinutesGenerator(),
    )
    live = live_server_factory(app)

    report = _run_fullstack_flow(live, settings, upload, timeout_sec=SCRIPTED_TIMEOUT_SEC)

    assert asr.calls == 1
    assert diarizer.expected == [2]
    assert report["speakers"] == 2
    assert report["segments"] == len(MEETING_SCRIPT)
    print(f"\n[fullstack] tts={report['tts']} estados={report['states']} "
          f"falantes={report['speakers']} trechos={report['segments']} "
          f"eventos_log={report['log_events']}")


def test_fullstack_wave1_contracts_and_no_speech_recovery(
    settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    """Onda 1: #30 falha/reprocesso, #33 metadado, #28 extração e #32 export."""
    upload = _tone_fallback(tmp_path)
    turns = (
        TurnTiming(
            1,
            0.3,
            1.6,
            "Bom dia, vamos começar a reunião. Fica decidido que vamos aprovar o orçamento.",
        ),
        TurnTiming(
            2,
            2.0,
            4.0,
            "Eu fico responsável por enviar os materiais até quarta-feira.",
        ),
        TurnTiming(1, 4.2, 5.0, "materiais."),
    )
    asr = NoSpeechThenScriptedASR(turns)
    diarizer = ScriptedDiarizer(turns)
    live = live_server_factory(create_app(
        settings,
        asr=asr,
        diarizer=diarizer,
        minutes_generator=LocalExtractiveMinutesGenerator(),
    ))
    audio_hash = _sha256(upload.path.read_bytes())
    title = f"Reunião de recuperação sintética {uuid.uuid4().hex[:10]}"

    with httpx.Client(base_url=live.base_url, timeout=60.0) as client:
        views_js = client.get("/js/views.js").text
        assert 'meeting.error_code === "no_speech_detected"' in views_js
        assert 'return "Nenhuma fala detectada";' in views_js
        card_source = views_js.partition("export function renderProcessingCard")[2].partition(
            "export function updateProcessingCard"
        )[0]
        for marker in (
            'const noSpeech = failed && meeting.error_code === "no_speech_detected";',
            '"Não encontramos fala neste áudio."',
            'text: "Processar novamente"',
            'text: "Gravar ou importar outro áudio"',
            'href: "#/gravar"',
            'text: "Excluir definitivamente"',
            'className: "notice"',
            'role: "status"',
        ):
            assert marker in card_source, marker
        assert "innerHTML" not in card_source

        created = _upload(
            client,
            upload.path,
            source_type="upload",
            title=title,
            expected_speakers="2",
        )
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
        assert created.json()["expected_speakers"] == 2
        assert _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)[-1] == "failed"

        failed_status = client.get(f"{API}/meetings/{meeting_id}/status").json()
        failed_detail = client.get(f"{API}/meetings/{meeting_id}").json()
        assert failed_status["error_code"] == "no_speech_detected"
        assert failed_detail["meeting"]["status"] == "failed"
        assert failed_detail["meeting"]["error_code"] == "no_speech_detected"
        assert failed_detail["segments"] == []
        assert failed_detail["minutes"] is None
        assert _stored_audio_hashes(settings, meeting_id) == {audio_hash}
        assert diarizer.expected == []

        # Sem expected_speakers no body: A3 deve preservar o valor 2 no reprocesso.
        reprocessed = client.post(f"{API}/meetings/{meeting_id}/reprocess")
        assert reprocessed.status_code == 202, reprocessed.text
        assert _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)[-1] == "completed"
        detail = client.get(f"{API}/meetings/{meeting_id}").json()
        assert detail["meeting"]["expected_speakers"] == 2
        assert asr.calls == 2
        assert diarizer.expected == [2]
        assert _stored_audio_hashes(settings, meeting_id) == {audio_hash}

        minutes = detail["minutes"]
        decisions = minutes["topics_and_decisions"]
        actions = minutes["action_items"]
        assert len(decisions) == 1
        assert "Fica decidido que vamos aprovar o orçamento" in decisions[0]["text"]
        assert decisions[0]["evidence_segment_ids"]
        assert len(actions) == 1
        assert actions[0]["owner_speaker_key"] == detail["segments"][1]["speaker_key"]
        assert actions[0]["due_context"] == "até quarta-feira"
        assert actions[0]["evidence_segment_ids"]
        assert not any("Fica decidido" in item["action"] for item in actions)
        assert "eu fico" not in minutes["summary"].casefold()
        assert "vamos começar" not in minutes["summary"].casefold()

        markdown_response = client.get(
            f"{API}/meetings/{meeting_id}/export",
            params={"format": "markdown", "include_transcript": "true"},
        )
        assert markdown_response.status_code == 200, markdown_response.text
        markdown = markdown_response.text
        created_at = detail["meeting"]["created_at"]
        assert re.search(r"\*\*Data e hora:\*\* \d{2}/\d{2}/\d{4} às \d{2}:\d{2}", markdown)
        assert created_at not in markdown
        assert "materiais." in markdown
        assert r"materiais\." not in markdown

        deleted = client.delete(f"{API}/meetings/{meeting_id}")
        assert deleted.status_code == 204
        assert _stored_audio_hashes(settings, meeting_id) == set()


def _assert_pwa_ships_wave2_meeting_layout(client: httpx.Client) -> None:
    """Onda 2 (H3): ata no topo, barra de ações, editor fixo e transcrição na impressão."""
    shell = client.get("/").text
    assert 'id="entrega"' not in shell
    assert "#entrega" not in shell
    assert not re.search(r"(?<![-\w])order\s*:", shell)
    assert shell.index('id="view-reuniao"') < shell.index("</main>")
    views_js = client.get("/js/views.js").text
    main = views_js.partition("export function renderMeetingMain(")[2]
    for marker in ('id: "entrega"', '"delivery-surface"', '"support-section"',
                   '"apoio-participantes"', '"apoio-transcricao"', '"opcoes-avancadas-reuniao"'):
        assert marker in main, marker
    assert main.index('id: "entrega"') < main.index('"support-section"')
    for marker in ('className: "meeting-ready-badge"', 'className: "meeting-meta-compact"',
                   'className: "delivery-actions-bar"', '"Compartilhar"', '"Copiar texto"',
                   'text: "Editar ata"', '"Baixar arquivo de texto"', '"Imprimir / PDF"',
                   'id: "editor-sticky-bar"', 'id: "btn-save-minutes"',
                   '{ className: "print-only" }'):
        assert marker in views_js, marker
    for removed in ("Baixar .md", "Imprimir ou salvar PDF", "function exportPanel"):
        assert removed not in views_js, removed
    app_js = client.get("/js/app.js").text
    for marker in ('window.addEventListener("beforeprint", prepareTranscriptForPrint);',
                   "function prepareTranscriptForPrint()", '$("apoio-transcricao")',
                   '$("apoio-participantes")', '"Arquivo de texto baixado."'):
        assert marker in app_js, marker
    assert '$("entrega")' not in app_js
    assert "Arquivo .md gerado." not in app_js
    print_css = client.get("/css/print.css").text
    assert "#apoio-transcricao:not(.print-exclude)" in print_css
    assert "::details-content" not in print_css


def test_fullstack_wave2_meeting_layout_contract_and_api_fields(
    settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    """#38/#45/#47: a PWA servida pelo uvicorn real monta a ata com os campos que a API entrega."""
    upload = _tone_fallback(tmp_path)
    asr = ScriptedASR(upload.turns)
    diarizer = ScriptedDiarizer(upload.turns)
    live = live_server_factory(create_app(
        settings,
        asr=asr,
        diarizer=diarizer,
        minutes_generator=LocalExtractiveMinutesGenerator(),
    ))
    title = f"Reunião da onda 2 {uuid.uuid4().hex[:10]}"

    with httpx.Client(base_url=live.base_url, timeout=60.0) as client:
        _assert_pwa_ships_wave2_meeting_layout(client)

        created = _upload(client, upload.path, source_type="upload", title=title,
                          expected_speakers="2")
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
        assert _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)[-1] == "completed"

        # Campos lidos por meetingHeader, renderMeetingMain e pelos acordeões de apoio.
        detail = client.get(f"{API}/meetings/{meeting_id}").json()
        meeting = detail["meeting"]
        assert meeting["status"] == "completed"
        assert meeting["title"] == title
        assert meeting["source_type"] == "upload"
        assert meeting["consent_confirmed_at"] is None
        assert meeting["created_at"] and meeting["duration_sec"] > 0
        assert detail["minutes"] is not None and detail["minutes"]["is_edited"] is False
        assert len(detail["speakers"]) == 2
        assert len(detail["segments"]) == len(upload.turns)

        # "Baixar arquivo de texto" sem e com "Incluir a transcrição completa".
        export = f"{API}/meetings/{meeting_id}/export"
        without = client.get(export, params={"format": "markdown", "include_transcript": "false"})
        with_transcript = client.get(
            export, params={"format": "markdown", "include_transcript": "true"}
        )
        assert without.status_code == 200, without.text
        assert with_transcript.status_code == 200, with_transcript.text
        for section in MARKDOWN_SECTIONS:
            assert section in without.text
            assert section in with_transcript.text
        assert "## Transcrição diarizada" not in without.text
        assert "## Transcrição diarizada" in with_transcript.text

        deleted = client.delete(f"{API}/meetings/{meeting_id}")
        assert deleted.status_code == 204


def test_fullstack_pairing_contract_used_by_pwa(
    tmp_path: Path, live_server_factory: Any
) -> None:
    """Com `CRAS_ACCESS_TOKEN`, a API responde 401 e a PWA pareia via cookie HttpOnly."""
    token = secrets.token_urlsafe(32)
    protected = Settings(_env_file=None, data_dir=tmp_path / "data-auth",
                         models_dir=str(tmp_path / "models"), access_token=token)
    upload = _tone_fallback(tmp_path)
    live = live_server_factory(create_app(protected, asr=ScriptedASR(upload.turns),
                                          diarizer=ScriptedDiarizer(upload.turns)))
    with httpx.Client(base_url=live.base_url, timeout=30.0) as client:
        assert client.get("/").status_code == 200  # App Shell público para exibir o pareamento
        health = client.get(f"{API}/health")
        assert health.status_code == 200
        assert health.json()["auth_required"] is True
        _error(client.get(f"{API}/meetings"), 401, "unauthorized")
        _error(client.post(f"{API}/auth/pair", json={"token": "codigo-errado"}), 401,
               "unauthorized")

        paired = client.post(f"{API}/auth/pair", json={"token": token})
        assert paired.status_code == 200
        cookie_header = paired.headers.get("set-cookie", "").lower()
        assert "httponly" in cookie_header
        assert token not in paired.text
        assert client.get(f"{API}/meetings").status_code == 200

        assert client.post(f"{API}/auth/logout").status_code == 204
        client.cookies.clear()
        _error(client.get(f"{API}/meetings"), 401, "unauthorized")
    _stop_server(live)
    log_text = (protected.logs_dir / "app.log").read_text(encoding="utf-8")
    assert token not in log_text


# --- Acesso pelo celular: QR de pareamento, CORS e UI mobile (M4) ---------------------------

PAIR_TICKET_PATTERN = r"^v1\.\d{1,12}\.[0-9a-f]{16}\.[0-9a-f]{32}$"


def test_fullstack_pair_ticket_qr_flow_used_by_pwa(
    tmp_path: Path, live_server_factory: Any
) -> None:
    """RF-M03: o PC emite ticket + QR; o celular troca o ticket (uso único) por cookie."""
    token = secrets.token_urlsafe(32)
    protected = Settings(_env_file=None, data_dir=tmp_path / "data-ticket",
                         models_dir=str(tmp_path / "models"), access_token=token)
    upload = _tone_fallback(tmp_path)
    live = live_server_factory(create_app(protected, asr=ScriptedASR(upload.turns),
                                          diarizer=ScriptedDiarizer(upload.turns)))
    tickets: list[str] = []
    with httpx.Client(base_url=live.base_url, timeout=30.0) as pc:
        for body in ({}, {"base_url": "https://pc-da-equipe.example"}):
            issued = pc.post(f"{API}/auth/pair-ticket", json=body)
            assert issued.status_code == 200, issued.text
            assert "no-store" in issued.headers.get("cache-control", "")
            payload = issued.json()
            assert re.fullmatch(PAIR_TICKET_PATTERN, payload["ticket"])
            assert payload["expires_in_sec"] == 300
            assert payload["qr_size"] > 21
            assert payload["qr_svg_path"].startswith("M")
            assert token not in issued.text
            tickets.append(payload["ticket"])
        _error(pc.post(f"{API}/auth/pair-ticket",
                       json={"base_url": "https://pc.example/caminho"}), 400, "validation_error")
        # Atrás de proxy (Tailscale Serve envia X-Forwarded-*) e sem sessão: não é o próprio PC.
        _error(pc.post(f"{API}/auth/pair-ticket", json={},
                       headers={"X-Forwarded-For": "203.0.113.7"}), 401, "unauthorized")

    with httpx.Client(base_url=live.base_url, timeout=30.0) as phone:
        _error(phone.get(f"{API}/meetings"), 401, "unauthorized")
        paired = phone.post(f"{API}/auth/pair", json={"ticket": tickets[0]})
        assert paired.status_code == 200
        assert "httponly" in paired.headers.get("set-cookie", "").lower()
        assert "no-store" in paired.headers.get("cache-control", "")
        assert phone.get(f"{API}/meetings").status_code == 200

    with httpx.Client(base_url=live.base_url, timeout=30.0) as replay:
        _error(replay.post(f"{API}/auth/pair", json={"ticket": tickets[0]}), 401, "unauthorized")
        assert replay.post(f"{API}/auth/pair", json={"ticket": tickets[1]}).status_code == 200
    _stop_server(live)
    log_text = (protected.logs_dir / "app.log").read_text(encoding="utf-8")
    assert token not in log_text
    for ticket in tickets:
        assert ticket not in log_text


def test_fullstack_cors_opt_in_for_pwa_on_other_origin(
    tmp_path: Path, live_server_factory: Any
) -> None:
    """RF-M02: com `CRAS_CORS_ORIGINS`, só a origem listada recebe CORS com credenciais."""
    settings = Settings(_env_file=None, data_dir=tmp_path / "data-cors",
                        models_dir=str(tmp_path / "models"), cors_origins="https://pwa.example")
    upload = _tone_fallback(tmp_path)
    live = live_server_factory(create_app(settings, asr=ScriptedASR(upload.turns),
                                          diarizer=ScriptedDiarizer(upload.turns)))
    preflight_headers = {"Access-Control-Request-Method": "GET"}
    with httpx.Client(base_url=live.base_url, timeout=30.0) as client:
        allowed = client.options(f"{API}/health",
                                 headers={"Origin": "https://pwa.example", **preflight_headers})
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == "https://pwa.example"
        assert allowed.headers.get("access-control-allow-credentials") == "true"

        health = client.get(f"{API}/health", headers={"Origin": "https://pwa.example"})
        assert health.status_code == 200
        assert health.headers.get("access-control-allow-origin") == "https://pwa.example"

        denied = client.options(f"{API}/health",
                                headers={"Origin": "https://evil.example", **preflight_headers})
        assert "access-control-allow-origin" not in denied.headers
        other = client.get(f"{API}/health", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in other.headers
    _stop_server(live)


def test_fullstack_pwa_ships_mobile_ui(tmp_path: Path, live_server_factory: Any) -> None:
    """RF-M04..M07: a PWA servida traz entrega-primeiro, QR, offline e seletor de arquivo."""
    settings = Settings(_env_file=None, data_dir=tmp_path / "data-ui",
                        models_dir=str(tmp_path / "models"))
    upload = _tone_fallback(tmp_path)
    live = live_server_factory(create_app(settings, asr=ScriptedASR(upload.turns),
                                          diarizer=ScriptedDiarizer(upload.turns)))
    with httpx.Client(base_url=live.base_url, timeout=30.0) as client:
        shell = client.get("/").text
        for marker in ('id="offline-banner"', 'id="btn-retry-connection"',
                       'id="btn-open-connection"', 'id="connection-dialog"',
                       'id="connection-url"', 'id="audio-meter"', 'id="audio-silence-alert"',
                       'id="btn-choose-file"', 'id="import-file-name"', 'id="btn-show-qr"',
                       'id="qr-panel"', 'id="qr-svg-host"', 'id="qr-countdown"',
                       'id="btn-save-recording"',
                       '<button type="button" id="health-status"',
                       "Escolher arquivo de áudio", "Tentar de novo"):
            assert marker in shell, marker

        views_js = client.get("/js/views.js").text
        for marker in ("Ata pronta", "Compartilhar", "Copiar texto", "Editar ata",
                       "Baixar arquivo de texto", "Imprimir / PDF",
                       "Baixar (~", "MB) e reprocessar", "delivery-actions-bar",
                       "editor-sticky-bar", "support-card", "btn-tertiary-danger",
                       '"support-section"',
                       "createElementNS", "export function renderMeetingMain"):
            assert marker in views_js, marker
        assert views_js.index('id: "entrega"') < views_js.index('"support-section"')
        assert "Baixar .md" not in views_js

        app_js = client.get("/js/app.js").text
        for marker in ('startsWith("#pair=")', "history.replaceState", "retryConnection",
                       "api.requestPairTicket", "api.checkHealthAt", "api.setApiBase",
                       "navigator.share", 'addEventListener("level"',
                       "Conecte ao PC local para gravar ou enviar"):
            assert marker in app_js, marker
        assert "location.reload" not in app_js
    _stop_server(live)


def _js_function(source: str, name: str) -> str:
    """Corpo de `function name(...)` (ou `async function`) em JS, casando as chaves."""
    match = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\(", source)
    assert match, f"função {name} ausente"
    start = source.index("{", source.index(")", match.end()))
    depth = 0
    for index in range(start, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[match.start():index + 1]
    raise AssertionError(f"função {name} sem fechamento")


def test_fullstack_pwa_offline_event_and_pairing_review_fixes(
    tmp_path: Path, live_server_factory: Any,
) -> None:
    """RF-M04/RF-M03: `offline` do navegador confirma com /health antes de bloquear; ticket
    recusado ainda confere a sessão; só um /health no formato do cras.atas vira endereço do PC."""
    settings = Settings(_env_file=None, data_dir=tmp_path / "data-net",
                        models_dir=str(tmp_path / "models"))
    upload = _tone_fallback(tmp_path)
    live = live_server_factory(create_app(settings, asr=ScriptedASR(upload.turns),
                                          diarizer=ScriptedDiarizer(upload.turns)))
    with httpx.Client(base_url=live.base_url, timeout=30.0) as client:
        health = client.get(f"{API}/health").json()
        app_js = client.get("/js/app.js").text
    _stop_server(live)

    # Sem internet, o PC em 127.0.0.1 segue respondendo: o evento `offline` não pode bloquear
    # gravar/enviar sozinho; ele refaz /health, que só marca offline em falha de rede.
    offline_lines = [line for line in app_js.splitlines() if 'addEventListener("offline"' in line]
    assert len(offline_lines) == 1, offline_lines
    assert "refreshHealth()" in offline_lines[0], offline_lines[0]
    assert 'setBackendStatus("offline")' not in offline_lines[0], offline_lines[0]
    refresh = _js_function(app_js, "refreshHealth")
    network_check = refresh.index("if (isNetworkError(error))")
    assert network_check < refresh.index('setBackendStatus("offline")')
    assert refresh.index('setBackendStatus("online")') < network_check
    retry = _js_function(app_js, "retryConnection")
    assert "await refreshHealth()" in retry and "isOffline()" in retry

    # Ticket recusado num aparelho já pareado: confere a sessão sem abrir o pedido de pareamento
    # e só mantém o aviso do ticket se a sessão também não valer.
    init = _js_function(app_js, "init")
    assert "await pairWithTicket(pairTicket)" in init
    assert "redeemPairTicket" not in init
    pair_with_ticket = _js_function(app_js, "pairWithTicket")
    assert "await ensurePaired({ quiet: true })" in pair_with_ticket
    assert 'dom.alert.dataset.source === "pair-ticket"' in pair_with_ticket
    assert "clearAlert()" in pair_with_ticket
    assert "await pairWithTicket(ticket)" in _js_function(app_js, "handlePairHashChange")
    ensure = _js_function(app_js, "ensurePaired")
    quiet_branch = ensure[ensure.index("if (quiet) {"):ensure.index("} else {")]
    assert "api.listMeetings" in quiet_branch and "callApi" not in quiet_branch
    assert "requestPairing" not in ensure
    assert app_js.count('"pair-ticket"') >= 4

    # Outro serviço com 200 em JSON não vira "PC": o payload precisa do formato de /health.
    contract = _js_function(app_js, "isCrasHealthPayload")
    for marker in ('payload.status === "ok"', 'payload.status === "degraded"',
                   'typeof payload.auth_required === "boolean"',
                   'typeof payload.version === "string"'):
        assert marker in contract, marker
    assert health["status"] in {"ok", "degraded"}
    assert isinstance(health["auth_required"], bool)
    assert isinstance(health["version"], str)
    save = _js_function(app_js, "saveConnection")
    assert save.index("isCrasHealthPayload(payload)") < save.index("api.setApiBase(base)")


# --- Motor Cohere: seleção, falha isolada e fallback 1-clique (C6) --------------------------


class ProviderScriptedASR(ScriptedASR):
    """Motor roteirizado de um provider; `prepare()` simula o download dos pesos do Cohere."""

    def __init__(self, factory: ScriptedASRFactory, provider: ASRProvider) -> None:
        super().__init__(factory.turns)
        self.factory = factory
        self.provider = provider

    def prepare(self) -> None:
        self.factory.prepared.append(self.provider)
        error = self.factory.prepare_errors.get(self.provider)
        if error is not None:
            raise error

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.factory.transcribed.append(self.provider)
        return super().transcribe(samples, sample_rate)

    def close(self) -> None:
        self.factory.closed.append(self.provider)


class ScriptedASRFactory:
    """`asr_factory` injetada em `create_app`: registra criação, preparo, uso e `close()`."""

    def __init__(
        self,
        turns: tuple[TurnTiming, ...],
        *,
        prepare_errors: dict[ASRProvider, Exception] | None = None,
    ) -> None:
        self.turns = turns
        self.prepare_errors = dict(prepare_errors or {})
        self.created: list[ASRProvider] = []
        self.prepared: list[ASRProvider] = []
        self.transcribed: list[ASRProvider] = []
        self.closed: list[ASRProvider] = []

    def __call__(self, provider: ASRProvider, settings: Settings) -> ProviderScriptedASR:
        engine_provider = ASRProvider(provider)
        self.created.append(engine_provider)
        return ProviderScriptedASR(self, engine_provider)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stored_audio_hashes(settings: Settings, meeting_id: str) -> set[str]:
    folder = settings.audio_root_dir / meeting_id
    return {_sha256(path.read_bytes()) for path in folder.rglob("*") if path.is_file()}


def _assert_pwa_ships_engine_ui(client: httpx.Client) -> None:
    """A PWA servida traz seletores recolhidos, fallback 1-clique, reprocesso seguro e o SW."""
    shell = client.get("/").text
    for marker in ('id="import-asr-provider"', 'id="import-asr-hint"',
                   'id="consent-asr-provider"', 'id="consent-asr-hint"',
                   'value="faster_whisper" selected', 'value="cohere_transcribe"',
                   'id="import-advanced-options"', 'id="consent-advanced-options"'):
        assert marker in shell, marker
    for details_id in ("import-advanced-options", "consent-advanced-options"):
        tag = re.search(rf'<details id="{details_id}"[^>]*>', shell)
        assert tag is not None, details_id
        assert " open" not in tag.group(0), tag.group(0)
    assert re.search(r'const CACHE_NAME = "cras-atas-shell-v\d+"', client.get("/sw.js").text)
    views_js = client.get("/js/views.js").text
    for marker in ('"preparing_model"', "Processar no modo padrão (já pronto no PC)",
                   "Tentar novamente no modo alternativo",
                   "export function safeDefaultReprocessProvider",
                   "export function asrProviderHint", "Reprocessar reunião",
                   "reprocess-download-warning"):
        assert marker in views_js, marker
    app_js = client.get("/js/app.js").text
    for marker in ("asrProvider: readAsrProvider(dom.importAsr)",
                   "asrProvider: readAsrProvider(dom.consentAsr)",
                   "replaceMinutesPrompt("):
        assert marker in app_js, marker


def _assert_health_lists_engines(client: httpx.Client, settings: Settings) -> None:
    response = client.get(f"{API}/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["asr_provider"] == "faster_whisper"
    providers = payload["asr_providers"]
    assert [item["id"] for item in providers] == ["faster_whisper", "cohere_transcribe"]
    assert providers[0]["ready"] is True
    assert providers[0]["is_default"] is True
    assert providers[1]["ready"] is False  # pesos ainda não baixados neste `tmp_path`
    assert providers[1]["model"] == COHERE_MODEL_NAME
    assert providers[1]["download_size_mb"] == COHERE_DOWNLOAD_SIZE_MB
    for path in (settings.data_dir, settings.resolve_models_dir()):
        assert str(path) not in response.text
        assert json.dumps(str(path))[1:-1] not in response.text


def _rename_export_and_delete(
    client: httpx.Client, live: LiveServer, meeting_id: str, marker: str
) -> list[str]:
    """Pós-conclusão: renomeação global, export Markdown e exclusão LGPD sem linhas."""
    detail = client.get(f"{API}/meetings/{meeting_id}").json()
    assert detail["segments"], "transcrição vazia"
    assert detail["minutes"] is not None
    names = {speaker["speaker_key"]: f"Participante {index + 1} {marker}"
             for index, speaker in enumerate(detail["speakers"])}
    renamed = client.patch(f"{API}/meetings/{meeting_id}/speakers", json={
        "speakers": [{"speaker_key": key, "display_name": name} for key, name in names.items()],
    })
    assert renamed.status_code == 200, renamed.text
    for segment in client.get(f"{API}/meetings/{meeting_id}").json()["segments"]:
        assert segment["speaker_name"] == names[segment["speaker_key"]]

    exported = client.get(f"{API}/meetings/{meeting_id}/export",
                          params={"format": "markdown", "include_transcript": "true"})
    assert exported.status_code == 200, exported.text
    for section in (*MARKDOWN_SECTIONS, "## Transcrição diarizada"):
        assert section in exported.text
    for name in names.values():
        assert f"- {name}" in exported.text
    assert "Falante 1" not in exported.text

    deleted = client.delete(f"{API}/meetings/{meeting_id}")
    assert deleted.status_code == 204
    _error(client.get(f"{API}/meetings/{meeting_id}"), 404, "not_found")
    _error(client.get(f"{API}/meetings/{meeting_id}/status"), 404, "not_found")
    assert client.get(f"{API}/meetings").json()["total"] == 0
    assert set(live.app.state.db.count_rows(meeting_id).values()) == {0}
    return list(names.values())


def _assert_no_residue(settings: Settings, meeting_id: str, needles: list[str]) -> list[dict]:
    """Após parar o servidor: sem pasta de áudio, sem bytes no SQLite/WAL e log sem PII."""
    assert not (settings.audio_root_dir / meeting_id).exists()
    assert not any(settings.audio_root_dir.iterdir())
    residue = _residue_bytes(settings)
    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    for needle in (*needles, MEETING_SCRIPT[0].text[:40]):
        assert needle.encode("utf-8") not in residue, f"resíduo no banco: {needle!r}"
        assert needle not in log_text, f"PII no log: {needle!r}"
    events = [json.loads(line) for line in log_text.splitlines() if line.strip()]
    assert [e["meeting_id"] for e in events if e["event"] == "meeting_deleted"] == [meeting_id]
    return events


def test_fullstack_cohere_selection_failure_fallback_and_lgpd_delete(
    settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    """Cohere sem pesos falha isolado (áudio intacto) e o fallback para faster-whisper conclui."""
    upload = _synthetic_upload(tmp_path)
    audio_hash = _sha256(upload.path.read_bytes())
    factory = ScriptedASRFactory(upload.turns, prepare_errors={
        ASRProvider.COHERE_TRANSCRIBE: ASRModelUnavailableError("pesos indisponíveis (simulado)"),
    })
    diarizer = ScriptedDiarizer(upload.turns)
    live = live_server_factory(create_app(
        settings,
        diarizer=diarizer,
        asr_factory=factory,
        minutes_generator=LocalExtractiveMinutesGenerator(),
    ))
    marker = uuid.uuid4().hex[:10]
    title = f"Reunião Cohere com fallback {marker}"

    with httpx.Client(base_url=live.base_url, timeout=60.0) as client:
        _assert_pwa_ships_engine_ui(client)
        _assert_health_lists_engines(client, settings)

        _error(_upload(client, upload.path, source_type="upload", title=title,
                       asr_provider="motor_inexistente"), 400, "validation_error")
        assert client.get(f"{API}/meetings").json()["total"] == 0

        created = _upload(client, upload.path, source_type="upload", title=title,
                          expected_speakers="2", asr_provider="cohere_transcribe")
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]
        assert created.json()["asr_provider"] == "cohere_transcribe"

        # Falha isolada do Cohere: erro claro, nenhum resultado parcial, áudio 100% preservado.
        failed_states = _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)
        assert failed_states[-1] == "failed", failed_states
        status = client.get(f"{API}/meetings/{meeting_id}/status").json()
        assert status["error_code"] == "asr_model_unavailable"
        assert status["error_message"] == ASR_MODEL_UNAVAILABLE_MESSAGE
        failed = client.get(f"{API}/meetings/{meeting_id}").json()
        assert failed["meeting"]["status"] == "failed"
        assert failed["meeting"]["error_code"] == "asr_model_unavailable"
        assert failed["meeting"]["asr_provider"] == "cohere_transcribe"
        assert failed["segments"] == []
        assert failed["minutes"] is None
        assert _stored_audio_hashes(settings, meeting_id) == {audio_hash}
        assert factory.prepared == [ASRProvider.COHERE_TRANSCRIBE]
        assert factory.transcribed == []

        # Fallback 1-clique da PWA (mesmo corpo de `handleReprocess`): mesmo áudio, motor
        # padrão, sem novo upload; `expected_speakers` reenviado como a PWA faz.
        reprocess = client.post(f"{API}/meetings/{meeting_id}/reprocess",
                                json={"asr_provider": "faster_whisper", "expected_speakers": 2})
        assert reprocess.status_code == 202, reprocess.text
        assert reprocess.json()["status"] == "received"
        recovered_states = _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)
        assert recovered_states[-1] == "completed", recovered_states
        assert "preparing_model" not in recovered_states
        recovered = client.get(f"{API}/meetings/{meeting_id}").json()
        assert recovered["meeting"]["asr_provider"] == "faster_whisper"
        assert recovered["meeting"]["error_code"] is None
        assert len(recovered["segments"]) == len(upload.turns)
        assert _stored_audio_hashes(settings, meeting_id) == {audio_hash}
        assert factory.created == [ASRProvider.COHERE_TRANSCRIBE, ASRProvider.FASTER_WHISPER]
        assert factory.closed == [ASRProvider.COHERE_TRANSCRIBE]  # 1 motor residente
        assert factory.transcribed == [ASRProvider.FASTER_WHISPER]
        assert diarizer.expected == [2]

        names = _rename_export_and_delete(client, live, meeting_id, marker)

    _stop_server(live)
    events = _assert_no_residue(settings, meeting_id, [marker, title, *names])
    failures = [e for e in events if e["event"] == "meeting_failed"]
    assert [(e["error_code"], e["asr_provider"]) for e in failures] == [
        ("asr_model_unavailable", "cohere_transcribe"),
    ]
    processed = [e for e in events if e["event"] == "meeting_processed"]
    assert [(e["asr_provider"], e["asr_model"]) for e in processed] == [
        ("faster_whisper", settings.whisper_model),
    ]


def test_fullstack_cohere_happy_path_completes_end_to_end(
    settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    """Cohere escolhido no upload: prepara o modelo no primeiro uso e conclui a ata."""
    upload = _synthetic_upload(tmp_path)
    factory = ScriptedASRFactory(upload.turns)
    diarizer = ScriptedDiarizer(upload.turns)
    live = live_server_factory(create_app(
        settings,
        diarizer=diarizer,
        asr_factory=factory,
        minutes_generator=LocalExtractiveMinutesGenerator(),
    ))
    marker = uuid.uuid4().hex[:10]
    title = f"Reunião transcrita com Cohere {marker}"

    with httpx.Client(base_url=live.base_url, timeout=60.0) as client:
        created = _upload(client, upload.path, source_type="recording", title=title,
                          consent_confirmed="true", expected_speakers="2",
                          asr_provider="cohere_transcribe")
        assert created.status_code == 201, created.text
        meeting_id = created.json()["id"]

        states = _poll_until_terminal(client, meeting_id, SCRIPTED_TIMEOUT_SEC)
        assert states[-1] == "completed", states
        detail = client.get(f"{API}/meetings/{meeting_id}").json()
        assert detail["meeting"]["asr_provider"] == "cohere_transcribe"
        assert detail["meeting"]["consent_confirmed_at"]
        assert len(detail["segments"]) == len(upload.turns)
        assert factory.created == [ASRProvider.COHERE_TRANSCRIBE]
        assert factory.prepared == [ASRProvider.COHERE_TRANSCRIBE]  # `preparing_model`
        assert factory.transcribed == [ASRProvider.COHERE_TRANSCRIBE]

        names = _rename_export_and_delete(client, live, meeting_id, marker)

    _stop_server(live)
    assert factory.closed == [ASRProvider.COHERE_TRANSCRIBE]  # `shutdown()` libera o motor
    events = _assert_no_residue(settings, meeting_id, [marker, title, *names])
    stages = [e["stage"] for e in events
              if e["event"] == "meeting_stage" and e["meeting_id"] == meeting_id]
    assert stages.index("decoding") < stages.index("preparing_model") < stages.index(
        "transcribing")
    processed = [e for e in events if e["event"] == "meeting_processed"]
    assert [(e["asr_provider"], e["asr_model"]) for e in processed] == [
        ("cohere_transcribe", COHERE_MODEL_NAME),
    ]


@pytest.mark.ml_e2e
def test_fullstack_http_cycle_with_real_ml(
    request: pytest.FixtureRequest, settings: Settings, tmp_path: Path, live_server_factory: Any
) -> None:
    if "ml_e2e" not in (request.config.getoption("-m") or ""):
        pytest.skip("Teste ML real: rode com -m ml_e2e (modelos baixados).")
    from cras_atas.services.asr import FasterWhisperASR
    from cras_atas.services.diarization import SherpaOnnxDiarizer
    from cras_atas.services.models import ensure_diarization_models

    segmentation_model, embedding_model = ensure_diarization_models(MODELS_DIR)
    upload = _synthetic_upload(tmp_path, require_tts=True)
    app = create_app(
        settings,
        asr=FasterWhisperASR(WHISPER_MODEL, whisper_cache_dir=MODELS_DIR / "whisper"),
        diarizer=SherpaOnnxDiarizer(segmentation_model, embedding_model),
        minutes_generator=LocalExtractiveMinutesGenerator(),
    )
    live = live_server_factory(app)
    report = _run_fullstack_flow(live, settings, upload, timeout_sec=REAL_ML_TIMEOUT_SEC)
    print(f"\n[fullstack-ml] whisper={WHISPER_MODEL} estados={report['states']} "
          f"falantes={report['speakers']} trechos={report['segments']}")


# --- Onda 3 (E1): ETA, "não vista", `/seen` e áudio pelo HTTP real da PWA ---------------------

WAVE3_SAMPLE_RATIO = 4.0  # 2 jobs concluídos levaram 4x a duração do áudio
WAVE3_SAMPLE_DURATION_SEC = 120.0  # >= 60 s: entra nas amostras do ETA
WAVE3_STREAM_BYTES = 40 * 1024 * 1024
STATUS_FIELDS = {
    "id", "status", "progress_pct", "stage_label", "error_code", "error_message", "updated_at",
}
AUDIO_FIXED_HEADERS = {
    "accept-ranges": "bytes",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "cross-origin-resource-policy": "same-origin",
    "content-disposition": "inline",
}


class GatedScriptedASR(ScriptedASR):
    """Segura a 1ª transcrição até `release`; a 2ª falha (reunião `failed`, áudio guardado)."""

    def __init__(self, turns: tuple[TurnTiming, ...]) -> None:
        super().__init__(turns)
        self.release = threading.Event()

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        if self.calls == 0:
            assert self.release.wait(60), "GatedScriptedASR nunca foi liberado"
            return super().transcribe(samples, sample_rate)
        self.calls += 1
        raise ASRError("falha sintética do motor")


class _RecordList(logging.Handler):
    """Guarda os registros do uvicorn (o `app.log` só tem o logger `cras_atas`)."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def _wave3_settings(tmp_path: Path, name: str, token: str) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / name,
                    models_dir=str(tmp_path / "models"), access_token=token)


@contextmanager
def _paired_client(live: LiveServer, token: str) -> Iterator[httpx.Client]:
    """Pareamento como no celular: código -> cookie HttpOnly; nada de token nos pedidos."""
    with httpx.Client(base_url=live.base_url, timeout=30.0) as client:
        paired = client.post(f"{API}/auth/pair", json={"token": token})
        assert paired.status_code == 200, paired.text
        assert "httponly" in paired.headers.get("set-cookie", "").lower()
        yield client


def _seed_eta_samples(live: LiveServer, settings: Settings) -> str:
    """2 jobs concluídos do mesmo modelo, reunião de 120 s: o ETA passa a ter número."""
    db = live.app.state.db
    meeting_id = str(uuid.uuid4())
    db.create_meeting(
        meeting_id=meeting_id, title="Amostra sintética de ETA",
        source_type=MeetingSourceType.UPLOAD,
        audio_path=str(settings.audio_root_dir / meeting_id / "amostra.webm"),
        audio_mime="audio/webm", audio_bytes=10, consent_confirmed_at=None,
        expected_speakers=None,
    )
    assert db.update_meeting_status(meeting_id, MeetingStatus.COMPLETED, 100,
                                    duration_sec=WAVE3_SAMPLE_DURATION_SEC)
    for _ in range(2):
        job_id = db.create_job(meeting_id, settings.effective_asr_model(), "diarizacao-sintetica")
        db.finish_job(job_id, JobStatus.COMPLETED,
                      int(WAVE3_SAMPLE_RATIO * WAVE3_SAMPLE_DURATION_SEC * 1000))
    assert db.clear_result_unseen(meeting_id) is True
    return meeting_id


def _wait_for_status(client: httpx.Client, meeting_id: str, wanted: str) -> dict[str, Any]:
    deadline = time.monotonic() + SCRIPTED_TIMEOUT_SEC
    payload: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API}/meetings/{meeting_id}/status")
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["status"] == wanted:
            return payload
        assert payload["status"] not in TERMINAL, payload
        time.sleep(0.05)
    pytest.fail(f"status {wanted!r} não alcançado: {payload}")


def _unseen_by_id(client: httpx.Client) -> dict[str, bool]:
    listing = client.get(f"{API}/meetings")
    assert listing.status_code == 200, listing.text
    return {item["id"]: item["result_unseen"] for item in listing.json()["items"]}


def _assert_audio_headers(response: httpx.Response) -> None:
    for name, value in AUDIO_FIXED_HEADERS.items():
        assert response.headers.get(name) == value, (name, response.headers.get(name))
    assert response.headers.get("content-type") == "audio/webm"
    for name in ("etag", "last-modified"):
        assert name not in response.headers, name
    assert "filename" not in response.headers.get("content-disposition", "")


def _write_long_wav(path: Path, min_bytes: int) -> Path:
    """WAV sintético grande (tom 440/660 Hz), escrito em blocos de 1 s para poupar memória."""
    rate = 48000
    t = np.arange(rate, dtype=np.float64) / rate
    stereo = np.stack([0.3 * np.sin(2 * np.pi * 440.0 * t),
                       0.3 * np.sin(2 * np.pi * 660.0 * t)], axis=1)
    second = (stereo * 32767.0).astype("<i2").tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        for _ in range(math.ceil(min_bytes / len(second))):
            wav.writeframes(second)
    return path


def test_fullstack_wave3_eta_unseen_seen_and_audio(
    tmp_path: Path, live_server_factory: Any
) -> None:
    """RF-06, RF-07 e RF-09 (CA-31.4, CA-31.5, CA-46.1, CA-46.4) pelo mesmo HTTP da PWA, com
    pareamento por cookie: `queued` e `estimated` no `/status`, `result_unseen` em concluída e em
    falha, `POST /seen` idempotente e áudio com `Range` só com sessão."""
    token = secrets.token_urlsafe(32)
    settings = _wave3_settings(tmp_path, "data-wave3", token)
    source = _tone_fallback(tmp_path)
    ext, codec_args = FORMAT_CODEC_ARGS["webm_opus"]
    audio = generate_encoded_audio(source.path, tmp_path / "sintetico" / f"onda3{ext}",
                                   codec_args)
    audio_bytes = audio.read_bytes()
    size = len(audio_bytes)
    asr = GatedScriptedASR(source.turns)
    live = live_server_factory(create_app(settings, asr=asr,
                                          diarizer=ScriptedDiarizer(source.turns)))
    seed_id = _seed_eta_samples(live, settings)
    marker = uuid.uuid4().hex[:10]
    titles = (f"Reunião sintética concluída {marker}", f"Reunião sintética com falha {marker}")

    try:
        with httpx.Client(base_url=live.base_url, timeout=30.0) as anonymous, \
                _paired_client(live, token) as phone:
            for method, suffix in (("GET", "status"), ("POST", "seen"), ("GET", "audio")):
                _error(anonymous.request(method, f"{API}/meetings/{seed_id}/{suffix}"), 401,
                       "unauthorized")

            created = _upload(phone, audio, source_type="upload", title=titles[0])
            assert created.status_code == 201, created.text
            ok_id = created.json()["id"]

            # RF-06: 2 amostras >= 60 s do mesmo modelo -> número que diminui.
            first = _wait_for_status(phone, ok_id, "transcribing")
            assert set(first) == STATUS_FIELDS | {"eta"}
            assert first["eta"]["state"] == "estimated", first
            remaining = first["eta"]["remaining_sec"]
            assert 1 <= remaining <= math.ceil(WAVE3_SAMPLE_RATIO * source.duration_sec) + 5
            time.sleep(1.5)
            later = phone.get(f"{API}/meetings/{ok_id}/status").json()
            assert later["status"] == "transcribing"
            assert later["eta"]["state"] == "estimated"
            assert later["eta"]["remaining_sec"] < remaining

            # Segunda reunião na fila enquanto a primeira processa -> `queued`, sem número.
            created = _upload(phone, audio, source_type="upload", title=titles[1])
            assert created.status_code == 201, created.text
            fail_id = created.json()["id"]
            queued = phone.get(f"{API}/meetings/{fail_id}/status").json()
            assert queued["status"] == "received"
            assert queued["eta"]["state"] == "queued"
            assert queued["eta"].get("remaining_sec") is None

            asr.release.set()
            assert _poll_until_terminal(phone, ok_id, SCRIPTED_TIMEOUT_SEC)[-1] == "completed"
            assert _poll_until_terminal(phone, fail_id, SCRIPTED_TIMEOUT_SEC)[-1] == "failed"
            for meeting_id in (ok_id, fail_id):
                assert phone.get(f"{API}/meetings/{meeting_id}/status").json()["eta"] is None

            # RF-07: concluída e falha ficam "não vistas" até a pessoa abrir.
            assert _unseen_by_id(phone) == {seed_id: False, ok_id: True, fail_id: True}
            detail = phone.get(f"{API}/meetings/{ok_id}").json()
            assert detail["meeting"]["result_unseen"] is True
            assert len(detail["segments"]) == len(source.turns)
            updated_at = detail["meeting"]["updated_at"]
            exported = phone.get(f"{API}/meetings/{ok_id}/export", params={"format": "json"})
            assert exported.status_code == 200, exported.text
            assert "result_unseen" not in exported.text

            # RF-09: áudio original, inteiro e por intervalo; a falha mantém o áudio.
            ok_audio = f"{API}/meetings/{ok_id}/audio"
            for meeting_id in (ok_id, fail_id):
                full = phone.get(f"{API}/meetings/{meeting_id}/audio")
                assert full.status_code == 200, full.text
                assert full.content == audio_bytes
                assert full.headers["content-length"] == str(size)
                assert "content-range" not in full.headers
                _assert_audio_headers(full)
            middle = size // 2
            for header, start, end in (("bytes=0-99", 0, 99),
                                       (f"bytes={middle}-{middle + 99}", middle, middle + 99),
                                       ("bytes=-100", size - 100, size - 1)):
                part = phone.get(ok_audio, headers={"Range": header})
                assert part.status_code == 206, header
                assert part.content == audio_bytes[start:end + 1], header
                assert part.headers["content-range"] == f"bytes {start}-{end}/{size}", header
                _assert_audio_headers(part)
            outside = phone.get(ok_audio, headers={"Range": f"bytes={size}-"})
            assert outside.status_code == 416
            assert outside.headers["content-range"] == f"bytes */{size}"
            for url in (ok_audio, f"{ok_audio}?token={token}"):
                denied = anonymous.get(url, headers={"Range": "bytes=0-"})
                _error(denied, 401, "unauthorized")
                assert audio_bytes[:64] not in denied.content
            _error(phone.get(f"{API}/meetings/{uuid.uuid4()}/audio"), 404, "not_found")
            audio_name = Path(str(live.app.state.db.get_meeting_record(ok_id)["audio_path"])).name

            # RF-07: `POST /seen` só com sessão, 204 sem corpo, idempotente, sem mexer em
            # `updated_at`; reunião inexistente -> 404.
            _error(anonymous.post(f"{API}/meetings/{ok_id}/seen"), 401, "unauthorized")
            for _ in range(2):
                seen = phone.post(f"{API}/meetings/{ok_id}/seen")
                assert seen.status_code == 204
                assert seen.content == b""
                assert "no-store" in seen.headers.get("cache-control", "")
                assert _unseen_by_id(phone) == {seed_id: False, ok_id: False, fail_id: True}
            _error(phone.post(f"{API}/meetings/{uuid.uuid4()}/seen"), 404, "not_found")
            assert phone.post(f"{API}/meetings/{fail_id}/seen").status_code == 204
            assert _unseen_by_id(phone) == {seed_id: False, ok_id: False, fail_id: False}
            assert phone.get(f"{API}/meetings/{ok_id}").json()["meeting"]["updated_at"] == (
                updated_at
            )
    finally:
        asr.release.set()
    _stop_server(live)

    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    for needle in (token, marker, *titles, audio_name, "bytes=", MEETING_SCRIPT[0].text[:40]):
        assert needle not in log_text, needle
    events = [json.loads(line) for line in log_text.splitlines() if line.strip()]
    assert not [e for e in events if e["event"] == "processing_eta_learning"]
    assert [e["meeting_id"] for e in events if e["event"] == "meeting_seen"] == [ok_id, fail_id]
    assert [(e["meeting_id"], e["status_code"]) for e in events
            if e["event"] == "meeting_audio_opened"] == [(ok_id, 200), (fail_id, 200),
                                                          (ok_id, 206)]
    failed = [e for e in events if e["event"] == "meeting_failed"]
    assert [(e["meeting_id"], e["error_code"]) for e in failed] == [(fail_id, "asr_failed")]


def test_fullstack_wave3_delete_while_audio_is_streaming(
    tmp_path: Path, live_server_factory: Any
) -> None:
    """RF-09 / CA-46.4 + LGPD: o celular está tocando o áudio (resposta parada no meio do
    arquivo) e o PC exclui a reunião. A pasta some na hora, mesmo no Windows; o player recebe
    o fim da resposta sem o resto do arquivo e o servidor não registra traceback."""
    token = secrets.token_urlsafe(32)
    settings = _wave3_settings(tmp_path, "data-wave3-delete", token)
    turns = _tone_fallback(tmp_path).turns
    audio = _write_long_wav(tmp_path / "sintetico" / "longa.wav", WAVE3_STREAM_BYTES)
    size = audio.stat().st_size
    live = live_server_factory(create_app(settings, asr=ScriptedASR(turns),
                                          diarizer=ScriptedDiarizer(turns)))
    server_log = _RecordList()
    server_loggers = [logging.getLogger(name) for name in ("uvicorn", "uvicorn.error")]
    for server_logger in server_loggers:
        server_logger.addHandler(server_log)
    # Canário no mesmo logger e nível que o uvicorn usa em "Exception in ASGI application"
    # (`uvicorn.error`, `.error`): prova que a captura funciona antes das asserções negativas.
    # Sem ele a captura também não fica vazia (nesta rodada o uvicorn registra
    # "ASGI callable returned without completing response."), mas só o canário é garantido.
    canary = f"e2e-canary-{uuid.uuid4().hex[:8]}"
    logging.getLogger("uvicorn.error").error(canary)
    marker = uuid.uuid4().hex[:10]
    title = f"Reunião sintética longa {marker}"

    try:
        with _paired_client(live, token) as pc, _paired_client(live, token) as phone:
            created = _upload(pc, audio, source_type="upload", title=title)
            assert created.status_code == 201, created.text
            meeting_id = created.json()["id"]
            assert _poll_until_terminal(pc, meeting_id, SCRIPTED_TIMEOUT_SEC)[-1] == "completed"
            folder = settings.audio_root_dir / meeting_id
            assert folder.is_dir()

            received = 0
            url = f"{API}/meetings/{meeting_id}"
            with phone.stream("GET", f"{url}/audio") as stream:
                assert stream.status_code == 200
                assert stream.headers["content-length"] == str(size)
                chunks = stream.iter_raw()
                for chunk in chunks:
                    received += len(chunk)
                    if received >= 2 * BLOCK_SIZE:
                        break  # player pausado: conexão aberta, servidor no meio do arquivo

                started = time.monotonic()
                deleted = pc.delete(url)
                elapsed = time.monotonic() - started
                assert deleted.status_code == 204, deleted.text
                assert not folder.exists()
                _error(pc.get(f"{url}/audio"), 404, "not_found")
                _error(pc.get(url), 404, "not_found")
                _error(phone.post(f"{url}/seen"), 404, "not_found")

                # O player volta a ler: recebe o que já estava em trânsito e a resposta acaba
                # antes do fim, porque o servidor não acha mais o arquivo.
                try:
                    for chunk in chunks:
                        received += len(chunk)
                except (httpx.RemoteProtocolError, httpx.ReadError):
                    pass
            assert 2 * BLOCK_SIZE <= received < size, (received, size)
            assert elapsed < 5, elapsed
            assert pc.get(f"{API}/meetings").json()["total"] == 0
    finally:
        for server_logger in server_loggers:
            server_logger.removeHandler(server_log)
    _stop_server(live)

    events = _assert_no_residue(settings, meeting_id, [marker, title])
    assert [e["status"] for e in events if e["event"] == "meeting_deleted"] == ["deleted"]
    assert [(e["meeting_id"], e["status_code"]) for e in events
            if e["event"] == "meeting_audio_opened"] == [(meeting_id, 200)]
    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    assert "deleted_audio_cleanup_pending" not in log_text
    assert token not in log_text
    assert server_log.records, "captura do uvicorn vazia: as asserções negativas não provariam nada"
    assert any(r.name == "uvicorn.error" and r.getMessage() == canary
               for r in server_log.records)
    assert not [r for r in server_log.records if r.exc_info]
    server_text = "\n".join(r.getMessage() for r in server_log.records)
    for needle in ("Traceback", "Exception in ASGI application", meeting_id,
                   str(settings.data_dir), token):
        assert needle not in server_text, needle
