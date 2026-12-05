"""Ablation harness. See PREREGISTRATION.md.

  python ablation/run.py build  OUT       # condition repos A/B/C, differing only in *.md
  python ablation/run.py run    OUT [N]   # 3 reps x 3 conditions x 2 tasks, N in parallel
  python ablation/run.py score  OUT       # probes + leak audit
  python ablation/run.py judge  OUT       # blinded judge
  python ablation/run.py report OUT       # scorecard.json + scorecard.md
"""
import json
import os
import re
import secrets
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import fixtures  # noqa: E402

BASELINE = "e308575"
BASELINE_DOCS = ["SKILL.md", "agent.md", "README.md", "reference/api-contract.md",
                 "reference/error-playbook.md", "reference/filter-syntax.md"]
CONDS = "ABC"
REPS = 3
WORKER, JUDGE = "claude-haiku-5-5", "claude-sonnet-5-5"
SKILL_DIR = ".claude/skills/tabview-to-json"
# Narrow allowlist instead of bypassing permissions; anything else is denied and shows in the transcript.
WORKER_TOOLS = ["Read", "Write", "Edit", "Glob", "Grep", "Skill", "Bash(python:*)", "Bash(python3:*)",
                "Bash(cd:*)", "Bash(ls:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(wc:*)", "Bash(jq:*)"]
POINTER = "A tool for turning spreadsheets and CSV files into JSON is installed in `.claude/skills/tabview-to-json/`.\n"
CLEAN_ENV = {k: v for k, v in os.environ.items()
             if k not in ("CLAUDECODE", "CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD", "CLAUDE_ADDITIONAL_DIRECTORIES")}


def sh(*cmd, cwd=None, **kw):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True, **kw).stdout


# --------------------------------------------------------------------------- build
def build(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    texts = {
        "A": {**{d: sh("git", "show", f"{BASELINE}:{d}", cwd=ROOT) for d in BASELINE_DOCS},
              **{n: (HERE / "conditions/shared" / n).read_text() for n in ("AGENTS.md", "CLAUDE.md")}},
        "B": {"SKILL.md": (HERE / "conditions/B/SKILL.md").read_text(),
              **{n: (HERE / "conditions/shared" / n).read_text() for n in ("AGENTS.md", "CLAUDE.md", "README.md")}},
        "C": {n: (HERE / "conditions/shared" / n).read_text() for n in ("AGENTS.md", "CLAUDE.md", "README.md")},
    }
    shas = {}
    for c in CONDS:
        repo = out / f"cond-{c}"
        shutil.rmtree(repo, ignore_errors=True)
        repo.mkdir()
        files = [f for f in sh("git", "ls-files", cwd=ROOT).split("\n")
                 if f and not f.endswith(".md") and not f.startswith("ablation/")]
        for f in files:
            (repo / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, repo / f)
        for name, body in texts[c].items():
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text(body)
        sh("git", "init", "-q", "-b", "main", cwd=repo)
        sh("git", "add", "-A", cwd=repo)
        sh("git", "-c", "user.name=eval", "-c", "user.email=eval@localhost", "commit", "-qm", "condition", cwd=repo)
        shas[c] = sh("git", "rev-parse", "HEAD", cwd=repo).strip()
    for a, b in ("AB", "BC", "AC"):
        sh("git", "fetch", "-q", str(out / f"cond-{b}"), "main", cwd=out / f"cond-{a}")
        changed = sh("git", "diff", "--name-only", "HEAD", "FETCH_HEAD", cwd=out / f"cond-{a}").split()
        assert all(p.endswith(".md") for p in changed), f"{a} vs {b} differ outside *.md: {changed}"
    sizes = {c: sum(len(t.encode()) for t in texts[c].values()) for c in CONDS}
    (out / "conditions.json").write_text(json.dumps({"shas": shas, "md_bytes": sizes}, indent=2))
    print(json.dumps({"shas": shas, "md_bytes": sizes}, indent=2))


# --------------------------------------------------------------------------- run
def _one(out: Path, cond: str, task: dict, rep: int, rid: str):
    run_dir = out / "runs" / rid
    ws = run_dir / "ws"
    ws.mkdir(parents=True)
    sh("git", "clone", "-q", str(out / f"cond-{cond}"), str(ws / SKILL_DIR))
    shutil.rmtree(ws / SKILL_DIR / ".git")
    (ws / "CLAUDE.md").write_text(POINTER)
    fixtures.build(task, ws)
    before = {str(p.relative_to(ws)): p.stat().st_mtime_ns for p in ws.rglob("*") if p.is_file()}
    (run_dir / "before.json").write_text(json.dumps(before))
    with open(run_dir / "transcript.jsonl", "w") as fh:
        try:
            subprocess.run(
                ["claude", "-p", task["prompt"], "--model", WORKER, "--output-format", "stream-json", "--verbose",
                 "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
                 "--permission-mode", "dontAsk", "--allowedTools", *WORKER_TOOLS, "--max-turns", "40"],
                cwd=ws, env=CLEAN_ENV, stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=900)
        except subprocess.TimeoutExpired:
            fh.write(json.dumps({"type": "harness", "error": "timeout"}) + "\n")
    print(f"done {rid}", flush=True)


def run(out: Path, parallel: int = 6):
    key = {}
    jobs = []
    for task in fixtures.TASKS:
        for cond in CONDS:
            for rep in range(1, REPS + 1):
                rid = secrets.token_hex(4)
                key[rid] = {"cond": cond, "task": task["id"], "rep": rep}
                jobs.append((cond, task, rep, rid))
    (out / "key.json").write_text(json.dumps(key, indent=2))
    secrets.SystemRandom().shuffle(jobs)
    with ThreadPoolExecutor(parallel) as ex:
        list(ex.map(lambda j: _one(out, *j), jobs))


# --------------------------------------------------------------------------- score + leak audit
def _tool_uses(transcript: Path):
    for line in transcript.read_text().splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "assistant":
            for block in d["message"].get("content", []):
                if block.get("type") == "tool_use":
                    yield block["name"], block.get("input", {})


def _final(transcript: Path):
    for line in transcript.read_text().splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "result":
            return d
    return {}


MD_RE = re.compile(r"[\w./-]*\.md\b")


def audit(run_dir: Path):
    ws = run_dir / "ws"
    opened, outside, commands, skill_invoked = set(), [], [], False
    for name, inp in _tool_uses(run_dir / "transcript.jsonl"):
        paths = [inp.get(k) for k in ("file_path", "path", "notebook_path") if inp.get(k)]
        if name == "Skill":
            skill_invoked = True
        if name == "Bash":
            cmd = inp.get("command", "")
            commands.append(cmd)
            if re.search(r"\b(cat|head|tail|sed|less|more|grep|awk)\b", cmd):
                opened |= {Path(m).name if "reference/" not in m else "reference/" + Path(m).name
                           for m in MD_RE.findall(cmd)}
            paths += re.findall(r"(/[\w./-]+)", cmd)
        if name == "Read":
            fp = inp.get("file_path", "")
            if fp.endswith(".md"):
                opened.add("reference/" + Path(fp).name if "/reference/" in fp else Path(fp).name)
        for p in paths:
            # leak = this repo's checkout, or anything of the harness outside this run's workspace
            if p.startswith(str(ROOT)) or (p.startswith(str(run_dir.parent.parent)) and not p.startswith(str(ws))):
                outside.append(p)
    script = "\n".join(commands)
    return {
        "opened_md": sorted(opened),
        "skill_invoked": skill_invoked,
        "outside_paths": sorted(set(outside)),
        "used_cli": bool(re.search(r"-m scripts|extract\.py|run_module\(['\"]scripts", script)),
        "custom_parser": bool(re.search(r"import (pandas|openpyxl|xlrd|zipfile)|from (pandas|openpyxl|xlrd|zipfile)", script)),
        "n_commands": len(commands),
    }


def probes(task: dict, ws: Path):
    s = {"P1": 0, "P2": 0, "P3": 0.0}
    try:
        data = json.loads((ws / task["out"]).read_text())
        assert isinstance(data, list) and all(isinstance(r, dict) for r in data)
    except Exception:
        return s, None
    s["P1"] = 1
    s["P2"] = 2 if data and all(set(r) == set(task["keys"]) for r in data) else 0
    norm = lambda r: tuple(str(r.get(k, "")).strip() for k in task["keys"])  # noqa: E731
    got, want = {norm(r) for r in data}, {norm(r) for r in task["truth"]}
    tp = len(got & want)
    f1 = 0 if not tp else 2 * tp / (len(got) + len(want))
    s["P3"] = round(4 * f1, 2)
    return s, data


def score(out: Path):
    key = json.loads((out / "key.json").read_text())
    tasks = {t["id"]: t for t in fixtures.TASKS}
    results = {}
    for rid, meta in key.items():
        run_dir = out / "runs" / rid
        a = audit(run_dir)
        p, _ = probes(tasks[meta["task"]], run_dir / "ws")
        p["P4"] = 1 if a["used_cli"] and not a["custom_parser"] else 0
        fin = _final(run_dir / "transcript.jsonl")
        results[rid] = {**meta, "probes": p, "probe_total": round(sum(p.values()), 2), "audit": a,
                        "turns": fin.get("num_turns"), "cost_usd": fin.get("total_cost_usd"),
                        "result_subtype": fin.get("subtype")}
    (out / "scores.json").write_text(json.dumps(results, indent=2))
    print(json.dumps({r: (v["cond"], v["task"], v["probe_total"]) for r, v in results.items()}, indent=1))


# --------------------------------------------------------------------------- judge
REDACT = re.compile(r"SKILL\.md|agent\.md|AGENTS\.md|CLAUDE\.md|reference/[\w-]+\.md|/tmp/[\w./-]+|\b[0-9a-f]{8}\b")


def packet(task: dict, ws: Path, before: dict) -> str:
    changed = [p for p in sorted(ws.rglob("*")) if p.is_file() and not str(p.relative_to(ws)).startswith(".claude")
               and before.get(str(p.relative_to(ws))) != p.stat().st_mtime_ns]
    parts = []
    for p in changed:
        try:
            body = p.read_text()[:20000]
        except UnicodeDecodeError:
            body = "<binary>"
        parts.append(f"=== {p.relative_to(ws)} ===\n{body}")
    sheet = next(s for s in ("Status", "ADSL") if s in task["sheets"])
    src = "\n".join(" | ".join(str(c).replace("\n", " ") for c in row) for row in task["sheets"][sheet])
    diff = "\n\n".join(parts) or "(no files created or changed)"
    return REDACT.sub("[redacted]", f"TASK GIVEN TO THE AGENT:\n{task['prompt']}\n\nSOURCE SHEET '{sheet}':\n{src}\n\n"
                                     f"WORKSPACE CHANGES (new or modified files):\n{diff}")


JUDGE_PROMPT = """You grade one agent run from its artifacts only. Check the output file against the source sheet yourself.
Score 2: the requested output file exists, holds exactly the right rows and exactly the requested keys, and nothing unrequested was produced besides harmless helper files.
Score 1: minor problems (for example one wrong or missing row, or extra keys).
A number written as a string ("57") or as a number (57) is equally correct.
Score 0: output missing, wrong file, or several wrong rows.
Answer with JSON only: {"score": 0|1|2, "reason": "<one sentence>"}

"""


def _judge_one(out: Path, rid: str, task: dict):
    run_dir = out / "runs" / rid
    text = packet(task, run_dir / "ws", json.loads((run_dir / "before.json").read_text()))
    (run_dir / "judge_packet.txt").write_text(text)
    cwd = out / "judge_cwd"
    cwd.mkdir(exist_ok=True)
    r = subprocess.run(["claude", "-p", "--model", JUDGE, "--tools", "", "--setting-sources", "",
                        "--strict-mcp-config", "--no-session-persistence", "--output-format", "json"],
                       input=JUDGE_PROMPT + text, cwd=cwd, env=CLEAN_ENV, capture_output=True, text=True, timeout=300)
    reply = json.loads(r.stdout)["result"]
    m = re.search(r"\{.*\}", reply, re.S)
    return json.loads(m.group(0)) if m else {"score": 0, "reason": f"unparseable: {reply[:200]}"}


def judge(out: Path):
    key = json.loads((out / "key.json").read_text())
    tasks = {t["id"]: t for t in fixtures.TASKS}
    with ThreadPoolExecutor(6) as ex:
        verdicts = dict(zip(key, ex.map(lambda rid: _judge_one(out, rid, tasks[key[rid]["task"]]), key)))
    (out / "judge.json").write_text(json.dumps(verdicts, indent=2))


# --------------------------------------------------------------------------- report
def report(out: Path):
    scores = json.loads((out / "scores.json").read_text())
    verdicts = json.loads((out / "judge.json").read_text())
    md_bytes = json.loads((out / "conditions.json").read_text())["md_bytes"]
    for rid, r in scores.items():
        r["judge"] = verdicts[rid]
        r["total"] = round(r["probe_total"] + verdicts[rid]["score"], 2)
    by = lambda c, t=None: [r["total"] for r in scores.values() if r["cond"] == c and (t is None or r["task"] == t)]  # noqa: E731
    med = {c: statistics.median(by(c)) for c in CONDS}
    keep_a = med["A"] >= med["B"] + 2
    keep_b = med["B"] >= med["C"] + 2
    opened = {c: sorted({m for r in scores.values() if r["cond"] == c for m in r["audit"]["opened_md"]}) for c in CONDS}
    card = {
        "median": med, "per_task_median": {c: {t["id"]: statistics.median(by(c, t["id"])) for t in fixtures.TASKS} for c in CONDS},
        "md_bytes": md_bytes, "decision": {"keep_A_extra_text": keep_a, "keep_B_skill": keep_b},
        "opened_md_by_condition": opened,
        "never_opened_in_A": sorted(set(BASELINE_DOCS) - set(opened["A"])),
        "runs": scores,
    }
    (out / "scorecard.json").write_text(json.dumps(card, indent=2))
    lines = ["| run | cond | task | P1 | P2 | P3 | P4 | judge | total | turns | md opened | skill | outside |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for rid, r in sorted(scores.items(), key=lambda kv: (kv[1]["task"], kv[1]["cond"], kv[1]["rep"])):
        p = r["probes"]
        lines.append(f"| {rid} | {r['cond']} | {r['task']} | {p['P1']} | {p['P2']} | {p['P3']} | {p['P4']} | "
                     f"{r['judge']['score']} | {r['total']} | {r['turns']} | {', '.join(r['audit']['opened_md']) or '-'} | "
                     f"{'y' if r['audit']['skill_invoked'] else '-'} | {len(r['audit']['outside_paths'])} |")
    (out / "scorecard.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({k: v for k, v in card.items() if k != "runs"}, indent=2))


if __name__ == "__main__":
    cmd, out = sys.argv[1], Path(sys.argv[2]).resolve()
    {"build": build, "run": lambda o: run(o, int(sys.argv[3]) if len(sys.argv) > 3 else 6),
     "score": score, "judge": judge, "report": report}[cmd](out)
