"""Contratos do estudo de diarização (plano, seções 4.1 a 4.3 e 4.10).

Só biblioteca padrão. As fatias S2 a S7 trabalham em paralelo a partir destes nomes:
códigos de saída, pasta de trabalho, grades, gravações, `RunSpec`, `RunResult` e os
esquemas dos arquivos de resultado. Mudar algo aqui depois da E4 muda a chave das
execuções (`engine_code_sha256`) e obriga a refazer E4 a E6 (plano 5.3).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Any, Literal, TypedDict

# --- Códigos de saída (plano 4.2) -------------------------------------------------------


class ExitCode(IntEnum):
    OK = 0
    FAILURE = 1
    USAGE = 2
    INTEGRITY = 3
    WINDOW = 4
    STOPPED = 5


class DiarEvalError(Exception):
    """Erro esperado do estudo: a CLI mostra a mensagem e sai com `exit_code`."""

    exit_code: ExitCode = ExitCode.FAILURE


class UsageError(DiarEvalError):
    """Uso errado ou pré-condição que falta."""

    exit_code = ExitCode.USAGE


class IntegrityError(DiarEvalError):
    """Tamanho, hash ou conteúdo diferente do esperado."""

    exit_code = ExitCode.INTEGRITY


class WindowError(DiarEvalError):
    """Fora da janela liberada ou PC fora das condições (tomada, CPU ociosa)."""

    exit_code = ExitCode.WINDOW


class StopRequested(DiarEvalError):
    """Parada pedida (Ctrl+C ou arquivo `STOP`)."""

    exit_code = ExitCode.STOPPED


# --- Repositório e pastas -----------------------------------------------------------------

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parents[1]
RESULTS_DIR = REPO_ROOT / "Docs" / "avaliacoes" / "diarizacao"
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "diarization_eval"

CACHE_ENV = "DIAR_EVAL_CACHE"
CACHE_MARKER = ".diar-eval-cache"
CACHE_SUBDIRS = (
    "downloads",
    "models",
    "voices",
    "utterances",
    "wav",
    "runs",
    "rehearsal",
    "scoring-venv",
    "uv",
)
LOCK_FILENAME = "runner.lock"
STOP_FILENAME = "STOP"

# Depois da E0, todo processo do estudo leva estas variáveis (plano 4.1).
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "ORT_DISABLE_TELEMETRY": "1"}


def app_models_root() -> Path:
    """Mesmo cálculo de `cras_atas.config.shared_models_root()`, sem importar o app.

    Um teste do estudo confere que os dois continuam iguais.
    """
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return base / "cras-atas" / "models"
    return Path.home() / ".cache" / "cras-atas" / "models"


def _key(path: Path) -> str:
    return os.path.normcase(str(path))


def _same(a: Path, b: Path) -> bool:
    return _key(a) == _key(b)


def _inside(child: Path, parent: Path) -> bool:
    """`child` está dentro de `parent` (ou é o próprio)."""
    return _same(child, parent) or any(_same(p, parent) for p in child.parents)


def refusal_reason(path: Path) -> str | None:
    """Por que a pasta não pode ser a pasta do estudo; `None` quando pode (plano 4.1).

    Compara caminhos já resolvidos: um link para dentro do repositório conta como o
    repositório.
    """
    resolved = Path(os.path.abspath(path)).resolve()
    if resolved.parent == resolved:
        return "é a raiz de um disco"
    app_models = app_models_root().resolve()
    if _inside(resolved, app_models) or _inside(app_models, resolved):
        return "é o cache de modelos do app, fica dentro dele ou acima dele"
    repo = REPO_ROOT.resolve()
    if _inside(resolved, repo) or _inside(repo, resolved):
        return "é o repositório, fica dentro dele ou acima dele"
    home = Path.home().resolve()
    if _inside(home, resolved):
        return "é a pasta do usuário ou fica acima dela"
    return None


@dataclass(frozen=True)
class StudyCache:
    """Pasta de trabalho do estudo, já conferida."""

    root: Path

    def sub(self, name: str) -> Path:
        if name not in CACHE_SUBDIRS:
            raise ValueError(f"subpasta desconhecida: {name}")
        return self.root / name

    @property
    def marker(self) -> Path:
        return self.root / CACHE_MARKER


def _usage_without_cache() -> str:
    return (
        f"Defina {CACHE_ENV} com uma pasta só do estudo, fora do repositório, "
        "da pasta do usuário e do cache de modelos do app. "
        f'Exemplo no PowerShell: $env:{CACHE_ENV} = "<pasta do estudo>"'
    )


def open_cache(raw: str | None = None, *, create: bool = True) -> StudyCache:
    """Confere a pasta de `DIAR_EVAL_CACHE` (ou `raw`) e, se `create`, cria o que falta.

    A recusa vem antes de qualquer escrita. Uma pasta que já existe só é aceita vazia ou
    com o marcador do estudo. Com `create=False`, a pasta precisa existir com o marcador.
    """
    value = os.environ.get(CACHE_ENV) if raw is None else raw
    if not value or not value.strip():
        raise UsageError(f"{CACHE_ENV} não está definida. {_usage_without_cache()}")
    path = Path(value.strip()).expanduser()
    if not path.is_absolute():
        raise UsageError(f"{CACHE_ENV} precisa ser um caminho absoluto. {_usage_without_cache()}")
    reason = refusal_reason(path)
    if reason is not None:
        raise UsageError(f"Pasta do estudo recusada: {reason}. {_usage_without_cache()}")
    root = path.resolve()
    if root.exists() and not root.is_dir():
        raise UsageError(f"{CACHE_ENV} aponta para um arquivo, não para uma pasta.")
    cache = StudyCache(root)
    has_marker = cache.marker.is_file()
    if root.exists() and not has_marker and any(root.iterdir()):
        raise UsageError(
            f"A pasta do estudo já tem arquivos e não tem o marcador {CACHE_MARKER}: "
            "use uma pasta nova ou vazia."
        )
    if not create:
        if not has_marker:
            raise UsageError(f"A pasta do estudo não tem o marcador {CACHE_MARKER}.")
        return cache
    root.mkdir(parents=True, exist_ok=True)
    if not has_marker:
        cache.marker.write_text("pasta de trabalho do estudo avaliar-diarizacao\n", "utf-8")
    for name in CACHE_SUBDIRS:
        cache.sub(name).mkdir(exist_ok=True)
    return cache


# --- Candidatos, grades e gravações (spec D4 e D5) ---------------------------------------

CANDIDATES = ("A", "B", "C")
VARIANT_CANDIDATE = {"A055": "A", "Acal": "A", "Bcal": "B", "Ccal": "C", "cal": None}
VARIANTS = tuple(VARIANT_CANDIDATE)
RUN_STAGES = ("E4", "E5", "E6", "E7", "ensaio")
THREADS = 8

_PARAM_RE = re.compile(r"^\d\.\d\d$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def format_param(value: float) -> str:
    """Parâmetro como texto com 2 casas, o formato da chave (`0.55`)."""
    return f"{value:.2f}"


@dataclass(frozen=True)
class Grid:
    """Grade de 11 pontos em centésimos, para não acumular erro de `float`."""

    start: int
    stop: int
    step: int
    default_hundredths: int

    @property
    def default(self) -> str:
        return _hundredths(self.default_hundredths)

    def points(self) -> list[str]:
        return [_hundredths(n) for n in range(self.start, self.stop + 1, self.step)]

    def extended(self, side: Literal["low", "high"]) -> list[str]:
        """A grade com 3 pontos a mais de um lado, com o mesmo passo (D5, regra 4)."""
        if side == "low":
            extra = [self.start - self.step * n for n in (3, 2, 1)]
            return [_hundredths(n) for n in extra] + self.points()
        if side == "high":
            extra = [self.stop + self.step * n for n in (1, 2, 3)]
            return self.points() + [_hundredths(n) for n in extra]
        raise ValueError(f"lado desconhecido: {side}")


def _hundredths(value: int) -> str:
    if value < 0:
        raise ValueError("parâmetro negativo")
    return f"{value // 100}.{value % 100:02d}"


GRIDS = {
    "A": Grid(start=30, stop=80, step=5, default_hundredths=55),
    "B": Grid(start=30, stop=80, step=5, default_hundredths=55),
    "C": Grid(start=30, stop=70, step=4, default_hundredths=50),
}

CALIBRATION_RECORDINGS = ("cal-2", "cal-3", "cal-4", "cal-6")
MEASUREMENT_RECORDINGS = (
    "med-2a",
    "med-2b",
    "med-3a",
    "med-3b",
    "med-4a",
    "med-4b",
    "med-5",
    "med-6",
    "med-8",
)
# Se faltarem vozes distintas para 8, a última gravação de medição vira `med-6b` (D3).
MEASUREMENT_FALLBACK = {"med-8": "med-6b"}
RAM_RECORDING = "ram-60"
OPTIONAL_RECORDINGS = ("ram-120", "estresse-10")
REHEARSAL_RECORDING = "ensaio-2"
RECORDING_SPEAKERS = {
    "cal-2": 2,
    "cal-3": 3,
    "cal-4": 4,
    "cal-6": 6,
    "med-2a": 2,
    "med-2b": 2,
    "med-3a": 3,
    "med-3b": 3,
    "med-4a": 4,
    "med-4b": 4,
    "med-5": 5,
    "med-6": 6,
    "med-8": 8,
    "med-6b": 6,
    "ram-60": 8,
    "ram-120": 8,
    "estresse-10": 10,
    "ensaio-2": 2,
}
BANDS = ("2", "3", "4", "5-8")


def band_for(speakers: int) -> str | None:
    """Faixa da régua; 10 vozes (estresse) fica fora da média."""
    if speakers in (2, 3, 4):
        return str(speakers)
    if 5 <= speakers <= 8:
        return "5-8"
    return None


def voice_id(position: int) -> str:
    """Id anônimo da voz no RTTM e no manifesto: `V01`, `V02`…"""
    if not 1 <= position <= 99:
        raise ValueError("posição de voz fora de 1 a 99")
    return f"V{position:02d}"


# --- Execução (plano 4.3) -----------------------------------------------------------------


def canonical_json(value: Any) -> bytes:
    """JSON canônico: chaves ordenadas, sem espaços, UTF-8."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def text_sha256(text: str | bytes) -> str:
    """Hash de texto versionado, normalizando CRLF e CR para LF antes do SHA-256."""
    value = text.decode("utf-8") if isinstance(text, bytes) else text
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class RunSpec:
    stage: str
    candidate: str
    variant: str
    param: str
    recording: str
    repetition: int
    threads: int
    expected_speakers: int
    wav_sha256: str
    model_sha256: str
    engine_code_sha256: str

    def __post_init__(self) -> None:
        _require(self.stage in RUN_STAGES, f"etapa desconhecida: {self.stage}")
        _require(self.candidate in CANDIDATES, f"candidato desconhecido: {self.candidate}")
        _require(self.variant in VARIANT_CANDIDATE, f"variante desconhecida: {self.variant}")
        owner = VARIANT_CANDIDATE[self.variant]
        _require(owner in (None, self.candidate), f"{self.variant} não é de {self.candidate}")
        _require(
            isinstance(self.param, str) and bool(_PARAM_RE.match(self.param)),
            "param precisa ser texto com 2 casas, como 0.55",
        )
        if self.variant == "A055":
            _require(self.param == "0.55", "A055 roda com 0.55")
        _require(self.recording in RECORDING_SPEAKERS, f"gravação desconhecida: {self.recording}")
        _require(_is_int(self.repetition) and 1 <= self.repetition <= 3, "repetição fora de 1 a 3")
        _require(_is_int(self.threads) and self.threads >= 1, "threads precisa ser 1 ou mais")
        _require(
            self.expected_speakers == RECORDING_SPEAKERS[self.recording],
            f"{self.recording} tem {RECORDING_SPEAKERS[self.recording]} vozes",
        )
        for name in ("wav_sha256", "model_sha256", "engine_code_sha256"):
            value = getattr(self, name)
            _require(isinstance(value, str) and bool(_SHA256_RE.match(value)), f"{name} inválido")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def key(self) -> str:
        """SHA-256 do JSON canônico do `RunSpec`."""
        return hashlib.sha256(canonical_json(self.to_dict())).hexdigest()


@dataclass(frozen=True)
class Memory:
    """Memória em bytes (D6): linhas de base e picos do processo."""

    base_audio: int | None = None
    after_model: int | None = None
    peak_working_set: int | None = None
    peak_pagefile: int | None = None


RUN_STATUSES = ("ok", "falhou")


@dataclass
class RunResult:
    spec: RunSpec
    key: str
    status: str
    reason: str
    turns: list[list[Any]]
    t_load_s: float | None
    t_proc_s: float | None
    memory: Memory
    cpu_idle_before: float | None
    ac_power: bool | None
    power_plan: str | None
    first_of_session: bool
    versions: dict[str, str]
    started_at_utc: str
    window: str | None
    dry_run: bool
    attempt: int = 1
    failure_kind: str | None = None
    provider: str = "cpu"
    network_attempts: int = 0
    windows_build: int = 0
    # E5 (plano 4.10): um rótulo por palavra de `palavras/<gravação>.json`, na ordem.
    word_labels: list[int | None] | None = None

    def __post_init__(self) -> None:
        _require(self.key == self.spec.key(), "a chave não é a do RunSpec")
        _require(self.status in RUN_STATUSES, f"status desconhecido: {self.status}")
        _require(_is_int(self.attempt) and self.attempt >= 1, "attempt precisa ser 1 ou mais")
        _require(
            self.failure_kind in (None, "windows_block", "out_of_memory", "crash", "error"),
            "failure_kind desconhecido",
        )
        if self.status == "ok":
            _require(self.failure_kind is None, "execução ok não pode ter failure_kind")
        else:
            _require(self.failure_kind is not None, "execução que falhou precisa de failure_kind")
        _require(_is_int(self.network_attempts) and self.network_attempts >= 0,
                 "network_attempts precisa ser 0 ou mais")
        _require(_is_int(self.windows_build) and self.windows_build >= 0,
                 "windows_build precisa ser 0 ou mais")
        if self.status == "falhou":
            _require(bool(self.reason.strip()), "execução que falhou precisa de motivo")
        turns: list[list[Any]] = []
        for turn in self.turns:
            _require(len(turn) == 3, "turno é [início, fim, falante]")
            start, end, speaker = round(float(turn[0]), 4), round(float(turn[1]), 4), turn[2]
            _require(0 <= start <= end, "turno com início depois do fim")
            turns.append([start, end, str(speaker)])
        self.turns = turns
        if self.word_labels is not None:
            problem = word_labels_problem(self.word_labels, has_turns=has_speaker_turn(self.turns))
            _require(problem is None, problem or "")
            self.word_labels = list(self.word_labels)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["spec"] = self.spec.to_dict()
        if self.word_labels is None:
            del data["word_labels"]  # opcional: só a E5 grava rótulos (plano 4.10)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RunResult:
        values = dict(data)
        values["spec"] = RunSpec(**values["spec"])
        values["memory"] = Memory(**values["memory"])
        return cls(**values)


def has_speaker_turn(turns: object) -> bool:
    """Há falante a atribuir: algum turno de duração positiva (Emenda 2, plano 4.6 a 4.8).

    Trecho de duração zero fica em `turns`, mas não atribui falante a nenhuma palavra.
    """
    if not isinstance(turns, list):
        return False
    for turn in turns:
        if not isinstance(turn, (list, tuple)) or len(turn) != 3:
            continue
        start, end = turn[0], turn[1]
        numbers = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (start, end))
        if numbers and round(float(end), 4) > round(float(start), 4):
            return True
    return False


def word_labels_problem(labels: object, *, has_turns: bool) -> str | None:
    """Rótulos inteiros; nulo só sem turno de duração positiva, e então todos nulos (4.7)."""
    if not isinstance(labels, list) or any(
        value is not None and (not isinstance(value, int) or isinstance(value, bool))
        for value in labels
    ):
        return "word_labels precisa ser uma lista de inteiros ou nulo"
    if has_turns and any(value is None for value in labels):
        return "word_labels com nulo só na execução sem turno de duração positiva"
    if not has_turns and any(value is not None for value in labels):
        return "word_labels não nulos na execução sem turno de duração positiva"
    return None


ENGINE_CODE_FILES = ("engines.py", "worker.py", "contracts.py")


def engine_code_sha256(folder: Path = PACKAGE_DIR) -> str:
    """SHA-256 do código que mede, com fim de linha normalizado para LF (plano 4.3).

    Entra o nome e o conteúdo de cada arquivo, na ordem de `ENGINE_CODE_FILES`.
    """
    digest = hashlib.sha256()
    for name in ENGINE_CODE_FILES:
        content = (folder / name).read_bytes().replace(b"\r\n", b"\n")
        digest.update(name.encode("utf-8") + b"\0" + content + b"\0")
    return digest.hexdigest()


# --- Arquivos de resultado (plano 4.10) ---------------------------------------------------

SCHEMA_VERSION = 1


@dataclass(frozen=True)
class ResultSchema:
    """Campos obrigatórios. Campo a mais é aceito; campo que falta, não."""

    fields: tuple[str, ...]
    lists: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    mappings: Mapping[str, tuple[str, ...]] = field(default_factory=dict)


MANIFEST_ASSET_FIELDS = (
    "id", "candidate", "url", "bytes", "installed_bytes", "installed_files",
    "sha256", "author_hash", "license",
)
MANIFEST_VOICE_FIELDS = ("id", "source", "license", "position")
MANIFEST_RECORDING_FIELDS = (
    "id",
    "set",
    "voices",
    "duration",
    "overlap",
    "supertonic_share",
    "wav_sha256",
    "rttm_sha256",
    "turns_sha256",
    "script_sha256",
)
CALIBRATION_FIELDS = ("default", "grid", "curve", "extended", "chosen", "reason")
CALIBRATION_POINT_FIELDS = ("param", "der", "macro")
RUN_RESULT_OPTIONAL_FIELDS = ("word_labels",)
RUN_RESULT_FIELDS = tuple(
    name for name in RunResult.__dataclass_fields__ if name not in RUN_RESULT_OPTIONAL_FIELDS
)
WORD_FIELDS = ("start", "end", "text", "segment")


class ScoreRun(TypedDict):
    """A pontuação de uma rodada; `miss`, `false_alarm`, `confusion` e `total_s` são segundos."""

    round: int
    recording: str
    repetition: int
    der: float
    miss: float
    false_alarm: float
    confusion: float
    total_s: float
    der_no_collar: float
    der_skip_overlap: float
    jer: float
    speakers_true: int
    speakers_found: int
    speakers_with_words: int
    word_accuracy: float
    words_scored: int
    words_excluded: int
    turn_accuracy: float
    mapping: dict[str, str]


SCORE_RUN_FIELDS = tuple(ScoreRun.__annotations__)
SCORE_SUMMARY_FIELDS = (
    "bands",
    "macro",
    "micro",
    "with_supertonic",
    "without_supertonic",
    "time",
    "rtf",
    "ram",
)
CHECK_FIELDS = ("item", "official", "checked", "difference", "ok")
GATE_FIELDS = ("candidate", "gate", "value", "limit", "reference", "passed", "note")

RESULT_SCHEMAS: dict[str, ResultSchema] = {
    "manifesto": ResultSchema(
        fields=("assets", "voices", "recordings"),
        lists={
            "assets": MANIFEST_ASSET_FIELDS,
            "voices": MANIFEST_VOICE_FIELDS,
            "recordings": MANIFEST_RECORDING_FIELDS,
        },
    ),
    "declaracoes": ResultSchema(fields=("candidates",), mappings={"candidates": ()}),
    "vozes": ResultSchema(
        fields=("voices", "pairs"),
        lists={"voices": ("id", "speaker_id", "wer", "f0_hz", "accepted", "reason"),
               "pairs": ("a", "b", "auc")},
    ),
    "gabaritos": ResultSchema(
        fields=("recording", "wav_sha256", "script_sha256", "turns"),
        lists={"turns": ("voice", "start", "end")},
    ),
    "calibracao": ResultSchema(fields=("candidates",), mappings={"candidates": CALIBRATION_FIELDS}),
    "execucoes": ResultSchema(
        fields=("stage", "candidate", "runs"),
        lists={"runs": RUN_RESULT_FIELDS},
    ),
    "palavras": ResultSchema(fields=("recording", "words"), lists={"words": WORD_FIELDS}),
    "pontuacao": ResultSchema(
        fields=("runs", "summary"),
        lists={"runs": SCORE_RUN_FIELDS},
        mappings={"summary": SCORE_SUMMARY_FIELDS},
    ),
    "conferencia": ResultSchema(fields=("items",), lists={"items": CHECK_FIELDS}),
    "regua": ResultSchema(
        fields=("gates", "recommendation", "highlights"), lists={"gates": GATE_FIELDS}
    ),
}


def _missing(item: object, fields: Sequence[str], where: str) -> list[str]:
    if not isinstance(item, Mapping):
        return [f"{where} precisa ser um objeto"]
    return [f"{where} sem o campo {name}" for name in fields if name not in item]


def validate_result(kind: str, document: Mapping[str, Any]) -> None:
    """Confere `schema`, `inputs` e os campos obrigatórios; levanta `ValueError`."""
    if kind not in RESULT_SCHEMAS:
        raise ValueError(f"tipo de resultado desconhecido: {kind}")
    schema = RESULT_SCHEMAS[kind]
    problems: list[str] = []
    if not isinstance(document, Mapping):
        raise ValueError(f"{kind}: o documento precisa ser um objeto")
    if document.get("schema") != SCHEMA_VERSION:
        problems.append(f"schema precisa ser {SCHEMA_VERSION}")
    inputs = document.get("inputs")
    if not isinstance(inputs, Mapping) or not all(
        isinstance(v, str) and _SHA256_RE.match(v) for v in inputs.values()
    ):
        problems.append("inputs precisa mapear cada entrada para o seu SHA-256")
    problems += _missing(document, schema.fields, kind)
    for name, fields in schema.lists.items():
        items = document.get(name, [])
        if not isinstance(items, list):
            problems.append(f"{name} precisa ser uma lista")
            continue
        for index, item in enumerate(items):
            problems += _missing(item, fields, f"{name}[{index}]")
            if kind == "manifesto" and name == "assets":
                candidate = item.get("candidate") if isinstance(item, Mapping) else None
                valid_candidates = {"A", "B", "C", "voz", "checagem"}
                if isinstance(candidate, str):
                    valid = candidate in valid_candidates
                elif isinstance(candidate, list):
                    valid = bool(candidate) and all(
                        isinstance(value, str) and value in valid_candidates for value in candidate
                    )
                else:
                    valid = False
                if not valid:
                    problems.append(
                        f"assets[{index}].candidate precisa ser texto ou lista de candidatos"
                    )
            if (
                kind == "execucoes"
                and isinstance(item, Mapping)
                and item.get("word_labels") is not None
            ):
                problem = word_labels_problem(
                    item["word_labels"], has_turns=has_speaker_turn(item.get("turns"))
                )
                if problem:
                    problems.append(f"runs[{index}].{problem}")
            if kind == "manifesto" and name == "recordings":
                recording_set = item.get("set") if isinstance(item, Mapping) else None
                if recording_set not in ("calibracao", "medicao", "ram", "ensaio", "estresse"):
                    problems.append(f"recordings[{index}].set desconhecido")
    for name, fields in schema.mappings.items():
        entries = document.get(name, {})
        if not isinstance(entries, Mapping):
            problems.append(f"{name} precisa ser um objeto")
            continue
        for key, item in entries.items():
            problems += _missing(item, fields, f"{name}.{key}")
    if kind == "declaracoes":
        candidates = document.get("candidates", {})
        fact_fields = ("value", "evidence", "filled_by", "checked_by", "date")
        expected_facts = ("commercial_license", "no_account_or_token", "no_new_telemetry")
        if not isinstance(candidates, Mapping):
            problems.append("candidates precisa ser um objeto")
        else:
            for candidate in ("A", "B", "C"):
                facts = candidates.get(candidate)
                if not isinstance(facts, Mapping):
                    problems.append(f"candidates.{candidate} precisa ser um objeto")
                    continue
                problems += _missing(facts, expected_facts, f"candidates.{candidate}")
                for name in expected_facts:
                    if name in facts:
                        location = f"candidates.{candidate}.{name}"
                        problems += _missing(facts[name], fact_fields, location)
    if kind == "calibracao":
        candidates = document.get("candidates", {})
        for key, item in candidates.items() if isinstance(candidates, Mapping) else ():
            curve = item.get("curve", []) if isinstance(item, Mapping) else []
            for index, point in enumerate(curve if isinstance(curve, list) else []):
                problems += _missing(point, CALIBRATION_POINT_FIELDS, f"{key}.curve[{index}]")
    if problems:
        raise ValueError(f"{kind}: " + "; ".join(problems))
