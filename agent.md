# tabview-to-json — Universal Agent Instructions

> Compatible with: Claude Code, GitHub Copilot Chat, Codex CLI, Antigravity, Cursor, any LLM agent with shell tool access.

## What This Package Does

Reads any `.csv` or `.xlsx` file, optionally filters rows, and outputs a JSON array.
Two modes:
1. **Headless** (recommended) — `extract.py` wraps the server automatically. No browser needed.
2. **Browser** — start viewer manually, interact in browser, export via UI or DevTools.

Both modes require only Python 3.8+. Zero pip installs.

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

```bash
# CSV — all rows
python3 scripts/extract.py data.csv --out records.json

# xlsx — first sheet, all rows
python3 scripts/extract.py data.xlsx --out records.json

# xlsx — named sheet, filter, select columns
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
│   ├─ Simple (Python-expressible): use extract.py --where
│   └─ Complex (SAS WHERE syntax): start browser viewer,
│      fill filter input, then fetch /data
│
├─ File type?
│   ├─ .csv  → extract.py directly
│   ├─ .xlsx → extract.py (headless) or viewer (visual)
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
| Windows | `py` or `py -3` | Use `py`, not `python` — `python` is often not on PATH on Windows |
| macOS/Linux | `python3` | `python` may be Python 2 on older systems |
| GitHub Codespaces | `python3` | Pre-installed |
| Any | `py --version` or `python3 --version` | Must be 3.8+ |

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

---

## Two-Pass Extraction for Unknown Column Names

Use this workflow when:
- The file is `.xlsm` or `.xlsx` with unknown structure
- The user describes columns in natural language (e.g., "qc programmer", "output id")
- A first extraction returns empty results or wrong column names

### Pass 1 — Discovery

Run with no `--cols`, no `--where`, limit to 3 rows:

```
python scripts/extract.py <file> --sheet <sheet> --limit 3 --out /tmp/discovery.json
```

Read `/tmp/discovery.json`. The keys of the first object are the exact column names.

Example output (when header auto-detection works correctly):
```json
[
  {
    "Output Type": "Table",
    "Output Identifier": "Table 14.3.4.6",
    "Title": "Summary of ...",
    "QC Program Name (.r / .sas)": "t_summary.sas",
    "QC Programmer(s)": "Mark Lin"
  }
]
```

> **Warning — Group-label header detected:** If discovery returns column names that look like
> section/group labels (e.g. `"Main Programming"`, `"QC Programming"`, `"Biostatistics QC"`)
> instead of real column names, the file has a **multi-level header**. A group-label row sits
> above the actual column-name row, and auto-detection picked the wrong row.
>
> Symptom: all the important columns (Output Identifier, Title, QC Programmer...) collapse
> into a single `""` (empty-string) key because they're under sparse group headers.
>
> Fix → skip to **Multi-Level Header Fallback** below — do not continue with Pass 2.

### Pass 2 — Extract

Map the user's natural language to exact column names from Pass 1, then run:

```
python scripts/extract.py <file> --sheet <sheet> \
  --where "'Mark Lin' in str(row.get('QC Programmer(s)', ''))" \
  --cols "Output Identifier" "Title" "Output Name" "QC Program Name (.r / .sas)" "QC Programmer(s)"
```

Common mappings:
- "qc programmer" → `"QC Programmer(s)"`
- "output identifier" / "output id" → `"Output Identifier"`
- "qc program name" → `"QC Program Name (.r / .sas)"`
- "title" → `"Title"`
- "output name" → `"Output Name"`

> Note: exact column names may vary by file. Always resolve from Pass 1 output — never guess.

---

## Multi-Level Header Fallback (openpyxl direct)

When the two-pass discovery shows group-label headers (see warning above), the bundled `extract.py`
cannot be used because `_looks_like_header` picks the wrong row. Use openpyxl directly instead —
it's always available in the Python environment alongside these scripts.

**Step 1 — Identify the real header row.** Ask the user, or probe the raw file structure:

```python
py -c "
import openpyxl
wb = openpyxl.load_workbook(r'file.xlsm', data_only=True)
ws = wb['Status']
# Print rows 1-8 to spot preamble vs real headers
for i, row in enumerate(ws.iter_rows(min_row=1, max_row=8, values_only=True), 1):
    non_none = [v for v in row if v]
    if non_none:
        print(f'Row {i}: {non_none[:6]}')
"
```

Look for the row whose cells match the column names the user described. That row number is your `HEADER_ROW`.

**Step 2 — Extract, filter, select.** Replace `HEADER_ROW` (e.g. `6`), `DATA_START` (`HEADER_ROW+1`), and the filter/columns:

```python
py -c "
import openpyxl, json

wb = openpyxl.load_workbook(r'C:\path\to\file.xlsm', data_only=True)
ws = wb['Status']

HEADER_ROW = 6   # <-- adjust to your file

# Read header: take first line of each cell (multiline headers), blank → _colN
raw_hdr = list(ws.iter_rows(min_row=HEADER_ROW, max_row=HEADER_ROW, values_only=True))[0]
hdr = [str(v).split(chr(10))[0].strip() if v else f'_col{i}'
       for i, v in enumerate(raw_hdr)]

# Read data rows (skip empty rows)
keep_cols = ['Output Identifier', 'Title', 'Output Name', 'QC Program Name', 'QC Programmer(s)']
results = []
for row in ws.iter_rows(min_row=HEADER_ROW + 1, values_only=True):
    if not any(v for v in row):
        continue
    rec = dict(zip(hdr, [str(v or '') for v in row]))
    # Filter condition
    if rec.get('QC Programmer(s)', '').strip() == 'Mark Lin':
        results.append({k: rec.get(k, '') for k in keep_cols})

print(json.dumps(results, indent=2))
" > result.json
```

**Key notes:**
- `data_only=True` returns cell values (formula results), not `=FORMULA(...)` strings.
- `str(v).split(chr(10))[0].strip()` takes only the first line of multiline header cells.
- **Duplicate column names:** After cleaning, two columns may share the same name (e.g. both called
  `"QC Program Name"` — one for QC Programming, one for Biostatistics QC). `dict(zip(...))` keeps
  the last occurrence. If you need a specific instance, use column index instead of name:
  ```python
  # Example: QC Program Name is at index 12 (0-based), QC Programmer at index 14
  rec = {hdr[12]: row[12], hdr[14]: row[14], ...}
  ```
- Works for both `.xlsm` and `.xlsx` — no Excel COM or conversion needed.

