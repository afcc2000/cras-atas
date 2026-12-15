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

import json
import os
import secrets
import socket
import threading
import time
import uuid
from collections.abc import Iterator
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

from cras_atas.config import Settings, shared_models_root
from cras_atas.main import create_app
from cras_atas.schemas import RawASRSegment, RawDiarizationTurn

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
        assert '<script type="module" src="/js/app.js"></script>' in shell.text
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
    app = create_app(settings, asr=asr, diarizer=diarizer)
    live = live_server_factory(app)

    report = _run_fullstack_flow(live, settings, upload, timeout_sec=SCRIPTED_TIMEOUT_SEC)

    assert asr.calls == 1
    assert diarizer.expected == [2]
    assert report["speakers"] == 2
    assert report["segments"] == len(MEETING_SCRIPT)
    print(f"\n[fullstack] tts={report['tts']} estados={report['states']} "
          f"falantes={report['speakers']} trechos={report['segments']} "
          f"eventos_log={report['log_events']}")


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
    )
    live = live_server_factory(app)
    report = _run_fullstack_flow(live, settings, upload, timeout_sec=REAL_ML_TIMEOUT_SEC)
    print(f"\n[fullstack-ml] whisper={WHISPER_MODEL} estados={report['states']} "
          f"falantes={report['speakers']} trechos={report['segments']}")
