#!/usr/bin/env bash
# Example: xlsx multi-sheet → one JSON file per sheet
# Starts server once, fetches /data, splits by sheet, writes separate JSON files.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CSVSELJSON="$SCRIPT_DIR/csvseljson.py"

INPUT="${1:?Usage: xlsx_multisheet.sh <file.xlsx> [output_dir]}"
OUTDIR="${2:-.}"

mkdir -p "$OUTDIR"

# Pick a free port
PORT=$(python3 -c "import socket; s=socket.socket(); s.bind(('',0)); print(s.getsockname()[1]); s.close()")

echo "[example] Starting server on port $PORT..."
python3 "$CSVSELJSON" view "$INPUT" --port "$PORT" --no-open &
SERVER_PID=$!

# Wait for server
for i in $(seq 1 30); do
    if curl -sf "http://127.0.0.1:$PORT/data" > /dev/null 2>&1; then
        echo "[example] Server ready"
        break
    fi
    sleep 0.3
done

# Fetch and split by sheet
python3 - <<PYEOF
import json, urllib.request, pathlib, sys

port = $PORT
outdir = pathlib.Path("$OUTDIR")

with urllib.request.urlopen(f"http://127.0.0.1:{port}/data") as r:
    payload = json.loads(r.read())

sheets = payload.get("sheets") or [""]
data = payload["data"]

if sheets == [""]:
    # CSV input — single dataset
    out = outdir / "records.json"
    out.write_text(json.dumps(data[""], indent=2), encoding="utf-8")
    print(f"[example] CSV: {len(data[''])} rows → {out}")
else:
    for sheet in sheets:
        rows = data[sheet]
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in sheet)
        out = outdir / f"{safe_name}.json"
        out.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(f"[example] Sheet '{sheet}': {len(rows)} rows → {out}")
PYEOF

kill $SERVER_PID 2>/dev/null || true
echo "[example] Done"
