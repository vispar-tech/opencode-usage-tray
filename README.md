# OpenCode Usage — macOS menu bar

**English** | [Русский](README.ru.md)

<img src="assets/icon.png" width="128" alt="OpenCode Usage icon">

A compact macOS status bar item: the menu bar shows `$0.69 · 5h 0%`, and clicking it opens a popover with Go limits, cost, per-model usage and the remaining monthly limit per model. Settings are entered right in the app — no `.env` needed. The UI is available in **English** (default) and **Russian** (switchable in Settings → Language).

## Install

1. Download `OpenCode-Usage-0.2.0-arm64.dmg` from [Releases](https://github.com/vispar-tech/opencode-usage-tray/releases).
2. Open the DMG and drag **OpenCode Usage** into **Applications**.
3. Launch it from Applications. The build is ad-hoc signed (not notarized by Apple), so on first launch macOS may ask you to **Right-click → Open** or allow it in **System Settings → Privacy & Security → Open Anyway**.
4. In the **Settings** screen, paste an OpenCode Console API key (owner/admin key with **Usage › Read**), pick the Go plan (`Go` / `Go Plus` / `Go Teams`), the language (`English` / `Русский`) and the refresh interval. Click **Save**.

Build target: Apple Silicon (`arm64`), tested on macOS 14.4.

Settings are stored locally in `~/Library/Application Support/OpenCode Usage/config.json` (permissions `600`).

## Features

- **Menu bar:** today's spend (UTC) and the 5-hour window — `$0.69 · 5h 0%` (Russian UI: `5ч 0%`).
- **Popover:**
  - Go: `5-hour window`, `Weekly`, `Monthly` — progress bars, `% used`, `Resets in ...`.
  - `Cost / Requests / Tokens` for the `Today / 7d / 30d / 90d` range.
  - `Usage by Model`: requests, cost, tokens and **Monthly left** — the remaining monthly limit for each model.
  - `Daily Cost` — daily bars.
  - `Settings`, `Refresh`, `Open Console ↗`, `Quit`.
- Auto-refresh (60 seconds by default, minimum 15).
- UI language: English (default) / Russian; stored in settings.

## Data sources

Only documented public OpenCode endpoints:

| Block | Source | Auth |
|---|---|---|
| 5-hour / Weekly / Monthly (%, resets) | `GET https://opencode.ai/inference/go/v1/usage` | API key |
| Model limits | `GET https://opencode.ai/inference/go/v1/models` (`go.monthly_usage`) | none |
| Cost / Requests / Tokens, Usage by Model, Daily Cost | `GET https://opencode.ai/console/api/v2/usage/export?range=90d` (+ `user_id` from `/console/api/v2/me` for personal keys) | API key (scope **Usage › Read**, owner/admin) |

## How “Monthly left” is calculated

For rows from the `opencode-go` provider, the model's limit is taken from the catalog (`go.monthly_usage[plan]`, e.g. `$100` for `deepseek-v4.1-flash` on the Go plan) and the model's `cost_usd` for the current billing cycle is subtracted (cycle start = `monthly.resetsAt` minus one month). The popover shows `≈ $X left` and the used percentage. This is an estimate following the Go docs: `$1.50` on a model with a `$15` limit uses `10%` of the monthly allowance. The overall Monthly percentage in the Go card is exact, from `/inference/go/v1/usage`.

## Limitations

- `usage/export` only provides **daily** aggregation (UTC), so instead of an hourly chart there is **Daily Cost** by day, and “Today” means today's UTC day.
- **Request Log** and **Credits** are not shown: the public API does not expose them.
- Export requires an owner/admin key with **Usage › Read**; otherwise the popover shows a banner with the error text.
- The app is not notarized by Apple (ad-hoc signature); distributing without Gatekeeper warnings requires a Developer ID certificate and notarization.

## Development

Dependencies are managed with [Poetry](https://python-poetry.org/) (`pyproject.toml` + `poetry.lock`, virtualenv in `.venv` via `poetry.toml`).

```bash
poetry install                                      # install runtime + dev (PyInstaller) deps
poetry run python -m unittest discover -s tests -v  # logic tests, no network
poetry run ruff check .                             # linter
poetry run mypy opencode_usage                      # type check
poetry run python -m opencode_usage --print         # text summary (uses Application Support config)

./run.sh                                            # run from source (uses Poetry env)
./scripts/build_dist.sh                             # PyInstaller .app + DMG in dist/
```

For debugging, point to a separate settings folder: `--config-dir /tmp/oc-config` or `OPENCODE_USAGE_CONFIG_DIR=/tmp/oc-config`.

## Structure

```
.
├── .gitignore
├── README.md                # English (default)
├── README.ru.md             # Russian
├── pyproject.toml           # Poetry metadata/dependencies
├── poetry.lock
├── poetry.toml              # virtualenv in project (.venv)
├── run.sh
├── assets/
│   ├── AppIcon.icns         # macOS app icon
│   └── icon.png             # icon source/preview (1024×1024)
├── packaging/
│   └── launcher.py          # PyInstaller entry point
├── scripts/
│   ├── build_dist.sh        # .app (PyInstaller) + DMG + SHA256SUMS in dist/
│   └── make_icon.py         # generates icon.png and AppIcon.icns
├── opencode_usage/
│   ├── __init__.py
│   ├── __main__.py
│   ├── api.py               # HTTP client, JSON/CSV parsing, collect()
│   ├── cli.py               # argparse, --print / --html / GUI launch
│   ├── config.py            # Settings singleton (Application Support/config.json)
│   ├── i18n.py              # English/Russian UI strings
│   ├── render.py            # popover and Settings HTML
│   ├── ui.py                # PyObjC: NSStatusItem + NSPopover + WKWebView
│   └── usage.py             # aggregation, formatting, monthly left
└── tests/
    └── test_usage.py
```
