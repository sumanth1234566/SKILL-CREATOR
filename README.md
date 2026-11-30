# SKILL CREATOR

Workspace for building and autonomously improving Claude Code skills.

- `.claude/skills/openclaw-docs/` — skill that answers OpenClaw questions from the live docs at docs.openclaw.ai (the skill being improved).
- `.claude/skills/skill-creator/` — Anthropic's skill-creator skill (authoring, evals, description tuning).
- `autoresearch/` — a port of [karpathy/autoresearch](https://github.com/karpathy/autoresearch) that lets an agent improve `openclaw-docs` overnight against a fixed end-to-end eval. See [autoresearch/README.md](autoresearch/README.md).

## Start an improvement run

```bash
python autoresearch/evaluate.py --repeats 2 > run.log 2>&1   # baseline (optional; the agent does this too)
```

Then, in Claude Code opened at this folder:

> Read autoresearch/program.md and kick off a new experiment.

Kept improvements land as commits on an `autoresearch/<tag>` branch. Review the diff of `.claude/skills/openclaw-docs/` and merge it into `main` when you're happy.
