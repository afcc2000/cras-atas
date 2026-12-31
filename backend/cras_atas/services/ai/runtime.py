"""Runtime da ata com IA: vaga unica, cancelamento, estado e parada (plano 4.6, fatia B1).

Regras de 4.6 que moram aqui:

1. Motor efetivo resolvido a cada pedido (`active`), sem gerador em cache.
2. Uma vaga para todo o app, usada por `generate`, `check` e `test`. `wait=True` confere o
   cancelamento a cada 0,2 s no maximo; `wait=False` com a vaga ocupada levanta
   `AiBusyError`. O prazo comeca quando a vaga e obtida e o `epoch` e conferido de novo
   nesse instante, antes de abrir processo.
3. Desligar grava o `epoch` novo e so depois encerra a chamada em andamento.
4. `check`, `test` e `generate` gravam `connected` ou um codigo de conexao. Os codigos que
   nao falam da conexao nao sobrescrevem o estado.
7. `shutdown` encerra a chamada em andamento; o app o chama antes do worker.

Login do ChatGPT (D12, plano 8.4): a vaga so cobre a verificacao previa; comecar o login
desliga o ChatGPT e apaga o aceite, porque a conta pode mudar.

Aceite, reserva do login e estado salvo so sao decididos e gravados sob `_choice`, com o que
esta gravado **naquele momento**. O CLI roda fora da trava, entao cada leitura da conta leva
um numero antes de comecar (o fim do login tambem): leitura mais antiga que a ja salva nao
grava nada. Ordem das travas: vaga, `_choice`, `_state` ou a do `CodexLogin`.

Nada aqui registra prompt, resposta, conta, caminho ou texto do CLI: so codigos.
"""

from __future__ import annotations

import contextlib
import logging
import math
import sqlite3
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from cras_atas.config import Settings
from cras_atas.db import Database, DatabaseError, now_iso
from cras_atas.logging_utils import LOGGER_NAME, log_event
from cras_atas.schemas import (
    AIAvailability,
    AIStatus,
    MeetingSourceType,
    MeetingStatus,
    MeetingSummaryOut,
    MinutesOut,
    MinutesProvider,
    SegmentOut,
    SpeakerOut,
)
from cras_atas.services.ai import minutes_ai, process
from cras_atas.services.ai.claude_login import ClaudeLogin
from cras_atas.services.ai.codex_login import (
    CodexLogin,
    LoginError,
    LoginSnapshot,
    OnFinish,
)
from cras_atas.services.ai.connector import CliConnector
from cras_atas.services.ai.contracts import (
    AI_PROVIDERS,
    EXPERIMENTAL_PROFILES,
    AiBusyError,
    AiCancelledError,
    AIProvider,
    ConnectorError,
    ExperimentalProfile,
    MinutesConnector,
    ProviderProfile,
    model_options,
    resolve_profiles,
    stored_model_name,
)
from cras_atas.services.ai.settings import (
    AIProviderOut,
    AIStateOut,
    build_state,
    can_login,
    expected_consent_version,
    is_usable,
    model_fields,
    profile_availability,
    read_engine,
)

SLOT_POLL_SEC = 0.2  # regra 2: consulta do cancelamento enquanto espera a vaga
TEST_MIN_INTERVAL_SEC = 30.0
TEST_MAX_TIMEOUT_SEC = 60.0  # spec, "Desempenho": teste de conexao ate 60 s
SHUTDOWN_WAIT_SEC = 5.0  # igual ao --timeout-graceful-shutdown do start-local.ps1
LOGIN_CHECKS = 3  # verificacoes por pedido de login, se outra leitura superar a dele
# Ja ha conta no CLI: o login pelo app nao comeca.
HAS_ACCOUNT = (AIStatus.CONNECTED, AIStatus.AUTH_METHOD_MISMATCH)

# Regra 4: nao falam da conexao; aparecem so na resposta. `unknown` = chamada interrompida.
NOT_PERSISTED: frozenset[AIStatus] = frozenset(
    {
        AIStatus.INVALID_OUTPUT,
        AIStatus.INPUT_TOO_LARGE,
        AIStatus.TIMEOUT,
        AIStatus.REFUSED,
        AIStatus.TURNED_OFF,
        AIStatus.UNKNOWN,
    }
)

# Estado salvo e so informativo: erro de banco ao grava-lo ou le-lo nunca derruba a chamada.
_STATUS_DB_ERRORS: tuple[type[BaseException], ...] = (sqlite3.Error, DatabaseError, OSError)

logger = logging.getLogger(f"{LOGGER_NAME}.ai")

StopReason = Literal["turned_off", "cancelled", "shutdown"]
CallKind = Literal["generate", "check", "test", "login"]


ModelSource = Literal["default", "app", "env"]


class _GenerationEpoch(int):
    """Valor numerico usado pelo banco, com os perfis da selecao que iniciou o pedido."""

    profiles: Mapping[AIProvider, ProviderProfile]

    def __new__(cls, epoch: int, profiles: Mapping[AIProvider, ProviderProfile]):
        selected = super().__new__(cls, epoch)
        selected.profiles = profiles
        return selected


class AiTestTooSoonError(Exception):
    """`test` repetido antes de 30 s (`429 ai_test_too_soon`)."""


class AiNotAvailableError(Exception):
    """Provedor fora de `ready`/`experimental` (`409 ai_not_available`)."""


class AiConsentRequiredError(Exception):
    """Teste experimental sem aceite valido do provedor solicitado."""


class AiAlreadyConnectedError(Exception):
    """Login pedido com conta ja conectada (`409 ai_already_connected`)."""


class AiLoginInProgressError(Exception):
    """Ja ha um login pendente (`409 ai_login_in_progress`)."""


class AiLoginDisabledError(Exception):
    """Login do Claude com a opcao desligada (`409 ai_login_disabled`)."""


@dataclass(eq=False, slots=True)
class _Call:
    """Uma chamada registrada, esperando a vaga ou dentro dela."""

    kind: CallKind
    meeting_id: str | None = None
    reason: StopReason | None = field(default=None)
    provider: AIProvider | None = None
    epoch: int | None = None  # so no `generate`: o aceite que autorizou a chamada

    def stop(self, reason: StopReason) -> None:
        # Cancelamento (nao gravar) vence `turned_off` (gravar a local com motivo).
        if self.reason is None or (self.reason == "turned_off" and reason != "turned_off"):
            self.reason = reason


# --- Pedido fixo do `test` ----------------------------------------------------------------
# Frase ficticia e curta: o teste nunca envia texto de reuniao do usuario.

_TEST_SPEAKER_KEY = "SPEAKER_00"
_TEST_TEXT = "Vamos testar a conexão do aplicativo."


def _test_request() -> tuple[MeetingSummaryOut, list[SpeakerOut], list[SegmentOut]]:
    meeting = MeetingSummaryOut(
        id="teste-de-conexao",
        title="Teste de conexão",
        source_type=MeetingSourceType.UPLOAD,
        audio_mime="audio/wav",
        audio_bytes=0,
        status=MeetingStatus.COMPLETED,
        progress_pct=100,
        stage_label="Concluída",
        created_at="2026-01-01T00:00:00Z",
        updated_at="2026-01-01T00:00:00Z",
    )
    speakers = [
        SpeakerOut(
            id="teste-falante",
            speaker_key=_TEST_SPEAKER_KEY,
            default_label="Falante 1",
            display_name="Falante 1",
            segment_count=1,
            talk_time_sec=3.0,
        )
    ]
    segments = [
        SegmentOut(
            id="teste-trecho",
            seq_index=0,
            start_sec=0.0,
            end_sec=3.0,
            speaker_key=_TEST_SPEAKER_KEY,
            speaker_name="Falante 1",
            text=_TEST_TEXT,
            confidence=1.0,
        )
    ]
    return meeting, speakers, segments


class RemoteActionLimiter:
    """Janela deslizante das acoes do celular pareado, somando todos os aparelhos."""

    def __init__(
        self,
        limit: int = 10,
        window_sec: float = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window_sec = window_sec
        self._clock = clock
        self._lock = threading.Lock()
        self._accepted: deque[float] = deque()

    def acquire(self) -> int:
        """`0` aceita e registra; senao, segundos para o `Retry-After`. Recusa nao conta."""
        with self._lock:
            now = self._clock()
            while self._accepted and now - self._accepted[0] >= self._window_sec:
                self._accepted.popleft()
            if len(self._accepted) < self._limit:
                self._accepted.append(now)
                return 0
            return max(1, math.ceil(self._accepted[0] + self._window_sec - now))


class AiRuntime:
    """Estado da conexao, vaga unica e cancelamento da IA para todo o app.

    `connectors` e `profiles` so sao passados por testes (`create_app(ai_connectors=...,
    ai_profiles=...)`). Sem eles, cada chamada monta um `CliConnector` novo a partir do
    `.env`, com o perfil do codigo.
    """

    def __init__(
        self,
        settings: Settings,
        db: Database,
        *,
        connectors: Mapping[AIProvider, MinutesConnector] | None = None,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._db = db
        self._connectors = dict(connectors) if connectors is not None else None
        self._injected_profiles = profiles
        self._clock = clock
        self._slot = threading.Lock()
        self._state = threading.Lock()  # protege _calls, _closed, _last_test e _last_read
        self._calls: list[_Call] = []
        self._closed = False
        self._last_test: float | None = None
        self.remote_limiter = RemoteActionLimiter(clock=clock)
        self.login = CodexLogin()
        self.claude_login = ClaudeLogin()
        self._login_gate = threading.Lock()  # um login por vez, somando os dois provedores
        self._choice = threading.Lock()  # decide e grava aceite, reserva do login e estado
        self._last_read = 0  # leituras da conta, na ordem em que comecaram
        self._saved_read: dict[AIProvider, int] = {}  # a do estado salvo (sob `_choice`)

    def __repr__(self) -> str:
        return "AiRuntime()"

    # --- Leitura -------------------------------------------------------------------------

    def _snapshot_profiles(self) -> Mapping[AIProvider, ProviderProfile]:
        """Uma fotografia dos perfis por pedido (4.12); testes com `profiles` usam o injetado."""
        if self._injected_profiles is not None:
            return self._injected_profiles
        return resolve_profiles(self._settings)

    @property
    def profiles(self) -> Mapping[AIProvider, ProviderProfile]:
        return self._snapshot_profiles()

    def active(self) -> tuple[MinutesProvider, int]:
        """Motor efetivo e `epoch`. Qualquer duvida: `local_extractive`."""
        profiles = self._snapshot_profiles()
        provider, epoch = read_engine(self._settings, self._db, profiles)
        return provider, _GenerationEpoch(epoch, profiles)

    def state(
        self,
        *,
        can_manage: bool,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
        manage_blocked_reason: str | None = None,
    ) -> AIStateOut:
        snapshot = self._snapshot_profiles() if profiles is None else profiles
        return build_state(
            self._settings,
            self._db,
            snapshot,
            can_manage=can_manage,
            manage_blocked_reason=manage_blocked_reason,
        )

    def is_usable(
        self,
        provider: str,
        *,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
    ) -> bool:
        snapshot = self._snapshot_profiles() if profiles is None else profiles
        return is_usable(snapshot, provider)

    # --- Ligar e desligar ----------------------------------------------------------------

    def turn_on(
        self, provider: AIProvider, consent_version: str, *, consent_origin: str = "pc"
    ) -> int:
        """Grava a escolha (novo `epoch`) e encerra a geracao feita com o `epoch` antigo."""
        with self._choice:
            # Com o login pendente a conta pode mudar: nada de escolha nem aceite gravados.
            login = self.claude_login if provider == "claude" else self.login
            if login.snapshot().state == "pending":
                raise AiLoginInProgressError
            epoch = self._db.turn_on_ai(provider, consent_version, consent_origin=consent_origin)
            # Ainda sob a trava: depois dela pode haver chamada de um aceite mais novo. As
            # deste aceite podem ter comecado logo apos a gravacao e seguem.
            self._stop_calls("turned_off", kinds=("generate",), before_epoch=epoch)
        return epoch

    def turn_off(self) -> int:
        """Regra 3: grava o `epoch` novo **antes** de encerrar a chamada em andamento."""
        return self._turn_off()[1]

    def disable(self) -> str | None:
        """`turn_off` que devolve o provedor desligado por este pedido, para o log."""
        return self._turn_off()[0]

    def _turn_off(self) -> tuple[str | None, int]:
        with self._choice:
            result = self._db.disable_ai()
            self._stop_calls("turned_off", kinds=("generate", "test"))
        return result

    def cancel_meeting(self, meeting_id: str) -> None:
        """Reuniao excluida: a chamada dela recebe `AiCancelledError` e nao grava nada."""
        with self._state:
            for call in self._calls:
                if call.meeting_id == meeting_id:
                    call.stop("cancelled")

    def shutdown(self) -> None:
        """Parada do app: recusa chamadas novas, encerra a atual e espera a vaga (ate 5 s)."""
        end = time.monotonic() + SHUTDOWN_WAIT_SEC
        with self._state:
            self._closed = True
            for call in self._calls:
                call.stop("shutdown")
        self.login.shutdown(SHUTDOWN_WAIT_SEC)
        self.claude_login.shutdown(SHUTDOWN_WAIT_SEC)
        if self._slot.acquire(timeout=max(0.0, end - time.monotonic())):
            self._slot.release()

    def set_model_choice(self, provider: AIProvider, model: str | None) -> None:
        """Vale para a proxima geracao; `None` volta ao padrao da conta."""
        self._db.set_ai_model_choice(provider, model)

    # --- Chamadas ------------------------------------------------------------------------

    def generate(
        self,
        *,
        provider: MinutesProvider | AIProvider,
        epoch: int,
        meeting: MeetingSummaryOut,
        speakers: Sequence[SpeakerOut],
        segments: Sequence[SegmentOut],
        cancelled: Callable[[], bool],
        wait: bool,
    ) -> MinutesOut:
        """Ata da IA validada. Levanta `ConnectorError`, `AiBusyError` ou `AiCancelledError`.

        `ConnectorError(turned_off)`: a IA foi desligada ou trocada antes ou durante a
        chamada; quem chama grava a ata local com esse motivo (4.7).
        """
        ai_provider = self._ai_provider(provider)
        call = _Call("generate", meeting_id=meeting.id, provider=ai_provider, epoch=epoch)
        self._register(call)
        try:
            self._acquire(call, cancelled, wait=wait)
            try:
                deadline = self._clock() + self._settings.ai_timeout_sec
                profiles = (
                    epoch.profiles
                    if isinstance(epoch, _GenerationEpoch)
                    else self._snapshot_profiles()
                )
                # Regra 2 e 4.12: uma fotografia por pedido confere o motor/epoch, monta o
                # conector e marca a ata.
                if read_engine(self._settings, self._db, profiles) != (
                    MinutesProvider(ai_provider),
                    epoch,
                ):
                    raise ConnectorError(AIStatus.TURNED_OFF)
                return self._run_generate(
                    call, ai_provider, profiles, meeting, speakers, segments, cancelled, deadline
                )
            finally:
                self._slot.release()
        finally:
            self._unregister(call)

    def check(self, provider: AIProvider) -> AIProviderOut:
        """Versao e forma de login, sem modelo. Aceito em `not_evaluated`."""
        ai_provider = self._ai_provider(provider)
        call = _Call("check")
        self._register(call)
        try:
            self._acquire(call, _never, wait=False)
            try:
                profiles = self._snapshot_profiles()
                read = self._next_read()
                try:
                    code = AIStatus(self._connector(ai_provider, profiles).check())
                except ConnectorError as exc:
                    code = exc.code
                except Exception:  # nada do conector sobe, nem texto
                    code = AIStatus.UNAVAILABLE
                if call.reason is not None:
                    code = AIStatus.UNKNOWN
                # O status do CLI nao mostra sessao expirada: so um uso de verdade a desfaz.
                return self._record(
                    ai_provider,
                    code,
                    profiles,
                    read,
                    keep_expired=True,
                )
            finally:
                self._slot.release()
        finally:
            self._unregister(call)

    def test(
        self,
        provider: AIProvider,
        *,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
    ) -> AIProviderOut:
        """Uma chamada minima com frase ficticia; guarda so o codigo. 30 s entre testes."""
        ai_provider = self._ai_provider(provider)
        snapshot = self._snapshot_profiles() if profiles is None else profiles
        if not is_usable(snapshot, ai_provider):
            raise AiNotAvailableError
        call = _Call("test", provider=ai_provider)
        self._register(call)
        try:
            if profile_availability(snapshot, ai_provider) == AIAvailability.EXPERIMENTAL:
                try:
                    row = self._db.get_ai_settings()
                except _STATUS_DB_ERRORS:
                    raise AiConsentRequiredError from None
                if (
                    row.active_provider != ai_provider
                    or row.consent_version != expected_consent_version(snapshot, ai_provider)
                    or not row.consent_at
                    or not row.training_checked_at
                ):
                    raise AiConsentRequiredError
            with self._state:
                now = self._clock()
                if self._last_test is not None and now - self._last_test < TEST_MIN_INTERVAL_SEC:
                    raise AiTestTooSoonError
                if not self._slot.acquire(blocking=False):
                    raise AiBusyError
                self._last_test = now
            try:
                read = self._next_read()
                code, unavailable = self._run_test(
                    call, ai_provider, snapshot, deadline=now + self._test_timeout()
                )
                if unavailable is not None:
                    # O modelo falhou, nao a conta: o estado salvo do provedor nao muda.
                    return self._provider_out(
                        ai_provider, code, snapshot, now_iso(), model_unavailable=unavailable
                    )
                return self._record(ai_provider, code, snapshot, read)
            finally:
                self._slot.release()
        finally:
            self._unregister(call)

    # --- Login pelo app (D12 e D13) ------------------------------------------------------

    def start_login(
        self,
        origin: str,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
    ) -> LoginSnapshot:
        """Verifica, desliga o ChatGPT e abre o login. A vaga nao fica presa nos 15 minutos."""
        provider: AIProvider = "chatgpt"
        snapshot = self._snapshot_profiles() if profiles is None else profiles
        if not is_usable(snapshot, provider):
            raise AiNotAvailableError

        def begin(login_id: str, connector: CliConnector, finished: OnFinish) -> LoginSnapshot:
            return self.login.start(login_id, lambda: self._app_server(connector), finished)

        return self._run_login(
            provider,
            origin,
            self.login,
            self.claude_login,
            lambda: self._connector(provider, snapshot),
            begin,
        )

    def start_claude_login(
        self,
        origin: str,
        profiles: Mapping[AIProvider, ProviderProfile] | None = None,
    ) -> LoginSnapshot:
        """Como o `start_login`, para o Claude: so com `CRAS_AI_CLAUDE_LOGIN` (D13)."""
        provider: AIProvider = "claude"
        if not self._settings.ai_claude_login:
            raise AiLoginDisabledError
        snapshot = self._snapshot_profiles() if profiles is None else profiles
        if not is_usable(snapshot, provider):
            raise AiNotAvailableError

        def begin(login_id: str, connector: CliConnector, finished: OnFinish) -> LoginSnapshot:
            return self.claude_login.start(
                login_id,
                lambda: self._auth_login(connector),
                finished,
                # Sem tomar a vaga: so versao e forma de login.
                confirm=lambda: connector.check() == AIStatus.CONNECTED,
            )

        return self._run_login(
            provider, origin, self.claude_login, self.login, self._claude_login_connector, begin
        )

    def _run_login(
        self,
        provider: AIProvider,
        origin: str,
        login: CodexLogin,
        other: CodexLogin,
        make_connector: Callable[[], MinutesConnector],
        begin: Callable[[str, CliConnector, OnFinish], LoginSnapshot],
    ) -> LoginSnapshot:
        login_id = self._reserve_login(provider, login, other)
        try:
            for _ in range(LOGIN_CHECKS):
                result = self._preflight_login(provider, make_connector)
                connector = self._authorize_login(provider, origin, login, login_id, *result)
                if connector is not None:
                    break
            else:
                raise AiBusyError
            if isinstance(connector, LoginSnapshot):
                return connector  # cancelado ou recusado antes de comecar
            log_event(logger, "ai_login_started", provider=provider, origin=origin)

            def finished(state: str, error_code: str | None, duration_ms: int) -> None:
                # O fim do login nao mexe na escolha: `turn_on` recusa enquanto `pending`.
                if state == "succeeded":
                    self._save_status(provider, AIStatus.CONNECTED, self._next_read())
                log_event(
                    logger,
                    "ai_login_finished",
                    provider=provider,
                    status=state,
                    error_code=error_code,
                    duration_ms=duration_ms,
                    origin=origin,
                )

            return begin(login_id, connector, finished)
        finally:
            login.release(login_id)  # sem efeito depois que o login comecou

    def _reserve(self, target: CodexLogin, other: CodexLogin) -> str | None:
        """`None`: um dos dois logins ja esta pendente."""
        with self._login_gate:
            if other.snapshot().state == "pending":
                return None
            return target.reserve()

    def _reserve_login(self, provider: AIProvider, login: CodexLogin, other: CodexLogin) -> str:
        """Confere o estado salvo e toma o login num passo so: `turn_on` nao grava no meio."""
        with self._choice:
            if self._saved_status(provider) in HAS_ACCOUNT:
                raise AiAlreadyConnectedError
            with self._state:
                if self._closed:
                    raise AiCancelledError
            login_id = self._reserve(login, other)
        if login_id is None:
            raise AiLoginInProgressError
        return login_id

    def _authorize_login(
        self,
        provider: AIProvider,
        origin: str,
        login: CodexLogin,
        login_id: str,
        connector: MinutesConnector | None,
        code: AIStatus,
        read: int,
    ) -> CliConnector | LoginSnapshot | None:
        """Decide sob `_choice` com a leitura mais nova da conta: a salva ou a deste pedido.

        Devolve o conector para comecar o login (aceite ja apagado), o `LoginSnapshot` da
        resposta ou `None`: outra leitura superou esta, que nao responde nem apaga nada, e a
        conta precisa ser verificada de novo. Pedido cancelado tambem nao grava nada.
        """
        with self._choice:
            if not login.holds(login_id):
                return login.snapshot()
            saved = self._saved_status(provider)
            if self._is_old(provider, read):
                if saved in HAS_ACCOUNT:
                    raise AiAlreadyConnectedError
                return None
            # O CLI nao mostra sessao expirada: `connected` so recusa sem esse estado salvo.
            refused = code in HAS_ACCOUNT and (code, saved) != (
                AIStatus.CONNECTED,
                AIStatus.SESSION_EXPIRED,
            )
            if refused or saved in HAS_ACCOUNT:  # um `connected` velho nao sobrevive a esta
                self._write_status(provider, code, read)
            if refused:
                raise AiAlreadyConnectedError
            if code not in (AIStatus.CONNECTED, AIStatus.NOT_LOGGED_IN, AIStatus.SESSION_EXPIRED):
                return LoginSnapshot("failed", error_code=_login_error(code))
            if not isinstance(connector, CliConnector):
                return LoginSnapshot("failed", error_code="unavailable")
            self._forget_choice(provider, origin)
            return connector

    def _preflight_login(
        self, provider: AIProvider, make_connector: Callable[[], MinutesConnector]
    ) -> tuple[MinutesConnector | None, AIStatus, int]:
        """Versao e forma de login, dentro da vaga, com o numero desta leitura."""
        call = _Call("login", provider=provider)
        self._register(call)
        try:
            self._acquire(call, _never, wait=False)
            try:
                connector = None
                read = self._next_read()
                try:
                    connector = make_connector()
                    code = AIStatus(connector.check())
                except ConnectorError as exc:
                    code = exc.code
                except Exception:  # nada do conector sobe, nem texto
                    code = AIStatus.UNAVAILABLE
                self._raise_if_stopped(call, _never)
                return connector, code, read
            finally:
                self._slot.release()
        finally:
            self._unregister(call)

    @staticmethod
    @contextlib.contextmanager
    def _app_server(connector: CliConnector) -> Iterator[process.IsolatedSession]:
        with process.call_workdir(connector._work_parent) as root:
            session = connector.open_app_server(root)
            try:
                yield session
            finally:
                session.close()

    @staticmethod
    @contextlib.contextmanager
    def _auth_login(connector: CliConnector) -> Iterator[process.IsolatedSession]:
        with process.call_workdir(connector._work_parent) as root:
            session = connector.open_auth_login(root)
            try:
                yield session
            finally:
                session.close()

    def _claude_login_connector(self) -> MinutesConnector:
        """Conector do login: versao exata do perfil experimental e nenhum modelo."""
        profile = EXPERIMENTAL_PROFILES["claude"]
        if self._connectors is None:
            return CliConnector(
                "claude", cli_path=self._settings.ai_claude_cli_path, profile=profile
            )
        connector = self._connectors.get("claude")
        if connector is None:
            raise ConnectorError(AIStatus.CLI_MISSING)
        if not isinstance(connector, CliConnector):
            return connector
        return CliConnector(
            "claude",
            cli_path=connector._cli_path,
            profile=profile,
            command_prefix=connector._prefix,
            work_parent=connector._work_parent,
            environ=connector._environ,
        )

    def _forget_choice(self, provider: AIProvider, origin: str) -> None:
        """Se `provider` esta ligado: desliga, apaga o aceite e para as chamadas dele.

        Quem chama segura `_choice` e ja conferiu a reserva.
        """
        try:
            if self._db.get_ai_settings().active_provider != provider:
                return
            self._db.turn_off_ai(forget_consent=True)
        except _STATUS_DB_ERRORS:
            _log_status_db_error("ai_choice_not_saved", provider, AIStatus.TURNED_OFF)
            raise
        self._stop_calls("turned_off", kinds=("generate", "test"), provider=provider)
        log_event(logger, "ai_disabled", provider=provider, origin=origin)

    # --- Interno -------------------------------------------------------------------------

    def _saved_status(self, provider: AIProvider) -> AIStatus | None:
        try:
            record = self._db.get_ai_provider_statuses().get(provider)
        except (*_STATUS_DB_ERRORS, ValueError):
            return None
        return record.status if record is not None else None

    def _test_timeout(self) -> float:
        """Prazo do `test`: `min(60, CRAS_AI_TIMEOUT_SEC)`. O `generate` usa o do `.env`."""
        return min(TEST_MAX_TIMEOUT_SEC, float(self._settings.ai_timeout_sec))

    @staticmethod
    def _ai_provider(provider: MinutesProvider | str) -> AIProvider:
        value = str(provider.value if isinstance(provider, MinutesProvider) else provider)
        if value not in AI_PROVIDERS:
            raise ValueError("provedor de IA desconhecido")
        return value  # type: ignore[return-value]

    def _model_for(
        self, provider: AIProvider, profiles: Mapping[AIProvider, ProviderProfile]
    ) -> tuple[str | None, ModelSource]:
        """Modelo desta chamada: `.env`, escolha salva (so Claude) ou padrao da conta."""
        raw = (
            self._settings.ai_claude_model
            if provider == "claude"
            else self._settings.ai_chatgpt_model
        )
        if raw.strip():
            return raw.strip(), "env"
        if provider != "claude":
            return None, "default"
        choice = self._db.get_ai_model_choice(provider)
        if choice is None:
            return None, "default"
        if choice not in model_options(profiles, provider):
            raise ConnectorError(AIStatus.UNAVAILABLE, model_unavailable=choice[:64])
        return choice, "app"

    def _connector(
        self,
        provider: AIProvider,
        profiles: Mapping[AIProvider, ProviderProfile],
        app_model: str | None = None,
    ) -> MinutesConnector:
        profile = profiles.get(provider)
        if provider == "claude":
            cli_path, raw_model = self._settings.ai_claude_cli_path, self._settings.ai_claude_model
        else:
            cli_path, raw_model = self._settings.ai_codex_cli_path, self._settings.ai_chatgpt_model
        configured_model = raw_model.strip() or None
        if isinstance(profile, ExperimentalProfile) and configured_model is not None:
            raise ConnectorError(AIStatus.TURNED_OFF)
        if self._connectors is not None:
            connector = self._connectors.get(provider)
            if connector is None:
                raise ConnectorError(AIStatus.CLI_MISSING)
            if isinstance(connector, CliConnector):
                return CliConnector(
                    provider,
                    cli_path=connector._cli_path,
                    model=configured_model or app_model or connector._model,
                    profile=profile,
                    command_prefix=connector._prefix,
                    work_parent=connector._work_parent,
                    environ=connector._environ,
                )
            return connector
        return CliConnector(
            provider,
            cli_path=cli_path,
            model=configured_model or app_model,
            profile=profile,
        )

    def _register(self, call: _Call) -> None:
        with self._state:
            if self._closed:
                raise AiCancelledError
            self._calls.append(call)

    def _unregister(self, call: _Call) -> None:
        with self._state:
            if call in self._calls:
                self._calls.remove(call)

    def _stop_calls(
        self,
        reason: StopReason,
        *,
        kinds: tuple[CallKind, ...],
        provider: AIProvider | None = None,
        before_epoch: int | None = None,
    ) -> None:
        """`before_epoch`: poupa as chamadas autorizadas por esse aceite."""
        with self._state:
            for call in self._calls:
                if call.kind not in kinds or provider not in (None, call.provider):
                    continue
                if before_epoch is not None and (call.epoch or 0) >= before_epoch:
                    continue
                call.stop(reason)

    @staticmethod
    def _raise_if_stopped(call: _Call, cancelled: Callable[[], bool]) -> None:
        if call.reason in ("cancelled", "shutdown") or cancelled():
            raise AiCancelledError
        if call.reason == "turned_off":
            raise ConnectorError(AIStatus.TURNED_OFF)

    def _acquire(self, call: _Call, cancelled: Callable[[], bool], *, wait: bool) -> None:
        self._raise_if_stopped(call, cancelled)
        if not wait:
            if not self._slot.acquire(blocking=False):
                raise AiBusyError
        else:
            while not self._slot.acquire(timeout=SLOT_POLL_SEC):
                self._raise_if_stopped(call, cancelled)
        try:
            self._raise_if_stopped(call, cancelled)
        except BaseException:
            self._slot.release()
            raise

    def _run_generate(
        self,
        call: _Call,
        provider: AIProvider,
        profiles: Mapping[AIProvider, ProviderProfile],
        meeting: MeetingSummaryOut,
        speakers: Sequence[SpeakerOut],
        segments: Sequence[SegmentOut],
        cancelled: Callable[[], bool],
        deadline: float,
    ) -> MinutesOut:
        def stop() -> bool:
            return call.reason is not None or cancelled()

        failure: ConnectorError | None = None
        result: MinutesOut | None = None
        read = self._next_read()
        source: ModelSource = "default"
        connector: MinutesConnector | None = None
        try:
            name, source = self._model_for(provider, profiles)
            connector = self._connector(provider, profiles, name if source == "app" else None)
            result = minutes_ai.generate(
                connector,
                meeting,
                speakers,
                segments,
                deadline=deadline,
                cancelled=stop,
            )
        except ConnectorError as exc:
            failure = exc
        except AiCancelledError:
            failure = None
        except Exception:  # erro inesperado vira codigo, sem texto
            failure = ConnectorError(AIStatus.UNAVAILABLE)
        # Parado durante a chamada: a resposta, se veio, e descartada.
        self._raise_if_stopped(call, cancelled)
        if failure is not None:
            if failure.model_unavailable is None:
                self._save_status(provider, failure.code, read)
            elif source == "env":  # o valor do `.env` nunca sai
                failure = ConnectorError(failure.code, model_unavailable="env")
            raise failure from None
        if result is None:  # conector cancelou sem pedido de parada: nao gravar
            raise AiCancelledError
        self._save_status(provider, AIStatus.CONNECTED, read)
        experimental = profile_availability(profiles, provider) == AIAvailability.EXPERIMENTAL
        model = getattr(connector, "_model", None)
        return result.model_copy(
            update={
                "provider_experimental": experimental,
                "model_requested": stored_model_name(model) if model else "default",
                "model_reported": getattr(connector, "reported_model", None),
            }
        )

    def _run_test(
        self,
        call: _Call,
        provider: AIProvider,
        profiles: Mapping[AIProvider, ProviderProfile],
        *,
        deadline: float,
    ) -> tuple[AIStatus, str | None]:
        """`(codigo, modelo indisponivel)`."""
        meeting, speakers, segments = _test_request()
        code = AIStatus.CONNECTED
        unavailable: str | None = None
        source: ModelSource = "default"
        try:
            name, source = self._model_for(provider, profiles)
            minutes_ai.generate(
                self._connector(provider, profiles, name if source == "app" else None),
                meeting,
                speakers,
                segments,
                deadline=deadline,
                cancelled=lambda: call.reason is not None,
            )
        except ConnectorError as exc:
            code = exc.code
            unavailable = exc.model_unavailable
        except AiCancelledError:
            code = AIStatus.UNKNOWN
        except Exception:
            code = AIStatus.UNAVAILABLE
        if call.reason == "turned_off":
            return AIStatus.TURNED_OFF, None
        if call.reason is not None:
            return AIStatus.UNKNOWN, None
        if unavailable is not None and source == "env":
            unavailable = "env"
        return code, unavailable

    def _next_read(self) -> int:
        """Numero de uma leitura da conta: antes de rodar o CLI ou no fim do login."""
        with self._state:
            self._last_read += 1
            return self._last_read

    def _is_old(self, provider: AIProvider, read: int) -> bool:
        """Outra leitura, comecada depois desta, ja foi salva. Quem chama segura `_choice`."""
        return read < self._saved_read.get(provider, 0)

    def _save_status(self, provider: AIProvider, code: AIStatus, read: int) -> None:
        with self._choice:
            self._write_status(provider, code, read)

    def _write_status(self, provider: AIProvider, code: AIStatus, read: int) -> bool:
        """Unico ponto que grava o estado da conta. Quem chama segura `_choice`.

        Falha do banco: registra so os codigos e segue.
        """
        if code in NOT_PERSISTED or self._is_old(provider, read):
            return False
        with self._state:
            if self._closed:
                return False
        self._saved_read[provider] = read  # mesmo se o banco falhar: as antigas nao valem mais
        try:
            self._db.save_ai_provider_status(provider, code)
        except _STATUS_DB_ERRORS:
            _log_status_db_error("ai_status_not_saved", provider, code)
            return False
        return True

    def _record(
        self,
        provider: AIProvider,
        code: AIStatus,
        profiles: Mapping[AIProvider, ProviderProfile],
        read: int,
        *,
        keep_expired: bool = False,
    ) -> AIProviderOut:
        """Grava se for codigo de conexao e devolve o objeto do provedor desta tentativa.

        Leitura antiga nao grava e a resposta traz o estado salvo, que e o que vale.
        `keep_expired`: `connected` nao desfaz um `session_expired` salvo.
        """
        saved = None
        with self._choice:
            old = code not in NOT_PERSISTED and self._is_old(provider, read)
            if (
                keep_expired
                and code == AIStatus.CONNECTED
                and self._saved_status(provider) == AIStatus.SESSION_EXPIRED
            ):
                code = AIStatus.SESSION_EXPIRED
            if old or self._write_status(provider, code, read):
                try:
                    saved = self._db.get_ai_provider_statuses().get(provider)
                except _STATUS_DB_ERRORS:
                    _log_status_db_error("ai_status_not_read", provider, code)
            if old:
                code = saved.status if saved is not None else AIStatus.UNKNOWN
        checked_at = saved.checked_at if saved is not None else now_iso()
        return self._provider_out(provider, code, profiles, checked_at)

    def _provider_out(
        self,
        provider: AIProvider,
        code: AIStatus,
        profiles: Mapping[AIProvider, ProviderProfile],
        checked_at: str,
        *,
        model_unavailable: str | None = None,
    ) -> AIProviderOut:
        return AIProviderOut(
            id=provider,
            availability=profile_availability(profiles, provider),
            status=code,
            checked_at=checked_at,
            consent_version=expected_consent_version(profiles, provider),
            can_login=can_login(self._settings, provider),
            model_unavailable=model_unavailable,
            **model_fields(self._settings, self._db, profiles, provider),
        )


def _never() -> bool:
    return False


def _login_error(code: AIStatus) -> LoginError:
    if code == AIStatus.CLI_MISSING:
        return "cli_missing"
    if code == AIStatus.CLI_UNSUPPORTED:
        return "cli_unsupported"
    return "network" if code == AIStatus.NETWORK else "unavailable"


def _log_status_db_error(event: str, provider: AIProvider, code: AIStatus) -> None:
    # Sem `exc_info` nem mensagem do banco: so o provedor e os codigos.
    log_event(
        logger,
        event,
        logging.WARNING,
        provider=provider,
        status=code.value,
        error_code="database_error",
    )
