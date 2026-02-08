# -*- coding: utf-8 -*-
"""Pipeline orchestrator for GladCube Legal Excel-to-HTML system.

Usage:
    python pipeline.py --init    # First-time import + HTML generation
    python pipeline.py --update  # Re-import with change tracking + regenerate HTML
"""

import argparse
import sys
from pathlib import Path

# Add scripts dir to path for sibling imports
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ot01_import_excel import DB_PATH, PROJECT_ROOT, import_excel
from ot02_01_update_compare import update_from_excel
from ot05_populate_html import generate_output


def run_init() -> None:
    """Initial pipeline: import Excel + generate HTML."""
    print("=" * 50)
    print("GladCube Legal Pipeline - Initial Import")
    print("=" * 50)

    # Check if DB already exists
    if DB_PATH.exists():
        print(f"Warning: Database already exists at {DB_PATH}")
        print("Use --update for incremental updates.")
        print("Proceeding with fresh import (will append to existing data)...")

    # Step 1: Import Excel
    print("\n[1/2] Importing Excel to DuckDB...")
    result = import_excel()
    print(f"  Excel: {result['excel_file']}")
    for table, count in result["stats"].items():
        print(f"  {table}: {count} rows")

    # Step 2: Generate HTML
    print("\n[2/2] Generating HTML output...")
    output_path = generate_output()
    print(f"  Output: {output_path}")

    print("\n" + "=" * 50)
    print("Pipeline complete!")
    print(f"Open output.html or run start_server.bat")


def run_update() -> dict:
    """Update pipeline: compare + re-import + regenerate HTML.

    Returns change statistics dict for API use.
    """
    print("=" * 50)
    print("GladCube Legal Pipeline - Update")
    print("=" * 50)

    if not DB_PATH.exists():
        print("Error: Database not found. Run --init first.")
        return {"success": False, "error": "Database not initialized"}

    # Step 1: Compare and update
    print("\n[1/2] Comparing Excel with database...")
    result = update_from_excel()
    changes = result["changes"]
    print(f"  New: {changes['new']}, Updated: {changes['updated']}, "
          f"Deleted: {changes['deleted']}, Unchanged: {changes['unchanged']}")

    # Step 2: Regenerate HTML (always, even if no changes)
    print("\n[2/2] Regenerating HTML output...")
    output_path = generate_output()
    print(f"  Output: {output_path}")

    print("\n" + "=" * 50)
    if result["has_changes"]:
        print("Update complete - changes detected and applied.")
    else:
        print("Update complete - no changes found.")

    return {
        "success": True,
        "has_changes": result["has_changes"],
        "changes": changes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="GladCube Legal Pipeline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--init", action="store_true", help="Initial import")
    group.add_argument("--update", action="store_true", help="Incremental update")

    args = parser.parse_args()

    if args.init:
        run_init()
    elif args.update:
        run_update()


if __name__ == "__main__":
    main()
