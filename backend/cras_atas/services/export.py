"""Renderização segura de atas em Markdown e nomes de arquivo para exportação."""

from __future__ import annotations

import html
import json
import re
import unicodedata
from datetime import datetime, tzinfo

from cras_atas.schemas import (
    DEFAULT_OWNER_LABEL,
    EMPTY_SECTION_PLACEHOLDER,
    MeetingSummaryOut,
    MinutesOut,
    SegmentOut,
    SpeakerOut,
)

_MARKDOWN_INLINE_SPECIALS = re.compile(r"([\\`*_\[\]~|])")
_MARKDOWN_BLOCK_PREFIX = re.compile(r"(?m)^([ \t]*)(#{1,6}(?=[ \t])|[-+](?=[ \t])|\d+\.(?=[ \t]))")
_INVALID_FILENAME_CHARS = re.compile(r"[\x00-\x1f<>:\"/\\|?*]")
_REPEATED_DASHES = re.compile(r"-{2,}")
_WINDOWS_RESERVED_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{number}" for number in range(1, 10)),
    *(f"lpt{number}" for number in range(1, 10)),
}


def _escape_markdown(value: str | None) -> str:
    if not value:
        return ""
    escaped = html.escape(value, quote=False)
    escaped = _MARKDOWN_INLINE_SPECIALS.sub(r"\\\1", escaped)
    return _MARKDOWN_BLOCK_PREFIX.sub(r"\1\\\2", escaped)


def _format_created_at(value: str | None, *, tz: tzinfo | None = None) -> str:
    if not value:
        return ""
    try:
        created_at = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return _escape_markdown(value)

    if created_at.tzinfo is not None:
        created_at = created_at.astimezone(tz)
    return f"{created_at:%d/%m/%Y} às {created_at:%H:%M}"


def _format_timestamp(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds_part = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds_part:02d}"


def _format_duration(duration_sec: float | None) -> str:
    if duration_sec is None:
        return EMPTY_SECTION_PLACEHOLDER
    return _format_timestamp(duration_sec)


def render_minutes_markdown(
    meeting: MeetingSummaryOut,
    speakers: list[SpeakerOut],
    segments: list[SegmentOut],
    minutes: MinutesOut,
    include_transcript: bool = False,
) -> str:
    """Renderiza as cinco seções obrigatórias e opcionalmente a transcrição."""
    title = _escape_markdown(meeting.title) or "Ata de reunião"
    lines = [
        f"# {title}",
        "",
        "## Cabeçalho",
        f"- **Data e hora:** {_format_created_at(meeting.created_at)}",
        f"- **Duração:** {_format_duration(meeting.duration_sec)}",
        "",
        "## Participantes",
    ]

    if speakers:
        lines.extend(
            f"- {_escape_markdown(speaker.display_name or speaker.default_label)}"
            for speaker in speakers
        )
    else:
        lines.append(EMPTY_SECTION_PLACEHOLDER)

    summary = _escape_markdown(minutes.summary) or EMPTY_SECTION_PLACEHOLDER
    lines.extend(["", "## Resumo executivo", summary])
    lines.extend(["", "## Tópicos e decisões"])
    if minutes.topics_and_decisions:
        lines.extend(f"- {_escape_markdown(item.text)}" for item in minutes.topics_and_decisions)
    else:
        lines.append(EMPTY_SECTION_PLACEHOLDER)

    lines.extend(["", "## Ações e próximos passos"])
    if minutes.action_items:
        for item in minutes.action_items:
            entry = (
                f"- {_escape_markdown(item.action)} — "
                f"**Responsável:** {_escape_markdown(item.owner_label or DEFAULT_OWNER_LABEL)}"
            )
            if item.due_context:
                entry += f" — **Prazo/contexto:** {_escape_markdown(item.due_context)}"
            lines.append(entry)
    else:
        lines.append(EMPTY_SECTION_PLACEHOLDER)

    if include_transcript:
        speaker_names = {
            speaker.speaker_key: speaker.display_name or speaker.default_label
            for speaker in speakers
        }
        lines.extend(["", "## Transcrição diarizada"])
        if segments:
            for segment in sorted(
                segments, key=lambda item: (item.seq_index, item.start_sec, item.id)
            ):
                speaker_name = speaker_names.get(segment.speaker_key, segment.speaker_name)
                lines.append(
                    f"- [{_format_timestamp(segment.start_sec)} - "
                    f"{_format_timestamp(segment.end_sec)}] "
                    f"**{_escape_markdown(speaker_name)}:** {_escape_markdown(segment.text)}"
                )
        else:
            lines.append(EMPTY_SECTION_PLACEHOLDER)

    return "\n".join(lines).rstrip() + "\n"


def render_minutes_json(
    meeting: MeetingSummaryOut,
    speakers: list[SpeakerOut],
    segments: list[SegmentOut],
    minutes: MinutesOut,
    include_transcript: bool = False,
) -> str:
    """Renderiza uma representação JSON sem caminhos físicos ou segredos."""
    payload: dict[str, object] = {
        "meeting": meeting.model_dump(mode="json", exclude={"result_unseen"}),
        "speakers": [speaker.model_dump(mode="json") for speaker in speakers],
        # As marcas da ata com IA ficam fora: a exportação mantém as chaves de hoje.
        "minutes": minutes.model_dump(
            mode="json", exclude={"requested_provider", "fallback_reason", "provider_experimental"}
        ),
    }
    if include_transcript:
        payload["segments"] = [
            segment.model_dump(mode="json")
            for segment in sorted(
                segments, key=lambda item: (item.seq_index, item.start_sec, item.id)
            )
        ]
    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def safe_export_filename(title: str, ext: str = "md") -> str:
    """Cria um nome simples, sem caminhos, caracteres inválidos ou nomes reservados."""
    normalized_ext = ext.strip().lower().lstrip(".")
    if normalized_ext not in {"md", "json"}:
        raise ValueError("ext deve ser 'md' ou 'json'")

    normalized_title = unicodedata.normalize("NFKC", title or "")
    safe_chars = "".join(
        character if character.isalnum() or character in {"-", "_"} else "-"
        for character in _INVALID_FILENAME_CHARS.sub("-", normalized_title)
    )
    slug = _REPEATED_DASHES.sub("-", safe_chars).strip(" .-_")
    slug = slug[:80].rstrip(" .-_")
    if not slug:
        slug = "ata"
    if slug.casefold() in _WINDOWS_RESERVED_NAMES:
        slug = f"ata-{slug}"
    return f"{slug}.{normalized_ext}"
