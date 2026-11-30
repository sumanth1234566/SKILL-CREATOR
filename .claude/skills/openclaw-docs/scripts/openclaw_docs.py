#!/usr/bin/env python3
"""Search and read the OpenClaw documentation (https://docs.openclaw.ai).

The docs site publishes /llms.txt, a one-line-per-page index (title, URL,
description) of every page, and serves each page as clean Markdown when ".md"
is appended to its URL. This script ranks the index against a query and
fetches pages as Markdown, so only the pages that matter enter context.

Usage:
  python openclaw_docs.py search "configure telegram channel" [-n 10]
  python openclaw_docs.py fetch /channels/telegram
  python openclaw_docs.py fetch https://docs.openclaw.ai/channels/telegram --outline
  python openclaw_docs.py fetch /channels/telegram --section "Troubleshooting"
  python openclaw_docs.py refresh      # force re-download of the index

Standard library only.
"""

import argparse
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request

BASE = "https://docs.openclaw.ai"
INDEX_URL = BASE + "/llms.txt"
CACHE_TTL = 24 * 3600
USER_AGENT = "openclaw-docs-skill/1.0"
CACHE_DIR = os.environ.get("OPENCLAW_DOCS_CACHE") or os.path.join(
    tempfile.gettempdir(), "openclaw-docs-cache"
)

STOPWORDS = set(
    "a an and are as at be by can do does for from how i in into is it me my of on or "
    "set setup the to up use using via what when where which why with you your openclaw".split()
)

ENTRY_RE = re.compile(r"^- \[(?P<title>[^\]]+)\]\((?P<url>[^)]+)\)(?::\s*(?P<desc>.*))?$")


def _out(text):
    sys.stdout.buffer.write((text + "\n").encode("utf-8", "replace"))


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/markdown, text/plain"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def load_index(force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, "llms.txt")
    fresh = os.path.exists(path) and time.time() - os.path.getmtime(path) < CACHE_TTL
    if force or not fresh:
        try:
            text = _get(INDEX_URL)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except (urllib.error.URLError, OSError) as e:
            if not os.path.exists(path):
                sys.exit(f"Could not download {INDEX_URL}: {e}")
            print(f"[warn] index refresh failed ({e}); using cached copy", file=sys.stderr)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    entries = []
    for line in text.splitlines():
        m = ENTRY_RE.match(line.strip())
        if m and m.group("url").startswith(BASE):
            entries.append({
                "title": m.group("title"),
                "url": m.group("url"),
                "desc": (m.group("desc") or "").strip(),
            })
    return entries


def _stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _tokens(text):
    return [_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def score(entry, terms, phrase):
    title = set(_tokens(entry["title"]))
    path = set(_tokens(entry["url"][len(BASE):].replace("-", " ").replace("/", " ")))
    desc = set(_tokens(entry["desc"]))
    s, hit = 0.0, 0
    for t in terms:
        matched = False
        if t in title:
            s += 3; matched = True
        if t in path:
            s += 2; matched = True
        if t in desc:
            s += 1; matched = True
        if not matched and len(t) >= 4:
            blob = (entry["title"] + " " + entry["url"] + " " + entry["desc"]).lower()
            if t in blob:
                s += 0.5; matched = True
        hit += matched
    if not hit:
        return 0
    s *= hit / len(terms)  # favour pages matching more of the query
    if phrase and phrase in (entry["title"] + " " + entry["desc"]).lower():
        s += 4
    # slight preference for overview pages (shorter paths)
    s -= 0.1 * entry["url"][len(BASE):].count("/")
    return s


def cmd_search(args):
    entries = load_index()
    query = " ".join(args.query)
    terms = list(dict.fromkeys(_tokens(query)))
    if not terms:
        sys.exit("Query has no searchable words.")
    phrase = query.lower().strip() if len(query.split()) > 1 else ""
    ranked = sorted(((score(e, terms, phrase), e) for e in entries), key=lambda x: -x[0])
    ranked = [(s, e) for s, e in ranked if s > 0][: args.n]
    if not ranked:
        _out(f"No index entries matched {query!r}. Try synonyms or broader terms.")
        return
    _out(f"Top {len(ranked)} of {len(entries)} pages for {query!r}:\n")
    for i, (s, e) in enumerate(ranked, 1):
        _out(f"{i}. {e['title']}  [score {s:.1f}]\n   {e['url']}\n   {e['desc']}")


def _md_url(target):
    # Git Bash on Windows rewrites "/channels/x" into "C:/Program Files/Git/channels/x"; undo that.
    target = target.replace("\\", "/")
    m = re.match(r"^[A-Za-z]:/.*?/Git/(?:usr/)?(.*)$", target)
    if m:
        target = m.group(1)
    if target.startswith("http"):
        url = target
    else:
        url = BASE + "/" + target.lstrip("/")
    url = url.split("#")[0].rstrip("/")
    return url if url.endswith(".md") else url + ".md"


def cmd_fetch(args):
    url = _md_url(args.target)
    try:
        text = _get(url)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code} fetching {url}. Check the path with `search` first.")
    except urllib.error.URLError as e:
        sys.exit(f"Could not fetch {url}: {e}")
    _out(f"Source: {url[:-3]}\n")
    lines = text.splitlines()
    if args.outline:
        in_code = False
        for ln in lines:
            if ln.startswith("```"):
                in_code = not in_code
            elif not in_code and re.match(r"#{1,4} ", ln):
                _out(ln)
        return
    if args.section:
        want = args.section.lower()
        start, level, in_code = None, 0, False
        for i, ln in enumerate(lines):
            if ln.startswith("```"):
                in_code = not in_code
                continue
            m = re.match(r"(#{1,6}) (.*)", ln) if not in_code else None
            if not m:
                continue
            if start is None and want in m.group(2).lower():
                start, level = i, len(m.group(1))
            elif start is not None and len(m.group(1)) <= level:
                _out("\n".join(lines[start:i]))
                return
        if start is None:
            sys.exit(f"No heading containing {args.section!r}. Use --outline to list headings.")
        _out("\n".join(lines[start:]))
        return
    if args.max_chars and len(text) > args.max_chars:
        _out(text[: args.max_chars])
        _out(f"\n[... truncated at {args.max_chars} of {len(text)} chars; use --outline/--section or --max-chars 0]")
    else:
        _out(text)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="rank docs pages for a query")
    s.add_argument("query", nargs="+")
    s.add_argument("-n", type=int, default=10, help="number of results (default 10)")
    s.set_defaults(func=cmd_search)
    f = sub.add_parser("fetch", help="fetch a docs page as Markdown")
    f.add_argument("target", help="full URL or path like /channels/telegram")
    f.add_argument("--outline", action="store_true", help="print headings only")
    f.add_argument("--section", help="print only the section whose heading contains this text")
    f.add_argument("--max-chars", type=int, default=40000, help="truncate long pages (0 = no limit)")
    f.set_defaults(func=cmd_fetch)
    r = sub.add_parser("refresh", help="force re-download of the index")
    r.set_defaults(func=lambda a: _out(f"Index refreshed: {len(load_index(force=True))} pages"))
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
