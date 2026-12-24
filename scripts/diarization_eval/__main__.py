"""CLI do estudo: `uv run --locked python -m scripts.diarization_eval <comando>`.

Todos os subcomandos ficam registrados aqui desde a S1, com as opções do plano (4.2).
Cada um aponta para `cmd_<nome>` no módulo da fatia dona, importado só na hora de usar.
Assim as fatias S2 a S7 entregam o próprio módulo sem editar este arquivo.

Saídas: 0 ok; 1 falha inesperada; 2 uso ou pré-condição; 3 integridade; 4 janela ou
estado do PC; 5 parado a pedido.
"""

from __future__ import annotations

import argparse
import importlib
import sys
import traceback
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from scripts.diarization_eval import contracts

PACKAGE = "scripts.diarization_eval"


@dataclass(frozen=True)
class Command:
    module: str
    function: str
    slice: str
    help: str


def _command(name: str, module: str, slice_id: str, help_text: str) -> Command:
    return Command(
        module=f"{PACKAGE}.{module}",
        function="cmd_" + name.replace("-", "_"),
        slice=slice_id,
        help=help_text,
    )


COMMANDS: dict[str, Command] = {
    "prepare": _command("prepare", "integrity", "S1", "E0: baixa, confere e extrai"),
    "rehearsal": _command("rehearsal", "rehearsal", "S3", "ensaio curto (plano 5.1)"),
    "voices": _command("voices", "voice_check", "S2", "E1: checagem de vozes distintas"),
    "corpus": _command("corpus", "corpus", "S5", "E2: WAVs, gabaritos e manifesto"),
    "words": _command("words", "words", "S3", "E3: palavras congeladas"),
    "calibrate": _command("calibrate", "runner", "S3", "E4: grade, pontuação e escolha"),
    "measure": _command("measure", "runner", "S3", "E5: medição, uma repetição"),
    "ram": _command("ram", "runner", "S3", "E6: RAM na gravação de 60 min"),
    "extras": _command("extras", "runner", "S3", "E7: opcionais"),
    "status": _command("status", "runner", "S3", "o que falta e a previsão"),
    "publish": _command("publish", "publish", "S3", "consolida runs/ em Docs/avaliacoes"),
    "score": _command("score", "scoring_launch", "S4", "E8: DER, JER e acertos"),
    "crosscheck": _command("crosscheck", "crosscheck", "S6", "E8: conferência independente"),
    "gates": _command("gates", "gates", "S7", "E8: régua"),
    "report": _command("report", "report", "S7", "E8: relatório"),
    "check-isolation": _command(
        "check-isolation", "isolation", "S1", "arquivos alterados fora da lista do plano"
    ),
    "clean": _command("clean", "cleanup", "S1", "limpeza da pasta do estudo (simula sem --apply)"),
}

HEAVY_COMMANDS = ("words", "calibrate", "measure", "ram", "extras")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.diarization_eval",
        description="Estudo comparativo de separação de vozes (avaliar-diarizacao).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="<comando>")
    sub: dict[str, argparse.ArgumentParser] = {
        name: subparsers.add_parser(name, help=command.help, description=command.help)
        for name, command in COMMANDS.items()
    }

    sub["prepare"].add_argument(
        "--verify-remote",
        choices=["B"],
        default=None,
        help="baixa B de novo e só compara com o hash do manifesto",
    )
    for name in HEAVY_COMMANDS:
        sub[name].add_argument("--window", required=True, help="id da janela liberada na #163")
        sub[name].add_argument(
            "--until", required=True, help="fim da janela (data e hora, ISO 8601)"
        )
        sub[name].add_argument(
            "--retry-failed", action="store_true", help="roda de novo as execuções que falharam"
        )
    sub["measure"].add_argument(
        "--repetition", type=int, choices=[1, 2, 3], required=True, help="repetição da E5"
    )
    sub["report"].add_argument(
        "--check", action="store_true", help="regera e compara com o relatório versionado"
    )
    sub["check-isolation"].add_argument(
        "--base", required=True, help="ref de comparação, como origin/sandbox/avaliar-diarizacao"
    )
    sub["check-isolation"].add_argument(
        "--slice", default=None, help="confere também a lista da fatia (S1 a S7, X1 a X5)"
    )
    sub["clean"].add_argument("--apply", action="store_true", help="apaga de verdade")
    return parser


def _load(name: str) -> Callable[[argparse.Namespace], int]:
    command = COMMANDS[name]
    try:
        module = importlib.import_module(command.module)
    except ModuleNotFoundError as exc:
        if exc.name != command.module:
            raise
        raise contracts.UsageError(
            f"O comando {name} chega com a fatia {command.slice}; "
            f"{command.module} ainda não existe nesta branch."
        ) from exc
    handler = getattr(module, command.function, None)
    if handler is None:
        raise contracts.UsageError(
            f"O comando {name} chega com a fatia {command.slice}; "
            f"falta {command.function} em {command.module}."
        )
    return handler


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        handler = _load(args.command)
        return int(handler(args))
    except contracts.DiarEvalError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return int(exc.exit_code)
    except KeyboardInterrupt:
        print("Parado a pedido.", file=sys.stderr)
        return int(contracts.ExitCode.STOPPED)
    except Exception:
        traceback.print_exc()
        return int(contracts.ExitCode.FAILURE)


if __name__ == "__main__":
    raise SystemExit(main())
