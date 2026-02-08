# -*- coding: utf-8 -*-
"""OT01: Excel → DuckDB initial importer.

Reads 3 sheets from the GladCube legal Excel file and creates
append-only DuckDB tables with UUID + nanosecond timestamps.
"""

import hashlib
import shutil
import tempfile
import time
import uuid
from pathlib import Path

import duckdb
import openpyxl

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = PROJECT_ROOT / ".config" / "db" / "gladcube_legal.duckdb"

SHEET_CONFIG = {
    "契約概要": {
        "table": "contract_summary",
        "header_row": 5,
        "columns": ["item", "content", "note"],
        "col_range": (2, 4),  # B=2, D=4
        "hash_field": "item",
    },
    "スケジュール": {
        "table": "schedule",
        "header_row": 4,
        "columns": ["quarter", "fiscal_period", "report_schedule", "status"],
        "col_range": (2, 5),  # B=2, E=5
        "hash_field": "quarter",
    },
    "TODO": {
        "table": "todo",
        "header_row": 4,
        "columns": ["no", "task", "deadline", "status", "assignee"],
        "col_range": (2, 6),  # B=2, F=6
        "hash_field": "no",
    },
}


def _compute_row_hash(key_value: str) -> str:
    """SHA256 hash of the key field for row identity tracking."""
    return hashlib.sha256(str(key_value).encode("utf-8")).hexdigest()[:16]


def _safe_open_workbook(excel_path: Path) -> tuple[openpyxl.Workbook, Path | None]:
    """Open Excel workbook, copying to temp file if locked by another process.

    Handles [Errno 13] Permission denied when Excel has the file open.

    Returns:
        (workbook, temp_path) — temp_path is None if direct open succeeded.
        Caller MUST call cleanup_temp(temp_path) after wb.close().
    """
    try:
        return openpyxl.load_workbook(str(excel_path), data_only=True), None
    except PermissionError:
        # File is locked (likely open in Excel) — copy to temp and read
        suffix = excel_path.suffix
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp_path = Path(tmp.name)
        shutil.copy2(str(excel_path), str(tmp_path))
        wb = openpyxl.load_workbook(str(tmp_path), data_only=True)
        return wb, tmp_path


def cleanup_temp(temp_path: Path | None) -> None:
    """Delete temporary file if it exists."""
    if temp_path is not None:
        temp_path.unlink(missing_ok=True)


def _read_sheet(wb: openpyxl.Workbook, sheet_name: str, config: dict) -> list[dict]:
    """Read rows from a sheet, skipping header and empty rows."""
    ws = wb[sheet_name]
    header_row = config["header_row"]
    col_start, col_end = config["col_range"]
    columns = config["columns"]
    rows = []

    for row in ws.iter_rows(
        min_row=header_row + 1,
        max_row=ws.max_row,
        min_col=col_start,
        max_col=col_end,
        values_only=True,
    ):
        values = list(row)
        # Skip fully empty rows
        if all(v is None for v in values):
            continue
        # Pad if fewer columns than expected
        while len(values) < len(columns):
            values.append(None)

        row_dict = dict(zip(columns, values))
        rows.append(row_dict)

    return rows


def _create_tables(con: duckdb.DuckDBPyConnection) -> None:
    """Create all tables if they don't exist."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS contract_summary (
            row_id VARCHAR PRIMARY KEY,
            timestamp BIGINT NOT NULL,
            row_hash VARCHAR NOT NULL,
            sort_order INTEGER NOT NULL,
            item VARCHAR,
            content VARCHAR,
            note VARCHAR,
            is_deleted BOOLEAN DEFAULT FALSE
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS schedule (
            row_id VARCHAR PRIMARY KEY,
            timestamp BIGINT NOT NULL,
            row_hash VARCHAR NOT NULL,
            sort_order INTEGER NOT NULL,
            quarter VARCHAR,
            fiscal_period VARCHAR,
            report_schedule VARCHAR,
            status VARCHAR,
            is_deleted BOOLEAN DEFAULT FALSE
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS todo (
            row_id VARCHAR PRIMARY KEY,
            timestamp BIGINT NOT NULL,
            row_hash VARCHAR NOT NULL,
            sort_order INTEGER NOT NULL,
            no VARCHAR,
            task VARCHAR,
            deadline VARCHAR,
            status VARCHAR,
            assignee VARCHAR,
            is_deleted BOOLEAN DEFAULT FALSE
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS import_metadata (
            import_id VARCHAR PRIMARY KEY,
            timestamp BIGINT NOT NULL,
            excel_file VARCHAR,
            rows_imported INTEGER,
            import_type VARCHAR
        )
    """)


def import_excel(excel_path: Path | None = None) -> dict:
    """Import all sheets from Excel into DuckDB.

    Returns dict with import statistics.
    """
    if excel_path is None:
        # Find the Excel file in project root
        candidates = list(PROJECT_ROOT.glob("*.xlsm"))
        if not candidates:
            raise FileNotFoundError("No .xlsm file found in project root")
        excel_path = candidates[0]

    wb, temp_path = _safe_open_workbook(excel_path)
    timestamp_ns = time.time_ns()

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    _create_tables(con)

    stats = {}

    for sheet_name, config in SHEET_CONFIG.items():
        table = config["table"]
        columns = config["columns"]
        hash_field = config["hash_field"]
        rows = _read_sheet(wb, sheet_name, config)

        count = 0
        for idx, row_data in enumerate(rows):
            key_val = row_data.get(hash_field, "")
            row_hash = _compute_row_hash(key_val)
            row_id = str(uuid.uuid4())

            col_names = ", ".join(columns)
            placeholders = ", ".join(["?"] * len(columns))
            values = [str(row_data.get(c, "") or "") for c in columns]

            con.execute(
                f"INSERT INTO {table} (row_id, timestamp, row_hash, sort_order, {col_names}, is_deleted) "
                f"VALUES (?, ?, ?, ?, {placeholders}, FALSE)",
                [row_id, timestamp_ns, row_hash, idx, *values],
            )
            count += 1

        stats[table] = count

    # Record metadata
    total_rows = sum(stats.values())
    con.execute(
        "INSERT INTO import_metadata VALUES (?, ?, ?, ?, ?)",
        [str(uuid.uuid4()), timestamp_ns, str(excel_path.name), total_rows, "init"],
    )

    con.close()
    wb.close()
    cleanup_temp(temp_path)

    return {
        "timestamp": timestamp_ns,
        "excel_file": str(excel_path.name),
        "stats": stats,
    }


if __name__ == "__main__":
    result = import_excel()
    print(f"Import complete: {result}")
