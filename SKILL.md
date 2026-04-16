---
name: tabview-to-json
description: >
  Extracts rows from any CSV or xlsx file into a JSON array using bundled
  scripts (scripts/extract.py and scripts/csvseljson.py). Supports headless
  extraction, Python filter expressions, column selection, multi-sheet xlsx,
  and an optional localhost browser viewer. Use this skill whenever a user
  wants to convert a spreadsheet or CSV to JSON, filter tabular data, extract
  specific columns or sheets from xlsx files, render/view tabular data in a
  browser, or pipe tabular data into another tool. Trigger: /tabview-to-json
  or when user mentions CSV, xlsx, spreadsheet, tabular data, "export to JSON",
  "render the table", "show me the data", or "open the viewer".
---

# tabview-to-json

**Bundled scripts** (always run these — do not write your own CSV/xlsx parser):
- `scripts/extract.py` — headless CLI: extracts to JSON, optional `--view` to open browser
- `scripts/csvseljson.py` — viewer server + CSV converter

**Reference files** (read when needed):
- `reference/filter-syntax.md` — `--where` expression guide
- `reference/api-contract.md` — `/data` endpoint spec
- `reference/error-playbook.md` — errors + fixes
- `agent.md` — decision tree, integration patterns

---

## Python Command: Discover Before Running

Before running the first extract.py command, find the working Python binary in one step:

```powershell
# Windows — run this to find what works:
$PY = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' }
      elseif (Get-Command python -ErrorAction SilentlyContinue) { 'python' }
      else { 'C:\Program Files\Python312\python.exe' }
```

```bash
# macOS/Linux
PY=$(command -v python3 || command -v python)
```

Then use `$PY` (PowerShell) or `$PY` (bash) in place of `py` / `python3` for all calls.

**Quick fallback if `py` not found on Windows:** use the full path `"C:\Program Files\Python312\python.exe"` — Python 3.12 is installed there on this machine.

---

## Script Location

The scripts live in the skill directory's `scripts/` subfolder. Your working directory is usually **not** the skill directory, so use the absolute path:

```powershell
# Windows PowerShell — discover Python first, then use $PY throughout
$SKILL = "$env:USERPROFILE\.claude\skills\tabview-to-json"
$PY = if (Get-Command py -ErrorAction SilentlyContinue) { 'py' } `
      elseif (Get-Command python -ErrorAction SilentlyContinue) { 'python' } `
      else { 'C:\Program Files\Python312\python.exe' }
& $PY "$SKILL\scripts\extract.py" data.csv
& $PY "$SKILL\scripts\csvseljson.py" view result.json
```

```bash
# macOS / Linux
SKILL="$HOME/.claude/skills/tabview-to-json"
python3 "$SKILL/scripts/extract.py" data.csv
```

If you're already cd'd into the skill directory (the folder containing this SKILL.md), the shorter form works:
```bash
py scripts/extract.py data.csv
```

---

## Step 1 — Extract to JSON

Run the bundled script directly. Do NOT write your own csv/xlsx parsing code.

```powershell
# Windows — full absolute path (works from any working directory)
$SKILL = "$env:USERPROFILE\.claude\skills\tabview-to-json"

# CSV, all rows
py "$SKILL\scripts\extract.py" data.csv --out result.json

# xlsx, filtered, specific columns
py "$SKILL\scripts\extract.py" study.xlsx `
  --sheet ADSL `
  --where "int(AGE or 0) > 18 and SEX == 'F'" `
  --cols USUBJID AGE SEX ARM `
  --out records.json
```

```bash
# macOS/Linux
SKILL="$HOME/.claude/skills/tabview-to-json"
python3 "$SKILL/scripts/extract.py" data.csv --out result.json
python3 "$SKILL/scripts/extract.py" study.xlsx --sheet ADSL --out records.json
```

> **SAS WHERE syntax** is accepted and auto-translated (e.g. `SEX = 'F' AND AGE > '50'`). `BETWEEN x AND y` is not supported — use Python: `x <= float(COL or 0) <= y`.

`extract.py` starts the viewer server, waits for it, fetches `/data`, applies filters, kills server, and writes JSON. No browser. No extra steps.

### Fallback for CSV (no server needed)

If the server fails to start (port conflict, permissions), convert CSV directly:

```powershell
# Windows
py "$SKILL\scripts\csvseljson.py" -i data.csv -o records.json
```

```bash
# macOS/Linux
python3 "$SKILL/scripts/csvseljson.py" -i data.csv -o records.json
```

---

## Step 2 — Open in Browser (default when saving to file)

After extracting to `--out`, always add `--view` to automatically open the result in the browser table viewer. Do not ask the user — just do it.

```powershell
# Windows — extract and open viewer
py "$SKILL\scripts\extract.py" data.csv --out result.json --view
py "$SKILL\scripts\extract.py" study.xlsx --sheet ADSL --out result.json --view

# Open an already-extracted JSON file
py "$SKILL\scripts\csvseljson.py" view result.json
```

The viewer blocks until Ctrl+C. Tell the user: `"Table viewer running at http://127.0.0.1:<port>/ — Ctrl+C to stop."`

## Multi-Sheet Extraction

To combine all rows from multiple sheets into one JSON array, extract each sheet separately then merge:

```powershell
# Windows
$SKILL = "$env:USERPROFILE\.claude\skills\tabview-to-json"
py "$SKILL\scripts\extract.py" data.xlsx --sheet Sheet1 --out sheet1.json
py "$SKILL\scripts\extract.py" data.xlsx --sheet Sheet2 --out sheet2.json
py -c "import json; a=json.load(open('sheet1.json')); b=json.load(open('sheet2.json')); json.dump(a+b, open('combined.json','w'))"
```

```bash
# macOS/Linux
python3 "$SKILL/scripts/extract.py" data.xlsx --sheet Sheet1 --out /tmp/s1.json
python3 "$SKILL/scripts/extract.py" data.xlsx --sheet Sheet2 --out /tmp/s2.json
python3 -c "import json; a=json.load(open('/tmp/s1.json')); b=json.load(open('/tmp/s2.json')); json.dump(a+b, open('combined.json','w'))"
```

Note: rows from different sheets will have different column sets (they're just merged into one flat array). If the user wants them labelled per sheet, add a `_sheet` key before merging.

---

### Chrome DevTools MCP mode (interactive filtering)

When Chrome DevTools MCP is available and the user wants to apply filters visually:

1. Start viewer in background — Windows: `Start-Job { py scripts/csvseljson.py view FILE --port 8765 --no-open }`
2. `navigate_page(url="http://127.0.0.1:8765")`
3. Apply filter: `fill(selector="#formula", value="AGE > 50 and SEX = 'F'")` + `press_key("Control+Enter")`
4. Switch sheet: `evaluate_script("document.querySelectorAll('.tab-btn')[1].click()")`
5. Fetch result: `curl -s http://127.0.0.1:8765/data` or `urllib.request.urlopen(...)`

No Chrome DevTools MCP? Use `--view` with `--no-open` and pass the URL to the user.

---

## Output Format

All values are strings. Missing cell = `""`.

```json
[
  {"USUBJID": "001-001", "AGE": "34", "SEX": "F", "ARM": "Placebo"},
  ...
]
```

Cast numeric when needed: `int(r["AGE"] or 0)`.

---

## Key Flags (scripts/extract.py)

> **NEVER combine `--raw-top` and `--header-row` in one command.**
> `--raw-top` = probe pass (returns raw rows with `_col` indices). `--header-row` = extract pass. Always two separate commands.

| Flag | Description |
|---|---|
| `--sheet NAME\|INT` | xlsx sheet (name or 0-based index) |
| `--where EXPR` | Python boolean filter; column names are variables |
| `--cols COL ...` | Keep only these columns |
| `--out FILE` | Write JSON to file (default: stdout) |
| `--view` | After extraction, open localhost viewer (requires `--out`) |
| `--port INT` | Server port (0 = auto) |
| `--indent INT` | JSON indent depth (0 = compact) |
| `--raw-top PCT` | Return first PCT% of rows as raw arrays. Each row: `{"_row": N, "_col": [0,1,...], "_cells": [...]}`. Use `_col` indices with `--cols` to avoid re-typing column names. |
| `--header-row N` | Use row N (1-based) as header, bypassing auto-detection. Use after `--raw-top` probe. |

> **Non-ASCII or special-char headers:** use `_col` index from the probe in `--cols` (e.g. `--cols 0 3 7`). Avoids Unicode/encoding drift when retyping column names.

---

## Supported Formats

| Format | Support | Notes |
|---|---|---|
| `.csv` | Full | Auto-detects delimiter |
| `.xlsx` | Full | All sheets; `--sheet` for one |
| `.xlsm` | Full | Auto-converted via PowerShell/Excel COM; requires Excel installed on Windows |
| `.xls` | None | Open in Excel and Save As `.xlsx` first |

> **Header auto-detection:** Headers at non-row-1 positions are detected automatically.
> The first row with ≥ 3 non-empty short-string cells (≤ 40 chars each) is used as the header.
> Metadata and preamble rows above it are skipped silently.
>
> For `.xlsm`/`.xlsx` files with unknown structure, use this workflow:
>
> **Step 0 — Discover sheets (only needed when user hasn't specified a sheet):**
> Run with a nonexistent sheet name to see the available list:
> ```powershell
> py "$SKILL\scripts\extract.py" file.xlsm --sheet _dummy_ 2>&1
> # Error output: Sheet '_dummy_' not found. Available: _Enable_Macros_, _ListVals, Status, Comments, ...
> ```
> Pick the sheet whose name best matches what the user is looking for. Skip sheets starting with `_` (those are metadata/helper sheets). Prefer descriptive names like "Status", "Data", "Report" over generic ones.
>
> **Step 1 — Probe:** `--sheet <chosen_sheet> --raw-top 5` to see the first rows as raw arrays. The sheet name discovered in Step 0 must be included here — omitting `--sheet` probes the first sheet, which is often a cover or instructions page.
> **Step 2 — Identify:** Read the probe output (`_row` + `_cells`). Find the row where `_cells` contains short label-like strings across many columns — that's the header row.
> **Step 3 — Extract:** `--sheet <chosen_sheet> --header-row N` to extract using the identified header row.

---

## Error Quick Reference

| Error | Fix |
|---|---|
| `extract.py not found` | Use absolute path: `py "$env:USERPROFILE\.claude\skills\tabview-to-json\scripts\extract.py"` |
| `Sheet 'X' not found` | Check "Available:" list in error output |
| Exit code 3 | Fix `--where` expr; test in Python REPL first |
| `0 rows` after filter | Relax condition; cast numeric: `int(AGE or 0)` |
| `.xls` rejected | Save as `.xlsx` in Excel |
| Port in use | Use `--port 0` |
| `python: command not found` (Windows) | Use `py` or `py -3` |
| `--view` with no `--out` | Add `--out result.json` |
| extract.py timeout on `.csv` | Use fallback: `py "$SKILL\scripts\csvseljson.py" -i data.csv -o out.json` |
| `not allowed with argument --raw-top` | Remove `--raw-top`; re-run with `--header-row N` only |

Full table → `reference/error-playbook.md`
