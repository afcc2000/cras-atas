from __future__ import annotations

import json
from datetime import timedelta, timezone

import httpx
import pytest

from cras_atas.config import Settings
from cras_atas.schemas import (
    AIStatus,
    MeetingSourceType,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services import export as export_service
from cras_atas.services.export import (
    render_minutes_json,
    render_minutes_markdown,
    safe_export_filename,
)
from cras_atas.services.minutes import (
    LocalExtractiveMinutesGenerator,
    OpenAICompatibleMinutesGenerator,
    create_minutes_generator,
)


@pytest.fixture
def meeting() -> MeetingSummaryOut:
    return MeetingSummaryOut(
        id="meeting-test-001",
        title="Reunião de planejamento",
        source_type=MeetingSourceType.UPLOAD,
        audio_mime="audio/wav",
        audio_bytes=1024,
        duration_sec=125.0,
        status=MeetingStatus.COMPLETED,
        progress_pct=100,
        stage_label="Concluída",
        created_at="2026-12-14T09:30:00-03:00",
        updated_at="2026-12-14T09:35:00-03:00",
    )


@pytest.fixture
def speakers() -> list[SpeakerOut]:
    return [
        SpeakerOut(
            id="speaker-test-001",
            speaker_key="SPEAKER_01",
            default_label="Falante 1",
            display_name="Falante 1",
            segment_count=2,
            talk_time_sec=30.0,
        ),
        SpeakerOut(
            id="speaker-test-002",
            speaker_key="SPEAKER_02",
            default_label="Falante 2",
            display_name="Falante 2",
            segment_count=1,
            talk_time_sec=15.0,
        ),
    ]


@pytest.fixture
def segments() -> list[SegmentOut]:
    return [
        SegmentOut(
            id="segment-test-001",
            seq_index=0,
            start_sec=0.0,
            end_sec=8.0,
            speaker_key="SPEAKER_01",
            speaker_name="Falante 1",
            text="A equipe avaliou duas opções para o próximo ciclo.",
        ),
        SegmentOut(
            id="segment-test-002",
            seq_index=1,
            start_sec=8.0,
            end_sec=14.0,
            speaker_key="SPEAKER_02",
            speaker_name="Falante 2",
            text="Ficou decidido que o piloto começa em março.",
        ),
        SegmentOut(
            id="segment-test-003",
            seq_index=2,
            start_sec=14.0,
            end_sec=21.0,
            speaker_key="SPEAKER_01",
            speaker_name="Falante 1",
            text="Vou preparar a pauta até sexta-feira.",
        ),
    ]


def test_local_minutes_have_five_sections_and_real_evidence(meeting, speakers, segments):
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)

    assert minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.summary
    assert len(minutes.topics_and_decisions) == 1
    assert minutes.topics_and_decisions[0].text == segments[1].text
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segments[1].id]
    assert len(minutes.action_items) == 1
    assert minutes.action_items[0].action == segments[2].text
    assert minutes.action_items[0].owner_speaker_key == "SPEAKER_01"
    assert minutes.action_items[0].owner_label == "Falante 1"
    assert minutes.action_items[0].due_context == "até sexta-feira"
    valid_ids = {segment.id for segment in segments}
    assert all(
        evidence_id in valid_ids
        for item in [*minutes.topics_and_decisions, *minutes.action_items]
        for evidence_id in item.evidence_segment_ids
    )

    markdown = render_minutes_markdown(meeting, speakers, segments, minutes)
    for heading in (
        "## Cabeçalho",
        "## Participantes",
        "## Resumo executivo",
        "## Tópicos e decisões",
        "## Ações e próximos passos",
    ):
        assert heading in markdown
    assert "Ficou decidido que o piloto começa em março" in markdown
    assert "Responsável:** Falante 1" in markdown


def test_empty_sections_stay_empty_in_data_and_render_literal_placeholder(
    meeting, speakers
):
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, [])

    assert minutes.topics_and_decisions == []
    assert minutes.action_items == []
    assert minutes.model_dump()["topics_and_decisions"] == []
    assert minutes.model_dump()["action_items"] == []

    markdown = render_minutes_markdown(meeting, speakers, [], minutes)
    assert markdown.count("Nenhuma registrada na transcrição") == 3


def test_extractor_does_not_create_items_without_explicit_commitment(
    meeting, speakers, segments
):
    neutral = segments[0].model_copy(update={"text": "A equipe conversou sobre o calendário."})
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, [neutral])

    assert minutes.topics_and_decisions == []
    assert minutes.action_items == []
    assert minutes.summary == neutral.text


def test_extractor_assigns_named_participant_only_when_commitment_is_explicit(
    meeting, speakers, segments
):
    named_action = segments[0].model_copy(
        update={"text": "Falante 2 vai preparar a pauta para o encontro."}
    )
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, [named_action])

    assert len(minutes.action_items) == 1
    assert minutes.action_items[0].owner_speaker_key == "SPEAKER_02"
    assert minutes.action_items[0].owner_label == "Falante 2"


def test_renderer_includes_transcript_only_when_requested(meeting, speakers, segments):
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)

    without_transcript = render_minutes_markdown(meeting, speakers, segments, minutes)
    with_transcript = render_minutes_markdown(
        meeting, speakers, segments, minutes, include_transcript=True
    )

    assert "## Transcrição diarizada" not in without_transcript
    assert "## Transcrição diarizada" in with_transcript
    assert "[00:00:00 - 00:00:08]" in with_transcript


def test_renderer_escapes_html_and_markdown_from_transcript(meeting, speakers, segments):
    unsafe = segments[0].model_copy(update={"text": "<script>alert(1)</script> [link](https://bad.invalid)"})
    minutes = MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE)
    markdown = render_minutes_markdown(
        meeting, speakers, [unsafe], minutes, include_transcript=True
    )

    assert "<script>" not in markdown
    assert "&lt;script&gt;" in markdown
    assert r"\[link\]" in markdown


def test_markdown_created_at_is_local_pt_br_and_json_keeps_iso(
    meeting, speakers, segments
):
    created_at = "2026-12-17T18:32:52+00:00"
    local_timezone = timezone(timedelta(hours=-3))

    assert (
        export_service._format_created_at(created_at, tz=local_timezone)
        == "17/12/2026 às 15:32"
    )
    assert (
        export_service._format_created_at("2026-12-17T18:32:52Z", tz=local_timezone)
        == "17/12/2026 às 15:32"
    )
    assert (
        export_service._format_created_at("2026-12-17T18:32:52", tz=local_timezone)
        == "17/12/2026 às 18:32"
    )
    assert export_service._format_created_at("invalid-date") == "invalid-date"
    assert export_service._format_created_at(None) == ""

    updated_meeting = meeting.model_copy(update={"created_at": created_at})
    minutes = MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE)
    markdown = render_minutes_markdown(updated_meeting, speakers, segments, minutes)
    expected_local_date = export_service._format_created_at(created_at)
    assert f"**Data e hora:** {expected_local_date}" in markdown
    assert created_at not in markdown
    exported = json.loads(render_minutes_json(updated_meeting, speakers, segments, minutes))
    assert exported["meeting"]["created_at"] == created_at


def test_markdown_escape_leaves_common_prose_clean_and_protects_block_prefixes(
    meeting, speakers
):
    minutes = MinutesOut(
        provider=MinutesProvider.LOCAL_EXTRACTIVE,
        summary="quarta-feira; materiais. R$ 100.00! (ok) #tema\n- item de lista",
    )

    markdown = render_minutes_markdown(meeting, speakers, [], minutes)

    assert "quarta-feira; materiais. R$ 100.00! (ok) #tema" in markdown
    assert "quarta\\-feira" not in markdown
    assert "materiais\\." not in markdown
    assert "\\- item de lista" in markdown


def test_json_export_is_valid_and_transcript_is_opt_in(meeting, speakers, segments):
    minutes = LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)

    without_transcript = json.loads(
        render_minutes_json(meeting, speakers, segments, minutes)
    )
    with_transcript = json.loads(
        render_minutes_json(meeting, speakers, segments, minutes, include_transcript=True)
    )

    assert "segments" not in without_transcript
    assert [segment["id"] for segment in with_transcript["segments"]] == [
        segment.id for segment in segments
    ]


def test_export_json_keeps_previous_keys(meeting, speakers, segments):
    """CA-ATA-05: a exportação JSON mantém as chaves de hoje, com e sem `fallback_reason`."""
    previous_top_keys = {"meeting", "speakers", "minutes"}
    previous_minutes_keys = {
        "provider", "summary", "topics_and_decisions", "action_items", "is_edited", "updated_at",
    }
    local = LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)
    fallback = local.model_copy(
        update={"requested_provider": MinutesProvider.CLAUDE, "fallback_reason": AIStatus.TIMEOUT}
    )
    by_ai = local.model_copy(update={"provider": MinutesProvider.CHATGPT})
    assert fallback.fallback_reason is not None

    for minutes in (local, fallback, by_ai):
        raw = render_minutes_json(meeting, speakers, segments, minutes)
        exported = json.loads(raw)
        assert set(exported) == previous_top_keys
        assert set(exported["minutes"]) == previous_minutes_keys
        assert "requested_provider" not in raw
        assert "fallback_reason" not in raw
    assert json.loads(render_minutes_json(meeting, speakers, segments, by_ai))["minutes"][
        "provider"
    ] == "chatgpt"


def test_export_json_omits_provider_experimental(meeting, speakers, segments):
    local = LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)
    marked = local.model_copy(
        update={"provider": MinutesProvider.CLAUDE, "provider_experimental": True}
    )
    raw = render_minutes_json(meeting, speakers, segments, marked)
    exported = json.loads(raw)
    assert "provider_experimental" not in raw
    assert set(exported["minutes"]) == {
        "provider", "summary", "topics_and_decisions", "action_items", "is_edited", "updated_at",
    }
    assert exported["minutes"]["provider"] == "claude"


def test_openai_compatible_client_uses_zero_temperature_and_validates_evidence(
    meeting, speakers, segments
):
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["payload"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "summary": segments[0].text,
                                    "topics_and_decisions": [
                                        {
                                            "text": segments[1].text,
                                            "evidence_segment_ids": [segments[1].id],
                                        }
                                    ],
                                    "action_items": [],
                                }
                            )
                        }
                    }
                ]
            },
        )

    settings = Settings(
        minutes_provider="openai_compatible",
        llm_base_url="http://127.0.0.1:11434/v1",
        llm_model="test-model",
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        generator = OpenAICompatibleMinutesGenerator(settings, client=client)
        minutes = generator.generate(meeting, speakers, segments)

    payload = captured["payload"]
    assert captured["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert payload["temperature"] == 0.0
    assert minutes.provider is MinutesProvider.OPENAI_COMPATIBLE
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segments[1].id]


def test_unknown_llm_evidence_is_rejected_and_falls_back_locally(meeting, speakers, segments):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "summary": "Conteúdo proposto pelo modelo.",
                                    "topics_and_decisions": [
                                        {
                                            "text": "Uma decisão sem fonte.",
                                            "evidence_segment_ids": ["invented-segment-id"],
                                        }
                                    ],
                                    "action_items": [],
                                }
                            )
                        }
                    }
                ]
            },
        )

    settings = Settings(
        minutes_provider="openai_compatible",
        llm_base_url="http://localhost:11434/v1",
        llm_model="test-model",
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        minutes = OpenAICompatibleMinutesGenerator(settings, client=client).generate(
            meeting, speakers, segments
        )

    assert minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE
    assert [item.evidence_segment_ids for item in minutes.topics_and_decisions] == [
        [segments[1].id]
    ]
    assert all(
        evidence_id in {segment.id for segment in segments}
        for item in minutes.topics_and_decisions
        for evidence_id in item.evidence_segment_ids
    )


def test_llm_http_failure_falls_back_to_local_minutes(meeting, speakers, segments):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "temporarily unavailable"})

    settings = Settings(
        minutes_provider="openai_compatible",
        llm_base_url="http://127.0.0.1:11434/v1",
        llm_model="test-model",
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        minutes = OpenAICompatibleMinutesGenerator(settings, client=client).generate(
            meeting, speakers, segments
        )

    assert minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segments[1].id]


def test_external_llm_without_opt_in_never_sends_http_request(meeting, speakers, segments):
    class RequestSpy:
        calls = 0

        def post(self, *_args, **_kwargs):
            self.calls += 1
            raise AssertionError("A request should not be sent without explicit opt-in")

    spy = RequestSpy()
    settings = Settings(
        minutes_provider="openai_compatible",
        llm_base_url="https://llm.example.invalid/v1",
        llm_model="test-model",
        allow_external_llm=False,
    )

    minutes = OpenAICompatibleMinutesGenerator(settings, client=spy).generate(
        meeting, speakers, segments
    )

    assert spy.calls == 0
    assert minutes.provider is MinutesProvider.LOCAL_EXTRACTIVE


def test_external_llm_can_be_enabled_with_mock_transport_only(meeting, speakers, segments):
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "summary": "Resumo testado.",
                                    "topics_and_decisions": [],
                                    "action_items": [],
                                }
                            )
                        }
                    }
                ]
            },
        )

    settings = Settings(
        minutes_provider="openai_compatible",
        llm_base_url="https://llm.example.invalid/v1",
        llm_model="test-model",
        allow_external_llm=True,
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        minutes = OpenAICompatibleMinutesGenerator(settings, client=client).generate(
            meeting, speakers, segments
        )

    assert minutes.provider is MinutesProvider.OPENAI_COMPATIBLE
    assert minutes.summary == "Resumo testado."


def test_minutes_factory_selects_configured_provider():
    local_settings = Settings(minutes_provider="local_extractive")
    compatible_settings = Settings(
        minutes_provider="openai_compatible",
        llm_model="test-model",
    )

    assert isinstance(
        create_minutes_generator(local_settings), LocalExtractiveMinutesGenerator
    )
    assert isinstance(
        create_minutes_generator(compatible_settings), OpenAICompatibleMinutesGenerator
    )


@pytest.mark.parametrize(
    ("title", "extension", "expected"),
    [
        ("Reunião: planejamento / produto", "md", "Reunião-planejamento-produto.md"),
        ("../../CON", ".json", "ata-CON.json"),
        ("***", "md", "ata.md"),
    ],
)
def test_safe_export_filename(title, extension, expected):
    assert safe_export_filename(title, extension) == expected


def test_safe_export_filename_rejects_unknown_extension():
    with pytest.raises(ValueError, match="ext"):
        safe_export_filename("Ata", "exe")
