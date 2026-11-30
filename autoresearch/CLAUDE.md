# CLAUDE.md (autoresearch/)

Guidance for Claude Code when working in this folder.

## What this is

A port of karpathy/autoresearch to **skill improvement**. Instead of editing `train.py` to lower `val_bpb`, the agent edits the `openclaw-docs` skill (`../.claude/skills/openclaw-docs/`) to raise an end-to-end eval `score`. **`program.md` is the agent's operating manual.** When asked to "kick off an experiment" or "do the setup", read and follow `program.md`.

## Commands (run from the repo root, `SKILL CREATOR/`)

```bash
python autoresearch/evaluate.py > run.log 2>&1                 # train split, one experiment (~3-8 min, ~$1-3)
python autoresearch/evaluate.py --repeats 2 > run.log 2>&1     # baseline + noise estimate (score_spread)
python autoresearch/evaluate.py --split holdout > holdout.log 2>&1
python autoresearch/evaluate.py --only update-beta,discord-intents   # debug a few evals (not a valid score)
grep "^score:\|^cost_usd:\|^errors:" run.log
```

Requirements: Python 3.10+ (stdlib only), the `claude` CLI logged in. No GPU needed.

## Ownership

- **Fixed (never edit during a run):** `evaluate.py` (harness + metric, pinned models `SUBJECT_MODEL`/`GRADER_MODEL`), `grader_prompt.md`, `evals/train.json`, `evals/holdout.json`. Changing them makes scores incomparable — if they must change, do it on `main` and re-baseline.
- **Mutable (the experiment surface):** everything under `.claude/skills/openclaw-docs/`.
- **Human-edited:** `program.md`.
- **Untracked outputs:** `results.tsv`, `runs/`, `run.log`, `holdout.log`.

## How evaluate.py works

Per eval: copy only the skill into a temp sandbox → `claude -p` with `--setting-sources project --strict-mcp-config --tools Skill,Bash,Read,WebFetch,Grep,Glob` → parse stream-json (skill triggered? final answer, turns, cost) → deterministic checks (trigger/no-trigger, cites an expected source URL, has Sources section) → `claude -p` grader on the assertions. eval score = passed/total checks; `score` = mean over train evals. Holdout details are never printed in the failed-checks list.
