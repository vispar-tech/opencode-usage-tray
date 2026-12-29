"""HTML rendering for the popover (WKWebView)."""
from __future__ import annotations

import html as html_lib
from datetime import datetime, timezone
from decimal import Decimal

from .api import Bundle, Meter
from .config import Config, mask_key
from .usage import (
    PLAN_LABELS,
    RANGES,
    RANGE_KEYS,
    ModelAgg,
    aggregate,
    fmt_limit,
    fmt_reset,
    fmt_tokens,
    fmt_usd,
    month_cycle_start,
    monthly_left,
    monthly_spend_by_model,
)

CSS = r"""
:root {
  --bg: #ffffff; --card: #f6f6f7; --card2: #efeff1; --border: rgba(0,0,0,.09);
  --text: #141414; --muted: #71717a; --secondary: #52525b;
  --accent: #3b82f6; --track: rgba(0,0,0,.08); --danger: #dc2626; --warn: #d97706;
  --tag-bg: rgba(0,0,0,.05);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #1c1c1e; --card: #26262a; --card2: #2f2f34; --border: rgba(255,255,255,.10);
    --text: #f4f4f5; --muted: #8e8e96; --secondary: #b4b4bd;
    --accent: #60a5fa; --track: rgba(255,255,255,.10); --danger: #f87171; --warn: #fbbf24;
    --tag-bg: rgba(255,255,255,.08);
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Helvetica Neue", sans-serif;
  font-size: 13px; line-height: 1.35; -webkit-font-smoothing: antialiased; }
.wrap { padding: 12px 14px 10px; width: 440px; max-height: 680px; overflow-y: auto; }
.head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin-bottom: 10px; }
.h1 { font-size: 15px; font-weight: 600; letter-spacing: -0.01em; }
.sub { font-size: 11.5px; color: var(--secondary); margin-top: 1px; }
.ranges { display: inline-flex; background: var(--card); border: 1px solid var(--border);
  border-radius: 7px; padding: 2px; flex-shrink: 0; }
.seg { appearance: none; border: 0; background: transparent; color: var(--muted);
  font: inherit; font-size: 11.5px; padding: 3px 8px; border-radius: 5px; cursor: pointer; }
.seg.on { background: var(--card2); color: var(--text); font-weight: 600; }
.seg:hover { color: var(--text); }
.errors { background: rgba(220,38,38,.08); border: 1px solid rgba(220,38,38,.25);
  color: var(--danger); border-radius: 8px; padding: 7px 9px; margin-bottom: 9px; font-size: 11.5px; }
.errors ul { margin: 4px 0 0; padding-left: 16px; }
.errors li { margin: 2px 0; word-break: break-word; }
.errors .et { font-weight: 600; }
.card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px 11px; margin-bottom: 10px; }
.card-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; margin-bottom: 8px; }
.card-title { font-weight: 600; font-size: 13px; }
.muted { color: var(--muted); }
.renews { font-size: 11.5px; font-weight: 400; }
.meter { display: grid; grid-template-columns: 96px minmax(0,1fr) 62px; align-items: center; gap: 10px; padding: 4px 0; }
.meter-name { font-size: 12.5px; }
.meter-sub { font-size: 11px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.track { height: 7px; border-radius: 3px; background: var(--track); overflow: hidden; }
.fill { height: 100%; border-radius: 3px; background: var(--accent); min-width: 0; }
.fill.warn { background: var(--warn); }
.fill.danger { background: var(--danger); }
.pct { text-align: right; font-size: 12px; font-variant-numeric: tabular-nums; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 10px; }
.stat { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px 9px; min-width: 0; }
.stat-label { font-size: 10.5px; letter-spacing: .03em; color: var(--muted); text-transform: uppercase; }
.stat-value { font-size: 20px; font-weight: 600; letter-spacing: -0.02em; margin-top: 3px; font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.section { margin-bottom: 10px; }
.sec-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 5px; }
.sec-title { font-size: 13px; font-weight: 600; letter-spacing: -0.01em; }
.tag { font-size: 10.5px; color: var(--muted); background: var(--tag-bg); border-radius: 5px; padding: 1px 6px; white-space: nowrap; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
.table-wrap { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 2px 8px; }
th { text-align: right; font-size: 10.5px; font-weight: 500; color: var(--muted); padding: 5px 4px; white-space: nowrap; }
th:first-child, td:first-child { text-align: left; }
td { padding: 6px 4px; border-top: 1px solid var(--border); vertical-align: top; }
tbody tr:first-child td { border-top: 0; }
.model-name { font-weight: 500; word-break: break-word; }
.model-sub { color: var(--muted); font-size: 10.5px; margin-top: 1px; }
td.num { text-align: right; white-space: nowrap; }
td.left-cell { text-align: right; white-space: nowrap; }
.left { font-weight: 500; }
.left.danger { color: var(--danger); }
.empty { color: var(--muted); font-size: 12px; padding: 8px 2px; }
.chart-box { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 8px 10px 6px; }
.chart { display: flex; align-items: flex-end; gap: 2px; height: 58px; }
.bar-wrap { flex: 1 1 0; height: 100%; display: flex; align-items: flex-end; min-width: 1px; }
.bar { width: 100%; background: var(--accent); border-radius: 2px 2px 0 0; opacity: .62; }
.bar.today { opacity: 1; }
.chart-axis { display: flex; justify-content: space-between; color: var(--muted); font-size: 10px; margin-top: 4px; font-variant-numeric: tabular-nums; }
.foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--muted); font-size: 10.5px; margin-top: 9px; padding-top: 8px; border-top: 1px solid var(--border); }
.foot a { color: var(--secondary); text-decoration: none; margin-left: 9px; cursor: pointer; }
.foot a:hover { color: var(--text); }
.form { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px; }
.form label { display: block; font-size: 11.5px; color: var(--secondary); margin: 10px 0 4px; }
.form label:first-child { margin-top: 0; }
.form input, .form select { width: 100%; font: inherit; color: var(--text); background: var(--bg);
  border: 1px solid var(--border); border-radius: 7px; padding: 7px 9px; outline: none; }
.form input:focus, .form select:focus { border-color: var(--accent); }
.form .hint { color: var(--muted); font-size: 10.5px; margin-top: 4px; line-height: 1.4; }
.form .btn-row { display: flex; gap: 8px; justify-content: flex-end; margin-top: 14px; }
.btn { appearance: none; border: 1px solid var(--border); background: var(--card2); color: var(--text);
  font: inherit; font-size: 12px; padding: 6px 12px; border-radius: 7px; cursor: pointer; }
.btn.primary { background: var(--accent); border-color: transparent; color: #fff; font-weight: 600; }
.btn:hover { filter: brightness(1.05); }
.note { font-size: 11px; color: var(--muted); margin-top: 10px; line-height: 1.45; }
"""


def _esc(value: object) -> str:
    return html_lib.escape(str(value), quote=True)


def _seg_button(key: str, label: str, active: bool) -> str:
    cls = "seg on" if active else "seg"
    return (
        f'<button type="button" class="{cls}" '
        f"onclick=\"send({{action:'range',value:'{key}'}})\">{_esc(label)}</button>"
    )


def _meter_row(label: str, meter: Meter, now: datetime) -> str:
    pct = max(0.0, min(100.0, float(meter.percent)))
    pct_i = int(round(pct))
    sub = fmt_reset(meter.resets_at, now)
    cls = "fill danger" if pct >= 90 or meter.status == "rate-limited" else ("fill warn" if pct >= 70 else "fill")
    return (
        '<div class="meter">'
        f'<div class="meter-info"><div class="meter-name">{_esc(label)}</div>'
        f'<div class="meter-sub">{_esc(sub)}</div></div>'
        f'<div class="track" role="progressbar" aria-valuemin="0" aria-valuemax="100" '
        f'aria-valuenow="{pct_i}" aria-valuetext="{pct_i}% used">'
        f'<div class="{cls}" style="width:{pct:.1f}%"></div></div>'
        f'<div class="pct">{pct_i}% used</div>'
        "</div>"
    )


def _model_row(
    agg: ModelAgg,
    models: dict,
    plan: str,
    month_spend: dict[tuple[str, str], Decimal],
) -> str:
    left = monthly_left(agg, models, plan, month_spend)
    if left is None:
        left_html = '<div class="muted">—</div>'
    elif left["kind"] == "free":
        left_html = '<div class="muted">free</div>'
    elif left["kind"] == "na":
        left_html = '<div class="muted">n/a</div>'
    else:
        remaining = left["remaining"]
        if remaining <= 0:
            left_html = (
                '<div class="left danger">$0.00 left</div>'
                f'<div class="model-sub">of {_esc(fmt_limit(left["limit"]))} · 100% used</div>'
            )
        else:
            left_html = (
                f'<div class="left">≈ {_esc(fmt_usd(remaining))} left</div>'
                f'<div class="model-sub">of {_esc(fmt_limit(left["limit"]))} · {left["used_pct"]:.1f}% used</div>'
            )
    sub_parts = [
        agg.provider,
        f"in {fmt_tokens(agg.input_tokens)}",
        f"cache {fmt_tokens(agg.cache_read_tokens)}",
        f"out {fmt_tokens(agg.output_tokens)}",
    ]
    cache_write = agg.cache_write_5m_tokens + agg.cache_write_1h_tokens
    if cache_write:
        sub_parts.append(f"cw {fmt_tokens(cache_write)}")
    sub = " · ".join(sub_parts)
    limit_title = ""
    if left and left["kind"] == "ok":
        limit_title = (
            f' title="Monthly limit {_esc(fmt_limit(left["limit"]))} · '
            f'used this cycle {_esc(fmt_usd(left["spent"]))}"'
        )
    return (
        "<tr>"
        f'<td><div class="model-name">{_esc(agg.model)}</div><div class="model-sub">{_esc(sub)}</div></td>'
        f'<td class="num">{agg.requests:,}</td>'
        f'<td class="num">{_esc(fmt_usd(agg.cost_usd))}</td>'
        f'<td class="left-cell"{limit_title}>{left_html}</td>'
        "</tr>"
    )


def render_html(bundle: Bundle | None, range_key: str = "today", now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    if range_key not in RANGE_KEYS:
        range_key = "today"
    rows = bundle.rows if bundle else []
    models = bundle.models if bundle else {}
    plan = bundle.plan if bundle else "go"
    errors = bundle.errors if bundle else {}

    stats = aggregate(rows, range_key, today)
    monthly_meter = bundle.meters.get("monthly") if bundle and bundle.meters else None
    cycle_start = month_cycle_start(monthly_meter.resets_at if monthly_meter else None, today)
    month_spend = monthly_spend_by_model(rows, cycle_start, today)

    ranges_html = "".join(_seg_button(key, label, key == range_key) for key, label in RANGES)

    go_rows = ""
    if bundle and bundle.meters:
        for key, label in (("rolling", "5-hour window"), ("weekly", "Weekly"), ("monthly", "Monthly")):
            meter = bundle.meters.get(key)
            if meter is not None:
                go_rows += _meter_row(label, meter, now)
    if not go_rows:
        go_rows = '<div class="empty">Go usage meters unavailable</div>'
    plan_badge = ""
    if plan != "go":
        plan_badge = f'<span class="renews muted">{_esc(PLAN_LABELS.get(plan, plan))}</span>'
    go_card = (
        '<section class="card" aria-label="Go usage">'
        f'<div class="card-head"><span class="card-title">Go</span>{plan_badge}</div>'
        f"{go_rows}</section>"
    )

    errors_html = ""
    if errors:
        items = "".join(f"<li><b>{_esc(key)}:</b> {_esc(message)}</li>" for key, message in errors.items())
        errors_html = f'<div class="errors"><div class="et">Partial data</div><ul>{items}</ul></div>'

    stats_html = (
        '<div class="stats">'
        f'<div class="stat"><div class="stat-label">Cost</div><div class="stat-value">{_esc(fmt_usd(stats.cost))}</div></div>'
        f'<div class="stat"><div class="stat-label">Requests</div><div class="stat-value">{stats.requests:,}</div></div>'
        f'<div class="stat"><div class="stat-label">Tokens</div><div class="stat-value">{_esc(fmt_tokens(stats.tokens))}</div></div>'
        "</div>"
    )

    model_rows = "".join(_model_row(agg, models, plan, month_spend) for agg in stats.by_model)
    if model_rows:
        table_html = (
            '<div class="table-wrap"><table>'
            "<thead><tr><th>Model</th><th>Req</th><th>Cost</th><th>Monthly left</th></tr></thead>"
            f"<tbody>{model_rows}</tbody></table></div>"
        )
    else:
        table_html = '<div class="empty">No usage in this range.</div>'
    providers = len({agg.provider for agg in stats.by_model})
    model_count = len(stats.by_model)
    tag = (
        f'<span class="tag">{model_count} model{"s" if model_count != 1 else ""} · '
        f'{providers} provider{"s" if providers != 1 else ""}</span>'
    )
    models_section = (
        '<section class="section" aria-label="Usage by Model">'
        f'<div class="sec-head"><span class="sec-title">Usage by Model</span>{tag}</div>'
        f"{table_html}</section>"
    )

    max_cost = max((float(cost) for _, cost in stats.daily), default=0.0)
    bars = []
    for day, cost in stats.daily:
        value = float(cost)
        height = 0.0 if max_cost <= 0 or value <= 0 else max(2.0, value / max_cost * 56.0)
        cls = "bar today" if day == today else "bar"
        title = f"{day.isoformat()}: {fmt_usd(value)}"
        bars.append(f'<div class="bar-wrap" title="{_esc(title)}"><div class="{cls}" style="height:{height:.1f}px"></div></div>')
    first_day = stats.daily[0][0].isoformat() if stats.daily else ""
    last_day = stats.daily[-1][0].isoformat() if stats.daily else ""
    chart_caption = "Last 7 days" if range_key == "today" else f"Last {range_key}"
    chart_html = (
        '<section class="section" aria-label="Daily Cost">'
        '<div class="sec-head"><span class="sec-title">Daily Cost</span>'
        f'<span class="tag">{_esc(chart_caption)} · max {_esc(fmt_usd(max_cost))}</span></div>'
        '<div class="chart-box">'
        f'<div class="chart">{"".join(bars)}</div>'
        f'<div class="chart-axis"><span>{_esc(first_day)}</span><span>{_esc(last_day)}</span></div>'
        "</div></section>"
    )

    fetched = bundle.fetched_at.astimezone().strftime("%H:%M:%S") if bundle else "—"
    console_url = "https://opencode.ai/console"
    footer = (
        '<div class="foot">'
        f"<span>Updated {_esc(fetched)} · {_esc(PLAN_LABELS.get(plan, plan))}</span>"
        "<span>"
        "<a href=\"#\" onclick=\"send({action:'view',value:'settings'});return false;\">Settings</a>"
        "<a href=\"#\" onclick=\"send({action:'refresh'});return false;\">Refresh</a>"
        f"<a href=\"#\" onclick=\"send({{action:'open',url:'{console_url}'}});return false;\">Open Console ↗</a>"
        "<a href=\"#\" onclick=\"send({action:'quit'});return false;\">Quit</a>"
        "</span></div>"
    )

    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=440\">"
        f"<style>{CSS}</style></head><body><div class=\"wrap\">"
        '<div class="head"><div><div class="h1">Usage</div>'
        '<div class="sub">Track your requests, tokens and spending.</div></div>'
        f'<div class="ranges">{ranges_html}</div></div>'
        f"{errors_html}{go_card}{stats_html}{models_section}{chart_html}{footer}"
        "</div><script>"
        "function send(m){try{window.webkit.messageHandlers.app.postMessage(m);}catch(e){}}"
        "</script></body></html>"
    )


def render_loading_html() -> str:
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        f"<style>{CSS}</style></head><body><div class=\"wrap\">"
        '<div class="h1">Usage</div><div class="empty">Loading usage…</div>'
        "</div></body></html>"
    )


def render_settings_html(cfg: Config, error: str = "") -> str:
    options = "".join(
        f'<option value="{_esc(key)}"{" selected" if key == cfg.plan else ""}>{_esc(label)}</option>'
        for key, label in PLAN_LABELS.items()
    )
    saved = bool(cfg.api_key)
    key_hint = (
        f"Saved key: {_esc(mask_key(cfg.api_key))} — leave blank to keep it."
        if saved
        else "No API key saved yet."
    )
    placeholder = "Paste API key" if not saved else "Leave blank to keep saved key"
    error_html = f'<div class="errors" style="margin:10px 0 0">{_esc(error)}</div>' if error else ""
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=440\">"
        f"<style>{CSS}</style></head><body><div class=\"wrap\">"
        '<div class="head"><div><div class="h1">Settings</div>'
        '<div class="sub">Stored locally on this Mac.</div></div>'
        '<button type="button" class="btn" onclick="send({action:\'view\',value:\'main\'})">Back</button></div>'
        '<form class="form" onsubmit="return saveSettings()">'
        '<label for="api_key">OpenCode Console API key</label>'
        f'<input id="api_key" name="api_key" type="password" autocomplete="off" spellcheck="false" '
        f'placeholder="{_esc(placeholder)}">'
        f'<div class="hint">{key_hint}</div>'
        '<label for="plan">Go plan</label>'
        f'<select id="plan" name="plan">{options}</select>'
        '<label for="refresh">Refresh interval (seconds)</label>'
        f'<input id="refresh" name="refresh" type="number" min="15" step="1" value="{int(cfg.refresh_seconds)}">'
        f"{error_html}"
        '<div class="btn-row">'
        '<button type="button" class="btn" onclick="send({action:\'view\',value:\'main\'})">Cancel</button>'
        '<button type="submit" class="btn primary">Save</button>'
        "</div></form>"
        '<div class="note">Use an owner/admin API key with <b>Usage › Read</b> access from '
        '<a href="#" onclick="send({action:\'open\',url:\'https://opencode.ai/console\'});return false;" '
        'style="color: var(--secondary)">opencode.ai/console</a>. The key is stored in '
        "Application Support with file permissions 600.</div>"
        "</div><script>"
        "function send(m){try{window.webkit.messageHandlers.app.postMessage(m);}catch(e){}}"
        "function saveSettings(){"
        "send({action:'save_settings',"
        "api_key:document.getElementById('api_key').value,"
        "plan:document.getElementById('plan').value,"
        "refresh_seconds:document.getElementById('refresh').value});"
        "return false;}"
        "</script></body></html>"
    )
