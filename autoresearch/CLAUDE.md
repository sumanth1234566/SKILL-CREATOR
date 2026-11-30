# CLAUDE.md (autoresearch/)

Guidance for Claude Code when working in this folder.

## What this is

A port of karpathy/autoresearch to **skill improvement**. Instead of editing `train.py` to lower `val_bpb`, the agent edits the `openclaw-docs` skill (`../.claude/skills/openclaw-docs/`) to raise an end-to-end eval `score`. **`program.md` is the agent's operating manual.** When asked to "kick off an experiment" or "do the setup", read and follow `program.md`.

## Commands (run from the repo root, `SKILL CREATOR/`)

```bash
python autoresearch/evaluate.py > run.log 2>&1                 # train split, one experiment (~3-8 min, ~$1-3)
python autoresearch/evaluate.py --repeats 2 > run.log 2>&1     # baseline + noise estimate (score_spread)
python autoresearch/evaluate.py --split holdout > holdout.log 2>&1
python autoresearch/evaluate.py --split all --repeats 2        # train + holdout together
python autoresearch/evaluate.py --only update-beta,discord-intents   # debug a few evals (not a valid score)
grep "^score:\|^cost_usd:\|^errors:" run.log
```

Flags: `--split {train,holdout,all}` (default `train`), `--repeats N` (default 1), `--workers N` (parallel evals, default 4; lower it if you hit rate limits), `--only id1,id2`.

Requirements: Python 3.10+ (stdlib only), the `claude` CLI logged in. No GPU needed.

## Windows notes

- This machine is Windows; use `python` (not `python3`). Run commands through the Bash tool (Git Bash) so the `grep`/`tail` one-liners above work as written.
- Git Bash sometimes crashes and leaves `bash.exe.stackdump` files (repo root, skill `scripts/`). They are noise, gitignored — delete them, never commit or copy them into the skill.

## Ownership

- **Fixed (never edit during a run):** `evaluate.py` (harness + metric, pinned models `SUBJECT_MODEL`/`GRADER_MODEL`), `grader_prompt.md`, `evals/train.json`, `evals/holdout.json`. Changing them makes scores incomparable — if they must change, do it on `main` and re-baseline.
- **Mutable (the experiment surface):** everything under `.claude/skills/openclaw-docs/` (stdlib-only Python; no eval-specific hard-coded answers).
- **Human-edited:** `program.md`.
- **Untracked outputs (gitignored):** `autoresearch/results.tsv`, `autoresearch/runs/`, and any `*.log` (`run.log`, `holdout.log`, `baseline.log`).

## Rules that are easy to forget

- **Never read `evals/holdout.json` or holdout transcripts** during a run — it exists to catch overfitting.
- Experiments happen on an `autoresearch/<tag>` branch, never on `main`. One idea per commit; revert with `git reset --hard HEAD~1` when a change doesn't beat the best by more than the noise margin (≥ 0.02).
- Always redirect evaluate.py output to a log file and grep it; don't stream it into context.

## How evaluate.py works

Per eval: copy only the skill into a temp sandbox → `claude -p` with `--setting-sources project --strict-mcp-config --tools Skill,Bash,Read,WebFetch,Grep,Glob` (per-prompt cap $2, 360 s timeout) → parse stream-json (skill triggered? final answer, turns, cost) → deterministic checks (trigger/no-trigger, cites an expected source URL, has Sources section) → `claude -p` grader on the assertions. eval score = passed/total checks; `score` = mean over train evals. Per-eval artifacts land in `autoresearch/runs/<timestamp>/<split>-<id>-r<n>/` (`answer.md`, `grading.json`, `transcript.jsonl`). Holdout details are never printed in the failed-checks list.
