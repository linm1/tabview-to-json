"""Builds the two eval tasks: input workbooks, prompts and ground truth."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.xlsx_build import write_xlsx  # noqa: E402

QC_COL = "QC Programmer(s)"


def tracker():
    rnd = random.Random(7)
    qc_pool = (["Mark Lin"] * 8 + ["Jane Doe; Mark Lin"] * 2 + ["Mark Lindqvist"] * 3
               + ["Jane Doe"] * 9 + ["Priya Shah"] * 8)
    rnd.shuffle(qc_pool)
    header = ["Output Type", "Output Identifier", "Title", "Population", "Programming QC Method",
              "Main Program Name\n(.r / .sas)", "Output Name", "Main Programmer(s)",
              "QC Program Name\n(.r / .sas)", QC_COL, "QC Status", "Comments"]
    rows, truth = [], []
    for i, qc in enumerate(qc_pool, 1):
        kind = ["Table", "Listing", "Figure"][i % 3]
        oid = f"{kind} 14.{1 + i % 4}.{i}"
        title = f"Summary of {['Demographics', 'Adverse Events', 'Vital Signs', 'Lab Values', 'Exposure'][i % 5]} ({i})"
        status = ["Passed", "In Progress", "Not Started", "Passed with Comments"][i % 4]
        rows.append([kind, oid, title, "SAF", "Independent", f"t_{i:02d}.sas", f"t_{i:02d}.rtf",
                     "Ana Ruiz", f"qc_t_{i:02d}.sas", qc, status, "" if i % 5 else "see log"])
        if "Mark Lin" in [p.strip() for p in qc.split(";")]:
            truth.append({"Output Identifier": oid, "Title": title, "QC Status": status})
    status_sheet = [
        ["Sponsor Project Number:", "", "", "Project Number:", "PX-1042"],
        ["Sponsor Name:", "Acme Bio", "", "Deliverable Type:", "CSR"],
        ["Deliverable Version:", 1, "", "Deliverable Date:", "2026-11-30"],
        ["Tracker Owner:", "Ana Ruiz"],
        [],
        ["", "", "", "", "", "Main Programming", "", "", "QC Programming", "", "", "Biostatistics QC"],
        header,
        *rows,
    ]
    sheets = {
        "_Enable_Macros_": [["Enable macros to use this workbook."]],
        "Instructions": [["How to use this tracker"], ["Fill one row per output. Keep identifiers unique."]],
        "_ListVals": [["Passed"], ["In Progress"], ["Not Started"]],
        "Status": status_sheet,
        "Comments": [["Output Identifier", "Comment", "Author"], ["Table 14.1.1", "Check N", "Jane Doe"]],
    }
    prompt = ("deliverables_tracker.xlsm in the current directory is a study deliverables tracker. "
              "Find every deliverable where Mark Lin is a QC programmer. Save the Output Identifier, Title "
              "and QC Status of those deliverables to marklin_qc.json in the current directory, as a JSON "
              "array with one object per deliverable keyed by those three column names.")
    return {"id": "tracker", "file": "deliverables_tracker.xlsm", "sheets": sheets, "prompt": prompt,
            "out": "marklin_qc.json", "keys": ["Output Identifier", "Title", "QC Status"], "truth": truth}


def adsl():
    rnd = random.Random(11)
    ages = [9, 49, 50, 51, 57, 62, 65, 66, 70, "", 55, 58, 64, 33, 50, 65, 61, 52, 47, 59,
            56, 63, 68, 54, 60, 53, 45, 66, 58, 51]
    rows, truth = [], []
    for i, age in enumerate(ages, 1):
        sex = "F" if i % 3 else "M"
        arm = ["Placebo", "Drug A 10 mg", "Drug A 20 mg"][rnd.randrange(3)]
        saffl = "N" if i % 7 == 0 else "Y"
        uid = f"ACME-101-{i:03d}"
        rows.append([uid, "ACME-101", age, sex, arm, saffl, f"SITE{1 + i % 4}"])
        if sex == "F" and saffl == "Y" and arm != "Placebo" and age != "" and 50 <= age <= 65:
            truth.append({"USUBJID": uid, "AGE": str(age), "ARM": arm})
    sheets = {
        "ADSL": [["USUBJID", "STUDYID", "AGE", "SEX", "ARM", "SAFFL", "SITEID"], *rows],
        "ADAE": [["USUBJID", "AEDECOD", "AESER"], ["ACME-101-001", "HEADACHE", "N"]],
    }
    prompt = ("study.xlsx in the current directory holds ADaM datasets. From ADSL, select female subjects "
              "in the safety population (SAFFL = 'Y') aged 50 to 65 inclusive who are not on Placebo. "
              "Write USUBJID, AGE and ARM for those subjects to adsl_sel.json in the current directory, as a "
              "JSON array of objects keyed by those column names.")
    return {"id": "adsl", "file": "study.xlsx", "sheets": sheets, "prompt": prompt,
            "out": "adsl_sel.json", "keys": ["USUBJID", "AGE", "ARM"], "truth": truth}


TASKS = [tracker(), adsl()]


def build(task, workspace: Path) -> None:
    write_xlsx(workspace / task["file"], task["sheets"])


if __name__ == "__main__":
    for t in TASKS:
        print(t["id"], len(t["truth"]), "expected rows")
