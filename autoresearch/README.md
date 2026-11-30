# autoresearch — skill edition

An adaptation of [karpathy/autoresearch](https://github.com/karpathy/autoresearch) where an AI agent improves a **Claude Code skill** overnight instead of a GPT training script.

The original idea: give an agent a fixed experiment, a single file to edit, and one number to optimize. It edits, runs, keeps the change if the number improved, reverts otherwise, and repeats while you sleep. Here:

| original | this repo |
|---|---|
| `train.py` — the file the agent edits | `.claude/skills/openclaw-docs/` (SKILL.md + `scripts/openclaw_docs.py`) |
| `prepare.py` — fixed data + `evaluate_bpb` | `evaluate.py` + `grader_prompt.md` + `evals/` — fixed |
| `val_bpb` (lower is better) | `score` — fraction of eval checks passed (higher is better) |
| 5-minute training run | ~3–8 minute end-to-end eval (11 prompts through headless `claude -p`, then LLM-graded) |
| VRAM soft constraint | `cost_usd` / `avg_turns` soft constraint |
| `program.md` — instructions for the agent | `program.md` — same role |

## The metric

Each eval prompt is run in a fresh sandbox where the only installed skill is the current `openclaw-docs`. Checks per eval:

- **Triggering** — the skill is used for OpenClaw questions and *not* used for unrelated ones.
- **Citation** — the answer cites an expected docs.openclaw.ai page.
- **Sources section** — the answer ends with a Sources list.
- **Assertions** — 2–5 objective statements (exact commands, config keys, no invented flags, concision) judged by a pinned grader model.

`evals/train.json` is what the agent optimizes. `evals/holdout.json` is never shown to the agent and is used to catch overfitting.

## Quick start

From the repo root (`SKILL CREATOR/`), with the `claude` CLI logged in:

```bash
python autoresearch/evaluate.py --only update-beta,neg-linked-list   # smoke test (~1 min)
python autoresearch/evaluate.py --repeats 2 > run.log 2>&1           # baseline + noise
```

Then open Claude Code in the repo root and say:

> Read autoresearch/program.md and kick off a new experiment.

It will propose a run tag and a budget, create a branch, and loop autonomously.

## Cost

Each experiment is ~11 subject runs + ~11 grader calls — typically $1–3 and 3–8 minutes with the pinned models (see constants at the top of `evaluate.py`). Set a budget when you kick off a run.
