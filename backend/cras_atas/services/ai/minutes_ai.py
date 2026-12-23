"""Pedido da ata a IA (plano 4.5, fatia A2, RF-08).

`generate(...)` monta o pedido, chama o conector e valida a resposta com `fidelity`.
Nao abre processo, arquivo de dados, rede nem banco: o unico efeito externo e o que o
conector recebido fizer. Levanta `ConnectorError(input_too_large)`, `FidelityError`
(`invalid_output`) ou repassa o erro do proprio conector.

Separacao (spec D4, barreira 2): a instrucao e um arquivo fixo do pacote; o texto da
reuniao vai so em `data_json`, como valor JSON, e nunca entra na instrucao.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Sequence
from pathlib import Path

from cras_atas.schemas import (
    AIStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai.contracts import ConnectorError, MinutesConnector, MinutesPrompt
from cras_atas.services.ai.fidelity import EvidenceContext, Participant, validate_response

INSTRUCTION_PATH = (Path(__file__).parent / "instructions" / "ata.md").absolute()
MAX_DATA_JSON_CHARS = 400_000

_SEGMENT_ID_PATTERN = r"^s[1-9][0-9]*$"

RESPONSE_SCHEMA: dict[str, object] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "topics_and_decisions", "action_items"],
    "properties": {
        "summary": {"type": "string", "minLength": 1, "maxLength": 20000},
        "topics_and_decisions": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_segment_ids"],
                "properties": {
                    "text": {"type": "string", "minLength": 1, "maxLength": 2000},
                    "evidence_segment_ids": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 500,
                        "items": {"type": "string", "pattern": _SEGMENT_ID_PATTERN},
                    },
                },
            },
        },
        "action_items": {
            "type": "array",
            "maxItems": 200,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "action",
                    "owner_speaker_key",
                    "owner_label",
                    "due_context",
                    "evidence_segment_ids",
                ],
                "properties": {
                    "action": {"type": "string", "minLength": 1, "maxLength": 2000},
                    "owner_speaker_key": {"type": ["string", "null"]},
                    "owner_label": {"type": "string", "maxLength": 80},
                    "due_context": {"type": ["string", "null"], "maxLength": 500},
                    "evidence_segment_ids": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 500,
                        "items": {"type": "string", "pattern": _SEGMENT_ID_PATTERN},
                    },
                },
            },
        },
    },
}


class _MeetingText(str):
    """`str` comum para o conector, mas `repr` sem o conteudo da reuniao.

    `MinutesPrompt` e um dataclass: o `repr` padrao mostraria `data_json` inteiro se
    alguem registrasse o pedido em log.
    """

    __slots__ = ()

    def __repr__(self) -> str:
        return f"<data_json: {len(self)} caracteres>"


def _speaker_name(speaker: SpeakerOut) -> str:
    return speaker.display_name.strip() or speaker.default_label.strip() or speaker.speaker_key


def build_request(
    meeting: MeetingSummaryOut,
    speakers: Sequence[SpeakerOut],
    segments: Sequence[SegmentOut],
) -> tuple[MinutesPrompt, EvidenceContext]:
    """Monta o pedido e o contexto de validacao. Mede o limite antes de qualquer chamada.

    `data_json` leva so `title`, `participants` (`key`, `name`) e `segments`
    (`id` = apelido `s1`..., `speaker`, `text`). Nada de id da reuniao, caminho, datas
    ou tempos.
    """
    speakers_by_key = {speaker.speaker_key: speaker for speaker in speakers}
    ordered = sorted(segments, key=lambda seg: (seg.seq_index, seg.start_sec, seg.id))

    participants = [
        {"key": speaker.speaker_key, "name": _speaker_name(speaker)}
        for speaker in sorted(speakers, key=lambda item: item.speaker_key)
    ]
    data_segments: list[dict[str, str]] = []
    evidence: dict[str, tuple[str, str]] = {}
    speakers_of: dict[str, str] = {}  # apelido -> chave de quem fala (so para a validacao)
    for position, segment in enumerate(ordered, start=1):
        alias = f"s{position}"
        speaker = speakers_by_key.get(segment.speaker_key)
        name = (
            _speaker_name(speaker)
            if speaker is not None
            else (segment.speaker_name.strip() or segment.speaker_key)
        )
        text = segment.text.strip()
        data_segments.append({"id": alias, "speaker": name, "text": text})
        evidence[alias] = (segment.id, text)
        speakers_of[alias] = segment.speaker_key

    data_json = json.dumps(
        {"title": meeting.title, "participants": participants, "segments": data_segments},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    if len(data_json) > MAX_DATA_JSON_CHARS:
        raise ConnectorError(AIStatus.INPUT_TOO_LARGE)

    context = EvidenceContext(
        title=meeting.title,
        participants=tuple(
            Participant(
                key=speaker.speaker_key,
                display_name=_speaker_name(speaker),  # o mesmo nome que a IA recebe
                default_label=speaker.default_label.strip(),
            )
            for speaker in speakers
        ),
        segments=evidence,
        speakers=speakers_of,
    )
    prompt = MinutesPrompt(
        instruction_path=INSTRUCTION_PATH,
        data_json=_MeetingText(data_json),
        response_schema=copy.deepcopy(RESPONSE_SCHEMA),
    )
    return prompt, context


def generate(
    connector: MinutesConnector,
    meeting: MeetingSummaryOut,
    speakers: Sequence[SpeakerOut],
    segments: Sequence[SegmentOut],
    *,
    deadline: float,
    cancelled: Callable[[], bool],
) -> MinutesOut:
    """Uma chamada ao conector e a ata validada, com `provider` do conector."""
    prompt, context = build_request(meeting, speakers, segments)
    raw = connector.complete(prompt, deadline=deadline, cancelled=cancelled)
    return validate_response(raw, context, provider=MinutesProvider(connector.provider))
