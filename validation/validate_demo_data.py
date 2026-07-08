#!/usr/bin/env python3
"""Validate CSV integrity and optionally reconcile counts with Oracle."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LOADER_DIR = ROOT / "loader"

FILE_SPECS = {
    "suppliers.csv": ("SUPPLIER_ID", "AIDP_SC_SUPPLIERS"),
    "supplier_sites.csv": ("SUPPLIER_SITE_ID", "AIDP_SC_SUPPLIER_SITES"),
    "item_categories.csv": ("CATEGORY_ID", "AIDP_SC_ITEM_CATEGORIES"),
    "items.csv": ("ITEM_ID", "AIDP_SC_ITEMS"),
    "po_headers.csv": ("PO_HEADER_ID", "AIDP_SC_PO_HEADERS"),
    "po_lines.csv": ("PO_LINE_ID", "AIDP_SC_PO_LINES"),
    "blanket_prices.csv": ("BLANKET_PRICE_ID", "AIDP_SC_BLANKET_PRICES"),
    "receipts.csv": ("RECEIPT_ID", "AIDP_SC_RECEIPTS"),
    "invoice_lines.csv": ("INVOICE_LINE_ID", "AIDP_SC_INVOICE_LINES"),
}


def read_csv(name: str) -> list[dict[str, str]]:
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def unique_values(rows: list[dict[str, str]], key: str, source: str) -> set[str]:
    values = [row[key] for row in rows]
    duplicates = [value for value, count in Counter(values).items() if count > 1]
    if duplicates:
        raise ValueError(f"Duplicate {key} values in {source}: {duplicates[:5]}")
    return set(values)


def require_foreign_keys(
    rows: list[dict[str, str]], child_key: str, parent_values: set[str], source: str
) -> None:
    missing = sorted({row[child_key] for row in rows if row[child_key] not in parent_values})
    if missing:
        raise ValueError(f"Broken {child_key} references in {source}: {missing[:5]}")


def validate_csvs() -> tuple[dict[str, list[dict[str, str]]], dict[str, int]]:
    data = {name: read_csv(name) for name in [*FILE_SPECS, "expected_demo_cases.csv"]}
    counts = {name: len(rows) for name, rows in data.items()}

    keys = {
        name: unique_values(data[name], primary_key, name)
        for name, (primary_key, _) in FILE_SPECS.items()
    }
    require_foreign_keys(data["supplier_sites.csv"], "SUPPLIER_ID", keys["suppliers.csv"], "supplier_sites.csv")
    require_foreign_keys(data["items.csv"], "CATEGORY_ID", keys["item_categories.csv"], "items.csv")
    require_foreign_keys(data["po_headers.csv"], "SUPPLIER_ID", keys["suppliers.csv"], "po_headers.csv")
    require_foreign_keys(data["po_headers.csv"], "SUPPLIER_SITE_ID", keys["supplier_sites.csv"], "po_headers.csv")
    require_foreign_keys(data["po_lines.csv"], "PO_HEADER_ID", keys["po_headers.csv"], "po_lines.csv")
    require_foreign_keys(data["po_lines.csv"], "ITEM_ID", keys["items.csv"], "po_lines.csv")
    for name in ("blanket_prices.csv",):
        require_foreign_keys(data[name], "SUPPLIER_ID", keys["suppliers.csv"], name)
        require_foreign_keys(data[name], "SUPPLIER_SITE_ID", keys["supplier_sites.csv"], name)
        require_foreign_keys(data[name], "ITEM_ID", keys["items.csv"], name)
    require_foreign_keys(data["receipts.csv"], "PO_LINE_ID", keys["po_lines.csv"], "receipts.csv")
    require_foreign_keys(data["invoice_lines.csv"], "PO_LINE_ID", keys["po_lines.csv"], "invoice_lines.csv")

    po_header_by_id = {row["PO_HEADER_ID"]: row for row in data["po_headers.csv"]}
    po_keys = {
        (po_header_by_id[row["PO_HEADER_ID"]]["PO_NUMBER"], row["LINE_NUMBER"])
        for row in data["po_lines.csv"]
    }
    expected_keys = {(row["PO_NUMBER"], row["LINE_NUMBER"]) for row in data["expected_demo_cases.csv"]}
    missing_cases = sorted(expected_keys - po_keys)
    if missing_cases:
        raise ValueError(f"Expected demo cases are missing PO lines: {missing_cases}")

    if len(data["expected_demo_cases.csv"]) < 10:
        raise ValueError("At least ten deterministic demo cases are required")

    return data, counts


def validate_oracle(counts: dict[str, int], env_file: str) -> dict[str, int]:
    sys.path.insert(0, str(LOADER_DIR))
    from oracle_connection import assert_safe_demo_schema, oracle_connection

    database_counts: dict[str, int] = {}
    with oracle_connection(env_file) as connection:
        schema = assert_safe_demo_schema(connection)
        with connection.cursor() as cursor:
            for file_name, (_, table_name) in FILE_SPECS.items():
                actual = int(cursor.execute(f"select count(*) from {table_name}").fetchone()[0])
                expected = counts[file_name]
                if actual != expected:
                    raise ValueError(
                        f"Count mismatch for {table_name}: database={actual}, csv={expected}"
                    )
                database_counts[table_name] = actual
    print(f"ORACLE_VALIDATION_OK schema={schema}")
    return database_counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument("--env-file", default=".env")
    args = parser.parse_args()

    _, counts = validate_csvs()
    result: dict[str, object] = {"status": "CSV_VALIDATION_OK", "csv_counts": counts}
    if args.oracle:
        result["oracle_counts"] = validate_oracle(counts, args.env_file)
        result["status"] = "CSV_AND_ORACLE_VALIDATION_OK"
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
