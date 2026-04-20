from pathlib import Path


ROOT = Path(__file__).parent.parent


def test_skill_frontloads_unknown_xlsm_sequence():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "--sheet _dummy_" in skill
    assert "--raw-top 5" in skill
    assert "--header-row 6" in skill
    assert "Do not invent flags like `--probe` or `--sheet-info`" in skill
    assert "If the user asks only for Output Identifier and Title, use `--cols 1 2`" in skill


def test_agent_doc_forbids_invented_probe_flags():
    agent_doc = (ROOT / "agent.md").read_text(encoding="utf-8")

    assert "--sheet _dummy_" in agent_doc
    assert "--raw-top 5" in agent_doc
    assert "--header-row 6" in agent_doc
    assert "Do not invent flags like `--probe` or `--sheet-info`" in agent_doc
    assert "If the user asks only for Output Identifier and Title, use `--cols 1 2`" in agent_doc