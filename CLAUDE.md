# CLAUDE.md (SKILL CREATOR)

Guidance for Claude Code when working anywhere in this repo.

## What this is

A workspace for **building Claude Code skills and improving them automatically**.

- `.claude/skills/openclaw-docs/` is the skill currently being improved. It answers OpenClaw questions from the live docs at docs.openclaw.ai, using a stdlib-only Python helper at `scripts/openclaw_docs.py`, and its evals are in `evals/evals.json`.
- `.claude/skills/skill-creator/` is Anthropic's skill-creator skill: it drafts skills, runs evals, benchmarks them and tunes descriptions. It is vendored, so treat it as read-only (see below).
- `autoresearch/` is a port of karpathy/autoresearch that edits `openclaw-docs` to raise an end-to-end eval score. **Before working in that folder, read `autoresearch/CLAUDE.md`.** Its operating manual is `autoresearch/program.md`.

Remote: https://github.com/sumanth1234566/SKILL-CREATOR (`main` tracks `origin/main`).

## Which tool for which job

| Goal | Use |
|---|---|
| Create a new skill, or hand-edit or review an existing one | The `skill-creator` skill (`.claude/skills/skill-creator/SKILL.md`) |
| Improve a skill's trigger description | `skill-creator`'s `scripts/run_loop.py` / `improve_description.py` |
| Improve `openclaw-docs` unattended, for example overnight | `autoresearch/`: "Read autoresearch/program.md and kick off a new experiment." |
| Answer an OpenClaw question | The `openclaw-docs` skill (live docs, not memory) |

## Conventions for skills in this repo

- Every skill lives in its own folder at `.claude/skills/<name>/`, and `SKILL.md` has `name` + `description` frontmatter. Bundled code goes in `scripts/`, eval prompts in `evals/`, and long docs in `references/`.
- Keep skill scripts Python 3.10+ **stdlib-only** so they run in a fresh sandbox without installing anything.
- The `description` decides whether a skill triggers. Make it say what the skill does *and* when to use it.
- Never hard-code answers to specific eval prompts into a skill. That is overfitting, not improvement.
- Run `python .claude/skills/skill-creator/scripts/quick_validate.py .claude/skills/<name>` after editing a skill.

## Ownership

- **Vendored, do not edit:** `.claude/skills/skill-creator/` (upstream Anthropic code). If a change is really needed, make it a deliberate, separate commit and explain why.
- **Fixed during autoresearch runs:** `autoresearch/evaluate.py`, `grader_prompt.md`, `evals/*.json`. See `autoresearch/CLAUDE.md`.
- **Never read** `autoresearch/evals/holdout.json` during a run.

## Git workflow

- `main` stays clean and reviewed. Experiments go on `autoresearch/<tag>` branches. Kept skill changes get merged into `main` after a human reviews them.
- Never commit outputs or secrets: `*.log`, `autoresearch/results.tsv`, `autoresearch/runs/`, `*.stackdump`, `.claude/settings.local.json` (all gitignored).
- Commit or push only when the user asks.

## Environment (Windows)

- Use `python`, not `python3`. Run shell one-liners through the Bash tool (Git Bash) so `grep`/`tail` work as written. Quote paths, because the repo folder name has a space (`SKILL CREATOR`).
- Git Bash sometimes leaves `bash.exe.stackdump` files behind. Delete them and never commit them.
- Requirements: Python 3.10+ and the `claude` CLI logged in (evals shell out to `claude -p`, which costs real money, roughly $1–3 per full eval run).
