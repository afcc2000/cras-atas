"""Telas da D14 (ata só com IA, fatia N2; RF-19, CA-ATA-48)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


def test_no_local_engine_left() -> None:
    """CA-ATA-48: sem botão/atributo de motor local e sem 'motor local' em frontend/."""
    hits: list[str] = []
    for path in sorted(FRONTEND.rglob("*")):
        if not path.is_file() or path.suffix not in {".js", ".html", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        lower = text.lower()
        rel = path.relative_to(ROOT).as_posix()
        if "data-ai-local-engine" in text or "aiLocalEngine" in text:
            hits.append(f"{rel}: data-ai-local-engine")
        if "motor local" in lower:
            hits.append(f"{rel}: motor local")
        if "AI_LOCAL_ENGINE_LABEL" in text or "LOCAL_ENGINE_ENDING" in text:
            hits.append(f"{rel}: AI_LOCAL_ENGINE_LABEL/LOCAL_ENGINE_ENDING")
    assert hits == []


def test_texts_of_d14() -> None:
    """CA-ATA-48: textos obrigatórios da D14.6 nas telas e módulos do frontend."""
    ai_text = _read("frontend/js/ai-text.js")
    views = _read("frontend/js/views.js")
    app = _read("frontend/js/app.js")
    html = _read("frontend/index.html")
    api = _read("frontend/js/api.js")

    for phrase in (
        'ai_not_connected: "Nenhuma IA está conectada. Conecte uma em Ajustes para gerar a ata."',
        (
            'intro: "A ata só é escrita com IA. Sem ligar o Claude ou o ChatGPT, '
            'o app faz apenas a transcrição."'
        ),
        'summaryOff: "Desligada. As reuniões ficam só com a transcrição, sem ata."',
        'turnedOff: "IA desligada. As próximas reuniões ficam só com a transcrição."',
        '"Transcrição pronta. A ata só é gerada com IA, e nenhuma está conectada."',
        '"Conectar uma IA"',
        '"Depois de conectar, volte aqui e toque em Gerar ata."',
        '"Transcrição pronta, sem ata."',
        '"Sem IA conectada: você terá só a transcrição, sem ata."',
        '"Ata feita com a transcrição anterior"',
        '"A ata não foi gerada porque a IA foi desligada. A transcrição está salva."',
    ):
        assert phrase in ai_text, phrase

    assert '"Nenhum (sem IA conectada)"' in views
    assert '"Transcrição pronta"' in views
    assert '"Copiar transcrição"' in views
    assert '"Exportar transcrição"' in views
    assert "from_previous_transcript" in views
    assert "minutes_skip_reason" in views
    assert "Ata indisponível" not in views
    assert 'meeting.status === "failed" && detail.minutes' in views

    assert "NO_AI_BEFORE_ACTION_NOTICE" in app
    assert 'result.outcome === "not_generated"' in app
    assert 'error.code === "ai_not_connected"' in app
    assert '"A transcrição está sendo gerada."' in app
    assert "A ata está sendo gerada no PC." not in app

    assert "para transcrever e, com IA conectada, gerar a ata" in html
    assert 'engine === "local"' not in api
    assert "REGENERATE_DESCRIPTION_NO_AI" in app
    assert "REGENERATE_DESCRIPTION_WITH_AI" in app
    assert "REPROCESS_DESCRIPTION_NO_AI" in views
    assert "reprocessNoAiMessage" in app
    assert (
        "Sem IA conectada, só a transcrição é refeita; a ata atual fica, "
        "marcada como feita com a transcrição anterior."
    ) in ai_text
    assert "ai_local_engine" not in app.lower()


def test_how_to_connect() -> None:
    """CA-ATA-48: quando nenhum provedor pode ser ligado, Ajustes mostra os 3 passos."""
    ai_text = _read("frontend/js/ai-text.js")
    ai_settings = _read("frontend/js/ai-settings.js")

    for step in (
        "no .env do PC, CRAS_AI_EXPERIMENTAL=true (guia em Docs/ATA-COM-IA.md);",
        (
            "entrar na conta: ChatGPT pelo botão Entrar no app; Claude pelo botão Entrar, "
            "se a opção estiver ligada, ou pelo Claude Code no PC;"
        ),
        "Verificar e Ligar.",
    ):
        assert step in ai_text, step

    assert 'howToConnectTitle: "Como conectar"' in ai_text
    assert "ai-how-to-connect" in ai_settings
    assert "T.howToConnectSteps" in ai_settings
    assert 'item.availability === "ready" || item.availability === "experimental"' in ai_settings
