# -*- coding: utf-8 -*-
"""Flask server for GladCube Legal display system.

Routes:
    GET  /                  - Serve latest HTML
    POST /api/update        - Re-import Excel and regenerate
    GET  /api/timestamps    - List available versions
    GET  /api/view          - View historical version (?timestamp=...)
"""

import sys
from pathlib import Path

# Add scripts dir to path for sibling imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask, jsonify, request

from ot01_import_excel import PROJECT_ROOT
from ot05_populate_html import populate_html
from pipeline import run_update

app = Flask(__name__, static_folder=None)

OUTPUT_PATH = PROJECT_ROOT / "output.html"


@app.route("/")
def index():
    """Serve the latest HTML output."""
    if not OUTPUT_PATH.exists():
        return "<h1>output.html not found. Run pipeline --init first.</h1>", 404
    return OUTPUT_PATH.read_text(encoding="utf-8")


@app.route("/api/update", methods=["POST"])
def api_update():
    """Re-import Excel data and regenerate HTML."""
    try:
        result = run_update()
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/timestamps")
def api_timestamps():
    """List all available import timestamps."""
    import duckdb
    from ot01_import_excel import DB_PATH
    from ot05_populate_html import _format_timestamp

    if not DB_PATH.exists():
        return jsonify({"timestamps": []})

    con = duckdb.connect(str(DB_PATH), read_only=True)
    result = con.execute("""
        SELECT timestamp, import_type, rows_imported
        FROM import_metadata
        ORDER BY timestamp DESC
    """).fetchall()
    con.close()

    timestamps = [
        {
            "timestamp": r[0],
            "type": r[1],
            "rows": r[2],
            "label": _format_timestamp(r[0]),
        }
        for r in result
    ]
    return jsonify({"timestamps": timestamps})


@app.route("/api/view")
def api_view():
    """View data as of a specific timestamp."""
    timestamp_str = request.args.get("timestamp")
    if not timestamp_str:
        return "timestamp parameter required", 400

    try:
        timestamp = int(timestamp_str)
    except ValueError:
        return "Invalid timestamp", 400

    try:
        html_content = populate_html(timestamp=timestamp)
        return html_content
    except Exception as e:
        return f"Error: {e}", 500


def main():
    print("=" * 50)
    print("GladCube Legal Server")
    print(f"URL: http://localhost:8561")
    print("=" * 50)
    app.run(host="127.0.0.1", port=8561, debug=False)


if __name__ == "__main__":
    main()
