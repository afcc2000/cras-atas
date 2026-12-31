"""Escolha do motor da ata e corpo das rotas de IA (plano 4.6, fatia B1).

- `resolve_engine`: motor efetivo a partir do `.env`, do perfil do provedor e da linha de
  `ai_settings`. Qualquer duvida devolve o motor local.
- Modelos das rotas de D5. Ficam aqui, e nao em `schemas.py`, porque so as rotas de IA os
  usam e `schemas.py` nao faz parte desta fatia.

Nada aqui chama CLI, rede ou processo: so le o banco e constantes do codigo.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from typing import Annotated, Any, Literal

from pydantic import Field, StrictBool, StringConstraints

from cras_atas.config import Settings
from cras_atas.db import AISettings, Database, DatabaseError
from cras_atas.schemas import AIAvailability, AIStatus, MinutesProvider, _Model
from cras_atas.services.ai.contracts import (
    AI_CONSENT_VERSION,
    AI_EXPERIMENTAL_CONSENT_VERSION,
    AI_PROVIDERS,
    LOGIN_PROVIDERS,
    AIProvider,
    ProviderProfile,
    model_options,
)

LOCAL = MinutesProvider.LOCAL_EXTRACTIVE
ENV_PROVIDER = MinutesProvider.OPENAI_COMPATIBLE
USABLE_AVAILABILITIES: frozenset[AIAvailability] = frozenset(
    {AIAvailability.READY, AIAvailability.EXPERIMENTAL}
)

# Falha de leitura do banco: a ata continua local (regra 1 de 4.6).
_READ_ERRORS: tuple[type[BaseException], ...] = (
    sqlite3.Error,
    DatabaseError,
    OSError,
    ValueError,
)


class AIProviderOut(_Model):
    """Objeto de um provedor em `GET /ai`, `check` e `test`: so codigos, nunca texto."""

    id: AIProvider
    availability: AIAvailability
    status: AIStatus
    checked_at: str | None = None
    consent_version: str = AI_CONSENT_VERSION
    can_login: bool = False
    # Modelo da ata (ADR-0022). O valor do `.env` nunca sai.
    model: str | None = None
    model_options: list[str] = Field(default_factory=list)
    model_managed_by_env: bool = False
    model_unavailable: str | None = None


class AILoginOut(_Model):
    """Corpo das rotas de login (D12). Todas as chaves sempre presentes."""

    state: Literal["idle", "pending", "succeeded", "failed", "expired", "canceled"]
    login_id: str | None = None
    verification_url: str | None = None
    user_code: str | None = None
    expires_at: str | None = None
    error_code: str | None = None


class AIStateOut(_Model):
    """Corpo de `GET /ai`, `PUT /ai/active` e `DELETE /ai/active` (D5)."""

    active_provider: AIProvider | None = None
    managed_by_env: bool
    can_manage: bool
    consent_version: str
    providers: list[AIProviderOut]
    manage_blocked_reason: str | None = None
    consent_at: str | None = None
    consent_origin: str | None = None


class AITurnOnRequest(_Model):
    """Corpo de `PUT /ai/active`.

    `consent_accepted` e `training_setting_checked` aceitam `false` e campo ausente para
    que a rota responda `409 ai_consent_required` (CA-ATA-04), e nao `400`. So booleano
    JSON de verdade: `"yes"`, `"on"`, `"true"` ou `1` dao `400`.
    """

    provider: AIProvider
    consent_version: Annotated[str, StringConstraints(max_length=32)] = ""
    consent_accepted: StrictBool = False
    training_setting_checked: StrictBool = False

    def has_consent(self, expected: str = AI_CONSENT_VERSION) -> bool:
        return (
            self.consent_accepted is True
            and self.training_setting_checked is True
            and self.consent_version == expected
        )


class AIModelRequest(_Model):
    """Corpo de `PUT /ai/{provider}/model`. `null` volta ao padrao; a chave e obrigatoria."""

    model: str | None


def is_managed_by_env(settings: Settings) -> bool:
    """`CRAS_MINUTES_PROVIDER=openai_compatible` no `.env` ganha de qualquer escolha da tela."""
    return settings.minutes_provider == ENV_PROVIDER.value


def is_usable(profiles: Mapping[AIProvider, ProviderProfile], provider: str | None) -> bool:
    """`ready` ou `experimental` podem ser ligados ou usados (RF-12, D10)."""
    if provider not in AI_PROVIDERS:
        return False
    profile = profiles.get(provider)  # type: ignore[call-overload]
    return profile is not None and profile.availability in USABLE_AVAILABILITIES


def expected_consent_version(
    profiles: Mapping[AIProvider, ProviderProfile], provider: str | None
) -> str:
    """`2026-12-exp` quando o provedor esta em `experimental`, senao `2026-12` (D10)."""
    if provider in AI_PROVIDERS:
        profile = profiles.get(provider)  # type: ignore[call-overload]
        if profile is not None and profile.availability == AIAvailability.EXPERIMENTAL:
            return AI_EXPERIMENTAL_CONSENT_VERSION
    return AI_CONSENT_VERSION


def resolve_engine(
    settings: Settings,
    row: AISettings,
    profiles: Mapping[AIProvider, ProviderProfile],
) -> MinutesProvider:
    """Motor efetivo (regra 1 de 4.6 e D10). Sem todas as condicoes, `local_extractive`."""
    if is_managed_by_env(settings):
        return ENV_PROVIDER
    provider = row.active_provider
    if (
        provider is not None
        and is_usable(profiles, provider)
        and row.consent_version == expected_consent_version(profiles, provider)
        and (row.consent_version != AI_EXPERIMENTAL_CONSENT_VERSION or bool(row.consent_at))
        and bool(row.training_checked_at)
    ):
        return MinutesProvider(provider)
    return LOCAL


def read_engine(
    settings: Settings,
    db: Database,
    profiles: Mapping[AIProvider, ProviderProfile],
) -> tuple[MinutesProvider, int]:
    """`(motor, epoch)` lido do banco; erro de leitura vira motor local."""
    try:
        row = db.get_ai_settings()
        return resolve_engine(settings, row, profiles), int(row.epoch)
    except _READ_ERRORS:
        if is_managed_by_env(settings):
            return ENV_PROVIDER, 0
        return LOCAL, 0


def can_login(settings: Settings, provider: str) -> bool:
    """Se a tela oferece o login deste provedor neste PC."""
    return provider in LOGIN_PROVIDERS or (provider == "claude" and settings.ai_claude_login)


def model_fields(
    settings: Settings,
    db: Database,
    profiles: Mapping[AIProvider, ProviderProfile],
    provider: AIProvider,
) -> dict[str, Any]:
    """`model`, `model_options` e `model_managed_by_env`. Na etapa 1, so o Claude escolhe."""
    if provider != "claude":
        return {"model": None, "model_options": [], "model_managed_by_env": False}
    try:
        choice = db.get_ai_model_choice(provider)
    except _READ_ERRORS:
        choice = None
    options = () if is_managed_by_env(settings) else model_options(profiles, provider)
    return {
        "model": choice,
        "model_options": list(options),
        "model_managed_by_env": bool(settings.ai_claude_model.strip()),
    }


def build_state(
    settings: Settings,
    db: Database,
    profiles: Mapping[AIProvider, ProviderProfile],
    *,
    can_manage: bool,
    manage_blocked_reason: str | None = None,
) -> AIStateOut:
    """Estado salvo, sem chamar CLI nem rede. Sempre os dois provedores, nesta ordem."""
    row: AISettings | None = None
    try:
        row = db.get_ai_settings()
        engine = resolve_engine(settings, row, profiles)
    except _READ_ERRORS:
        engine = ENV_PROVIDER if is_managed_by_env(settings) else LOCAL
    try:
        saved = db.get_ai_provider_statuses()
    except _READ_ERRORS:
        saved = {}
    providers: list[AIProviderOut] = []
    for provider in AI_PROVIDERS:
        record = saved.get(provider)
        providers.append(
            AIProviderOut(
                id=provider,
                availability=profile_availability(profiles, provider),
                status=record.status if record is not None else AIStatus.UNKNOWN,
                checked_at=record.checked_at if record is not None else None,
                consent_version=expected_consent_version(profiles, provider),
                can_login=can_login(settings, provider),
                **model_fields(settings, db, profiles, provider),
            )
        )
    active: AIProvider | None = engine.value if engine.value in AI_PROVIDERS else None  # type: ignore[assignment]
    consent = row if active is not None else None
    return AIStateOut(
        active_provider=active,
        managed_by_env=is_managed_by_env(settings),
        can_manage=can_manage,
        consent_version=AI_CONSENT_VERSION,
        providers=providers,
        manage_blocked_reason=manage_blocked_reason,
        consent_at=consent.consent_at if consent is not None else None,
        consent_origin=(consent.consent_origin or "pc") if consent is not None else None,
    )


def profile_availability(
    profiles: Mapping[AIProvider, ProviderProfile], provider: AIProvider
) -> AIAvailability:
    profile = profiles.get(provider)
    if profile is None:
        return AIAvailability.NOT_EVALUATED
    return AIAvailability(profile.availability)
