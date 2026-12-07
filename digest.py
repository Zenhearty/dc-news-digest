#!/usr/bin/env python3
"""dc-news-digest — a daily data-center industry digest powered by Grok Live Search.

Calls the xAI Responses API with web_search and x_search tools enabled,
asks Grok for the last 24 hours of data-center industry news, and renders
the result as a dated Markdown digest (plus optional HTML and a JSON index).

Usage:
    python3 digest.py              # live run (needs XAI_API_KEY)
    python3 digest.py --demo       # render from the bundled fixture, no key needed
    python3 digest.py --html       # also write an HTML version
    python3 digest.py --lang ja    # Japanese digest

Configuration, in priority order: CLI flags > environment variables / .env
file > config.json > built-in defaults.

    XAI_API_KEY   your xAI API key (https://console.x.ai)
    XAI_MODEL     model name, default: grok-4
    DIGEST_LANG   "en" (default) or "ja"
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request
import urllib.error

API_URL = "https://api.x.ai/v1/responses"
DEFAULT_MODEL = "grok-4"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DEFAULT_TOPICS = [
    "hyperscaler data center construction and expansion (Microsoft, Google, Amazon, Meta, Oracle)",
    "data center projects in Japan and APAC",
    "data center outages, incidents and post-mortems",
    "power and cooling technology (liquid cooling, UPS, generators, grid connections)",
    "data center investment, M&A and major contracts",
]

PROMPT_TEMPLATE = """You are the editor of a daily data-center industry digest for a \
critical-environment engineer working in leased hyperscale data centers in Japan.

Search the web and X for data-center industry news published in the last 24 hours \
(today is {date}). Cover these topics where there is real news:
{topics}

Write the digest in {language}. Rules:
- Only include items you actually found in search results. Never invent news.
- Group items under short section headings that match the topics above.
- Each item: a bold headline, 2-3 sentences of summary, and the source link.
- Prefer primary and reputable trade sources (company blogs, Data Center Dynamics,
  Data Center Frontier, Nikkei, Reuters) over aggregators.
- If a topic has no real news in the last 24 hours, omit that section entirely.
- End with a one-line "Why it matters" for the single most important story.
- Output Markdown only, no preamble.
"""


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

def load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader (KEY=VALUE per line); real env vars win."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config() -> dict:
    """Read config.json if present; fall back to built-in defaults."""
    config = {"topics": DEFAULT_TOPICS, "model": DEFAULT_MODEL, "language": "en"}
    path = os.path.join(BASE_DIR, "config.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            config.update(json.load(fh))
    return config


# --------------------------------------------------------------------------
# Grok API
# --------------------------------------------------------------------------

def build_prompt(today: dt.date, language: str, topics: list[str]) -> str:
    topic_lines = "\n".join(f"- {t}" for t in topics)
    return PROMPT_TEMPLATE.format(
        date=today.isoformat(),
        topics=topic_lines,
        language="Japanese" if language == "ja" else "English",
    )


def call_grok(api_key: str, model: str, prompt: str, use_search: bool = True) -> str:
    """Call the xAI Responses API and return the generated text.

    With use_search=True the web_search and x_search tools are enabled
    (Grok Live Search). With False it is a plain completion, used by the
    weekly roll-up where the source material is supplied in the prompt.
    """
    payload: dict = {
        "model": model,
        "input": [{"role": "user", "content": prompt}],
    }
    if use_search:
        payload["tools"] = [{"type": "web_search"}, {"type": "x_search"}]
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"xAI API error {exc.code}: {body}") from exc

    parts: list[str] = []
    for item in data.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") == "output_text":
                parts.append(content.get("text", ""))
    if not parts and isinstance(data.get("output_text"), str):
        parts.append(data["output_text"])
    text = "\n".join(p for p in parts if p).strip()
    if not text:
        raise SystemExit("xAI API returned no text output.")
    return text


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def render_digest(body_md: str, today: dt.date, model: str, demo: bool = False) -> str:
    header = f"# Data Center News Digest — {today.isoformat()}\n"
    note = "\n> Demo output rendered from a bundled fixture (not live search).\n" if demo else ""
    footer = f"\n\n---\nGenerated by dc-news-digest using {model} with Grok Live Search.\n"
    return header + note + "\n" + body_md.strip() + footer


_LINK_RE = re.compile(r"\((https?://[^)\s]+)\)")
_HEADLINE_RE = re.compile(r"^\*\*(.+?)\*\*")


def extract_index(body_md: str, today: dt.date) -> dict:
    """Extract sections, headlines and source links from a digest body.

    Produces the machine-readable index entry for this date, so downstream
    tools (weekly roll-up, a future web front-end) don't need to re-parse
    prose with an LLM.
    """
    sections: list[dict] = []
    current: dict | None = None
    for line in body_md.splitlines():
        line = line.strip()
        if line.startswith("## "):
            current = {"section": line[3:].strip(), "items": []}
            sections.append(current)
            continue
        m = _HEADLINE_RE.match(line)
        if m and current is not None:
            link = _LINK_RE.search(line)
            current["items"].append({
                "headline": m.group(1).strip(),
                "source": link.group(1) if link else None,
            })
        elif current is not None and current["items"]:
            # A source link on the lines following the headline still counts.
            link = _LINK_RE.search(line)
            if link and current["items"][-1]["source"] is None:
                current["items"][-1]["source"] = link.group(1)
    return {"date": today.isoformat(), "sections": sections}


def update_index(index_path: str, entry: dict) -> None:
    """Insert or replace this date's entry in the JSON index file."""
    index: dict = {}
    if os.path.exists(index_path):
        with open(index_path, encoding="utf-8") as fh:
            index = json.load(fh)
    index[entry["date"]] = entry
    with open(index_path, "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=2, sort_keys=True)


def md_to_html(md: str) -> str:
    """A deliberately small Markdown-to-HTML converter for digest files.

    Handles exactly what the digest format uses: #/## headings, **bold**,
    [text](url) links, - list items and paragraphs.
    """
    out: list[str] = []
    for raw in md.splitlines():
        line = raw.strip()
        if not line:
            continue
        esc = html.escape(line)
        esc = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc)
        esc = re.sub(r"\[(.+?)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', esc)
        if line.startswith("## "):
            out.append(f"<h2>{esc[3:]}</h2>")
        elif line.startswith("# "):
            out.append(f"<h1>{esc[2:]}</h1>")
        elif line.startswith("- "):
            out.append(f"<li>{esc[2:]}</li>")
        elif line.startswith("> "):
            out.append(f"<blockquote>{esc[2:]}</blockquote>")
        elif line == "---":
            out.append("<hr>")
        else:
            out.append(f"<p>{esc}</p>")
    return "\n".join(out)


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Data Center News Digest — {date}</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 44rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.6; }}
  h1 {{ font-size: 1.5rem; }} h2 {{ font-size: 1.15rem; margin-top: 2rem; }}
  blockquote {{ color: #666; border-left: 3px solid #ddd; margin: 0; padding-left: 1rem; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def render_html(digest_md: str, today: dt.date) -> str:
    return _HTML_TEMPLATE.format(date=today.isoformat(), body=md_to_html(digest_md))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true",
                        help="render from fixtures/sample_response.json (no API key needed)")
    parser.add_argument("--html", action="store_true",
                        help="also write an HTML version of the digest")
    parser.add_argument("--lang", choices=["en", "ja"], default=None,
                        help="digest language (overrides config and DIGEST_LANG)")
    parser.add_argument("--out-dir", default="digests",
                        help="directory for output files (default: digests/)")
    args = parser.parse_args(argv)

    load_dotenv()
    config = load_config()
    today = dt.date.today()
    model = os.environ.get("XAI_MODEL", config["model"])
    language = args.lang or os.environ.get("DIGEST_LANG", config["language"])

    if args.demo:
        fixture_path = os.path.join(BASE_DIR, "fixtures", "sample_response.json")
        with open(fixture_path, encoding="utf-8") as fh:
            fixture = json.load(fh)
        body = fixture["body_markdown"]
        digest = render_digest(body, today, model, demo=True)
    else:
        api_key = os.environ.get("XAI_API_KEY", "")
        if not api_key:
            print("XAI_API_KEY is not set. Get a key at https://console.x.ai "
                  "and put it in .env (see .env.example), or run with --demo.",
                  file=sys.stderr)
            return 2
        body = call_grok(api_key, model, build_prompt(today, language, config["topics"]))
        digest = render_digest(body, today, model)

    os.makedirs(args.out_dir, exist_ok=True)
    md_path = os.path.join(args.out_dir, f"{today.isoformat()}.md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(digest)
    print(f"Wrote {md_path}")

    if args.html:
        html_path = os.path.join(args.out_dir, f"{today.isoformat()}.html")
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(render_html(digest, today))
        print(f"Wrote {html_path}")

    update_index(os.path.join(args.out_dir, "index.json"), extract_index(body, today))
    print(f"Updated {os.path.join(args.out_dir, 'index.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
