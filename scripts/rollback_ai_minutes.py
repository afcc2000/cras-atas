"""Prepara o banco para reverter a ata com IA (plano 7.2, D6).

Rodar com o app FECHADO e ANTES de reverter a fatia K1 (este script sai junto com ela):

    uv run --locked python scripts/rollback_ai_minutes.py --db .\\data\\db\\cras_atas.sqlite3

1. Pede trava exclusiva no banco e recusa rodar se o app estiver usando o arquivo.
2. Copia o banco com `sqlite3.Connection.backup()` (correto com WAL) para
   `<nome>.antes-rollback-<data>.sqlite3`, na mesma pasta.
3. Numa unica transacao, troca `minutes.provider` `claude` e `chatgpt` por
   `openai_compatible`. Nunca por `local_extractive`: essas atas nao foram feitas no PC.
4. Confere a integridade com `PRAGMA integrity_check`.

Colunas e tabelas novas ficam (o codigo antigo as ignora). Nada de `DROP`.
So usa a biblioteca padrao: funciona mesmo sem o pacote do app.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

AI_PROVIDERS: tuple[str, ...] = ("claude", "chatgpt")
TARGET_PROVIDER = "openai_compatible"

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_IN_USE = 3
EXIT_INTEGRITY = 4


def backup_path_for(db_path: Path, when: datetime) -> Path:
    stamp = when.strftime("%Y%m%d-%H%M%S")
    return db_path.with_name(f"{db_path.stem}.antes-rollback-{stamp}.sqlite3")


def _integrity_ok(conn: sqlite3.Connection) -> bool:
    rows = conn.execute("PRAGMA integrity_check").fetchall()
    return [tuple(r) for r in rows] == [("ok",)]


def rollback_ai_minutes(db_path: Path, *, now: datetime | None = None) -> tuple[Path, int]:
    """Copia e reescreve. Devolve `(copia, atas_trocadas)`.

    Levanta `RuntimeError` se o banco estiver em uso e `ValueError` se a integridade falhar.
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError("banco nao encontrado")
    backup_path = backup_path_for(db_path, now or datetime.now())
    if backup_path.exists():
        raise FileExistsError("a copia de seguranca ja existe; rode de novo em instantes")

    conn = sqlite3.connect(str(db_path), timeout=0, isolation_level=None)
    try:
        conn.execute("PRAGMA busy_timeout = 0").fetchall()
        # Modo exclusivo: a trava fica com esta conexao ate ela fechar.
        conn.execute("PRAGMA locking_mode = EXCLUSIVE").fetchall()
        try:
            conn.execute("BEGIN EXCLUSIVE")
            conn.execute("COMMIT")
        except sqlite3.OperationalError:
            raise RuntimeError("banco em uso") from None

        backup = sqlite3.connect(str(backup_path))
        try:
            conn.backup(backup)
            if not _integrity_ok(backup):
                raise ValueError("a copia nao passou na conferencia; nada foi alterado")
        finally:
            backup.close()

        marks = ", ".join("?" for _ in AI_PROVIDERS)
        conn.execute("BEGIN IMMEDIATE")
        try:
            cur = conn.execute(
                f"UPDATE minutes SET provider = ? WHERE provider IN ({marks})",  # noqa: S608
                (TARGET_PROVIDER, *AI_PROVIDERS),
            )
            changed = cur.rowcount
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")

        if not _integrity_ok(conn):
            raise ValueError("o banco nao passou na conferencia; restaure a copia de seguranca")
    finally:
        conn.close()
    return backup_path, changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepara o banco para reverter a ata com IA (rode com o app fechado)."
    )
    parser.add_argument("--db", required=True, type=Path, help="caminho do cras_atas.sqlite3")
    args = parser.parse_args(argv)

    try:
        backup_path, changed = rollback_ai_minutes(args.db)
    except (FileNotFoundError, FileExistsError) as exc:
        print(f"Erro: {exc}.", file=sys.stderr)
        return EXIT_USAGE
    except RuntimeError:
        print(
            "O banco esta em uso. Feche o app e rode de novo. Nada foi alterado.",
            file=sys.stderr,
        )
        return EXIT_IN_USE
    except ValueError as exc:
        print(f"Erro de integridade: {exc}.", file=sys.stderr)
        return EXIT_INTEGRITY

    print(f"Copia de seguranca: {backup_path}")
    print(f"Atas trocadas para {TARGET_PROVIDER}: {changed}")
    print("Integridade: ok")
    print(
        "ATENCAO: a copia tem reunioes reais. Confira o app e depois APAGUE a copia; "
        "a exclusao definitiva do app nao alcanca esse arquivo."
    )
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
