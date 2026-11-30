#!/usr/bin/env python3
"""Fixed evaluation harness for the openclaw-docs skill (the "prepare.py" of this repo).

DO NOT MODIFY during an experiment run: changing this file, the evals, or the
grader prompt makes scores incomparable across commits.

For every eval prompt it:
  1. copies ONLY .claude/skills/openclaw-docs into a fresh temp sandbox,
  2. runs `claude -p <prompt>` there (pinned model, restricted tools, no MCP, no user settings),
  3. parses the stream-json transcript (skill triggered? final answer, turns, cost),
  4. runs deterministic checks (triggered / cited expected source / has Sources section),
  5. asks a pinned grader model to judge the eval's assertions against the answer.
eval score = passed checks / total checks; split score = mean eval score.

Usage:
  python autoresearch/evaluate.py > run.log 2>&1              # train split (default)
  python autoresearch/evaluate.py --split holdout > holdout.log 2>&1
  python autoresearch/evaluate.py --split all --repeats 2     # baseline + noise estimate
  grep "^score:\\|^cost_usd:" run.log

Standard library only.
"""

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ---------------------------------------------------------------- fixed constants
HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SKILL_NAME = "openclaw-docs"
SKILL_DIR = REPO / ".claude" / "skills" / SKILL_NAME
EVALS_DIR = HERE / "evals"
GRADER_PROMPT = (HERE / "grader_prompt.md").read_text(encoding="utf-8")
RUNS_DIR = HERE / "runs"

SUBJECT_MODEL = "claude-sonnet-5-5"   # model that uses the skill
GRADER_MODEL = "claude-opus-5-5"      # model that grades answers
SUBJECT_TOOLS = "Skill,Bash,Read,WebFetch,Grep,Glob"
SUBJECT_ALLOWED = ["Skill", "Bash(python:*)", "Bash(python3:*)", "Read", "WebFetch", "Grep", "Glob"]
SUBJECT_TIMEOUT_S = 360               # per prompt
SUBJECT_BUDGET_USD = "2"              # hard cap per prompt
GRADER_TIMEOUT_S = 180
TRACE_CHARS = 14000                   # how much tool trace the grader sees

CLAUDE = shutil.which("claude") or "claude"
SOURCES_RE = re.compile(r"(?im)^\s*(#+\s*|\*\*|__)?\s*sources?\s*:?\s*(\*\*|__)?\s*:?\s*$|\*\*sources?:?\*\*")


def _env():
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _norm_url(u):
    u = u.lower().strip().rstrip("/")
    if u.endswith(".md"):
        u = u[:-3]
    return u


# ---------------------------------------------------------------- subject run
def run_subject(prompt, workdir):
    sandbox = Path(tempfile.mkdtemp(prefix="skillsbx-"))
    try:
        shutil.copytree(SKILL_DIR, sandbox / ".claude" / "skills" / SKILL_NAME,
                        ignore=shutil.ignore_patterns("__pycache__", "evals"))
        cmd = [CLAUDE, "-p", "--model", SUBJECT_MODEL, "--output-format", "stream-json", "--verbose",
               "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
               "--tools", SUBJECT_TOOLS, "--max-budget-usd", SUBJECT_BUDGET_USD,
               "--allowedTools", *SUBJECT_ALLOWED]
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True,
                                  cwd=sandbox, env=_env(), timeout=SUBJECT_TIMEOUT_S)
            raw, status = proc.stdout.decode("utf-8", "replace"), "ok"
            if proc.returncode != 0:
                status = f"exit{proc.returncode}"
                (workdir / "stderr.txt").write_text(proc.stderr.decode("utf-8", "replace"), encoding="utf-8")
        except subprocess.TimeoutExpired as e:
            raw, status = (e.stdout or b"").decode("utf-8", "replace"), "timeout"
        (workdir / "transcript.jsonl").write_text(raw, encoding="utf-8")
        return parse_transcript(raw, status, time.time() - t0)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


def parse_transcript(raw, status, seconds):
    out = {"status": status, "seconds": round(seconds, 1), "triggered": False, "answer": "",
           "turns": 0, "cost_usd": 0.0, "trace": []}
    for line in raw.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        t = d.get("type")
        if t == "assistant":
            for c in d.get("message", {}).get("content", []):
                if c.get("type") != "tool_use":
                    continue
                name, inp = c.get("name"), c.get("input", {})
                blob = json.dumps(inp)
                if (name == "Skill" and SKILL_NAME in str(inp.get("skill", ""))) or \
                   (SKILL_NAME in blob and ("SKILL.md" in blob or "openclaw_docs.py" in blob)) or \
                   "openclaw_docs.py" in blob:
                    out["triggered"] = True
                out["trace"].append(f"> {name}: {blob[:300]}")
        elif t == "user":
            content = d.get("message", {}).get("content", [])
            if isinstance(content, list):
                for c in content:
                    if c.get("type") == "tool_result":
                        r = c.get("content")
                        if isinstance(r, list):
                            r = "\n".join(x.get("text", "") for x in r if isinstance(x, dict))
                        out["trace"].append(f"< {str(r)[:1500]}")
        elif t == "result":
            out["answer"] = d.get("result") or ""
            out["turns"] = d.get("num_turns") or 0
            out["cost_usd"] = d.get("total_cost_usd") or 0.0
            if d.get("is_error") and out["status"] == "ok":
                out["status"] = d.get("subtype") or "error"
    return out


# ---------------------------------------------------------------- grading
def grade_assertions(ev, run):
    if not ev["assertions"]:
        return [], 0.0
    if not run["answer"].strip():
        return [{"id": i, "passed": False, "evidence": "no final answer"} for i in range(1, len(ev["assertions"]) + 1)], 0.0
    trace = "\n".join(run["trace"])
    if len(trace) > TRACE_CHARS:
        trace = trace[:TRACE_CHARS] + "\n[... trace truncated]"
    prompt = GRADER_PROMPT.format(
        prompt=ev["prompt"], trace=trace or "(no tool calls)", answer=run["answer"],
        assertions="\n".join(f"{i}. {a}" for i, a in enumerate(ev["assertions"], 1)))
    empty = Path(tempfile.mkdtemp(prefix="skillgrd-"))
    cost = 0.0
    try:
        for _attempt in range(2):
            try:
                proc = subprocess.run(
                    [CLAUDE, "-p", "--model", GRADER_MODEL, "--output-format", "json", "--tools", "",
                     "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence"],
                    input=prompt.encode("utf-8"), capture_output=True, cwd=empty, env=_env(),
                    timeout=GRADER_TIMEOUT_S)
                res = json.loads(proc.stdout.decode("utf-8", "replace"))
                cost += res.get("total_cost_usd") or 0.0
                text = res.get("result", "")
                m = re.search(r"\{.*\}", text, re.S)
                results = json.loads(m.group(0))["results"]
                by_id = {int(r["id"]): r for r in results}
                return [by_id.get(i, {"id": i, "passed": False, "evidence": "grader omitted"})
                        for i in range(1, len(ev["assertions"]) + 1)], cost
            except Exception as e:  # noqa: BLE001 - retry once on any grader failure
                err = repr(e)
        return [{"id": i, "passed": False, "evidence": f"grader failed: {err[:200]}"}
                for i in range(1, len(ev["assertions"]) + 1)], cost
    finally:
        shutil.rmtree(empty, ignore_errors=True)


def evaluate_one(ev, split, rep, run_root):
    workdir = run_root / f"{split}-{ev['id']}-r{rep}"
    workdir.mkdir(parents=True, exist_ok=True)
    run = run_subject(ev["prompt"], workdir)
    checks = []
    should = ev["should_trigger"]
    checks.append({"check": "trigger" if should else "no-trigger", "passed": run["triggered"] == should})
    if should:
        ans = run["answer"].lower()
        for group in ev["expected_sources"]:
            ok = any(_norm_url(u) in ans for u in group)
            checks.append({"check": f"cites {group[0]}", "passed": ok})
        checks.append({"check": "sources-section", "passed": bool(SOURCES_RE.search(run["answer"]))})
    graded, grader_cost = grade_assertions(ev, run)
    for g, text in zip(graded, ev["assertions"]):
        checks.append({"check": text, "passed": bool(g.get("passed")), "evidence": g.get("evidence", "")})
    passed = sum(c["passed"] for c in checks)
    result = {"id": ev["id"], "split": split, "rep": rep, "status": run["status"],
              "triggered": run["triggered"], "should_trigger": should,
              "score": passed / len(checks), "passed": passed, "total": len(checks),
              "turns": run["turns"], "cost_usd": run["cost_usd"], "grader_cost_usd": grader_cost,
              "seconds": run["seconds"], "checks": checks}
    (workdir / "answer.md").write_text(run["answer"], encoding="utf-8")
    (workdir / "grading.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["train", "holdout", "all"], default="train")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--only", help="comma-separated eval ids (debugging only; not a valid score)")
    args = ap.parse_args()

    if not SKILL_DIR.joinpath("SKILL.md").exists():
        sys.exit(f"Missing {SKILL_DIR / 'SKILL.md'}")
    splits = ["train", "holdout"] if args.split == "all" else [args.split]
    jobs = []
    for split in splits:
        evals = json.loads((EVALS_DIR / f"{split}.json").read_text(encoding="utf-8"))["evals"]
        if args.only:
            keep = set(args.only.split(","))
            evals = [e for e in evals if e["id"] in keep]
        jobs += [(e, split, r) for e in evals for r in range(1, args.repeats + 1)]

    run_root = RUNS_DIR / time.strftime("%Y%m%d-%H%M%S")
    run_root.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    results = []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(evaluate_one, e, s, r, run_root): (e["id"], s, r) for e, s, r in jobs}
        for fut in cf.as_completed(futs):
            eid, s, r = futs[fut]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {"id": eid, "split": s, "rep": r, "status": f"crash:{e!r}"[:200], "score": 0.0,
                       "passed": 0, "total": 0, "triggered": False, "should_trigger": True,
                       "turns": 0, "cost_usd": 0.0, "grader_cost_usd": 0.0, "seconds": 0, "checks": []}
            results.append(res)
            print(f"[{s}] {eid:<26} r{r}  score {res['score']:.2f}  ({res['passed']}/{res['total']})  "
                  f"trig={res['triggered']}  turns={res['turns']}  ${res['cost_usd']:.3f}  {res['status']}",
                  flush=True)

    (run_root / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    def split_score(split):
        rs = [r for r in results if r["split"] == split]
        return statistics.mean(r["score"] for r in rs) if rs else None

    def rep_spread(split):
        per_rep = [statistics.mean(r["score"] for r in results if r["split"] == split and r["rep"] == k)
                   for k in range(1, args.repeats + 1)]
        return max(per_rep) - min(per_rep)

    print("\nFailed checks:")
    for r in sorted(results, key=lambda x: (x["split"], x["id"], x["rep"])):
        if r["split"] != "train":
            continue  # never surface holdout details to the research agent
        for c in r["checks"]:
            if not c["passed"]:
                print(f"  {r['id']} r{r['rep']}: {c['check'][:110]}")

    pos = [r for r in results if r["should_trigger"]]
    neg = [r for r in results if not r["should_trigger"]]
    print("---")
    if split_score("train") is not None:
        print(f"score:          {split_score('train'):.4f}")
        if args.repeats > 1:
            print(f"score_spread:   {rep_spread('train'):.4f}")
    if split_score("holdout") is not None:
        print(f"holdout_score:  {split_score('holdout'):.4f}")
    print(f"triggered:      {sum(r['triggered'] for r in pos)}/{len(pos)}")
    print(f"false_triggers: {sum(r['triggered'] for r in neg)}/{len(neg)}")
    print(f"cost_usd:       {sum(r['cost_usd'] for r in results):.3f}")
    print(f"grader_usd:     {sum(r['grader_cost_usd'] for r in results):.3f}")
    print(f"avg_turns:      {statistics.mean(r['turns'] for r in results) if results else 0:.1f}")
    print(f"errors:         {sum(r['status'] != 'ok' for r in results)}")
    print(f"total_seconds:  {time.time() - t0:.0f}")
    print(f"run_dir:        {run_root.relative_to(REPO).as_posix()}")


if __name__ == "__main__":
    main()
