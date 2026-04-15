#!/usr/bin/env bash
# Example: CSV → JSON (all rows, all columns)
# Works on macOS/Linux. On Windows use Git Bash or WSL.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXTRACT="$SCRIPT_DIR/extract.py"

INPUT="${1:-data.csv}"
OUTPUT="${2:-records.json}"

echo "[example] Extracting: $INPUT → $OUTPUT"
python3 "$EXTRACT" "$INPUT" --out "$OUTPUT"
echo "[example] Done. Rows: $(python3 -c "import json; d=json.load(open('$OUTPUT')); print(len(d))")"
