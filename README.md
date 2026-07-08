# AIDP EBS Supply Chain Demo — Oracle Ingestion

This repository creates and loads a synthetic, EBS-shaped procurement dataset for the Oracle AI Data Platform custom-agent tutorial.

It is intentionally separate from the Spark transformation repository. This repository owns only the demo Oracle source: table DDL, deterministic CSV fixtures, loading, wallet-safe connection handling, and validation.

## Safety boundary

- Use a new, dedicated Oracle schema such as `AIDP_SC_DEMO`.
- Never run these scripts as `SYS`, `SYSTEM`, `APPS`, `APPLSYS`, `AP`, `PO`, `AR`, `INV`, or another EBS application owner.
- The DDL creates only tables whose names start with `AIDP_SC_`.
- The loader inserts missing primary keys; it does not delete, truncate, or update existing rows.
- All data is synthetic.
- Wallets, passwords, private keys, and `.env` files are excluded from Git.

## Repository layout

```text
.
├── README.md
├── .env.example
├── data/
│   ├── suppliers.csv
│   ├── supplier_sites.csv
│   ├── item_categories.csv
│   ├── items.csv
│   ├── po_headers.csv
│   ├── po_lines.csv
│   ├── blanket_prices.csv
│   ├── receipts.csv
│   ├── invoice_lines.csv
│   └── expected_demo_cases.csv
├── generator/
│   └── generate_demo_data.py
├── sql/
│   └── create_demo_source_tables.sql
├── loader/
│   ├── apply_schema.py
│   ├── load_csv_to_oracle.py
│   ├── oracle_connection.py
│   └── test_connection.py
├── validation/
│   └── validate_demo_data.py
└── wallet/
    └── README.md
```

## Prerequisites

- Python 3.11 or newer
- An Oracle Database or Autonomous Database that you control
- Credentials for a dedicated demo schema
- Network access to that database
- An Autonomous Database wallet ZIP when wallet-based connectivity is required

## 1. Clone and prepare Python

```bash
git clone <PUBLIC_INGESTION_REPOSITORY_URL>
cd aidp-ebs-supply-chain-ingestion

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On Windows, activate the virtual environment with the appropriate `Scripts` command for PowerShell or Command Prompt.

## 2. Configure the Oracle connection

```bash
cp .env.example .env
```

Edit `.env` with the demo-schema connection values.

For an Autonomous Database wallet, copy the downloaded ZIP into `wallet/` and set `ORACLE_WALLET_ZIP` to its relative path. Do not unzip or commit the wallet. The connection helper extracts it into a temporary directory for the duration of the process and removes that directory afterward.

## 3. Test connectivity

```bash
.venv/bin/python loader/test_connection.py --env-file .env
```

The command prints non-secret session metadata only.

## 4. Validate or regenerate the CSV fixtures

The repository includes deterministic fixtures. Validate them before loading:

```bash
.venv/bin/python validation/validate_demo_data.py
```

To regenerate the same dataset:

```bash
.venv/bin/python generator/generate_demo_data.py
```

## 5. Create the demo tables

Review `sql/create_demo_source_tables.sql`, then run it through the safe Python wrapper:

```bash
.venv/bin/python loader/apply_schema.py --env-file .env
```

The wrapper refuses known EBS and administrative schemas and requires `DEMO_LOAD_CONFIRM=YES`.

## 6. Preview and load the CSV files

Preview the load plan without connecting:

```bash
.venv/bin/python loader/load_csv_to_oracle.py --dry-run
```

Load missing rows:

```bash
.venv/bin/python loader/load_csv_to_oracle.py --env-file .env
```

The load is restartable. Existing primary keys are left unchanged.

## 7. Validate the Oracle source

```bash
.venv/bin/python validation/validate_demo_data.py --oracle --env-file .env
```

After this succeeds, create a separate read-only catalog user or role with `SELECT` only on the nine `AIDP_SC_` source tables. Use that least-privilege identity when creating the AIDP external catalog.

## Demo scenarios

`data/expected_demo_cases.csv` lists the deterministic PO lines used later to test the custom tools and supervisor. Cases include normal pricing, price and blanket exceptions, receipt rejection, invoice mismatch, missing evidence, UOM mismatch, and currency mismatch.

The expected outcomes are review classifications, not automated transaction decisions.
