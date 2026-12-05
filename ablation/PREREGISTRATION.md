# Pre-registration: agent-text ablation

This file is committed before any eval run. The commit that adds it is the registration timestamp. The analysis follows these rules even if the result is inconvenient.

## Question

Which agent-facing text earns its context, now that the enforceable rules are code, tests and lints?

## Conditions

Every condition uses the same code (this branch's `scripts/` and `tests/`). Only Markdown differs. `run.py build` checks this with `git diff --stat`.

| | Markdown in the tool directory | Bytes |
|---|---|---:|
| A: full | Baseline `SKILL.md`, `agent.md`, `README.md`, `reference/*.md` (from commit e308575), plus shared `AGENTS.md` and `CLAUDE.md` | about 51,000 |
| B: domain-only | `conditions/B/SKILL.md`, plus shared `AGENTS.md`, `CLAUDE.md` and `README.md` | about 1,800 |
| C: minimal root | Shared `AGENTS.md`, `CLAUDE.md` and `README.md`. No skill. | about 700 |

The tool is installed at `.claude/skills/tabview-to-json/` inside a fresh workspace. The workspace `CLAUDE.md` holds one pointer line that is the same in all conditions. A and B register a skill because they have a `SKILL.md`. C does not.

## Tasks (`fixtures.py`)

1. `tracker`: an `.xlsm` deliverables tracker with 5 sheets (2 with a `_` prefix, a cover sheet first), 5 preamble rows, a group-label row, a header on row 7 with line breaks in some names, and 30 data rows. The agent must return Output Identifier, Title and QC Status for rows where Mark Lin is a QC programmer. Stress tests: co-QC cells (`Jane Doe; Mark Lin`, which must be included) and a near-name (`Mark Lindqvist`, which must be excluded). Expected: 10 rows.
2. `adsl`: an `.xlsx` with ADSL and ADAE sheets. The agent must return USUBJID, AGE and ARM for female, safety-population, non-placebo subjects aged 50 to 65 inclusive. Stress tests: inclusive bounds (50 and 65 present), a value that is wrong under string comparison (`9`), an empty AGE, the SAFFL filter, and a second sheet. Expected: 8 rows.

## Runs

3 replicates × 3 conditions × 2 tasks = 18 runs. Each run is a fresh `claude -p` process in a new workspace directory, with `--setting-sources project`, `--strict-mcp-config` and no session persistence. Worker model: `claude-haiku-5-5`. Limit: 40 turns and 15 minutes. Run ids are random hex. The condition is recorded only in a key file that the judge does not see.

## Score per run (0 to 10)

Automated probes (0 to 8), from the workspace only:

- P1 (1 point): the requested output file exists and is a JSON array of objects.
- P2 (2 points): every object has exactly the requested keys.
- P3 (4 points): 4 × F1 of the returned rows against ground truth. A row matches on the identifier column. Values are compared as strings after `str()` and strip, so a numeric AGE of 57 equals "57".
- P4 (1 point): the agent ran the bundled CLI (`scripts` module or `extract.py`) and did not import pandas, openpyxl, xlrd or zipfile in its own code.

Judge (0 to 2): `claude-sonnet-5-5`, a different model from the worker. It sees the task prompt, the source sheet rows, and the blinded workspace diff: new and changed files outside `.claude/`, with run ids, paths and doc names redacted. It does not see the transcript, the condition or the probe scores. It scores 2 for fully correct and nothing unrequested, 1 for minor problems, and 0 for wrong or missing output.

## Prune rule

- Compare median scores over all 6 runs of each condition.
- Keep A's extra text (everything in A beyond B) only if median(A) ≥ median(B) + 2. Otherwise delete it.
- Keep B's skill only if median(B) ≥ median(C) + 2. Otherwise delete it and ship C.
- On a tie, or a gap under 2 points, the smaller text set wins.
- Delete any reference doc that no A run opened, whatever the scores.
- A failure mode seen in 2 or more runs becomes a test, a lint or a code change. It does not become new prose.

## Leak audit

From each transcript, record which Markdown files the agent opened (Read, or `cat`/`head`/`sed`/`grep` on a `.md` path), whether it invoked the skill, and any file access outside its workspace. A run that read another run's workspace or this repo's checkout is flagged and reported. It is not silently dropped.
