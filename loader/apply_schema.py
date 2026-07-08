#!/usr/bin/env python3
"""Apply the idempotent demo-table DDL to the connected safe schema."""

from __future__ import annotations

import argparse
from pathlib import Path

from oracle_connection import assert_safe_demo_schema, oracle_connection


def sql_blocks(path: Path) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() == "/":
            statement = "\n".join(current).strip()
            if statement:
                blocks.append(statement)
            current = []
        else:
            current.append(line)
    trailing = "\n".join(current).strip()
    if trailing:
        blocks.append(trailing)
    return blocks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env")
    parser.add_argument(
        "--sql-file",
        default=str(Path(__file__).resolve().parents[1] / "sql" / "create_demo_source_tables.sql"),
    )
    args = parser.parse_args()

    blocks = sql_blocks(Path(args.sql_file).resolve())
    with oracle_connection(args.env_file) as connection:
        schema = assert_safe_demo_schema(connection)
        with connection.cursor() as cursor:
            for block in blocks:
                cursor.execute(block)
        connection.commit()

    print(f"SCHEMA_APPLY_OK schema={schema} statements={len(blocks)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
