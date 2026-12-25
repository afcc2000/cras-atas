"""Regressão da extração local de atas (RF-01 · #28) com roteiro sintético PT-BR de 2 vozes."""

from __future__ import annotations

import pytest

from cras_atas.schemas import (
    DEFAULT_OWNER_LABEL,
    MeetingSourceType,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.minutes import LocalExtractiveMinutesGenerator

# Roteiro fictício: sem nomes reais, documentos, endereços ou qualquer dado pessoal.
SYNTHETIC_SCRIPT: tuple[tuple[str, str], ...] = (
    (
        "SPEAKER_01",
        "Bom dia a todos. Vamos começar a reunião da equipe. O primeiro assunto é o "
        "orçamento da oficina de artesanato para o próximo mês.",
    ),
    (
        "SPEAKER_02",
        "Obrigada. Eu revisei o orçamento ontem e acredito que precisamos de mais recursos "
        "para comprar materiais. Também sugiro atualizar o cronograma das visitas.",
    ),
    (
        "SPEAKER_01",
        "Concordo. Então fica decidido que vamos aprovar o orçamento da oficina. A equipe "
        "técnica vai entregar o relatório na próxima sexta-feira.",
    ),
    (
        "SPEAKER_02",
        "Perfeito. Eu fico responsável por enviar o cronograma atualizado para todos até "
        "quarta-feira. Obrigada pela participação de todos.",
    ),
)

RAW_FIRST_PERSON = ("eu fico", "eu acho", "eu vou", "eu revisei", "vamos começar", "vamos aprovar")


@pytest.fixture
def meeting() -> MeetingSummaryOut:
    return MeetingSummaryOut(
        id="meeting-extraction-001",
        title="Reunião sintética",
        source_type=MeetingSourceType.UPLOAD,
        audio_mime="audio/wav",
        audio_bytes=1024,
        duration_sec=60.0,
        status=MeetingStatus.COMPLETED,
        progress_pct=100,
        stage_label="Concluída",
        created_at="2026-12-21T09:00:00-03:00",
        updated_at="2026-12-21T09:05:00-03:00",
    )


def _speaker(key: str, label: str, display_name: str | None = None) -> SpeakerOut:
    return SpeakerOut(
        id=f"speaker-{key.lower()}",
        speaker_key=key,
        default_label=label,
        display_name=display_name or label,
        segment_count=2,
        talk_time_sec=30.0,
    )


@pytest.fixture
def speakers() -> list[SpeakerOut]:
    return [_speaker("SPEAKER_01", "Falante 1"), _speaker("SPEAKER_02", "Falante 2")]


def _segment(index: int, speaker_key: str, text: str) -> SegmentOut:
    label = "Falante 1" if speaker_key == "SPEAKER_01" else "Falante 2"
    return SegmentOut(
        id=f"segment-extraction-{index:03d}",
        seq_index=index,
        start_sec=float(index * 10),
        end_sec=float(index * 10 + 9),
        speaker_key=speaker_key,
        speaker_name=label,
        text=text,
    )


@pytest.fixture
def script_segments() -> list[SegmentOut]:
    return [
        _segment(index, speaker_key, text)
        for index, (speaker_key, text) in enumerate(SYNTHETIC_SCRIPT)
    ]


def _generate(
    meeting: MeetingSummaryOut, speakers: list[SpeakerOut], segments: list[SegmentOut]
) -> MinutesOut:
    return LocalExtractiveMinutesGenerator().generate(meeting, speakers, segments)


def _assert_real_evidence(minutes: MinutesOut, segments: list[SegmentOut]) -> None:
    valid_ids = {segment.id for segment in segments}
    for item in [*minutes.topics_and_decisions, *minutes.action_items]:
        assert item.evidence_segment_ids
        assert set(item.evidence_segment_ids) <= valid_ids


def test_two_voice_script_regression(meeting, speakers, script_segments):
    minutes = _generate(meeting, speakers, script_segments)

    decisions = [item.text for item in minutes.topics_and_decisions]
    actions = [item.action for item in minutes.action_items]
    assert decisions == ["Então fica decidido que vamos aprovar o orçamento da oficina."]
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [script_segments[2].id]
    assert all("decidido" not in action for action in actions)
    assert all("começar" not in action and "Bom dia" not in action for action in actions)

    owner_action = next(item for item in minutes.action_items if "fico responsável" in item.action)
    assert owner_action.action == (
        "Eu fico responsável por enviar o cronograma atualizado para todos até quarta-feira."
    )
    assert owner_action.owner_speaker_key == "SPEAKER_02"
    assert owner_action.owner_label == "Falante 2"
    assert owner_action.due_context == "até quarta-feira"
    assert owner_action.evidence_segment_ids == [script_segments[3].id]

    team_action = next(item for item in minutes.action_items if "equipe técnica" in item.action)
    assert team_action.owner_speaker_key is None
    assert team_action.owner_label == DEFAULT_OWNER_LABEL
    assert team_action.due_context == "na próxima sexta-feira"
    assert len(minutes.action_items) == 2

    _assert_real_evidence(minutes, script_segments)


def test_two_voice_script_summary_is_third_person_and_factual(
    meeting, speakers, script_segments
):
    summary = _generate(meeting, speakers, script_segments).summary

    assert summary == (
        "O primeiro assunto é o orçamento da oficina de artesanato para o próximo mês. "
        "Ficou decidido aprovar o orçamento da oficina. "
        "A equipe técnica vai entregar o relatório na próxima sexta-feira. "
        "Falante 2 ficou responsável por enviar o cronograma atualizado para todos até "
        "quarta-feira."
    )
    folded = summary.casefold()
    for raw in RAW_FIRST_PERSON:
        assert raw not in folded
    assert "bom dia" not in folded
    assert "obrigada" not in folded


@pytest.mark.parametrize(
    "text",
    [
        "Fica decidido que vamos aprovar o orçamento.",
        "Ficou decidido que o piloto começa em março.",
        "Aprovamos a proposta.",
        "Combinamos entregar na sexta.",
        "Decidimos adiar a entrega.",
        "Foi acordado que a oficina abre em maio.",
        "Optamos por manter o horário da tarde.",
        "Bom dia, fica decidido que a visita será na quinta-feira.",
    ],
)
def test_decision_goes_only_to_decisions(meeting, speakers, text):
    segment = _segment(0, "SPEAKER_01", text)
    minutes = _generate(meeting, speakers, [segment])

    assert [item.text for item in minutes.topics_and_decisions] == [text]
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segment.id]
    assert minutes.action_items == []


@pytest.mark.parametrize(
    "text",
    [
        "Bom dia pessoal, vamos começar a reunião de hoje.",
        "Bom dia a todos.",
        "Boa tarde, podemos iniciar.",
        "Bom dia, vamos revisar o cronograma do projeto.",
        "Vamos encerrar por aqui.",
        "Passando para o próximo ponto.",
        "Obrigada pela participação de todos.",
        "Perfeito.",
    ],
)
def test_openings_and_meeting_conduct_never_become_actions(meeting, speakers, text):
    minutes = _generate(meeting, speakers, [_segment(0, "SPEAKER_01", text)])

    assert minutes.action_items == []
    assert minutes.topics_and_decisions == []


@pytest.mark.parametrize(
    ("text", "speaker_key", "owner_key", "owner_label", "due_context"),
    [
        (
            "Eu fico responsável por enviar o cronograma até quarta-feira.",
            "SPEAKER_01",
            "SPEAKER_01",
            "Falante 1",
            "até quarta-feira",
        ),
        (
            "Vou preparar a pauta até sexta-feira.",
            "SPEAKER_01",
            "SPEAKER_01",
            "Falante 1",
            "até sexta-feira",
        ),
        (
            "Falante 2 vai preparar a pauta para o encontro.",
            "SPEAKER_01",
            "SPEAKER_02",
            "Falante 2",
            None,
        ),
        (
            "Me comprometo a revisar a planilha amanhã.",
            "SPEAKER_02",
            "SPEAKER_02",
            "Falante 2",
            "amanhã",
        ),
        (
            "Falante 1 fica responsável por agendar a visita no dia 12.",
            "SPEAKER_02",
            "SPEAKER_01",
            "Falante 1",
            "no dia 12",
        ),
        (
            "Vamos enviar o relatório até segunda-feira.",
            "SPEAKER_01",
            None,
            DEFAULT_OWNER_LABEL,
            "até segunda-feira",
        ),
    ],
)
def test_explicit_commitments_become_actions_with_owner_and_clean_due(
    meeting, speakers, text, speaker_key, owner_key, owner_label, due_context
):
    segment = _segment(0, speaker_key, text)
    minutes = _generate(meeting, speakers, [segment])

    assert minutes.topics_and_decisions == []
    assert len(minutes.action_items) == 1
    item = minutes.action_items[0]
    assert item.action == text
    assert item.owner_speaker_key == owner_key
    assert item.owner_label == owner_label
    assert item.due_context == due_context
    assert item.evidence_segment_ids == [segment.id]


def test_due_context_has_no_terminal_punctuation(meeting, speakers):
    segment = _segment(0, "SPEAKER_01", "Eu envio o relatório até amanhã!")
    item = _generate(meeting, speakers, [segment]).action_items[0]

    assert item.due_context == "até amanhã"


@pytest.mark.parametrize(
    "text",
    [
        "O envio do relatório atrasou.",
        "O preparo da sala levou uma hora.",
        "Vamos ver como fica.",
    ],
)
def test_nouns_and_loose_vamos_are_not_actions(meeting, speakers, text):
    minutes = _generate(meeting, speakers, [_segment(0, "SPEAKER_01", text)])

    assert minutes.action_items == []


def test_neutral_third_person_segment_keeps_literal_summary_and_empty_lists(
    meeting, speakers
):
    neutral = _segment(0, "SPEAKER_01", "A equipe conversou sobre o calendário.")
    minutes = _generate(meeting, speakers, [neutral])

    assert minutes.topics_and_decisions == []
    assert minutes.action_items == []
    assert minutes.summary == "A equipe conversou sobre o calendário."


def test_empty_segments_produce_empty_minutes(meeting, speakers):
    assert _generate(meeting, speakers, []) == MinutesOut(
        provider=MinutesProvider.LOCAL_EXTRACTIVE,
        summary="",
        topics_and_decisions=[],
        action_items=[],
    )


def test_sentence_split_keeps_origin_segment_and_exclusivity(meeting, speakers):
    segment = _segment(
        0,
        "SPEAKER_01",
        "Decidimos adiar a entrega. Eu vou enviar o relatório até amanhã.",
    )
    minutes = _generate(meeting, speakers, [segment])

    assert [item.text for item in minutes.topics_and_decisions] == ["Decidimos adiar a entrega."]
    assert [item.action for item in minutes.action_items] == [
        "Eu vou enviar o relatório até amanhã."
    ]
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segment.id]
    assert minutes.action_items[0].evidence_segment_ids == [segment.id]
    assert minutes.summary == (
        "Ficou decidido adiar a entrega. "
        "Falante 1 ficou responsável por enviar o relatório até amanhã."
    )


def test_summary_uses_display_name_of_owner(meeting):
    speakers = [
        _speaker("SPEAKER_01", "Falante 1", "Coordenação"),
        _speaker("SPEAKER_02", "Falante 2"),
    ]
    segment = _segment(0, "SPEAKER_01", "Eu fico responsável por enviar a ata até sexta-feira.")
    minutes = _generate(meeting, speakers, [segment])

    assert minutes.action_items[0].owner_label == "Coordenação"
    assert minutes.summary == "Coordenação ficou responsável por enviar a ata até sexta-feira."
    assert "Falante 1" not in minutes.summary


def test_first_person_opinion_is_attributed_in_third_person(meeting, speakers):
    segment = _segment(0, "SPEAKER_02", "Eu acho que o calendário está apertado.")
    minutes = _generate(meeting, speakers, [segment])

    assert minutes.summary == "Falante 2 registrou que o calendário está apertado."
    assert minutes.topics_and_decisions == []
    assert minutes.action_items == []


def test_summary_never_invents_content_when_only_greetings(meeting, speakers):
    segments = [
        _segment(0, "SPEAKER_01", "Bom dia a todos."),
        _segment(1, "SPEAKER_02", "Eu revisei o material ontem."),
    ]
    minutes = _generate(meeting, speakers, segments)

    assert minutes.topics_and_decisions == []
    assert minutes.action_items == []
    assert minutes.summary == (
        "Reunião com participação de Falante 1 e Falante 2; "
        "nenhuma decisão ou ação explícita foi registrada na transcrição."
    )


def test_duplicate_sentences_are_listed_once(meeting, speakers):
    segments = [
        _segment(0, "SPEAKER_01", "Decidimos adiar a entrega."),
        _segment(1, "SPEAKER_02", "Decidimos adiar a entrega."),
    ]
    minutes = _generate(meeting, speakers, segments)

    assert len(minutes.topics_and_decisions) == 1
    assert minutes.topics_and_decisions[0].evidence_segment_ids == [segments[0].id]


def test_extraction_is_deterministic(meeting, speakers, script_segments):
    first = _generate(meeting, speakers, script_segments)
    second = _generate(meeting, speakers, list(reversed(script_segments)))

    assert first == second
