# Ablation report

Pre-registration: `PREREGISTRATION.md` (commit 84ff1a3, before any run). Inventory: `INVENTORY.md`. Raw data: `results/batch1/`, `results/batch2/`. Harness: `run.py`.

## Result

Batch 2 is the valid batch. Every run scored 9 of 10.

| Condition | Agent Markdown | Median score | tracker | adsl | Median turns | Ran the bundled CLI |
|---|---:|---:|---:|---:|---:|---:|
| A: full | 51,046 B | 9 | 9 | 9 | 9 | 3 of 6 |
| B: domain skill | 1,794 B | 9 | 9 | 9 | 10 | 6 of 6 |
| C: minimal root | 709 B | 9 | 9 | 9 | 9.5 | 3 of 6 |

All 18 runs produced the correct rows and exactly the requested keys (P1 to P3 at full marks), and the judge gave all 18 a 2. P4 was 0 in every run, because every run imported openpyxl at least once to inspect the workbook. openpyxl is installed in this container.

## Decision (pre-registered rule)

- median(A) − median(B) = 0, under 2 points. A's extra text is deleted: `agent.md`, `reference/*.md`, and the long `SKILL.md` and `README.md`.
- median(B) − median(C) = 0, under 2 points. B's skill is deleted, so the repo ships C: `AGENTS.md`, `CLAUDE.md` and a short `README.md`.
- No A run opened `agent.md`, `README.md` or any `reference/*.md`. Those files fail the "never opened" rule as well.

## What the leak audit found

- A runs: 3 of 6 read `SKILL.md` with `cat` or Read. No A run invoked the Skill tool or opened any other repo doc. The 38 KB in `agent.md`, `README.md` and `reference/` was never read.
- B runs: 6 of 6 read `SKILL.md`. One also read `AGENTS.md` and `README.md`.
- C runs: 3 of 6 read the short `README.md`, and 1 read `AGENTS.md`. One C run is listed as opening `SKILL.md`, but that was a failed `cat` of a file C does not have. The audit counts attempts, not successful reads.
- Outside-workspace access: 6 runs wrote scratch files into the shared harness directory (for example `abl2/work/`). No run read another run's files or this repo's checkout.

## Where text helped or hurt

- Hurt: nothing measurable. Batch 2 has no failures to attribute.
- Helped, outside the registered score: with B's skill, every run used the bundled CLI. With A or C, half did, and the rest parsed the workbook with openpyxl or zipfile and still got the right answer. The score cannot see this, because P4 also needs "no openpyxl import", and every run imported openpyxl. This was not pre-registered, so it does not override the rule.
- The baseline docs contain the literal answer to an older task (`--header-row 6 --cols 1 2`). On these tasks (header on row 7), no A run copied it.
- The stress tests did not discriminate. Every run excluded `Mark Lindqvist`, included the co-QC rows, used numeric age bounds and kept the 50 and 65 boundary rows.

## Deviations and validity limits

1. Batch 1 is void. A `Bash(prefix:*)` allowlist denied compound shell commands (`cd … && python -m scripts …`). In 9 of 18 runs the agent stopped with no output. All 9 failures were permission denials, so batch 1 measures the sandbox, not the docs. Batch 2 reran all 18 runs with unrestricted Bash and `acceptEdits`. A full permission bypass was refused by this environment's safety classifier.
2. Before any registered run was judged, I removed "a different but valid value format" from the judge's score-1 examples. It contradicted the registered rule that "57" equals 57.
3. Before batch 2, the CLI detector was widened to also match `runpy.run_module('scripts')`.
4. Ceiling effect. The worker model (claude-haiku-5-5) solved both tasks under every condition, so this eval cannot detect a benefit smaller than "fixes a task the model otherwise fails". The tie is weak evidence that the text is unnecessary. It is not proof.
5. The workspace pointer line (identical in all conditions) told C where the tool was. In a real install without that line, a repo with no `SKILL.md` is not offered as a skill at all. The eval did not test discovery.

## Recurring failure modes, and where they went

| Failure | Runs | Converted to |
|---|---:|---|
| Agent imports openpyxl/zipfile before using the bundled CLI | 18 of 18 | Not fixable in this repo. To test it, rerun the eval in an environment without openpyxl. |
| Compound shell commands denied, agent gives up | 9 of 18 (batch 1) | Harness change in `run.py` (`WORKER_TOOLS`). |
| Agents write scratch files outside their cwd | 6 of 18 | Harness limit; give each run its own `TMPDIR` in a future batch. |

Every rule that the baseline docs stated as prose and the code can check is now a test (`tests/test_guardrails.py`, `tests/test_docs_lint.py`). See `INVENTORY.md`.

## Suggested follow-up (not done)

Pre-register a discovery eval with no pointer line and without openpyxl installed, and score "used the bundled CLI" as the main outcome. If B beats C there by the 2-point rule, restore `ablation/conditions/B/SKILL.md` as `SKILL.md` (1,085 bytes, inside the lint budget).
