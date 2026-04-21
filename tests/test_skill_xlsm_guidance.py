from pathlib import Path


ROOT = Path(__file__).parent.parent
GPT4O_AGENT = ROOT / ".github" / "agents" / "gpt-4o.agent.md"
GPT5_MINI_AGENT = ROOT / ".github" / "agents" / "gpt-5-mini.agent.md"


def test_skill_frontloads_unknown_xlsm_sequence():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "--sheet _dummy_" in skill
    assert "--raw-top 5" in skill
    assert "--header-row 6" in skill
    assert "Do not invent flags like `--probe` or `--sheet-info`" in skill
    assert "If the user asks only for Output Identifier and Title, use `--cols 1 2`" in skill


def test_skill_adds_terminal_reliability_guardrails():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    lowered = skill.lower()

    assert "Never run `python` without a script argument or `-c`" in skill
    assert "PowerShell 5.1" in skill
    assert "--where $where" in skill
    assert 'Server failed to start"' in skill or "Server failed to start" in skill
    assert "--port 0" in skill
    assert "fixed `--port`" in skill
    assert "python -c" in skill


def test_agent_doc_forbids_invented_probe_flags():
    agent_doc = (ROOT / "agent.md").read_text(encoding="utf-8")

    assert "--sheet _dummy_" in agent_doc
    assert "--raw-top 5" in agent_doc
    assert "--header-row 6" in agent_doc
    assert "Do not invent flags like `--probe` or `--sheet-info`" in agent_doc
    assert "If the user asks only for Output Identifier and Title, use `--cols 1 2`" in agent_doc


def test_agent_docs_add_terminal_reliability_guardrails():
    agent_doc = (ROOT / "agent.md").read_text(encoding="utf-8")
    gpt4o_agent_doc = GPT4O_AGENT.read_text(encoding="utf-8")
    mini_agent_doc = GPT5_MINI_AGENT.read_text(encoding="utf-8")

    for doc in (agent_doc, gpt4o_agent_doc, mini_agent_doc):
        assert "Never run `python` without a script argument or `-c`" in doc
        assert "PowerShell 5.1" in doc
        assert "--where $where" in doc
        assert 'Server failed to start"' in doc or "Server failed to start" in doc
        assert "--port 0" in doc
        assert "fixed `--port`" in doc