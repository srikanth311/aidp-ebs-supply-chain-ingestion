#!/usr/bin/env python3
"""Print non-secret Oracle session metadata for a connectivity smoke test."""

from __future__ import annotations

import argparse
from pathlib import Path

from oracle_connection import oracle_connection


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()

    with oracle_connection(args.env_file) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                select
                  user,
                  sys_context('USERENV', 'DB_NAME'),
                  sys_context('USERENV', 'SERVICE_NAME'),
                  sys_context('USERENV', 'CURRENT_SCHEMA')
                from dual
                """
            )
            user, db_name, service_name, schema = cursor.fetchone()

    print("CONNECTIVITY_OK")
    print(f"session_user={user}")
    print(f"db_name={db_name}")
    print(f"service_name={service_name}")
    print(f"current_schema={schema}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
