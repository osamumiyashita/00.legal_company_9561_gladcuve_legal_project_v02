# -*- coding: utf-8 -*-
"""OT05: Populate HTML template with DuckDB data.

Queries latest rows from DuckDB and generates the final HTML output.
Supports temporal queries for historical version display.
"""

import html
from datetime import datetime, timezone, timedelta
from pathlib import Path

import duckdb

from ot01_import_excel import DB_PATH, PROJECT_ROOT

TEMPLATE_PATH = PROJECT_ROOT / ".config" / "templates" / "base.html"
CSS_DIR = PROJECT_ROOT / ".config" / "css"
JS_DIR = PROJECT_ROOT / ".config" / "js"
OUTPUT_PATH = PROJECT_ROOT / "output.html"

JST = timezone(timedelta(hours=9))

STATUS_MAP = {
    "未着手": ("status-not-started", "未着手"),
    "準備中": ("status-in-progress", "準備中"),
    "進行中": ("status-in-progress", "進行中"),
    "完了": ("status-done", "完了"),
}


def _escape(val: str | None) -> str:
    """HTML-escape a value, handling None."""
    if val is None or val == "None" or val == "":
        return ""
    return html.escape(str(val))


def _status_badge(val: str | None) -> str:
    """Render a status value as a styled badge."""
    val_str = str(val or "").strip()
    css_class, label = STATUS_MAP.get(val_str, ("", val_str))
    if css_class:
        return f'<span class="status-badge {css_class}">{_escape(label)}</span>'
    return _escape(val_str)


def _format_timestamp(ts_ns: int) -> str:
    """Convert nanosecond timestamp to readable JST string."""
    dt = datetime.fromtimestamp(ts_ns / 1e9, tz=JST)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _query_latest_rows(
    con: duckdb.DuckDBPyConnection, table: str, columns: list[str],
    timestamp: int | None = None,
) -> list[dict]:
    """Query the latest version of each row.

    If timestamp is provided, returns the state as of that timestamp.
    """
    ts_filter = f"AND timestamp <= {timestamp}" if timestamp else ""

    result = con.execute(f"""
        WITH ranked AS (
            SELECT *,
                ROW_NUMBER() OVER (
                    PARTITION BY row_hash
                    ORDER BY timestamp DESC
                ) as rn
            FROM {table}
            WHERE 1=1 {ts_filter}
        )
        SELECT {', '.join(columns)}, sort_order, is_deleted
        FROM ranked
        WHERE rn = 1 AND is_deleted = FALSE
        ORDER BY sort_order ASC
    """).fetchall()

    col_names = columns + ["sort_order", "is_deleted"]
    return [dict(zip(col_names, row)) for row in result]


def _build_contract_table(rows: list[dict]) -> str:
    """Build the contract summary HTML table."""
    lines = [
        "<table>",
        "  <thead><tr><th>項目</th><th>内容</th><th>備考</th></tr></thead>",
        "  <tbody>",
    ]
    for row in rows:
        item = _escape(row.get("item"))
        content = _escape(row.get("content"))
        note = _escape(row.get("note"))

        # Style section headers differently
        if item and not content:
            lines.append(
                f'    <tr><td colspan="3" style="font-weight:bold;background:#edf2f7;">'
                f"{item}</td></tr>"
            )
        else:
            lines.append(
                f"    <tr><td>{item}</td><td>{content}</td><td>{note}</td></tr>"
            )

    lines.extend(["  </tbody>", "</table>"])
    return "\n".join(lines)


def _build_schedule_table(rows: list[dict]) -> str:
    """Build the schedule HTML table."""
    lines = [
        "<table>",
        "  <thead><tr>"
        "<th>四半期</th><th>決算期間</th><th>レポート作成予定</th><th>ステータス</th>"
        "</tr></thead>",
        "  <tbody>",
    ]
    for row in rows:
        lines.append(
            f"    <tr>"
            f"<td>{_escape(row.get('quarter'))}</td>"
            f"<td>{_escape(row.get('fiscal_period'))}</td>"
            f"<td>{_escape(row.get('report_schedule'))}</td>"
            f"<td>{_status_badge(row.get('status'))}</td>"
            f"</tr>"
        )
    lines.extend(["  </tbody>", "</table>"])
    return "\n".join(lines)


def _build_todo_table(rows: list[dict]) -> str:
    """Build the TODO HTML table."""
    lines = [
        "<table>",
        "  <thead><tr>"
        "<th>No.</th><th>タスク</th><th>期限</th><th>ステータス</th><th>担当</th>"
        "</tr></thead>",
        "  <tbody>",
    ]
    # Sort by No. field
    sorted_rows = sorted(rows, key=lambda r: str(r.get("no", "0")))
    for row in sorted_rows:
        lines.append(
            f"    <tr>"
            f"<td>{_escape(row.get('no'))}</td>"
            f"<td>{_escape(row.get('task'))}</td>"
            f"<td>{_escape(row.get('deadline'))}</td>"
            f"<td>{_status_badge(row.get('status'))}</td>"
            f"<td>{_escape(row.get('assignee'))}</td>"
            f"</tr>"
        )
    lines.extend(["  </tbody>", "</table>"])
    return "\n".join(lines)


def _get_timestamps(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Get all import timestamps from metadata."""
    result = con.execute("""
        SELECT timestamp, import_type, rows_imported
        FROM import_metadata
        ORDER BY timestamp DESC
    """).fetchall()
    return [
        {
            "timestamp": r[0],
            "type": r[1],
            "rows": r[2],
            "label": _format_timestamp(r[0]),
        }
        for r in result
    ]


def _build_timestamp_options(timestamps: list[dict]) -> str:
    """Build <option> elements for timestamp selector."""
    options = []
    for ts in timestamps:
        label = f"{ts['label']} ({ts['type']}, {ts['rows']}行)"
        options.append(f'<option value="{ts["timestamp"]}">{_escape(label)}</option>')
    return "\n                ".join(options)


def populate_html(timestamp: int | None = None) -> str:
    """Generate complete HTML from DuckDB data.

    Args:
        timestamp: If provided, shows data as of this nanosecond timestamp.
                   If None, shows the latest version.

    Returns:
        The generated HTML string.
    """
    con = duckdb.connect(str(DB_PATH), read_only=True)

    # Query data
    contract_rows = _query_latest_rows(
        con, "contract_summary", ["item", "content", "note"], timestamp
    )
    schedule_rows = _query_latest_rows(
        con, "schedule", ["quarter", "fiscal_period", "report_schedule", "status"],
        timestamp,
    )
    todo_rows = _query_latest_rows(
        con, "todo", ["no", "task", "deadline", "status", "assignee"], timestamp
    )

    # Get timestamps for version selector
    all_timestamps = _get_timestamps(con)
    con.close()

    # Build HTML tables
    contract_html = _build_contract_table(contract_rows)
    schedule_html = _build_schedule_table(schedule_rows)
    todo_html = _build_todo_table(todo_rows)

    # Read template and assets
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    main_css = (CSS_DIR / "main.css").read_text(encoding="utf-8")
    button_css = (CSS_DIR / "button.css").read_text(encoding="utf-8")
    timestamp_css = (CSS_DIR / "timestamp.css").read_text(encoding="utf-8")
    app_js = (JS_DIR / "app.js").read_text(encoding="utf-8")

    # Version info
    if timestamp:
        version_info = f"表示中: {_format_timestamp(timestamp)}"
    else:
        version_info = "最新版"
        if all_timestamps:
            version_info += f" ({all_timestamps[0]['label']})"

    now_str = datetime.now(tz=JST).strftime("%Y-%m-%d %H:%M")
    meta_info = f"生成日時: {now_str}"

    # Replace placeholders
    output = template
    output = output.replace("{{MAIN_CSS}}", main_css)
    output = output.replace("{{BUTTON_CSS}}", button_css)
    output = output.replace("{{TIMESTAMP_CSS}}", timestamp_css)
    output = output.replace("{{APP_JS}}", app_js)
    output = output.replace("{{CONTRACT_TABLE}}", contract_html)
    output = output.replace("{{SCHEDULE_TABLE}}", schedule_html)
    output = output.replace("{{TODO_TABLE}}", todo_html)
    output = output.replace("{{TIMESTAMP_OPTIONS}}", _build_timestamp_options(all_timestamps))
    output = output.replace("{{VERSION_INFO}}", _escape(version_info))
    output = output.replace("{{META_INFO}}", _escape(meta_info))

    return output


def generate_output(timestamp: int | None = None) -> Path:
    """Generate and write output.html to project root."""
    html_content = populate_html(timestamp)
    OUTPUT_PATH.write_text(html_content, encoding="utf-8")
    return OUTPUT_PATH


if __name__ == "__main__":
    path = generate_output()
    print(f"Generated: {path}")
