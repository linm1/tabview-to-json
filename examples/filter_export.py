#!/usr/bin/env python3
"""
Example: Python filter pipeline using extract.py as a library pattern.

Demonstrates how to:
1. Run extract.py as a subprocess and get JSON output
2. Post-process the records in Python
3. Chain multiple filter steps
4. Pass the result to a next task (print, save, or pass to another function)

Run:
    python filter_export.py data.xlsx ADSL
    python filter_export.py data.csv
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent.parent  # skill root
EXTRACT = SCRIPT_DIR / "extract.py"


def extract_records(
    file: str | Path,
    sheet: str | None = None,
    where: str | None = None,
    cols: list[str] | None = None,
) -> list[dict]:
    """
    Run extract.py and return parsed records.

    Parameters
    ----------
    file:   Path to .csv or .xlsx
    sheet:  Sheet name or 0-based index (xlsx only)
    where:  Python boolean filter expression (column names as variables)
    cols:   Keep only these columns
    """
    cmd = [sys.executable, str(EXTRACT), str(file), "--indent", "0"]
    if sheet is not None:
        cmd += ["--sheet", sheet]
    if where is not None:
        cmd += ["--where", where]
    if cols:
        cmd += ["--cols"] + cols

    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def cast_numeric(records: list[dict], cols: list[str]) -> list[dict]:
    """Convert specified columns from string to float (None if blank)."""
    out = []
    for row in records:
        new_row = dict(row)
        for col in cols:
            val = row.get(col, "")
            new_row[col] = float(val) if val else None
        out.append(new_row)
    return out


# ---------------------------------------------------------------------------
# Demo pipeline
# ---------------------------------------------------------------------------

def main() -> None:
    file = sys.argv[1] if len(sys.argv) > 1 else "data.xlsx"
    sheet = sys.argv[2] if len(sys.argv) > 2 else None

    print(f"[pipeline] Loading: {file}" + (f" sheet={sheet}" if sheet else ""))

    # Step 1: Extract with server-side filter
    records = extract_records(
        file=file,
        sheet=sheet,
        where="int(AGE or 0) >= 18 and SEX != ''",  # adult subjects with known sex
        cols=["USUBJID", "AGE", "SEX", "RACE", "ARM"],
    )
    print(f"[pipeline] After extract: {len(records)} records")

    # Step 2: Cast numeric columns
    records = cast_numeric(records, cols=["AGE"])
    print(f"[pipeline] Columns: {list(records[0].keys()) if records else []}")

    # Step 3: Python-side sub-filter (example: age 18-65 only)
    records = [r for r in records if r["AGE"] is not None and 18 <= r["AGE"] <= 65]
    print(f"[pipeline] After age 18-65 filter: {len(records)} records")

    # Step 4: Group by ARM
    from collections import Counter
    arm_counts = Counter(r["ARM"] for r in records)
    print("[pipeline] By ARM:")
    for arm, count in sorted(arm_counts.items()):
        print(f"  {arm}: {count}")

    # Step 5: Write output
    out_path = Path("pipeline_output.json")
    out_path.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"[pipeline] Written: {out_path} ({len(records)} records)")

    # Step 6: Return for next task (in a real agent, return this value)
    return records


if __name__ == "__main__":
    main()
