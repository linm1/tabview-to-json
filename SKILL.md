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

## Python Command: Platform Note

| Platform | Use | Notes |
|---|---|---|
| Windows | `py` or `py -3` | `python` is often not on PATH |
| macOS/Linux | `python3` | `python` may be Python 2 |

---

## Script Location

The scripts live in the skill directory's `scripts/` subfolder. Your working directory is usually **not** the skill directory, so use the absolute path:

```powershell
# Windows PowerShell
$SKILL = "$env:USERPROFILE\.claude\skills\tabview-to-json"
py "$SKILL\scripts\extract.py" data.csv
py "$SKILL\scripts\csvseljson.py" view result.json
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

| Flag | Description |
|---|---|
| `--sheet NAME\|INT` | xlsx sheet (name or 0-based index) |
| `--where EXPR` | Python boolean filter; column names are variables |
| `--cols COL ...` | Keep only these columns |
| `--out FILE` | Write JSON to file (default: stdout) |
| `--view` | After extraction, open localhost viewer (requires `--out`) |
| `--port INT` | Server port (0 = auto) |
| `--indent INT` | JSON indent depth (0 = compact) |

---

## Supported Formats

| Format | Support | Notes |
|---|---|---|
| `.csv` | Full | Auto-detects delimiter |
| `.xlsx` | Full | All sheets; `--sheet` for one |
| `.xlsm` | Full | Auto-converted via PowerShell/Excel COM; requires Excel installed on Windows |
| `.xls` | None | Open in Excel and Save As `.xlsx` first |

> **Header auto-detection:** The first row with ≥ 3 non-empty short-string cells (≤ 40 chars each)
> is used as the header. Metadata and preamble rows above it are skipped silently.
>
> **Multi-level header caveat:** If the file has a *group-label row* above the real column names
> (e.g. row 5 = `"Main Programming" / "QC Programming"`, row 6 = actual column names), and the
> group row has ≥ 3 cells, auto-detection will pick the group row instead of the real header row.
> Symptom: extract returns columns like `"Main Programming"`, `"QC Programming"` instead of
> `"Output Identifier"`, `"QC Programmer(s)"`.
> Fix → use the openpyxl fallback pattern in `agent.md § Multi-Level Header Fallback`.

---

## Error Quick Reference

| Error | Fix |
|---|---|
| `extract.py not found` | Use absolute path: `py "$env:USERPROFILE\.claude\skills\tabview-to-json\scripts\extract.py"` |
| `Sheet 'X' not found` | Check "Available:" list in error output |
| Exit code 3 | Fix `--where` expr; test in Python REPL first |
| `0 rows` after filter | Relax condition; cast numeric: `int(AGE or 0)` |
| Columns named `'Main Programming'` / `'QC Programming'` instead of real names | Multi-level header: group-label row was picked. Use openpyxl fallback — see `agent.md § Multi-Level Header Fallback` |
| `.xls` rejected | Save as `.xlsx` in Excel |
| Port in use | Use `--port 0` |
| `python: command not found` (Windows) | Use `py` or `py -3` |
| `--view` with no `--out` | Add `--out result.json` |
| extract.py timeout on `.csv` | Use fallback: `py "$SKILL\scripts\csvseljson.py" -i data.csv -o out.json` |

Full table → `reference/error-playbook.md`
