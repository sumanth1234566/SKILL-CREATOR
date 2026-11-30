---
name: openclaw-docs
description: Search and read the official OpenClaw documentation (docs.openclaw.ai) to answer questions with cited, up-to-date sources. OpenClaw is the self-hosted Gateway that connects chat apps (Telegram, WhatsApp, Discord, Slack, Signal, iMessage, Teams, Matrix…) to AI coding agents. Use this skill whenever the user asks anything about OpenClaw — installing or configuring the Gateway, channels, plugins, hooks, automations/cron jobs, webhooks, the `openclaw` CLI, agents, auth profiles, config keys, troubleshooting, or architecture — even if they don't say "docs" or "search". Also use it when the user mentions Molty, the OpenClaw Gateway, or `openclaw` commands, or asks how to do something in OpenClaw. Prefer it over answering from memory, because OpenClaw changes quickly and the docs are the source of truth.
---

# OpenClaw Docs Search

OpenClaw changes often, and anything you remember about it may be out of date. Answer from the live docs at https://docs.openclaw.ai and link to the pages you used.

The site publishes an index of about 1,500 pages at `/llms.txt`, with one line per page (title, URL, short description). Every page is also available as clean Markdown at its URL plus `.md`. The bundled script uses both, so you can find the right page and read only the parts you need. Don't load the 35 MB `llms-full.txt`.

## Tool

`scripts/openclaw_docs.py` (Python 3, standard library only). Run it with the path relative to this skill's directory:

```bash
python <skill-dir>/scripts/openclaw_docs.py search "telegram bot setup" -n 8
python <skill-dir>/scripts/openclaw_docs.py fetch https://docs.openclaw.ai/channels/telegram/setup
python <skill-dir>/scripts/openclaw_docs.py fetch https://docs.openclaw.ai/channels/telegram --outline
python <skill-dir>/scripts/openclaw_docs.py fetch https://docs.openclaw.ai/channels/telegram --section "Troubleshooting"
```

- `search`: ranks index entries by keyword overlap with the title, URL path and description. The index is cached for 24 hours; run `refresh` to force a download.
- `fetch`: returns a page as Markdown. Long pages are cut off at 40,000 characters. On a long page, use `--outline` to see the headings, then `--section` to read the part you need.
- Pass full URLs, which `search` prints. Paths like `channels/telegram` also work.

If Python isn't available, the same approach works with any web-fetch tool: read `https://docs.openclaw.ai/llms.txt` to find pages, then fetch `<page-url>.md`.

## Workflow

1. **Search with a few phrasings.** The ranking is keyword-based, so the word the user uses may not be the word the docs use. For example, the docs call cron jobs "Automations", and they say "channel" for a messaging app and "Gateway" for the server. If the top results look weak, search again with synonyms or with the feature's name in the docs. Two or three short searches usually work better than one long query.
2. **Choose pages using the descriptions.** Similar pages often sit next to each other: an overview (`/channels/telegram`), setup (`.../setup`), troubleshooting and CLI reference (`/cli/...`). Pick the type that fits the question. For "how do I", start with setup. For "why isn't X working", start with troubleshooting. For exact flags, go to the CLI reference. Paths under `/refactor/` or `/architecture/` are often proposals and may describe planned behavior, not current behavior. Say so if you rely on one.
3. **Read only what you need.** Fetch the top one to three pages. A page's frontmatter has `read_when` lines that show whether it's the right page. On long pages, read the outline first, then the relevant sections. Follow links inside a page (e.g. `/plugins/hooks`) when they lead to the actual answer.
4. **Answer from what you read.** Give the answer directly, with exact config keys, commands and code blocks copied from the docs. Don't paraphrase them from memory, because small differences (such as `message:received` vs `message_received`) matter. If the docs don't cover something, say so. Don't fill the gap with guesses.
5. **Cite sources.** End with a short **Sources** list of the page URLs you used, without the `.md` suffix, so the user can open them.

## Answer shape

Match the answer to the question. A quick question gets a short answer and one source link. A setup or troubleshooting question gets numbered steps with the commands and config snippets from the docs. Unless the user asks for an overview, don't list the search results back to them; they want the answer, not the search process.
