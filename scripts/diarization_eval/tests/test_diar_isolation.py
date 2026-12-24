"""`check-isolation` (plano, seção 1; CA-DIAR-04): S1."""

from __future__ import annotations

import io
import shutil
import subprocess
from pathlib import Path

import pytest
from scripts.diarization_eval import contracts, isolation

ALLOWED = [
    "scripts/diarization_eval/__main__.py",
    "scripts/diarization_eval/scoring/uv.lock",
    "scripts/diarization_eval/tests/test_diar_runner.py",
    "tests/fixtures/diarization_eval/roteiros/med-2a.json",
    "Docs/avaliacoes/diarizacao/relatorio.md",
    "Docs/avaliacoes/diarizacao/gabaritos/med-2a.rttm",
    "intent/avaliar-diarizacao/plan.md",
    "Docs/STATE.md",
    "intent/BACKLOG.md",
]

REFUSED = [
    "backend/cras_atas/config.py",
    "frontend/js/app.js",
    ".github/workflows/ci.yml",
    "pyproject.toml",
    "uv.lock",
    "tests/unit/test_diar_algo.py",
    "tests/conftest.py",
    "tests/fixtures/minutes_eval/x.json",
    "scripts/run_minutes_eval.py",
    "scripts/diarization_eval_extra/x.py",
    "Docs/avaliacoes/outra/x.md",
    "Docs/STATE.md.bak",
    "intent/avaliar-diarizacao-2/plan.md",
    "CLAUDE.md",
]


def test_changed_paths_are_allowed() -> None:
    assert isolation.ALLOWED_PATTERNS == (
        "scripts/diarization_eval/**",
        "tests/fixtures/diarization_eval/**",
        "Docs/avaliacoes/diarizacao/**",
        "intent/avaliar-diarizacao/**",
        "Docs/STATE.md",
        "intent/BACKLOG.md",
    )
    assert isolation.disallowed(ALLOWED) == []
    assert isolation.disallowed(ALLOWED + REFUSED) == REFUSED


def test_each_slice_only_touches_its_rows() -> None:
    s1 = [
        "scripts/diarization_eval/__init__.py",
        "scripts/diarization_eval/__main__.py",
        "scripts/diarization_eval/README.md",
        "scripts/diarization_eval/ruff.toml",
        "scripts/diarization_eval/contracts.py",
        "scripts/diarization_eval/assets.json",
        "scripts/diarization_eval/integrity.py",
        "scripts/diarization_eval/privacy.py",
        "scripts/diarization_eval/isolation.py",
        "scripts/diarization_eval/cleanup.py",
        "scripts/diarization_eval/tests/conftest.py",
        "scripts/diarization_eval/tests/test_diar_contracts.py",
        "scripts/diarization_eval/tests/test_diar_cleanup.py",
        "intent/avaliar-diarizacao/plan.md",
    ]
    assert isolation.disallowed(s1, slice_id="S1") == []
    others = [
        "scripts/diarization_eval/runner.py",
        "scripts/diarization_eval/tests/test_diar_runner.py",
        "scripts/diarization_eval/scoring/score.py",
        "Docs/avaliacoes/diarizacao/manifesto.json",
    ]
    assert isolation.disallowed(s1 + others, slice_id="S1") == others
    assert isolation.disallowed(["scripts/diarization_eval/runner.py"], slice_id="S3") == []
    assert isolation.disallowed(["scripts/diarization_eval/scoring/uv.lock"], slice_id="S4") == []
    assert (
        isolation.disallowed(["tests/fixtures/diarization_eval/roteiros/cal-2.json"], slice_id="S5")
        == []
    )


def test_execution_slices_include_their_result_files() -> None:
    assert "Docs/avaliacoes/diarizacao/declaracoes.json" in isolation.SLICE_PATTERNS["X1"]
    assert "Docs/avaliacoes/diarizacao/palavras/**" in isolation.SLICE_PATTERNS["X3a"]
    assert isolation.disallowed(["Docs/avaliacoes/diarizacao/execucoes/E4-A.json"], "X3a") == []
    assert isolation.disallowed(["Docs/avaliacoes/diarizacao/execucoes/E5-A.json"], "X3a") == [
        "Docs/avaliacoes/diarizacao/execucoes/E5-A.json"
    ]
    assert isolation.disallowed(["Docs/STATE.md"], slice_id="X4") == []
    assert isolation.disallowed(["Docs/STATE.md"], slice_id="S2") == ["Docs/STATE.md"]
    with pytest.raises(contracts.UsageError):
        isolation.disallowed([], slice_id="S9")


def test_optional_stage_files_belong_to_x3b() -> None:
    path = "Docs/avaliacoes/diarizacao/execucoes/E7-A.json"
    assert isolation.disallowed([path], slice_id="X3b") == []
    assert isolation.disallowed([path], slice_id="X3a") == [path]


def _git(repo: Path, *args: str) -> str:
    git = shutil.which("git")
    assert git
    return subprocess.run(  # noqa: S603 - git com argumentos fixos, sem shell
        [git, "-c", "user.name=Teste", "-c", "user.email=teste@example.invalid", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def _repo_with_change(tmp_path: Path, changed: list[str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "base")
    (repo / "README.md").write_text("base\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "switch", "-q", "-c", "feat/diar-s9")
    for name in changed:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fatia")
    return repo


def test_check_against_a_git_base(tmp_path: Path) -> None:
    repo = _repo_with_change(
        tmp_path,
        ["scripts/diarization_eval/contracts.py", "pyproject.toml", "Docs/ação.md"],
    )
    out, err = io.StringIO(), io.StringIO()
    code = isolation.check("base", repo_root=repo, out=out, err=err)
    assert code == contracts.ExitCode.USAGE
    assert "pyproject.toml" in err.getvalue()
    assert "Docs/ação.md" in err.getvalue()
    assert "contracts.py" not in err.getvalue()

    clean = _repo_with_change(tmp_path / "limpo", ["scripts/diarization_eval/contracts.py"])
    out = io.StringIO()
    assert isolation.check("base", repo_root=clean, out=out, err=io.StringIO()) == 0
    assert "1 arquivo" in out.getvalue()


def test_bad_base_is_a_usage_error(tmp_path: Path) -> None:
    repo = _repo_with_change(tmp_path, ["scripts/diarization_eval/x.py"])
    err = io.StringIO()
    assert isolation.check("nao-existe", repo_root=repo, out=io.StringIO(), err=err) == 2
    assert "nao-existe" in err.getvalue()


def test_moved_app_file_is_refused(tmp_path: Path) -> None:
    """Com detecção de renomeação, o Git listaria só o destino."""
    repo = _repo_with_change(tmp_path, ["backend/app.py"])
    (repo / "backend" / "app.py").write_text("conteudo do app\n" * 20, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "app")
    _git(repo, "tag", "base-app")
    (repo / "scripts" / "diarization_eval").mkdir(parents=True)
    _git(repo, "mv", "backend/app.py", "scripts/diarization_eval/cleanup.py")
    _git(repo, "commit", "-q", "-m", "move")
    err = io.StringIO()
    code = isolation.check("base-app", slice_id="S1", repo_root=repo, out=io.StringIO(), err=err)
    assert code == contracts.ExitCode.USAGE
    assert "backend/app.py" in err.getvalue()


def test_untracked_file_outside_the_list_is_refused(tmp_path: Path) -> None:
    repo = _repo_with_change(tmp_path, ["scripts/diarization_eval/contracts.py"])
    (repo / "frontend").mkdir()
    (repo / "frontend" / "novo.js").write_text("x\n", encoding="utf-8")
    err = io.StringIO()
    assert isolation.check("base", repo_root=repo, out=io.StringIO(), err=err) == 2
    assert "frontend/novo.js" in err.getvalue()
