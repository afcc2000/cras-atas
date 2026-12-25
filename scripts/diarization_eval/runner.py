"""Fila das execuções: trava, parada, retomada, janela e um worker por execução (plano 5).

Os resultados ficam em `<cache>/runs/<etapa>/<chave>-<tentativa>.json`, um `RunResult` por
arquivo; `publish` junta tudo em `Docs/avaliacoes/diarizacao/execucoes/`.
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import wave
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from ctypes import wintypes
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from scripts.diarization_eval import contracts, engines, integrity, pc_state, worker

FORECAST_FACTOR = 1.3
FORECAST_MARGIN_S = 30
UNKNOWN_RTF = 0.5
PAUSE_BETWEEN_RUNS_S = 10
POLL_S = 0.1
STAGES_WITHOUT_IDLE = ("E4", "ensaio")
C_BUNDLE = "C-bundle"
REHEARSAL_DONE = "complete.json"


# --- Trava e parada -----------------------------------------------------------------------


def process_alive(pid: int) -> bool:
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True
    # No Windows, `os.kill(pid, 0)` encerraria o processo: a consulta é pela API.
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ctypes.get_last_error() == 5  # acesso negado: o processo existe
    try:
        code = wintypes.DWORD()
        read = kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return bool(read) and code.value == 259  # STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


@contextmanager
def study_lock(cache: contracts.StudyCache, *, honor_stop: bool = True) -> Iterator[None]:
    """`runner.lock` com o PID: dois runners nunca rodam juntos; trava de PID morto sai.

    Pegar a trava nunca apaga `STOP`. Quem roda fila ou laço confere o arquivo logo depois
    da trava; ele só é consumido aqui, quando a parada é atendida (o worker já foi encerrado
    e a parcial, descartada), e o mesmo comando, repetido, retoma. `publish` usa
    `honor_stop=False`: não confere nem apaga. Ao sair, só a trava deste processo é removida.
    """
    path = cache.root / contracts.LOCK_FILENAME
    for _ in range(2):
        try:
            with path.open("x", encoding="ascii") as stream:
                stream.write(str(os.getpid()))
            break
        except FileExistsError:
            text = path.read_text(encoding="ascii", errors="replace").strip()
            if text.isdigit() and not process_alive(int(text)):
                path.unlink(missing_ok=True)
                continue
            raise contracts.UsageError(
                f"Outro runner está rodando (runner.lock, PID {text or 'desconhecido'})."
            ) from None
    else:
        raise contracts.UsageError("Não foi possível pegar a trava runner.lock.")
    try:
        if honor_stop:
            check_stop(cache)
        yield
    except contracts.StopRequested:
        (cache.root / contracts.STOP_FILENAME).unlink(missing_ok=True)
        raise
    finally:
        # O ensaio solta a trava antes da limpeza: outro runner pode já ter pego a dele.
        with suppress(FileNotFoundError):
            if path.read_text(encoding="ascii", errors="replace").strip() == str(os.getpid()):
                path.unlink()


def check_stop(cache: contracts.StudyCache) -> None:
    if (cache.root / contracts.STOP_FILENAME).exists():
        raise contracts.StopRequested("Parada pedida pelo arquivo STOP.")


# --- Janela -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Window:
    id: str
    until: datetime

    @classmethod
    def parse(cls, window_id: str, until: str) -> Window:
        if not window_id.strip():
            raise contracts.UsageError("--window precisa do id da janela liberada na #163.")
        try:
            end = datetime.fromisoformat(until)
        except ValueError:
            raise contracts.UsageError("--until precisa ser data e hora em ISO 8601.") from None
        return cls(window_id.strip(), end.astimezone())  # sem fuso: hora local

    def require_time(self, seconds: float, now: datetime) -> None:
        if (self.until - now).total_seconds() < seconds:
            raise contracts.WindowError(
                f"A próxima execução pode levar {seconds:.0f} s e passaria do fim da janela."
            )


def forecast_s(duration: float, rtfs: Sequence[float]) -> float:
    """Maior RTF já visto no candidato vezes duração vezes 1,3 + 30 s; sem medida, RTF 0,5."""
    return max(rtfs, default=UNKNOWN_RTF) * duration * FORECAST_FACTOR + FORECAST_MARGIN_S


# --- Insumos conferidos -------------------------------------------------------------------


@dataclass(frozen=True)
class Models:
    files: dict[str, Path]
    sha256: str  # dos arquivos do candidato, juntos
    git_blob: str | None = None


def verify_models(
    cache: contracts.StudyCache,
    candidate: str,
    *,
    manifest_path: Path,
    assets: Sequence[integrity.Asset] | None = None,
) -> Models:
    """Confere cada arquivo do candidato no cache; qualquer diferença sai com 3."""
    by_id = {asset.id: asset for asset in (assets or integrity.load_assets())}
    pinned = integrity._manifest_hashes(manifest_path)
    files: dict[str, Path] = {}
    digests: dict[str, str] = {}
    blob = None
    for name in engines.MODEL_ASSETS[candidate]:
        asset = by_id[name]
        path = integrity.asset_path(cache, asset)
        expected = asset.sha256 or pinned.get(name)
        size = asset.bytes
        if asset.kind == "archive":
            inner = asset.inner[0]
            path, expected, size = path / inner.path, inner.sha256, inner.bytes
        if expected is None and asset.git_blob is None:
            raise contracts.IntegrityError(f"{name}: sem hash no manifesto; rode `prepare`.")
        if not path.is_file():
            raise contracts.IntegrityError(f"{name}: arquivo ausente; rode `prepare`.")
        found, digest = integrity._digest(path)
        if found != size or (expected and digest != expected):
            raise contracts.IntegrityError(f"{name}: arquivo diferente do fixado.")
        if asset.git_blob:
            integrity.require_git_blob(path, asset.git_blob)
            blob = asset.git_blob if name == "C-diarize" else blob
        files[name], digests[name] = path, digest
    if candidate == "C":
        # O `OnnxDiarizer` quer os arquivos numa pasta só; o `prepare` deixa um por pasta.
        bundle = cache.sub("models") / C_BUNDLE
        bundle.mkdir(parents=True, exist_ok=True)
        for name, source in files.items():
            target = bundle / source.name
            if not target.is_file() or integrity._digest(target)[1] != digests[name]:
                integrity._copy_atomic(source, target)
            files[name] = target
    joined = contracts.text_sha256(contracts.canonical_json(digests))
    return Models(files, joined, blob)


@dataclass(frozen=True)
class Audio:
    path: Path
    sha256: str
    duration: float


def verify_audio(folder: Path, recording: str, manifest_path: Path) -> Audio:
    """`<pasta>/<gravação>.wav`, com o SHA-256 do manifesto."""
    entries = integrity._load_manifest(manifest_path).get("recordings") or []
    entry = next((item for item in entries if item.get("id") == recording), None)
    if entry is None:
        raise contracts.UsageError(f"{recording} não está no manifesto; rode `corpus`.")
    path = folder / f"{recording}.wav"
    if not path.is_file():
        raise contracts.UsageError(f"{recording}.wav não está no cache; rode `corpus`.")
    digest = integrity._digest(path)[1]
    if digest != entry["wav_sha256"]:
        raise contracts.IntegrityError(f"{recording}.wav diferente do manifesto.")
    with wave.open(str(path), "rb") as wav:
        duration = wav.getnframes() / wav.getframerate()
    return Audio(path, digest, duration)


# --- Fila ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Task:
    stage: str
    candidate: str
    variant: str
    param: str
    recording: str
    repetition: int = 1
    threads: int = contracts.THREADS


def load_results(folder: Path) -> list[contracts.RunResult]:
    """Todas as tentativas gravadas em `folder` (uma pasta por etapa)."""
    results = []
    for path in sorted(folder.glob("*/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            results.append(contracts.RunResult.from_dict(data))
        except (ValueError, KeyError, TypeError):
            raise contracts.IntegrityError(f"Resultado inválido no cache: {path.name}") from None
    return results


@dataclass
class Runner:
    cache: contracts.StudyCache
    run_dir: Path
    wav_dir: Path
    manifest_path: Path
    window: Window | None = None
    dry_run: bool = False
    retry_failed: bool = False
    factory: str = worker.DEFAULT_FACTORY
    pc_check: Callable[..., pc_state.PcState] = pc_state.check
    keep_awake: Callable = pc_state.keep_awake
    sleep: Callable[[float], None] = time.sleep
    now: Callable[[], datetime] = lambda: datetime.now(UTC)
    on_started: Callable[[], None] = lambda: None  # o ensaio e os testes pedem parada aqui
    worker_pids: list[int] = field(default_factory=list)

    def run(self, tasks: Sequence[Task]) -> list[contracts.RunResult]:
        """Roda o que falta, na ordem dada. Quem chama segura a `study_lock`."""
        # Tudo conferido antes da primeira execução: hash errado não deixa nada começar.
        models = {
            name: verify_models(self.cache, name, manifest_path=self.manifest_path)
            for name in sorted({task.candidate for task in tasks})
        }
        audios = {
            name: verify_audio(self.wav_dir, name, self.manifest_path)
            for name in sorted({task.recording for task in tasks})
        }
        code = contracts.engine_code_sha256()
        history = load_results(self.run_dir)
        done: list[contracts.RunResult] = []
        with self.keep_awake():
            for task in tasks:
                audio, model = audios[task.recording], models[task.candidate]
                spec = contracts.RunSpec(
                    stage=task.stage,
                    candidate=task.candidate,
                    variant=task.variant,
                    param=task.param,
                    recording=task.recording,
                    repetition=task.repetition,
                    threads=task.threads,
                    expected_speakers=contracts.RECORDING_SPEAKERS[task.recording],
                    wav_sha256=audio.sha256,
                    model_sha256=model.sha256,
                    engine_code_sha256=code,
                )
                previous = [item for item in history if item.key == spec.key()]
                if any(item.status == "ok" for item in previous):
                    continue
                if previous and not self.retry_failed:
                    continue
                check_stop(self.cache)
                if done and task.stage == "E5":
                    self.sleep(PAUSE_BETWEEN_RUNS_S)
                state = self._pc_state(task.stage)
                if self.window:
                    rtfs = self._rtfs(history, task.candidate)
                    self.window.require_time(forecast_s(audio.duration, rtfs), self.now())
                result = self._execute(
                    spec,
                    model,
                    audio,
                    state,
                    attempt=max((item.attempt for item in previous), default=0) + 1,
                    first=not any(
                        item.spec.candidate == task.candidate and item.window == self._window_id()
                        for item in history
                    ),
                )
                self._save(result)
                history.append(result)
                done.append(result)
        return done

    def _window_id(self) -> str | None:
        return self.window.id if self.window else None

    def _pc_state(self, stage: str) -> pc_state.PcState:
        try:
            return self.pc_check(require_idle=stage not in STAGES_WITHOUT_IDLE)
        except pc_state.PcNotReadyError as error:
            raise contracts.WindowError(str(error)) from error

    def _rtfs(self, history: Sequence[contracts.RunResult], candidate: str) -> list[float]:
        entries = integrity._load_manifest(self.manifest_path).get("recordings") or []
        durations = {item["id"]: item["duration"] for item in entries}
        return [
            item.t_proc_s / durations[item.spec.recording]
            for item in history
            if item.spec.candidate == candidate
            and item.status == "ok"
            and durations.get(item.spec.recording)
        ]

    def _save(self, result: contracts.RunResult) -> None:
        folder = self.run_dir / result.spec.stage
        folder.mkdir(parents=True, exist_ok=True)
        text = json.dumps(result.to_dict(), ensure_ascii=False, indent=1)
        worker.write_atomic(folder / f"{result.key}-{result.attempt}.json", text)

    def _execute(
        self,
        spec: contracts.RunSpec,
        model: Models,
        audio: Audio,
        state: pc_state.PcState,
        *,
        attempt: int,
        first: bool,
    ) -> contracts.RunResult:
        started = self.now().astimezone(UTC).isoformat(timespec="seconds")
        job = {
            "spec": spec.to_dict(),
            "files": {name: str(path) for name, path in model.files.items()},
            "git_blob": model.git_blob,
            "wav": str(audio.path),
            "factory": self.factory,
        }
        answer = self._call_worker(job)
        return contracts.RunResult(
            spec=spec,
            key=spec.key(),
            status=answer["status"],
            reason=answer["reason"],
            turns=answer["turns"],
            t_load_s=answer["t_load_s"],
            t_proc_s=answer["t_proc_s"],
            memory=contracts.Memory(**answer.get("memory", {})),
            cpu_idle_before=state.cpu_idle_before,
            ac_power=state.ac_power,
            power_plan=state.power_plan,
            first_of_session=first,
            versions=answer.get("versions", {}),
            started_at_utc=started,
            window=self._window_id(),
            dry_run=self.dry_run,
            attempt=attempt,
            failure_kind=answer["failure_kind"],
            provider=answer.get("provider", "cpu"),
            network_attempts=answer.get("network_attempts", 0),
            windows_build=answer.get("windows_build", 0),
        )

    def _call_worker(self, job: dict[str, Any]) -> dict[str, Any]:
        """Um processo novo. Parada (STOP ou Ctrl+C) encerra o worker e descarta a parcial."""
        scratch = self.run_dir / "em-curso"
        shutil.rmtree(scratch, ignore_errors=True)
        scratch.mkdir(parents=True)
        job_path, answer_path = scratch / "pedido.job", scratch / "resposta.out"
        job_path.write_text(json.dumps(job), encoding="utf-8")
        command = [sys.executable, "-m", "scripts.diarization_eval.worker"]
        command += [str(job_path), str(answer_path), str(os.getpid())]
        try:
            with (self.run_dir / "worker.log").open("ab") as log:
                try:
                    process = subprocess.Popen(  # noqa: S603 - este Python, sem shell
                        command,
                        cwd=contracts.REPO_ROOT,
                        env={**os.environ, **contracts.OFFLINE_ENV},
                        stdout=log,
                        stderr=log,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                except OSError as error:
                    return _failed(worker.failure_kind(error), worker.publishable_reason(error))
                try:
                    started = False
                    running = True
                    while running:
                        # Uma volta depois do fim: parada pedida durante a execução conta.
                        running = process.poll() is None
                        pid_file = answer_path.with_suffix(".pid")
                        if not started and pid_file.is_file():
                            started = True
                            self.worker_pids += [process.pid, int(pid_file.read_text())]
                            self.on_started()
                        check_stop(self.cache)
                        if running:
                            time.sleep(POLL_S)
                finally:
                    if process.poll() is None:
                        _kill(process, answer_path.with_suffix(".pid"))
            if not answer_path.is_file():
                code = process.returncode
                return _failed("crash", f"o worker saiu com código {code} sem responder")
            return json.loads(answer_path.read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


def _failed(kind: str, reason: str) -> dict[str, Any]:
    return {
        "status": "falhou",
        "failure_kind": kind,
        "reason": reason,
        "turns": [],
        "t_load_s": None,
        "t_proc_s": None,
    }


def _kill(process: subprocess.Popen, pid_file: Path) -> None:
    """Encerra o worker de verdade e o lançador do venv."""
    try:
        pid = int(pid_file.read_text())
    except (OSError, ValueError):
        pid = None
    if pid and pid != process.pid and process_alive(pid):
        with suppress(OSError):  # já saiu
            os.kill(pid, signal.SIGTERM)  # no Windows, TerminateProcess
    process.kill()
    process.wait(timeout=30)
    deadline = time.monotonic() + 30
    while pid and process_alive(pid) and time.monotonic() < deadline:
        time.sleep(POLL_S)


# --- Tarefas de cada etapa ----------------------------------------------------------------

E5_ROUNDS = ("A055", "Acal", "Bcal", "Ccal")


def calibration_tasks(points: dict[str, Sequence[str]]) -> list[Task]:
    """E4: os candidatos se alternam a cada ponto e gravação."""
    longest = max(len(values) for values in points.values())
    return [
        Task("E4", candidate, "cal", values[index], recording)
        for recording in contracts.CALIBRATION_RECORDINGS
        for index in range(longest)
        for candidate, values in points.items()
        if index < len(values)
    ]


def measurement_recordings(manifest: dict) -> tuple[str, ...]:
    present = {item["id"] for item in manifest.get("recordings", [])}
    fallback = contracts.MEASUREMENT_FALLBACK
    return tuple(
        fallback[name] if name in fallback and fallback[name] in present else name
        for name in contracts.MEASUREMENT_RECORDINGS
    )


def _rounds(chosen: dict[str, str]) -> list[tuple[str, str, str]]:
    """(rodada, candidato, parâmetro); `Acal` some se a calibração ficou no padrão de A."""
    params = {"A055": contracts.GRIDS["A"].default}
    params |= {"Acal": chosen["A"], "Bcal": chosen["B"], "Ccal": chosen["C"]}
    return [
        (name, contracts.VARIANT_CANDIDATE[name], params[name])
        for name in E5_ROUNDS
        if name != "Acal" or params["Acal"] != params["A055"]
    ]


def measure_tasks(manifest: dict, chosen: dict[str, str], repetition: int) -> list[Task]:
    """E5: ordem intercalada entre candidatos, com rotação a cada repetição (D6)."""
    rounds = _rounds(chosen)
    shift = (repetition - 1) % len(rounds)
    rounds = rounds[shift:] + rounds[:shift]
    return [
        Task("E5", candidate, variant, param, recording, repetition)
        for recording in measurement_recordings(manifest)
        for variant, candidate, param in rounds
    ]


def ram_tasks(chosen: dict[str, str]) -> list[Task]:
    """E6: `ram-60` com A (0,55), B e C calibrados."""
    return [
        Task("E6", candidate, variant, param, contracts.RAM_RECORDING)
        for variant, candidate, param in _rounds(chosen)
        if variant != "Acal"
    ]


def extra_tasks(manifest: dict, chosen: dict[str, str]) -> list[Task]:
    """E7, só informação: opcionais, número de vozes informado (A e B) e 1 thread."""
    rounds = [item for item in _rounds(chosen) if item[0] != "Acal"]
    present = {item["id"] for item in manifest.get("recordings", [])}
    tasks = [
        Task("E7", candidate, variant, param, recording)
        for recording in contracts.OPTIONAL_RECORDINGS
        if recording in present
        for variant, candidate, param in rounds
    ]
    recordings = measurement_recordings(manifest)
    tasks += [
        Task("E7", candidate, variant, param, recording)
        for recording in recordings
        for variant, candidate, param in rounds
        if candidate != "C"
    ]
    tasks += [
        Task("E7", candidate, variant, param, recordings[-1], threads=1)
        for variant, candidate, param in rounds
    ]
    return tasks


# --- Comandos -----------------------------------------------------------------------------


def require_rehearsal(cache: contracts.StudyCache) -> None:
    if not (cache.sub("rehearsal") / REHEARSAL_DONE).is_file():
        raise contracts.UsageError("Falta um ensaio completo: rode `rehearsal` antes.")


def open_window(args: Any) -> tuple[contracts.StudyCache, Window]:
    """Pré-condições das etapas pesadas: janela válida, pasta do estudo e ensaio."""
    window = Window.parse(args.window, args.until)
    window.require_time(0, datetime.now(UTC))
    cache = contracts.open_cache()
    require_rehearsal(cache)
    return cache, window


def is_committed(path: Path) -> bool:
    """O arquivo está no `HEAD` e não mudou desde então."""
    git = shutil.which("git")
    if git is None or not path.is_file():
        return False
    for arguments in (["ls-files", "--error-unmatch"], ["diff", "--quiet", "HEAD"]):
        command = [git, *arguments, "--", path.name]
        done = subprocess.run(  # noqa: S603 - git, sem shell, nome de arquivo do estudo
            command, cwd=path.parent, capture_output=True, check=False
        )
        if done.returncode != 0:
            return False
    return True


def chosen_params(results_dir: Path) -> dict[str, str]:
    """Parâmetros de `calibracao.json`, que precisa estar commitado (5.2)."""
    path = results_dir / "calibracao.json"
    if not is_committed(path):
        raise contracts.UsageError(
            "calibracao.json precisa estar commitado antes da medição (entra por PR)."
        )
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        contracts.validate_result("calibracao", document)
        return {
            name: contracts.format_param(float(document["candidates"][name]["chosen"]))
            for name in contracts.CANDIDATES
        }
    except (ValueError, KeyError, TypeError):
        raise contracts.IntegrityError("calibracao.json inválido") from None


def _study_runner(cache: contracts.StudyCache, window: Window, args: Any) -> Runner:
    return Runner(
        cache=cache,
        run_dir=cache.sub("runs"),
        wav_dir=cache.sub("wav"),
        manifest_path=contracts.RESULTS_DIR / "manifesto.json",
        window=window,
        retry_failed=args.retry_failed,
    )


def _report(results: Sequence[contracts.RunResult]) -> int:
    failed = [item for item in results if item.status != "ok"]
    print(f"{len(results)} execuções novas; {len(failed)} falharam.")
    for item in failed:
        spec = item.spec
        print(f"  {spec.candidate} {spec.recording}: {item.failure_kind}: {item.reason}")
    return 0


def _run_stage(args: Any, tasks_for: Callable[[dict, dict[str, str]], list[Task]]) -> int:
    cache, window = open_window(args)
    chosen = chosen_params(contracts.RESULTS_DIR)
    runner = _study_runner(cache, window, args)
    manifest = integrity._load_manifest(runner.manifest_path)
    with study_lock(cache):
        return _report(runner.run(tasks_for(manifest, chosen)))


def cmd_measure(args: Any) -> int:
    return _run_stage(
        args, lambda manifest, chosen: measure_tasks(manifest, chosen, args.repetition)
    )


def cmd_ram(args: Any) -> int:
    return _run_stage(args, lambda _manifest, chosen: ram_tasks(chosen))


def cmd_extras(args: Any) -> int:
    return _run_stage(args, extra_tasks)


def run_scoring_calibration(cache: contracts.StudyCache) -> dict[str, list[str]]:
    """Pontua a E4 publicada no ambiente da pontuação (4.1) e devolve os pontos a ampliar."""
    env = {
        **os.environ,
        **contracts.OFFLINE_ENV,
        "UV_PROJECT_ENVIRONMENT": str(cache.sub("scoring-venv")),
        "UV_CACHE_DIR": str(cache.sub("uv")),
    }
    command = ["uv", "run", "--project", "scripts/diarization_eval/scoring", "--locked"]
    command += ["--offline", "python", "-m", "scripts.diarization_eval.scoring.calibration"]
    done = subprocess.run(  # noqa: S603 - uv, sem shell, argumentos fixos
        command,
        cwd=contracts.REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if done.returncode != 0:
        print(done.stderr, file=sys.stderr)
        raise contracts.DiarEvalError(f"A calibração saiu com código {done.returncode}.")
    for line in done.stdout.splitlines():
        if line.startswith('{"extend"'):
            return json.loads(line)["extend"]
    return {}


def calibrate(
    runner: Runner,
    results_dir: Path,
    score: Callable[[contracts.StudyCache], dict[str, list[str]]] = run_scoring_calibration,
) -> int:
    """E4: roda a grade, publica, pontua e amplia uma vez se o melhor cair na ponta."""
    from scripts.diarization_eval import publish

    points = {name: contracts.GRIDS[name].points() for name in contracts.CANDIDATES}
    results = []
    for _ in range(2):
        results += runner.run(calibration_tasks(points))
        publish.publish(runner.run_dir, results_dir, stages=("E4",))
        points = score(runner.cache)
        check_stop(runner.cache)  # pedida durante a pontuação
        if not points:
            return _report(results)
    raise contracts.DiarEvalError("A grade só cresce uma vez e a pontuação pediu outra.")


def cmd_calibrate(args: Any) -> int:
    cache, window = open_window(args)
    with study_lock(cache):
        return calibrate(_study_runner(cache, window, args), contracts.RESULTS_DIR)


def cmd_status(_args: object) -> int:
    """O que já rodou em cada etapa, o que falta e a previsão."""
    cache = contracts.open_cache(create=False)
    results = load_results(cache.sub("runs"))
    manifest_path = contracts.RESULTS_DIR / "manifesto.json"
    manifest = integrity._load_manifest(manifest_path)
    durations = {item["id"]: item["duration"] for item in manifest.get("recordings", [])}
    stages: list[tuple[str, list[Task]]] = [
        ("E4", calibration_tasks({c: contracts.GRIDS[c].points() for c in contracts.CANDIDATES}))
    ]
    try:
        chosen = chosen_params(contracts.RESULTS_DIR)
    except contracts.DiarEvalError:
        print("E5 a E7: esperando calibracao.json commitado.")
    else:
        stages += [
            ("E5", [t for n in (1, 2, 3) for t in measure_tasks(manifest, chosen, n)]),
            ("E6", ram_tasks(chosen)),
            ("E7", extra_tasks(manifest, chosen)),
        ]
    code = contracts.engine_code_sha256()
    current = [item for item in results if item.spec.engine_code_sha256 == code]
    for stage, tasks in stages:
        ok = {
            _identity(item.spec)
            for item in current
            if item.status == "ok" and item.spec.stage == stage
        }
        missing = [task for task in tasks if _identity(task) not in ok]
        seconds = 0.0
        for task in missing:
            duration = durations.get(task.recording, 0)
            rtfs = [
                item.t_proc_s / durations[item.spec.recording]
                for item in current
                if item.status == "ok"
                and item.spec.candidate == task.candidate
                and durations.get(item.spec.recording)
            ]
            seconds += forecast_s(duration, rtfs) if duration else 0
        print(
            f"{stage}: {len(tasks) - len(missing)} de {len(tasks)} ok; "
            f"previsão do que falta: {seconds / 60:.0f} min"
        )
    return 0


def _identity(item: Task | contracts.RunSpec) -> tuple:
    names = ("stage", "variant", "candidate", "param", "recording", "repetition", "threads")
    return tuple(getattr(item, name) for name in names)
