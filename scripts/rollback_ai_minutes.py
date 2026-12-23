"""Prepara o banco para reverter a ata com IA (plano 7.2, D6).

FECHE O APP ANTES. Este script NAO detecta o app aberto e parado: o app abre e fecha uma
conexao por operacao, entao, ocioso, ele nao segura o arquivo e o script roda mesmo assim.
Se o app continuar aberto, ele ainda pode gravar uma ata `claude` ou `chatgpt` depois da
troca, e o codigo antigo nao abre essa ata. Rode ANTES de reverter a fatia K1 (este script
sai junto com ela):

    uv run --locked python scripts/rollback_ai_minutes.py --db .\\data\\db\\cras_atas.sqlite3

1. Pede trava exclusiva no banco e recusa rodar se outra conexao estiver usando o arquivo
   naquele instante (por exemplo, o app no meio de uma gravacao). Isso nao substitui
   fechar o app.
2. Copia o banco com `sqlite3.Connection.backup()` (correto com WAL) para
   `<nome>.antes-rollback-<data>.sqlite3`, na mesma pasta, confere a copia e mostra o
   caminho dela na hora.
3. Numa unica transacao, troca `minutes.provider` `claude` e `chatgpt` por
   `openai_compatible`. Nunca por `local_extractive`: essas atas nao foram feitas no PC.
4. Confere a integridade com `PRAGMA integrity_check`.

Qualquer erro sai com codigo diferente de 0, sem traceback, e, se a copia ja existe, com o
caminho dela e o aviso de apaga-la depois. Colunas e tabelas novas ficam (o codigo antigo
as ignora). Nada de `DROP`. So usa a biblioteca padrao: funciona mesmo sem o pacote do app.
"""

from __future__ import annotations

import argparse
import contextlib
import sqlite3
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

AI_PROVIDERS: tuple[str, ...] = ("claude", "chatgpt")
TARGET_PROVIDER = "openai_compatible"

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_IN_USE = 3
EXIT_INTEGRITY = 4
EXIT_DB_ERROR = 5

CLOSE_APP_NOTICE = (
    "Este script NAO detecta o app aberto e parado. Feche o app antes de rodar; "
    "se ele estiver aberto, feche-o e rode de novo."
)
DELETE_COPY_NOTICE = (
    "ATENCAO: a copia tem reunioes reais. Confira o app e depois APAGUE a copia; "
    "a exclusao definitiva do app nao alcanca esse arquivo."
)
_BUSY_CODES = frozenset({sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED})


class RollbackError(Exception):
    """Falha com codigo de saida proprio. `backup_path` aponta a copia que ficou no disco."""

    def __init__(self, message: str, *, exit_code: int, backup_path: Path | None = None) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.backup_path = backup_path


def backup_path_for(db_path: Path, when: datetime) -> Path:
    stamp = when.strftime("%Y%m%d-%H%M%S")
    return db_path.with_name(f"{db_path.stem}.antes-rollback-{stamp}.sqlite3")


def _integrity_ok(conn: sqlite3.Connection) -> bool:
    rows = conn.execute("PRAGMA integrity_check").fetchall()
    return [tuple(r) for r in rows] == [("ok",)]


def _lock(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA busy_timeout = 0").fetchall()
    # Modo exclusivo: a trava fica com esta conexao ate ela fechar.
    conn.execute("PRAGMA locking_mode = EXCLUSIVE").fetchall()
    try:
        conn.execute("BEGIN EXCLUSIVE")
        conn.execute("COMMIT")
    except sqlite3.Error as exc:
        if getattr(exc, "sqlite_errorcode", None) in _BUSY_CODES:
            raise RollbackError(
                "o banco esta em uso agora. Feche o app e rode de novo. Nada foi alterado",
                exit_code=EXIT_IN_USE,
            ) from None
        raise


def _make_backup(conn: sqlite3.Connection, backup_path: Path) -> None:
    backup = sqlite3.connect(str(backup_path))
    try:
        conn.backup(backup)
        copy_ok = _integrity_ok(backup)
    except sqlite3.Error as exc:
        backup.close()
        # Copia pela metade nao serve para restaurar: sai do disco.
        backup_path.unlink(missing_ok=True)
        raise RollbackError(
            f"nao foi possivel copiar o banco ({exc}). Nada foi alterado e nenhuma copia ficou",
            exit_code=EXIT_DB_ERROR,
        ) from None
    backup.close()
    if not copy_ok:
        raise RollbackError(
            f"a copia {backup_path} nao passou na conferencia. Nada foi alterado no banco",
            exit_code=EXIT_INTEGRITY,
            backup_path=backup_path,
        )


def _rewrite(conn: sqlite3.Connection, backup_path: Path) -> int:
    marks = ", ".join("?" for _ in AI_PROVIDERS)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            cur = conn.execute(
                f"UPDATE minutes SET provider = ? WHERE provider IN ({marks})",  # noqa: S608
                (TARGET_PROVIDER, *AI_PROVIDERS),
            )
            changed = cur.rowcount
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    except sqlite3.Error as exc:
        raise RollbackError(
            f"a troca do provedor falhou ({exc}). A transacao foi desfeita e o banco "
            f"ficou como estava; a copia {backup_path} continua no disco",
            exit_code=EXIT_DB_ERROR,
            backup_path=backup_path,
        ) from None
    return changed


def rollback_ai_minutes(
    db_path: Path,
    *,
    now: datetime | None = None,
    on_backup: Callable[[Path], None] | None = None,
) -> tuple[Path, int]:
    """Copia e reescreve. Devolve `(copia, atas_trocadas)`.

    `on_backup` recebe o caminho da copia assim que ela passa na conferencia, antes da troca.
    Levanta `FileNotFoundError` se o banco nao existe e `RollbackError` nas demais falhas.
    Nao detecta o app aberto e parado: feche o app antes.
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError("banco nao encontrado")
    backup_path = backup_path_for(db_path, now or datetime.now())
    if backup_path.exists():
        raise RollbackError(
            f"a copia de seguranca {backup_path} ja existe. Rode de novo em instantes",
            exit_code=EXIT_USAGE,
            backup_path=backup_path,
        )

    conn = sqlite3.connect(str(db_path), timeout=0, isolation_level=None)
    try:
        try:
            _lock(conn)
        except sqlite3.Error as exc:
            raise RollbackError(
                f"nao foi possivel abrir o banco ({exc}). Nada foi alterado",
                exit_code=EXIT_DB_ERROR,
            ) from None
        _make_backup(conn, backup_path)
        if on_backup is not None:
            on_backup(backup_path)
        changed = _rewrite(conn, backup_path)
        try:
            db_ok = _integrity_ok(conn)
        except sqlite3.Error as exc:
            raise RollbackError(
                f"a conferencia do banco falhou ({exc}); restaure a copia {backup_path}",
                exit_code=EXIT_DB_ERROR,
                backup_path=backup_path,
            ) from None
        if not db_ok:
            raise RollbackError(
                f"o banco nao passou na conferencia; restaure a copia {backup_path}",
                exit_code=EXIT_INTEGRITY,
                backup_path=backup_path,
            )
    finally:
        with contextlib.suppress(sqlite3.Error):
            conn.close()
    return backup_path, changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepara o banco para reverter a ata com IA. " + CLOSE_APP_NOTICE
    )
    parser.add_argument("--db", required=True, type=Path, help="caminho do cras_atas.sqlite3")
    args = parser.parse_args(argv)

    print(CLOSE_APP_NOTICE, flush=True)

    def report_backup(path: Path) -> None:
        print(f"Copia de seguranca conferida: {path}", flush=True)

    try:
        _, changed = rollback_ai_minutes(args.db, on_backup=report_backup)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except RollbackError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        if exc.backup_path is not None:
            print(f"Copia de seguranca: {exc.backup_path}", file=sys.stderr)
            print(DELETE_COPY_NOTICE, file=sys.stderr)
        return exc.exit_code

    print(f"Atas trocadas para {TARGET_PROVIDER}: {changed}")
    print("Integridade: ok")
    print(DELETE_COPY_NOTICE)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
