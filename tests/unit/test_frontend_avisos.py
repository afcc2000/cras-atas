"""Textos aprovados na #148 e versões da auditoria de telemetria."""

import json
import tomllib
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESCRIPTION = (
    "Grave ou importe reuniões presenciais em português e transforme a gravação "
    "em uma ata editável."
)
README_TELEMETRY = (
    "sem GPU NVIDIA, CUDA ou conta de nuvem, e sem telemetria própria; "
    "a biblioteca ONNX Runtime, da Microsoft, tem telemetria que o app desativa só em parte "
    "([detalhes](Docs/PRIVACY.md#telemetria-do-onnx-runtime))"
)
WINDOWS_TELEMETRY = (
    "Apesar de o documento dizer que as releases oficiais para Windows usam o SDK 1DS, "
    "o pacote Python instalado não traz o coletor 1DS."
)
PRIVACY_TELEMETRY = (
    "O aplicativo não foi projetado para enviar dados a serviços de publicidade, analytics "
    "ou telemetria própria. A biblioteca ONNX Runtime tem telemetria da Microsoft, "
    "[desativada só em parte](#telemetria-do-onnx-runtime)."
)


class _Descriptions(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.values = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "meta" and attributes.get("name") == "description":
            self.values.append(attributes.get("content"))


def test_app_description_is_true_in_every_mode() -> None:
    descriptions = _Descriptions()
    descriptions.feed((ROOT / "frontend/index.html").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "frontend/manifest.webmanifest").read_text(encoding="utf-8"))
    assert descriptions.values == [DESCRIPTION]
    assert manifest["description"] == DESCRIPTION


def test_readme_and_privacy_describe_onnx_telemetry() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()[2]
    privacy = (ROOT / "Docs/PRIVACY.md").read_text(encoding="utf-8")
    intro = privacy.split("### Telemetria do ONNX Runtime\n", 1)[1].split("\n### ", 1)[0]
    assert README_TELEMETRY in readme
    assert "conta de nuvem ou telemetria" not in readme
    assert WINDOWS_TELEMETRY in intro
    assert PRIVACY_TELEMETRY in privacy


def test_privacy_versions_match_the_lockfile() -> None:
    privacy = (ROOT / "Docs/PRIVACY.md").read_text(encoding="utf-8")
    packages = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))["package"]
    versions = {package["name"]: package.get("version") for package in packages}
    message = "Reconferir a frase do CA-148.4 com os pacotes da versão instalada."
    assert f"/onnxruntime/blob/v{versions['onnxruntime']}/docs/Privacy.md" in privacy, message
    assert f"`sherpa-onnx` ({versions['sherpa-onnx']})" in privacy, message
