#!/usr/bin/env python3
"""Generate deterministic EBS-shaped procurement CSV fixtures."""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RNG = random.Random(20260708)


def money(value: float | Decimal) -> str:
    return str(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def write_csv(name: str, columns: list[str], rows: list[dict[str, object]]) -> None:
    path = DATA_DIR / name
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(f"WROTE file={path.name} rows={len(rows)}")


def add_months(start: date, offset: int) -> date:
    month_index = start.month - 1 + offset
    return date(start.year + month_index // 12, month_index % 12 + 1, 1)


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    supplier_names = [
        "Summit Industrial Supply",
        "Blue River Equipment",
        "High Plains Controls",
        "Northstar Mechanical",
        "Pioneer Automation",
        "Canyon Field Services",
        "Redwood Process Systems",
        "Atlas Component Works",
        "Meridian Safety Products",
        "Frontier Electrical Supply",
        "Prairie Fluid Systems",
        "Coastal Instrumentation",
    ]
    categories_seed = [
        (1, "MECH", "Mechanical Components"),
        (2, "ELEC", "Electrical and Controls"),
        (3, "INST", "Instrumentation"),
        (4, "SAFE", "Safety Equipment"),
        (5, "FLUID", "Fluid and Pressure Control"),
        (6, "FIELD", "Field Service Materials"),
    ]
    item_descriptions = [
        "Gearbox assembly", "Bearing replacement set", "Hydraulic actuator", "Seal kit",
        "Motor controller", "Edge gateway", "Vibration sensor", "Emissions sensor",
        "Pressure transmitter", "Flow meter", "Temperature probe", "Control valve",
        "Safety harness", "Gas detector", "Protective enclosure", "Emergency light",
        "Hydraulic hose set", "Pressure regulator", "Pump repair kit", "Filter cartridge",
        "Field cable kit", "Connector assembly", "Mounting bracket", "Tool service kit",
        "Drive coupling", "Brake assembly", "Power supply", "Network switch",
        "Position sensor", "Signal conditioner", "Fire suppression canister", "Alarm beacon",
        "Fluid manifold", "Check valve", "Compressor service kit", "Lubrication pack",
        "Cable tray section", "Grounding kit", "Junction box", "Terminal block set",
        "Pressure hose", "Flow-control insert", "Pump motor", "Valve actuator",
        "Field repair pack", "Inspection kit", "Calibration kit", "Commissioning spares",
    ]
    base_prices = [
        145000, 12500, 28500, 4200, 22500, 3800, 950, 1400,
        2200, 4800, 620, 7600, 450, 980, 1300, 280,
        510, 1850, 6900, 230, 340, 120, 85, 1700,
        3100, 8800, 760, 2100, 680, 940, 1650, 390,
        4500, 840, 7200, 190, 160, 260, 540, 75,
        430, 1100, 12500, 3600, 820, 460, 2100, 5200,
    ]

    suppliers = [
        {
            "SUPPLIER_ID": index,
            "SUPPLIER_NUMBER": f"SUP-{index:04d}",
            "SUPPLIER_NAME": name,
            "STATUS": "ACTIVE",
            "DEFAULT_CURRENCY": "USD",
        }
        for index, name in enumerate(supplier_names, start=1)
    ]
    supplier_sites = []
    for supplier in suppliers:
        supplier_id = int(supplier["SUPPLIER_ID"])
        supplier_sites.extend(
            [
                {
                    "SUPPLIER_SITE_ID": supplier_id * 10 + 1,
                    "SUPPLIER_ID": supplier_id,
                    "SITE_CODE": "CENTRAL",
                    "COUNTRY_CODE": "US",
                    "CURRENCY_CODE": "USD",
                },
                {
                    "SUPPLIER_SITE_ID": supplier_id * 10 + 2,
                    "SUPPLIER_ID": supplier_id,
                    "SITE_CODE": "FIELD",
                    "COUNTRY_CODE": "US",
                    "CURRENCY_CODE": "USD",
                },
            ]
        )

    categories = [
        {"CATEGORY_ID": category_id, "CATEGORY_CODE": code, "CATEGORY_NAME": name}
        for category_id, code, name in categories_seed
    ]
    items = []
    for item_id, (description, base_price) in enumerate(zip(item_descriptions, base_prices), start=1):
        items.append(
            {
                "ITEM_ID": item_id,
                "ITEM_NUMBER": f"ITEM-{item_id:05d}",
                "ITEM_DESCRIPTION": description,
                "CATEGORY_ID": ((item_id - 1) % len(categories)) + 1,
                "PRIMARY_UOM": "EA",
                "BASE_UNIT_PRICE": money(base_price),
            }
        )

    blanket_prices = []
    blanket_lookup: dict[tuple[int, int], Decimal] = {}
    blanket_id = 1
    for supplier_id in range(1, len(suppliers) + 1):
        supplier_factor = Decimal("0.97") + Decimal(supplier_id % 5) * Decimal("0.012")
        site_id = supplier_id * 10 + 1
        for item in items:
            item_id = int(item["ITEM_ID"])
            unit_price = Decimal(str(item["BASE_UNIT_PRICE"])) * supplier_factor
            unit_price = unit_price.quantize(Decimal("0.01"))
            blanket_lookup[(supplier_id, item_id)] = unit_price
            blanket_prices.append(
                {
                    "BLANKET_PRICE_ID": blanket_id,
                    "SUPPLIER_ID": supplier_id,
                    "SUPPLIER_SITE_ID": site_id,
                    "ITEM_ID": item_id,
                    "UOM_CODE": "EA",
                    "CURRENCY_CODE": "USD",
                    "UNIT_PRICE": money(unit_price),
                    "EFFECTIVE_START_DATE": "2024-01-01",
                    "EFFECTIVE_END_DATE": "2026-12-31",
                }
            )
            blanket_id += 1

    po_headers: list[dict[str, object]] = []
    po_lines: list[dict[str, object]] = []
    receipts: list[dict[str, object]] = []
    invoice_lines: list[dict[str, object]] = []
    expected_cases: list[dict[str, object]] = []

    header_id = 1
    line_id = 1
    receipt_id = 1
    invoice_id = 1
    start_month = date(2024, 1, 1)
    buyers = ["Avery Chen", "Jordan Lee", "Morgan Patel", "Riley Smith"]

    for month_offset in range(24):
        month_start = add_months(start_month, month_offset)
        for header_in_month in range(20):
            supplier_id = (header_in_month + month_offset) % len(suppliers) + 1
            site_id = supplier_id * 10 + (1 if header_in_month % 3 else 2)
            order_date = month_start + timedelta(days=(header_in_month % 25) + 1)
            po_number = f"PO-{order_date:%Y%m}-{header_in_month + 1:04d}"
            po_headers.append(
                {
                    "PO_HEADER_ID": header_id,
                    "PO_NUMBER": po_number,
                    "SUPPLIER_ID": supplier_id,
                    "SUPPLIER_SITE_ID": site_id,
                    "BUYER_NAME": buyers[header_in_month % len(buyers)],
                    "CURRENCY_CODE": "USD",
                    "ORDER_DATE": order_date.isoformat(),
                    "PO_STATUS": "APPROVED",
                }
            )

            for line_number in (1, 2):
                item_id = ((supplier_id - 1) * 4 + header_in_month * 2 + line_number - 1) % len(items) + 1
                quantity = Decimal([1, 2, 5, 10][(header_in_month + line_number) % 4])
                reference = blanket_lookup[(supplier_id, item_id)]
                drift = Decimal("1") + Decimal(month_offset) * Decimal("0.002")
                quantity_factor = Decimal("0.96") if quantity >= 10 else Decimal("1")
                jitter = Decimal(str(RNG.uniform(0.96, 1.04)))
                unit_price = (reference * drift * quantity_factor * jitter).quantize(Decimal("0.01"))
                need_by = order_date + timedelta(days=20 + (line_number * 5))
                current_line_id = line_id
                po_lines.append(
                    {
                        "PO_LINE_ID": current_line_id,
                        "PO_HEADER_ID": header_id,
                        "LINE_NUMBER": line_number,
                        "ITEM_ID": item_id,
                        "ORDERED_QUANTITY": str(quantity),
                        "UOM_CODE": "EA",
                        "UNIT_PRICE": money(unit_price),
                        "NEED_BY_DATE": need_by.isoformat(),
                    }
                )

                if current_line_id % 23 != 0:
                    rejected = Decimal("1") if current_line_id % 37 == 0 and quantity > 1 else Decimal("0")
                    received = quantity if current_line_id % 19 else max(Decimal("1"), quantity - 1)
                    status = "REJECTED" if rejected else ("PARTIAL" if received < quantity else "RECEIVED")
                    receipts.append(
                        {
                            "RECEIPT_ID": receipt_id,
                            "PO_LINE_ID": current_line_id,
                            "RECEIPT_NUMBER": f"RCV-{receipt_id:07d}",
                            "RECEIPT_DATE": (need_by + timedelta(days=current_line_id % 7)).isoformat(),
                            "RECEIVED_QUANTITY": str(received),
                            "REJECTED_QUANTITY": str(rejected),
                            "RETURNED_QUANTITY": "0",
                            "RECEIPT_STATUS": status,
                        }
                    )
                    receipt_id += 1

                if current_line_id % 31 != 0:
                    mismatch = current_line_id % 43 == 0
                    invoice_price = unit_price * (Decimal("1.12") if mismatch else Decimal("1"))
                    invoice_lines.append(
                        {
                            "INVOICE_LINE_ID": invoice_id,
                            "PO_LINE_ID": current_line_id,
                            "INVOICE_NUMBER": f"INV-{invoice_id:07d}",
                            "INVOICE_DATE": (need_by + timedelta(days=10)).isoformat(),
                            "INVOICED_QUANTITY": str(quantity),
                            "INVOICE_UNIT_PRICE": money(invoice_price),
                            "MATCH_STATUS": "PRICE_MISMATCH" if mismatch else "MATCHED",
                        }
                    )
                    invoice_id += 1
                line_id += 1
            header_id += 1

    def add_demo_case(
        case_id: str,
        scenario: str,
        outcome: str,
        *,
        price_factor: Decimal = Decimal("1"),
        uom: str = "EA",
        currency: str = "USD",
        receipt_mode: str = "received",
        invoice_mode: str = "matched",
        price_signal: str = "NORMAL",
        receipt_signal: str = "RECEIVED",
        invoice_signal: str = "MATCHED",
    ) -> None:
        nonlocal header_id, line_id, receipt_id, invoice_id
        supplier_id = 1
        site_id = 11
        item_id = 1
        order_date = date(2026, 1, 15) + timedelta(days=len(expected_cases))
        po_number = f"PO-DEMO-{case_id}"
        quantity = Decimal("2")
        reference = blanket_lookup[(supplier_id, item_id)]
        unit_price = (reference * price_factor).quantize(Decimal("0.01"))

        po_headers.append(
            {
                "PO_HEADER_ID": header_id,
                "PO_NUMBER": po_number,
                "SUPPLIER_ID": supplier_id,
                "SUPPLIER_SITE_ID": site_id,
                "BUYER_NAME": "Demo Buyer",
                "CURRENCY_CODE": currency,
                "ORDER_DATE": order_date.isoformat(),
                "PO_STATUS": "APPROVED",
            }
        )
        po_lines.append(
            {
                "PO_LINE_ID": line_id,
                "PO_HEADER_ID": header_id,
                "LINE_NUMBER": 1,
                "ITEM_ID": item_id,
                "ORDERED_QUANTITY": str(quantity),
                "UOM_CODE": uom,
                "UNIT_PRICE": money(unit_price),
                "NEED_BY_DATE": (order_date + timedelta(days=20)).isoformat(),
            }
        )

        if receipt_mode != "missing":
            rejected = Decimal("1") if receipt_mode == "rejected" else Decimal("0")
            received = Decimal("1") if receipt_mode == "partial" else quantity
            status = {"rejected": "REJECTED", "partial": "PARTIAL"}.get(receipt_mode, "RECEIVED")
            receipts.append(
                {
                    "RECEIPT_ID": receipt_id,
                    "PO_LINE_ID": line_id,
                    "RECEIPT_NUMBER": f"RCV-DEMO-{case_id}",
                    "RECEIPT_DATE": (order_date + timedelta(days=22)).isoformat(),
                    "RECEIVED_QUANTITY": str(received),
                    "REJECTED_QUANTITY": str(rejected),
                    "RETURNED_QUANTITY": "0",
                    "RECEIPT_STATUS": status,
                }
            )
            receipt_id += 1

        if invoice_mode != "missing":
            invoice_price = unit_price * (Decimal("1.25") if invoice_mode == "price_mismatch" else Decimal("1"))
            invoice_qty = quantity + 1 if invoice_mode == "quantity_mismatch" else quantity
            match_status = {
                "price_mismatch": "PRICE_MISMATCH",
                "quantity_mismatch": "QUANTITY_MISMATCH",
            }.get(invoice_mode, "MATCHED")
            invoice_lines.append(
                {
                    "INVOICE_LINE_ID": invoice_id,
                    "PO_LINE_ID": line_id,
                    "INVOICE_NUMBER": f"INV-DEMO-{case_id}",
                    "INVOICE_DATE": (order_date + timedelta(days=30)).isoformat(),
                    "INVOICED_QUANTITY": str(invoice_qty),
                    "INVOICE_UNIT_PRICE": money(invoice_price),
                    "MATCH_STATUS": match_status,
                }
            )
            invoice_id += 1

        expected_cases.append(
            {
                "CASE_ID": case_id,
                "PO_NUMBER": po_number,
                "LINE_NUMBER": 1,
                "SCENARIO": scenario,
                "EXPECTED_PRICE_SIGNAL": price_signal,
                "EXPECTED_RECEIPT_SIGNAL": receipt_signal,
                "EXPECTED_INVOICE_SIGNAL": invoice_signal,
                "EXPECTED_REVIEW_OUTCOME": outcome,
            }
        )
        header_id += 1
        line_id += 1

    add_demo_case("NORMAL", "Normal price, complete receipt, matched invoice", "MONITOR")
    add_demo_case("PRICE", "PO price materially above history and blanket reference", "BLANKET_PRICE_REVIEW", price_factor=Decimal("1.35"), price_signal="HIGH")
    add_demo_case("REJECT", "Normal price with rejected receipt quantity", "RECEIVING_REVIEW", receipt_mode="rejected", receipt_signal="REJECTED")
    add_demo_case("INVOICE", "Normal PO price with invoice price mismatch", "INVOICE_MATCH_REVIEW", invoice_mode="price_mismatch", invoice_signal="PRICE_MISMATCH")
    add_demo_case("COMBINED", "High price, rejected receipt, and invoice mismatch", "COMBINED_PROCUREMENT_REVIEW", price_factor=Decimal("1.40"), receipt_mode="rejected", invoice_mode="price_mismatch", price_signal="HIGH", receipt_signal="REJECTED", invoice_signal="PRICE_MISMATCH")
    add_demo_case("NO-RECEIPT", "No receipt evidence is available", "GATHER_EVIDENCE", receipt_mode="missing", receipt_signal="NOT_FOUND")
    add_demo_case("NO-INVOICE", "No invoice evidence is available", "GATHER_EVIDENCE", invoice_mode="missing", invoice_signal="NOT_FOUND")
    add_demo_case("UOM", "PO line UOM is not comparable with the EA blanket price", "GATHER_EVIDENCE", uom="BOX", price_signal="NOT_COMPARABLE")
    add_demo_case("CURRENCY", "PO currency is not comparable with the USD blanket price", "GATHER_EVIDENCE", currency="EUR", price_signal="NOT_COMPARABLE")
    add_demo_case("PARTIAL", "Normal price with a partial receipt", "RECEIVING_REVIEW", receipt_mode="partial", receipt_signal="PARTIAL")

    write_csv("suppliers.csv", ["SUPPLIER_ID", "SUPPLIER_NUMBER", "SUPPLIER_NAME", "STATUS", "DEFAULT_CURRENCY"], suppliers)
    write_csv("supplier_sites.csv", ["SUPPLIER_SITE_ID", "SUPPLIER_ID", "SITE_CODE", "COUNTRY_CODE", "CURRENCY_CODE"], supplier_sites)
    write_csv("item_categories.csv", ["CATEGORY_ID", "CATEGORY_CODE", "CATEGORY_NAME"], categories)
    write_csv("items.csv", ["ITEM_ID", "ITEM_NUMBER", "ITEM_DESCRIPTION", "CATEGORY_ID", "PRIMARY_UOM", "BASE_UNIT_PRICE"], items)
    write_csv("po_headers.csv", ["PO_HEADER_ID", "PO_NUMBER", "SUPPLIER_ID", "SUPPLIER_SITE_ID", "BUYER_NAME", "CURRENCY_CODE", "ORDER_DATE", "PO_STATUS"], po_headers)
    write_csv("po_lines.csv", ["PO_LINE_ID", "PO_HEADER_ID", "LINE_NUMBER", "ITEM_ID", "ORDERED_QUANTITY", "UOM_CODE", "UNIT_PRICE", "NEED_BY_DATE"], po_lines)
    write_csv("blanket_prices.csv", ["BLANKET_PRICE_ID", "SUPPLIER_ID", "SUPPLIER_SITE_ID", "ITEM_ID", "UOM_CODE", "CURRENCY_CODE", "UNIT_PRICE", "EFFECTIVE_START_DATE", "EFFECTIVE_END_DATE"], blanket_prices)
    write_csv("receipts.csv", ["RECEIPT_ID", "PO_LINE_ID", "RECEIPT_NUMBER", "RECEIPT_DATE", "RECEIVED_QUANTITY", "REJECTED_QUANTITY", "RETURNED_QUANTITY", "RECEIPT_STATUS"], receipts)
    write_csv("invoice_lines.csv", ["INVOICE_LINE_ID", "PO_LINE_ID", "INVOICE_NUMBER", "INVOICE_DATE", "INVOICED_QUANTITY", "INVOICE_UNIT_PRICE", "MATCH_STATUS"], invoice_lines)
    write_csv("expected_demo_cases.csv", ["CASE_ID", "PO_NUMBER", "LINE_NUMBER", "SCENARIO", "EXPECTED_PRICE_SIGNAL", "EXPECTED_RECEIPT_SIGNAL", "EXPECTED_INVOICE_SIGNAL", "EXPECTED_REVIEW_OUTCOME"], expected_cases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
