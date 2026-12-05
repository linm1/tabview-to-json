import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parent.parent / "evals"))

import pytest

compliance_controller = pytest.importorskip("compliance_controller")  # evals/ is gitignored


def test_unknown_xlsm_prompt_set_has_10_unique_runs():
    prompts = compliance_controller.unknown_xlsm_marklin_title_prompts("C:/tmp/file.xlsm")

    assert len(prompts) == 10
    assert len({prompt["id"] for prompt in prompts}) == 10
    assert all("result.json" in prompt["prompt"] for prompt in prompts)


def test_prepare_campaign_writes_run_skeletons(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    manifest = json.loads((iteration_dir / "eval_manifest.json").read_text(encoding="utf-8"))

    assert manifest["campaign"] == "gpt5mini-compliance"
    assert manifest["agent_label"] == "gpt-5-mini"
    assert manifest["compliance_rules"]["expected_sheet"] == "Status"

    run_dir = iteration_dir / "run-01-example"
    assert (run_dir / "prompt.txt").exists()
    assert (run_dir / "worker_prompt.txt").exists()
    assert (run_dir / "metadata.json").exists()
    assert (run_dir / "outputs").is_dir()

    metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["status"] == "pending"

    worker_prompt = (run_dir / "worker_prompt.txt").read_text(encoding="utf-8")
    assert "Do not invent flags like --probe or --sheet-info" in worker_prompt
    assert "Read SKILL.md and agent.md first" in worker_prompt
    assert "Do not add extra columns beyond what the user requested" in worker_prompt


def test_summarize_campaign_normalizes_missing_metadata(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    compliant_run = iteration_dir / "run-01-example"
    compliant_rows = [{"Output Identifier": f"Table 14.2.3.5.{index}", "Title": f"Title {index}"} for index in range(17)]
    (compliant_run / "outputs" / "result.json").write_text(
        json.dumps(compliant_rows, indent=2),
        encoding="utf-8",
    )
    (compliant_run / "commands.txt").write_text(
        "python -m scripts evals/files/file.xlsm --sheet _dummy_\n"
        "python -m scripts evals/files/file.xlsm --sheet Status --raw-top 5\n"
        "python -m scripts evals/files/file.xlsm --sheet Status --header-row 6 --where \"'Mark Lin' in str(row.get('QC Programmer(s)', ''))\" --cols 1 2 --out outputs/result.json\n",
        encoding="utf-8",
    )
    (compliant_run / "process_log.md").write_text("discovered sheet and header row\n", encoding="utf-8")
    (compliant_run / "transcript.txt").write_text("success: 17 rows, 2 cols\n", encoding="utf-8")
    compliant_metadata = json.loads((compliant_run / "metadata.json").read_text(encoding="utf-8"))
    compliant_metadata.update(
        {
            "used_extract_py": True,
            "used_raw_top": True,
            "used_header_row": True,
            "used_custom_code": False,
            "used_view_flag": False,
            "selected_sheet": "Status",
            "identified_header_row": 6,
            "status": "success",
        }
    )
    (compliant_run / "metadata.json").write_text(json.dumps(compliant_metadata, indent=2), encoding="utf-8")

    missing_run = iteration_dir / "run-02-missing"
    (missing_run / "metadata.json").unlink()

    summary = compliance_controller.summarize_campaign(iteration_dir)

    assert summary["total_slots"] == 2
    assert summary["fully_compliant_runs"] == 1
    assert summary["runs_with_nonempty_result"] == 1
    assert summary["controller_normalized_runs"] == 1

    normalized = json.loads((missing_run / "metadata.json").read_text(encoding="utf-8"))
    assert normalized["status"] == "failed-no-artifacts"


def test_normalize_run_distinguishes_view_entrypoint_from_extract(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    run_dir = iteration_dir / "run-01-example"
    (run_dir / "commands.txt").write_text(
        "python -m scripts view outputs/result.json\n",
        encoding="utf-8",
    )
    (run_dir / "process_log.md").write_text("Used the manual viewer only.\n", encoding="utf-8")
    (run_dir / "transcript.txt").write_text("viewer run\n", encoding="utf-8")

    metadata = compliance_controller.normalize_run(run_dir, compliance_controller.default_compliance_rules())

    assert metadata["used_extract_py"] is False
    assert metadata["used_view_flag"] is True


def test_summarize_campaign_uses_metadata_for_view_and_parser_counters(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    run_one = iteration_dir / "run-01-example"
    run_two = iteration_dir / "run-02-missing"
    for run_dir, used_view, used_custom in [(run_one, True, True), (run_two, False, False)]:
        metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
        metadata.update(
            {
                "used_view_flag": used_view,
                "used_custom_code": used_custom,
                "status": "failure",
            }
        )
        (run_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        (run_dir / "process_log.md").write_text("logged\n", encoding="utf-8")
        (run_dir / "transcript.txt").write_text("logged\n", encoding="utf-8")

    summary = compliance_controller.summarize_campaign(iteration_dir)

    assert summary["runs_without_persisted_view_usage"] == 1
    assert summary["runs_without_persisted_custom_parser_usage"] == 1


def test_fully_compliant_requires_worker_audit_artifacts(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    run_dir = iteration_dir / "run-01-example"
    compliant_rows = [{"Output Identifier": f"Table 14.2.3.5.{index}", "Title": f"Title {index}"} for index in range(17)]
    (run_dir / "outputs" / "result.json").write_text(json.dumps(compliant_rows, indent=2), encoding="utf-8")
    metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    metadata.update(
        {
            "used_extract_py": True,
            "used_sheet_discovery": True,
            "used_raw_top": True,
            "used_header_row": True,
            "used_custom_code": False,
            "used_view_flag": False,
            "selected_sheet": "Status",
            "identified_header_row": 6,
            "status": "success",
        }
    )
    (run_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    summary = compliance_controller.summarize_campaign(iteration_dir)

    assert summary["fully_compliant_runs"] == 0


def test_normalize_run_coerces_boolish_metadata_fields(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5-mini (copilot)",
    )

    run_dir = iteration_dir / "run-01-example"
    metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    metadata.update(
        {
            "used_extract_py": 1,
            "used_sheet_discovery": 1,
            "used_raw_top": 50,
            "used_header_row": 6,
            "used_custom_code": 0,
            "used_view_flag": 0,
        }
    )
    (run_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    normalized = compliance_controller.normalize_run(run_dir, compliance_controller.default_compliance_rules())

    assert normalized["used_extract_py"] is True
    assert normalized["used_sheet_discovery"] is True
    assert normalized["used_raw_top"] is True
    assert normalized["used_header_row"] is True
    assert normalized["used_custom_code"] is False
    assert normalized["used_view_flag"] is False


def test_normalize_run_recovers_concatenated_metadata_objects(tmp_path):
    iteration_dir = compliance_controller.prepare_campaign(
        workspace_root=tmp_path,
        campaign_slug="gpt5mini-compliance",
        skill_path=Path("C:/skill"),
        input_file=Path("C:/skill/evals/files/file.xlsm"),
        prompts=compatibility_prompts(),
        agent_label="gpt-5-mini",
        model_label="GPT-5 mini (copilot)",
    )

    run_dir = iteration_dir / "run-01-example"
    worker_metadata = {
        "run_id": "run-01-example",
        "prompt_variant": "example",
        "used_extract_py": True,
        "used_sheet_discovery": True,
        "used_raw_top": True,
        "used_header_row": True,
        "used_custom_code": False,
        "used_view_flag": False,
        "selected_sheet": "Status",
        "identified_header_row": 6,
        "output_row_count": 17,
        "output_column_count": 2,
        "output_keys": ["Output Identifier", "Title"],
        "disallowed_patterns_seen": [],
        "status": "success",
        "notes": ["worker metadata"],
    }
    skeleton_metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    (run_dir / "metadata.json").write_text(
        json.dumps(worker_metadata, indent=2) + json.dumps(skeleton_metadata, indent=2),
        encoding="utf-8",
    )

    normalized = compliance_controller.normalize_run(run_dir, compliance_controller.default_compliance_rules())

    assert normalized["status"] == "success"
    assert normalized["selected_sheet"] == "Status"
    assert normalized["identified_header_row"] == 6
    assert any("multiple JSON objects" in note for note in normalized["notes"])


def compatibility_prompts():
    return [
        {
            "id": "run-01",
            "name": "example",
            "prompt": "Extract Mark Lin rows from C:/skill/evals/files/file.xlsm and save Output Identifier plus Title to result.json.",
        },
        {
            "id": "run-02",
            "name": "missing",
            "prompt": "Find Mark Lin rows in C:/skill/evals/files/file.xlsm and save Output Identifier plus Title to result.json.",
        },
    ]