# autoresearch — skill edition (openclaw-docs)

This is an experiment to have the LLM improve its own skill. It is Karpathy's autoresearch loop, but the "model" being trained is the `openclaw-docs` skill and the "validation loss" is an end-to-end eval score.

## Setup

To set up a new experiment, work with the user to:

1. **Agree on a run tag**: propose a tag based on today's date (e.g. `nov30`). The branch `autoresearch/<tag>` must not already exist — this is a fresh run.
2. **Agree on a budget**: ask for a max number of experiments and/or max dollars (each experiment costs roughly $1–3 and 3–8 minutes). Default if the human doesn't say: **40 experiments**.
3. **Create the branch**: `git checkout -b autoresearch/<tag>` from current `main`.
4. **Read the in-scope files** (all paths relative to the repo root):
   - `autoresearch/README.md` — context.
   - `autoresearch/evaluate.py` — the fixed harness and metric. Do not modify.
   - `autoresearch/grader_prompt.md` — the fixed grader. Do not modify.
   - `autoresearch/evals/train.json` — the eval prompts you are optimizing against. Do not modify.
   - `.claude/skills/openclaw-docs/SKILL.md` and `.claude/skills/openclaw-docs/scripts/openclaw_docs.py` — **the files you modify**.
   - Do **not** read `autoresearch/evals/holdout.json`. It exists to detect overfitting; looking at it defeats that.
5. **Initialize results.tsv** at `autoresearch/results.tsv` with just the header row. The baseline is recorded after the first run.
6. **Confirm and go**.

## Experimentation

Each experiment runs the whole train eval set end-to-end: every prompt is answered by a fresh headless `claude -p` session that has only this skill installed, then graded. Launch it from the repo root:

```
python autoresearch/evaluate.py > run.log 2>&1
```

**What you CAN do:**
- Modify anything under `.claude/skills/openclaw-docs/` — SKILL.md (description/frontmatter, instructions, workflow, answer shape) and `scripts/openclaw_docs.py` (search ranking, synonyms, fetch/outline/section behaviour, output format). You may add new files there (e.g. a `references/` doc or a synonyms table), standard library only.

**What you CANNOT do:**
- Modify `autoresearch/evaluate.py`, `autoresearch/grader_prompt.md` or anything in `autoresearch/evals/`. They are the ground truth.
- **Hard-code eval answers.** The skill must not contain eval-specific facts (e.g. "the beta command is `openclaw update --channel beta`", "Discord needs Message Content Intent") or special-case the eval prompts. Improvements must be *general* — better search, better reading strategy, better answer discipline — so they help on questions nobody wrote down. A static map of OpenClaw docs *structure* (sections, naming conventions, terminology like "cron → Automations") is fine; copying answers is not. The holdout set will expose cheating.
- Add dependencies. `openclaw_docs.py` must stay standard-library Python.

**The goal is simple: get the highest `score`** (mean fraction of passed checks over train evals, 0–1). Checks include: the skill triggers when it should (and not when it shouldn't), the answer cites the right docs page, has a Sources section, and passes LLM-graded assertions about correctness and concision.

**Cost** (`cost_usd`, `avg_turns`) is a soft constraint, like VRAM in the original. Some increase is fine for real gains; doubling cost for +0.01 is not.

**Noise**: the metric is noisy (LLM answers + LLM grader). The baseline run uses `--repeats 2`; `score_spread` estimates noise. Call that the **margin** (use at least 0.02). Only treat a change as an improvement if it beats the current best by more than the margin. If a change looks promising but is within the margin, you may re-run it once and average.

**Simplicity criterion**: All else being equal, simpler is better. A shorter SKILL.md with the same score is a win. A tiny gain that adds a wall of brittle instructions is probably not worth it.

**The first run**: establish the baseline with the skill as-is:
```
python autoresearch/evaluate.py --repeats 2 > run.log 2>&1
```

## Output format

The script prints one line per eval, then the failed train checks, then a summary:

```
---
score:          0.8123
score_spread:   0.0210      (only with --repeats > 1)
triggered:      10/10
false_triggers: 0/1
cost_usd:       1.840
grader_usd:     0.700
avg_turns:      6.2
errors:         0
total_seconds:  412
run_dir:        autoresearch/runs/20261130-152444
```

Read results with:
```
grep "^score:\|^cost_usd:\|^errors:" run.log
```
The `Failed checks:` section in `run.log` tells you what to work on. Per-eval transcripts, answers and grades are in `<run_dir>/train-<id>-r1/` (`answer.md`, `grading.json`, `transcript.jsonl`) — read them to understand *why* something failed (did search miss the page? did it read the right page but answer badly? did it ramble?).

## Logging results

Log every experiment to `autoresearch/results.tsv` (tab-separated). Header and 6 columns:

```
commit	score	holdout	cost_usd	status	description
```

1. git commit hash (short, 7 chars)
2. score (e.g. 0.812300) — use 0.000000 for crashes
3. holdout score if measured this experiment, else `-`
4. cost_usd (subject runs only)
5. status: `keep`, `discard`, or `crash`
6. short description of what the experiment tried

Do not commit `results.tsv` (it is gitignored).

## The experiment loop

LOOP until the budget is used up or the human interrupts:

1. Look at the git state: the current branch/commit.
2. Pick ONE idea, informed by the failed checks and transcripts of the current best. Edit the skill files.
3. `git commit -am "<short description>"` (use `git add` for new files).
4. Run: `python autoresearch/evaluate.py > run.log 2>&1` (redirect everything; do not let it flood your context). Each run takes ~3–8 minutes; if it exceeds 20 minutes, kill it and treat it as a crash.
5. `grep "^score:\|^cost_usd:\|^errors:" run.log`. If empty, it crashed: `tail -n 40 run.log`. If `errors` > 2, it's probably infrastructure (network, rate limit) rather than your change — wait a minute and re-run once.
6. Log it in `results.tsv`.
7. If score improved by more than the margin → keep the commit (advance the branch).
8. If equal within margin → keep only if the change is a simplification; otherwise `git reset --hard HEAD~1`.
9. If worse → `git reset --hard HEAD~1`.
10. Every 5 kept commits, run `python autoresearch/evaluate.py --split holdout > holdout.log 2>&1` and record `holdout_score` in the tsv row of the current best. If train keeps rising while holdout falls, you are overfitting: revert to the last commit where both were good and try more general ideas. Never open the holdout transcripts.

Idea sources when stuck: re-read failing transcripts; check what `search` returned for the user's wording vs the docs' wording; look at how many turns/fetches answers take; try making the description trigger more reliably; try a terser answer shape; try removing instructions to see if they matter; improve `--outline`/`--section` ergonomics; add a docs-terminology table.

**NEVER STOP (within budget)**: Once the loop has begun, do NOT pause to ask the human whether to continue. They may be asleep. Keep going until the agreed budget of experiments/dollars is reached or you are interrupted. When the budget is reached, run the holdout once on the final best commit, print a short summary of the results.tsv (baseline → best, what helped), and stop.
