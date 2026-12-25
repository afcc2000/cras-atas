"""Fixtures compartilhadas. Somente dados sinteticos (zero audio/transcricao real).

Cada teste roda isolado: variaveis `CRAS_*` removidas, cwd em `tmp_path` (o `.env` local do
desenvolvedor nunca e lido) e `data_dir` dentro de `tmp_path`.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from cras_atas.config import Settings, get_settings
from cras_atas.db import Database
from cras_atas.schemas import (
    ActionItem,
    AlignedSegmentData,
    AlignedSpeakerData,
    ASRProvider,
    MeetingSourceType,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    RawASRSegment,
    RawDiarizationTurn,
    SegmentOut,
    SpeakerOut,
    TopicDecisionItem,
)


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    for key in list(os.environ):
        if key.upper().startswith("CRAS_"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        models_dir=str(tmp_path / "models"),
    )


@pytest.fixture
def db(settings: Settings) -> Database:
    database = Database(settings.db_path)
    database.init_db()
    return database


@pytest.fixture
def make_meeting(db: Database, settings: Settings) -> Callable[..., MeetingSummaryOut]:
    def _make(
        title: str = "Reuniao sintetica",
        source_type: MeetingSourceType = MeetingSourceType.UPLOAD,
        expected_speakers: int | None = None,
        consent: bool = False,
        asr_provider: ASRProvider | str = ASRProvider.FASTER_WHISPER,
    ) -> MeetingSummaryOut:
        meeting_id = str(uuid.uuid4())
        audio_dir = settings.audio_root_dir / meeting_id
        audio_dir.mkdir(parents=True, exist_ok=True)
        audio_path = audio_dir / f"{uuid.uuid4()}.wav"
        audio_path.write_bytes(b"RIFF\x00\x00\x00\x00WAVE")
        return db.create_meeting(
            meeting_id=meeting_id,
            title=title,
            source_type=source_type,
            audio_path=str(audio_path),
            audio_mime="audio/wav",
            audio_bytes=audio_path.stat().st_size,
            consent_confirmed_at="2026-01-01T10:00:00-03:00" if consent else None,
            expected_speakers=expected_speakers,
            asr_provider=asr_provider,
        )

    return _make


@pytest.fixture
def pipeline_data() -> dict[str, Any]:
    """Resultado sintetico de pipeline com 2 falantes e ata ancorada em evidencias."""
    speakers = [
        AlignedSpeakerData(
            speaker_key="SPEAKER_01", default_label="Falante 1", segment_count=2,
            talk_time_sec=7.0,
        ),
        AlignedSpeakerData(
            speaker_key="SPEAKER_02", default_label="Falante 2", segment_count=1,
            talk_time_sec=3.5,
        ),
    ]
    segments = [
        AlignedSegmentData(
            seq_index=0, start_sec=0.0, end_sec=3.0, speaker_key="SPEAKER_01",
            text="Bom dia, vamos revisar o cronograma do projeto.", confidence=0.91,
        ),
        AlignedSegmentData(
            seq_index=1, start_sec=3.2, end_sec=6.7, speaker_key="SPEAKER_02",
            text="Concordo, decidimos adiar a entrega para sexta.", confidence=0.88,
        ),
        AlignedSegmentData(
            seq_index=2, start_sec=7.0, end_sec=11.0, speaker_key="SPEAKER_01",
            text="Eu envio o relatorio ate amanha.", confidence=0.9,
        ),
    ]
    minutes = MinutesOut(
        provider=MinutesProvider.LOCAL_EXTRACTIVE,
        summary="Falante 1 e Falante 2 revisaram o cronograma do projeto.",
        topics_and_decisions=[
            TopicDecisionItem(
                text="Falante 2 decidiu adiar a entrega para sexta.",
                evidence_segment_ids=[segments[1].id],
            )
        ],
        action_items=[
            ActionItem(
                action="Falante 1 envia o relatorio.",
                owner_speaker_key="SPEAKER_01",
                owner_label="Falante 1",
                due_context="ate amanha",
                evidence_segment_ids=[segments[2].id],
            )
        ],
    )
    return {"speakers": speakers, "segments": segments, "minutes": minutes}


@pytest.fixture
def completed_meeting(
    db: Database,
    make_meeting: Callable[..., MeetingSummaryOut],
    pipeline_data: dict[str, Any],
) -> MeetingSummaryOut:
    meeting = make_meeting()
    assert db.save_pipeline_result(meeting.id, **pipeline_data)
    assert db.update_meeting_status(meeting.id, "completed", 100, duration_sec=11.0)
    return meeting


# --- Fakes de ML para fatias seguintes (F3/F4/F6) -------------------------------------------


class FakeASR:
    """ASR deterministico: devolve segmentos sinteticos fixos."""

    def __init__(self, segments: list[RawASRSegment] | None = None) -> None:
        self.segments = segments or [
            RawASRSegment(start=0.0, end=3.0, text="Bom dia, vamos comecar.", confidence=0.9),
            RawASRSegment(start=3.2, end=6.0, text="Decidimos adiar a entrega.", confidence=0.9),
        ]
        self.calls = 0

    def transcribe(self, samples: np.ndarray, sample_rate: int = 16000) -> list[RawASRSegment]:
        self.calls += 1
        return list(self.segments)


class FakeDiarizer:
    """Diarizador deterministico com 2 falantes alternados."""

    def __init__(self, turns: list[RawDiarizationTurn] | None = None) -> None:
        self.turns = turns or [
            RawDiarizationTurn(start=0.0, end=3.1, speaker=0),
            RawDiarizationTurn(start=3.1, end=6.0, speaker=1),
        ]
        self.calls = 0

    def diarize(
        self, samples: np.ndarray, sample_rate: int = 16000, expected_speakers: int | None = None
    ) -> list[RawDiarizationTurn]:
        self.calls += 1
        return list(self.turns)


class FakeMinutesGenerator:
    """Gerador de ata sem LLM: ancora tudo no primeiro segmento."""

    def generate(
        self, meeting: MeetingSummaryOut, speakers: list[SpeakerOut], segments: list[SegmentOut]
    ) -> MinutesOut:
        evidence = [segments[0].id] if segments else []
        topics = (
            [TopicDecisionItem(text=segments[0].text, evidence_segment_ids=evidence)]
            if segments
            else []
        )
        return MinutesOut(
            provider=MinutesProvider.LOCAL_EXTRACTIVE,
            summary=f"Reuniao com {len(speakers)} participante(s).",
            topics_and_decisions=topics,
            action_items=[],
        )


@pytest.fixture
def fake_asr() -> FakeASR:
    return FakeASR()


@pytest.fixture
def fake_diarizer() -> FakeDiarizer:
    return FakeDiarizer()


@pytest.fixture
def fake_minutes_generator() -> FakeMinutesGenerator:
    return FakeMinutesGenerator()
