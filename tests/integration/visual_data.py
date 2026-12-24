"""Reuniões inventadas dos roteiros visuais (spec visual, "Dados de teste"). Nada é real.

Cada função devolve detalhes novos no formato de ``MeetingDetailResponse``, para a ``MockApi``.
Os nomes são os já usados nos testes da Onda 4.
"""

from __future__ import annotations

from typing import Any

from tests.integration.browser_harness import meeting_detail

NAMES = ("Ana", "Bruno", "Carla")
SENTENCES = (
    "Vamos combinar a próxima oficina.",
    "Pode ser na quinta pela manhã.",
    "A fila no balcão diminuiu nesta semana.",
    "Preciso confirmar o prazo das encomendas antes de avisar a equipe.",
    "Fico responsável por montar a escala do segundo caixa.",
    "Depois apresento o resultado do teste para todo mundo.",
)


def _with_talk(detail: dict[str, Any], speakers: int, utterances: int,
               duration_sec: float) -> dict[str, Any]:
    """Troca falantes e falas: ``utterances`` falas em rodízio, dentro de ``duration_sec``."""
    step = duration_sec / utterances
    detail["segments"] = [
        {
            "id": f"seg-{index + 1}",
            "seq_index": index,
            "start_sec": round(index * step, 2),
            "end_sec": round((index + 1) * step, 2),
            "speaker_key": f"SPEAKER_{index % speakers:02d}",
            "speaker_name": NAMES[index % speakers],
            "text": SENTENCES[index % len(SENTENCES)],
            "confidence": 0.9,
        }
        for index in range(utterances)
    ]
    detail["speakers"] = []
    for number, name in enumerate(NAMES[:speakers]):
        count = len(range(number, utterances, speakers))
        detail["speakers"].append({
            "id": f"spk-{number + 1}",
            "speaker_key": f"SPEAKER_{number:02d}",
            "default_label": f"Falante {number + 1}",
            "display_name": name,
            "segment_count": count,
            "talk_time_sec": round(count * step, 2),
        })
    detail["meeting"]["duration_sec"] = duration_sec
    return detail


def _action(action: str, speaker: int, due: str) -> dict[str, Any]:
    return {
        "action": action,
        "owner_speaker_key": f"SPEAKER_{speaker:02d}",
        "owner_label": NAMES[speaker],
        "due_context": due,
        "evidence_segment_ids": [f"seg-{speaker + 1}"],
    }


def curta() -> dict[str, Any]:
    """Ata pronta, 2 falantes, 1 decisão e 2 ações."""
    detail = _with_talk(
        meeting_detail("reuniao-curta", title="Reunião de exemplo do Projeto Ipê"), 2, 6, 180.0)
    detail["minutes"]["summary"] = "A equipe combinou a oficina e o aviso das encomendas."
    detail["minutes"]["action_items"] = [
        _action("Montar a escala do segundo caixa.", 0, "sexta-feira"),
        _action("Preparar o aviso sobre o prazo das encomendas.", 1, "amanhã"),
    ]
    return detail


def longa() -> dict[str, Any]:
    """Ata pronta, 3 falantes, 40 minutos, 80 falas."""
    detail = _with_talk(
        meeting_detail(
            "reuniao-longa",
            title="Planejamento do trimestre e revisão das entregas do Projeto Ipê",
        ),
        3, 80, 2400.0,
    )
    minutes = detail["minutes"]
    minutes["summary"] = " ".join(SENTENCES) * 3
    minutes["topics_and_decisions"] = [
        {"text": f"Decisão {number}: {sentence}", "evidence_segment_ids": [f"seg-{number}"]}
        for number, sentence in enumerate(SENTENCES, start=1)
    ]
    minutes["action_items"] = [
        _action(sentence, index % 3, "daqui a duas semanas")
        for index, sentence in enumerate(SENTENCES)
    ]
    return detail


def falha() -> dict[str, Any]:
    return meeting_detail("reuniao-falha", title="Balanço fictício com falha", status="failed",
                          minutes=False, error_code="processing_failed")


def sem_fala() -> dict[str, Any]:
    detail = meeting_detail("reuniao-sem-fala", title="Gravação fictícia sem fala",
                            status="failed", minutes=False, error_code="no_speech_detected")
    detail["speakers"], detail["segments"] = [], []
    return detail


def processando() -> dict[str, Any]:
    """Transcrição em andamento, 45%."""
    detail = meeting_detail("reuniao-processando", title="Alinhamento fictício em andamento",
                            status="transcribing", minutes=False)
    detail["meeting"].update(progress_pct=45, stage_label="Transcrevendo a fala")
    detail["speakers"], detail["segments"] = [], []
    return detail


# Os cinco estados da etiqueta (DC-14) nas primeiras posições; o resto é ata pronta.
_HISTORY_STATES = {2: "nova", 3: "processando", 4: "falha", 5: "sem-fala", 15: "falha"}
# Mais recentes primeiro: 9 em novembro, 12 em outubro e 2 em setembro. Com 20 por página, a
# virada de outubro para setembro cai dentro da segunda.
_HISTORY_DATES = (
    [f"2026-11-{day:02d}" for day in range(27, 9, -2)]
    + [f"2026-10-{day:02d}" for day in range(28, 4, -2)]
    + ["2026-09-18", "2026-09-04"]
)


def historico_23() -> list[dict[str, Any]]:
    """23 reuniões em três meses, com os cinco estados e uma "nova"; da mais nova à mais antiga."""
    makers = {"processando": processando, "falha": falha, "sem-fala": sem_fala}
    items = []
    for number, date in enumerate(_HISTORY_DATES, start=1):
        state = _HISTORY_STATES.get(number)
        detail = makers[state]() if state in makers else meeting_detail("historico")
        topic = "Revisão das entregas" if number % 4 == 0 else "Reunião fictícia"
        stamp = f"{date}T10:00:00Z"
        detail["meeting"].update(
            id=f"historico-{number:02d}",
            title=f"{topic} {number:02d} do Projeto Ipê",
            created_at=stamp,
            updated_at=stamp,
            result_unseen=state == "nova",
        )
        items.append(detail)
    return items
