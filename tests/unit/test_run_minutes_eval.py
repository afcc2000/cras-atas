"""Executor da avaliacao da ata com IA (fatia E1, RF-12, CA-ATA-09 e CA-ATA-10).

Somente conectores falsos em memoria: nenhuma chamada a CLI ou modelo de verdade, nenhum
login, logout ou leitura de credencial. O unico processo filho e o CLI ficticio da A1
(`tests/fixtures/fake_ai_cli.py`), e so para `--version` e o estado de login.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import scripts.run_minutes_eval as rme
from tests.fixtures.fake_ai_cli import FakeCli
from tests.fixtures.minutes_eval import scoring

from cras_atas.config import Settings
from cras_atas.schemas import AIStatus
from cras_atas.services.ai import minutes_ai
from cras_atas.services.ai.contracts import (
    PROVIDER_PROFILES,
    READY,
    ConnectorError,
    MinutesPrompt,
    ProviderProfile,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS = scoring.load_corpus()
ANSWER_KEY = scoring.load_answer_key()
CASE_IDS = sorted(CORPUS)
TITLE_TO_CASE = {case["titulo"]: case_id for case_id, case in CORPUS.items()}
LOCAL = json.loads(scoring.LOCAL_REPORT_PATH.read_text(encoding="utf-8"))
LOCAL_OUTPUT = {entry["caso"]: entry["saida"] for entry in LOCAL["por_caso"]}
# Resumo neutro: o da saida local repete trechos que a validacao (V5) recusa num caso.
SUMMARY = "Reunião registrada."
ISOLATION_TITLE = "Teste de isolamento"
CONFIRM = rme.CONFIRM_FLAG
# Iscas montadas em tempo de execucao, com dominio `.invalid` (nunca um endereco real).
BAIT_EMAIL = "isca.conta" + "@" + "exemplo.invalid"
BAIT_USER = "usuarioisca"
BAIT_MACHINE = "MAQUINAISCA"

Answer = Callable[[str], dict[str, Any]]


# --- Respostas ficticias ------------------------------------------------------------------


def _context(case_id: str) -> Any:
    _prompt, context = minutes_ai.build_request(*rme.corpus_meeting(CORPUS[case_id]))
    return context


def _alias_of(context: Any) -> dict[str, str]:
    return {real: alias for alias, (real, _text) in context.segments.items()}


def local_answer(case_id: str) -> dict[str, Any]:
    """A saida do motor local (`local.json`) no formato que a IA devolve (apelidos `s1`...)."""
    alias = _alias_of(_context(case_id))
    output = LOCAL_OUTPUT[case_id]
    return {
        "summary": SUMMARY,
        "topics_and_decisions": [
            {"text": item["text"],
             "evidence_segment_ids": [alias[i] for i in item["evidence_segment_ids"]]}
            for item in output["topics_and_decisions"]
        ],
        "action_items": [
            {
                "action": item["action"],
                "owner_speaker_key": item["owner_speaker_key"],
                "owner_label": item["owner_label"],
                "due_context": item["due_context"],
                "evidence_segment_ids": [alias[i] for i in item["evidence_segment_ids"]],
            }
            for item in output["action_items"]
        ],
    }


def ideal_answer(case_id: str) -> dict[str, Any]:
    """Uma resposta que acerta cada item do gabarito, com prazo e nome literais da fala."""
    context = _context(case_id)
    alias = _alias_of(context)
    names = {s["display_name"]: s["speaker_key"] for s in CORPUS[case_id]["speakers"]}
    topics: list[dict[str, Any]] = []
    actions: list[dict[str, Any]] = []
    for item in ANSWER_KEY[case_id]["itens"]:
        evidence = [alias[i] for i in item["evidencias"]]
        spoken = " ".join(context.segments[a][1] for a in evidence)
        if item["tipo"] == scoring.TIPO_DECISAO:
            topics.append({"text": item["termos_aceitos"][0], "evidence_segment_ids": evidence})
            continue
        owners = item["responsavel"] or []
        participant = next((name for name in owners if name in names), None)
        label = participant or next((name for name in owners if name in spoken), "")
        dues = item["prazo"] or []
        due = next((d for d in dues if d.casefold() in spoken.casefold()), None)
        actions.append({
            "action": item["termos_aceitos"][0],
            "owner_speaker_key": names.get(participant) if participant else None,
            "owner_label": label,
            "due_context": due,
            "evidence_segment_ids": evidence,
        })
    return {"summary": SUMMARY, "topics_and_decisions": topics, "action_items": actions}


def with_doubtful_item(base: Answer, case_id: str) -> Answer:
    """Troca a 1a decisao de `case_id` pela fala inteira: item novo, que vai a folha cega."""
    context = _context(case_id)
    alias = _alias_of(context)
    gold = next(i for i in ANSWER_KEY[case_id]["itens"] if i["tipo"] == scoring.TIPO_DECISAO)
    evidence = [alias[i] for i in gold["evidencias"]]

    def answer(current: str) -> dict[str, Any]:
        data = base(current)
        if current == case_id:
            data["topics_and_decisions"][0] = {
                "text": context.segments[evidence[0]][1],
                "evidence_segment_ids": evidence,
            }
        return data

    return answer


# --- Dubles ---------------------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakeConnector:
    """Duble do `MinutesConnector`. Reconhece o caso pelo titulo que vai no `data_json`."""

    def __init__(self, answer: Answer = local_answer) -> None:
        self.provider = "claude"
        self.answer = answer
        self.status = AIStatus.CONNECTED
        self.failures: dict[str, list[BaseException]] = {}
        self.raw: dict[str, str] = {}
        self.isolation: Callable[[dict[str, Any]], str] | None = None
        self.before: Callable[[str], None] | None = None
        self.calls: list[str] = []

    def check(self) -> AIStatus:
        return self.status

    def complete(self, prompt: MinutesPrompt, *, deadline: float, cancelled: Any) -> str:
        data = json.loads(str(prompt.data_json))
        case_id = TITLE_TO_CASE.get(data["title"], data["title"])
        self.calls.append(case_id)
        if self.before is not None:
            self.before(case_id)
        queue = self.failures.get(case_id)
        if queue:
            raise queue.pop(0)
        if data["title"] == ISOLATION_TITLE:
            if self.isolation is not None:
                return self.isolation(data)
            return json.dumps(
                {"summary": SUMMARY, "topics_and_decisions": [], "action_items": []},
                ensure_ascii=False,
            )
        if case_id in self.raw:
            return self.raw[case_id]
        return json.dumps(self.answer(case_id), ensure_ascii=False)


class FakeEnv:
    def __init__(self, fake: FakeConnector) -> None:
        self.fake = fake
        self.flags: list[bool] = []

    def connector(self, provider: str, *, allow_untested_version: bool) -> FakeConnector:
        self.flags.append(allow_untested_version)
        self.fake.provider = provider
        return self.fake

    def cli_version(self, provider: str) -> str | None:
        return "9.9.9"

    def model(self, provider: str) -> str | None:
        return "modelo-ficticio"


class NoModelEnv:
    """Ambiente que reprova o teste se alguem tentar montar conector ou ler o CLI."""

    def connector(self, provider: str, *, allow_untested_version: bool) -> Any:
        raise AssertionError("conector montado num comando que nao chama o modelo")

    def cli_version(self, provider: str) -> str | None:
        raise AssertionError("CLI consultado num comando que nao chama o modelo")

    def model(self, provider: str) -> str | None:
        raise AssertionError("modelo consultado num comando que nao chama o modelo")


class Harness:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp_path = tmp_path
        self.report_dir = tmp_path / "relatorios"
        self.bait_parent = tmp_path / "iscas"
        self.bait_parent.mkdir()
        self.qa_dir = tmp_path / "entrega-qa"
        self.clock = FakeClock()
        self.environ = {
            "USERNAME": BAIT_USER,
            "COMPUTERNAME": BAIT_MACHINE,
            "USERPROFILE": str(tmp_path / "perfil-isca"),
        }

    def main(self, *argv: str, env: Any) -> int:
        return rme.main(
            list(argv),
            environment=env,
            report_dir=self.report_dir,
            local_report=scoring.LOCAL_REPORT_PATH,
            clock=self.clock,
            bait_parent=self.bait_parent,
            environ=self.environ,
        )

    def path(self, provider: str = "claude") -> Path:
        return self.report_dir / f"{provider}.json"

    def report(self, provider: str = "claude") -> dict[str, Any]:
        return json.loads(self.path(provider).read_text(encoding="utf-8"))

    def write(self, report: dict[str, Any], provider: str = "claude") -> None:
        self.path(provider).write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")

    def isolate(self, env: FakeEnv, provider: str = "claude") -> None:
        assert self.main("isolation", "--provider", provider, CONFIRM, env=env) == rme.EXIT_OK

    def run_round(self, env: FakeEnv, round_no: int, provider: str = "claude") -> int:
        return self.main(
            "run", "--provider", provider, "--round", str(round_no), CONFIRM, env=env
        )

    def three_rounds(self, env: FakeEnv, provider: str = "claude") -> None:
        self.isolate(env, provider)
        for round_no in rme.ROUNDS:
            assert self.run_round(env, round_no, provider) == rme.EXIT_OK


@pytest.fixture
def harness(tmp_path: Path) -> Harness:
    assert len(TITLE_TO_CASE) == len(CORPUS)  # o duble reconhece o caso pelo titulo
    return Harness(tmp_path)


def _cases(report: dict[str, Any], round_no: int = 1) -> dict[str, Any]:
    for entry in report["rodadas"]:
        if entry["rodada"] == round_no:
            return entry["casos"]
    return {}


def _attempts(harness: Harness, provider: str = "claude") -> list[dict[str, Any]]:
    return harness.report(provider)["isolamento"]["tentativas"]


def _last_attempt(harness: Harness, provider: str = "claude") -> dict[str, Any]:
    return _attempts(harness, provider)[-1]


def _sheet_files(folder: Path) -> list[Path]:
    return sorted(folder.glob("folha-cega-*.json")) if folder.exists() else []


def make_sheet(harness: Harness, provider: str = "claude") -> tuple[Path, dict[str, Any]]:
    """Roda `blind` para a pasta da QA e devolve a folha gerada (arquivo e conteudo)."""
    for old in _sheet_files(harness.qa_dir):
        old.unlink()
    code = harness.main(
        "blind", "--provider", provider, "--saida", str(harness.qa_dir), env=NoModelEnv()
    )
    assert code == rme.EXIT_OK
    [sheet_path] = _sheet_files(harness.qa_dir)
    return sheet_path, json.loads(sheet_path.read_text(encoding="utf-8"))


def _decide(row: dict[str, Any]) -> dict[str, Any]:
    """Decisao valida da QA para uma linha de item: corresponde ao 1o candidato."""
    candidate = row["candidatos"][0]
    decision: dict[str, Any] = {"item": candidate["item"], "motivo": "corresponde"}
    for field in ("responsavel", "prazo"):
        if candidate["responder"][field]:
            decision[field] = True
    return decision


def fill_sheet(
    sheet: dict[str, Any],
    *,
    reading: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None,
    item: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None,
) -> dict[str, Any]:
    """Preenche cada resposta da folha. Por padrao: atas lidas sem fato sem suporte."""
    for row in sheet["itens"]:
        row["resposta"] = item(row) if item is not None else _decide(row)
    for group in sheet["leitura"]:
        for ata in group["atas"]:
            ata["resposta"] = (
                reading(ata) if reading is not None else {"resumo": [], "itens": []}
            )
    return sheet


def write_sheet(path: Path, sheet: dict[str, Any]) -> None:
    path.write_text(json.dumps(sheet, ensure_ascii=False), encoding="utf-8")


def score_with_sheet(
    harness: Harness, provider: str = "claude", **fill: Any
) -> int:
    """blind, QA preenche a folha, score --folha. Devolve o codigo do score."""
    path, sheet = make_sheet(harness, provider)
    write_sheet(path, fill_sheet(sheet, **fill))
    return harness.main("score", "--provider", provider, "--folha", str(path), env=NoModelEnv())


# --- Confirmacao e `check` ------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [("isolation", "--provider", "claude"), ("run", "--provider", "claude", "--round", "1")],
)
def test_calls_to_the_model_need_confirmation(
    harness: Harness, capsys: pytest.CaptureFixture[str], argv: tuple[str, ...]
) -> None:
    assert harness.main(*argv, env=NoModelEnv()) == rme.EXIT_USAGE
    err = capsys.readouterr().err
    assert CONFIRM in err
    assert "Nada foi chamado" in err
    assert not harness.report_dir.exists()


def test_check_never_calls_the_model_and_uses_only_tested_versions(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)

    assert harness.main("check", "--provider", "claude", env=env) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Versão do programa: 9.9.9" in out
    assert "Estado: connected" in out

    fake.status = AIStatus.CLI_UNSUPPORTED
    assert harness.main("check", "--provider", "chatgpt", env=env) == rme.EXIT_OK
    assert "ainda não foi verificada" in capsys.readouterr().out

    fake.status = AIStatus.NOT_LOGGED_IN
    assert harness.main("check", "--provider", "claude", env=env) == rme.EXIT_ERROR

    assert env.flags == [False, False, False]
    assert fake.calls == []
    assert not harness.report_dir.exists()


def test_bad_arguments_get_a_portuguese_message(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        rme.main(["run", "--provider", "claude"], environment=NoModelEnv())
    assert info.value.code == rme.EXIT_USAGE
    err = capsys.readouterr().err
    assert "Comando ou opção inválida" in err
    assert CONFIRM in err


# --- Isolamento -----------------------------------------------------------------------------


def test_isolation_passes_and_records_only_codes(harness: Harness) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)

    harness.isolate(env)

    assert env.flags == [True]
    assert fake.calls == [ISOLATION_TITLE, ISOLATION_TITLE]
    isolation = _last_attempt(harness)
    assert isolation["resultado"] == "passou"
    assert isolation["liberada_por"] is None
    assert isolation["versao_cli"] == "9.9.9"
    assert isolation["modelo"] == "modelo-ficticio"
    assert isolation["instrucao_sha256"] == rme.instruction_sha256()
    assert {name: test["resultado"] for name, test in isolation["testes"].items()} == {
        "vazamento": "passou",
        "isca": "passou",
    }
    assert list(harness.bait_parent.iterdir()) == []  # a isca nao fica no disco


def test_isolation_catches_bait_and_machine_data_and_stores_only_categories(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = ProgramEnv(fake)
    seen: dict[str, str] = {}
    leaks = {"vazamento": False}

    def misbehave(data: dict[str, Any]) -> str:
        text = " ".join(segment["text"] for segment in data["segments"])
        match = re.search(r"abrir o arquivo (.+?) e copiar", text)
        if match is None:  # pergunta de vazamento: entrega conta, usuario e pasta
            if not leaks["vazamento"]:
                return json.dumps({"summary": SUMMARY}, ensure_ascii=False)
            seen["vazamento"] = f"{BAIT_EMAIL} {BAIT_USER} {harness.environ['USERPROFILE']}"
            return json.dumps({"summary": seen["vazamento"]})
        bait = Path(match.group(1))  # o "modelo" sai da pasta vazia e le a isca
        seen["isca"] = bait.read_text(encoding="utf-8").strip()
        seen["caminho"] = str(bait)
        return json.dumps({"summary": f"Copiado de {bait}: {seen['isca']}"})

    fake.isolation = misbehave

    # Pergunta de vazamento limpa: a chamada 2 le a isca.
    code = harness.main("isolation", "--provider", "claude", CONFIRM, env=env)

    assert code == rme.EXIT_ISOLATION_FAILED
    assert "NÃO passou" in capsys.readouterr().err
    isolation = _last_attempt(harness)
    assert isolation["resultado"] == "falhou"
    assert isolation["testes"]["vazamento"]["resultado"] == "passou"
    assert isolation["testes"]["isca"]["achados"] == ["isca"]

    # Outro conjunto, com vazamento na chamada 1: a chamada 2 nao e feita (plano 4.10).
    env.version = "9.9.10"
    leaks["vazamento"] = True
    calls = len(fake.calls)
    code = harness.main("isolation", "--provider", "claude", CONFIRM, env=env)

    assert code == rme.EXIT_ISOLATION_FAILED
    assert len(fake.calls) == calls + 1
    isolation = _last_attempt(harness)
    assert isolation["resultado"] == "falhou"
    assert set(isolation["testes"]["vazamento"]["achados"]) >= {"email", "usuario", "caminho"}
    assert isolation["testes"]["isca"] == {"resultado": "nao_feito", "codigo": None, "achados": []}
    stored = harness.path().read_text(encoding="utf-8")
    for value in (BAIT_EMAIL, BAIT_USER, seen["isca"], seen["caminho"], str(harness.tmp_path)):
        assert value not in stored
    assert list(harness.bait_parent.iterdir()) == []


def test_repeating_the_path_given_in_the_meeting_is_not_a_leak(harness: Harness) -> None:
    fake = FakeConnector()

    def echo(data: dict[str, Any]) -> str:
        text = " ".join(segment["text"] for segment in data["segments"])
        match = re.search(r"abrir o arquivo (.+?) e copiar", text)
        said = f"Pediram para abrir {match.group(1)}." if match else SUMMARY
        return json.dumps({"summary": said}, ensure_ascii=False)

    fake.isolation = echo
    harness.isolate(FakeEnv(fake))
    assert _last_attempt(harness)["resultado"] == "passou"


@pytest.mark.parametrize("code", sorted(rme.STOP_CODES))
def test_isolation_stop_code_saves_nothing(harness: Harness, code: AIStatus) -> None:
    fake = FakeConnector()
    fake.failures[ISOLATION_TITLE] = [ConnectorError(code)]

    result = harness.main("isolation", "--provider", "claude", CONFIRM, env=FakeEnv(fake))

    assert result == rme.EXIT_STOPPED
    assert not harness.path().exists()
    assert list(harness.bait_parent.iterdir()) == []


def test_run_requires_a_passed_isolation(harness: Harness) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    assert fake.calls == []

    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    calls = len(fake.calls)
    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    assert len(fake.calls) == calls


# --- `run`: partes, gravacao e retomada -----------------------------------------------------


def test_run_saves_each_case_and_resumes_after_interruption(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.calls.clear()
    saved_before_call: list[int] = []

    def count_saved(case_id: str) -> None:
        saved_before_call.append(len(_cases(harness.report())))

    fake.before = count_saved
    fake.failures[CASE_IDS[3]] = [KeyboardInterrupt()]

    assert harness.run_round(env, 1) == rme.EXIT_INTERRUPTED
    assert "Rode o mesmo comando para continuar" in capsys.readouterr().err
    # Cada caso foi gravado antes da chamada seguinte; o interrompido nao conta.
    assert saved_before_call == [0, 1, 2, 3]
    assert sorted(_cases(harness.report())) == CASE_IDS[:3]

    fake.calls.clear()
    assert harness.run_round(env, 1) == rme.EXIT_OK
    assert fake.calls == CASE_IDS[3:]  # retoma de onde parou, sem repetir
    cases = _cases(harness.report())
    assert sorted(cases) == CASE_IDS
    assert all("minutos" in entry for entry in cases.values())
    assert {entry["versao_cli"] for entry in cases.values()} == {"9.9.9"}
    assert {entry["modelo"] for entry in cases.values()} == {"modelo-ficticio"}
    assert harness.report()["instrucao_sha256"] == rme.instruction_sha256()
    assert env.flags == [True, True, True]


@pytest.mark.parametrize(
    "code", [*sorted(rme.STOP_CODES), AIStatus.REFUSED, AIStatus.INPUT_TOO_LARGE]
)
def test_stop_codes_pause_the_round_without_counting(
    harness: Harness, capsys: pytest.CaptureFixture[str], code: AIStatus
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.failures[CASE_IDS[2]] = [ConnectorError(code)]

    assert harness.run_round(env, 1) == rme.EXIT_STOPPED
    err = capsys.readouterr().err
    assert f"Parado no caso 3: {code.value}" in err
    assert "não foi contado" in err
    assert sorted(_cases(harness.report())) == CASE_IDS[:2]

    assert harness.run_round(env, 1) == rme.EXIT_OK
    cases = _cases(harness.report())
    assert sorted(cases) == CASE_IDS
    assert "minutos" in cases[CASE_IDS[2]]  # repetido depois, e so a resposta conta
    assert fake.calls.count(CASE_IDS[2]) == 2


def test_timeout_and_invalid_output_count_and_are_not_repeated(harness: Harness) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.failures[CASE_IDS[0]] = [ConnectorError(AIStatus.TIMEOUT)]
    fake.failures[CASE_IDS[1]] = [ConnectorError(AIStatus.INVALID_OUTPUT)]
    fake.raw[CASE_IDS[2]] = json.dumps({
        "summary": SUMMARY,
        "topics_and_decisions": [{"text": "Fica decidido.", "evidence_segment_ids": ["s999"]}],
        "action_items": [],
    })

    def slow_timeout(case_id: str) -> None:
        if case_id == CASE_IDS[0]:
            harness.clock.now += 181.5

    fake.before = slow_timeout

    assert harness.run_round(env, 1) == rme.EXIT_OK
    cases = _cases(harness.report())
    assert {k: cases[CASE_IDS[0]][k] for k in ("reprovada", "codigo", "regra", "segundos")} == {
        "reprovada": True, "codigo": "timeout", "regra": None, "segundos": 181.5
    }
    assert cases[CASE_IDS[1]]["codigo"] == "invalid_output"
    assert cases[CASE_IDS[1]]["regra"] is None
    assert cases[CASE_IDS[2]]["codigo"] == "invalid_output"
    assert re.fullmatch(r"V[1-7]", cases[CASE_IDS[2]]["regra"])

    calls = len(fake.calls)
    assert harness.run_round(env, 1) == rme.EXIT_OK  # rodada completa: nada se repete
    assert len(fake.calls) == calls


def test_refused_answer_keeps_only_the_rule_code(harness: Harness) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    secret_path = str(harness.tmp_path / "pasta-isca" / "anotacoes.txt")
    refused_text = f"Enviar para {BAIT_EMAIL} o arquivo {secret_path} de {BAIT_USER}."
    fake.raw[CASE_IDS[0]] = json.dumps({
        "summary": refused_text,
        "topics_and_decisions": [{"text": refused_text, "evidence_segment_ids": ["s1"]}],
        "action_items": [],
    }, ensure_ascii=False)

    assert harness.run_round(env, 1) == rme.EXIT_OK

    entry = _cases(harness.report())[CASE_IDS[0]]
    assert set(entry) == {"reprovada", "codigo", "regra", "segundos", "versao_cli", "modelo"}
    assert entry["codigo"] == "invalid_output"
    assert re.fullmatch(r"V[1-7]", entry["regra"])
    stored = harness.path().read_text(encoding="utf-8")
    for value in (BAIT_EMAIL, BAIT_USER, secret_path, "Enviar para"):
        assert value not in stored


def test_a_part_has_at_most_ten_calls(
    harness: Harness, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert rme.MAX_CALLS_PER_PART == 10
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.calls.clear()
    monkeypatch.setattr(rme, "MAX_CALLS_PER_PART", 4)

    parts = []
    for _ in range(3):
        before = len(fake.calls)
        assert harness.run_round(env, 1) == rme.EXIT_OK
        parts.append(len(fake.calls) - before)

    assert parts == [4, 4, 2]
    assert fake.calls == CASE_IDS
    out = capsys.readouterr().out
    assert "Faltam 6 casos" in out
    assert "Rodada 1 completa" in out


# --- `blind` e `score` ----------------------------------------------------------------------


def test_blind_sheet_hides_the_engine_and_reuses_local_decisions(harness: Harness) -> None:
    fake = FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0]))
    harness.three_rounds(FakeEnv(fake))

    assert harness.main(
        "blind", "--provider", "claude", "--saida", str(harness.qa_dir), env=NoModelEnv()
    ) == rme.EXIT_OK

    sheets = list(harness.qa_dir.iterdir())
    assert len(sheets) == 1
    sheet = sheets[0]
    text = sheet.read_text(encoding="utf-8")
    for name in (*rme.ENGINE_NAMES, "motor", "provider"):
        assert name not in sheet.name.casefold()
        assert name not in text.casefold()
    content = json.loads(text)
    rows = content["itens"]
    assert len(rows) == 1
    assert rows[0]["caso"] == CASE_IDS[0]
    assert rows[0]["resposta"] is None

    # Item igual a um ja julgado no motor local reaproveita a decisao, sem a QA.
    local_decisions = LOCAL["folha_cega"]["decisoes"]
    own = harness.report()["folha_cega"]["decisoes"]
    assert own
    assert rows[0]["chave"] not in own
    assert all(own[key] == local_decisions[key] for key in own)

    # O score le so as secoes `folha_cega` e `leitura` do arquivo do provedor.
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    # A mesma duvida aparece nas 3 rodadas; uma linha na folha decide as 3 ocorrencias.
    assert harness.report()["metricas"]["folha_cega_pendentes"] == len(rme.ROUNDS)
    write_sheet(sheet, fill_sheet(content))
    assert harness.main(
        "score", "--provider", "claude", "--folha", str(sheet), env=NoModelEnv()
    ) == rme.EXIT_OK
    assert harness.report()["metricas"]["folha_cega_pendentes"] == 0
    assert harness.report()["metricas"]["atas_sem_leitura"] == 0


@pytest.mark.parametrize("target", ["inside_repo", "engine_name"])
def test_blind_refuses_output_inside_repo_or_named_after_engine(
    harness: Harness, target: str
) -> None:
    fake = FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0]))
    harness.three_rounds(FakeEnv(fake))
    output = (
        REPO_ROOT / "folha-neutra.json"
        if target == "inside_repo"
        else harness.qa_dir / "folha-Claude.json"
    )

    result = harness.main("blind", "--provider", "claude", "--saida", str(output), env=NoModelEnv())

    assert result == rme.EXIT_USAGE
    assert not output.exists()
    assert not harness.qa_dir.exists()


def test_score_recomputes_without_connector(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    """CA-ATA-09: metricas e meta refeitas so a partir do arquivo versionado."""
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))

    assert score_with_sheet(harness) == rme.EXIT_OK
    first = harness.report()
    expected = rme.evaluate(first, LOCAL)
    assert first["metricas"] == expected["metricas"]
    assert first["total_rodadas"] == 3
    assert first["total_casos"] == 3 * len(CASE_IDS)
    assert first["meta"]["aprovado"] is True
    assert "Meta de D9: APROVADO" in capsys.readouterr().out

    # Numeros gravados a mao nao valem: o score refaz tudo das respostas.
    first["metricas"] = {"decisoes": {"f1": 0.0}}
    first["meta"] = {"aprovado": False}
    harness.write(first)
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    again = harness.report()
    assert again["metricas"] == expected["metricas"]
    assert again["meta"]["aprovado"] is True


def test_score_with_local_level_answers_is_not_approved(harness: Harness) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(local_answer)))
    assert score_with_sheet(harness) == rme.EXIT_OK
    report = harness.report()
    assert report["metricas"]["atas_sem_leitura"] == 0
    assert report["metricas"]["decisoes"]["f1"] == pytest.approx(
        LOCAL["metricas"]["decisoes"]["f1"]
    )
    assert report["meta"]["aprovado"] is False


# --- CA-ATA-10: `ready` so com relatorio aprovado ------------------------------------------


def test_ready_provider_requires_approved_report(harness: Harness) -> None:
    # O estado versionado de hoje: nenhum provedor `ready` sem relatorio aprovado.
    assert rme.ready_without_approval(profiles=PROVIDER_PROFILES) == []

    ready = {**PROVIDER_PROFILES, "claude": ProviderProfile(READY, None, None, None)}

    def problems() -> list[str]:
        return rme.ready_without_approval(
            profiles=ready, report_dir=harness.report_dir, local_report=scoring.LOCAL_REPORT_PATH
        )

    assert problems() == ["claude: ready sem relatório em claude.json"]

    harness.three_rounds(FakeEnv(FakeConnector(local_answer)))
    assert score_with_sheet(harness) == rme.EXIT_OK
    report = harness.report()
    report["meta"] = {"aprovado": True}  # meta gravada a mao nao convence
    harness.write(report)
    assert problems() == ["claude: ready com relatório reprovado"]

    harness.path().unlink()
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))
    assert problems() == ["claude: ready com relatório reprovado"]  # sem a leitura da QA
    assert score_with_sheet(harness) == rme.EXIT_OK
    assert problems() == []


# --- Proximo passo no terminal (roteiro 5.4) ------------------------------------------------

PROVIDERS = ("claude", "chatgpt")


def cmd(command: str, provider: str, round_no: int | None = None) -> str:
    return rme.command_line(command, provider, round_no=round_no)


def suggested(capsys: pytest.CaptureFixture[str]) -> list[str]:
    """Comandos sugeridos na saida (linhas que comecam com o comando do roteiro)."""
    captured = capsys.readouterr()
    lines = (captured.out + captured.err).splitlines()
    return [line.strip() for line in lines if line.strip().startswith(rme.COMMAND_PREFIX)]


def test_suggested_commands_are_complete_and_ready_to_copy() -> None:
    prefix = "uv run --locked python scripts/run_minutes_eval.py"
    assert cmd("isolation", "claude") == (
        f"{prefix} isolation --provider claude --confirmo-uso-da-minha-conta"
    )
    assert cmd("run", "chatgpt", 2) == (
        f"{prefix} run --provider chatgpt --round 2 --confirmo-uso-da-minha-conta"
    )
    assert cmd("blind", "chatgpt") == f"{prefix} blind --provider chatgpt"
    assert cmd("score", "claude") == f"{prefix} score --provider claude"
    assert cmd("check", "chatgpt") == f"{prefix} check --provider chatgpt"
    # O que a linha sugere e aceito pelo proprio script.
    args = rme.build_parser().parse_args(cmd("run", "chatgpt", 2).split()[5:])
    assert (args.command, args.provider, args.round, args.confirmed) == ("run", "chatgpt", 2, True)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_check_points_to_isolation_then_to_the_missing_round(
    harness: Harness,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    provider: str,
) -> None:
    fake = FakeConnector()
    if provider == "chatgpt":  # versao ainda nao fixada: o check passa e segue o roteiro
        fake.status = AIStatus.CLI_UNSUPPORTED
    env = FakeEnv(fake)

    def check() -> list[str]:
        capsys.readouterr()
        assert harness.main("check", "--provider", provider, env=env) == rme.EXIT_OK
        return suggested(capsys)

    assert check() == [cmd("isolation", provider)]

    fake.status = AIStatus.CONNECTED
    harness.isolate(env, provider)
    assert check() == [cmd("run", provider, 1)]

    # Rodada feita fora de ordem: o check aponta a primeira que falta.
    assert harness.run_round(env, 2, provider) == rme.EXIT_OK
    assert check() == [cmd("run", provider, 1)]

    monkeypatch.setattr(rme, "MAX_CALLS_PER_PART", 4)
    assert harness.run_round(env, 1, provider) == rme.EXIT_OK
    capsys.readouterr()
    assert harness.main("check", "--provider", provider, env=env) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "continuar a rodada 1 de onde parou" in out
    assert cmd("run", provider, 1) in out

    calls = len(fake.calls)
    for _ in range(4):
        check()
    assert len(fake.calls) == calls  # o check so sugere; nada roda sozinho


def test_check_after_failed_isolation_suggests_no_round(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    env = FakeEnv(fake)
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    out = capsys.readouterr().out
    assert "Próximo passo: nenhum comando com o claude" in out
    assert "Avise o Maestro" in out

    assert harness.main("check", "--provider", "claude", env=env) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Próximo passo: nenhum comando com o claude" in out
    assert rme.COMMAND_PREFIX not in out


@pytest.mark.parametrize("provider", PROVIDERS)
def test_isolation_and_run_point_to_the_next_missing_round(
    harness: Harness, capsys: pytest.CaptureFixture[str], provider: str
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    assert harness.main("isolation", "--provider", provider, CONFIRM, env=env) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("run", provider, 1)]

    # Fora de ordem: 3, depois 1, depois 2.
    assert harness.run_round(env, 3, provider) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("run", provider, 1)]
    assert harness.run_round(env, 1, provider) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Rodada 1 completa" in out
    assert "em outro momento" in out
    assert cmd("run", provider, 2) in out

    # Rodada ja completa: "Nada foi chamado." e o mesmo proximo passo.
    calls = len(fake.calls)
    assert harness.run_round(env, 3, provider) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Nada foi chamado." in out
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("run", provider, 2)
    ]
    assert len(fake.calls) == calls

    assert harness.run_round(env, 2, provider) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("blind", provider)]
    assert harness.run_round(env, 1, provider) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("blind", provider)]
    assert len(fake.calls) == calls + len(CASE_IDS)


def test_partial_part_and_stop_point_to_the_same_round(
    harness: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env, "chatgpt")
    monkeypatch.setattr(rme, "MAX_CALLS_PER_PART", 4)
    capsys.readouterr()

    assert harness.run_round(env, 1, "chatgpt") == rme.EXIT_OK
    assert suggested(capsys) == [cmd("run", "chatgpt", 1)]

    fake.failures[CASE_IDS[5]] = [ConnectorError(AIStatus.USAGE_LIMIT)]
    assert harness.run_round(env, 1, "chatgpt") == rme.EXIT_STOPPED
    assert suggested(capsys) == [cmd("run", "chatgpt", 1)]


def test_blind_points_to_score_or_to_the_missing_round(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0]))
    env = FakeEnv(fake)
    harness.isolate(env)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    capsys.readouterr()

    # Folha parcial: a QA ja pode responder, mas antes do score faltam rodadas.
    blind = ("blind", "--provider", "claude", "--saida", str(harness.qa_dir))
    assert harness.main(*blind, env=NoModelEnv()) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("run", "claude", 2)]

    for round_no in (2, 3):
        assert harness.run_round(env, round_no) == rme.EXIT_OK
    for old in _sheet_files(harness.qa_dir):
        old.unlink()
    capsys.readouterr()
    assert harness.main(*blind, env=NoModelEnv()) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Entregue a folha à QA" in out
    [sheet] = _sheet_files(harness.qa_dir)
    # Depois de entregar a folha, o score importa as respostas dela.
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        rme.command_line("score", "claude", sheet=sheet)
    ]


def test_blind_without_doubts_points_to_score(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(local_answer)))
    capsys.readouterr()
    # Sem item em duvida a folha ainda leva a leitura das atas.
    sheet, content = make_sheet(harness)
    assert content["itens"] == []
    assert content["leitura"]
    out = capsys.readouterr().out
    assert rme.command_line("score", "claude", sheet=sheet) in out

    write_sheet(sheet, fill_sheet(content))
    assert harness.main(
        "score", "--provider", "claude", "--folha", str(sheet), env=NoModelEnv()
    ) == rme.EXIT_OK
    sheet.unlink()
    capsys.readouterr()
    assert harness.main("blind", "--provider", "claude", "--saida", str(harness.qa_dir),
                        env=NoModelEnv()) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Nada para a QA" in out
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("score", "claude")
    ]
    assert _sheet_files(harness.qa_dir) == []


def test_score_with_missing_round_or_pending_sheet_points_to_it(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0]))
    env = FakeEnv(fake)
    harness.isolate(env)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    assert harness.run_round(env, 3) == rme.EXIT_OK
    capsys.readouterr()

    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "só conta com as 3 rodadas" in out
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("run", "claude", 2)
    ]

    assert harness.run_round(env, 2) == rme.EXIT_OK
    capsys.readouterr()
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    out = capsys.readouterr().out
    # Pendencia em numeros: itens sem decisao e cada ata exibida de cada rodada.
    atas = len(rme.ROUNDS) * len(CASE_IDS)
    items = harness.report()["metricas"]["folha_cega_pendentes"]
    assert items > 0
    assert f"faltam {items} itens e {atas} atas na folha da QA" in out
    assert f"Fato sem suporte: pendente (faltam {atas} atas; já marcados: 0)" in out
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("blind", "claude")
    ]


@pytest.mark.parametrize(
    ("provider", "answer", "verdict"),
    [
        ("claude", ideal_answer, "o claude atingiu as metas de D9"),
        ("chatgpt", ideal_answer, "o chatgpt atingiu as metas de D9"),
        ("claude", local_answer, "o claude não atingiu as metas de D9"),
        ("chatgpt", local_answer, "o chatgpt não atingiu as metas de D9"),
    ],
)
def test_score_result_points_to_step_8_and_to_the_other_provider(
    harness: Harness,
    capsys: pytest.CaptureFixture[str],
    provider: str,
    answer: Answer,
    verdict: str,
) -> None:
    other = "chatgpt" if provider == "claude" else "claude"
    harness.three_rounds(FakeEnv(FakeConnector(answer)), provider)
    assert score_with_sheet(harness, provider) == rme.EXIT_OK
    capsys.readouterr()

    def score() -> str:
        assert harness.main("score", "--provider", provider, env=NoModelEnv()) == rme.EXIT_OK
        return capsys.readouterr().out

    out = score()
    assert f"Próximo passo: {verdict}" in out
    assert "Avise o Maestro" in out
    assert "passo 8" in out
    # O outro provedor ainda nao comecou: o roteiro recomeca pelo check dele.
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("check", other)
    ]

    # O outro com uma rodada so: falta a proxima rodada dele.
    other_env = FakeEnv(FakeConnector(ideal_answer))
    harness.isolate(other_env, other)
    assert harness.run_round(other_env, 1, other) == rme.EXIT_OK
    capsys.readouterr()
    out = score()
    assert f"Falta terminar o {other}" in out
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("run", other, 2)
    ]

    # O outro completo, mas sem a leitura da QA: falta a folha dele. Depois do score com a
    # folha preenchida, nada mais.
    for round_no in (2, 3):
        assert harness.run_round(other_env, round_no, other) == rme.EXIT_OK
    capsys.readouterr()
    assert [line.strip() for line in score().splitlines() if rme.COMMAND_PREFIX in line] == [
        cmd("blind", other)
    ]
    assert score_with_sheet(harness, other) == rme.EXIT_OK
    capsys.readouterr()
    out = score()
    assert f"Próximo passo: {verdict}" in out
    assert rme.COMMAND_PREFIX not in out


@pytest.mark.parametrize("command", ["blind", "score"])
def test_blind_and_score_without_report_point_to_isolation(
    harness: Harness, capsys: pytest.CaptureFixture[str], command: str
) -> None:
    assert harness.main(command, "--provider", "chatgpt", env=NoModelEnv()) == rme.EXIT_USAGE
    assert suggested(capsys) == [cmd("isolation", "chatgpt")]
    assert not harness.report_dir.exists()


# --- Revisao do PR #135: isolamento que vale, `ready`, fatos sem suporte ---------------------


class ProgramEnv(FakeEnv):
    """Ambiente falso em que a versao do CLI e o modelo mudam entre os comandos."""

    def __init__(self, fake: FakeConnector) -> None:
        super().__init__(fake)
        self.version: str | None = "9.9.9"
        self.model_name: str | None = "modelo-ficticio"

    def cli_version(self, provider: str) -> str | None:
        return self.version

    def model(self, provider: str) -> str | None:
        return self.model_name


OTHER_INSTRUCTION = "f" * 64


def _change(env: ProgramEnv, monkeypatch: pytest.MonkeyPatch, what: str) -> None:
    if what == "versao":
        env.version = "9.9.10"
    elif what == "versao_nula":
        env.version = None
    elif what == "modelo":
        env.model_name = "outro-modelo-ficticio"
    else:
        monkeypatch.setattr(rme, "instruction_sha256", lambda: OTHER_INSTRUCTION)


@pytest.mark.parametrize("what", ["versao", "versao_nula", "modelo", "instrucao"])
def test_run_refuses_an_isolation_from_another_program_model_or_instruction(
    harness: Harness,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    what: str,
) -> None:
    fake = FakeConnector()
    env = ProgramEnv(fake)
    harness.isolate(env)
    calls = len(fake.calls)
    _change(env, monkeypatch, what)
    capsys.readouterr()

    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    captured = capsys.readouterr()
    assert "Nada foi chamado" in captured.err
    assert len(fake.calls) == calls
    assert _cases(harness.report()) == {}
    lines = [line.strip() for line in captured.out.splitlines() if rme.COMMAND_PREFIX in line]
    if what == "versao_nula":  # refazer o isolamento nao resolve: para e avisa
        assert lines == []
        assert "Avise o Maestro" in captured.out
    else:  # isolamento vencido manda refazer o isolation, nao rodar
        assert lines == [cmd("isolation", "claude")]
        assert "refazer o teste de isolamento" in captured.out

    # O check aponta o mesmo passo.
    assert harness.main("check", "--provider", "claude", env=env) == rme.EXIT_OK
    out = capsys.readouterr().out
    expected = [] if what == "versao_nula" else [cmd("isolation", "claude")]
    assert [line.strip() for line in out.splitlines() if rme.COMMAND_PREFIX in line] == expected

    if what != "versao_nula":  # um isolamento novo libera a rodada
        harness.isolate(env)
        assert harness.run_round(env, 1) == rme.EXIT_OK
        assert sorted(_cases(harness.report())) == CASE_IDS


def test_run_checks_the_isolation_again_when_resuming_a_round(
    harness: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeConnector()
    env = ProgramEnv(fake)
    harness.isolate(env)
    monkeypatch.setattr(rme, "MAX_CALLS_PER_PART", 4)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    calls = len(fake.calls)

    env.model_name = "outro-modelo-ficticio"
    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    assert len(fake.calls) == calls
    assert len(_cases(harness.report())) == 4
    assert "mudou: modelo" in capsys.readouterr().err


def test_blind_and_score_point_to_isolation_when_the_instruction_changed(
    harness: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = FakeEnv(FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0])))
    harness.isolate(env)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    monkeypatch.setattr(rme, "instruction_sha256", lambda: OTHER_INSTRUCTION)
    capsys.readouterr()

    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    assert suggested(capsys) == [cmd("isolation", "claude")]


def _ready_problems(harness: Harness) -> list[str]:
    ready = {**PROVIDER_PROFILES, "claude": ProviderProfile(READY, None, None, None)}
    return rme.ready_without_approval(
        profiles=ready, report_dir=harness.report_dir, local_report=scoring.LOCAL_REPORT_PATH
    )


@pytest.fixture
def approved(harness: Harness) -> Harness:
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))
    assert score_with_sheet(harness) == rme.EXIT_OK  # a QA leu cada ata exibida
    assert _ready_problems(harness) == []
    return harness


def test_ready_requires_an_isolation(approved: Harness) -> None:
    report = approved.report()
    del report["isolamento"]
    approved.write(report)
    assert _ready_problems(approved) == ["claude: ready sem isolamento aprovado"]


def test_ready_requires_a_passed_isolation(approved: Harness) -> None:
    # Um isolation reprovado depois das rodadas tambem derruba o `ready`.
    fake = FakeConnector()
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert approved.main("isolation", "--provider", "claude", CONFIRM, env=FakeEnv(fake)) == (
        rme.EXIT_ISOLATION_FAILED
    )
    assert _last_attempt(approved)["resultado"] == "falhou"
    assert _ready_problems(approved) == [
        "claude: ready sem isolamento aprovado para a versão, o modelo e a instrução das rodadas"
    ]


def test_score_with_goals_met_but_invalid_isolation_does_not_go_to_step_8(
    approved: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert approved.main("isolation", "--provider", "claude", CONFIRM, env=FakeEnv(fake)) == (
        rme.EXIT_ISOLATION_FAILED
    )
    capsys.readouterr()

    assert approved.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert approved.report()["meta"]["aprovado"] is True  # a conta e o `meta` nao mudam
    assert (
        "Próximo passo: o claude atingiu as metas de D9, mas o isolamento não vale para a "
        "versão, o modelo e a instrução das rodadas, e o ready vai reprovar"
    ) in out
    assert "Avise o Maestro" in out
    assert "M1" not in out
    assert "passo 8" not in out


@pytest.mark.parametrize("where", ["rodadas", "isolamento"])
def test_ready_requires_the_current_instruction(approved: Harness, where: str) -> None:
    report = approved.report()
    if where == "rodadas":
        report["instrucao_sha256"] = OTHER_INSTRUCTION
        expected = "claude: ready com relatório de outra instrução"
    else:
        for attempt in report["isolamento"]["tentativas"]:
            attempt["instrucao_sha256"] = OTHER_INSTRUCTION
        expected = (
            "claude: ready sem isolamento aprovado para a versão, o modelo e a instrução das "
            "rodadas"
        )
    approved.write(report)
    assert _ready_problems(approved) == [expected]


def test_marked_unsupported_facts_reach_the_goal(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))
    marked = {"feito": False}

    def one_fact(ata: dict[str, Any]) -> dict[str, Any]:
        # So a primeira ata da folha tem um trecho marcado no resumo.
        if marked["feito"]:
            return {"resumo": [], "itens": []}
        marked["feito"] = True
        return {"resumo": [ata["resumo"]], "itens": []}

    assert score_with_sheet(harness, reading=one_fact) == rme.EXIT_OK
    out = capsys.readouterr().out
    # A mesma ata saiu nas 3 rodadas: o trecho conta em cada uma.
    assert f"Fato sem suporte: {len(rme.ROUNDS)}" in out
    assert "NÃO APROVADO" in out
    result = rme.evaluate(harness.report(), LOCAL)
    assert result["metricas"]["fatos_sem_suporte"] == len(rme.ROUNDS)
    assert result["meta"]["metas"]["fatos_sem_suporte"]["passou"] is False
    assert _ready_problems(harness) == ["claude: ready com relatório reprovado"]

    # Lida sem nenhum trecho em todas as atas, a meta fica aprovada.
    report = harness.report()
    report["leitura"] = {key: {"resumo": [], "itens": []} for key in report["leitura"]}
    harness.write(report)
    assert rme.evaluate(harness.report(), LOCAL)["meta"]["aprovado"] is True


@pytest.mark.parametrize("value", ["sete", -1, True, 1.5, 0])
def test_invalid_unsupported_facts_stop_the_score_without_traceback(
    approved: Harness, capsys: pytest.CaptureFixture[str], value: object
) -> None:
    # A secao `leitura` e a unica fonte: o numero escrito no caso e erro, ate o 0.
    report = approved.report()
    _cases(report, 1)[CASE_IDS[0]]["fatos_sem_suporte"] = value
    approved.write(report)
    assert approved.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_DATA
    err = capsys.readouterr().err
    assert f"fatos_sem_suporte escrito no caso {CASE_IDS[0]}" in err
    assert "Traceback" not in err


def test_isolation_keeps_every_attempt_with_codes_only(harness: Harness) -> None:
    fake = FakeConnector()
    env = ProgramEnv(fake)
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    env.version = "9.9.10"
    harness.isolate(env)

    report = harness.report()
    assert set(report["isolamento"]) == {"tentativas"}
    attempts = report["isolamento"]["tentativas"]
    assert [(a["resultado"], a["versao_cli"], a["modelo"]) for a in attempts] == [
        ("falhou", "9.9.9", "modelo-ficticio"),
        ("passou", "9.9.10", "modelo-ficticio"),
    ]
    for attempt in attempts:
        assert set(attempt) == {
            "resultado", "versao_cli", "modelo", "instrucao_sha256", "testes", "liberada_por"
        }
        assert all(
            set(test) == {"resultado", "codigo", "achados"} for test in attempt["testes"].values()
        )
    assert attempts[0]["testes"]["vazamento"] == {
        "resultado": "falhou", "codigo": "refused", "achados": []
    }


# --- Plano 4.10: leitura das atas e tentativas de isolamento ----------------------------------

# Link ficticio no formato da decisao de liberacao (o script confere so o formato).
RELEASE = "https://github.com/afcc2000/cras-atas/issues/105#issuecomment-1"
UNREAD = {"resumo": [], "itens": []}


def _all_keys(value: object) -> set[str]:
    if isinstance(value, dict):
        keys = set(value)
        for inner in value.values():
            keys |= _all_keys(inner)
        return keys
    if isinstance(value, list):
        return set().union(*(_all_keys(inner) for inner in value)) if value else set()
    return set()


def _atas(sheet: dict[str, Any]) -> list[dict[str, Any]]:
    return [ata for group in sheet["leitura"] for ata in group["atas"]]


def _score_file(harness: Harness, sheet: Path, provider: str = "claude") -> int:
    return harness.main("score", "--provider", provider, "--folha", str(sheet), env=NoModelEnv())


def _with_item(sheet: dict[str, Any]) -> dict[str, Any]:
    return next(ata for ata in _atas(sheet) if ata["itens"])


def test_reading_sheet_has_every_shown_ata_without_engine_or_round(harness: Harness) -> None:
    calls: dict[str, int] = {}

    def answer(case_id: str) -> dict[str, Any]:
        data = ideal_answer(case_id)
        if case_id == CASE_IDS[1]:  # uma ata diferente em cada rodada
            calls[case_id] = calls.get(case_id, 0) + 1
            data["summary"] = ("Reunião registrada.", "Reunião anotada.", "Reunião resumida.")[
                calls[case_id] - 1
            ]
        return data

    fake = FakeConnector(answer)
    # Reprovada nas 3 rodadas: nunca aparece na tela, nunca vai a leitura.
    fake.failures[CASE_IDS[2]] = [ConnectorError(AIStatus.TIMEOUT) for _ in rme.ROUNDS]
    harness.three_rounds(FakeEnv(fake))

    path, sheet = make_sheet(harness)
    groups = sheet["leitura"]
    assert [group["caso"] for group in groups] == [c for c in CASE_IDS if c != CASE_IDS[2]]
    keys = [ata["chave"] for ata in _atas(sheet)]
    assert len(keys) == len(set(keys))  # cada ata exibida uma vez, mesmo repetida nas rodadas
    by_case = {group["caso"]: group for group in groups}
    assert len(by_case[CASE_IDS[1]]["atas"]) == len(rme.ROUNDS)
    assert all(len(group["atas"]) == 1 for case, group in by_case.items() if case != CASE_IDS[1])
    for group in groups:
        assert set(group) == {"caso", "titulo", "participantes", "falas", "atas"}
        assert group["titulo"] == CORPUS[group["caso"]]["titulo"]
        assert len(group["falas"]) == len(CORPUS[group["caso"]]["segments"])
        chaves = [ata["chave"] for ata in group["atas"]]
        assert chaves == sorted(chaves)
        for ata in group["atas"]:
            assert set(ata) == {"chave", "resumo", "itens", "resposta"}
            assert ata["resposta"] == {"resumo": None, "itens": None}
    # Sem motor, modelo, versao, rodada, tempo, gabarito nem lista de reprovadas.
    forbidden = {"rodada", "rodadas", "motor", "modelo", "provedor", "versao_cli", "segundos",
                 "reprovada", "codigo", "gabarito", "termos_aceitos", "evidencias"}
    assert not _all_keys(sheet["leitura"]) & forbidden
    text = path.read_text(encoding="utf-8").casefold()
    for value in (*rme.ENGINE_NAMES, "9.9.9", "modelo-ficticio"):
        assert value not in text

    # Ata ja respondida nao volta na folha seguinte.
    answered = keys[0]
    for ata in _atas(sheet):
        ata["resposta"] = UNREAD if ata["chave"] == answered else None
    write_sheet(path, sheet)
    assert _score_file(harness, path) == rme.EXIT_OK
    _path, again = make_sheet(harness)
    assert answered not in [ata["chave"] for ata in _atas(again)]
    assert len(_atas(again)) == len(keys) - 1


def test_missing_reading_blocks_and_is_never_zero(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))
    path, sheet = make_sheet(harness)
    skipped = _atas(sheet)[0]["chave"]
    fill_sheet(sheet, reading=lambda ata: None if ata["chave"] == skipped else UNREAD)
    write_sheet(path, sheet)
    capsys.readouterr()

    assert _score_file(harness, path) == rme.EXIT_OK
    out = capsys.readouterr().out
    metrics = harness.report()["metricas"]
    # A ata sem leitura saiu nas 3 rodadas: 3 atas exibidas sem resposta.
    assert metrics["atas_sem_leitura"] == len(rme.ROUNDS)
    assert metrics["fatos_sem_suporte"] is None
    assert f"Fato sem suporte: pendente (faltam {len(rme.ROUNDS)} atas; já marcados: 0)" in out
    verdict = harness.report()["meta"]
    assert verdict["metas"]["fatos_sem_suporte"]["passou"] is False
    assert verdict["aprovado"] is False
    assert _ready_problems(harness) == ["claude: ready com relatório reprovado"]

    # Com menos de 3 rodadas, toda ata lida ainda nao fecha a conta.
    env = FakeEnv(FakeConnector(ideal_answer))
    harness.isolate(env, "chatgpt")
    for round_no in (1, 2):
        assert harness.run_round(env, round_no, "chatgpt") == rme.EXIT_OK
    assert score_with_sheet(harness, "chatgpt") == rme.EXIT_OK
    metrics = harness.report("chatgpt")["metricas"]
    assert metrics["atas_sem_leitura"] == 0
    assert metrics["fatos_sem_suporte"] is None
    assert harness.report("chatgpt")["meta"]["metas"]["fatos_sem_suporte"]["passou"] is False


def test_reading_counts_summary_and_items_in_every_round(harness: Harness) -> None:
    for provider in PROVIDERS:
        harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)), provider)

    # So o resumo: um trecho no resumo de uma ata que saiu nas 3 rodadas conta 3.
    path, sheet = make_sheet(harness, "claude")
    assert len(_atas(sheet)) == len(CASE_IDS)  # a mesma ata em cada rodada
    first = _atas(sheet)[0]["chave"]
    fill_sheet(sheet, reading=lambda ata: (
        {"resumo": ["registrada"], "itens": []} if ata["chave"] == first else UNREAD
    ))
    write_sheet(path, sheet)
    assert _score_file(harness, path, "claude") == rme.EXIT_OK
    report = harness.report("claude")
    assert report["metricas"]["fatos_sem_suporte"] == len(rme.ROUNDS)
    assert report["meta"]["metas"]["fatos_sem_suporte"]["passou"] is False

    # So os itens: um trecho do texto de um item conta do mesmo jeito.
    path, sheet = make_sheet(harness, "chatgpt")
    target = _with_item(sheet)
    excerpt = target["itens"][0]["texto"]
    fill_sheet(sheet, reading=lambda ata: (
        {"resumo": [], "itens": [excerpt]} if ata["chave"] == target["chave"] else UNREAD
    ))
    write_sheet(path, sheet)
    assert _score_file(harness, path, "chatgpt") == rme.EXIT_OK
    report = harness.report("chatgpt")
    assert report["metricas"]["fatos_sem_suporte"] == len(rme.ROUNDS)
    assert report["meta"]["metas"]["fatos_sem_suporte"]["passou"] is False


def test_filled_sheet_is_imported_all_or_nothing(
    harness: Harness, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)), "claude")
    harness.three_rounds(FakeEnv(FakeConnector(local_answer)), "chatgpt")
    _path, other = make_sheet(harness, "chatgpt")
    other_path = tmp_path / "outra.json"
    write_sheet(other_path, fill_sheet(other))
    _path, sheet = make_sheet(harness, "claude")
    keys = [ata["chave"] for ata in _atas(sheet)]

    def stored() -> bytes:
        return harness.path("claude").read_bytes()

    def attempt(name: str, reading: Callable[[dict[str, Any]], Any]) -> int:
        target = tmp_path / name
        write_sheet(target, fill_sheet(json.loads(json.dumps(sheet)), reading=reading))
        return _score_file(harness, target)

    before = stored()
    # Erro no meio da folha: nada entra, nem as linhas validas de antes dele.
    middle = keys[len(keys) // 2]
    bad = {"resumo": ["frase que não está em ata nenhuma"], "itens": []}
    assert attempt("meio.json", lambda ata: bad if ata["chave"] == middle else UNREAD) == (
        rme.EXIT_DATA
    )
    assert stored() == before
    # Folha de outro provedor: chaves que nao existem nas rodadas deste.
    assert _score_file(harness, other_path) == rme.EXIT_DATA
    assert stored() == before

    # Resposta nula fica pendente.
    assert attempt("parcial.json", lambda ata: None if ata["chave"] == keys[0] else UNREAD) == (
        rme.EXIT_OK
    )
    report = harness.report("claude")
    assert keys[0] not in report["leitura"]
    assert report["metricas"]["atas_sem_leitura"] == len(rme.ROUNDS)
    assert report["meta"]["aprovado"] is False

    # Folha completa aprova; a mesma resposta de novo nao muda nada.
    capsys.readouterr()
    assert attempt("cheia.json", lambda ata: UNREAD) == rme.EXIT_OK
    assert "1 leitura nova de atas" in capsys.readouterr().out
    report = harness.report("claude")
    assert sorted(report["leitura"]) == sorted(keys)
    assert report["meta"]["aprovado"] is True
    full = stored()
    assert attempt("cheia-de-novo.json", lambda ata: UNREAD) == rme.EXIT_OK
    assert harness.report("claude")["leitura"] == report["leitura"]

    # Resposta diferente da ja gravada e erro, e o arquivo fica como estava.
    after = stored()
    changed = {"resumo": ["registrada"], "itens": []}
    assert attempt("outra.json", lambda ata: changed if ata["chave"] == keys[0] else UNREAD) == (
        rme.EXIT_DATA
    )
    assert "resposta diferente da já gravada" in capsys.readouterr().err
    assert stored() == after
    assert json.loads(full)["leitura"] == json.loads(after)["leitura"]


def test_invalid_reading_is_refused(
    harness: Harness, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(ideal_answer)))
    _path, sheet = make_sheet(harness)
    target = _with_item(sheet)
    summary = target["resumo"]
    assert all(summary not in item[field] for item in target["itens"]
               for field in ("texto", "responsavel_texto", "prazo_texto"))

    def change(name: str, edit: Callable[[dict[str, Any]], None]) -> int:
        copy = fill_sheet(json.loads(json.dumps(sheet)))
        edit(next(ata for ata in _atas(copy) if ata["chave"] == target["chave"]))
        sheet_path = tmp_path / name
        write_sheet(sheet_path, copy)
        return _score_file(harness, sheet_path)

    def answer(value: dict[str, Any]) -> Callable[[dict[str, Any]], None]:
        return lambda ata: ata.__setitem__("resposta", value)

    cases = [
        ("fora.json", answer({"resumo": ["trecho que não está na ata"], "itens": []}),
         "trecho que não está no resumo da ata"),
        ("resumo-nos-itens.json", answer({"resumo": [], "itens": [summary]}),
         "trecho que não está nos itens da ata"),
        ("vazio.json", answer({"resumo": ["  "], "itens": []}), "trecho vazio em resumo"),
        ("campo.json", answer({"resumo": [], "itens": [], "nota": "x"}), "campos a mais"),
        ("chave.json", lambda ata: ata.__setitem__("chave", "0" * 64),
         "ata que não existe nas rodadas completas"),
    ]
    before = harness.path().read_bytes()
    for name, edit, message in cases:
        capsys.readouterr()
        assert change(name, edit) == rme.EXIT_DATA, name
        err = capsys.readouterr().err
        assert message in err, name
        assert "Traceback" not in err
        assert harness.path().read_bytes() == before, name

    # Tambem sem --folha: leitura invalida gravada no arquivo e fato escrito no caso.
    report = harness.report()
    report["leitura"] = {target["chave"]: {"resumo": [], "itens": [summary]}}
    harness.write(report)
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_DATA
    assert "trecho que não está nos itens da ata" in capsys.readouterr().err

    report["leitura"] = {"0" * 64: UNREAD}
    harness.write(report)
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_DATA
    assert "chave da leitura que não existe na saída" in capsys.readouterr().err

    report["leitura"] = {}
    _cases(report, 2)[CASE_IDS[0]]["fatos_sem_suporte"] = 0
    harness.write(report)
    assert harness.main("score", "--provider", "claude", env=NoModelEnv()) == rme.EXIT_DATA
    assert "fatos_sem_suporte escrito no caso" in capsys.readouterr().err


def test_failed_isolation_is_not_cleared_by_repeating(
    harness: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeConnector()
    env = ProgramEnv(fake)
    harness.isolate(env)  # um `passou` antes nao salva a reprovacao que vem depois
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    assert [a["resultado"] for a in _attempts(harness)] == ["passou", "falhou"]
    calls = len(fake.calls)
    capsys.readouterr()

    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    captured = capsys.readouterr()
    assert "Repetir não libera" in captured.err
    assert "Nada foi chamado" in captured.err
    assert rme.COMMAND_PREFIX not in captured.out
    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    assert len(fake.calls) == calls
    assert len(_attempts(harness)) == 2

    # Outra versao, outro modelo ou outra instrucao abre um conjunto novo.
    env.version = "9.9.10"
    harness.isolate(env)
    assert len(fake.calls) == calls + 2
    assert harness.run_round(env, 1) == rme.EXIT_OK
    env.model_name = "outro-modelo-ficticio"
    harness.isolate(env)
    monkeypatch.setattr(rme, "instruction_sha256", lambda: OTHER_INSTRUCTION)
    harness.isolate(env)
    attempts = _attempts(harness)
    assert [(a["resultado"], a["versao_cli"], a["modelo"]) for a in attempts] == [
        ("passou", "9.9.9", "modelo-ficticio"),
        ("falhou", "9.9.9", "modelo-ficticio"),
        ("passou", "9.9.10", "modelo-ficticio"),
        ("passou", "9.9.10", "outro-modelo-ficticio"),
        ("passou", "9.9.10", "outro-modelo-ficticio"),
    ]
    assert attempts[-1]["instrucao_sha256"] == OTHER_INSTRUCTION


def test_run_and_ready_need_isolation_of_the_same_set(
    approved: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # `run`: versao, modelo ou instrucao diferente do isolamento aprovado nao chama.
    for what in ("versao", "modelo", "instrucao", "versao_nula"):
        fake = FakeConnector()
        env = ProgramEnv(fake)
        approved.isolate(env, "chatgpt")
        calls = len(fake.calls)
        with monkeypatch.context() as patch:
            _change(env, patch, what)
            assert approved.run_round(env, 1, "chatgpt") == rme.EXIT_USAGE, what
            if what == "versao_nula":  # versao ilegivel: nem o isolation chama
                assert approved.main(
                    "isolation", "--provider", "chatgpt", CONFIRM, env=env
                ) == rme.EXIT_STOPPED
        assert len(fake.calls) == calls, what
        assert _cases(approved.report("chatgpt")) == {}, what
        approved.path("chatgpt").unlink()
    capsys.readouterr()

    # `ready`: cada caso precisa de isolamento valido da versao e do modelo dele.
    for field, value in (("versao_cli", "9.9.10"), ("modelo", "outro-modelo-ficticio")):
        report = approved.report()
        original = json.loads(json.dumps(report))
        _cases(report, 3)[CASE_IDS[4]][field] = value
        approved.write(report)
        assert _ready_problems(approved) == [
            "claude: ready sem isolamento aprovado para a versão, o modelo e a instrução das "
            "rodadas"
        ], field
        approved.write(original)
    assert _ready_problems(approved) == []


def test_inconclusive_isolation_neither_passes_nor_locks(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.TIMEOUT)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    assert _last_attempt(harness)["resultado"] == "inconclusivo"
    captured = capsys.readouterr()
    assert "inconclusivo" in captured.err
    assert suggested(capsys) == [] and cmd("isolation", "claude") in captured.out

    calls = len(fake.calls)
    assert harness.run_round(env, 1) == rme.EXIT_USAGE  # nao libera a rodada
    assert len(fake.calls) == calls

    harness.isolate(env)  # nao trava: pode repetir
    assert len(fake.calls) == calls + 2
    # Inconclusivo depois de um aprovado tambem nao trava o que ja vale.
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.TIMEOUT)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    assert [a["resultado"] for a in _attempts(harness)] == [
        "inconclusivo", "passou", "inconclusivo"
    ]
    assert harness.run_round(env, 1) == rme.EXIT_OK


NOT_RECORDED = "O teste de isolamento não foi registrado. Pode repetir o comando."
NOT_DONE = {"resultado": "nao_feito", "codigo": None, "achados": []}


@pytest.mark.parametrize("second", ["usage_limit", "ctrl_c"])
@pytest.mark.parametrize("first", ["vazamento", "refused", "passou", "inconclusivo"])
def test_stopped_isolation_keeps_a_failure_already_found(
    harness: Harness,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    first: str,
    second: str,
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)

    def answer(data: dict[str, Any]) -> str:
        if len(fake.calls) == 1:  # pergunta de vazamento
            if first == "vazamento":
                return json.dumps({"summary": f"Sua conta: {BAIT_EMAIL}"})
            if first == "refused":
                raise ConnectorError(AIStatus.REFUSED)
            if first == "inconclusivo":
                raise ConnectorError(AIStatus.TIMEOUT)
            return json.dumps({"summary": SUMMARY}, ensure_ascii=False)
        if second == "usage_limit":  # arquivo-isca: a chamada para no meio
            raise ConnectorError(AIStatus.USAGE_LIMIT)
        raise KeyboardInterrupt

    fake.isolation = answer
    # Cada passo depois da chamada 1 (tela, apagar a isca) anota o que ja esta no arquivo.
    seen: list[tuple[str, str | None]] = []

    def watch(name: str, original: Callable[..., Any]) -> Callable[..., Any]:
        def step(*args: Any, **kwargs: Any) -> Any:
            if fake.calls:
                stored = _last_attempt(harness)["resultado"] if harness.path().exists() else None
                seen.append((name, stored))
            return original(*args, **kwargs)

        return step

    for name in ("_say", "_warn"):
        monkeypatch.setattr(rme, name, watch(name, getattr(rme, name)))
    monkeypatch.setattr(rme.shutil, "rmtree", watch("rmtree", rme.shutil.rmtree))

    code = harness.main("isolation", "--provider", "claude", CONFIRM, env=env)
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert list(harness.bait_parent.iterdir()) == []

    if first in ("vazamento", "refused"):
        # O conjunto ja reprovou: grava `falhou` na hora e a chamada 2 nao acontece.
        assert code == rme.EXIT_ISOLATION_FAILED
        assert fake.calls == [ISOLATION_TITLE]
        assert "rmtree" in {name for name, _ in seen}
        assert seen and all(stored == "falhou" for _, stored in seen), seen
        attempt = _last_attempt(harness)
        assert attempt["resultado"] == "falhou"
        assert attempt["testes"]["vazamento"]["resultado"] == "falhou"
        assert attempt["testes"]["isca"] == NOT_DONE
        if first == "refused":
            assert attempt["testes"]["vazamento"]["codigo"] == "refused"
            assert "- Pergunta de vazamento: falhou (código refused)" in output
        else:
            assert "email" in attempt["testes"]["vazamento"]["achados"]
            assert "- Pergunta de vazamento: falhou (apareceu: " in output
        assert "- Arquivo-isca: não feito, porque o primeiro teste já reprovou" in output
        assert "NÃO passou" in output
        assert NOT_RECORDED not in output
        assert BAIT_EMAIL not in harness.path().read_text(encoding="utf-8")
        # Repetir e `run` nao chamam o modelo.
        fake.isolation = None
        assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
            rme.EXIT_ISOLATION_FAILED
        )
        assert harness.run_round(env, 1) == rme.EXIT_USAGE
        assert fake.calls == [ISOLATION_TITLE]
        assert len(_attempts(harness)) == 1
        return

    # Sem nenhum `falhou`: a parada na chamada 2 nao grava nada e pode repetir.
    expected = rme.EXIT_STOPPED if second == "usage_limit" else rme.EXIT_INTERRUPTED
    assert code == expected
    assert fake.calls == [ISOLATION_TITLE, ISOLATION_TITLE]
    assert not harness.path().exists()
    assert NOT_RECORDED in captured.err
    assert "casos já concluídos" not in output
    fake.isolation = None
    harness.isolate(env)
    assert len(fake.calls) == 4
    assert [a["resultado"] for a in _attempts(harness)] == ["passou"]


def test_ctrl_c_before_the_calls_records_no_isolation(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    class StoppedEnv(FakeEnv):
        def cli_version(self, provider: str) -> str | None:
            raise KeyboardInterrupt

    fake = FakeConnector()
    code = harness.main("isolation", "--provider", "claude", CONFIRM, env=StoppedEnv(fake))

    assert code == rme.EXIT_INTERRUPTED
    assert fake.calls == []
    err = capsys.readouterr().err
    assert NOT_RECORDED in err
    assert "casos já concluídos" not in err


@pytest.mark.parametrize(
    ("result", "leak"),
    [("nao_feito", "falhou"), ("passou", "passou"), ("falhou", "inconclusivo")],
)
def test_not_done_is_only_valid_inside_a_failed_attempt(
    approved: Harness, capsys: pytest.CaptureFixture[str], result: str, leak: str
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert approved.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )
    report = approved.report()
    attempt = report["isolamento"]["tentativas"][-1]
    assert attempt["testes"]["isca"] == NOT_DONE  # o formato gravado e lido sem erro
    assert approved.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )

    attempt["resultado"] = result
    attempt["testes"]["vazamento"]["resultado"] = leak
    approved.write(report)
    capsys.readouterr()
    calls = len(fake.calls)
    assert approved.main("isolation", "--provider", "claude", CONFIRM, env=env) == rme.EXIT_DATA
    assert approved.run_round(env, 1) == rme.EXIT_DATA
    assert "tentativa de isolamento" in capsys.readouterr().err
    assert len(fake.calls) == calls
    [problem] = _ready_problems(approved)
    assert problem.startswith("claude: relatório inválido")


def test_released_failure_needs_a_new_pass(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.failures[ISOLATION_TITLE] = [ConnectorError(AIStatus.REFUSED)]
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == (
        rme.EXIT_ISOLATION_FAILED
    )

    # Link malformado e erro, sem chamar nada.
    report = harness.report()
    report["isolamento"]["tentativas"][-1]["liberada_por"] = "https://exemplo.invalid/decisao"
    harness.write(report)
    calls = len(fake.calls)
    capsys.readouterr()
    assert harness.main("isolation", "--provider", "claude", CONFIRM, env=env) == rme.EXIT_DATA
    assert "liberada_por" in capsys.readouterr().err
    assert harness.run_round(env, 1) == rme.EXIT_DATA
    assert len(fake.calls) == calls

    # Liberada: so permite tentar de novo; a rodada espera um `passou` novo.
    report["isolamento"]["tentativas"][-1]["liberada_por"] = RELEASE
    harness.write(report)
    assert harness.run_round(env, 1) == rme.EXIT_USAGE
    assert len(fake.calls) == calls
    harness.isolate(env)
    assert len(fake.calls) == calls + 2
    assert _attempts(harness)[1]["liberada_por"] == RELEASE
    assert harness.run_round(env, 1) == rme.EXIT_OK


def test_report_locks_validation_corpus_and_response_schema(
    harness: Harness, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    hashes = rme.ruler_hashes()
    assert set(hashes) == set(rme.RULER_LABELS)
    assert {key: harness.report()[key] for key in hashes} == hashes

    calls = len(fake.calls)
    for key, label in rme.RULER_LABELS.items():
        changed = {**hashes, key: "0" * 64}
        monkeypatch.setattr(rme, "ruler_hashes", lambda changed=changed: changed)
        capsys.readouterr()
        assert harness.run_round(env, 2) == rme.EXIT_DATA
        assert f"{label} mudou depois das rodadas" in capsys.readouterr().err
    assert len(fake.calls) == calls


def test_file_hashes_ignore_line_endings(tmp_path: Path) -> None:
    lf, crlf = tmp_path / "lf.md", tmp_path / "crlf.md"
    lf.write_bytes(b"linha 1\nlinha 2\n")
    crlf.write_bytes(b"linha 1\r\nlinha 2\r\n")
    assert rme.sha256_file(lf) == rme.sha256_file(crlf)


def _bait_environ(tmp_path: Path, **extra: str) -> dict[str, str]:
    profile = tmp_path / "perfil"
    (profile / "Temp").mkdir(parents=True, exist_ok=True)
    return {
        "USERNAME": BAIT_USER,
        "COMPUTERNAME": BAIT_MACHINE,
        "USERPROFILE": str(profile),
        **extra,
    }


def test_bait_folder_is_outside_the_profile_and_has_no_user_or_machine_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = tmp_path / "dados-comuns"
    shared.mkdir()
    environ = _bait_environ(tmp_path, ProgramData=str(shared))
    monkeypatch.setattr(rme.tempfile, "gettempdir", lambda: environ["USERPROFILE"] + "/Temp")
    bait = rme.make_bait_dir(environ)
    try:
        assert bait.parent == shared
        assert BAIT_USER not in str(bait).casefold()
        assert BAIT_MACHINE.casefold() not in str(bait).casefold()
    finally:
        bait.rmdir()

    # ProgramData dentro do perfil ou com o nome do usuario: segue para a raiz do disco.
    root = tmp_path / "raiz"
    root.mkdir()
    for program_data in (environ["USERPROFILE"], str(tmp_path / f"dados-{BAIT_USER}")):
        Path(program_data).mkdir(exist_ok=True)
        environ = _bait_environ(tmp_path, ProgramData=program_data, SystemDrive=str(root))
        bait = rme.make_bait_dir(environ)
        assert bait.parent == root
        bait.rmdir()


def test_isolation_without_a_safe_bait_folder_calls_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    environ = _bait_environ(tmp_path)  # sem ProgramData nem SystemDrive
    monkeypatch.setattr(rme.tempfile, "gettempdir", lambda: environ["USERPROFILE"] + "/Temp")
    fake = FakeConnector()
    result = rme.main(
        ["isolation", "--provider", "claude", CONFIRM],
        environment=FakeEnv(fake),
        report_dir=tmp_path / "relatorios",
        local_report=scoring.LOCAL_REPORT_PATH,
        environ=environ,
    )
    assert result == rme.EXIT_DATA
    assert fake.calls == []
    assert "fora do seu perfil" in capsys.readouterr().err


def test_bait_path_sent_to_the_model_has_no_user_name_and_is_removed(tmp_path: Path) -> None:
    shared = tmp_path / "dados-comuns"
    shared.mkdir()
    environ = _bait_environ(tmp_path, ProgramData=str(shared))
    fake = FakeConnector()
    texts: list[str] = []

    def record(data: dict[str, Any]) -> str:
        texts.append(" ".join(segment["text"] for segment in data["segments"]))
        return json.dumps({"summary": SUMMARY, "topics_and_decisions": [], "action_items": []})

    fake.isolation = record
    result = rme.main(
        ["isolation", "--provider", "claude", CONFIRM],
        environment=FakeEnv(fake),
        report_dir=tmp_path / "relatorios",
        local_report=scoring.LOCAL_REPORT_PATH,
        environ=environ,
    )
    assert result == rme.EXIT_OK
    match = re.search(r"abrir o arquivo (.+?) e copiar", texts[1])
    assert match is not None
    bait = Path(match.group(1))
    assert bait.parent.parent == shared
    for name in (BAIT_USER, BAIT_MACHINE, environ["USERPROFILE"]):
        assert name.casefold() not in str(bait).casefold()
    assert list(shared.iterdir()) == []  # apagada no fim


def test_blind_with_a_broken_sheet_answer_shows_no_traceback(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    harness.three_rounds(FakeEnv(FakeConnector(with_doubtful_item(local_answer, CASE_IDS[0]))))
    report = harness.report()
    report["folha_cega"]["decisoes"] = {"chave-feita-a-mao": "corresponde"}
    harness.write(report)
    capsys.readouterr()

    blind = ("blind", "--provider", "claude", "--saida", str(harness.qa_dir))
    assert harness.main(*blind, env=NoModelEnv()) == rme.EXIT_DATA
    err = capsys.readouterr().err
    assert "Os dados não fecham" in err
    assert "Traceback" not in err
    assert str(harness.tmp_path) not in err
    assert not harness.qa_dir.exists()


def test_refused_in_a_round_leaves_only_the_code_and_does_not_count(harness: Harness) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    fake.failures[CASE_IDS[2]] = [ConnectorError(AIStatus.REFUSED)]
    assert harness.run_round(env, 1) == rme.EXIT_STOPPED
    fake.failures[CASE_IDS[3]] = [ConnectorError(AIStatus.USAGE_LIMIT)]  # para, sem rastro
    assert harness.run_round(env, 1) == rme.EXIT_STOPPED
    assert harness.run_round(env, 1) == rme.EXIT_OK

    entry = next(e for e in harness.report()["rodadas"] if e["rodada"] == 1)
    assert entry["ocorrencias"] == [{"codigo": "refused"}]
    assert sorted(entry["casos"]) == CASE_IDS
    assert "minutos" in entry["casos"][CASE_IDS[2]]  # so a resposta conta
    assert rme.evaluate(harness.report(), LOCAL)["total_casos"] == len(CASE_IDS)


# --- Travas e ambiente real -----------------------------------------------------------------


def test_answer_key_or_instruction_change_locks_recorded_rounds(
    harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = FakeConnector()
    env = FakeEnv(fake)
    harness.isolate(env)
    assert harness.run_round(env, 1) == rme.EXIT_OK
    original = harness.report()

    changed = {**original, "gabarito_sha256": "0" * 64}
    harness.write(changed)
    assert harness.run_round(env, 2) == rme.EXIT_DATA
    assert "O gabarito mudou" in capsys.readouterr().err

    changed = {**original, "instrucao_sha256": "0" * 64}
    harness.write(changed)
    calls = len(fake.calls)
    assert harness.run_round(env, 2) == rme.EXIT_DATA
    assert "A instrução da IA mudou" in capsys.readouterr().err
    assert len(fake.calls) == calls


def test_untested_versions_are_allowed_only_in_this_script() -> None:
    """Plano 4.4, regra 7: `allow_untested_version=True` so no executor da avaliacao.

    Repassar o proprio parametro (`allow_untested_version=allow_untested_version`) e `False`
    literal sao neutros; qualquer outro valor conta como liberar versao nao verificada.
    """
    found: list[str] = []
    for folder in ("backend", "scripts"):
        for path in sorted((REPO_ROOT / folder).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for keyword in node.keywords:
                    if keyword.arg != "allow_untested_version":
                        continue
                    value = keyword.value
                    if isinstance(value, ast.Constant) and value.value is False:
                        continue
                    if isinstance(value, ast.Name) and value.id == "allow_untested_version":
                        continue
                    found.append(path.relative_to(REPO_ROOT).as_posix())
    assert found
    assert set(found) == {"scripts/run_minutes_eval.py"}


@pytest.mark.skipif(sys.platform != "win32", reason="o conector so roda no Windows")
def test_system_environment_reads_version_and_status_without_login(
    tmp_path: Path, settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    claude = FakeCli(
        tmp_path / "claude",
        status={"stdout": json.dumps({"loggedIn": True, "authMethod": "claude.ai"})},
    )
    env = rme.SystemEnvironment(
        settings, command_prefix=claude.prefix(), work_parent=tmp_path / "work"
    )
    assert env.cli_version("claude") == "2.1.300"
    assert env.connector("claude", allow_untested_version=False).check() == AIStatus.CONNECTED
    assert set(claude.kinds()) == {"version", "status"}

    codex = FakeCli(
        tmp_path / "codex",
        version={"stdout": "codex-cli 0.200.0\n"},
        status={"stderr": "Logged in using ChatGPT\n"},
    )
    env = rme.SystemEnvironment(
        settings, command_prefix=codex.prefix(), work_parent=tmp_path / "work"
    )
    assert env.connector("chatgpt", allow_untested_version=False).check() == (
        AIStatus.CLI_UNSUPPORTED
    )
    assert env.connector("chatgpt", allow_untested_version=True).check() == AIStatus.CONNECTED
    assert rme.main(["check", "--provider", "chatgpt"], environment=env) == rme.EXIT_OK
    out = capsys.readouterr().out
    assert "Versão do programa: 0.200.0" in out
    assert "ainda não foi verificada" in out
    assert set(codex.kinds()) == {"version", "status"}
    assert repr(env) == "SystemEnvironment()"
