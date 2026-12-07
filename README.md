# dc-news-digest

A daily data-center industry digest, generated with **Grok Live Search** (xAI API) —
plus a weekly roll-up, HTML editions, and a machine-readable index.

Built for people who run, build, or follow data centers. Every morning it asks
Grok to search the web and X for the last 24 hours of industry news and renders
a dated digest:

- Hyperscaler construction and expansion (Microsoft, Google, Amazon, Meta, Oracle)
- Data center projects in Japan and APAC
- Outages, incidents and post-mortems
- Power and cooling technology
- Investment, M&A and major contracts

Each item carries its source link, sections with no real news are omitted, and
the digest ends with a one-line "why it matters" for the day's biggest story.

> **Just want to see it?** Run the [demo mode](#demo-mode-no-api-key) — no API
> key needed — or read a finished example first:
> [examples/demo-digest.md](examples/demo-digest.md) ·
> [HTML edition](examples/demo-digest.html)

## Features

- **Live Search digest** — xAI Responses API with `web_search` and `x_search`
  tools; the editor's prompt forbids inventing stories and requires a source
  link per item
- **Weekly roll-up** — `rollup.py` reads the week's daily digests and asks Grok
  (plain completion, sources supplied in-prompt) for a by-theme summary
- **HTML editions** — `--html` renders a standalone HTML page next to the
  Markdown digest
- **JSON index** — sections, headlines and source links are extracted locally
  into `digests/index.json` (no extra API calls), ready for downstream tools
- **Config file** — topics, model and language live in `config.json`; CLI
  flags and environment variables override it
- **Automation** — GitHub Actions workflows run the digest daily (07:30 JST)
  and the roll-up weekly (Mondays 08:00 JST), committing each edition back
- **Zero dependencies** — Python 3.10+ standard library only, tests included

## Quick start

```bash
git clone https://github.com/Zenhearty/dc-news-digest.git
cd dc-news-digest

cp .env.example .env   # then put your xAI API key in .env
python3 digest.py              # writes digests/YYYY-MM-DD.md (+ index.json)
python3 digest.py --html       # ... and an HTML edition
python3 rollup.py              # writes digests/weekly-YYYY-Www.md
```

Get an API key at [console.x.ai](https://console.x.ai).

### Demo mode (no API key)

```bash
python3 digest.py --demo       # render from the bundled fixture
python3 rollup.py --dry-run    # print the roll-up prompt without calling the API
python3 -m unittest discover -s tests
```

See [examples/demo-digest.md](examples/demo-digest.md) (and the
[HTML edition](examples/demo-digest.html)) for the expected output layout.

## Configuration

Priority: CLI flags > environment / `.env` > `config.json` > defaults.

| Setting       | Where                        | Default   | Meaning                     |
|---------------|------------------------------|-----------|-----------------------------|
| API key       | `XAI_API_KEY` env / `.env`   | —         | Required for live runs      |
| Model         | `XAI_MODEL` / `config.json`  | `grok-4`  | Model used                  |
| Language      | `--lang` / `DIGEST_LANG` / `config.json` | `en` | `en` or `ja`    |
| Topics        | `config.json`                | 5 topics  | What the digest covers      |

For the GitHub Actions workflows, add the key as a repository secret named
`XAI_API_KEY` (Settings → Secrets and variables → Actions).

## How it works

```
config.json ─┐
             ├─> digest.py ── xAI Responses API (web_search + x_search)
.env ────────┘        │
                      ├─> digests/YYYY-MM-DD.md / .html
                      └─> digests/index.json   (local extraction, no API cost)
digests/*.md ──> rollup.py ── xAI completion ──> digests/weekly-YYYY-Www.md
```

## Roadmap

- [x] Daily digest via Grok Live Search
- [x] Weekly roll-up
- [x] HTML editions and JSON index
- [x] GitHub Actions automation
- [ ] Email / Slack delivery
- [ ] Per-topic digests and trend charts from `index.json`

## License

MIT — see [LICENSE](LICENSE). Changes are listed in [CHANGELOG](CHANGELOG.md).
