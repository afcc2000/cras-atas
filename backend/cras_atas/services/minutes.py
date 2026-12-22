"""Geração local e adaptador OpenAI-compatible para atas de reunião."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Literal, Protocol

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

# --- Marcadores explícitos (RF-01 · #28) -------------------------------------------------------

_DECISION_PATTERN = re.compile(
    r"\b(?:fica decidido|ficou decidido|decidimos|decidiu-se|foi decidido|acordamos|"
    r"foi acordado|ficou acordado|aprovamos|foi aprovad[oa]|ficou aprovad[oa]|"
    r"est[aá] aprovad[oa]|combinamos|ficou combinado|fica combinado|definimos|"
    r"foi definid[oa]|ficou definid[oa]|deliberamos|foi deliberad[oa]|fechamos que|"
    r"optamos por)\b",
    re.IGNORECASE,
)

# Verbos acionáveis de entrega. Condução de reunião (começar, iniciar, encerrar) fica de fora.
_ACTIONABLE_VERBS = (
    r"enviar|mandar|preparar|revisar|rever|validar|entregar|organizar|agendar|"
    r"compartilhar|concluir|atualizar|publicar|levantar|contratar|pagar|avisar|"
    r"confirmar|documentar|criar|ajustar|corrigir|apresentar|alinhar|negociar|"
    r"solicitar|emitir|fechar\s+(?:(?:o|a|os|as)\s+)?"
    r"(?:contrato|proposta|or[cç]amento|pedido)s?"
)
_CLITIC_OR_ADVERB = r"(?:(?:me|te|lhe|lhes|já|ja|logo|também|tambem)\s+)?"
_ACTION_AUX_PATTERN = re.compile(
    r"\b(?:vou|irei|devo|preciso|precisa|vai|deve|ir[aá]|iremos|vamos)\s+"
    + _CLITIC_OR_ADVERB
    + rf"(?P<verb>{_ACTIONABLE_VERBS})\b",
    re.IGNORECASE,
)
_RESPONSIBILITY_PATTERN = re.compile(
    r"\b(?:fico|fica|ficou|ficar[aá]|estou|est[aá])\s+respons[aá]vel\s+"
    r"(?P<rest>(?:por|pel[oa]s?)\s+.+)",
    re.IGNORECASE,
)
_COMMITMENT_PATTERN = re.compile(
    r"\b(?:me\s+comprometo|comprometo-me)\b\s*(?P<rest>.*)",
    re.IGNORECASE,
)
_ASSUME_PATTERN = re.compile(r"\bassumo\b\s*(?P<rest>.*)", re.IGNORECASE)
_NAMED_RESPONSIBLE_PATTERN = re.compile(
    r"\brespons[aá]vel\s+(?:ser[aá]|[eé])\b", re.IGNORECASE
)
# Compromisso direto em 1ª pessoa do singular; ignora o substantivo ("o envio", "do preparo").
_DIRECT_ACTION_INFINITIVES = {
    "envio": "enviar",
    "enviarei": "enviar",
    "preparo": "preparar",
    "prepararei": "preparar",
    "reviso": "revisar",
    "revisarei": "revisar",
    "valido": "validar",
    "validarei": "validar",
    "entrego": "entregar",
    "entregarei": "entregar",
    "agendo": "agendar",
    "agendarei": "agendar",
    "compartilho": "compartilhar",
    "compartilharei": "compartilhar",
}
_DIRECT_ACTION_PATTERN = re.compile(
    r"(?<!\bo )(?<!\bdo )(?<!\bno )(?<!\bum )(?<!\bseu )(?<!\bmeu )"
    r"\b(?:" + "|".join(_DIRECT_ACTION_INFINITIVES) + r")\b",
    re.IGNORECASE,
)
_ACTION_PATTERN = re.compile(
    "|".join(
        pattern.pattern
        for pattern in (
            _RESPONSIBILITY_PATTERN,
            _COMMITMENT_PATTERN,
            _ASSUME_PATTERN,
            _NAMED_RESPONSIBLE_PATTERN,
            _ACTION_AUX_PATTERN,
            _DIRECT_ACTION_PATTERN,
        )
    ).replace("?P<rest>", "?:").replace("?P<verb>", "?:"),
    re.IGNORECASE,
)
# Compromisso em 1ª pessoa do singular: atribui ao falante do segmento. `vamos` fica de fora
# para não atribuir ação coletiva a uma única pessoa sem evidência.
_FIRST_PERSON_ACTION = re.compile(
    r"\b(?:eu\s+)?(?:fico|estou)\s+respons[aá]vel\b|"
    r"\b(?:vou|irei|me\s+comprometo|comprometo-me|assumo|devo|preciso)\b|"
    + _DIRECT_ACTION_PATTERN.pattern,
    re.IGNORECASE,
)

# --- Aberturas, saudações e condução de reunião ------------------------------------------------

_PHATIC_PREFIX_PATTERN = re.compile(
    r"^(?:(?:ol[aá]|oi|bom dia|boa tarde|boa noite|pessoal|gente|(?:muito\s+)?obrigad[oa]s?|"
    r"valeu|tudo bem|certo|perfeito|[oó]timo|ent[aã]o|beleza|ok|concordo|combinado|sim)\b"
    r"(?:\s+(?:a\s+)?tod[oa]s\b)?[\s,!.:;-]*)+",
    re.IGNORECASE,
)
_MEETING_CONDUCT_PATTERN = re.compile(
    r"^(?:(?:vamos|podemos|vou|irei|iremos|quero)\s+(?:come[cç]ar|iniciar|abrir|"
    r"dar\s+in[ií]cio|encerrar|finalizar|terminar|passar|l[aá])\b|"
    r"(?:encerramos|finalizamos|terminamos)\b|passando\s+(?:para|ao)\b|"
    r"(?:a\s+)?reuni[aã]o\s+(?:est[aá]\s+)?(?:encerrada|aberta|iniciada)\b)",
    re.IGNORECASE,
)
_THANKS_PATTERN = re.compile(
    r"^(?:muito\s+)?obrigad[oa]s?(?:\s+(?:a\s+)?tod[oa]s)?"
    r"(?:\s+(?:pel[oa]s?|por)\s+[^.!?]*)?[\s.!?]*$",
    re.IGNORECASE,
)
_COLLECTIVE_AGENDA_PATTERN = re.compile(r"^(?:vamos|podemos)\s+\w+", re.IGNORECASE)

# --- Resumo em 3ª pessoa ------------------------------------------------------------------------

_FIRST_PERSON_PATTERN = re.compile(
    r"\b(?:eu|me|mim|comigo|meu|minha|meus|minhas|n[oó]s|nosso|nossa|nossos|nossas|conosco|"
    r"a\s+gente|fico|vou|acho|acredito|estou|preciso|precisamos|vamos|podemos|devemos|temos|"
    r"decidimos|aprovamos|combinamos|acordamos|definimos|deliberamos|fechamos|optamos|"
    r"concordo|sugiro|assumo|comprometo|comprometo-me|revisei|irei|iremos|devo)\b|"
    + _DIRECT_ACTION_PATTERN.pattern,
    re.IGNORECASE,
)
_POSSESSIVE_THIRD_PERSON = {"meu": "seu", "minha": "sua", "meus": "seus", "minhas": "suas"}
_POSSESSIVE_PATTERN = re.compile(r"\b(?:meu|minha|meus|minhas)\b", re.IGNORECASE)
_DECISION_IMPERSONAL: tuple[tuple[str, str], ...] = (
    ("decid", "Ficou decidido"),
    ("acord", "Ficou acordado"),
    ("fechamos", "Ficou acordado"),
    ("aprov", "Ficou aprovado"),
    ("combin", "Ficou combinado"),
    ("defin", "Ficou definido"),
    ("deliber", "Ficou deliberado"),
    ("optamos", "Optou-se"),
)
_COLLECTIVE_FUTURE_PREFIX = re.compile(
    r"^que\s+(?:n[oó]s\s+)?(?:vamos|iremos|a\s+gente\s+vai)\s+", re.IGNORECASE
)
_INFINITIVE_START = re.compile(r"^[^\W\d_]+(?:ar|er|ir|or)\b", re.IGNORECASE)
_OPINION_PREFIX = re.compile(
    r"^(?:eu\s+)?(?:acho|acredito|penso|creio)\s+que\s+", re.IGNORECASE
)

_DUE_CONTEXT_PATTERN = re.compile(
    r"\b(?:até|ate|amanhã|amanha|na próxima semana|na proxima semana|"
    r"semana que vem|no dia|dia\s+\d{1,2}|"
    r"(?:na\s+)?(?:pr[oó]xima\s+)?(?:segunda|terça|terca|quarta|quinta|sexta)-feira|"
    r"(?:no\s+)?(?:pr[oó]ximo\s+)?(?:sábado|sabado|domingo))\b"
    r"[^,.!?;]{0,80}",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")
_CLAUSE_SPLIT_PATTERN = re.compile(r";\s+")
_WHITESPACE_PATTERN = re.compile(r"\s+")
_TRAILING_PUNCTUATION = " ,.;:!?-)"

SentenceKind = Literal["phatic", "decision", "action", "info"]


class MinutesGeneratorProtocol(Protocol):
    """Contrato compartilhado com o worker da F6."""

    def generate(
        self,
        meeting: MeetingSummaryOut,
        speakers: list[SpeakerOut],
        segments: list[SegmentOut],
    ) -> MinutesOut: ...


@dataclass(frozen=True)
class _Sentence:
    """Frase de um segmento, preservando o `segment.id` de origem (evidência real)."""

    segment: SegmentOut
    index: int
    text: str


@dataclass(frozen=True)
class _Classified:
    sentence: _Sentence
    kind: SentenceKind
    action: ActionItem | None = None


def _clean_utterance(text: str) -> str:
    return _WHITESPACE_PATTERN.sub(" ", text).strip()


def _ordered_segments(segments: list[SegmentOut]) -> list[SegmentOut]:
    return sorted(segments, key=lambda segment: (segment.seq_index, segment.start_sec, segment.id))


def _split_sentences(utterance: str) -> list[str]:
    """Quebra em pontuação terminal e em `;` que separa cláusulas com >= 3 palavras."""
    sentences: list[str] = []
    for part in _SENTENCE_SPLIT_PATTERN.split(utterance):
        part = part.strip()
        if not part:
            continue
        clauses = [clause.strip() for clause in _CLAUSE_SPLIT_PATTERN.split(part)]
        if len(clauses) > 1 and all(len(clause.split()) >= 3 for clause in clauses):
            sentences.extend(clause for clause in clauses if clause)
        else:
            sentences.append(part)
    return sentences


def _sentences(segments: list[SegmentOut]) -> list[_Sentence]:
    result: list[_Sentence] = []
    for segment in _ordered_segments(segments):
        utterance = _clean_utterance(segment.text)
        if not utterance:
            continue
        for index, text in enumerate(_split_sentences(utterance)):
            result.append(_Sentence(segment=segment, index=index, text=text))
    return result


def _strip_phatic_prefix(text: str) -> str:
    match = _PHATIC_PREFIX_PATTERN.match(text)
    return text[match.end():] if match else text


def _is_opening_or_meta(text: str) -> bool:
    """Saudação, abertura, encerramento ou condução de reunião sem entregável."""
    if _RESPONSIBILITY_PATTERN.search(text) or _COMMITMENT_PATTERN.search(text):
        return False
    remainder = _strip_phatic_prefix(text)
    if not remainder.strip(_TRAILING_PUNCTUATION):
        return True
    if _MEETING_CONDUCT_PATTERN.match(remainder) or _THANKS_PATTERN.match(text):
        return True
    # "Bom dia, vamos revisar o cronograma." é pauta da abertura, não compromisso com prazo.
    return (
        remainder != text
        and _COLLECTIVE_AGENDA_PATTERN.match(remainder) is not None
        and _extract_due_context(remainder) is None
    )


def _is_first_person(text: str) -> bool:
    return _FIRST_PERSON_PATTERN.search(text) is not None


def _as_clause(text: str) -> str:
    text = text.strip().rstrip(" ,;:-")
    if not text:
        return ""
    if text[-1] not in ".!?":
        text += "."
    return text[0].upper() + text[1:]


def _third_person_possessives(text: str) -> str:
    return _POSSESSIVE_PATTERN.sub(
        lambda match: _POSSESSIVE_THIRD_PERSON[match.group(0).casefold()], text
    )


def _speaker_name(segment: SegmentOut, speakers_by_key: dict[str, SpeakerOut]) -> str | None:
    speaker = speakers_by_key.get(segment.speaker_key)
    if speaker is not None and speaker.display_name:
        return speaker.display_name
    return segment.speaker_name or None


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
            escaped = re.escape(name)
            named_commitment = re.compile(
                rf"(?<!\w){escaped}\s+(?:"
                r"(?:fica|ficou|ficar[aá]|est[aá])\s+respons[aá]vel|assume|"
                r"(?:vai|deve|precisa|ir[aá])\s+"
                + _CLITIC_OR_ADVERB
                + rf"(?:{_ACTIONABLE_VERBS}))\b",
                re.IGNORECASE,
            )
            explicit_responsibility = re.compile(
                rf"\brespons[aá]vel\s+(?:ser[aá]|[eé])\s+(?:(?:o|a)\s+)?{escaped}(?!\w)",
                re.IGNORECASE,
            )
            if named_commitment.search(text) or explicit_responsibility.search(text):
                return speaker.speaker_key, speaker.display_name

    return None, DEFAULT_OWNER_LABEL


def _extract_due_context(text: str) -> str | None:
    match = _DUE_CONTEXT_PATTERN.search(text)
    if match is None:
        return None
    context = _clean_utterance(match.group(0)).strip(_TRAILING_PUNCTUATION)
    return context or None


def _decision_clause(text: str) -> str | None:
    """Reescreve a decisão em voz impessoal, sem alterar o objeto factual."""
    body = _strip_phatic_prefix(text)
    if not _is_first_person(body):
        return _as_clause(body)

    match = _DECISION_PATTERN.search(body)
    if match is None:
        return None
    marker = match.group(0).casefold()
    prefix = next(
        (impersonal for stem, impersonal in _DECISION_IMPERSONAL if stem in marker),
        "Ficou decidido",
    )
    rest = body[match.end():].strip(_TRAILING_PUNCTUATION)
    if marker.endswith(" que"):
        rest = f"que {rest}"
    elif marker.endswith(" por"):
        rest = f"por {rest}"
    rest = rest.strip(_TRAILING_PUNCTUATION)
    if not rest:
        return None

    rest, collective = _COLLECTIVE_FUTURE_PREFIX.subn("", rest)
    rest = _third_person_possessives(rest)
    if not rest or _is_first_person(rest):
        return None
    lowered = rest.casefold()
    if collective or lowered.startswith(("que ", "por ")) or _INFINITIVE_START.match(rest):
        return _as_clause(f"{prefix} {rest}")
    return _as_clause(f"{prefix}: {rest}")


def _action_clause(text: str, item: ActionItem) -> str | None:
    """Resume o encaminhamento citando o responsável em 3ª pessoa (`display_name`)."""
    body = _strip_phatic_prefix(text)
    if not _is_first_person(body):
        return _as_clause(body)

    has_owner = item.owner_speaker_key is not None
    owner = item.owner_label
    task: str | None = None
    phrase: str | None = None

    if match := _RESPONSIBILITY_PATTERN.search(body):
        rest = match.group("rest").strip(_TRAILING_PUNCTUATION)
        phrase = f"ficou responsável {rest}"
        if rest.casefold().startswith("por "):
            task = rest[4:]
    elif match := _ACTION_AUX_PATTERN.search(body):
        task = body[match.start("verb"):]
    elif match := _DIRECT_ACTION_PATTERN.search(body):
        infinitive = _DIRECT_ACTION_INFINITIVES[match.group(0).casefold()]
        task = f"{infinitive}{body[match.end():]}"
    elif match := _COMMITMENT_PATTERN.search(body):
        phrase = f"se comprometeu {match.group('rest')}"
    elif match := _ASSUME_PATTERN.search(body):
        phrase = f"assumiu {match.group('rest')}"

    if task is not None:
        task = _third_person_possessives(task.strip(_TRAILING_PUNCTUATION))
        if not task or _is_first_person(task):
            return None
        if not has_owner:
            return _as_clause(f"Foi definido encaminhamento para {task}")
        if phrase is None:
            phrase = f"ficou responsável por {task}"

    if phrase is None or not has_owner:
        return None
    phrase = _third_person_possessives(phrase.strip(_TRAILING_PUNCTUATION))
    if _is_first_person(phrase):
        return None
    return _as_clause(f"{owner} {phrase}")


def _context_clause(sentence: _Sentence, speakers_by_key: dict[str, SpeakerOut]) -> str | None:
    """Contexto substantivo: literal se já em 3ª pessoa; senão atribuído ao falante."""
    body = _strip_phatic_prefix(sentence.text)
    if not _is_first_person(body):
        return _as_clause(body)
    speaker = _speaker_name(sentence.segment, speakers_by_key)
    match = _OPINION_PREFIX.match(body)
    if speaker is None or match is None:
        return None
    rest = _third_person_possessives(body[match.end():].strip(_TRAILING_PUNCTUATION))
    if not rest or _is_first_person(rest):
        return None
    return _as_clause(f"{speaker} registrou que {rest}")


def _select_literal(candidates: list[_Sentence]) -> str:
    """Seleciona até 3 frases literais em 3ª pessoa, favorecendo concisão e falantes."""
    selected: list[_Sentence] = []
    covered_speakers: set[str] = set()
    remaining = list(candidates)
    while remaining and len(selected) < 3:
        best = min(
            remaining,
            key=lambda candidate: (
                0
                if candidate.segment.speaker_key
                and candidate.segment.speaker_key not in covered_speakers
                else 1,
                abs(len(candidate.text) - 140),
                candidate.segment.seq_index,
                candidate.index,
            ),
        )
        selected.append(best)
        if best.segment.speaker_key:
            covered_speakers.add(best.segment.speaker_key)
        remaining.remove(best)

    selected.sort(key=lambda candidate: (candidate.segment.seq_index, candidate.index))
    return " ".join(_as_clause(_strip_phatic_prefix(item.text)) for item in selected)


def _participants_fallback(
    classified: list[_Classified], speakers_by_key: dict[str, SpeakerOut]
) -> str:
    names: list[str] = []
    for item in classified:
        name = _speaker_name(item.sentence.segment, speakers_by_key)
        if name and name not in names:
            names.append(name)
    absence = "nenhuma decisão ou ação explícita foi registrada na transcrição."
    if not names:
        return _as_clause(absence)
    joined = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} e {names[-1]}"
    return f"Reunião com participação de {joined}; {absence}"


def _counts_fallback(decisions: int, actions: int) -> str:
    parts: list[str] = []
    if decisions:
        parts.append(f"{decisions} {'decisão' if decisions == 1 else 'decisões'}")
    if actions:
        parts.append(f"{actions} {'ação' if actions == 1 else 'ações'}")
    return f"A transcrição registra {' e '.join(parts)}."


def _dedupe(clauses: list[str | None]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for clause in clauses:
        if not clause:
            continue
        key = clause.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(clause)
    return result


def _build_third_person_summary(
    classified: list[_Classified], speakers: list[SpeakerOut]
) -> str:
    """Resumo executivo em 3ª pessoa, montado só com frases e itens reais da transcrição."""
    if not classified:
        return ""
    speakers_by_key = {speaker.speaker_key: speaker for speaker in speakers}
    info = [item.sentence for item in classified if item.kind == "info"]
    decisions = [item for item in classified if item.kind == "decision"]
    actions = [item for item in classified if item.kind == "action"]

    if not decisions and not actions:
        if info and not any(_is_first_person(sentence.text) for sentence in info):
            return _select_literal(info)[:20_000]
        clauses = _dedupe([_context_clause(sentence, speakers_by_key) for sentence in info])
        if clauses:
            return " ".join(clauses[:3])[:20_000]
        return _participants_fallback(classified, speakers_by_key)[:20_000]

    lead = next(
        (
            _as_clause(_strip_phatic_prefix(sentence.text))
            for sentence in info
            if not _is_first_person(sentence.text)
        ),
        None,
    )
    decision_clauses = _dedupe([_decision_clause(item.sentence.text) for item in decisions])
    action_clauses = _dedupe(
        [
            _action_clause(item.sentence.text, item.action)
            for item in actions
            if item.action is not None
        ]
    )
    parts = _dedupe([lead, *decision_clauses[:3], *action_clauses[:3]])
    if not decision_clauses and not action_clauses:
        parts.append(_counts_fallback(len(decisions), len(actions)))
    return " ".join(parts)[:20_000]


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
        classified: list[_Classified] = []
        seen_decisions: set[str] = set()
        seen_actions: set[str] = set()

        for sentence in _sentences(segments):
            text = sentence.text
            segment_id = sentence.segment.id
            key = text.casefold()

            # Exclusividade por frase: decisão tem precedência e nunca vira ação.
            if _DECISION_PATTERN.search(text):
                if segment_id and key not in seen_decisions:
                    seen_decisions.add(key)
                    topics_and_decisions.append(
                        TopicDecisionItem(text=text, evidence_segment_ids=[segment_id])
                    )
                classified.append(_Classified(sentence, "decision"))
                continue

            if _is_opening_or_meta(text):
                classified.append(_Classified(sentence, "phatic"))
                continue

            if _ACTION_PATTERN.search(text):
                owner_speaker_key, owner_label = _explicit_owner(
                    text, sentence.segment, speakers
                )
                item = ActionItem(
                    action=text,
                    owner_speaker_key=owner_speaker_key,
                    owner_label=owner_label,
                    due_context=_extract_due_context(text),
                    evidence_segment_ids=[segment_id] if segment_id else [],
                )
                if segment_id and key not in seen_actions:
                    seen_actions.add(key)
                    action_items.append(item)
                classified.append(_Classified(sentence, "action", item))
                continue

            classified.append(_Classified(sentence, "info"))

        return MinutesOut(
            provider=MinutesProvider.LOCAL_EXTRACTIVE,
            summary=_build_third_person_summary(classified, speakers),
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
            "meeting": meeting.model_dump(mode="json", exclude={"result_unseen"}),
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
