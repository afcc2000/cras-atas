"""Ensaio curto (plano 5.1): o caminho inteiro numa gravação de ~45 s, antes de qualquer janela.

Tudo fica em `<cache>/rehearsal/`, marcado `dry_run: true`. Nenhum número nem parâmetro sai
daqui. O que é de outra fatia (vozes, corpus, pontuação, conferência, régua, relatório) entra
por `Tools`, importado só na hora de usar.

A pontuação precisa do ambiente próprio: este módulo também roda lá dentro, com
`python -m scripts.diarization_eval.rehearsal <pasta>`. Por isso o topo usa só o que os dois
ambientes têm.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

from scripts.diarization_eval import contracts

VOICES_PER_ENGINE = ("maria", "daniel", "cadu", "supertonic-0")  # SAPI, WinRT, Piper, Supertonic
CORPUS_VOICES = ("cadu", "faber")
PHRASE = "Vamos repassar as tarefas combinadas."
RECORDING = contracts.REHEARSAL_RECORDING
MEASURED = (("A055", "A"), ("Bcal", "B"), ("Ccal", "C"))


@dataclass
class Tools:
    """As peças que o ensaio atravessa. Os testes trocam por falsas."""

    speak: Callable[[str, str, Path], tuple[Any, int]]  # voz, texto, cache -> (amostras, Hz)
    corpus: Callable[[contracts.StudyCache, Path], dict]  # grava WAV e gabarito; devolve a entrada
    transcribe: Callable[[Path], list[dict]]  # WAV -> palavras
    score: Callable[[contracts.StudyCache, Path], None]  # grava pontuacao.json e calibracao.json
    conclude: Callable[[Path], None]  # conferência, régua e relatório de rascunho
    clean: Callable[[], int]


def neighbor(candidate: str) -> str:
    """O segundo ponto da calibração de 2 pontos: o seguinte ao padrão na grade."""
    grid = contracts.GRIDS[candidate]
    points = grid.points()
    return points[points.index(grid.default) + 1]


def _speak(voice_id: str, text: str, cache_root: Path) -> tuple[Any, int]:
    from scripts.diarization_eval import voices

    voice = next(item for item in voices.load_voices() if item["id"] == voice_id)
    return voices._default_engine(voice, text, cache_root)  # sem o cache de falas


def _corpus(cache: contracts.StudyCache, folder: Path) -> dict:
    from scripts.diarization_eval import corpus, voices

    path = contracts.FIXTURES_DIR / "roteiros" / f"{RECORDING}.json"
    text = path.read_text(encoding="utf-8")
    ids = {name: contracts.voice_id(n) for n, name in enumerate(CORPUS_VOICES, 1)}
    recording = corpus.build_recording(
        json.loads(text),
        voices=list(CORPUS_VOICES),
        voice_ids=ids,
        synthesize=lambda voice, line: voices.synthesize(voice, line, cache_dir=cache.root),
    )
    wav = folder / "wav" / f"{RECORDING}.wav"
    wav.parent.mkdir(parents=True, exist_ok=True)
    corpus.write_wav(wav, recording.pcm)
    rttm = recording.rttm()
    (folder / "gabaritos").mkdir(exist_ok=True)
    (folder / "gabaritos" / f"{RECORDING}.rttm").write_text(rttm, encoding="utf-8")
    wav_sha256 = _file_sha256(wav)
    script_sha256 = contracts.text_sha256(text)
    turns = json.dumps(
        {
            "schema": 1,
            "inputs": {},
            "recording": RECORDING,
            "wav_sha256": wav_sha256,
            "script_sha256": script_sha256,
            "turns": recording.turns,
        }
    )
    (folder / "gabaritos" / f"{RECORDING}.json").write_text(turns, encoding="utf-8")
    return {
        "id": RECORDING,
        "set": "ensaio",
        "voices": sorted(ids.values()),
        "duration": recording.duration,
        "overlap": 100 * recording.overlap,
        "supertonic_share": 0.0,
        "wav_sha256": wav_sha256,
        "rttm_sha256": contracts.text_sha256(rttm),
        "turns_sha256": contracts.text_sha256(turns),
        "script_sha256": script_sha256,
    }


def _file_sha256(path: Path) -> str:
    from scripts.diarization_eval import integrity

    return integrity._digest(path)[1]


def _transcribe(wav: Path) -> list[dict]:
    from scripts.diarization_eval import words, worker

    return words.words_of(words.create_transcriber()(worker.read_wav(wav)))


def _score(cache: contracts.StudyCache, folder: Path) -> None:
    env = {
        **os.environ,
        **contracts.OFFLINE_ENV,
        "UV_PROJECT_ENVIRONMENT": str(cache.sub("scoring-venv")),
        "UV_CACHE_DIR": str(cache.sub("uv")),
    }
    command = ["uv", "run", "--project", "scripts/diarization_eval/scoring", "--locked"]
    command += ["--offline", "python", "-m", "scripts.diarization_eval.rehearsal", str(folder)]
    done = subprocess.run(  # noqa: S603 - uv, sem shell, pasta do estudo
        command, cwd=contracts.REPO_ROOT, env=env, check=False
    )
    if done.returncode != 0:
        raise contracts.DiarEvalError(f"A pontuação do ensaio saiu com código {done.returncode}.")


def _read_rttm(folder: Path) -> list[tuple[float, float, str]]:
    lines = (folder / "gabaritos" / f"{RECORDING}.rttm").read_text(encoding="utf-8").splitlines()
    fields = [line.split() for line in lines if line.strip()]
    return [(float(f[3]), float(f[3]) + float(f[4]), f[7]) for f in fields]


def _conclude(folder: Path) -> None:
    """Conferência (S6), régua e relatório de rascunho (S7) com os dados do ensaio."""
    from scripts.diarization_eval import crosscheck, gates, report, runner

    def load(name: str) -> dict:
        return json.loads((folder / name).read_text(encoding="utf-8"))

    manifest, scores = load("manifesto.json"), load("pontuacao.json")
    calibration = load("calibracao.json")
    runs = runner.load_results(folder / "runs")
    duration = manifest["recordings"][-1]["duration"]
    reference = _read_rttm(folder)
    items = []
    for row in scores["runs"]:
        run = next(
            item
            for item in runs
            if (item.spec.variant, item.spec.repetition) == (row["variant"], 1)
        )
        checked = crosscheck.score(reference, run.turns, duration).der
        difference = abs(row["der"] - checked)
        items.append(
            {
                "item": f"der {row['variant']}",
                "official": row["der"],
                "checked": checked,
                "difference": difference,
                "ok": difference <= crosscheck.TOLERANCE_PP,
            }
        )
    check = {"schema": 1, "inputs": {}, "items": items}
    (folder / "conferencia.json").write_text(json.dumps(check), encoding="utf-8")
    if not all(item["ok"] for item in items):
        raise contracts.IntegrityError("A conferência independente não bateu no ensaio.")

    unknown = {"value": None, "evidence": [], "filled_by": "ensaio", "checked_by": None}
    facts = ("commercial_license", "no_account_or_token", "no_new_telemetry")
    declarations = {
        "candidates": {
            name: {fact: {**unknown, "date": ""} for fact in facts}
            for name in contracts.CANDIDATES
        }
    }
    # A régua e o relatório (S7) leem os campos do `RunSpec` no mesmo nível do resultado.
    data = [{**item.to_dict(), **item.spec.to_dict()} for item in runs]
    ruler = gates.evaluate(
        manifest=manifest,
        calibration=calibration,
        scores=scores,
        runs=data,
        declarations=declarations,
        draft=True,
    )
    (folder / "regua.json").write_text(json.dumps(ruler), encoding="utf-8")
    text = report.render_report(
        manifest=manifest,
        calibration=calibration,
        scores=scores,
        runs=data,
        ruler=ruler,
        check=check,
        declarations=declarations,
        final=False,
    )
    (folder / "relatorio.md").write_text(text, encoding="utf-8")


def _clean() -> int:
    from scripts.diarization_eval import cleanup

    return cleanup.clean(apply=False)


def default_tools() -> Tools:
    return Tools(_speak, _corpus, _transcribe, _score, _conclude, _clean)


def rehearse(
    cache: contracts.StudyCache,
    tools: Tools,
    make_runner: Callable[..., Any],
    log: Callable[[str], None] = print,
) -> None:
    """Os cinco passos do plano 5.1. Quem chama segura a `study_lock`."""
    from scripts.diarization_eval import runner

    folder = cache.sub("rehearsal")
    shutil.rmtree(folder, ignore_errors=True)  # cada ensaio começa do zero
    folder.mkdir(parents=True)

    log("1/5 vozes: uma frase por motor, duas vezes")
    repeats = {}
    for voice in VOICES_PER_ENGINE:
        first, second = (tools.speak(voice, PHRASE, cache.root) for _ in range(2))
        repeats[voice] = first[1] == second[1] and list(first[0]) == list(second[0])
        log(f"  {voice}: {'repete' if repeats[voice] else 'não repete'}")

    log("2/5 corpus, gabarito, palavras e A, B e C no padrão")
    entry = tools.corpus(cache, folder)
    real = contracts.RESULTS_DIR / "manifesto.json"
    manifest = json.loads(real.read_text(encoding="utf-8")) if real.is_file() else {}
    manifest = {"schema": 1, "inputs": {}, "assets": [], "voices": [], **manifest}
    manifest["recordings"] = [entry]
    manifest_path = folder / "manifesto.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    words = tools.transcribe(folder / "wav" / f"{RECORDING}.wav")
    (folder / "palavras.json").write_text(json.dumps(words), encoding="utf-8")

    def new_runner(**extra: Any) -> Any:
        return make_runner(
            cache=cache,
            run_dir=folder / "runs",
            wav_dir=folder / "wav",
            manifest_path=manifest_path,
            dry_run=True,
            **extra,
        )

    def task(variant: str, candidate: str, param: str, repetition: int = 1) -> Any:
        return runner.Task("ensaio", candidate, variant, param, RECORDING, repetition)

    results = new_runner().run(
        [task(variant, name, contracts.GRIDS[name].default) for variant, name in MEASURED]
    )

    log("3/5 calibração de 2 pontos, pontuação, conferência, régua e rascunho")
    results += new_runner().run(
        [
            task("cal", name, point)
            for name in contracts.CANDIDATES
            for point in (contracts.GRIDS[name].default, neighbor(name))
        ]
    )
    failed = [item for item in results if item.status != "ok"]
    if failed:
        reasons = "; ".join(f"{item.spec.candidate}: {item.reason}" for item in failed)
        raise contracts.DiarEvalError(f"Motor falhou no ensaio: {reasons}")
    tools.score(cache, folder)
    tools.conclude(folder)

    runner.check_stop(cache)  # um pedido de verdade não se confunde com o do passo 4
    log("4/5 parada de propósito no meio de uma execução e retomada")
    stop = cache.root / contracts.STOP_FILENAME
    again = [task("A055", "A", contracts.GRIDS["A"].default, repetition=2)]
    before = len(runner.load_results(folder / "runs"))
    try:
        new_runner(on_started=stop.touch).run(again)
    except contracts.StopRequested:
        pass
    else:
        raise contracts.DiarEvalError("A parada de propósito não parou a execução.")
    finally:
        stop.unlink(missing_ok=True)
    if len(runner.load_results(folder / "runs")) != before:
        raise contracts.DiarEvalError("A parada deixou um resultado parcial.")
    if len(new_runner().run(again)) != 1:
        raise contracts.DiarEvalError("A retomada não rodou a execução interrompida.")

    log("5/5 limpeza, só a lista (a trava é solta antes)")
    (cache.root / contracts.LOCK_FILENAME).unlink(missing_ok=True)
    tools.clean()
    summary = {"dry_run": True, "voices_repeat": repeats}
    (folder / runner.REHEARSAL_DONE).write_text(json.dumps(summary), encoding="utf-8")
    log("Ensaio completo.")


def cmd_rehearsal(_args: object) -> int:
    from scripts.diarization_eval import runner

    os.environ.update(contracts.OFFLINE_ENV)
    cache = contracts.open_cache()
    with runner.study_lock(cache):
        rehearse(cache, default_tools(), runner.Runner)
    return 0


def score_rehearsal(folder: Path) -> None:
    """Dentro do ambiente da pontuação: DER de cada execução e a escolha entre 2 pontos."""
    from scripts.diarization_eval import runner
    from scripts.diarization_eval.scoring import calibration, score

    manifest = json.loads((folder / "manifesto.json").read_text(encoding="utf-8"))
    duration = manifest["recordings"][-1]["duration"]
    reference = _read_rttm(folder)
    results = runner.load_results(folder / "runs")
    rows, curves = [], {name: {} for name in contracts.CANDIDATES}
    for item in results:
        spec = item.spec
        metrics = score.score_recording(reference, item.turns, duration)
        if spec.variant == "cal":
            curves[spec.candidate][Decimal(spec.param)] = metrics["der"]
        else:
            rows.append(
                {"variant": spec.variant, "recording": spec.recording,
                 "repetition": spec.repetition, **metrics}
            )
    chosen = {
        name: {
            "chosen": str(
                calibration.choose_parameter(
                    curve, Decimal(contracts.GRIDS[name].default), extended=True
                ).chosen
            )
        }
        for name, curve in curves.items()
    }
    (folder / "pontuacao.json").write_text(
        json.dumps({"schema": 1, "inputs": {}, "runs": rows, "summary": {}}), encoding="utf-8"
    )
    (folder / "calibracao.json").write_text(
        json.dumps({"schema": 1, "inputs": {}, "candidates": chosen}), encoding="utf-8"
    )


if __name__ == "__main__":
    score_rehearsal(Path(sys.argv[1]))
