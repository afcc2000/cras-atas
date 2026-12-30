"""Login do ChatGPT por codigo de dispositivo, pelo `codex app-server` (D12, plano 8.4).

So saem quatro metodos: `initialize`, `initialized`, `account/login/start`
(`chatgptDeviceCode`) e `account/login/cancel`. Nenhuma thread e aberta, pedidos do servidor
ficam sem resposta e nada e lido do CLI alem da resposta do login e do aviso de conclusao.

Link e codigo vivem so em memoria enquanto o estado e `pending`: nunca vao a log, banco,
disco, excecao ou `repr`. Um login por vez; a thread do login e a unica que grava o estado
final (o cancelamento antes de ela existir grava direto).
"""

from __future__ import annotations

import contextlib
import json
import re
import threading
import time
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Literal

from cras_atas import __version__
from cras_atas.schemas import AIStatus
from cras_atas.services.ai.connector import classify_message
from cras_atas.services.ai.process import IsolatedSession

OFFICIAL_URL = "https://auth.openai.com/codex/device"
ANSWER_SECONDS = 30.0
LOGIN_SECONDS = 900.0
CANCEL_SECONDS = 2.0
READY_WAIT_SECONDS = 35.0
JOIN_SECONDS = 5.0
_READ_SECONDS = 0.1
_CODE_PATTERN = re.compile(r"[A-Za-z0-9-]{1,32}")

ID_INITIALIZE, ID_START, ID_CANCEL = 0, 1, 2

LoginState = Literal["idle", "pending", "succeeded", "failed", "expired", "canceled"]
LoginError = Literal[
    "network", "login_unavailable", "unavailable", "cli_missing", "cli_unsupported"
]
OpenSession = Callable[[], AbstractContextManager[IsolatedSession]]
Publish = Callable[[LoginState, LoginError | None], None]
OnFinish = Callable[[str, str | None, int, Publish], None]


@dataclass(frozen=True, slots=True)
class LoginSnapshot:
    state: LoginState = "idle"
    login_id: str | None = None  # id do app; o do Codex nao sai daqui
    verification_url: str | None = field(default=None, repr=False)
    user_code: str | None = field(default=None, repr=False)
    expires_at: str | None = None
    error_code: LoginError | None = None


@dataclass(eq=False, slots=True)
class _Attempt:
    login_id: str
    previous: LoginSnapshot
    cancel: threading.Event = field(default_factory=threading.Event)
    ready: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None


class CodexLogin:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._snapshot = LoginSnapshot()
        self._attempt: _Attempt | None = None
        self._closed = False

    def __repr__(self) -> str:
        return "CodexLogin()"

    def snapshot(self) -> LoginSnapshot:
        with self._lock:
            return self._snapshot

    def reserve(self) -> str | None:
        """Toma o lugar do unico login. `None`: ja ha um pendente (ou o app esta parando)."""
        with self._lock:
            if self._closed or self._snapshot.state == "pending":
                return None
            login_id = uuid.uuid4().hex
            self._attempt = _Attempt(login_id, previous=self._snapshot)
            self._snapshot = LoginSnapshot("pending", login_id)
            return login_id

    def holds(self, login_id: str) -> bool:
        """A reserva continua valendo (ninguem cancelou)."""
        with self._lock:
            return self._snapshot.state == "pending" and self._snapshot.login_id == login_id

    def release(self, login_id: str) -> None:
        """Desiste antes de abrir processo: volta ao que era."""
        with self._lock:
            attempt = self._attempt
            if (
                attempt is not None
                and attempt.login_id == login_id
                and attempt.thread is None
                and self._snapshot.state == "pending"
            ):
                self._snapshot, self._attempt = attempt.previous, None

    def start(self, login_id: str, open_session: OpenSession, on_finish: OnFinish) -> LoginSnapshot:
        """Abre o processo numa thread e espera o codigo (ou o fim)."""
        with self._lock:
            attempt = self._attempt
            if attempt is None or attempt.login_id != login_id or self._snapshot.state != "pending":
                return self._snapshot  # cancelado antes de comecar
            attempt.thread = threading.Thread(
                target=self._run,
                args=(attempt, open_session, on_finish),
                name="ai-login",
                daemon=True,
            )
            attempt.thread.start()
        attempt.ready.wait(READY_WAIT_SECONDS)
        return self.snapshot()

    def cancel(self, timeout: float = JOIN_SECONDS) -> LoginSnapshot:
        """Encerra o login pendente; sem um, nada muda. Pode repetir."""
        with self._lock:
            attempt = self._attempt
            if attempt is None or self._snapshot.state != "pending":
                return self._snapshot
            attempt.cancel.set()
            thread = attempt.thread
            if thread is None:
                self._snapshot = LoginSnapshot("canceled", attempt.login_id)
        if thread is not None:
            thread.join(timeout)
        return self.snapshot()

    def shutdown(self, timeout: float = JOIN_SECONDS) -> None:
        with self._lock:
            self._closed = True
        self.cancel(timeout)

    # --- Thread do login -------------------------------------------------------------------

    def _run(self, attempt: _Attempt, open_session: OpenSession, on_finish: OnFinish) -> None:
        started = self._clock()
        state: LoginState = "failed"
        error: LoginError | None = "unavailable"
        try:
            with open_session() as session:
                state, error = self._talk(session, attempt, started)
        except Exception:  # nada do processo sobe, nem texto
            state, error = "failed", "unavailable"
        published = False

        def publish(final: LoginState, code: LoginError | None) -> None:
            nonlocal published
            with self._lock:
                self._snapshot = LoginSnapshot(final, attempt.login_id, error_code=code)
            published = True

        try:
            on_finish(state, error, max(0, int((self._clock() - started) * 1000)), publish)
        finally:
            if not published:  # `on_finish` nao terminou: nunca anuncia sucesso
                if state == "succeeded":
                    state, error = "failed", "unavailable"
                publish(state, error)
            attempt.ready.set()

    def _talk(
        self, session: IsolatedSession, attempt: _Attempt, started: float
    ) -> tuple[LoginState, LoginError | None]:
        client = {"name": "cras_atas", "title": "Cras Atas", "version": __version__}
        _send(session, "initialize", ID_INITIALIZE, {"clientInfo": client})
        codex_id: str | None = None
        while True:
            if attempt.cancel.is_set():
                _cancel(session, codex_id)
                return "canceled", None
            elapsed = self._clock() - started
            if elapsed >= LOGIN_SECONDS:
                _cancel(session, codex_id)
                return "expired", None
            if codex_id is None and elapsed >= ANSWER_SECONDS:
                return "failed", "unavailable"
            line = session.read_line(_READ_SECONDS)
            if line is None:
                continue
            if not line:  # o processo acabou
                return "failed", "unavailable"
            message = _parse(line)
            method, rid = message.get("method"), message.get("id")
            if method is None and rid in (ID_INITIALIZE, ID_START):
                if "error" in message:
                    return "failed", _error_code(message["error"])
                if rid == ID_INITIALIZE:
                    _send(session, "initialized")
                    _send(
                        session, "account/login/start", ID_START, {"type": "chatgptDeviceCode"}
                    )
                    continue
                codex_id = self._publish(attempt, message.get("result"), started)
                if codex_id is None:
                    return "failed", "unavailable"
            elif method == "account/login/completed" and rid is None and codex_id is not None:
                params = message.get("params")
                if not isinstance(params, dict) or params.get("loginId") != codex_id:
                    continue
                if params.get("success") is True:
                    return "succeeded", None
                return "failed", _error_code({"message": params.get("error")})

    def _publish(self, attempt: _Attempt, result: Any, started: float) -> str | None:
        """So o link oficial exato e um codigo simples chegam a tela."""
        if not isinstance(result, dict):
            return None
        url, code, codex_id = (result.get(k) for k in ("verificationUrl", "userCode", "loginId"))
        if url != OFFICIAL_URL or not isinstance(code, str) or not _CODE_PATTERN.fullmatch(code):
            return None
        if not isinstance(codex_id, str) or not codex_id:
            return None
        left = max(0.0, LOGIN_SECONDS - (self._clock() - started))  # o mesmo prazo do laco
        expires = datetime.now().astimezone() + timedelta(seconds=left)
        with self._lock:
            self._snapshot = replace(
                self._snapshot,
                verification_url=url,
                user_code=code,
                expires_at=expires.isoformat(timespec="seconds"),
            )
        attempt.ready.set()
        return codex_id


def _send(
    session: IsolatedSession,
    method: str,
    rid: int | None = None,
    params: dict[str, Any] | None = None,
) -> None:
    message: dict[str, Any] = {"method": method}
    if rid is not None:
        message["id"] = rid
    if params is not None:
        message["params"] = params
    session.send_line(json.dumps(message).encode("utf-8"))


def _cancel(session: IsolatedSession, codex_id: str | None) -> None:
    """Pede o cancelamento e espera a resposta por ate 2 s; o `close()` encerra de todo jeito."""
    if codex_id is None:
        return
    with contextlib.suppress(Exception):
        _send(session, "account/login/cancel", ID_CANCEL, {"loginId": codex_id})
        end = time.monotonic() + CANCEL_SECONDS
        while time.monotonic() < end:
            line = session.read_line(_READ_SECONDS)
            if line == b"" or (line and _parse(line).get("id") == ID_CANCEL):
                return


def _parse(line: bytes) -> dict[str, Any]:
    try:
        value = json.loads(line)
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def _error_code(error: Any) -> LoginError:
    """So o codigo; o texto do CLI e descartado."""
    message = error.get("message") if isinstance(error, dict) else None
    if isinstance(message, str) and classify_message(message) == AIStatus.NETWORK:
        return "network"
    return "login_unavailable"
