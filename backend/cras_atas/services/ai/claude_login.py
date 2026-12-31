"""Login do Claude pelo CLI oficial (D13, ADR-0020, plano 9.3), so com a opcao ligada.

So roda `claude auth login --claudeai`: le o link oficial da saida, escreve na entrada o
codigo que o dono colou e espera o processo terminar. O app nao le nem guarda credencial.

Link, codigo e `login_id` vivem so em memoria: nunca vao a log, banco, disco, argumento,
ambiente, excecao ou `repr`. Nenhum texto do CLI e guardado. Reserva, cancelamento e
parada sao os do `CodexLogin`.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from cras_atas.services.ai.codex_login import (
    ANSWER_SECONDS,
    LOGIN_SECONDS,
    CodexLogin,
    LoginError,
    LoginSnapshot,
    LoginState,
    OnFinish,
    OpenSession,
    _Attempt,
)
from cras_atas.services.ai.process import IsolatedSession

# (netloc, path) exatos: usuario, porta e outros hosts ficam de fora.
OFFICIAL_PAGES = frozenset(
    {("claude.ai", "/oauth/authorize"), ("claude.com", "/cai/oauth/authorize")}
)
REDIRECT_URI = "https://platform.claude.com/oauth/code/callback"
MAX_LINK_CHARS = 2048
CODE_ANSWER_SECONDS = 60.0  # depois de entregar o codigo, o CLI precisa terminar
END_SECONDS = 2.0
_READ_SECONDS = 0.1
_LINK_PATTERN = re.compile(r"[!-~]+")
# ASCII visivel, sem espaco e com um unico `#` separando as duas partes.
_CODE_PATTERN = re.compile(r'[!-"$-~]{1,512}#[!-"$-~]{1,512}')


def official_link(line: str) -> str | None:
    """A propria linha, so se for o link oficial de autorizacao; senao `None`."""
    if len(line) > MAX_LINK_CHARS or not _LINK_PATTERN.fullmatch(line) or "#" in line:
        return None
    try:
        parts = urlsplit(line)
        redirect = parse_qs(parts.query).get("redirect_uri")
    except ValueError:
        return None
    if parts.scheme != "https" or (parts.netloc, parts.path) not in OFFICIAL_PAGES:
        return None
    return line if redirect == [REDIRECT_URI] else None


def valid_code(code: str) -> bool:
    return _CODE_PATTERN.fullmatch(code) is not None


class ClaudeLogin(CodexLogin):
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__(clock)
        self._confirm: Callable[[], bool] = lambda: False
        self._sent: str | None = None  # `login_id` que ja recebeu um codigo
        self._code: tuple[str, bytes] | None = None  # ate a thread do login entregar

    def __repr__(self) -> str:
        return "ClaudeLogin()"

    def start(
        self,
        login_id: str,
        open_session: OpenSession,
        on_finish: OnFinish,
        *,
        confirm: Callable[[], bool],
    ) -> LoginSnapshot:
        """`confirm` diz se a conta ficou conectada depois que o CLI saiu com 0."""
        with self._lock:
            if self._attempt is not None and self._attempt.login_id == login_id:
                self._confirm, self._code = confirm, None
        return super().start(login_id, open_session, on_finish)

    def awaits_code(self, login_id: str) -> bool:
        with self._lock:
            return self._awaits(login_id)

    def submit(self, login_id: str, code: str) -> LoginSnapshot | None:
        """Guarda o codigo para a thread do login. `None`: este login nao espera codigo."""
        with self._lock:
            if not self._awaits(login_id):
                return None
            self._sent, self._code = login_id, (login_id, code.encode("ascii"))
            return self._snapshot

    def _awaits(self, login_id: str) -> bool:
        """Quem chama segura `_lock`."""
        current = self._snapshot
        return (
            current.state == "pending"
            and current.login_id == login_id
            and current.verification_url is not None
            and self._sent != login_id
        )

    def _take_code(self, login_id: str) -> bytes | None:
        with self._lock:
            if self._code is None or self._code[0] != login_id:
                return None
            data, self._code = self._code[1], None
            return data

    # --- Thread do login -------------------------------------------------------------------

    def _talk(
        self, session: IsolatedSession, attempt: _Attempt, started: float
    ) -> tuple[LoginState, LoginError | None]:
        try:
            return self._follow(session, attempt, started)
        finally:
            with self._lock:
                self._code = None  # codigo nao entregue nao fica na memoria

    def _follow(
        self, session: IsolatedSession, attempt: _Attempt, started: float
    ) -> tuple[LoginState, LoginError | None]:
        linked = False
        delivered: float | None = None
        while True:
            if attempt.cancel.is_set():
                return "canceled", None
            now = self._clock()
            if now - started >= LOGIN_SECONDS:
                return "expired", None
            if not linked and now - started >= ANSWER_SECONDS:
                return "failed", "unavailable"
            if delivered is not None and now - delivered >= CODE_ANSWER_SECONDS:
                return "failed", "unavailable"
            code = self._take_code(attempt.login_id)
            if code is not None:
                session.send_line(code)
                del code
                delivered = now
            line = session.read_line(_READ_SECONDS)
            if line is None:
                status = session.wait(0)  # um neto pode segurar a saida aberta
                if status is None:
                    continue
                return self._end(status, delivered is not None)
            if not line:  # fim da saida
                return self._end(session.wait(END_SECONDS), delivered is not None)
            text = line.decode("utf-8", "replace").strip()
            if linked or "https://" not in text:
                continue
            url = official_link(text)
            if url is None:
                return "failed", "unavailable"
            self._publish_link(attempt, url, started)
            linked = True

    def _end(self, status: int | None, delivered: bool) -> tuple[LoginState, LoginError | None]:
        if status == 0:
            if self._confirm():
                return "succeeded", None
            return "failed", "unavailable"
        if status is not None and delivered:
            return "failed", "code_rejected"
        return "failed", "unavailable"

    def _publish_link(self, attempt: _Attempt, url: str, started: float) -> None:
        left = max(0.0, LOGIN_SECONDS - (self._clock() - started))  # o mesmo prazo do laco
        expires = datetime.now().astimezone() + timedelta(seconds=left)
        with self._lock:
            self._snapshot = replace(
                self._snapshot,
                verification_url=url,
                expires_at=expires.isoformat(timespec="seconds"),
            )
        attempt.ready.set()

