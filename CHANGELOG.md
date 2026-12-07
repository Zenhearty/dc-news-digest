# Changelog

## v0.2.0 — 2026-12-07

- `config.json` for topics, model and language (CLI flags and env vars still win)
- `--html` flag: every digest can also be rendered as a standalone HTML page
- `digests/index.json`: machine-readable index of sections, headlines and
  source links, extracted locally from each digest (no extra API calls)
- `rollup.py`: weekly roll-up that summarises the last seven daily digests
  by theme, using a plain Grok completion over the week's own editions
- GitHub Actions: daily digest workflow, plus a weekly roll-up workflow
  (Mondays 08:00 JST)
- Test suite (`tests/`, stdlib unittest) covering rendering, prompt building,
  index extraction and HTML escaping

## v0.1.0 — 2026-12-06

- Initial release: daily digest via Grok Live Search (web_search + x_search)
  through the xAI Responses API, Markdown output, demo mode with fixture,
  zero dependencies (Python 3.10+ standard library only)
