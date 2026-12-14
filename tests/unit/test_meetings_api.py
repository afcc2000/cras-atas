"""Contratos HTTP de `/api/v1/meetings/*`, worker serializado e `create_app()` (F6).

Somente dados sinteticos: tons gerados via `imageio-ffmpeg` em `tmp_path` e fakes de ML
(`FakeASR`, `FakeDiarizer`, `FakeMinutesGenerator`). Nenhum audio ou transcricao real.
"""

from __future__ import annotations

import json
import secrets
import shutil
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.conftest import FakeASR, FakeDiarizer, FakeMinutesGenerator
from tests.fixtures.generate_synthetic_meeting import generate_tone_wav

import cras_atas.main as main_module
from cras_atas.config import Settings
from cras_atas.db import Database
from cras_atas.main import create_app
from cras_atas.schemas import (
    MeetingStatus,
    MeetingSummaryOut,
    RawASRSegment,
    RawDiarizationTurn,
)
from cras_atas.services.worker import MeetingWorker

API = "/api/v1/meetings"
TERMINAL = frozenset({"completed", "failed"})
MARKDOWN_SECTIONS = (
    "## Cabeçalho",
    "## Participantes",
    "## Resumo executivo",
    "## Tópicos e decisões",
    "## Ações e próximos passos",
)


# --- Fakes e helpers --------------------------------------------------------------------------


class RecordingDiarizer(FakeDiarizer):
    """Diarizador fake que registra `expected_speakers` recebido do worker."""

    def __init__(self) -> None:
        super().__init__()
        self.expected: list[int | None] = []

    def diarize(
        self, samples: np.ndarray, sample_rate: int = 16000, expected_speakers: int | None = None
    ) -> list[RawDiarizationTurn]:
        self.expected.append(expected_speakers)
        return super().diarize(samples, sample_rate, expected_speakers)


class BlockingASR(FakeASR):
    """ASR fake que segura o worker em `transcribing` ate `release` ser sinalizado."""

    def __init__(self) -> None:
        super().__init__()
        self.started = threading.Event()
        self.release = threading.Event()

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.started.set()
        assert self.release.wait(15), "BlockingASR nunca foi liberado"
        return super().transcribe(samples, sample_rate)


ACTION_SEGMENTS = [
    RawASRSegment(start=0.0, end=3.0, text="Eu vou enviar o relatorio ate amanha.", confidence=0.9),
    RawASRSegment(start=3.2, end=6.0, text="Decidimos adiar a entrega.", confidence=0.9),
]


@pytest.fixture
def tone_wav(tmp_path: Path) -> Path:
    return generate_tone_wav(tmp_path / "sintetico" / "tom.wav", duration_sec=1.0)


@pytest.fixture
def make_app(settings: Settings) -> Callable[..., FastAPI]:
    def _make(app_settings: Settings | None = None, **overrides: Any) -> FastAPI:
        kwargs: dict[str, Any] = {
            "asr": FakeASR(),
            "diarizer": FakeDiarizer(),
            "minutes_generator": FakeMinutesGenerator(),
        }
        kwargs.update(overrides)
        return create_app(app_settings or settings, **kwargs)

    return _make


@pytest.fixture
def client(make_app: Callable[..., FastAPI]) -> Iterator[TestClient]:
    with TestClient(make_app()) as test_client:
        yield test_client


def _worker(client: TestClient) -> MeetingWorker:
    return client.app.state.worker  # type: ignore[attr-defined]


def _db(client: TestClient) -> Database:
    return client.app.state.db  # type: ignore[attr-defined]


def upload(
    client: TestClient,
    audio_path: Path,
    *,
    source_type: str = "upload",
    consent: str | None = None,
    title: str | None = None,
    expected_speakers: str | None = None,
    filename: str | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    data: dict[str, str] = {"source_type": source_type}
    if consent is not None:
        data["consent_confirmed"] = consent
    if title is not None:
        data["title"] = title
    if expected_speakers is not None:
        data["expected_speakers"] = expected_speakers
    with audio_path.open("rb") as fh:
        files = {"audio": (filename or audio_path.name, fh, "application/octet-stream")}
        return client.post(API, data=data, files=files, headers=headers or {})


def wait_for_status(
    client: TestClient, meeting_id: str, statuses: frozenset[str] = TERMINAL, timeout: float = 30
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    payload: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API}/{meeting_id}/status")
        assert response.status_code == 200
        payload = response.json()
        if payload["status"] in statuses:
            return payload
        time.sleep(0.02)
    pytest.fail(f"status final nao alcancado: {payload}")


def create_completed(client: TestClient, audio: Path, title: str = "Reuniao sintetica") -> str:
    response = upload(client, audio, title=title)
    assert response.status_code == 201, response.text
    meeting_id = response.json()["id"]
    assert wait_for_status(client, meeting_id)["status"] == "completed"
    return meeting_id


def _place_audio(db: Database, meeting: MeetingSummaryOut, source: Path) -> Path:
    record = db.get_meeting_record(meeting.id)
    assert record is not None
    target = Path(record["audio_path"])
    shutil.copyfile(source, target)
    return target


def _assert_error(response: Any, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


# --- AC-04: upload, limites e processamento ----------------------------------------------------


def test_upload_audio_creates_meeting_and_worker_completes_pipeline(
    client: TestClient, tone_wav: Path, settings: Settings
) -> None:
    response = upload(client, tone_wav, title="  Reuniao\x00 do CRAS  ")

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"]).version == 4
    assert body["status"] == "received"
    assert body["title"] == "Reuniao do CRAS"
    assert body["source_type"] == "upload"
    assert body["audio_mime"] == "audio/wav"
    assert body["consent_confirmed_at"] is None
    assert "audio_path" not in body
    assert str(settings.data_dir) not in response.text
    assert response.headers["cache-control"] == "no-store"

    saved = list((settings.audio_root_dir / body["id"]).iterdir())
    assert len(saved) == 1
    assert saved[0].suffix == ".wav"
    assert uuid.UUID(saved[0].stem).version == 4
    assert saved[0].name != tone_wav.name

    final = wait_for_status(client, body["id"])
    assert final["status"] == "completed"
    assert final["progress_pct"] == 100
    assert final["error_code"] is None

    detail = client.get(f"{API}/{body['id']}").json()
    assert detail["meeting"]["duration_sec"] == pytest.approx(1.0, abs=0.05)
    assert [s["speaker_key"] for s in detail["speakers"]] == ["SPEAKER_01", "SPEAKER_02"]
    assert len(detail["segments"]) == 2
    segment_ids = {s["id"] for s in detail["segments"]}
    evidence = {
        sid for item in detail["minutes"]["topics_and_decisions"]
        for sid in item["evidence_segment_ids"]
    }
    assert evidence
    assert evidence <= segment_ids
    assert detail["minutes"]["is_edited"] is False
    # `completed` e gravado antes do future terminar (finish_job + log): aguarda a fila esvaziar.
    assert _worker(client).wait_idle(10)
    assert client.get("/api/v1/health").json()["queue_depth"] == 0


def test_upload_without_title_uses_default_and_forwards_expected_speakers(
    make_app: Callable[..., FastAPI], tone_wav: Path
) -> None:
    diarizer = RecordingDiarizer()
    with TestClient(make_app(diarizer=diarizer)) as client:
        response = upload(client, tone_wav, expected_speakers="3")
        assert response.status_code == 201
        assert response.json()["title"].startswith("Reunião de ")
        assert response.json()["expected_speakers"] == 3
        assert wait_for_status(client, response.json()["id"])["status"] == "completed"
    assert diarizer.expected == [3]


@pytest.mark.parametrize(
    ("filename", "content", "code"),
    [
        ("notas.txt", b"texto qualquer", "unsupported_format"),
        ("vazio.wav", b"", "empty_file"),
        ("corrompido.mp3", b"\x00\x01nao e audio" * 64, "invalid_audio"),
    ],
)
def test_upload_rejects_invalid_audio_with_400_and_leaves_no_files(
    client: TestClient, tmp_path: Path, settings: Settings, filename: str, content: bytes,
    code: str,
) -> None:
    source = tmp_path / "entrada" / filename
    source.parent.mkdir(parents=True)
    source.write_bytes(content)

    response = upload(client, source)

    _assert_error(response, 400, code)
    assert str(tmp_path) not in response.text
    assert client.get(API).json()["total"] == 0
    assert not any(settings.audio_root_dir.iterdir())


def test_upload_above_max_upload_mb_returns_413(
    make_app: Callable[..., FastAPI], tmp_path: Path
) -> None:
    small = Settings(
        _env_file=None, data_dir=tmp_path / "data-limite", models_dir=str(tmp_path / "m"),
        max_upload_mb=1,
    )
    big = tmp_path / "grande.wav"
    big.write_bytes(b"\x00" * (1024 * 1024 + 10))
    with TestClient(make_app(small)) as client:
        response = upload(client, big)
        _assert_error(response, 413, "file_too_large")
        assert client.get(API).json()["total"] == 0
    assert not any(small.audio_root_dir.iterdir())


@pytest.mark.parametrize(
    ("data", "files_present"),
    [
        ({"source_type": "fita-cassete"}, True),
        ({"source_type": "upload", "expected_speakers": "0"}, True),
        ({"source_type": "upload", "expected_speakers": "21"}, True),
        ({"source_type": "upload"}, False),
    ],
)
def test_upload_validation_errors_use_envelope_400(
    client: TestClient, tone_wav: Path, data: dict[str, str], files_present: bool
) -> None:
    files = {"audio": ("tom.wav", tone_wav.read_bytes(), "audio/wav")} if files_present else None
    response = client.post(API, data=data, files=files)
    _assert_error(response, 400, "validation_error")
    assert "fita-cassete" not in response.text


# --- AC-02: consentimento -----------------------------------------------------------------


@pytest.mark.parametrize("consent", [None, "false"])
def test_recording_without_consent_returns_400_consent_required(
    client: TestClient, tone_wav: Path, settings: Settings, consent: str | None
) -> None:
    response = upload(client, tone_wav, source_type="recording", consent=consent)

    _assert_error(response, 400, "consent_required")
    assert client.get(API).json()["total"] == 0
    assert not settings.audio_root_dir.exists() or not any(settings.audio_root_dir.iterdir())


def test_recording_with_consent_returns_201_with_iso8601_consent_timestamp(
    client: TestClient, tone_wav: Path
) -> None:
    before = datetime.now().astimezone().replace(microsecond=0)
    response = upload(client, tone_wav, source_type="recording", consent="true")

    assert response.status_code == 201
    body = response.json()
    assert body["source_type"] == "recording"
    stamp = datetime.fromisoformat(body["consent_confirmed_at"])
    assert stamp.tzinfo is not None
    assert stamp >= before
    detail = client.get(f"{API}/{body['id']}").json()
    assert detail["meeting"]["consent_confirmed_at"] == body["consent_confirmed_at"]


# --- AC-05: status, falhas, restart e reprocessamento -------------------------------------------


def test_status_unknown_meeting_returns_404(client: TestClient) -> None:
    missing = str(uuid.uuid4())
    _assert_error(client.get(f"{API}/{missing}/status"), 404, "not_found")
    _assert_error(client.get(f"{API}/{missing}"), 404, "not_found")
    _assert_error(client.post(f"{API}/{missing}/reprocess"), 404, "not_found")


def test_restart_marks_interrupted_meeting_failed_and_reprocess_returns_202(
    make_app: Callable[..., FastAPI],
    make_meeting: Callable[..., MeetingSummaryOut],
    db: Database,
    tone_wav: Path,
) -> None:
    meeting = make_meeting(expected_speakers=None)
    assert db.update_meeting_status(meeting.id, MeetingStatus.TRANSCRIBING, 45)
    audio = _place_audio(db, meeting, tone_wav)
    audio_bytes = audio.read_bytes()
    diarizer = RecordingDiarizer()

    with TestClient(make_app(diarizer=diarizer)) as client:
        status = client.get(f"{API}/{meeting.id}/status").json()
        assert status["status"] == "failed"
        assert status["error_code"] == "server_restarted"

        response = client.post(f"{API}/{meeting.id}/reprocess", json={"expected_speakers": 2})
        assert response.status_code == 202
        assert response.json() == {"id": meeting.id, "status": "received"}
        final = wait_for_status(client, meeting.id)

    assert final["status"] == "completed"
    assert final["error_code"] is None
    assert diarizer.expected == [2]
    assert audio.read_bytes() == audio_bytes  # audio bruto preservado


def test_reprocess_without_body_uses_auto_speakers(
    make_app: Callable[..., FastAPI],
    make_meeting: Callable[..., MeetingSummaryOut],
    db: Database,
    tone_wav: Path,
) -> None:
    meeting = make_meeting(expected_speakers=4)
    assert db.update_meeting_status(meeting.id, MeetingStatus.FAILED, 15, error_code="x")
    _place_audio(db, meeting, tone_wav)
    diarizer = RecordingDiarizer()
    with TestClient(make_app(diarizer=diarizer)) as client:
        assert client.post(f"{API}/{meeting.id}/reprocess").status_code == 202
        assert wait_for_status(client, meeting.id)["status"] == "completed"
    assert diarizer.expected == [None]


def test_reprocess_while_processing_returns_409(
    make_app: Callable[..., FastAPI], tone_wav: Path
) -> None:
    asr = BlockingASR()
    with TestClient(make_app(asr=asr)) as client:
        try:
            meeting_id = upload(client, tone_wav).json()["id"]
            assert asr.started.wait(15)
            assert client.get(f"{API}/{meeting_id}/status").json()["status"] == "transcribing"
            assert client.get("/api/v1/health").json()["queue_depth"] == 1

            response = client.post(f"{API}/{meeting_id}/reprocess", json={})
            _assert_error(response, 409, "already_processing")
            regen = client.post(f"{API}/{meeting_id}/minutes/regenerate", json={})
            _assert_error(regen, 409, "already_processing")
        finally:
            asr.release.set()
        assert wait_for_status(client, meeting_id)["status"] == "completed"


def test_reprocess_right_after_completed_status_is_accepted(
    client: TestClient, tone_wav: Path
) -> None:
    # Regressao: o job libera a reuniao antes de gravar o status terminal, entao o cliente
    # que ve `completed` nunca recebe 409 espurio do job que ainda fecha `finish_job`/log.
    for _ in range(3):
        meeting_id = create_completed(client, tone_wav)
        response = client.post(f"{API}/{meeting_id}/reprocess")
        assert response.status_code == 202, response.text
        assert wait_for_status(client, meeting_id)["status"] == "completed"


def test_status_audio_decode_failure_marks_failed_with_audio_decode_failed(
    make_app: Callable[..., FastAPI],
    make_meeting: Callable[..., MeetingSummaryOut],
    db: Database,
) -> None:
    # `make_meeting` grava um cabecalho WAV truncado: o probe nao roda (registro direto no
    # banco), entao a falha acontece no estagio `decoding` do worker.
    meeting = make_meeting()
    assert db.update_meeting_status(meeting.id, MeetingStatus.FAILED, 0, error_code="x")
    asr = FakeASR()
    with TestClient(make_app(asr=asr)) as client:
        assert client.post(f"{API}/{meeting.id}/reprocess").status_code == 202
        final = wait_for_status(client, meeting.id)
        detail = client.get(f"{API}/{meeting.id}").json()

    assert final["status"] == "failed"
    assert final["error_code"] == "audio_decode_failed"
    assert final["error_message"]
    assert "\\" not in final["error_message"] and "/" not in final["error_message"]
    assert asr.calls == 0
    assert detail["segments"] == []
    with db.connect() as conn:
        jobs = conn.execute(
            "SELECT status FROM processing_jobs WHERE meeting_id = ?", (meeting.id,)
        ).fetchall()
    assert [row["status"] for row in jobs] == ["failed"]


def test_status_processing_failure_marks_failed_without_leaking_details(
    make_app: Callable[..., FastAPI], tone_wav: Path
) -> None:
    class ExplodingASR(FakeASR):
        def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[Any]:
            raise RuntimeError("detalhe interno C:\\segredo\\caminho")

    with TestClient(make_app(asr=ExplodingASR())) as client:
        meeting_id = upload(client, tone_wav).json()["id"]
        final = wait_for_status(client, meeting_id)

    assert final["status"] == "failed"
    assert final["error_code"] == "processing_failed"
    assert "segredo" not in final["error_message"]


# --- AC-07: renomeacao global -----------------------------------------------------------------


def test_speaker_rename_propagates_to_segments_minutes_and_export(
    make_app: Callable[..., FastAPI], tone_wav: Path
) -> None:
    app = make_app(asr=FakeASR(ACTION_SEGMENTS), minutes_generator=None)
    with TestClient(app) as client:
        meeting_id = create_completed(client, tone_wav)
        before = client.get(f"{API}/{meeting_id}").json()
        owners = [a["owner_label"] for a in before["minutes"]["action_items"]]
        assert "Falante 1" in owners

        response = client.patch(
            f"{API}/{meeting_id}/speakers",
            json={"speakers": [{"speaker_key": "SPEAKER_01", "display_name": "André"}]},
        )
        assert response.status_code == 200
        renamed = {s["speaker_key"]: s["display_name"] for s in response.json()["speakers"]}
        assert renamed == {"SPEAKER_01": "André", "SPEAKER_02": "Falante 2"}

        after = client.get(f"{API}/{meeting_id}").json()
        names = {s["speaker_name"] for s in after["segments"] if s["speaker_key"] == "SPEAKER_01"}
        assert names == {"André"}
        assert "André" in [a["owner_label"] for a in after["minutes"]["action_items"]]
        assert "Falante 1" not in json.dumps(after["minutes"], ensure_ascii=False)

        exported = client.get(f"{API}/{meeting_id}/export", params={"include_transcript": "true"})
        assert "André" in exported.text
        assert "Falante 1" not in exported.text


def test_speaker_rename_rejects_unknown_speaker_and_missing_meeting(
    client: TestClient, tone_wav: Path
) -> None:
    meeting_id = create_completed(client, tone_wav)
    payload = {"speakers": [{"speaker_key": "SPEAKER_09", "display_name": "Ninguem"}]}
    _assert_error(client.patch(f"{API}/{meeting_id}/speakers", json=payload), 400,
                  "unknown_speaker")
    _assert_error(client.patch(f"{API}/{uuid.uuid4()}/speakers", json=payload), 404, "not_found")
    bad = {"speakers": [{"speaker_key": "<script>", "display_name": "x"}]}
    response = client.patch(f"{API}/{meeting_id}/speakers", json=bad)
    _assert_error(response, 400, "validation_error")
    assert "<script>" not in response.text


# --- AC-09: edicao e regeneracao da ata ---------------------------------------------------------


def test_minutes_edit_marks_is_edited_and_regenerate_requires_force(
    client: TestClient, tone_wav: Path
) -> None:
    meeting_id = create_completed(client, tone_wav)

    response = client.patch(
        f"{API}/{meeting_id}/minutes",
        json={"title": "Ata revisada", "summary": "Resumo escrito pela equipe."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["meeting"]["title"] == "Ata revisada"
    assert body["minutes"]["summary"] == "Resumo escrito pela equipe."
    assert body["minutes"]["is_edited"] is True

    persisted = client.get(f"{API}/{meeting_id}").json()
    assert persisted["minutes"]["is_edited"] is True
    assert persisted["meeting"]["title"] == "Ata revisada"

    _assert_error(client.post(f"{API}/{meeting_id}/minutes/regenerate", json={"force": False}),
                  409, "minutes_edited")
    _assert_error(client.post(f"{API}/{meeting_id}/minutes/regenerate"), 409, "minutes_edited")
    assert client.get(f"{API}/{meeting_id}").json()["minutes"]["summary"] == (
        "Resumo escrito pela equipe."
    )

    forced = client.post(f"{API}/{meeting_id}/minutes/regenerate", json={"force": True})
    assert forced.status_code == 200
    assert forced.json()["minutes"]["is_edited"] is False
    assert forced.json()["minutes"]["summary"] == "Reuniao com 2 participante(s)."


def test_minutes_regenerate_without_edits_returns_200(client: TestClient, tone_wav: Path) -> None:
    meeting_id = create_completed(client, tone_wav)
    response = client.post(f"{API}/{meeting_id}/minutes/regenerate", json={"force": False})
    assert response.status_code == 200
    assert response.json()["minutes"]["is_edited"] is False


def test_minutes_not_ready_for_failed_meeting(
    client: TestClient,
    make_meeting: Callable[..., MeetingSummaryOut],
    db: Database,
) -> None:
    meeting = make_meeting()
    assert db.update_meeting_status(meeting.id, MeetingStatus.FAILED, 15, error_code="x")

    _assert_error(client.patch(f"{API}/{meeting.id}/minutes", json={"summary": "x"}), 400,
                  "minutes_not_ready")
    _assert_error(client.post(f"{API}/{meeting.id}/minutes/regenerate"), 409,
                  "minutes_not_ready")
    _assert_error(client.get(f"{API}/{meeting.id}/export"), 404, "minutes_not_ready")
    _assert_error(client.patch(f"{API}/{uuid.uuid4()}/minutes", json={"summary": "x"}), 404,
                  "not_found")
    _assert_error(client.post(f"{API}/{uuid.uuid4()}/minutes/regenerate"), 404, "not_found")


# --- AC-10: exportacao --------------------------------------------------------------------------


def test_export_markdown_with_and_without_transcript_and_safe_filename(
    client: TestClient, tone_wav: Path
) -> None:
    meeting_id = create_completed(client, tone_wav, title='Reunião: CRAS/Centro "Norte"')

    plain = client.get(f"{API}/{meeting_id}/export", params={"format": "markdown"})
    assert plain.status_code == 200
    assert plain.headers["content-type"].startswith("text/markdown")
    assert plain.headers["cache-control"] == "no-store"
    disposition = plain.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="')
    assert "filename*=UTF-8''" in disposition
    assert "/" not in disposition.split("filename*=")[0].replace("attachment; ", "")
    ascii_name = disposition.split('filename="')[1].split('"')[0]
    assert ascii_name.endswith(".md")
    assert all(ch.isalnum() or ch in "-_." for ch in ascii_name)
    for section in MARKDOWN_SECTIONS:
        assert section in plain.text
    assert "## Transcrição diarizada" not in plain.text

    full = client.get(f"{API}/{meeting_id}/export", params={"include_transcript": "true"})
    assert "## Transcrição diarizada" in full.text
    assert "Decidimos adiar a entrega" in full.text


def test_export_json_and_unknown_meeting(client: TestClient, tone_wav: Path) -> None:
    meeting_id = create_completed(client, tone_wav)

    response = client.get(
        f"{API}/{meeting_id}/export", params={"format": "json", "include_transcript": "false"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert '.json"' in response.headers["content-disposition"]
    payload = response.json()
    assert set(payload) == {"meeting", "speakers", "minutes"}
    assert "audio_path" not in response.text

    with_transcript = client.get(
        f"{API}/{meeting_id}/export", params={"format": "json", "include_transcript": "true"}
    ).json()
    assert len(with_transcript["segments"]) == 2

    _assert_error(client.get(f"{API}/{uuid.uuid4()}/export"), 404, "not_found")
    _assert_error(client.get(f"{API}/{meeting_id}/export", params={"format": "pdf"}), 400,
                  "validation_error")


# --- AC-11: historico e exclusao LGPD -----------------------------------------------------------


def test_history_list_search_and_pagination(client: TestClient, tone_wav: Path) -> None:
    for title in ("Conselho tutelar", "Rede socioassistencial", "Conselho municipal"):
        assert upload(client, tone_wav, title=title).status_code == 201
    assert _worker(client).wait_idle(30)

    everything = client.get(API).json()
    assert everything["total"] == 3
    order = [(item["created_at"], item["id"]) for item in everything["items"]]
    assert order == sorted(order, reverse=True)

    found = client.get(API, params={"q": "conselho"}).json()
    assert found["total"] == 2
    assert {item["title"] for item in found["items"]} == {
        "Conselho tutelar", "Conselho municipal",
    }

    page = client.get(API, params={"limit": 1, "offset": 1}).json()
    assert (page["total"], page["limit"], page["offset"], len(page["items"])) == (3, 1, 1, 1)
    _assert_error(client.get(API, params={"limit": 0}), 400, "validation_error")
    _assert_error(client.get(API, params={"limit": 101}), 400, "validation_error")


def test_delete_meeting_removes_rows_audio_and_logs_only_non_pii_audit(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    secret_title = "Caso sigiloso da familia Silva"
    with TestClient(make_app()) as client:
        meeting_id = create_completed(client, tone_wav, title=secret_title)
        db = _db(client)
        assert (settings.audio_root_dir / meeting_id).is_dir()

        response = client.delete(f"{API}/{meeting_id}")
        assert response.status_code == 204
        assert response.content == b""

        assert set(db.count_rows(meeting_id).values()) == {0}
        assert not (settings.audio_root_dir / meeting_id).exists()
        _assert_error(client.get(f"{API}/{meeting_id}"), 404, "not_found")
        _assert_error(client.delete(f"{API}/{meeting_id}"), 404, "not_found")
        assert client.get(API).json()["total"] == 0

    log_text = (settings.logs_dir / "app.log").read_text(encoding="utf-8")
    events = [json.loads(line) for line in log_text.splitlines() if line.strip()]
    deleted = [e for e in events if e["event"] == "meeting_deleted"]
    assert len(deleted) == 1
    assert deleted[0]["meeting_id"] == meeting_id
    assert deleted[0]["status"] == "deleted"
    assert "Silva" not in log_text
    assert "Decidimos adiar" not in log_text


def test_delete_during_processing_cancels_job_without_residue(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    asr = BlockingASR()
    diarizer = FakeDiarizer()
    with TestClient(make_app(asr=asr, diarizer=diarizer)) as client:
        worker = _worker(client)
        db = _db(client)
        try:
            meeting_id = upload(client, tone_wav).json()["id"]
            assert asr.started.wait(15)
            assert worker.is_active(meeting_id)

            response = client.delete(f"{API}/{meeting_id}")
            assert response.status_code == 204
        finally:
            asr.release.set()
        assert worker.wait_idle(30)

        assert diarizer.calls == 0
        assert set(db.count_rows(meeting_id).values()) == {0}
        assert not (settings.audio_root_dir / meeting_id).exists()
        _assert_error(client.get(f"{API}/{meeting_id}/status"), 404, "not_found")


def test_delete_queued_meeting_cancels_before_it_runs(
    make_app: Callable[..., FastAPI], settings: Settings, tone_wav: Path
) -> None:
    asr = BlockingASR()
    with TestClient(make_app(asr=asr)) as client:
        worker = _worker(client)
        try:
            first = upload(client, tone_wav).json()["id"]
            assert asr.started.wait(15)
            second = upload(client, tone_wav).json()["id"]
            assert worker.queue_depth == 2

            assert client.delete(f"{API}/{second}").status_code == 204
            assert worker.queue_depth == 1
        finally:
            asr.release.set()
        assert worker.wait_idle(30)
        assert wait_for_status(client, first)["status"] == "completed"

    assert asr.calls == 1
    assert not (settings.audio_root_dir / second).exists()


# --- create_app: auth, assetlinks, StaticFiles e app sob demanda ------------------------------


def test_meetings_routes_require_token_when_configured(
    make_app: Callable[..., FastAPI], tmp_path: Path, tone_wav: Path
) -> None:
    token = secrets.token_hex(32)
    protected = Settings(
        _env_file=None, data_dir=tmp_path / "data-token", models_dir=str(tmp_path / "m"),
        access_token=token,
    )
    with TestClient(make_app(protected)) as client:
        _assert_error(client.get(API), 401, "unauthorized")
        _assert_error(client.delete(f"{API}/{uuid.uuid4()}"), 401, "unauthorized")
        response = upload(client, tone_wav)
        _assert_error(response, 401, "unauthorized")
        assert token not in response.text

        assert client.get("/api/v1/health").status_code == 200
        assert client.get(API, headers={"X-Cras-Token": token}).status_code == 200
        assert client.post("/api/v1/auth/pair", json={"token": token}).status_code == 200
        assert client.get(API).status_code == 200  # cookie de sessao HMAC


def test_assetlinks_served_from_local_file_or_404(
    make_app: Callable[..., FastAPI], tmp_path: Path
) -> None:
    with TestClient(make_app()) as client:
        _assert_error(client.get("/.well-known/assetlinks.json"), 404, "not_found")

    statement = [{"relation": ["delegate_permission/common.handle_all_urls"], "target": {}}]
    assetlinks = tmp_path / "local-config" / "assetlinks.json"
    assetlinks.parent.mkdir()
    assetlinks.write_text(json.dumps(statement), encoding="utf-8")
    configured = Settings(
        _env_file=None, data_dir=tmp_path / "data-twa", models_dir=str(tmp_path / "m"),
        assetlinks_path=str(assetlinks), access_token=secrets.token_hex(16),
    )
    with TestClient(make_app(configured)) as client:
        response = client.get("/.well-known/assetlinks.json")
    assert response.status_code == 200
    assert response.json() == statement


def test_create_app_serves_frontend_same_origin_and_api_errors_as_envelope(
    client: TestClient,
) -> None:
    manifest = client.get("/manifest.webmanifest")
    assert manifest.status_code == 200
    assert "cache-control" not in manifest.headers or "no-store" not in (
        manifest.headers["cache-control"]
    )

    missing_api = client.get("/api/v1/nao-existe")
    _assert_error(missing_api, 404, "not_found")
    assert missing_api.headers["cache-control"] == "no-store"
    _assert_error(client.put(API), 405, "validation_error")
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_create_app_without_frontend_dir_still_serves_api(
    make_app: Callable[..., FastAPI], tmp_path: Path
) -> None:
    with TestClient(make_app(frontend_dir=tmp_path / "inexistente")) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/manifest.webmanifest").status_code == 404


def test_main_module_app_is_lazy_singleton(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main_module, "_app", None)
    first = main_module.app
    assert isinstance(first, FastAPI)
    assert main_module.app is first
    assert isinstance(first.state.worker, MeetingWorker)
    assert not first.state.worker.is_running  # worker so inicia no lifespan
    with pytest.raises(AttributeError):
        _ = main_module.nao_existe
