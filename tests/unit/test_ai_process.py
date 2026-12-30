"""Processo isolado dos CLIs de IA (fatia A1, CA-ATA-12, plano 4.4).

Tudo com o CLI falso (`tests/fixtures/fake_ai_cli.py`), que cria um neto segurando o pipe.
Nunca roda o Claude Code nem o Codex CLI reais.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest
from tests.fixtures.fake_ai_cli import FakeCli, ProcessWatch

from cras_atas.services.ai import process
from cras_atas.services.ai.process import IsolatedProcessError

BASE_PYTHON = getattr(sys, "_base_executable", sys.executable)
DEAD_WITHIN = 5.0


def _env() -> dict[str, str]:
    return {"SYSTEMROOT": os.environ["SYSTEMROOT"]}


def _hanging_fake(tmp_path: Path) -> FakeCli:
    fake = FakeCli(tmp_path / "fake")
    fake.set(call={"pid_file": str(fake.pid_file), "hang": True})
    return fake


class _Spy:
    """`cancelled()` que abre handles do filho e do neto assim que existem."""

    def __init__(self, fake: FakeCli, *, cancel_when_seen: bool) -> None:
        self.fake = fake
        self.cancel_when_seen = cancel_when_seen
        self.watch: ProcessWatch | None = None

    def __call__(self) -> bool:
        if self.watch is None:
            pids = self.fake.pids()
            if pids:
                self.watch = ProcessWatch(pids, self.fake.created())
        return self.cancel_when_seen and self.watch is not None


def _run_hanging(tmp_path: Path, *, deadline_in: float, cancel: bool) -> tuple[str, _Spy, Path]:
    fake = _hanging_fake(tmp_path)
    parent = tmp_path / "work"
    spy = _Spy(fake, cancel_when_seen=cancel)
    with pytest.raises(IsolatedProcessError) as info, process.call_workdir(parent) as root:
        process.run_isolated(
            [*fake.prefix(), "-p"],
            stdin_data=b"{}",
            cwd=root / process.WORKDIR_NAME,
            env=_env(),
            deadline=time.monotonic() + deadline_in,
            cancelled=spy,
        )
    return info.value.reason, spy, parent


def test_timeout_leaves_no_process(tmp_path: Path) -> None:
    reason, spy, parent = _run_hanging(tmp_path, deadline_in=6.0, cancel=False)
    assert reason == "timeout"
    assert spy.watch is not None, "o filho nao chegou a criar o neto antes do prazo"
    try:
        assert set(spy.watch.pids) == {"child", "grandchild"}
        assert spy.watch.wait_dead(DEAD_WITHIN) == []
    finally:
        spy.watch.close()
    assert list(parent.iterdir()) == []


def test_cancel_leaves_no_process(tmp_path: Path) -> None:
    started = time.monotonic()
    reason, spy, parent = _run_hanging(tmp_path, deadline_in=60.0, cancel=True)
    assert reason == "cancelled"
    assert time.monotonic() - started < 30.0  # nao esperou o prazo
    assert spy.watch is not None
    try:
        assert spy.watch.wait_dead(DEAD_WITHIN) == []
    finally:
        spy.watch.close()
    assert list(parent.iterdir()) == []


_APP_SCRIPT = """
import importlib.util, json, os, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location("ai_process_app", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
sys.modules["ai_process_app"] = mod
spec.loader.exec_module(mod)
argv = json.loads(sys.argv[3])
with mod.call_workdir(Path(sys.argv[2])) as root:
    mod.run_isolated(
        argv,
        stdin_data=b"{}",
        cwd=root / mod.WORKDIR_NAME,
        env={"SYSTEMROOT": os.environ["SYSTEMROOT"]},
        deadline=time.monotonic() + 120,
        cancelled=lambda: False,
    )
"""


def test_app_death_leaves_no_process(tmp_path: Path) -> None:
    """O app (processo que segura o Job) morre a forca: o Windows encerra filho e neto;
    a pasta que o app morto nao conseguiu apagar sai na chamada seguinte."""
    fake = _hanging_fake(tmp_path)
    parent = tmp_path / "work"
    app = subprocess.Popen(  # noqa: S603 - teste: o proprio interpretador
        [
            BASE_PYTHON,
            "-I",
            "-c",
            _APP_SCRIPT,
            str(Path(process.__file__).resolve()),
            str(parent),
            json.dumps([*fake.prefix(), "-p"]),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=_env(),
    )
    watch: ProcessWatch | None = None
    try:
        end = time.monotonic() + 30.0
        pids = fake.pids()
        while pids is None and time.monotonic() < end and app.poll() is None:
            time.sleep(0.05)
            pids = fake.pids()
        assert pids is not None, "o app falso nao iniciou o CLI"
        watch = ProcessWatch(pids)
        assert watch.alive() == ["child", "grandchild"]
        stale = [entry.name for entry in parent.iterdir()]
        assert len(stale) == 1 and stale[0].startswith(f"{app.pid}-")

        app.kill()  # TerminateProcess: nenhum finally do app roda
        app.wait(10)
        assert watch.wait_dead(DEAD_WITHIN) == []
    finally:
        if app.poll() is None:
            app.kill()
            app.wait(10)
        if watch is not None:
            watch.close()

    assert [entry.name for entry in parent.iterdir()] == stale  # o app morto nao limpa
    with process.call_workdir(parent):  # a chamada seguinte varre a pasta do app morto
        assert stale[0] not in [entry.name for entry in parent.iterdir()]
    assert list(parent.iterdir()) == []


def test_workdir_is_empty_and_removed(tmp_path: Path) -> None:
    fake = FakeCli(tmp_path / "fake", call={"stdout": "ok"})
    parent = tmp_path / "work"
    with process.call_workdir(parent) as root:
        assert root.parent == parent
        assert [entry.name for entry in root.iterdir()] == [process.WORKDIR_NAME]
        workdir = root / process.WORKDIR_NAME
        result = process.run_isolated(
            [*fake.prefix(), "-p"],
            stdin_data=b"{}",
            cwd=workdir,
            env=_env(),
            deadline=time.monotonic() + 30,
            cancelled=lambda: False,
        )
        assert result.returncode == 0
        assert result.stdout == b"ok"
    (entry,) = fake.records()
    assert Path(str(entry["cwd"])) == workdir
    assert entry["cwd_entries"] == []
    assert not root.exists()
    assert list(parent.iterdir()) == []


def test_workdir_removal_retries_while_windows_holds_it(tmp_path: Path) -> None:
    parent = tmp_path / "work"
    with process.call_workdir(parent) as root:
        handle = (root / "preso.txt").open("w", encoding="utf-8")
        threading.Timer(0.3, handle.close).start()
    assert not root.exists()
    assert list(parent.iterdir()) == []


def test_stale_workdir_sweep_keeps_live_and_foreign_folders(tmp_path: Path) -> None:
    parent = tmp_path / "work"
    parent.mkdir()
    ended = subprocess.Popen([BASE_PYTHON, "-I", "-c", "pass"], env=_env())  # noqa: S603
    ended.wait(30)  # o objeto Popen segura o handle: o pid nao e reaproveitado
    dead = parent / f"{ended.pid}-{uuid.uuid4().hex}"
    live = parent / f"{os.getppid()}-{uuid.uuid4().hex}"
    # So o formato exato de `call_workdir` sai; o resto, mesmo com pid morto, fica.
    foreign = [
        parent / "outra-pasta",
        parent / "2026-01",
        parent / f"{ended.pid}-01",
        parent / f"{ended.pid}-abc",
        parent / f"{ended.pid}-{uuid.uuid4().hex.upper()}",
        parent / f"{ended.pid}-{uuid.uuid4().hex}-copia",
        parent / f"x{ended.pid}-{uuid.uuid4().hex}",
    ]
    for folder in (dead, live, *foreign):
        (folder / process.WORKDIR_NAME).mkdir(parents=True)

    assert process.sweep_stale_workdirs(parent) == 1
    kept = sorted(entry.name for entry in parent.iterdir())
    assert kept == sorted([live.name, *(folder.name for folder in foreign)])


def test_sweep_keeps_the_active_folder_of_this_process(tmp_path: Path) -> None:
    parent = tmp_path / "work"
    with process.call_workdir(parent) as root:
        leftover = parent / f"{os.getpid()}-{uuid.uuid4().hex}"  # mesmo pid, fora de uso
        (leftover / process.WORKDIR_NAME).mkdir(parents=True)
        assert process.sweep_stale_workdirs(parent) == 1
        assert (root / process.WORKDIR_NAME).is_dir()  # a pasta da chamada em curso fica
        assert not leftover.exists()
    assert list(parent.iterdir()) == []


def test_workdir_is_registered_before_mkdir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "work"
    seen: list[bool] = []
    original_mkdir = Path.mkdir

    def spying_mkdir(self: Path, *args: object, **kwargs: object) -> None:
        if self.parent == parent and self.name.startswith(f"{os.getpid()}-"):
            with process._active_lock:
                seen.append(self in process._active_roots)
        original_mkdir(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(Path, "mkdir", spying_mkdir)
    with process.call_workdir(parent):
        pass
    assert seen == [True]  # uma varredura concorrente ja ve a pasta como ativa
    monkeypatch.setattr(Path, "mkdir", original_mkdir)

    fixed = uuid.UUID(int=7)
    monkeypatch.setattr(process.uuid, "uuid4", lambda: fixed)
    taken = parent / f"{os.getpid()}-{fixed.hex}"
    taken.write_text("ocupa o nome", encoding="utf-8")  # arquivo: o mkdir da pasta falha
    with process._active_lock:
        before = set(process._active_roots)
    with pytest.raises(FileExistsError), process.call_workdir(parent):
        pass
    with process._active_lock:
        assert process._active_roots == before  # nenhum registro sobrando
    assert taken.is_file()


def test_process_result_repr_has_no_output() -> None:
    result = process.ProcessResult(3, b"isca-da-saida", b"isca-do-erro")
    text = repr(result)
    assert "returncode=3" in text
    assert "isca" not in text and "stdout" not in text and "stderr" not in text


_MARKER_SCRIPT = "import sys; open(sys.argv[1], 'a').close(); sys.stdin.buffer.read()"


def test_process_runs_only_after_it_is_in_the_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ordem do 4.4: suspenso -> Job -> retomada. Enquanto `assign` demora, nada roda."""
    marker = tmp_path / "rodou.txt"
    ran_before_job: list[bool] = []
    original_assign = process._Job.assign

    def slow_assign(self: process._Job, handle: int) -> None:
        end = time.monotonic() + 3.0  # tempo de sobra para um processo solto criar o arquivo
        while not marker.exists() and time.monotonic() < end:
            time.sleep(0.05)
        ran_before_job.append(marker.exists())
        original_assign(self, handle)

    monkeypatch.setattr(process._Job, "assign", slow_assign)
    workdir = tmp_path / "vazio"
    workdir.mkdir()
    result = process.run_isolated(
        [BASE_PYTHON, "-I", "-c", _MARKER_SCRIPT, str(marker)],
        stdin_data=b"{}",
        cwd=workdir,
        env=_env(),
        deadline=time.monotonic() + 30,
        cancelled=lambda: False,
    )
    assert ran_before_job == [False]
    assert result.returncode == 0
    assert marker.exists()  # rodou depois da retomada


def test_normal_exit_ends_grandchild_holding_the_pipe(tmp_path: Path) -> None:
    fake = FakeCli(tmp_path / "fake")
    fake.set(call={"pid_file": str(fake.pid_file), "stdout": "fim"})
    started = time.monotonic()
    with process.call_workdir(tmp_path / "work") as root:
        result = process.run_isolated(
            [*fake.prefix(), "-p"],
            stdin_data=b"{}",
            cwd=root / process.WORKDIR_NAME,
            env=_env(),
            deadline=time.monotonic() + 60,
            cancelled=lambda: False,
        )
    assert time.monotonic() - started < 30.0  # o neto com o pipe nao segura a chamada
    assert result.returncode == 0
    pids = fake.pids()
    assert pids is not None
    # O handle de um processo recem-terminado ainda pode abrir. O que vale: filho e neto
    # terminados dentro do limite (o que ja sumiu, ou teve o pid reaproveitado, conta).
    watch = ProcessWatch(pids, fake.created(), missing_ok=True)
    try:
        assert watch.wait_dead(DEAD_WITHIN) == []
    finally:
        watch.close()


def test_output_limits_and_large_stdin(tmp_path: Path) -> None:
    fake = FakeCli(tmp_path / "fake", call={"stderr_repeat": 5_000_000, "exit": 3})
    big_stdin = b"[" + b"1," * 200_000 + b"1]"
    with process.call_workdir(tmp_path / "work") as root:
        result = process.run_isolated(
            [*fake.prefix(), "-p"],
            stdin_data=big_stdin,
            cwd=root / process.WORKDIR_NAME,
            env=_env(),
            deadline=time.monotonic() + 60,
            cancelled=lambda: False,
        )
        assert result.returncode == 3
        assert len(result.stderr) == process.STDERR_LIMIT  # resto lido e descartado
        assert fake.records()[0]["stdin"] == big_stdin.decode("ascii")

        fake.set(call={"stdout_repeat": process.STDOUT_LIMIT + 1})
        with pytest.raises(IsolatedProcessError) as info:
            process.run_isolated(
                [*fake.prefix(), "-p"],
                stdin_data=b"{}",
                cwd=root / process.WORKDIR_NAME,
                env=_env(),
                deadline=time.monotonic() + 60,
                cancelled=lambda: False,
            )
        assert info.value.reason == "stdout_too_large"


def test_start_failure_and_past_deadline_start_nothing(tmp_path: Path) -> None:
    workdir = tmp_path / "vazio"
    workdir.mkdir()
    missing = str(tmp_path / "nao-existe.exe")
    with pytest.raises(IsolatedProcessError) as info:
        process.run_isolated(
            [missing],
            stdin_data=b"",
            cwd=workdir,
            env=_env(),
            deadline=time.monotonic() + 30,
            cancelled=lambda: False,
        )
    assert info.value.reason == "start_failed"

    fake = FakeCli(tmp_path / "fake")
    with pytest.raises(IsolatedProcessError) as info:
        process.run_isolated(
            [*fake.prefix(), "-p"],
            stdin_data=b"",
            cwd=workdir,
            env=_env(),
            deadline=time.monotonic() - 1,
            cancelled=lambda: False,
        )
    assert info.value.reason == "timeout"
    assert fake.records() == []


def test_isolated_session_kills_tree_on_close(tmp_path: Path) -> None:
    pid_file = tmp_path / "pids.json"
    fake = FakeCli(tmp_path / "fake", app_server={"pid_file": str(pid_file)})
    fake.pid_file = pid_file
    session = process.open_isolated_session(
        [*fake.prefix(), "app-server"], cwd=tmp_path, env=_env()
    )
    watch = None
    try:
        session.send_line(b'{"method":"initialize","id":0}')
        assert json.loads(session.read_line(10) or b"{}") == {"id": 0, "result": {}}
        assert session.read_line(0.05) is None  # prazo sem linha
        pids = fake.pids()
        assert pids is not None
        watch = ProcessWatch(pids, fake.created())
        session.close()
        session.close()  # idempotente
        assert watch.wait_dead(5) == []
        assert session.read_line(0.05) == b""
        with pytest.raises(process.IsolatedProcessError):
            session.send_line(b"x")
    finally:
        session.close()
        if watch is not None:
            watch.close()


def test_isolated_session_reports_exit_code(tmp_path: Path) -> None:
    fake = FakeCli(tmp_path / "fake", claude_login={"url": "x", "exit": 7})
    session = process.open_isolated_session(
        [*fake.prefix(), "auth", "login", "--claudeai"], cwd=tmp_path, env=_env()
    )
    try:
        assert session.wait(0.05) is None  # esperando o codigo
        session.send_line(b"a#b")
        assert session.wait(10) == 7
        assert session.wait(0) == 7
    finally:
        session.close()


def test_isolated_session_start_failure(tmp_path: Path) -> None:
    with pytest.raises(process.IsolatedProcessError):
        process.open_isolated_session(
            [str(tmp_path / "nao-existe.exe")], cwd=tmp_path, env=_env()
        )
