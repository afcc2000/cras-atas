"""Textos públicos não prometem ausência total de telemetria (RNF-06, issue #157).

Frases de `intent/ajustes-avisos-ui/intent.md`, CA-148.3 a CA-148.5.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
PRIVACY = (ROOT / "Docs" / "PRIVACY.md").read_text(encoding="utf-8")


def test_readme_ressalva_a_telemetria_do_onnx_runtime() -> None:
    frase = (
        "sem GPU NVIDIA, CUDA ou conta de nuvem, e sem telemetria própria; a biblioteca "
        "ONNX Runtime, da Microsoft, tem telemetria que o app desativa só em parte "
        "([detalhes](Docs/PRIVACY.md#telemetria-do-onnx-runtime))"
    )
    assert frase in README.splitlines()[2]
    assert "conta de nuvem ou telemetria" not in README


def test_privacy_explica_o_sdk_1ds_depois_do_link_da_microsoft() -> None:
    frase = (
        "Apesar de o documento dizer que as releases oficiais para Windows usam o SDK 1DS, "
        "o pacote Python instalado não traz o coletor 1DS."
    )
    secao = PRIVACY.split("### Telemetria do ONNX Runtime", 1)[1].split("\n### ", 1)[0]
    assert frase in secao
    assert secao.index("docs/Privacy.md)") < secao.index(frase)


def test_privacy_nao_promete_ausencia_total_de_telemetria() -> None:
    frase = (
        "O aplicativo não foi projetado para enviar dados a serviços de publicidade, "
        "analytics ou telemetria própria. A biblioteca ONNX Runtime tem telemetria da "
        "Microsoft, [desativada só em parte](#telemetria-do-onnx-runtime)."
    )
    assert frase in PRIVACY
    assert "não usa telemetria" not in PRIVACY
    assert "Não há telemetria" not in PRIVACY
    assert "analytics ou telemetria." not in PRIVACY
