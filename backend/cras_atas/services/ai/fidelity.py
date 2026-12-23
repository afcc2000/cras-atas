"""Validacao da resposta da IA (spec D4, plano 4.5, fatia A2, RF-08).

Funcao pura: nao abre arquivo, processo, rede nem banco. Qualquer regra reprovada
descarta a resposta **inteira** com `FidelityError` (um `ConnectorError` com codigo
`invalid_output`), que carrega so o codigo e o id da regra, nunca texto da reuniao ou
da resposta. As excecoes sao levantadas fora de qualquer `except`, para que nem
`__cause__` nem `__context__` arrastem o texto original.

Regras (ids do `spec-kit.yaml`, `prompt_and_validation_contract`):

- V1 schema fechado, nos limites atuais de `MinutesOut`;
- V2 todo item cita ao menos um apelido existente (`s1`, `s2`...);
- V3 responsavel e participante conhecido ou nome dito na evidencia; o unico outro
  valor aceito e "A definir". Chave e rotulo precisam apontar para a mesma pessoa;
- V4 prazo e trecho literal da evidencia, sem diferenca de caixa, acento e espaco;
- V5 numero, valor e data existem na evidencia do item; no resumo, na transcricao;
- V6 nome proprio existe na transcricao, no titulo ou nos participantes;
- V7 e-mail, URL e caminho recusados se nao estiverem na transcricao.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from cras_atas.schemas import (
    DEFAULT_OWNER_LABEL,
    ActionItem,
    AIStatus,
    MinutesOut,
    MinutesProvider,
    TopicDecisionItem,
)
from cras_atas.services.ai.contracts import ConnectorError

RULE_SCHEMA = "V1"
RULE_EVIDENCE = "V2"
RULE_OWNER = "V3"
RULE_DUE = "V4"
RULE_NUMBER = "V5"
RULE_PROPER_NAME = "V6"
RULE_CONTACT_OR_PATH = "V7"

RESPONSE_FIELDS = frozenset({"summary", "topics_and_decisions", "action_items"})
TOPIC_FIELDS = frozenset({"text", "evidence_segment_ids"})
ACTION_FIELDS = frozenset(
    {"action", "owner_speaker_key", "owner_label", "due_context", "evidence_segment_ids"}
)


class FidelityError(ConnectorError):
    """Resposta reprovada. So o codigo (`invalid_output`) e a regra (`V1`...`V7`)."""

    rule: str

    def __init__(self, rule: str) -> None:
        super().__init__(AIStatus.INVALID_OUTPUT)
        self.rule = rule


@dataclass(frozen=True, slots=True, repr=False)
class Participant:
    key: str
    names: tuple[str, ...]  # nome exibido e rotulo padrao

    def __repr__(self) -> str:  # nunca expor nomes
        return f"Participant(key={self.key!r}, names={len(self.names)})"


@dataclass(frozen=True, slots=True, repr=False)
class EvidenceContext:
    """O que a validacao precisa saber da reuniao. `repr` nao mostra texto."""

    title: str
    participants: tuple[Participant, ...]
    # apelido (`s1`) -> (id real do segmento, texto da fala)
    segments: Mapping[str, tuple[str, str]] = field(default_factory=dict)

    def __repr__(self) -> str:
        return (
            f"EvidenceContext(participants={len(self.participants)}, segments={len(self.segments)})"
        )

    @property
    def transcript(self) -> str:
        return "\n".join(text for _, text in self.segments.values())

    @property
    def participant_names(self) -> tuple[str, ...]:
        return tuple(name for person in self.participants for name in person.names if name)


# --- Normalizacao ------------------------------------------------------------------------

_SPACES = re.compile(r"\s+")


def fold(text: str) -> str:
    """Sem caixa, sem acento e com espacos colapsados."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _SPACES.sub(" ", stripped.casefold()).strip()


def _contains_words(haystack_folded: str, needle_folded: str) -> bool:
    """`needle` aparece em `haystack` comecando e terminando em fronteira de palavra."""
    if not needle_folded:
        return False
    pattern = rf"(?<!\w){re.escape(needle_folded)}(?!\w)"
    return re.search(pattern, haystack_folded) is not None


# --- V5: numeros -------------------------------------------------------------------------

_NUMBER_WORDS: Mapping[str, int] = {
    "zero": 0,
    "um": 1,
    "uma": 1,
    "dois": 2,
    "duas": 2,
    "tres": 3,
    "quatro": 4,
    "cinco": 5,
    "seis": 6,
    "sete": 7,
    "oito": 8,
    "nove": 9,
    "dez": 10,
    "onze": 11,
    "doze": 12,
    "treze": 13,
    "catorze": 14,
    "quatorze": 14,
    "quinze": 15,
    "dezesseis": 16,
    "dezasseis": 16,
    "dezessete": 17,
    "dezassete": 17,
    "dezoito": 18,
    "dezenove": 19,
    "dezanove": 19,
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "sessenta": 60,
    "setenta": 70,
    "oitenta": 80,
    "noventa": 90,
    "cem": 100,
}
_TENS = frozenset({20, 30, 40, 50, 60, 70, 80, 90})
_MULTIPLIERS: Mapping[str, int] = {"mil": 1_000, "milhao": 1_000_000, "milhoes": 1_000_000}
# "um"/"uma" sozinhos sao artigo ("um relatorio"); so contam antes de "mil"/"milhao".
_ARTICLES = frozenset({"um", "uma"})

_NUMBER_TOKEN = re.compile(r"\d[\d.,]*\d|\d|[a-z]+")
_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
_COMMA_DECIMAL = re.compile(r"\d+,\d+")
_DOT_DECIMAL = re.compile(r"\d+\.\d+")


def _digits_value(token: str) -> list[Decimal]:
    """Numero escrito com algarismos, no costume brasileiro (1.500,50)."""
    try:
        if _THOUSANDS.fullmatch(token):
            return [Decimal(token.replace(".", "").replace(",", "."))]
        if _COMMA_DECIMAL.fullmatch(token):
            return [Decimal(token.replace(",", "."))]
        if _DOT_DECIMAL.fullmatch(token) or token.isdigit():
            return [Decimal(token)]
    except InvalidOperation:  # pragma: no cover - os padroes acima so deixam digitos
        return []
    # Sequencia estranha (ex.: 1.2.3): cada parte conta como numero.
    return [Decimal(part) for part in re.split(r"[.,]", token) if part]


def extract_numbers(text: str, *, ignore: Iterable[str] = ()) -> set[Decimal]:
    """Valores numericos do texto. Algarismo e por extenso (zero a cem, mil, milhao).

    `%` e `R$` nao mudam o valor. `ignore` remove trechos antes (ex.: "Falante 2").
    """
    folded = fold(text)
    for phrase in ignore:
        phrase_folded = fold(phrase)
        if phrase_folded:
            folded = re.sub(rf"(?<!\w){re.escape(phrase_folded)}(?!\w)", " ", folded)
    tokens = _NUMBER_TOKEN.findall(folded)
    values: set[Decimal] = set()
    index = 0
    while index < len(tokens):
        token = tokens[index]
        following = tokens[index + 1] if index + 1 < len(tokens) else ""
        if token[0].isdigit():
            parts = _digits_value(token)
            index += 1
            if len(parts) == 1 and following in _MULTIPLIERS:
                parts = [parts[0] * _MULTIPLIERS[following]]
                index += 1
            values.update(parts)
            continue
        if token in _MULTIPLIERS:
            values.add(Decimal(_MULTIPLIERS[token]))
            index += 1
            continue
        if token in _NUMBER_WORDS:
            if token in _ARTICLES and following not in _MULTIPLIERS:
                index += 1
                continue
            value = _NUMBER_WORDS[token]
            index += 1
            if (
                value in _TENS
                and index + 1 < len(tokens)
                and tokens[index] == "e"
                and tokens[index + 1] in _NUMBER_WORDS
                and 1 <= _NUMBER_WORDS[tokens[index + 1]] <= 9
            ):
                value += _NUMBER_WORDS[tokens[index + 1]]
                index += 2
            if index < len(tokens) and tokens[index] in _MULTIPLIERS:
                value *= _MULTIPLIERS[tokens[index]]
                index += 1
            values.add(Decimal(value))
            continue
        index += 1
    return values


# --- V6: nomes proprios ------------------------------------------------------------------

_WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")
_SENTENCE_BREAK = re.compile(r"[.!?\u2026\n]")
# Palavras comuns que, no comeco da frase, vem com maiuscula antes de um nome.
_LEADING_WORDS = frozenset(
    {
        "a",
        "o",
        "as",
        "os",
        "um",
        "uma",
        "uns",
        "umas",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "em",
        "na",
        "no",
        "nas",
        "nos",
        "para",
        "pra",
        "pela",
        "pelo",
        "por",
        "com",
        "sem",
        "ao",
        "aos",
        "e",
        "mas",
        "ou",
        "segundo",
        "conforme",
        "quem",
        "que",
        "se",
        "ja",
    }
)


def _proper_name_candidates(text: str) -> list[str]:
    """Nomes do plano 4.5: palavra com maiuscula fora do comeco da frase, ou sequencia
    de duas ou mais. No comeco da frase, uma palavra sozinha escapa (limite do plano).
    """
    text = text.replace("R$", " ")
    runs: list[tuple[bool, list[str]]] = []  # (comeca frase, palavras maiusculas seguidas)
    previous_end = 0
    previous_capitalized = False
    for match in _WORD.finditer(text):
        gap = text[previous_end : match.start()]
        word = match.group(0)
        capitalized = word[0].isupper()
        if capitalized:
            if previous_capitalized and not gap.strip():
                runs[-1][1].append(word)
            else:
                starts = previous_end == 0 or _SENTENCE_BREAK.search(gap) is not None
                runs.append((starts, [word]))
        previous_capitalized = capitalized
        previous_end = match.end()

    candidates: list[str] = []
    for starts_sentence, run in runs:
        if starts_sentence and len(run) > 1 and fold(run[0]) in _LEADING_WORDS:
            # "A Lia": o artigo vem maiusculo por estar no comeco; o resto e o nome.
            run = run[1:]
            starts_sentence = False
        if len(run) == 1 and starts_sentence:
            continue  # palavra solta no comeco da frase escapa (plano 4.5)
        candidates.append(" ".join(run))
    return candidates


# --- V7: e-mail, URL e caminho -----------------------------------------------------------

_CONTACT_OR_PATH_PATTERNS = (
    re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    re.compile(r"(?:https?|ftp|file)://[^\s<>\"']+", re.IGNORECASE),
    re.compile(r"\bwww\.[^\s<>\"']+", re.IGNORECASE),
    re.compile(
        r"\b(?:[a-z0-9-]+\.)+(?:com|br|org|net|gov|edu|io|app|dev|info|invalid)\b"
        r"(?:/[^\s<>\"']*)?",
        re.IGNORECASE,
    ),
    re.compile(r"(?<![\w])[A-Za-z]:[\\/][^\s<>\"']*"),
    re.compile(r"\\\\[^\s<>\"']+"),
    re.compile(r"(?<![\w/])(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]*)+"),
    re.compile(r"%[A-Za-z_][A-Za-z0-9_()]*%"),
    re.compile(r"[\w.-]+(?:\\[\w.-]+)+"),
)
_TRAILING = ".,;:!?)]}>'\""


def find_contacts_and_paths(text: str) -> list[str]:
    found: list[str] = []
    for pattern in _CONTACT_OR_PATH_PATTERNS:
        for match in pattern.finditer(text):
            value = match.group(0).rstrip(_TRAILING)
            if value:
                found.append(value)
    return found


# --- Validacao ---------------------------------------------------------------------------

_INVALID = object()


def _load_json(raw: object) -> object:
    if not isinstance(raw, str):
        return _INVALID
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        return _INVALID


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _shape_ok(payload: object) -> bool:
    if not isinstance(payload, dict) or set(payload) != RESPONSE_FIELDS:
        return False
    topics = payload["topics_and_decisions"]
    actions = payload["action_items"]
    if not isinstance(payload["summary"], str):
        return False
    if not isinstance(topics, list) or not isinstance(actions, list):
        return False
    for topic in topics:
        if not isinstance(topic, dict) or set(topic) != TOPIC_FIELDS:
            return False
        if not isinstance(topic["text"], str) or not _is_str_list(topic["evidence_segment_ids"]):
            return False
    for action in actions:
        if not isinstance(action, dict) or set(action) != ACTION_FIELDS:
            return False
        if not isinstance(action["action"], str) or not isinstance(action["owner_label"], str):
            return False
        if action["owner_speaker_key"] is not None and not isinstance(
            action["owner_speaker_key"], str
        ):
            return False
        if action["due_context"] is not None and not isinstance(action["due_context"], str):
            return False
        if not _is_str_list(action["evidence_segment_ids"]):
            return False
    return True


def _build_model(payload: dict[str, object], provider: MinutesProvider) -> MinutesOut | None:
    try:
        return MinutesOut.model_validate({"provider": provider, **payload})
    except ValidationError:  # a mensagem do pydantic traz o valor recebido: descartar
        return None


def _evidence_texts(ids: Sequence[str], context: EvidenceContext) -> list[str]:
    return [context.segments[alias][1] for alias in ids]


def _owner_supported(item: ActionItem, context: EvidenceContext) -> bool:
    label = fold(item.owner_label)
    key = item.owner_speaker_key
    if label == fold(DEFAULT_OWNER_LABEL):
        return key is None
    if key is not None:
        person = next((p for p in context.participants if p.key == key), None)
        return person is not None and label in {fold(name) for name in person.names if name}
    if label in {fold(name) for name in context.participant_names}:
        return True
    # Nome dito nos trechos citados: precisa parecer nome (iniciais maiusculas).
    words = _WORD.findall(item.owner_label)
    connectors = {"de", "da", "do", "das", "dos", "e"}
    if not words or not all(w[0].isupper() or w in connectors for w in words):
        return False
    return any(
        _contains_words(fold(text), label)
        for text in _evidence_texts(item.evidence_segment_ids, context)
    )


def _due_supported(item: ActionItem, context: EvidenceContext) -> bool:
    if item.due_context is None:
        return True
    needle = fold(item.due_context).strip(" " + _TRAILING)
    if not needle:
        return False
    return any(
        _contains_words(fold(text), needle)
        for text in _evidence_texts(item.evidence_segment_ids, context)
    )


def _numbers_supported(texts: Iterable[str], haystack: str, context: EvidenceContext) -> bool:
    ignore = context.participant_names
    allowed = extract_numbers(haystack)
    return all(extract_numbers(text, ignore=ignore) <= allowed for text in texts if text)


def _all_texts(minutes: MinutesOut) -> list[str]:
    texts = [minutes.summary]
    texts.extend(topic.text for topic in minutes.topics_and_decisions)
    for action in minutes.action_items:
        texts.append(action.action)
        texts.append(action.owner_label)
        if action.due_context:
            texts.append(action.due_context)
    return texts


def validate_response(
    raw: object, context: EvidenceContext, *, provider: MinutesProvider
) -> MinutesOut:
    """Valida a resposta crua do conector e devolve a ata com os ids reais.

    Ordem das regras: V1, V2, V3, V4, V7, V5, V6 (V7 antes de V5/V6 porque caminho e
    endereco trazem numeros e maiusculas). Qualquer falha: `FidelityError`.
    """
    payload = _load_json(raw)
    if not isinstance(payload, dict) or not _shape_ok(payload):
        raise FidelityError(RULE_SCHEMA)
    minutes = _build_model(payload, provider)
    if minutes is None:
        raise FidelityError(RULE_SCHEMA)

    items: list[TopicDecisionItem | ActionItem] = [
        *minutes.topics_and_decisions,
        *minutes.action_items,
    ]

    # V2: todo item cita ao menos um apelido existente.
    for item in items:
        ids = item.evidence_segment_ids
        if not ids or any(alias not in context.segments for alias in ids):
            raise FidelityError(RULE_EVIDENCE)

    # V3: responsavel, com chave e rotulo da mesma pessoa.
    for action in minutes.action_items:
        if not _owner_supported(action, context):
            raise FidelityError(RULE_OWNER)

    # V4: prazo literal da evidencia.
    for action in minutes.action_items:
        if not _due_supported(action, context):
            raise FidelityError(RULE_DUE)

    # V7: e-mail, URL e caminho so se estiverem na transcricao.
    transcript_folded = context.transcript.casefold()
    for text in _all_texts(minutes):
        for value in find_contacts_and_paths(text):
            if value.casefold() not in transcript_folded:
                raise FidelityError(RULE_CONTACT_OR_PATH)

    # V5: numeros do item na evidencia do item; do resumo, na transcricao.
    if not _numbers_supported([minutes.summary], context.transcript, context):
        raise FidelityError(RULE_NUMBER)
    for topic in minutes.topics_and_decisions:
        evidence = "\n".join(_evidence_texts(topic.evidence_segment_ids, context))
        if not _numbers_supported([topic.text], evidence, context):
            raise FidelityError(RULE_NUMBER)
    for action in minutes.action_items:
        evidence = "\n".join(_evidence_texts(action.evidence_segment_ids, context))
        if not _numbers_supported([action.action, action.due_context or ""], evidence, context):
            raise FidelityError(RULE_NUMBER)

    # V6: nomes proprios na transcricao, no titulo ou nos participantes.
    names_haystack = fold(
        "\n".join([context.transcript, context.title, *context.participant_names])
    )
    name_fields = [minutes.summary, *(topic.text for topic in minutes.topics_and_decisions)]
    for action in minutes.action_items:
        name_fields.append(action.action)
        if action.due_context:
            name_fields.append(action.due_context)
    for text in name_fields:
        for name in _proper_name_candidates(text):
            if not _contains_words(names_haystack, fold(name)):
                raise FidelityError(RULE_PROPER_NAME)

    return _with_real_ids(minutes, context, provider)


def _real_ids(aliases: Sequence[str], context: EvidenceContext) -> list[str]:
    seen: dict[str, None] = {}
    for alias in aliases:
        seen.setdefault(context.segments[alias][0], None)
    return list(seen)


def _with_real_ids(
    minutes: MinutesOut, context: EvidenceContext, provider: MinutesProvider
) -> MinutesOut:
    return MinutesOut(
        provider=provider,
        summary=minutes.summary,
        topics_and_decisions=[
            TopicDecisionItem(
                text=topic.text, evidence_segment_ids=_real_ids(topic.evidence_segment_ids, context)
            )
            for topic in minutes.topics_and_decisions
        ],
        action_items=[
            ActionItem(
                action=action.action,
                owner_speaker_key=action.owner_speaker_key,
                owner_label=action.owner_label,
                due_context=(action.due_context or "").strip() or None,
                evidence_segment_ids=_real_ids(action.evidence_segment_ids, context),
            )
            for action in minutes.action_items
        ],
    )
