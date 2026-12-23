"""Validacao da resposta da IA (spec D4, plano 4.5, fatia A2, RF-08).

Funcao pura: nao abre arquivo, processo, rede nem banco. Qualquer regra reprovada
descarta a resposta **inteira** com `FidelityError` (um `ConnectorError` com codigo
`invalid_output`), que carrega so o codigo e o id da regra, nunca texto da reuniao ou
da resposta. As excecoes sao levantadas fora de qualquer `except`, para que nem
`__cause__` nem `__context__` arrastem o texto original.

Regras (ids do `spec-kit.yaml`, `prompt_and_validation_contract`):

- V1 schema fechado, nos limites atuais de `MinutesOut`, e resumo com ao menos uma letra
  (listas vazias continuam validas);
- V2 todo item cita ao menos um apelido existente (`s1`, `s2`...);
- V3 responsavel e participante conhecido ou nome dito na evidencia; o unico outro
  valor aceito e "A definir". Chave e rotulo precisam apontar para a mesma pessoa;
- V4 prazo e trecho literal da evidencia, sem diferenca de caixa, acento e espaco;
- V5 numero, valor e data existem na evidencia do item; no resumo, na transcricao. Os
  numeros saem fala por fala, com a regra de extenso do Arquiteto (secao V5 abaixo);
- V6 nome proprio existe na transcricao, no titulo ou nos participantes; o ponto de
  `sr`, `sra`, `srs`, `sras`, `dr`, `dra`, `prof`, `profa` nao encerra frase;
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


_WORD_CHAR = re.compile(r"\w")
_NON_WORD_CHAR = re.compile(r"\W")


def _contains_words(haystack_folded: str, needle_folded: str) -> bool:
    """`needle` aparece em `haystack` comecando e terminando em fronteira de palavra.

    `str.find` em laco, sem regex sobre o texto todo. Depois de uma ocorrencia sem
    fronteira, pula o resto da palavra: nenhum comeco dentro dela teria fronteira antes
    (custo do review I4).
    """
    if not needle_folded:
        return False
    size = len(needle_folded)
    position = haystack_folded.find(needle_folded)
    while position != -1:
        before = haystack_folded[position - 1 : position]
        after = haystack_folded[position + size : position + size + 1]
        if not _WORD_CHAR.match(before) and not _WORD_CHAR.match(after):
            return True
        word_end = _NON_WORD_CHAR.search(haystack_folded, position + 1)
        if word_end is None:
            return False
        position = haystack_folded.find(needle_folded, word_end.start())
    return False


# --- V5: numeros -------------------------------------------------------------------------
#
# Regra do Arquiteto (PR #116, decisao sobre a A2), igual para resposta e transcricao:
# 1. palavras: zero a dezenove, dezenas, cem, cento, duzentos(as) a novecentos(as), mil,
#    milhao(oes), bilhao(oes);
# 2. grupo de 1 a 999: centena + e + dezena + e + unidade, qualquer parte ausente; `cem`
#    nao se compoe com o que vem depois dentro do grupo; dezena so com unidade de 1 a 9;
# 3. numero completo: grupos em escala decrescente, com `e` opcional entre eles; o
#    multiplicador pertence ao grupo antes dele ("entre mil e dois mil" sao dois numeros);
# 4. algarismo com multiplicador compoe ("3 mil e 800"); no fim, o algarismo precisa do
#    `e` e vai de 1 a 999;
# 5. `e meio` logo depois de milhao/bilhao soma metade da escala;
# 6. numero composto vale so pelo total;
# 7. so espaco une as partes: pontuacao, quebra de linha e troca de fala separam;
# 8. `cento` depois de `por` e porcentagem e nao conta;
# 9. `um`/`uma` sozinhos sao artigo; contam dentro de composto ou antes de multiplicador.

_UNITS: Mapping[str, int] = {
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
}
_TENS: Mapping[str, int] = {
    "vinte": 20,
    "trinta": 30,
    "quarenta": 40,
    "cinquenta": 50,
    "sessenta": 60,
    "setenta": 70,
    "oitenta": 80,
    "noventa": 90,
}
# Centenas que se compoem ("cento e dez"). `cem` fica fora: nao se compoe dentro do grupo.
_HUNDREDS: Mapping[str, int] = {
    "cento": 100,
    "duzentos": 200,
    "duzentas": 200,
    "trezentos": 300,
    "trezentas": 300,
    "quatrocentos": 400,
    "quatrocentas": 400,
    "quinhentos": 500,
    "quinhentas": 500,
    "seiscentos": 600,
    "seiscentas": 600,
    "setecentos": 700,
    "setecentas": 700,
    "oitocentos": 800,
    "oitocentas": 800,
    "novecentos": 900,
    "novecentas": 900,
}
_CEM = "cem"
_SCALES: Mapping[str, int] = {
    "mil": 1_000,
    "milhao": 1_000_000,
    "milhoes": 1_000_000,
    "bilhao": 1_000_000_000,
    "bilhoes": 1_000_000_000,
}
_HALF_SCALES = frozenset({1_000_000, 1_000_000_000})  # "um milhao e meio"
_ARTICLES = frozenset({"um", "uma"})
_NUMBER_START = frozenset({*_UNITS, *_TENS, *_HUNDREDS, _CEM, *_SCALES})

_NUMBER_TOKEN = re.compile(r"\d[\d.,]*\d|\d|[a-z]+")
# "é" (verbo) vira "e" sem acento: antes de normalizar, ele passa a separar numeros.
_VERB_E = re.compile(r"(?<!\w)[\u00e9\u00c9](?!\w)")
_BREAK = " ; "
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


# Token: (texto normalizado, unido ao anterior so por espaco).
_Token = tuple[str, bool]


@dataclass(frozen=True, slots=True)
class _Group:
    coefficient: Decimal
    scale: int
    end: int
    kind: str  # "words", "digits" ou "bare" (multiplicador sozinho: "mil")


def _linked(tokens: Sequence[_Token], index: int) -> bool:
    """`tokens[index]` e um `e` unido por espaco ao anterior e ao seguinte."""
    return index + 1 < len(tokens) and tokens[index] == ("e", True) and tokens[index + 1][1]


def _word_group(tokens: Sequence[_Token], start: int) -> tuple[int, int] | None:
    """Grupo de 0 a 999 por extenso que comeca em `start`: (valor, indice seguinte)."""
    word = tokens[start][0]
    if word == _CEM:
        return 100, start + 1
    value = 0
    index = start
    if word in _HUNDREDS:
        value = _HUNDREDS[word]
        index += 1
        if not _linked(tokens, index):
            return value, index
        following = tokens[index + 1][0]
        if following in _TENS or _UNITS.get(following, 0) >= 1:
            index += 1
            word = following
        else:
            return value, index
    if word in _TENS:
        value += _TENS[word]
        index += 1
        if _linked(tokens, index) and 1 <= _UNITS.get(tokens[index + 1][0], 0) <= 9:
            value += _UNITS[tokens[index + 1][0]]
            index += 2
        return value, index
    if word in _UNITS:
        return value + _UNITS[word], index + 1
    return None


def _group(tokens: Sequence[_Token], start: int) -> _Group | None:
    word = tokens[start][0]
    if word in _SCALES:
        return _Group(Decimal(1), _SCALES[word], start + 1, "bare")
    if word[0].isdigit():
        parts = _digits_value(word)
        if len(parts) != 1:
            return None
        coefficient, end, kind = parts[0], start + 1, "digits"
    else:
        parsed = _word_group(tokens, start)
        if parsed is None:
            return None
        coefficient, end, kind = Decimal(parsed[0]), parsed[1], "words"
    scale = 1
    if end < len(tokens) and tokens[end][1] and tokens[end][0] in _SCALES:
        scale = _SCALES[tokens[end][0]]
        end += 1
    return _Group(coefficient, scale, end, kind)


def _is_small_integer(value: Decimal) -> bool:
    return 1 <= value <= 999 and value == value.to_integral_value()


def _number_at(tokens: Sequence[_Token], start: int) -> tuple[list[Decimal], int]:
    """Um numero completo a partir de `start`: (valores, indice seguinte > start)."""
    word = tokens[start][0]
    if word[0].isdigit() and len(_digits_value(word)) != 1:
        # Sequencia estranha (ex.: 1.2.3): cada parte conta e nada se compoe.
        return _digits_value(word), start + 1
    first = _group(tokens, start)
    if first is None:
        return [], start + 1
    if first.kind == "words" and first.scale == 1 and first.end == start + 1 and word in _ARTICLES:
        return [], start + 1  # "um relatorio": artigo
    total = first.coefficient * first.scale
    last_scale = first.scale
    index = first.end
    while last_scale > 1:
        if last_scale in _HALF_SCALES and _linked(tokens, index) and tokens[index + 1][0] == "meio":
            total += Decimal(last_scale) / 2
            index += 2
            break
        if index >= len(tokens) or not tokens[index][1]:
            break
        with_e = _linked(tokens, index)
        if tokens[index][0] == "e" and not with_e:
            break
        following = _group(tokens, index + 1 if with_e else index)
        if (
            following is None
            or following.scale >= last_scale
            or not _is_small_integer(following.coefficient)
            or (following.kind == "digits" and following.scale == 1 and not with_e)
        ):
            break
        total += following.coefficient * following.scale
        last_scale = following.scale
        index = following.end
    return [total], index


def _line_numbers(line: str, ignore: Iterable[str]) -> set[Decimal]:
    folded = fold(_VERB_E.sub(_BREAK, unicodedata.normalize("NFC", line)))
    for phrase in ignore:
        phrase_folded = fold(phrase)
        if phrase_folded:
            folded = re.sub(rf"(?<!\w){re.escape(phrase_folded)}(?!\w)", _BREAK, folded)
    tokens: list[_Token] = []
    previous_end: int | None = None
    for match in _NUMBER_TOKEN.finditer(folded):
        joined = previous_end is not None and not folded[previous_end : match.start()].strip()
        tokens.append((match.group(0), joined))
        previous_end = match.end()

    values: set[Decimal] = set()
    index = 0
    while index < len(tokens):
        word = tokens[index][0]
        if word == "cento" and index > 0 and tokens[index - 1][0] == "por":
            index += 1  # "por cento"
            continue
        if word[0].isdigit() or word in _NUMBER_START:
            found, index = _number_at(tokens, index)
            values.update(found)
            continue
        index += 1
    return values


def extract_numbers(text: str, *, ignore: Iterable[str] = ()) -> set[Decimal]:
    """Valores numericos do texto, por algarismo ou por extenso (regra no topo da secao).

    Cada linha e lida a parte. `%` e `R$` nao mudam o valor. `ignore` remove trechos
    antes (ex.: "Falante 2"), e o trecho removido separa os numeros vizinhos.
    """
    values: set[Decimal] = set()
    ignore = tuple(ignore)
    for line in text.splitlines():
        values |= _line_numbers(line, ignore)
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


# Tratamento abreviado (decisao do Arquiteto no PR #116): o ponto nao encerra frase e a
# abreviacao sai do nome antes da comparacao ("Dra. Helena" -> "Helena"). Sem caixa.
_TITLE_ABBREVIATIONS = frozenset({"sr", "sra", "srs", "sras", "dr", "dra", "prof", "profa"})


def _proper_name_candidates(text: str) -> list[str]:
    """Nomes do plano 4.5: palavra com maiuscula fora do comeco da frase, ou sequencia
    de duas ou mais. No comeco da frase, uma palavra sozinha escapa (limite do plano).
    `:` nao abre frase: "Responsavel: Rogerio" confere "Rogerio".
    """
    text = text.replace("R$", " ")
    runs: list[tuple[bool, list[str]]] = []  # (comeca frase, palavras maiusculas seguidas)
    previous_end = 0
    previous_capitalized = False
    previous_abbreviation = False
    for match in _WORD.finditer(text):
        gap = text[previous_end : match.start()]
        word = match.group(0)
        capitalized = word[0].isupper()
        abbreviation_dot = previous_abbreviation and gap.strip() == "."
        if capitalized:
            if previous_capitalized and (not gap.strip() or abbreviation_dot):
                runs[-1][1].append(word)
            else:
                starts = previous_end == 0 or (
                    _SENTENCE_BREAK.search(gap) is not None and not abbreviation_dot
                )
                runs.append((starts, [word]))
        previous_capitalized = capitalized
        previous_abbreviation = fold(word) in _TITLE_ABBREVIATIONS
        previous_end = match.end()

    candidates: list[str] = []
    for starts_sentence, run in runs:
        if starts_sentence and len(run) > 1 and fold(run[0]) in _LEADING_WORDS:
            # "A Lia": o artigo vem maiusculo por estar no comeco; o resto e o nome.
            run = run[1:]
            starts_sentence = False
        named = [word for word in run if fold(word) not in _TITLE_ABBREVIATIONS]
        if len(named) != len(run):
            starts_sentence = False  # "Dra. Helena" no comeco tambem e nome
        if not named or (len(named) == 1 and starts_sentence):
            continue  # palavra solta no comeco da frase escapa (plano 4.5)
        candidates.append(" ".join(named))
    return candidates


# --- V7: e-mail, URL e caminho -----------------------------------------------------------

# Custo linear (review I4): os padroes que comecam por classe repetida so comecam no
# inicio da sequencia (lookbehind), e os rotulos do dominio tem tamanho e quantidade
# limitados. O casamento mais a esquerda continua o mesmo de antes.
_CONTACT_OR_PATH_PATTERNS = (
    re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    re.compile(r"(?:https?|ftp|file)://[^\s<>\"']+", re.IGNORECASE),
    re.compile(r"\bwww\.[^\s<>\"']+", re.IGNORECASE),
    re.compile(
        r"\b(?:[a-z0-9-]{1,63}\.){1,10}(?:com|br|org|net|gov|edu|io|app|dev|info|invalid)\b"
        r"(?:/[^\s<>\"']*)?",
        re.IGNORECASE,
    ),
    re.compile(r"(?<![\w])[A-Za-z]:[\\/][^\s<>\"']*"),
    re.compile(r"\\\\[^\s<>\"']+"),
    re.compile(r"(?<![\w/])(?:~|\.{1,2})?/[\w.-]+(?:/[\w.-]*)+"),
    re.compile(r"%[A-Za-z_][A-Za-z0-9_()]*%"),
    re.compile(r"(?<![\w.-])[\w.-]+(?:\\[\w.-]+)+"),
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


def _unique(ids: Sequence[str]) -> list[str]:
    """Apelidos sem repeticao, na ordem (review I4: `s1` 500 vezes conta uma)."""
    return list(dict.fromkeys(ids))


class _SpeechCache:
    """Cada fala e normalizada e tem os numeros extraidos uma vez so (review I4)."""

    __slots__ = ("_context", "_folded", "_numbers")

    def __init__(self, context: EvidenceContext) -> None:
        self._context = context
        self._folded: dict[str, str] = {}
        self._numbers: dict[str, frozenset[Decimal]] = {}

    def __repr__(self) -> str:
        return f"_SpeechCache(folded={len(self._folded)}, numbers={len(self._numbers)})"

    def folded(self, alias: str) -> str:
        if alias not in self._folded:
            self._folded[alias] = fold(self._context.segments[alias][1])
        return self._folded[alias]

    def numbers(self, aliases: Iterable[str]) -> set[Decimal]:
        """Uniao dos numeros fala por fala (regra 7): nada se compoe entre duas falas."""
        found: set[Decimal] = set()
        for alias in aliases:
            if alias not in self._numbers:
                self._numbers[alias] = frozenset(extract_numbers(self._context.segments[alias][1]))
            found |= self._numbers[alias]
        return found


def _evidence_texts(ids: Sequence[str], context: EvidenceContext) -> list[str]:
    return [context.segments[alias][1] for alias in _unique(ids)]


def _owner_supported(item: ActionItem, context: EvidenceContext, speeches: _SpeechCache) -> bool:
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
        _contains_words(speeches.folded(alias), label)
        for alias in _unique(item.evidence_segment_ids)
    )


def _due_supported(item: ActionItem, speeches: _SpeechCache) -> bool:
    if item.due_context is None:
        return True
    needle = fold(item.due_context).strip(" " + _TRAILING)
    if not needle:
        return False
    return any(
        _contains_words(speeches.folded(alias), needle)
        for alias in _unique(item.evidence_segment_ids)
    )


def _numbers_supported(
    texts: Iterable[str], allowed: set[Decimal], context: EvidenceContext
) -> bool:
    ignore = context.participant_names
    return all(extract_numbers(text, ignore=ignore) <= allowed for text in texts if text)


def _has_letter(text: str) -> bool:
    return any(char.isalpha() for char in text)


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
    # V1 tambem recusa resumo sem nenhuma letra ("", espacos, "-", "..."), mesmo com
    # itens; listas vazias com resumo preenchido continuam validas.
    if not _has_letter(minutes.summary):
        raise FidelityError(RULE_SCHEMA)

    speeches = _SpeechCache(context)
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
        if not _owner_supported(action, context, speeches):
            raise FidelityError(RULE_OWNER)

    # V4: prazo literal da evidencia.
    for action in minutes.action_items:
        if not _due_supported(action, speeches):
            raise FidelityError(RULE_DUE)

    # V7: e-mail, URL e caminho so se estiverem na transcricao.
    transcript_folded = context.transcript.casefold()
    for text in _all_texts(minutes):
        for value in find_contacts_and_paths(text):
            if value.casefold() not in transcript_folded:
                raise FidelityError(RULE_CONTACT_OR_PATH)

    # V5: numeros do item na evidencia do item; do resumo, na transcricao. Os numeros
    # saem fala por fala e os conjuntos sao unidos (regra 7).
    if not _numbers_supported([minutes.summary], speeches.numbers(context.segments), context):
        raise FidelityError(RULE_NUMBER)
    for topic in minutes.topics_and_decisions:
        allowed = speeches.numbers(_unique(topic.evidence_segment_ids))
        if not _numbers_supported([topic.text], allowed, context):
            raise FidelityError(RULE_NUMBER)
    for action in minutes.action_items:
        allowed = speeches.numbers(_unique(action.evidence_segment_ids))
        if not _numbers_supported([action.action, action.due_context or ""], allowed, context):
            raise FidelityError(RULE_NUMBER)

    # V6: nomes proprios na transcricao, no titulo ou nos participantes. Cada nome
    # diferente e buscado uma vez so (review I4).
    names_haystack = fold(
        "\n".join([context.transcript, context.title, *context.participant_names])
    )
    name_fields = [minutes.summary, *(topic.text for topic in minutes.topics_and_decisions)]
    for action in minutes.action_items:
        name_fields.append(action.action)
        if action.due_context:
            name_fields.append(action.due_context)
    checked_names: set[str] = set()
    for text in name_fields:
        for name in _proper_name_candidates(text):
            folded_name = fold(name)
            if folded_name in checked_names:
                continue
            if not _contains_words(names_haystack, folded_name):
                raise FidelityError(RULE_PROPER_NAME)
            checked_names.add(folded_name)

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
