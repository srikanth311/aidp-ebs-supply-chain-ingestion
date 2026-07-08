#!/usr/bin/env python3
"""Load deterministic CSV fixtures without deleting or updating existing rows."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Callable

from oracle_connection import assert_safe_demo_schema, oracle_connection


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def as_text(value: str) -> str | None:
    return value if value != "" else None


def as_int(value: str) -> int | None:
    return int(value) if value != "" else None


def as_decimal(value: str) -> Decimal | None:
    return Decimal(value) if value != "" else None


def as_date(value: str) -> date | None:
    return date.fromisoformat(value) if value != "" else None


@dataclass(frozen=True)
class LoadSpec:
    file_name: str
    table_name: str
    primary_key: str
    columns: tuple[str, ...]
    converters: tuple[Callable[[str], object], ...]


SPECS = (
    LoadSpec("suppliers.csv", "AIDP_SC_SUPPLIERS", "SUPPLIER_ID", ("SUPPLIER_ID", "SUPPLIER_NUMBER", "SUPPLIER_NAME", "STATUS", "DEFAULT_CURRENCY"), (as_int, as_text, as_text, as_text, as_text)),
    LoadSpec("supplier_sites.csv", "AIDP_SC_SUPPLIER_SITES", "SUPPLIER_SITE_ID", ("SUPPLIER_SITE_ID", "SUPPLIER_ID", "SITE_CODE", "COUNTRY_CODE", "CURRENCY_CODE"), (as_int, as_int, as_text, as_text, as_text)),
    LoadSpec("item_categories.csv", "AIDP_SC_ITEM_CATEGORIES", "CATEGORY_ID", ("CATEGORY_ID", "CATEGORY_CODE", "CATEGORY_NAME"), (as_int, as_text, as_text)),
    LoadSpec("items.csv", "AIDP_SC_ITEMS", "ITEM_ID", ("ITEM_ID", "ITEM_NUMBER", "ITEM_DESCRIPTION", "CATEGORY_ID", "PRIMARY_UOM", "BASE_UNIT_PRICE"), (as_int, as_text, as_text, as_int, as_text, as_decimal)),
    LoadSpec("po_headers.csv", "AIDP_SC_PO_HEADERS", "PO_HEADER_ID", ("PO_HEADER_ID", "PO_NUMBER", "SUPPLIER_ID", "SUPPLIER_SITE_ID", "BUYER_NAME", "CURRENCY_CODE", "ORDER_DATE", "PO_STATUS"), (as_int, as_text, as_int, as_int, as_text, as_text, as_date, as_text)),
    LoadSpec("po_lines.csv", "AIDP_SC_PO_LINES", "PO_LINE_ID", ("PO_LINE_ID", "PO_HEADER_ID", "LINE_NUMBER", "ITEM_ID", "ORDERED_QUANTITY", "UOM_CODE", "UNIT_PRICE", "NEED_BY_DATE"), (as_int, as_int, as_int, as_int, as_decimal, as_text, as_decimal, as_date)),
    LoadSpec("blanket_prices.csv", "AIDP_SC_BLANKET_PRICES", "BLANKET_PRICE_ID", ("BLANKET_PRICE_ID", "SUPPLIER_ID", "SUPPLIER_SITE_ID", "ITEM_ID", "UOM_CODE", "CURRENCY_CODE", "UNIT_PRICE", "EFFECTIVE_START_DATE", "EFFECTIVE_END_DATE"), (as_int, as_int, as_int, as_int, as_text, as_text, as_decimal, as_date, as_date)),
    LoadSpec("receipts.csv", "AIDP_SC_RECEIPTS", "RECEIPT_ID", ("RECEIPT_ID", "PO_LINE_ID", "RECEIPT_NUMBER", "RECEIPT_DATE", "RECEIVED_QUANTITY", "REJECTED_QUANTITY", "RETURNED_QUANTITY", "RECEIPT_STATUS"), (as_int, as_int, as_text, as_date, as_decimal, as_decimal, as_decimal, as_text)),
    LoadSpec("invoice_lines.csv", "AIDP_SC_INVOICE_LINES", "INVOICE_LINE_ID", ("INVOICE_LINE_ID", "PO_LINE_ID", "INVOICE_NUMBER", "INVOICE_DATE", "INVOICED_QUANTITY", "INVOICE_UNIT_PRICE", "MATCH_STATUS"), (as_int, as_int, as_text, as_date, as_decimal, as_decimal, as_text)),
)


def read_rows(spec: LoadSpec) -> list[tuple[object, ...]]:
    path = DATA_DIR / spec.file_name
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != spec.columns:
            raise ValueError(f"Unexpected columns in {path}: {reader.fieldnames}")
        return [
            tuple(converter(row[column]) for column, converter in zip(spec.columns, spec.converters))
            for row in reader
        ]


def merge_statement(spec: LoadSpec) -> str:
    source = ", ".join(f":{index} AS {column}" for index, column in enumerate(spec.columns, start=1))
    insert_columns = ", ".join(spec.columns)
    insert_values = ", ".join(f"s.{column}" for column in spec.columns)
    return f"""
        MERGE INTO {spec.table_name} t
        USING (SELECT {source} FROM dual) s
        ON (t.{spec.primary_key} = s.{spec.primary_key})
        WHEN NOT MATCHED THEN
          INSERT ({insert_columns}) VALUES ({insert_values})
    """


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch-size", type=int, default=500)
    args = parser.parse_args()

    planned = [(spec, read_rows(spec)) for spec in SPECS]
    if args.dry_run:
        for spec, rows in planned:
            print(f"PLAN table={spec.table_name} file={spec.file_name} rows={len(rows)}")
        print(f"DRY_RUN_OK tables={len(planned)} rows={sum(len(rows) for _, rows in planned)}")
        return 0

    with oracle_connection(args.env_file) as connection:
        schema = assert_safe_demo_schema(connection)
        with connection.cursor() as cursor:
            existing_tables = {
                row[0]
                for row in cursor.execute(
                    "select table_name from user_tables where table_name like 'AIDP_SC_%'"
                )
            }
            missing = [spec.table_name for spec, _ in planned if spec.table_name not in existing_tables]
            if missing:
                raise RuntimeError(f"Create the demo tables first. Missing: {', '.join(missing)}")

            for spec, rows in planned:
                before = cursor.execute(f"select count(*) from {spec.table_name}").fetchone()[0]
                statement = merge_statement(spec)
                for offset in range(0, len(rows), args.batch_size):
                    cursor.executemany(statement, rows[offset : offset + args.batch_size])
                connection.commit()
                after = cursor.execute(f"select count(*) from {spec.table_name}").fetchone()[0]
                print(
                    f"LOADED table={spec.table_name} source_rows={len(rows)} "
                    f"inserted={after - before} total={after}"
                )

    print(f"LOAD_OK schema={schema} tables={len(planned)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
