---
name: tabview-to-json
description: Extract rows from .csv, .xlsx or .xlsm files into a JSON array, with row filters, column selection and sheet selection. Use when the user wants spreadsheet or CSV data as JSON, filtered, or piped to another tool.
---
Run `python -m scripts FILE [flags]` from this skill's directory. `--help` lists the flags. Use this tool, not a parser of your own or pandas/openpyxl.

- Workbook with an unknown layout: run `--list-sheets`, ignore sheets whose names start with `_`, and pick the sheet that matches the task. Then run `--sheet NAME --raw-top 5`. The header row is the dense row of short labels. A sparse group-label row above it is not the header. Re-run with `--header-row N`, where N is that row's `_row`.
- If a header has line breaks or unusual characters, select it by its `_col` index in `--cols`, and read it in `--where` with `row.get('exact name', '')`.
- Every value is a string. Cast before a numeric comparison: `int(AGE or 0) > 50`.
- Output only the columns the user asked for. Use `--view` only if the user asks to see the table.
