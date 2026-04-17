# tabview-to-json — Universal Agent Instructions

> Compatible with: Claude Code, GitHub Copilot Chat, Codex CLI, Antigravity, Cursor, any LLM agent with shell tool access.

## What This Package Does

Reads any `.csv` or `.xlsx` file, plus `.xlsm` on Windows with Excel installed, optionally filters rows, and outputs a JSON array.
Two modes:
1. **Headless** (recommended) — `extract.py` wraps the server automatically. No browser needed.
2. **Browser** — start viewer manually, interact in browser, export via UI or DevTools.

Both modes require only Python 3.8+. `.xlsm` additionally requires Windows PowerShell and Excel COM. Zero pip installs.
Header auto-detection works best on wider or visually dense header rows. For narrower 3-4 column tables with preamble rows, use the explicit `--raw-top` → `--header-row` workflow below.

---

## Files in This Package

| File | Purpose |
|---|---|
| `scripts/csvseljson.py` | Core script — viewer server + CSV→JSON converter |
| `scripts/extract.py` | Headless CLI — start server, fetch data, filter, write JSON |
| `agent.md` | This file — agent instructions |
| `SKILL.md` | Claude Code skill descriptor |
| `reference/filter-syntax.md` | WHERE / Python filter expression reference |
| `reference/api-contract.md` | `/data` HTTP endpoint spec |
| `reference/error-playbook.md` | Error → fix lookup table |
| `examples/basic.sh` | CSV → JSON example |
| `examples/xlsx_multisheet.sh` | xlsx all sheets example |
| `examples/filter_export.py` | Python filter pipeline example |

---

## Quickstart (Any Agent)

### Headless extraction (no browser)

Prefer headless extraction for agent workflows. Only open the browser viewer when the user explicitly asks to inspect the table visually.
On Windows in this workspace, substitute `python` for `python3` in the shell examples below.

```bash
# CSV — all rows
python3 scripts/extract.py data.csv --out records.json

# xlsx — first sheet, all rows
python3 scripts/extract.py data.xlsx --out records.json

# xlsx/xlsm — named sheet, filter, select columns
python3 scripts/extract.py study.xlsx \
  --sheet ADSL \
  --where "int(AGE or 0) > 50 and SEX == 'F'" \
  --cols USUBJID AGE SEX ARM \
  --out adsl_filtered.json
```

### Open viewer after extraction

```bash
# Extract + open viewer (blocks until Ctrl+C)
python3 scripts/extract.py data.xlsx --out result.json --view

# Open an already-extracted JSON file
python3 scripts/csvseljson.py view result.json
```

### Browser-based (with Chrome DevTools MCP)

```bash
# 1. Start server (background)
python3 scripts/csvseljson.py view data.xlsx --port 8765 --no-open &

# 2. Interact via DevTools or browser, then fetch result
curl -s http://127.0.0.1:8765/data | python3 -c "
import json,sys; d=json.load(sys.stdin)
sheet=list(d['data'].keys())[0]
print(json.dumps(d['data'][sheet], indent=2))
" > records.json

# 3. Stop server
kill %1
```

---

## Agent Decision Tree

```
User wants tabular data as JSON
│
├─ Has filter condition?
│   ├─ Simple or SAS-like: use extract.py --where
│   └─ Visual/manual filtering requested: start browser viewer,
│      fill filter input, then fetch /data
│
├─ File type?
│   ├─ .csv  → extract.py directly
│   ├─ .xlsx → extract.py (headless) or viewer (visual)
│   ├─ .xlsm → extract.py on Windows with Excel installed
│   └─ .xls  → STOP: not supported. Ask user to save as .xlsx
│
└─ Output needed?
    ├─ File: --out path.json
    └─ Pipe to next step: stdout (omit --out)
```

---

## Integration Patterns

### Pattern 1: Extract then process (agent pipeline)

```python
import subprocess, json

result = subprocess.run(
    ["python3", "scripts/extract.py", "data.xlsx",
     "--sheet", "ADSL",
     "--where", "int(AGE or 0) > 18",
     "--indent", "0"],
    capture_output=True, text=True, check=True
)
records = json.loads(result.stdout)
# pass records to next agent task
```

### Pattern 2: Multi-sheet extraction

```python
import subprocess, json

# Get all sheets
result = subprocess.run(
    ["python3", "scripts/extract.py", "study.xlsx", "--indent", "0"],
    capture_output=True, text=True
)
records = json.loads(result.stdout)

# Or fetch raw /data for all sheets at once
import urllib.request, threading, time
# (see examples/xlsx_multisheet.sh for full script)
```

### Pattern 3: Pipe into another tool

```bash
python3 scripts/extract.py data.xlsx --sheet ADSL --indent 0 | jq '.[] | select(.ARM == "Placebo")'
python3 scripts/extract.py data.csv | python3 next_analysis.py
python3 scripts/extract.py data.xlsx --out - | gzip > records.json.gz
```

---

## Environment Notes

| Platform | Python command | Notes |
|---|---|---|
| Windows | `python` | In this VS Code workspace, use `python` directly. If it is unavailable in another Windows environment, fall back to `py`. |
| macOS/Linux | `python3` | `python` may be Python 2 on older systems |
| GitHub Codespaces | `python3` | Pre-installed |
| Any | `python --version` or `python3 --version` | Must be 3.8+ |

No virtual environment needed. No requirements.txt. The scripts live in `scripts/` inside the skill directory.

---

## Output Contract

```json
[
  {"USUBJID": "001-001", "AGE": "34", "SEX": "F", "ARM": "Placebo"},
  {"USUBJID": "001-002", "AGE": "51", "SEX": "M", "ARM": "Treatment A"}
]
```

- JSON array of objects, one object per row
- All values are strings (CSV/xlsx preserves original string representation)
- Missing cells → `""` (empty string)
- Column order = original file order (or `--cols` order if specified)
- Encoding: UTF-8

To convert numeric strings after extraction:
```python
records = [{**r, "AGE": int(r["AGE"] or 0)} for r in records]
```

---

## Common Agent Mistakes to Avoid

| Mistake | Correct approach |
|---|---|
| Writing your own csv/xlsx parser | Run `scripts/extract.py` — that IS the parser |
| Trying to parse xlsx with pandas | Use `scripts/extract.py` — zero deps |
| Scraping table HTML from browser | Fetch `/data` endpoint — structured JSON |
| Assuming numeric types in output | All values are strings; cast explicitly |
| Using `--sheet` with CSV input | `--sheet` only applies to xlsx |
| Keeping server running after done | Always kill with `proc.terminate()` or `kill %1` |
| Opening browser before server ready | Wait for `/data` to respond (extract.py handles this) |
| Using `--view` without `--out` | Add `--out result.json` first |
| **Column names with special characters or Unicode:** After `--raw-top` probe, do NOT re-type column names | Use the `_col` index from the probe output instead. Each raw row includes `_col: [0, 1, 2, ...]` parallel to `_cells`. Pass those integers directly to `--cols` (e.g. `--cols 0 3 7`). This avoids Unicode normalization drift, full/half-width confusion, and punctuation encoding errors. |

---

## Three-Step Extraction for Unknown Files

Use this workflow for any `.xlsm` or `.xlsx` file with unknown structure, or when
the user describes columns in natural language (e.g., "qc programmer", "output id").

### Step 0 — Discover Available Sheets (when the user hasn't specified a sheet)

If the user has told you which sheet to use, skip this step. Otherwise, discover sheets by running with an intentionally wrong sheet name — the error message lists all available sheets:

```
python scripts/extract.py <file> --sheet _dummy_ 2>&1
# → ValueError: Sheet '_dummy_' not found. Available: _Enable_Macros_, _ListVals, Status, Comments, ...
```

From the `Available:` list, pick the sheet whose name best matches the user's task:
- Skip sheets starting with `_` — these are internal metadata/helper tabs
- Prefer descriptive names that match the task ("Status", "Data", "Deliverables", "Report")
- If multiple candidate sheets exist, pick the one most likely to contain the requested data — don't guess blindly, use the name as a signal

### Step 1 — Raw Probe

Fetch raw rows from the top of the sheet (5%, minimum 10 rows). Always include `--sheet` — without it, the first sheet (often a cover or instructions page) is probed instead of your target:

```
python scripts/extract.py <file> --sheet <sheet> --raw-top 5 --out probe.json
```

Read `probe.json`. Each entry has `_row` (1-based sheet row number), `_col` (list of 0-based column indices parallel to `_cells`), and `_cells` (list of cell values).

Example output:
```json
[
  {"_row": 1, "_col": [0, 1, 2, 3], "_cells": ["Sponsor Project Number:", "", "", ""]},
  {"_row": 5, "_col": [0, 1, 2, 3], "_cells": ["", "Main Programming", "", "QC Programming"]},
  {"_row": 6, "_col": [0, 1, 2, 3], "_cells": ["Output Type", "Output Identifier", "Title", "QC Programmer(s)"]}
]
```

### Step 2 — Identify Header Row and Note Column Indices

Scan `_cells` values across rows. Find the row where the cells best match the
column names the user described (case-insensitive, partial match is fine).

Example: user wants "QC Programmer", "Output Identifier", "Title"
→ Row 6: `["Output Type", "Output Identifier", "Title", ..., "QC Programmer(s)"]` — match
→ `header_row = 6`

Read `_col` from that probe row — it gives the 0-based index for each cell directly. For the row above, `_col: [0, 1, 2, 3]` means "Output Type" is column 0, "Output Identifier" is column 1, "Title" is column 2, and "QC Programmer(s)" is column 3. Note these indices for use in Step 3.

**If columns have special characters or Unicode:** pass the `_col` integers to `--cols` instead of re-typing the column names. This avoids encoding errors.

### Step 3 — Extract

Use the identified header row from Step 2. Pass column indices from `_col` directly to `--cols`
to avoid Unicode or encoding issues:

```
# Preferred: use the header name for the filter and _col indices for column selection.
python scripts/extract.py <file> --sheet <sheet> --header-row 6 \
  --where "'Mark Lin' in str(row.get('QC Programmer(s)', ''))" \
  --cols 1 2 9 12 14 \
  --out result.json

# Alternative: use exact cell text from the header row (only safe for ASCII column names)
python scripts/extract.py <file> --sheet <sheet> --header-row 6 \
  --where "'Mark Lin' in str(row.get('QC Programmer(s)', ''))" \
  --cols "Output Identifier" "Title" "Output Name" "QC Program Name\n(.r / .sas)" "QC Programmer(s)" \
  --out result.json
```

Column indices passed to `--cols` come directly from the `_col` array in the probe output — do not count positions manually, read them from the probe row.
Using the header name in `row.get(...)` for `--where` and indices in `--cols` is the most reliable one-shot second pass for this workbook shape.
If the header row repeats a label, the first occurrence keeps its original name and later duplicates become ` [2]`, ` [3]`, and so on during extraction.
If using column names instead (ASCII-safe columns only), they must match `_cells` values from the header row exactly.
Never guess column names — always derive them from Step 2.
