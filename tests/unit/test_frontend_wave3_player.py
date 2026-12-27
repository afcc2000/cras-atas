"""Onda 3 / confianca-e-ergonomia-ui, fatia P1: módulo `frontend/js/player.js`.

Contrato do plan.md §4.6 (spec D4.3, RF-10; CA-46.1 e CA-46.4 no lado do módulo):

- módulo isolado, com URL, cross-origin e erro de mídia injetados; só app.js o importa (F3);
- `new Audio()` fora do DOM, `preload="none"`, fonte só no primeiro tocar, credenciais antes da
  fonte, duração do backend (nunca a do elemento de mídia);
- `playFrom` antes dos metadados guarda a posição e a aplica em `loadedmetadata`;
- controle deslizante acessível (setas, PageUp/PageDown, Home/End, `aria-valuetext`);
- `play()` rejeitado: `AbortError` ignorado, outro erro chama `onMediaError`;
- `stop()` solta o arquivo: `pause()`, remove a fonte, `load()`, esconde o erro, volta a 00:00;
- `setDisabled(true)` encerra um arraste em curso; o primeiro tocar no fim recomeça do zero;
- zero `innerHTML`, zero estilo inline;
- review do PR #91 (fechado na F3): teclas com modificador não movem o áudio; o arraste acaba
  em `stop()`, na troca de reunião e com o botão já solto; "Tentar de novo" devolve o foco ao
  Tocar; o controle deslizante tem alvo de 44 px e `touch-action: none`.

Sem Node no host: as checagens leem o código-fonte servido (mesmo padrão das fatias anteriores).
O comportamento no navegador real fica registrado no PR (tocar, pausar, avançar, erro e descarte).
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
PLAYER_PATH = FRONTEND / "js" / "player.js"
PLAYER_JS = PLAYER_PATH.read_text(encoding="utf-8")
SW_JS = (FRONTEND / "sw.js").read_text(encoding="utf-8")
APP_JS = (FRONTEND / "js" / "app.js").read_text(encoding="utf-8")
CSS = "\n".join(
    (FRONTEND / "css" / name).read_text(encoding="utf-8") for name in ("tokens.css", "app.css")
)
PUBLIC_METHODS = {"element", "load", "playFrom", "toggle", "stop", "setDisabled", "showError",
                  "isCurrentSource"}


def _code(source: str) -> str:
    """Código sem comentários de linha, para as checagens não casarem com a documentação."""
    return "\n".join(
        line for line in source.splitlines() if not line.lstrip().startswith(("//", "/**", "*"))
    )


CODE = _code(PLAYER_JS)


def _block(source: str, open_index: int) -> str:
    depth = 0
    for index in range(open_index, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[open_index:index + 1]
    raise AssertionError("bloco sem fechamento")


def _function(name: str) -> str:
    """Corpo de `function name(...) { ... }`, inclusive funções internas da fábrica."""
    match = re.search(rf"\bfunction {re.escape(name)}\([^)]*\)\s*\{{", CODE)
    assert match, f"função {name} ausente"
    return _block(CODE, match.end() - 1)


def _listener(event: str) -> str:
    match = re.search(rf'audio\.addEventListener\("{event}",\s*\([^)]*\)\s*=>\s*\{{', CODE)
    assert match, f"ouvinte {event} ausente"
    return _block(CODE, match.end() - 1)


def _if_block(body: str, condition: str) -> str:
    """Corpo de `if (condition) { ... }` dentro de `body`."""
    header = f"if ({condition}) "
    return _block(body, body.index(header + "{") + len(header))


def _ordered(body: str, *needles: str) -> None:
    positions = [body.find(needle) for needle in needles]
    assert all(position >= 0 for position in positions), (needles, positions)
    assert positions == sorted(positions), (needles, positions)


# --- Isolamento --------------------------------------------------------------------------------


def test_player_module_is_isolated_and_wired_only_by_app() -> None:
    imports = re.findall(r'^import .*?from "([^"]+)";', CODE, flags=re.MULTILINE)
    assert imports == ["./views.js"]
    assert 'import { el, formatClock, setButtonLabel } from "./views.js";' in CODE
    assert "api.js" not in CODE and "app.js" not in CODE
    assert re.findall(r"^export function (\w+)", CODE, flags=re.MULTILINE) == [
        "spokenClock",
        "createMeetingPlayer",
    ]
    returned = re.search(r"return \{\s*([\w,\s]+?)\s*\};\s*\}\s*$", CODE)
    assert returned, "a fábrica deve terminar devolvendo o objeto público"
    assert {name.strip() for name in returned.group(1).split(",") if name.strip()} == PUBLIC_METHODS

    # Ligado na ata pela F3 (plan.md §4.8): só app.js importa o módulo, uma vez, e ele entra no
    # App Shell sem trocar o CACHE_NAME.
    users = sorted(
        path.relative_to(FRONTEND).as_posix()
        for path in FRONTEND.rglob("*")
        if path.is_file() and path.suffix in {".js", ".html"} and path != PLAYER_PATH
        and "player.js" in path.read_text(encoding="utf-8")
    )
    assert users == ["js/app.js", "sw.js"], users
    assert APP_JS.count('from "./player.js";') == 1
    assert 'import { createMeetingPlayer } from "./player.js";' in APP_JS
    assert APP_JS.count("createMeetingPlayer(") == 1
    assert SW_JS.count('"/js/player.js",') == 1
    assert re.search(r'const CACHE_NAME = "cras-atas-shell-v\d+";', SW_JS)

    # Dependências injetadas, nunca globais da aplicação.
    signature = "createMeetingPlayer({ audioUrl, crossOrigin, onMediaError, onPlaybackChange }"
    assert f"function {signature} = {{}})" in CODE
    assert not re.search(r"\b(fetch|XMLHttpRequest|localStorage|sessionStorage|document\.cookie)\b",
                         CODE)


# --- CA-46.1: duração do backend e nada baixado antes de tocar ----------------------------------


def test_player_uses_backend_duration_and_no_preload() -> None:
    assert CODE.count("new Audio()") == 1
    assert 'audio.preload = "none";' in CODE
    # O elemento de áudio nunca entra no DOM: só `element` é reanexado pela tela.
    audio_var = r"(?<![\w.-])audio(?![\w-])"  # a variável, não "audio-player" nem "x.audio"
    assert not re.search(
        r"\b(append|appendChild|prepend|insertBefore|replaceChildren|replaceWith|before|after)"
        rf"\([^)]*{audio_var}",
        CODE,
    )
    assert not re.search(rf"\[[^\]]*{audio_var}[^\]]*\]", CODE), "audio em lista de filhos"
    assert 'createElement("audio")' not in CODE

    # Duração só do backend: `audio.duration` é Infinity em webm gravado no navegador.
    assert "audio.duration" not in CODE
    assert "durationSec = finiteSeconds(nextDurationSec);" in _function("load")
    render = _function("render")
    assert "Math.floor(durationSec)" in render
    assert "formatClock(durationSec)" in render

    # A fonte nasce em um só lugar, e esse lugar só é chamado por quem toca.
    assert len(re.findall(r"audio\.src\s*=", CODE)) == 1
    assert "audio.src = audioUrl(meetingId);" in _function("ensureSource")
    callers = {
        name for name in re.findall(r"\bfunction (\w+)\(", CODE)
        if name != "createMeetingPlayer" and "ensureSource()" in _function(name)
    }
    assert callers == {"playFrom", "resume"}
    load = _function("load")
    assert "ensureSource" not in load and "play(" not in load and "Playback" not in load

    # Credenciais (cookie da sessão) só quando a origem da API é outra, e antes da fonte.
    ensure = _function("ensureSource")
    _ordered(ensure, "wantsCredentials()", 'audio.crossOrigin = "use-credentials";',
             'audio.removeAttribute("crossorigin");', "audio.src = ")
    assert CODE.count('"use-credentials"') == 1


def test_play_from_before_metadata_keeps_position_and_plays_in_same_gesture() -> None:
    play_from = _function("playFrom")
    _ordered(play_from, "position = clamp(seconds);", "ensureSource();",
             "audio.readyState >= HAVE_METADATA", "audio.currentTime = position;",
             "pendingSeek = position;", "startPlayback();")
    assert "const HAVE_METADATA = 1;" in CODE
    assert "loadedmetadata" in CODE
    metadata = _listener("loadedmetadata")
    _ordered(metadata, "pendingSeek !== null", "audio.currentTime = pendingSeek;",
             "pendingSeek = null;")
    # Nada assíncrono entre o clique e o `play()`: o navegador exige o mesmo gesto.
    for name in ("playFrom", "resume", "toggle", "startPlayback"):
        body = _function(name)
        assert "await" not in body and "setTimeout" not in body and ".then(" not in body, name
    assert "async " not in CODE
    # Enquanto a posição pedida não foi aplicada, `timeupdate` não a sobrescreve.
    assert "pendingSeek !== null" in _listener("timeupdate")


# --- Controle deslizante e botões --------------------------------------------------------------


def test_player_slider_is_accessible() -> None:
    assert 'className: "audio-player glass screen-only"' in CODE
    assert '"aria-label": "Áudio da reunião"' in CODE
    assert 'el(\n    "section",' in CODE or 'el("section"' in CODE

    for attr in ('const slider = el("input"', 'type: "range"', 'min: "0"', 'step: "1"',
                 'input: handleSliderInput',
                 '"aria-valuetext"', '"aria-label": "Posição do áudio"'):
        assert attr in CODE, attr
    render = _function("render")
    assert "slider.max = String(max);" in render
    assert "slider.value = String(Math.floor(position));" in render
    assert "`${spokenClock(position)} de ${spokenClock(durationSec)}`" in render

    assert "const SEEK_STEP_SEC = 5;" in CODE
    assert "const SEEK_PAGE_SEC = 30;" in CODE
    keys = _function("handleSliderKey")
    for key, step in (("ArrowRight", "SEEK_STEP_SEC"), ("ArrowUp", "SEEK_STEP_SEC"),
                      ("ArrowLeft", "-SEEK_STEP_SEC"), ("ArrowDown", "-SEEK_STEP_SEC"),
                      ("PageUp", "SEEK_PAGE_SEC"), ("PageDown", "-SEEK_PAGE_SEC")):
        assert f"{key}: {step}," in keys, key
    assert 'event.key === "Home"' in keys and "seekTo(0);" in keys
    assert 'event.key === "End"' in keys and "seekTo(durationSec);" in keys
    assert "event.preventDefault();" in keys
    assert "if (disabled)" in keys

    # Ponteiro: arrastar também posiciona, sem tocar sozinho.
    for event in ("pointerdown", "pointermove", "pointerup", "pointercancel"):
        assert f"{event}:" in CODE, event
    seek = _function("seekTo")
    assert "play(" not in seek and "startPlayback" not in seek

    # Botão tocar/pausar: <button type="button">, que herda o alvo mínimo de 44 px do CSS base.
    assert 'const PLAY_LABEL = "Tocar";' in CODE
    assert 'const PAUSE_LABEL = "Pausar";' in CODE
    assert re.search(r'const toggleButton = el\("button", \{[^}]*attrs: \{ type: "button" \}',
                     CODE, flags=re.DOTALL)
    assert re.search(r"--target-min:\s*44px", CSS)
    assert re.search(r"button,[\s\S]*?\{\s*min-height: var\(--target-min\);", CSS)

    # Zero estilo inline e nenhuma API de HTML cru.
    assert not re.search(r"\.style\b|\bstyle\s*[:=]|cssText|setProperty\(", CODE)
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", PLAYER_JS)


def test_spoken_clock_reads_minutes_and_seconds() -> None:
    body = _function("spokenClock")
    assert "Math.max(0, Math.floor(Number(seconds) || 0))" in body
    assert 'padStart(2, "0")' in body
    # 65 -> "1 min 05 s"; 720 -> "12 min"; 7 -> "7 s"; 3725 -> "1 h 02 min 05 s".
    assert "`${minutes} min ${pad(secs)} s`" in body
    assert "`${minutes} min`" in body
    assert "`${secs} s`" in body
    assert "`${hours} h`" in body and "`${pad(minutes)} min`" in body
    assert '65 -> "1 min 05 s"' in PLAYER_JS
    # Com horas, os minutos aparecem se houver minutos OU segundos: 3605 -> "1 h 00 min 05 s".
    hours_branch = _if_block(body, "hours > 0")
    _ordered(hours_branch, "if (minutes > 0 || secs > 0) {", "`${pad(minutes)} min`",
             "if (secs > 0) {", "`${pad(secs)} s`")
    assert "&&" not in hours_branch


# --- CA-46.4: erro recuperável -----------------------------------------------------------------


def test_play_rejection_ignores_abort_and_reports_other_errors() -> None:
    start = _function("startPlayback")
    assert "audio.play()" in start
    assert 'error.name === "AbortError"' in start
    assert "mediaFailed();" in start
    # Rejeição de uma fonte já solta (stop, troca de reunião) não vira erro.
    assert "source !== generation" in start and "!sourceSet" in start

    failed = _function("mediaFailed")
    _ordered(failed, "if (errorReported)", "errorReported = true;", "audio.pause();",
             "reportMediaError(meetingId, source);")
    error = _listener("error")
    assert "if (sourceSet)" in error and "mediaFailed();" in error
    assert re.search(r'typeof onMediaError === "function" \? onMediaError', CODE)


def test_show_error_retry_and_disabled_state() -> None:
    show = _function("showError")
    assert "errorText.textContent = String(message || \"\");" in show
    assert "errorBox.hidden = false;" in show
    assert 'const RETRY_LABEL = "Tentar de novo";' in CODE
    assert re.search(r'role: "alert", hidden: true', CODE)
    retry = _function("retry")
    _ordered(retry, "releaseSource();", "resume();")
    # Depois de um erro, tocar de novo pede o arquivo outra vez.
    for name in ("playFrom", "resume"):
        _ordered(_function(name), "hideError();", "discardFailedSource();")

    disabled = _function("setDisabled")
    for needle in ("toggleButton.disabled = disabled;", "retryButton.disabled = disabled;",
                   "slider.disabled = disabled;",
                   'node.setAttribute("aria-disabled", "true");',
                   'node.setAttribute("aria-describedby", String(hintId));',
                   'node.removeAttribute("aria-describedby");', "audio.pause();"):
        assert needle in disabled, needle
    assert "if (!canPlay())" in _function("playFrom")
    assert "!disabled" in _function("canPlay")


def test_disabled_state_really_blocks_every_input() -> None:
    # O estado interno segue o argumento (não só os atributos): uma única atribuição fora do `let`.
    assignments = re.findall(r"(?<![\w.])disabled = [^;]+;", CODE)
    assert assignments == ["disabled = false;", "disabled = Boolean(nextDisabled);"], assignments
    assert "let disabled = false;" in CODE
    _ordered(_function("setDisabled"), "disabled = Boolean(nextDisabled);",
             "toggleButton.disabled = disabled;")
    # Cada entrada consulta o estado antes de agir.
    assert re.search(r"return !disabled && meetingId !== null;", _function("canPlay"))
    for name in ("toggle", "playFrom", "retry"):
        assert _function(name).lstrip("{ \n").startswith("if (!canPlay()) {"), name
    assert _function("handleSliderKey").lstrip("{ \n").startswith("if (disabled) {")
    assert _function("handlePointerDown").lstrip("{ \n").startswith(
        "if (disabled || event.button !== 0) {")


def test_toggle_pauses_when_playing_and_resumes_otherwise() -> None:
    toggle = _function("toggle")
    assert re.search(
        r"if \(sourceSet && !audio\.paused\) \{\s*audio\.pause\(\);\s*return;\s*\}\s*resume\(\);",
        toggle,
    ), toggle
    assert toggle.count("audio.pause()") == 1 and toggle.count("resume()") == 1


# --- Correções do QA (ciclo 1) -----------------------------------------------------------------


def test_disabling_mid_drag_ends_the_drag() -> None:
    # setDisabled(true) no meio de um arraste encerra o arraste e solta a captura do ponteiro.
    disabled = _function("setDisabled")
    assert re.search(r"if \(disabled\) \{[^}]*endDrag\(\);[^}]*\}", disabled), disabled
    end = _function("endDrag")
    _ordered(end, "if (!dragging)", "dragging = false;", "dragPointerId = null;",
             "slider.hasPointerCapture(pointerId)", "slider.releasePointerCapture(pointerId);")
    # Nenhum pointermove seguinte muda a posição: a guarda vem antes de qualquer seekTo.
    move = _function("handlePointerMove")
    guard_first = (
        r"^\{\s*if \(!dragging \|\| disabled\) \{\s*return;\s*\}\s*"
        r"if \(event\.buttons === 0\) \{\s*endDrag\(\);\s*return;\s*\}\s*seekTo\("
    )
    assert re.search(guard_first, move), move
    assert move.count("seekTo(") == 1
    # pointerup/pointercancel usam o mesmo caminho de encerramento.
    assert "endDrag();" in _function("handlePointerEnd")
    assert "dragging = false;" not in _function("handlePointerEnd")
    # Reabilitar não retoma o arraste: só um novo pointerdown liga `dragging` e guarda o ponteiro.
    assert len(re.findall(r"(?<![\w.])dragging = true;", CODE)) == 1
    _ordered(_function("handlePointerDown"), "if (disabled", "dragging = true;",
             "dragPointerId = event.pointerId;", "setPointerCapture(event.pointerId)")
    assert "dragging" not in disabled.replace("endDrag();", "")


def test_stop_hides_the_old_error_but_same_id_load_keeps_it() -> None:
    stop = _function("stop")
    _ordered(stop, "releaseSource();", "hideError();", "position = 0;", "render();")
    # stop() nunca mostra erro; a caixa só aparece por showError().
    assert "showError" not in stop and "errorBox.hidden = false" not in stop
    assert CODE.count("errorBox.hidden = false;") == 1
    assert "errorBox.hidden = false;" in _function("showError")
    hide = _function("hideError")
    assert "errorBox.hidden = true;" in hide and 'errorText.textContent = "";' in hide
    # load() com o mesmo id (renomear) não mexe no erro: hideError só ao trocar de reunião.
    load = _function("load")
    assert load.count("hideError();") == 1
    assert "hideError();" in _if_block(load, "id !== meetingId")


def test_first_play_at_the_end_starts_over() -> None:
    resume = _function("resume")
    _ordered(_if_block(resume, "!sourceSet"),
             "if (durationSec > 0 && position >= durationSec) {", "position = 0;",
             "ensureSource();", "pendingSeek = position > 0 ? position : null;")
    # playFrom(seconds) respeita a posição pedida, mesmo no fim.
    play_from = _function("playFrom")
    assert "position >= durationSec" not in play_from and "position = 0;" not in play_from


# --- Descarte: stop() solta o arquivo antes de excluir ou sair ---------------------------------


def test_player_stop_releases_the_source() -> None:
    release = _function("releaseSource")
    _ordered(release, "sourceSet = false;", "audio.pause();", 'audio.removeAttribute("src");',
             "audio.load();")
    assert "generation += 1;" in release
    stop = _function("stop")
    _ordered(stop, "releaseSource();", "position = 0;", "render();")
    # Sem fonte, nenhum evento de mídia é tratado como erro (o `load()` vazio dispara eventos).
    assert "if (sourceSet)" in _listener("error")
    assert "!sourceSet" in _listener("timeupdate")
    # Re-render da tela (renomear) chama load() com a mesma reunião: a reprodução continua.
    load = _function("load")
    _ordered(load, "if (id !== meetingId)", "releaseSource();", "meetingId = id;")
    assert load.count("releaseSource();") == 1


# --- Review do PR #91, fechado na F3 -----------------------------------------------------------


def test_slider_ignores_keys_with_modifiers() -> None:
    # Alt+Seta (voltar no navegador), Ctrl+Home, Cmd+Seta: atalhos do sistema, não do áudio.
    keys = _function("handleSliderKey")
    assert re.search(
        r"if \(event\.altKey \|\| event\.ctrlKey \|\| event\.metaKey "
        r"\|\| event\.shiftKey\) \{\s*return;\s*\}", keys
    ), keys
    _ordered(keys, "if (disabled)", "event.altKey", "const steps", "seekTo(",
             "event.preventDefault();")
    assert keys.count("event.preventDefault();") == 1


def test_drag_ends_on_stop_meeting_change_and_released_button() -> None:
    # stop() e a troca de reunião encerram o arraste antes de soltar o arquivo.
    stop = _function("stop")
    assert stop.lstrip("{ \n").startswith("endDrag();"), stop
    _ordered(stop, "endDrag();", "releaseSource();", "hideError();", "position = 0;")
    change = _if_block(_function("load"), "id !== meetingId")
    _ordered(change, "endDrag();", "releaseSource();", "meetingId = id;")
    assert _function("load").count("endDrag();") == 1
    # Botão solto fora da janela (sem pointerup): o próximo movimento encerra, sem mover.
    move = _function("handlePointerMove")
    buttons = _if_block(move, "event.buttons === 0")
    _ordered(buttons, "endDrag();", "return;")
    assert "seekTo(" not in buttons


def test_retry_moves_focus_to_play_button() -> None:
    # "Tentar de novo" some com o erro: o foco não pode cair no <body>.
    retry = _function("retry")
    _ordered(retry, "if (!canPlay())", "releaseSource();", "resume();", "toggleButton.focus();")
    assert retry.count(".focus(") == 1
    assert re.search(r"\[errorText, retryButton\]", CODE)


def test_slider_has_touch_target_and_no_touch_scroll() -> None:
    match = re.search(r"\.audio-player-slider \{([^}]*)\}", CSS)
    assert match, "regra .audio-player-slider ausente"
    rule = match.group(1)
    assert "touch-action: none;" in rule
    assert "min-height: var(--target-min);" in rule
    assert re.search(r"--target-min:\s*44px", CSS)
