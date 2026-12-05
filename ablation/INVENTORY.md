# Agent-facing text inventory (baseline commit e308575)

There are no cursor rules, no `AGENTS.md`, no `CLAUDE.md`, and no `.github/agents` files in the clone. The `.github/` and `evals/` folders are gitignored, so the README text about them points at files that are not in the repo.

| File | Bytes | Lines | Restates code | Enforceable | Judgment | False or stale |
|---|---:|---:|---:|---:|---:|---:|
| `agent.md` | 14,416 | 376 | 14 | 9 | 6 | 3 |
| `SKILL.md` | 12,272 | 247 | 12 | 10 | 6 | 2 |
| `README.md` | 9,670 | 300 | 8 | 2 | 1 | 9 |
| `reference/error-playbook.md` | 6,085 | 104 | 14 | 6 | 2 | 5 |
| `reference/filter-syntax.md` | 5,029 | 151 | 12 | 2 | 1 | 6 |
| `reference/api-contract.md` | 3,251 | 171 | 8 | 0 | 0 | 0 |
| **Total** | **50,723** | **1,349** | | | | |

The counts are approximate claim groups from one manual read, not a sentence-level tally. A claim stated in several files is counted once in each file. Most claims repeat across files: the 3-step discovery workflow appears in 4 files, and the "Mark Lin" worked answer (`--header-row 6 --cols 1 2`) appears in 3.

## Claims that the code contradicted (deleted)

| Claim | Where | What the code did |
|---|---|---|
| CSV "auto-detects delimiter" | SKILL.md | It used `csv.DictReader` with a comma only. Now it is code: `_sniff_dialect`. |
| `.xls` is "rejected" | SKILL.md, agent.md, error-playbook | It crashed with a `JSONDecodeError` traceback. Now it is code: an extension check, exit 1. |
| `--encoding utf-8-sig` | error-playbook | No such flag. |
| Filter input id `filter-input` | error-playbook | The id is `formula`. |
| Viewer supports `BETWEEN`, `IN`, `CONTAINS "x"` | filter-syntax Mode A | The JS parser supports none of these. It has `contains(a, b)` as a function. |
| `python extract.py data.xlsx` | error-playbook | Wrong path (`scripts/extract.py`). |
| `evals/*`, `.github/agents/*`, Windows workspace paths, "55 passed" | README | Gitignored or absent; suite count was stale. |

## Mechanically enforceable (converted, prose deleted)

| Rule | Now enforced by |
|---|---|
| Never combine `--raw-top` and `--header-row` | argparse mutual exclusion (existed) + `test_raw_top_and_header_row_are_exclusive` |
| Do not invent `--probe` / `--sheet-info` | argparse (existed) + `test_invented_flags_are_rejected`; new `--list-sheets` flag shows in `--help` |
| Discover sheets with `--sheet _dummy_` | `--list-sheets` + `test_sheet_discovery` (`_dummy_` still works) |
| `--view` requires `--out` | code (existed) + `test_view_requires_out` |
| `.xls` unsupported, save as `.xlsx` | extension check + `test_unsupported_extension_is_rejected_clearly` |
| `Server failed to start` → retry with `--port 0` | automatic retry on a busy fixed port + `test_busy_fixed_port_retries_on_free_port` |
| PowerShell 5.1 `\'` escaping breaks `--where` | `\'` repaired in `_translate_sas_where` + `test_powershell_escaped_quotes_are_repaired` |
| `BETWEEN` unsupported, use a Python range | exit 3 with the Python form + `test_between_fails_with_python_hint` |
| Non-identifier columns need `row.get(...)` | `NameError` hint + `test_non_identifier_column_hint` |
| Use `_col` indices, unknown `--cols` names | unknown `--cols` is now exit 1 with an `index=name` list + `test_unknown_cols_fail_with_index_list` |
| If auto-detect finds no header, probe with `--raw-top` then `--header-row` | stderr hint on 0 rows + `test_no_header_detected_points_to_probe` |
| Every flag and path a doc cites exists; root text stays small | `tests/test_docs_lint.py` (replaces `test_skill_xlsm_guidance.py`, which only asserted prose strings) |

## Restates code or types (deleted)

Flag tables, output contract ("all values are strings", missing = `""`), `/data` response shape, file-purpose tables, exit-code lists, the SAS→Python translation table (covered by `tests/test_sas_where.py`), Python-version and platform tables, and usage examples that `--help` already prints.

## Judgment calls (candidates, tested by the ablation)

1. Use the bundled extractor; do not write a parser or use pandas/openpyxl.
2. On an unknown workbook, skip `_`-prefixed sheets and pick the sheet that matches the task.
3. Pick the header row: the dense row of short labels, not the sparse group-label row above it.
4. Select awkward headers by `_col` index instead of retyping them.
5. Values are strings: cast in `--where` (`int(AGE or 0)`).
6. Return only the columns the user asked for.
7. Stay headless; open the viewer only when the user asks.
8. Never run bare `python` (REPL) in an automated terminal. This is an environment rule, not a repo rule.

Outcome: the ablation found no score difference from stating these (see `REPORT.md`), so none of them ship as prose. Item 1 is the one with a signal that was not pre-registered (bundled-CLI use, 6 of 6 runs with the text vs 3 of 6 without).
