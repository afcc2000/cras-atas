"""Ponto único que desliga a telemetria do ONNX Runtime (RNF-06, issue #157).

`ORT_DISABLE_TELEMETRY` é definida ao importar este módulo, antes de qualquer carga do ONNX
Runtime (`asr.py` o importa no topo). `disable_onnx_telemetry()` é chamada por cada motor de fala
antes da primeira sessão. O alcance real de cada mecanismo está em `Docs/PRIVACY.md`.
"""

from __future__ import annotations

import os

# Documentada no ONNX Runtime 1.32.0 para builds com o SDK 1DS; o backend ETW do Windows a ignora.
# https://github.com/microsoft/onnxruntime/blob/v1.32.0/docs/Privacy.md#disabling-telemetry
os.environ["ORT_DISABLE_TELEMETRY"] = "1"


def disable_onnx_telemetry() -> None:
    """Desliga os eventos do pacote `onnxruntime` (idempotente).

    Não alcança a cópia do ONNX Runtime que vem dentro do `sherpa-onnx`.
    """
    import onnxruntime

    onnxruntime.disable_telemetry_events()
