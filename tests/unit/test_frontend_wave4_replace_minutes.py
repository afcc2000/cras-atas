"""Onda 4, W1 (DC-17, RF-11): uma só decisão antes de substituir a ata.

`replaceMinutesPrompt` em `app.js` é o único lugar que decide se reprocessar ou gerar a ata de
novo pergunta antes, e com qual diálogo (plano §4.1, textos de D8). O comportamento é provado no
navegador por `tests/integration/test_frontend_wave4_browser.py`; aqui ficam os textos exatos e
os pontos de chamada.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS_DIR = ROOT / "frontend" / "js"
APP_JS = (JS_DIR / "app.js").read_text(encoding="utf-8")
VIEWS_JS = (JS_DIR / "views.js").read_text(encoding="utf-8")

SIMPLE_ALL_TITLE = '"Reprocessar e substituir a ata?"'
SIMPLE_ALL_MESSAGE = (
    "`Reprocessar com ${modeLabel} refaz tudo a partir do áudio guardado no PC: transcrição, "
    "participantes e ata. O resultado atual será substituído e não dá para recuperá-lo.`"
)
SIMPLE_ALL_OK = '"Reprocessar e substituir"'
SIMPLE_MINUTES_TITLE = '"Substituir a ata atual?"'
SIMPLE_MINUTES_MESSAGE = (
    '"Só a ata será refeita, a partir da transcrição. A transcrição e os nomes dos participantes '
    'não mudam. A ata atual será substituída e não dá para recuperá-la."'
)
SIMPLE_MINUTES_OK = '"Substituir ata"'
STRONG_REPROCESS_TITLE = '"Descartar as edições e reprocessar?"'
STRONG_REPROCESS_MESSAGE = (
    "`Reprocessar com ${modeLabel} refaz a transcrição a partir do áudio guardado no PC e cria "
    "uma nova ata. As edições manuais da ata e os nomes dados aos participantes serão descartados.`"
)
STRONG_REPROCESS_OK = '"Reprocessar e descartar edições"'
STRONG_REGENERATE_TITLE = '"Substituir a ata editada?"'
STRONG_REGENERATE_MESSAGE = (
    '"Esta ata tem edições manuais. Gerar novamente descarta essas edições e cria uma nova ata a '
    'partir da transcrição."'
)
STRONG_REGENERATE_OK = '"Substituir edições"'

TEXTS = (
    SIMPLE_ALL_TITLE, SIMPLE_ALL_MESSAGE, SIMPLE_ALL_OK,
    SIMPLE_MINUTES_TITLE, SIMPLE_MINUTES_MESSAGE, SIMPLE_MINUTES_OK,
    STRONG_REPROCESS_TITLE, STRONG_REPROCESS_MESSAGE, STRONG_REPROCESS_OK,
    STRONG_REGENERATE_TITLE, STRONG_REGENERATE_MESSAGE, STRONG_REGENERATE_OK,
)


def _function_source(source: str, signature: str) -> str:
    """Corpo de uma função JS de topo: da assinatura até a próxima declaração de topo."""
    start = source.index(signature)
    top_level = r"\n(?:export )?(?:async )?(?:function|const|let|class) "
    following = re.search(top_level, source[start + 1:])
    end = start + 1 + following.start() if following else len(source)
    return source[start:end]


def _code(source: str) -> str:
    """Código sem linhas de comentário, para não casar com a documentação."""
    return "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("//", "/**", "*"))
    )


def _assert_in_order(source: str, markers: tuple[str, ...]) -> None:
    position = 0
    for marker in markers:
        found = source.find(marker, position)
        assert found >= 0, f"fora de ordem ou ausente: {marker!r}"
        position = found + len(marker)


def _prompt_branches(prompt: str) -> list[tuple[str, str, str, bool]]:
    """(título, mensagem, botão, forte) de cada `return { ... }` de `replaceMinutesPrompt`."""
    pattern = re.compile(
        r"return \{\s*title: (?P<title>.+?),\s*message: (?P<message>.+?),\s*"
        r"confirmLabel: (?P<ok>.+?),\s*strong: (?P<strong>true|false),?\s*\};",
        re.DOTALL,
    )
    return [
        (match["title"], " ".join(match["message"].split()), match["ok"], match["strong"] == "true")
        for match in pattern.finditer(prompt)
    ]


def test_replace_prompt_texts_and_single_decision_point() -> None:
    """CA-DC17.1 a CA-DC17.3: textos de D8, uma decisão, `confirmIfEdited` ausente."""
    app = _code(APP_JS)
    prompt = _code(_function_source(APP_JS, "function replaceMinutesPrompt(action, detail)"))

    # Uma definição e os três pontos de chamada: reprocessar, gerar de novo e o 409.
    assert app.count("function replaceMinutesPrompt(") == 1
    assert app.count("replaceMinutesPrompt(") == 4
    reprocess = _code(_function_source(APP_JS, "async function handleReprocess("))
    regenerate = _code(_function_source(APP_JS, "async function handleRegenerate("))
    assert reprocess.count("replaceMinutesPrompt(") == 1
    assert regenerate.count("replaceMinutesPrompt(") == 2
    elsewhere_call = (
        'replaceMinutesPrompt({ type: "regenerate", editedElsewhere: true }, state.detail)'
    )
    assert elsewhere_call in regenerate

    # Quatro diálogos, cada texto uma única vez no app, com a força certa.
    assert _prompt_branches(prompt) == [
        (STRONG_REPROCESS_TITLE, STRONG_REPROCESS_MESSAGE, STRONG_REPROCESS_OK, True),
        (SIMPLE_ALL_TITLE, SIMPLE_ALL_MESSAGE, SIMPLE_ALL_OK, False),
        (STRONG_REGENERATE_TITLE, STRONG_REGENERATE_MESSAGE, STRONG_REGENERATE_OK, True),
        (SIMPLE_MINUTES_TITLE, SIMPLE_MINUTES_MESSAGE, SIMPLE_MINUTES_OK, False),
    ]
    flat_app = " ".join(app.split())
    for text in TEXTS:
        assert flat_app.count(text) == 1, text

    # Ordem da tabela do §4.1: o forte é decidido antes do simples; sem ata nem edição, nada.
    _assert_in_order(prompt, (
        "const edited = Boolean(minutes && minutes.is_edited);",
        "const editing = Boolean(detail) && state.editing;",
        'if (action.type === "reprocess") {',
        "speaker.display_name !== speaker.default_label",
        "if (edited || renamed || editing) {",
        STRONG_REPROCESS_TITLE,
        "if (minutes) {", SIMPLE_ALL_TITLE,
        "return null;",
        "if (action.editedElsewhere || edited || editing) {",
        STRONG_REGENERATE_TITLE,
        "if (minutes) {", SIMPLE_MINUTES_TITLE,
        "return null;",
    ))

    # O rótulo do modo vem da mesma função usada no aviso de reinício.
    mode_label = (
        "const modeLabel = views.asrProviderLabel(provider || meeting.asr_provider, state.health);"
    )
    assert mode_label in reprocess
    assert 'replaceMinutesPrompt({ type: "reprocess", modeLabel }, ' in reprocess

    # A antiga opção por tela sumiu: nenhuma tela pode pular a pergunta.
    assert "confirmIfEdited" not in APP_JS
    assert "confirmIfEdited" not in VIEWS_JS

    # Perguntar vem antes de travar o botão, parar o áudio e enviar; cancelar só retorna.
    _assert_in_order(reprocess, (
        "replaceMinutesPrompt(",
        "await views.confirmWithDialog(dom.confirmDialog, {",
        "opener: button,",
        "return;",
        "button.disabled = true;",
        "stopPlayer();",
        "await callApi(() => api.reprocessMeeting(meeting.id, {",
    ))
    _assert_in_order(regenerate, (
        "replaceMinutesPrompt(",
        "await views.confirmWithDialog(dom.confirmDialog, {",
        "opener: button,",
        "return;",
        "button.disabled = true;",
        "await callApi(() => api.regenerateMinutes(",
    ))
    # Aceito pelo servidor, o editor aberto fecha; na falha, a edição aberta continua.
    _assert_in_order(reprocess, ("await callApi(", "state.editing = false;", "await loadMeeting("))
    _assert_in_order(
        regenerate,
        ("isCurrentMeeting(meetingId)", "state.editing = false;", "renderCurrentMeeting();"),
    )
    for handler in (reprocess, regenerate):
        catch = handler[handler.rindex("} catch (error) {"):]
        assert "state.editing" not in catch

    # O diálogo devolve o foco a quem o abriu, mesmo se o toque não focou o botão.
    confirm = _code(_function_source(VIEWS_JS, "export function confirmWithDialog("))
    assert 'cancelLabel = "Cancelar", opener = null }' in confirm
    assert "const returnTo = opener || document.activeElement;" in confirm
    assert "openDialog(dialog, { focus: cancel });" in confirm


def test_force_only_after_strong_prompt() -> None:
    """CA-DC17.6: `force: true` só depois do diálogo forte, inclusive no `409`."""
    regenerate = _code(_function_source(APP_JS, "async function handleRegenerate("))
    sends = re.findall(r"api\.regenerateMinutes\(meetingId, \{ force: ([^}]+?) \}\)", regenerate)
    assert sends == ["Boolean(prompt && prompt.strong), engine", "true, engine"]

    # O segundo envio só acontece no 409 `minutes_edited`, depois do forte confirmado.
    _assert_in_order(regenerate, (
        'error.status !== 409 || error.code !== "minutes_edited"',
        'replaceMinutesPrompt({ type: "regenerate", editedElsewhere: true }, state.detail)',
        "await views.confirmWithDialog(dom.confirmDialog, {",
        "return;",
        "api.regenerateMinutes(meetingId, { force: true, engine })",
    ))
    # `force` nunca vem de outra fonte (por exemplo, `is_edited` lido direto).
    assert "knownEdited" not in regenerate
    assert regenerate.count("force:") == 2
    assert "force" not in _code(_function_source(APP_JS, "async function handleReprocess("))
