# -*- coding: utf-8 -*-
"""OT02.01: Change tracking - compare Excel vs DuckDB and append changes.

Compares current Excel data against latest DuckDB snapshot.
Only appends new/changed rows. Marks deleted rows with tombstones.
"""

import hashlib
import time
import uuid
from pathlib import Path

import duckdb

from ot01_import_excel import (
    DB_PATH,
    PROJECT_ROOT,
    SHEET_CONFIG,
    _compute_row_hash,
    _read_sheet,
    _safe_open_workbook,
    cleanup_temp,
)


def _get_latest_rows(con: duckdb.DuckDBPyConnection, table: str) -> dict[str, dict]:
    """Get the latest version of each row (by row_hash) from the table.

    Returns dict mapping row_hash -> {columns...}
    """
    result = con.execute(f"""
        WITH ranked AS (
            SELECT *,
                ROW_NUMBER() OVER (PARTITION BY row_hash ORDER BY timestamp DESC) as rn
            FROM {table}
        )
        SELECT * FROM ranked WHERE rn = 1
    """).fetchall()

    columns = [desc[0] for desc in con.description]
    rows = {}
    for row in result:
        row_dict = dict(zip(columns, row))
        if not row_dict.get("is_deleted", False):
            rows[row_dict["row_hash"]] = row_dict
    return rows


def _compute_content_hash(row_data: dict, columns: list[str]) -> str:
    """Hash all column values to detect content changes."""
    content = "|".join(str(row_data.get(c, "") or "") for c in columns)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def update_from_excel(excel_path: Path | None = None) -> dict:
    """Compare Excel with DuckDB and append only changes.

    Returns dict with change statistics.
    """
    if excel_path is None:
        candidates = list(PROJECT_ROOT.glob("*.xlsm"))
        if not candidates:
            raise FileNotFoundError("No .xlsm file found in project root")
        excel_path = candidates[0]

    wb, temp_path = _safe_open_workbook(excel_path)
    timestamp_ns = time.time_ns()

    con = duckdb.connect(str(DB_PATH))
    changes = {"new": 0, "updated": 0, "deleted": 0, "unchanged": 0}

    for sheet_name, config in SHEET_CONFIG.items():
        table = config["table"]
        columns = config["columns"]
        hash_field = config["hash_field"]

        existing_rows = _get_latest_rows(con, table)
        excel_rows = _read_sheet(wb, sheet_name, config)

        seen_hashes = set()

        for idx, row_data in enumerate(excel_rows):
            key_val = row_data.get(hash_field, "")
            row_hash = _compute_row_hash(key_val)
            seen_hashes.add(row_hash)

            content_hash = _compute_content_hash(row_data, columns)

            if row_hash in existing_rows:
                # Check if content changed
                old_content = _compute_content_hash(existing_rows[row_hash], columns)
                if content_hash == old_content:
                    changes["unchanged"] += 1
                    continue
                changes["updated"] += 1
            else:
                changes["new"] += 1

            # Insert new version
            row_id = str(uuid.uuid4())
            col_names = ", ".join(columns)
            placeholders = ", ".join(["?"] * len(columns))
            values = [str(row_data.get(c, "") or "") for c in columns]

            con.execute(
                f"INSERT INTO {table} (row_id, timestamp, row_hash, sort_order, {col_names}, is_deleted) "
                f"VALUES (?, ?, ?, ?, {placeholders}, FALSE)",
                [row_id, timestamp_ns, row_hash, idx, *values],
            )

        # Detect deletions: rows in DB but not in Excel
        for row_hash in existing_rows:
            if row_hash not in seen_hashes:
                row_id = str(uuid.uuid4())
                col_names = ", ".join(columns)
                placeholders = ", ".join(["?"] * len(columns))
                old_sort = existing_rows[row_hash].get("sort_order", 999)
                old_values = [
                    str(existing_rows[row_hash].get(c, "") or "") for c in columns
                ]

                con.execute(
                    f"INSERT INTO {table} (row_id, timestamp, row_hash, sort_order, {col_names}, is_deleted) "
                    f"VALUES (?, ?, ?, ?, {placeholders}, TRUE)",
                    [row_id, timestamp_ns, row_hash, old_sort, *old_values],
                )
                changes["deleted"] += 1

    # Record metadata
    total_changes = changes["new"] + changes["updated"] + changes["deleted"]
    con.execute(
        "INSERT INTO import_metadata VALUES (?, ?, ?, ?, ?)",
        [str(uuid.uuid4()), timestamp_ns, str(excel_path.name), total_changes, "update"],
    )

    con.close()
    wb.close()
    cleanup_temp(temp_path)

    return {
        "timestamp": timestamp_ns,
        "changes": changes,
        "has_changes": total_changes > 0,
    }


if __name__ == "__main__":
    result = update_from_excel()
    print(f"Update complete: {result}")
