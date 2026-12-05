"""Docs may not drift from code: every flag and repo path they cite must exist,
and always-loaded agent text stays under a byte budget."""
import re
import subprocess
from pathlib import Path

from scripts import csvseljson, extract

ROOT = Path(__file__).parent.parent
AGENT_TEXT_BUDGET = 2048  # bytes across AGENTS.md, CLAUDE.md, SKILL.md
GENERIC_FLAGS = {"--help", "--version"}


def _docs():
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True).stdout
    return [ROOT / p for p in out.split() if not p.startswith("ablation/")]


def _code(text):
    return "\n".join(re.findall(r"```.*?```|`[^`\n]+`", text, flags=re.S))


def test_documented_flags_exist():
    known = set(GENERIC_FLAGS)
    for parser in (extract.build_parser(), csvseljson._build_view_parser()):
        known |= {o for a in parser._actions for o in a.option_strings}
    for doc in _docs():
        flags = set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", _code(doc.read_text(encoding="utf-8"))))
        assert flags <= known, f"{doc.name} cites flags the CLI does not have: {sorted(flags - known)}"


def test_documented_paths_exist():
    for doc in _docs():
        for path in re.findall(r"\b((?:scripts|tests|reference|evals)/[\w./-]+\.\w+)", doc.read_text(encoding="utf-8")):
            assert (ROOT / path).exists(), f"{doc.name} cites missing file {path}"


def test_agent_text_budget():
    size = sum((ROOT / n).stat().st_size for n in ("AGENTS.md", "CLAUDE.md", "SKILL.md") if (ROOT / n).exists())
    assert size <= AGENT_TEXT_BUDGET, f"always-loaded agent text is {size} bytes; budget {AGENT_TEXT_BUDGET}"
