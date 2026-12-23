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
- V3 responsavel e participante conhecido ou nome dito com maiuscula na evidencia; o
  unico outro valor aceito e "A definir". Chave e rotulo precisam apontar para a mesma
  pessoa; com nome repetido, a chave so fica se a pessoa for a unica dele nos trechos;
- V4 prazo e trecho literal da evidencia, sem diferenca de caixa, acento e espaco;
  prazo sem letra nem algarismo vira sem prazo;
- V5 numero, valor e data existem na evidencia do item; no resumo, na transcricao. Os
  numeros saem fala por fala, com a regra de extenso do Arquiteto (secao V5 abaixo);
- V6 nome proprio existe na transcricao, no titulo ou nos participantes (listas A e B
  na secao V6 abaixo);
- V7 todo e-mail, URL e caminho da resposta e igual a um extraido das falas.

Regras e tabelas: decisoes do Arquiteto no PR #116 (comentarios 8002923858 e 8003418684).
Fatia A2b (review final da A2, PR #116, review 6485000078): contato com corte, pontuacao
do fim e sobra colada fechados (V7); contato aceito sai do texto antes da V6; rotulo com
caractere numerico de quem nao e participante e recusado (V3); cada par (rotulo, fala) e
resolvido uma vez (custo); `_Word` sem texto no `repr`.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from functools import lru_cache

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
    display_name: str  # o nome que a IA recebe em `participants`
    default_label: str = ""  # "Falante 1"...

    def __repr__(self) -> str:  # nunca expor nomes
        return f"Participant(key={self.key!r}, names={len(self.names)})"

    @property
    def names(self) -> tuple[str, ...]:
        names = (self.display_name, self.default_label)
        return tuple(dict.fromkeys(name for name in names if name))


@dataclass(frozen=True, slots=True, repr=False)
class EvidenceContext:
    """O que a validacao precisa saber da reuniao. `repr` nao mostra texto."""

    title: str
    participants: tuple[Participant, ...]
    # apelido (`s1`) -> (id real do segmento, texto da fala)
    segments: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    # apelido -> chave de quem fala (m1). Interno: nao entra no `data_json`.
    speakers: Mapping[str, str] = field(default_factory=dict)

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


@lru_cache(maxsize=16_384)
def _fold_word(word: str) -> str:
    """`fold` de uma palavra so; palavras se repetem muito (custo, plan.md 4.5)."""
    return fold(word)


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
# Segunda decisao (review m3):
# 10. trilhao/trilhoes entram na escala, acima de bilhao, e aceitam o `e meio` da regra 5
#     (plan.md 4.5);
# 11. forma curta logo depois de algarismo, junta ou com um espaco: `mi`, `bi`, `k`;
#     `km` e `min` nao contam;
# 12. expoente nao e numero: sobrescritos e subscritos saem antes de normalizar, e o
#     ultimo algarismo de m2, m3, cm2... mm3 tambem sai.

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
    "trilhao": 1_000_000_000_000,
    "trilhoes": 1_000_000_000_000,
}
_HALF_SCALES = frozenset({1_000_000, 1_000_000_000, 1_000_000_000_000})  # "um milhao e meio"
_ARTICLES = frozenset({"um", "uma"})
_NUMBER_START = frozenset({*_UNITS, *_TENS, *_HUNDREDS, _CEM, *_SCALES})

_NUMBER_TOKEN = re.compile(r"\d[\d.,]*\d|\d|[a-z]+")
# Linha sem algarismo e sem palavra que abre numero nao tem numero (custo, plan.md 4.5).
_MAY_HAVE_NUMBER = re.compile(
    r"\d|(?<![a-z])(?:" + "|".join(sorted(_NUMBER_START, key=len, reverse=True)) + r")(?![a-z])"
)
# "é" (verbo) vira "e" sem acento: antes de normalizar, ele passa a separar numeros.
_VERB_E = re.compile(r"(?<!\w)[\u00e9\u00c9](?!\w)")
_BREAK = " ; "
# Regra 12: todo sobrescrito e subscrito do plano basico (², ³, ¹, ⁴, ₂, º...).
_SCRIPT_CHARS = re.compile(
    "["
    + "".join(
        re.escape(chr(code))
        for code in range(0x10000)
        if unicodedata.decomposition(chr(code)).startswith(("<super>", "<sub>"))
    )
    + "]"
)
_AREA_VOLUME_UNIT = re.compile(r"(?<![a-z])([cdkm]?m)[23](?![a-z0-9])")
# Regra 11: forma curta so logo depois de algarismo ("10mi", "10 mi", "3k").
_SHORT_SCALE = re.compile(r"(?<=\d) ?(mi|bi|k)(?![a-z0-9])")
_SHORT_SCALE_WORDS: Mapping[str, str] = {"mi": "milhao", "bi": "bilhao", "k": "mil"}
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
    line = _SCRIPT_CHARS.sub("", unicodedata.normalize("NFC", line))
    folded = fold(_VERB_E.sub(_BREAK, line))
    for phrase in ignore:
        phrase_folded = fold(phrase)
        if phrase_folded:
            folded = re.sub(rf"(?<!\w){re.escape(phrase_folded)}(?!\w)", _BREAK, folded)
    folded = _AREA_VOLUME_UNIT.sub(r"\1", folded)
    folded = _SHORT_SCALE.sub(lambda match: " " + _SHORT_SCALE_WORDS[match.group(1)], folded)
    if not _MAY_HAVE_NUMBER.search(folded):
        return set()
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
#
# Listas fechadas iguais a `closed_lists` do `spec-kit.yaml` (um teste compara). Sem caixa
# e sem acento; palavra nova so por PR do plano.


def _closed_list(words: str) -> tuple[str, ...]:
    return tuple(words.split())


# Lista A: palavras que abrem frase e nao sao nome.
SENTENCE_STARTERS: Mapping[str, tuple[str, ...]] = {
    "artigos_preposicoes": _closed_list(
        "a o as os um uma uns umas de da do das dos em na no nas nos para pra pela pelo "
        "pelas pelos por com sem ao aos e mas ou segundo conforme quem que se ja"
    ),
    "infinitivos": _closed_list(
        "abrir acertar acionar acompanhar adiar agendar ajudar ajustar alinhar alugar "
        "analisar anotar apoiar apresentar aprovar arrumar assinar atualizar autorizar "
        "avaliar avisar buscar chamar checar cobrar coletar colocar combinar comprar "
        "comunicar conferir confirmar consultar contatar contratar convidar convocar "
        "coordenar corrigir cotar criar definir designar devolver distribuir divulgar "
        "emprestar encaminhar encontrar entregar entrevistar enviar escolher escrever "
        "esperar explicar falar fazer fechar finalizar garantir imprimir incluir indicar "
        "informar instalar levar liberar ligar limpar listar mandar marcar medir montar "
        "mostrar negociar nomear notificar organizar orientar pagar participar passar pedir "
        "pegar perguntar pesquisar pintar planejar preparar procurar providenciar publicar "
        "receber reforcar registrar reservar resolver responder retirar reunir revisar "
        "separar solicitar substituir transferir trazer treinar trocar validar verificar "
        "visitar"
    ),
    "verbos_flexionados": _closed_list(
        "acho cabe coube combinamos compro decidimos disse envio falta faltam fechamos faco "
        "fica ficam ficaram fico ficou foi foram ha houve levo ligo mando podemos posso "
        "preciso precisamos queremos quero sera serao tem temos tenho trago vai vamos vao vou"
    ),
    "conectores": _closed_list(
        "agora ainda alem alguem amanha antes apenas aqui assim ate cada caso combinado como "
        "contudo depois desde durante ela elas ele eles embora enquanto entao entre "
        "entretanto essa esse esta este eu fechado hoje inclusive isso isto logo nao "
        "ninguem nos ontem outra outro perfeito pois porem porque portanto quando sim so "
        "sobre somente talvez tambem todas todos voce voces"
    ),
    "dias_e_meses": _closed_list(
        "segunda terca quarta quinta sexta sabado domingo janeiro fevereiro abril maio "
        "junho julho agosto setembro outubro novembro dezembro"
    ),
}
# Lista B: tratamento antes de nome. Abreviacao so com ponto; palavra inteira so com
# maiuscula na palavra seguinte.
ABBREVIATIONS: tuple[str, ...] = _closed_list(
    "adv arq av coord dr dra dras drs eng enga engo jd pca prof profa profas profs rod "
    "sr sra sras srs srta srtas sta sto"
)
TITLES_BEFORE_CAPITALIZED_WORD: tuple[str, ...] = _closed_list(
    "dona doutor doutora engenheira engenheiro professor professora senhor senhora seu"
)

_STARTERS = frozenset(word for group in SENTENCE_STARTERS.values() for word in group)
_ABBREVIATIONS = frozenset(ABBREVIATIONS)
_TITLE_WORDS = frozenset(TITLES_BEFORE_CAPITALIZED_WORD)
_NAME_CONNECTORS = frozenset({"de", "da", "do", "das", "dos", "e"})

_WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")
_SENTENCE_BREAK = re.compile(r"[.!?\u2026\n]")  # `:` nao abre frase
_DOT_LINK = re.compile(r"\.[^\S\n]*")  # ponto de abreviacao ou de inicial ("J. Moura")
_SPACE_LINK = re.compile(r"[^\S\n]*")


@dataclass(frozen=True, slots=True, repr=False)
class _Word:
    text: str  # como esta no texto
    folded: str
    starts: bool  # comeco de frase
    joined: bool  # ligada a palavra anterior so por espaco (ou pelo ponto de abreviacao)
    titled: bool  # logo depois de tratamento ou abreviacao, que saiu
    initial: bool  # letra maiuscula sozinha com ponto ("J.")

    def __repr__(self) -> str:  # nunca expor o texto da fala (A2b, review N5)
        return (
            f"_Word(size={len(self.text)}, starts={self.starts}, joined={self.joined}, "
            f"titled={self.titled}, initial={self.initial})"
        )

    @property
    def name(self) -> str:
        return self.text + "." if self.initial else self.text

    @property
    def capitalized(self) -> bool:
        return self.text[0].isupper()


def _words(text: str) -> list[_Word]:
    """Palavras do texto, sem os itens da lista B, com comeco de frase (plan.md 4.5)."""
    raw = [(match.group(0), match.start(), match.end()) for match in _WORD.finditer(text)]
    folded = [_fold_word(word) for word, _, _ in raw]
    gaps = [text[(raw[i - 1][2] if i else 0) : raw[i][1]] for i in range(len(raw))]

    def followed_by_dot(i: int) -> bool:
        return text[raw[i][2] : raw[i][2] + 1] == "."

    def dot_word(i: int) -> bool:  # abreviacao ou inicial cujo ponto nao fecha frase
        word = raw[i][0]
        return followed_by_dot(i) and (
            folded[i] in _ABBREVIATIONS or (len(word) == 1 and word.isupper())
        )

    words: list[_Word] = []
    title: tuple[bool, bool] | None = None  # (comeca frase, ligada) do tratamento que saiu
    for i, (word, _, _) in enumerate(raw):
        gap = gaps[i]
        dot_link = i > 0 and dot_word(i - 1) and _DOT_LINK.fullmatch(gap) is not None
        if i == 0:
            starts = True
        elif dot_link:
            starts = folded[i] in _STARTERS  # "com o eng. Depois saiu": o ponto fecha
        else:
            starts = _SENTENCE_BREAK.search(gap) is not None
        joined = i > 0 and not starts and (dot_link or _SPACE_LINK.fullmatch(gap) is not None)

        is_title = (folded[i] in _ABBREVIATIONS and followed_by_dot(i)) or (
            folded[i] in _TITLE_WORDS
            and i + 1 < len(raw)
            and raw[i + 1][0][0].isupper()
            and _SPACE_LINK.fullmatch(gaps[i + 1]) is not None
        )
        titled = False
        if title is not None and joined:
            starts, joined, titled = False, title[1], True
        if is_title:
            title = (starts, joined) if title is None or not titled else title
            continue
        title = None
        words.append(
            _Word(
                text=word,
                folded=folded[i],
                starts=starts,
                joined=joined,
                titled=titled,
                initial=len(word) == 1 and word.isupper() and dot_word(i),
            )
        )
    return words


def _proper_name_candidates(text: str) -> list[str]:
    """Nomes do plan.md 4.5 (V6): palavra com maiuscula fora do comeco da frase, ou
    sequencia de duas ou mais. No comeco da frase, sai so a primeira palavra, se estiver
    na lista A; o resto e sempre conferido. Tratamento e abreviacao saem, e a palavra
    seguinte e sempre conferida. Uma palavra solta no comeco da frase escapa.
    """
    if not any(char.isupper() for char in text):
        return []  # sem maiuscula nao ha nome (custo, plan.md 4.5)
    runs: list[list[_Word]] = []
    previous_capitalized = False
    for word in _words(text.replace("R$", " ")):
        if word.capitalized:
            if previous_capitalized and word.joined:
                runs[-1].append(word)
            else:
                runs.append([word])
        previous_capitalized = word.capitalized

    candidates: list[str] = []
    for run in runs:
        starts = run[0].starts
        if starts and len(run) > 1 and run[0].folded in _STARTERS:
            run, starts = run[1:], False  # "Avisar Rita": sai so "Avisar"
        if starts and len(run) == 1:
            continue  # palavra solta no comeco da frase escapa (limite do plano)
        candidates.append(" ".join(word.name for word in run))
    return candidates


# --- V7: e-mail, URL e caminho -----------------------------------------------------------
#
# Resposta e falas passam pela mesma funcao; todo contato da resposta precisa ser igual
# a um contato das falas (nunca por trecho contido). Formatos em ordem, e o que ja foi
# lido sai do texto (o dominio de um e-mail nao conta sozinho). Custo linear (review I4):
# os padroes com classe repetida so comecam no inicio da sequencia, e os rotulos do
# dominio tem tamanho e quantidade limitados.

DOMAIN_SUFFIXES: tuple[str, ...] = _closed_list(
    "com br org net gov edu info biz io app dev ai co tv xyz online site store shop tech "
    "cloud page link blog live news eu pt us uk ly gg invalid example test local internal"
)
FILE_EXTENSIONS: tuple[str, ...] = _closed_list(
    "txt pdf doc docx xls xlsx csv ppt pptx odt ods odp rtf jpg jpeg png gif zip rar 7z "
    "json xml yaml yml ini env log html htm js css py ps1 bat cmd sh exe msi dll db sqlite "
    "sqlite3 mp3 wav m4a mp4 webm ogg"
)


def _alternation(words: Iterable[str]) -> str:
    return "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))


# A2b (plan.md 4.5, listas `contact_cut`, `contact_trailing` e `contact_tail_openers`):
# onde o contato acaba, o que sai do fim dele e o que abre uma sobra colada.
CONTACT_CUT: tuple[str, ...] = (
    "<",
    ">",
    '"',
    "'",
    "`",
    "\u201c",  # “
    "\u201d",  # ”
    "\u201e",  # „
    "\u2018",  # aspa simples de abertura
    "\u2019",  # aspa simples de fechamento
    "\u201a",  # aspa simples baixa
    "\u00ab",  # «
    "\u00bb",  # »
    "\u2039",  # aspa angular simples de abertura
    "\u203a",  # aspa angular simples de fechamento
    "\u2026",  # …
    "\u2014",  # —
    "\u2013",  # travessão curto (en dash)
)
CONTACT_TRAILING: tuple[str, ...] = (".", ",", ";", ":", "!", "?", ")", "]", "}", "*")
CONTACT_TAIL_OPENERS: tuple[str, ...] = ("/", "\\", "?", "#", "&", "=", "%", ":", "@")
_CONTACT_TRAILING = "".join(CONTACT_TRAILING)
# V4 continua com a pontuacao da A2: a lista nova e so da V7 (plan.md 4.5, A2b).
_DUE_TRAILING = ".,;:!?)]}>'\""

_SUFFIXES = _alternation(DOMAIN_SUFFIXES)
_EXTENSIONS = _alternation(FILE_EXTENSIONS)
_BODY = r"[^\s" + "".join(re.escape(char) for char in CONTACT_CUT) + "]"
# Sobra colada de e-mail e dominio: comeca num caractere da lista e so conta se houver
# letra, algarismo ou `_` antes do corte; sem isso, o caractere e so pontuacao. A2c: um ou
# mais pontos logo antes desse caractere entram na sobra (`exemplo.org./apagar` e um
# contato so); ponto sem sobra depois continua sendo pontuacao do fim.
_GLUED_REST = (
    r"(?:\.*["
    + "".join(re.escape(char) for char in CONTACT_TAIL_OPENERS)
    + rf"](?={_BODY}*?\w){_BODY}*)?"
)
# (trecho sem o qual o formato nao casa, padrao): texto sem o trecho nem passa pelo padrao
# (custo, plan.md 4.5). O trecho e texto literal ou um padrao curto.
_CONTACT_FORMATS: tuple[tuple[str | re.Pattern[str], re.Pattern[str]], ...] = (
    # 1. endereco com esquema, inclusive `mailto:`
    (
        re.compile(r"://|mailto:", re.IGNORECASE),
        re.compile(rf"(?:(?:https?|ftp|file)://|mailto:){_BODY}+", re.IGNORECASE),
    ),
    # 2. www., se nao vier colado depois de letra, algarismo, `@`, `.`, `+` ou `-`
    (".", re.compile(rf"(?<![^\W_]|[@.+-])www\.{_BODY}+", re.IGNORECASE)),
    # 3. e-mail, com a sobra colada
    ("@", re.compile(rf"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+{_GLUED_REST}")),
    # 4. Windows: rede, unidade, variavel, barra invertida
    ("\\\\", re.compile(rf"\\\\{_BODY}+")),
    (":", re.compile(rf"(?<![\w])[A-Za-z]:[\\/]{_BODY}*")),
    ("%", re.compile(r"%[A-Za-z_][A-Za-z0-9_()]*%")),
    ("\\", re.compile(r"(?<![\w.-])[\w.-]+(?:\\[\w.-]+)+")),
    # 5. absoluto ou da pasta pessoal, com dois niveis
    ("/", re.compile(r"(?<![\w/~.-])~?/[\w.-]+(?:/[\w.-]+)+/?")),
    # 6. relativo terminado em extensao
    (
        "/",
        re.compile(
            rf"(?<![\w/~.-])[\w.-]+(?:/[\w.-]+)+\.(?:{_EXTENSIONS})(?![\w-])", re.IGNORECASE
        ),
    ),
    # 7. dominio com final da lista, com a sobra colada
    (
        re.compile(rf"\.(?:{_SUFFIXES})(?![\w-])", re.IGNORECASE),
        re.compile(
            rf"\b(?:[a-z0-9-]{{1,63}}\.){{1,10}}(?:{_SUFFIXES})(?![\w-]){_GLUED_REST}",
            re.IGNORECASE,
        ),
    ),
    # 8. nome de arquivo com extensao da lista
    (
        ".",
        re.compile(rf"(?<![\w.-])[\w-]+(?:\.[\w-]+)*\.(?:{_EXTENSIONS})(?![\w-])", re.IGNORECASE),
    ),
)
# Palavra comum em minuscula que fica no lugar do contato aceito, antes da V6 (A2b): nao
# e nome, separa os nomes vizinhos e nao abre frase.
_CONTACT_STAND_IN = "contato"


def _at_before_first_slash(address: str) -> bool:
    return "@" in address.split("/", 1)[0]


def _normalized_contact(value: str) -> str:
    """Sem caixa, sem a pontuacao do fim, sem `mailto:`, sem `http(s)://` e sem `www.`
    (os dois ficam se houver `@` antes da primeira `/` do endereco, A2c) e sem `/` no fim."""
    value = value.casefold().rstrip(_CONTACT_TRAILING)
    if value.startswith("mailto:"):
        value = value[len("mailto:") :]
    for scheme in ("https://", "http://"):
        if value.startswith(scheme):
            address = value[len(scheme) :]
            if not _at_before_first_slash(address):
                value = address
            break
    if value.startswith("www.") and not _at_before_first_slash(value):
        value = value[len("www.") :]
    return value.rstrip(_CONTACT_TRAILING + "/")


def _scan_contacts(text: str) -> tuple[list[str], str]:
    """(contatos normalizados, texto com cada contato trocado pela palavra comum).

    Formatos na ordem do plano; o que ja foi lido sai do texto. A pontuacao do fim do
    contato fica no texto devolvido.
    """
    found: list[str] = []

    def take(match: re.Match[str]) -> str:
        raw = match.group(0)
        value = _normalized_contact(raw)
        if not value:
            return " "
        found.append(value)
        core = raw.rstrip(_CONTACT_TRAILING)
        return f" {_CONTACT_STAND_IN} {raw[len(core) :]}"

    for required, pattern in _CONTACT_FORMATS:
        present = required in text if isinstance(required, str) else required.search(text)
        if present:
            text = pattern.sub(take, text)
    return found, text


def find_contacts_and_paths(text: str) -> list[str]:
    """Contatos e caminhos do texto, ja normalizados, na ordem dos formatos do plano."""
    return _scan_contacts(text)[0]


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


# A2c: so a palavra com mais ocorrencias que isso na fala guarda o inteiro das posicoes;
# as outras montam o dela na hora, para nao gastar memoria.
_FREQUENT_WORD = 1_000


def _bit_mask(positions: Iterable[int], size: int) -> int:
    """Inteiro com o bit `p` ligado para cada posicao `p`, montado de uma vez (A2c)."""
    raw = bytearray((size >> 3) + 1)
    for position in positions:
        raw[position >> 3] |= 1 << (position & 7)
    return int.from_bytes(raw, "little")


@dataclass(frozen=True, slots=True, repr=False)
class _SpeechBits:
    capitalized: int  # palavras com maiuscula
    joined: int  # palavras ligadas a anterior
    frequent: dict[str, int]  # posicoes das palavras com mais de _FREQUENT_WORD ocorrencias
    spaced: bool  # alguma palavra tem espaco na forma sem acento

    def __repr__(self) -> str:  # nunca expor o texto da fala
        return f"_SpeechBits(frequent={len(self.frequent)}, spaced={self.spaced})"


class _SpeechCache:
    """Cada fala e lida uma vez so por forma (texto normalizado, numeros, palavras e
    contatos), e a transcricao inteira tambem (review I4)."""

    __slots__ = (
        "_bits",
        "_cases",
        "_contacts",
        "_context",
        "_folded",
        "_numbers",
        "_owners",
        "_prepared",
        "_words",
    )

    def __init__(self, context: EvidenceContext) -> None:
        self._context = context
        self._bits: dict[str, _SpeechBits] = {}
        self._folded: dict[str, str] = {}
        self._numbers: dict[str, frozenset[Decimal]] = {}
        self._words: dict[str, tuple[list[_Word], dict[str, list[int]]]] = {}
        self._contacts: frozenset[str] | None = None
        self._cases: dict[str, tuple[bool, bool]] | None = None
        self._prepared: dict[str, tuple[str, dict[int, int]]] = {}
        self._owners: dict[tuple[tuple[tuple[str, bool], ...], str], tuple[bool, bool]] = {}

    def __repr__(self) -> str:
        return f"_SpeechCache(folded={len(self._folded)}, numbers={len(self._numbers)})"

    def _text(self, alias: str) -> str:
        return self._context.segments[alias][1]

    def folded(self, alias: str) -> str:
        if alias not in self._folded:
            self._folded[alias] = fold(self._text(alias))
        return self._folded[alias]

    def numbers(self, aliases: Iterable[str]) -> set[Decimal]:
        """Uniao dos numeros fala por fala (regra 7): nada se compoe entre duas falas."""
        found: set[Decimal] = set()
        for alias in aliases:
            if alias not in self._numbers:
                self._numbers[alias] = frozenset(extract_numbers(self._text(alias)))
            found |= self._numbers[alias]
        return found

    def words(self, alias: str) -> tuple[list[_Word], dict[str, list[int]]]:
        """Palavras da fala sem a lista B e onde cada uma aparece (sem caixa e acento)."""
        if alias not in self._words:
            words = _words(self._text(alias))
            where: dict[str, list[int]] = {}
            for position, word in enumerate(words):
                where.setdefault(word.folded, []).append(position)
            self._words[alias] = (words, where)
        return self._words[alias]

    def bits(self, alias: str) -> _SpeechBits:
        """Posicoes da fala em inteiros, um bit por palavra (A2c)."""
        if alias not in self._bits:
            words, where = self.words(alias)
            size = len(words)
            self._bits[alias] = _SpeechBits(
                capitalized=_bit_mask(
                    (position for position, word in enumerate(words) if word.capitalized), size
                ),
                joined=_bit_mask(
                    (position for position, word in enumerate(words) if word.joined), size
                ),
                frequent={
                    folded: _bit_mask(positions, size)
                    for folded, positions in where.items()
                    if len(positions) > _FREQUENT_WORD
                },
                spaced=any(" " in folded for folded in where),
            )
        return self._bits[alias]

    def prepared(self, alias: str) -> tuple[str, dict[int, int]]:
        """A fala como palavras sem caixa e acento: espaco entre palavras ligadas, quebra
        de linha entre as que nao estao ligadas; e onde cada palavra comeca (A2b). So para
        palavra cuja forma sem acento tem espaco (A2c)."""
        if alias not in self._prepared:
            parts: list[str] = []
            starts: dict[int, int] = {}
            size = 0
            for position, word in enumerate(self.words(alias)[0]):
                if position:
                    parts.append(" " if word.joined else "\n")
                    size += 1
                starts[size] = position
                parts.append(word.folded)
                size += len(word.folded)
            self._prepared[alias] = ("".join(parts), starts)
        return self._prepared[alias]

    def owner_in_speech(self, label: Sequence[_Word], alias: str) -> tuple[bool, bool]:
        """(achado, so no comeco da frase) do rotulo nesta fala. Cada par (rotulo, fala)
        e resolvido uma vez so (custo, A2b)."""
        key = (tuple((word.folded, word.capitalized) for word in label), alias)
        if key not in self._owners:
            self._owners[key] = self._find_owner(label, alias)
        return self._owners[key]

    def _find_owner(self, label: Sequence[_Word], alias: str) -> tuple[bool, bool]:
        words, where = self.words(alias)
        if len(label) == 1:
            # Uma palavra: para na primeira ocorrencia que nao abre frase.
            wanted = label[0]
            found = False
            for position in where.get(wanted.folded, ()):
                if wanted.capitalized and not words[position].capitalized:
                    continue
                found = True
                if not words[position].starts:
                    return True, False
            return found, True
        bits = self.bits(alias)
        if bits.spaced or any(" " in word.folded for word in label):
            return self._find_owner_by_text(label, alias)
        # Duas ou mais (A2c): a palavra `k` do rotulo vale nas posicoes dela, so com
        # maiuscula se o rotulo tem maiuscula, so ligada se `k > 0`; deslocada `k` bits, todas
        # se cruzam. O menor bit que sobra e a primeira ocorrencia. O tempo depende do
        # tamanho da fala, nao de quantas vezes o trecho se repete com a caixa errada.
        found_at = -1  # todos os bits ligados
        for offset, wanted in enumerate(label):
            mask = bits.frequent.get(wanted.folded)
            if mask is None:
                mask = _bit_mask(where.get(wanted.folded, ()), len(words))
            if wanted.capitalized:
                mask &= bits.capitalized
            if offset:
                mask &= bits.joined
            found_at &= mask >> offset
            if not found_at:
                return False, True
        first = (found_at & -found_at).bit_length() - 1
        return True, words[first].starts

    def _find_owner_by_text(self, label: Sequence[_Word], alias: str) -> tuple[bool, bool]:
        """Busca da A2b, para palavra cuja forma sem acento tem espaco: ai a palavra nao e
        uma posicao so, e a busca por bits poderia mudar o resultado."""
        words = self.words(alias)[0]
        text, starts = self.prepared(alias)
        needle = " ".join(word.folded for word in label)
        position = text.find(needle)
        while position != -1:
            end = position + len(needle)
            if text[position - 1 : position] in ("", " ", "\n") and text[end : end + 1] in (
                "",
                " ",
                "\n",
            ):
                first = starts.get(position)
                if first is not None and all(
                    not wanted.capitalized or words[first + offset].capitalized
                    for offset, wanted in enumerate(label)
                ):
                    return True, words[first].starts
            position = text.find(needle, position + 1)
        return False, True

    def contacts(self) -> frozenset[str]:
        """Contatos de todas as falas, cada fala pela mesma funcao da resposta (V7)."""
        if self._contacts is None:
            self._contacts = frozenset(
                value
                for alias in self._context.segments
                for value in find_contacts_and_paths(self._text(alias))
            )
        return self._contacts

    def word_case(self, word_casefold: str) -> tuple[bool, bool]:
        """(aparece com maiuscula no meio de frase, aparece em minuscula) na transcricao.

        Com acento (`marco` nao e `marco` com cedilha): so o passo 4 de V3 usa.
        """
        if self._cases is None:
            cases: dict[str, tuple[bool, bool]] = {}
            for alias in self._context.segments:
                for word in self.words(alias)[0]:
                    key = unicodedata.normalize("NFC", word.text).casefold()
                    capital_inside, lower = cases.get(key, (False, False))
                    cases[key] = (
                        capital_inside or (word.capitalized and not word.starts),
                        lower or word.text[0].islower(),
                    )
            self._cases = cases
        return self._cases.get(word_casefold, (False, False))


def _evidence_texts(ids: Sequence[str], context: EvidenceContext) -> list[str]:
    return [context.segments[alias][1] for alias in _unique(ids)]


def _participant_owner(
    item: ActionItem, context: EvidenceContext, label: str
) -> tuple[bool, str | None] | None:
    """V3 com nome de participante (m1). `None`: o rotulo nao e de participante."""
    shown = [p for p in context.participants if fold(p.display_name) == label]
    matches = shown or [
        p for p in context.participants if p.default_label and fold(p.default_label) == label
    ]
    key = item.owner_speaker_key
    if not matches:
        return None
    if key is None:
        return True, None
    keys = {person.key for person in matches}
    if key not in keys:
        return False, None  # chave de quem nao tem esse nome
    if len(matches) == 1:
        return True, key
    speaking = {context.speakers.get(alias) for alias in item.evidence_segment_ids} & keys
    return True, (key if speaking == {key} else None)  # duvida: grava null, nao recusa


def _owner_named_in_speech(item: ActionItem, speeches: _SpeechCache) -> bool:
    """V3 com nome que nao e de participante (I1, plan.md 4.5, passos 1 a 4)."""
    label = _words(item.owner_label)
    if not label:
        return False  # so tratamento, ou nada
    last = len(label) - 1
    for position, word in enumerate(label):
        connector = 0 < position < last and word.folded in _NAME_CONNECTORS
        if not (word.capitalized or connector) or (position and not word.joined):
            return False
    if label[0].folded in _STARTERS:
        return False

    starts_only = True
    found = False
    for alias in _unique(item.evidence_segment_ids):
        found_here, starts_here = speeches.owner_in_speech(label, alias)
        if not found_here:
            continue
        found = True
        starts_only = starts_only and starts_here
        if not starts_only or len(label) > 1:
            return True
    if not found:
        return False
    capital_inside, lower = speeches.word_case(
        unicodedata.normalize("NFC", label[0].text).casefold()
    )
    return capital_inside or not lower


def _owner_decision(
    item: ActionItem, context: EvidenceContext, speeches: _SpeechCache
) -> tuple[bool, str | None]:
    """V3: (aceito, chave a gravar)."""
    label = fold(item.owner_label)
    if label == fold(DEFAULT_OWNER_LABEL):
        return item.owner_speaker_key is None, None
    participant = _participant_owner(item, context, label)
    if participant is not None:
        return participant
    if item.owner_speaker_key is not None:
        return False, None
    if any(char.isnumeric() for char in item.owner_label):
        return False, None  # A2b: quem nao e participante vai sem numero, nem dito na fala
    return _owner_named_in_speech(item, speeches), None


def _has_content(text: str) -> bool:
    return any(char.isalnum() for char in text)


def _due_supported(item: ActionItem, speeches: _SpeechCache) -> bool:
    if item.due_context is None or not _has_content(item.due_context):
        return True  # m4: prazo sem letra nem algarismo vira sem prazo
    needle = fold(item.due_context).strip(" " + _DUE_TRAILING)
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

    # V3: responsavel, com chave e rotulo da mesma pessoa; homonimo em duvida vira null.
    owner_keys: list[str | None] = []
    for action in minutes.action_items:
        accepted, owner_key = _owner_decision(action, context, speeches)
        if not accepted:
            raise FidelityError(RULE_OWNER)
        owner_keys.append(owner_key)

    # V4: prazo literal da evidencia; sem letra nem algarismo, sem prazo.
    for action in minutes.action_items:
        if not _due_supported(action, speeches):
            raise FidelityError(RULE_DUE)

    # V7: todo contato da resposta e igual a um contato extraido das falas.
    # O texto sem os contatos, ja todos aceitos, e o que a V6 le (A2b); a V5 le o inteiro.
    allowed_contacts = speeches.contacts()
    without_contacts: dict[str, str] = {}
    for text in _all_texts(minutes):
        values, without_contacts[text] = _scan_contacts(text)
        for value in values:
            if value not in allowed_contacts:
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
        for name in _proper_name_candidates(without_contacts.get(text, text)):
            folded_name = fold(name)
            if folded_name in checked_names:
                continue
            if not _contains_words(names_haystack, folded_name):
                raise FidelityError(RULE_PROPER_NAME)
            checked_names.add(folded_name)

    return _with_real_ids(minutes, context, provider, owner_keys)


def _real_ids(aliases: Sequence[str], context: EvidenceContext) -> list[str]:
    seen: dict[str, None] = {}
    for alias in aliases:
        seen.setdefault(context.segments[alias][0], None)
    return list(seen)


def _due_or_none(due: str | None) -> str | None:
    if due is None or not _has_content(due):
        return None  # m4
    return due.strip()


def _with_real_ids(
    minutes: MinutesOut,
    context: EvidenceContext,
    provider: MinutesProvider,
    owner_keys: Sequence[str | None],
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
                owner_speaker_key=owner_key,
                owner_label=action.owner_label,
                due_context=_due_or_none(action.due_context),
                evidence_segment_ids=_real_ids(action.evidence_segment_ids, context),
            )
            for action, owner_key in zip(minutes.action_items, owner_keys, strict=True)
        ],
    )
