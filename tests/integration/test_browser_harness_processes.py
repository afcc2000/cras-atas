"""O harness de navegador não deixa processo aberto (#146).

O Edge encerra o processo inicial (launcher) cedo e segue em outro. Os testes identificam os
processos pela pasta de perfil temporária de cada execução, que aparece na linha de comando deles.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import threading
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
import tests.integration.browser_harness as harness_module
from tests.integration.browser_harness import browser_harness, find_browser

SYSTEM32 = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32"
QUERY = (
    "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
    "Where-Object { $_.CommandLine -and $_.CommandLine.Contains($env:CRAS_TEST_PROFILE) } | "
    "ForEach-Object { $_.ProcessId }"
)
GONE_TIMEOUT_SEC = 8.0


@pytest.fixture(scope="module")
def browser() -> Path:
    found = find_browser()
    if found is None:
        if os.environ.get("CI", "").lower() == "true":
            pytest.fail("CI sem Edge nem Chrome: o teste de navegador é obrigatório no CI.")
        pytest.skip("Edge ou Chrome não encontrado neste PC.")
    return found


@pytest.fixture(autouse=True)
def launcher_hands_over(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fixa a condição do bug em qualquer terminal.

    O Windows define ``__COMPAT_LAYER`` em alguns ambientes (o Git Bash pode herdar) e não em
    outros. Com ela, o Edge abre outro processo e encerra o inicial; sem ela, o bug não aparece.
    """
    monkeypatch.setenv("__COMPAT_LAYER", "DetectorsAppHealth")


@pytest.fixture
def profiles(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Nomes das pastas de perfil que o harness criar durante o teste."""
    names: list[str] = []
    real = tempfile.mkdtemp

    def spy(*args: object, **kwargs: object) -> str:
        path = real(*args, **kwargs)
        names.append(Path(path).name)
        return path

    monkeypatch.setattr(tempfile, "mkdtemp", spy)
    return names


def processes_of(profile: str) -> list[int]:
    powershell = SYSTEM32 / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    done = subprocess.run(  # noqa: S603 - executável do sistema, consulta fixa
        [str(powershell), "-NoProfile", "-NonInteractive", "-Command", QUERY],
        env={**os.environ, "CRAS_TEST_PROFILE": profile},
        capture_output=True,
        text=True,
        check=True,
    )
    return [int(line) for line in done.stdout.split()]


def leftovers(profile: str) -> list[int]:
    """Espera os processos do perfil sumirem. Encerra e devolve os que sobrarem."""
    deadline = time.monotonic() + GONE_TIMEOUT_SEC
    while True:
        alive = processes_of(profile)
        if not alive or time.monotonic() > deadline:
            break
        time.sleep(0.2)
    for pid in alive:  # o teste que falha não pode deixar processo para trás
        subprocess.run(  # noqa: S603 - executável do sistema, PID numérico
            [str(SYSTEM32 / "taskkill.exe"), "/PID", str(pid), "/F"],
            capture_output=True,
            check=False,
        )
    return alive


@pytest.mark.parametrize(
    ("script", "timeout", "error"),
    [
        ("return 1;", 30, None),
        ("throw new Error('falha de propósito');", 30, "O roteiro falhou"),
        ("await new Promise(() => {});", 4, "não devolveu o resultado"),
    ],
    ids=["sucesso", "falha", "tempo esgotado"],
)
def test_no_process_left_after_run(browser: Path, profiles: list[str], script: str,
                                   timeout: int, error: str | None) -> None:
    with browser_harness(browser) as harness:
        if error is None:
            assert harness.run(script, timeout=timeout) == 1
        else:
            with pytest.raises(AssertionError, match=error):
                harness.run(script, timeout=timeout)

    assert len(profiles) == 1
    left = leftovers(profiles[0])
    assert not left, f"{len(left)} processo(s) do navegador abertos depois da execução"


def test_closing_one_run_keeps_the_parallel_one(browser: Path, profiles: list[str]) -> None:
    outcome: list[object] = []
    held = """
    await configure({ hold: ["/health"] });
    await (await fetch("/api/v1/health")).json();
    return "primeira";
    """
    with browser_harness(browser) as first, browser_harness(browser) as second:
        thread = threading.Thread(target=lambda: outcome.append(first.run(held)))
        thread.start()
        deadline = time.monotonic() + 20
        while not first.api.snapshot() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert first.api.snapshot(), "a primeira execução não chegou a pedir /health"

        assert second.run("return 'segunda';") == "segunda"
        alive = processes_of(profiles[0])
        first.api.release("/health")
        thread.join(timeout=35)

    assert alive, "fechar a segunda execução encerrou o navegador da primeira"
    assert outcome == ["primeira"]
    assert [leftovers(name) for name in profiles] == [[], []]


def test_timeout_after_page_opened_is_not_reopened(
    browser: Path, profiles: list[str],
) -> None:
    """Roteiro sem ``step()`` que abriu e travou: não reabre e diz que a página abriu."""
    with browser_harness(browser) as harness, pytest.raises(
        AssertionError, match="não devolveu o resultado",
    ) as caught:
        harness.run("await new Promise(() => {});", timeout=1)

    message = str(caught.value)
    assert "a página abriu" in message
    assert "página não abriu" not in message
    assert len(profiles) == 1, "página aberta não pode reabrir o navegador"
    assert not leftovers(profiles[0])


def test_browser_that_never_opens_is_reopened_once_and_reported(
    browser: Path, profiles: list[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sem a página abrir (nenhum sinal do roteiro), reabre uma vez e avisa na saída."""
    real = harness_module._browser_process
    calls: list[list[str]] = []

    with browser_harness(browser) as harness:
        @contextmanager
        def launches(args: list[str], **kwargs: object) -> Iterator[None]:
            calls.append(args)
            if len(calls) == 1:
                yield  # navegador que não chegou a pedir a página
                return
            harness.open_timeout = harness_module.OPEN_TIMEOUT_SEC
            with real(args, **kwargs):
                yield

        monkeypatch.setattr(harness_module, "_browser_process", launches)
        harness.open_timeout = 1.0
        with pytest.warns(RuntimeWarning, match="não abriu a página do roteiro"):
            assert harness.run("return 'depois da reabertura';") == "depois da reabertura"

    assert len(calls) == 2
    assert len(profiles) == 2
    assert [leftovers(name) for name in profiles] == [[], []]


def test_page_requested_without_runner_start_is_not_reopened(
    browser: Path, profiles: list[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """O navegador pediu a página e parou antes do roteiro: não reabre."""
    monkeypatch.setattr(harness_module, "RUNNER_PAGE", "<html><body>parado</body></html>")
    calls: list[int] = []

    @contextmanager
    def fetches_page(args: list[str], **kwargs: object) -> Iterator[None]:
        calls.append(1)
        with urllib.request.urlopen(args[-1], timeout=5) as response:  # noqa: S310
            assert response.status == 200
        yield

    monkeypatch.setattr(harness_module, "_browser_process", fetches_page)
    with browser_harness(browser) as harness:
        harness.open_timeout = 0.2
        with pytest.raises(AssertionError, match="roteiro não começou") as caught:
            harness.run("return 1;")

    assert "página do roteiro foi pedida" in str(caught.value)
    assert len(calls) == 1
    assert len(profiles) == 1
    assert not leftovers(profiles[0])


def test_browser_that_never_opens_fails_after_one_retry(
    browser: Path, profiles: list[str], monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Duas aberturas sem a página abrir: desiste com erro claro, sem terceira tentativa."""
    calls: list[int] = []

    @contextmanager
    def launches(args: list[str], **kwargs: object) -> Iterator[None]:
        calls.append(1)
        yield

    monkeypatch.setattr(harness_module, "_browser_process", launches)
    with browser_harness(browser) as harness:
        harness.open_timeout = 0.2
        with pytest.warns(RuntimeWarning, match="não abriu a página do roteiro"), \
                pytest.raises(AssertionError) as caught:
            harness.run("await step('não pode rodar'); return 1;")

    message = str(caught.value)
    assert "não abriu a página do roteiro" in message
    assert "2 tentativas" in message
    assert len(calls) == 2
    assert len(profiles) == 2
    assert [leftovers(name) for name in profiles] == [[], []]
