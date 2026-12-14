"""Geração local e adaptador OpenAI-compatible para atas de reunião."""

from __future__ import annotations

import json
import logging
import re
from typing import Protocol

import httpx

from cras_atas.config import Settings
from cras_atas.schemas import (
    DEFAULT_OWNER_LABEL,
    ActionItem,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
    TopicDecisionItem,
)

logger = logging.getLogger(__name__)

_DECISION_PATTERN = re.compile(
    r"\b(?:ficou decidido|decidimos|decidiu-se|acordamos|foi acordado|"
    r"aprovamos|definimos|deliberamos)\b",
    re.IGNORECASE,
)
_ACTION_PATTERN = re.compile(
    r"\b(?:vou|vamos|irei|iremos|me comprometo|comprometo-me|assumo|"
    r"envio|enviamos|preparo|prepararei|reviso|revisarei|valido|validarei|"
    r"entrego|entregarei|devo|deverá|devera|"
    r"(?:vai|deve|precisa)\s+(?:enviar|preparar|revisar|rever|validar|entregar|"
    r"organizar|agendar|compartilhar|concluir))\b",
    re.IGNORECASE,
)
_FIRST_PERSON_ACTION = re.compile(
    r"\b(?:vou|vamos|irei|iremos|me comprometo|comprometo-me|assumo|"
    r"envio|enviamos|preparo|prepararei|reviso|revisarei|valido|validarei|"
    r"entrego|entregarei|devo)\b",
    re.IGNORECASE,
)
_DUE_CONTEXT_PATTERN = re.compile(
    r"\b(?:até|ate|amanhã|amanha|na próxima semana|na proxima semana|"
    r"semana que vem|no dia|dia|segunda-feira|terça-feira|terca-feira|"
    r"quarta-feira|quinta-feira|sexta-feira|sábado|sabado|domingo)\b"
    r"[^,.!?;]{0,80}",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")
_WHITESPACE_PATTERN = re.compile(r"\s+")


class MinutesGeneratorProtocol(Protocol):
    """Contrato compartilhado com o worker da F6."""

    def generate(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> MinutesOut: ...


def _clean_utterance(text: str) -> str:
    return _WHITESPACE_PATTERN.sub(" ", text).strip()


def _ordered_segments(segments: list[SegmentOut]) -> list[SegmentOut]:
    return sorted(segments, key=lambda segment: (segment.seq_index, segment.start_sec, segment.id))


def _summary_from_segments(segments: list[SegmentOut]) -> str:
    """Seleciona trechos literais, favorecendo concisão e cobertura de falantes."""
    candidates: list[tuple[int, int, str, str]] = []
    seen_sentences: set[str] = set()

    for segment in _ordered_segments(segments):
        utterance = _clean_utterance(segment.text)
        if not utterance:
            continue
        sentences = [
            part.strip()
            for part in _SENTENCE_SPLIT_PATTERN.split(utterance)
            if part.strip()
        ]
        for sentence_index, sentence in enumerate(sentences):
            normalized = sentence.casefold()
            if normalized in seen_sentences:
                continue
            seen_sentences.add(normalized)
            candidates.append(
                (segment.seq_index, sentence_index, sentence, segment.speaker_key)
            )

    if not candidates:
        return ""

    selected: list[tuple[int, int, str, str]] = []
    covered_speakers: set[str] = set()
    remaining = list(candidates)
    while remaining and len(selected) < 3:
        best = min(
            remaining,
            key=lambda candidate: (
                0 if candidate[3] and candidate[3] not in covered_speakers else 1,
                abs(len(candidate[2]) - 140),
                candidate[0],
                candidate[1],
            ),
        )
        selected.append(best)
        if best[3]:
            covered_speakers.add(best[3])
        remaining.remove(best)

    selected.sort(key=lambda candidate: (candidate[0], candidate[1]))
    return " ".join(sentence for _, _, sentence, _ in selected)[:20_000]


def _explicit_owner(
    text: str,
    segment: SegmentOut,
    speakers: list[SpeakerOut],
) -> tuple[str | None, str]:
    speaker_by_key = {speaker.speaker_key: speaker for speaker in speakers}
    segment_speaker = speaker_by_key.get(segment.speaker_key)

    if _FIRST_PERSON_ACTION.search(text) and segment_speaker is not None:
        return segment_speaker.speaker_key, segment_speaker.display_name

    for speaker in speakers:
        candidate_names = {speaker.display_name, speaker.default_label}
        for name in sorted(
            (candidate for candidate in candidate_names if candidate),
            key=len,
            reverse=True,
        ):
            named_commitment = re.compile(
                rf"\b{re.escape(name)}\s+(?:vai|deve|precisa)\s+"
                r"(?:enviar|preparar|revisar|rever|validar|entregar|organizar|"
                r"agendar|compartilhar|concluir)\b",
                re.IGNORECASE,
            )
            explicit_responsibility = re.compile(
                rf"\bresponsável\s+(?:será|sera|é|e)\s+{re.escape(name)}\b",
                re.IGNORECASE,
            )
            if named_commitment.search(text) or explicit_responsibility.search(text):
                return speaker.speaker_key, speaker.display_name

    return None, DEFAULT_OWNER_LABEL


def _extract_due_context(text: str) -> str | None:
    match = _DUE_CONTEXT_PATTERN.search(text)
    if match is None:
        return None
    context = _clean_utterance(match.group(0)).strip(" ,:-")
    return context or None


class LocalExtractiveMinutesGenerator:
    """Gera uma ata determinística usando somente trechos existentes da transcrição."""

    def generate(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> MinutesOut:
        del meeting  # O cabeçalho é renderizado pelo exportador a partir dos metadados.

        topics_and_decisions: list[TopicDecisionItem] = []
        action_items: list[ActionItem] = []

        for segment in _ordered_segments(segments):
            utterance = _clean_utterance(segment.text)
            if not utterance or not segment.id:
                continue

            if _DECISION_PATTERN.search(utterance):
                topics_and_decisions.append(
                    TopicDecisionItem(text=utterance, evidence_segment_ids=[segment.id])
                )

            if _ACTION_PATTERN.search(utterance):
                owner_speaker_key, owner_label = _explicit_owner(utterance, segment, speakers)
                action_items.append(
                    ActionItem(
                        action=utterance,
                        owner_speaker_key=owner_speaker_key,
                        owner_label=owner_label,
                        due_context=_extract_due_context(utterance),
                        evidence_segment_ids=[segment.id],
                    )
                )

        return MinutesOut(
            provider=MinutesProvider.LOCAL_EXTRACTIVE,
            summary=_summary_from_segments(segments),
            topics_and_decisions=topics_and_decisions[:200],
            action_items=action_items[:200],
        )


class OpenAICompatibleMinutesGenerator:
    """Adaptador HTTP opt-in com validação estrita e fallback local."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.Client | None = None,
        fallback: MinutesGeneratorProtocol | None = None,
    ) -> None:
        self.settings = settings
        self.client = client
        self.fallback = fallback or LocalExtractiveMinutesGenerator()

    def _fallback(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> MinutesOut:
        return self.fallback.generate(meeting, speakers, segments)

    def _request_payload(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> dict[str, object]:
        context = {
            "meeting": meeting.model_dump(mode="json"),
            "speakers": [speaker.model_dump(mode="json") for speaker in speakers],
            "segments": [
                segment.model_dump(mode="json")
                for segment in _ordered_segments(segments)
            ],
        }
        return {
            "model": self.settings.llm_model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Gere uma ata em português brasileiro usando somente informações "
                        "explícitas no contexto. Não invente fatos, nomes, prazos, decisões ou "
                        "ações. Retorne JSON puro com summary, topics_and_decisions e "
                        "action_items. Cada item de decisão/ação deve conter "
                        "evidence_segment_ids não vazio, com IDs copiados da transcrição. "
                        "Ações incluem action, owner_speaker_key, owner_label, due_context e "
                        "evidence_segment_ids. Use listas vazias quando não houver evidência."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(context, ensure_ascii=False, separators=(",", ":")),
                },
            ],
        }

    def _parse_response(self, response_data: object, segments: list[SegmentOut]) -> MinutesOut:
        if not isinstance(response_data, dict):
            raise ValueError("Resposta da API não é um objeto JSON")
        choices = response_data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("Resposta da API sem choices válidas")
        message = choices[0].get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ValueError("Resposta da API sem conteúdo JSON")

        content = json.loads(message["content"])
        if not isinstance(content, dict):
            raise ValueError("Conteúdo da ata não é um objeto JSON")
        required_fields = {"summary", "topics_and_decisions", "action_items"}
        if set(content) != required_fields:
            raise ValueError("Campos inesperados ou ausentes na resposta da ata")

        minutes = MinutesOut.model_validate(
            {"provider": MinutesProvider.OPENAI_COMPATIBLE, **content}
        )
        valid_segment_ids = {segment.id for segment in segments if segment.id}
        items = [*minutes.topics_and_decisions, *minutes.action_items]
        for item in items:
            evidence_ids = item.evidence_segment_ids
            if not evidence_ids or any(
                evidence_id not in valid_segment_ids for evidence_id in evidence_ids
            ):
                raise ValueError("A ata contém evidência ausente ou desconhecida")
        return minutes

    def generate(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> MinutesOut:
        if not self.settings.is_llm_url_local() and not self.settings.allow_external_llm:
            logger.warning("External LLM is disabled; using local extractive minutes")
            return self._fallback(meeting, speakers, segments)

        if not self.settings.llm_model.strip():
            logger.warning("LLM model is not configured; using local extractive minutes")
            return self._fallback(meeting, speakers, segments)

        endpoint = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {self.settings.llm_api_key}"

        try:
            if self.client is None:
                with httpx.Client(timeout=self.settings.llm_timeout_sec) as client:
                    response = client.post(
                        endpoint,
                        json=self._request_payload(meeting, speakers, segments),
                        headers=headers,
                    )
            else:
                response = self.client.post(
                    endpoint,
                    json=self._request_payload(meeting, speakers, segments),
                    headers=headers,
                    timeout=self.settings.llm_timeout_sec,
                )
            response.raise_for_status()
            return self._parse_response(response.json(), segments)
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            logger.warning(
                "LLM minutes generation failed validation or request; "
                "using local extractive minutes"
            )
            return self._fallback(meeting, speakers, segments)


def create_minutes_generator(settings: Settings) -> MinutesGeneratorProtocol:
    """Constrói o provedor selecionado em configuração local."""
    if settings.minutes_provider == MinutesProvider.OPENAI_COMPATIBLE.value:
        return OpenAICompatibleMinutesGenerator(settings)
    return LocalExtractiveMinutesGenerator()
