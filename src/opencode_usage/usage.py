"""Aggregation and formatting of usage data."""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from .api import Bundle, ModelInfo, UsageRow

RANGES = (("today", "Today"), ("7d", "7d"), ("30d", "30d"), ("90d", "90d"))
RANGE_KEYS = {k for k, _ in RANGES}
PLAN_LABELS = {"go": "Go", "go-plus": "Go Plus", "go-teams": "Go Teams"}


@dataclass
class ModelAgg:
    provider: str
    model: str
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_5m_tokens: int = 0
    cache_write_1h_tokens: int = 0
    cost_usd: Decimal = Decimal(0)


@dataclass
class RangeStats:
    cost: Decimal = Decimal(0)
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_5m_tokens: int = 0
    cache_write_1h_tokens: int = 0
    by_model: list[ModelAgg] = field(default_factory=list)
    daily: list[tuple[date, Decimal]] = field(default_factory=list)

    @property
    def tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_write_5m_tokens
            + self.cache_write_1h_tokens
        )


def range_start(range_key: str, today: date) -> date:
    if range_key == "today":
        return today
    if range_key == "7d":
        return today - timedelta(days=6)
    if range_key == "30d":
        return today - timedelta(days=29)
    if range_key == "90d":
        return today - timedelta(days=89)
    return today


def aggregate(rows: list[UsageRow], range_key: str, today: date) -> RangeStats:
    stats = RangeStats()
    if range_key not in RANGE_KEYS:
        range_key = "today"
    start = range_start(range_key, today)
    selected = [row for row in rows if start <= row.day <= today]
    grouped: dict[tuple[str, str], ModelAgg] = {}
    for row in selected:
        stats.requests += row.requests
        stats.input_tokens += row.input_tokens
        stats.output_tokens += row.output_tokens
        stats.cache_read_tokens += row.cache_read_tokens
        stats.cache_write_5m_tokens += row.cache_write_5m_tokens
        stats.cache_write_1h_tokens += row.cache_write_1h_tokens
        stats.cost += row.cost_usd
        agg = grouped.get((row.provider, row.model))
        if agg is None:
            agg = grouped[(row.provider, row.model)] = ModelAgg(provider=row.provider, model=row.model)
        agg.requests += row.requests
        agg.input_tokens += row.input_tokens
        agg.output_tokens += row.output_tokens
        agg.cache_read_tokens += row.cache_read_tokens
        agg.cache_write_5m_tokens += row.cache_write_5m_tokens
        agg.cache_write_1h_tokens += row.cache_write_1h_tokens
        agg.cost_usd += row.cost_usd
    stats.by_model = sorted(
        grouped.values(),
        key=lambda item: (-item.cost_usd, -item.requests, item.provider, item.model),
    )

    chart_start = (today - timedelta(days=6)) if range_key == "today" else start
    daily: dict[date, Decimal] = {}
    for row in rows:
        if chart_start <= row.day <= today:
            daily[row.day] = daily.get(row.day, Decimal(0)) + row.cost_usd
    day = chart_start
    while day <= today:
        stats.daily.append((day, daily.get(day, Decimal(0))))
        day += timedelta(days=1)
    return stats


def month_cycle_start(monthly_resets_at: datetime | None, today: date) -> date:
    if monthly_resets_at is not None:
        resets_day = (
            monthly_resets_at.astimezone(timezone.utc).date()
            if monthly_resets_at.tzinfo
            else monthly_resets_at.date()
        )
        year, month = resets_day.year, resets_day.month - 1
        if month == 0:
            year, month = year - 1, 12
        day = min(resets_day.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)
    return today - timedelta(days=29)


def monthly_spend_by_model(
    rows: list[UsageRow], cycle_start: date, today: date
) -> dict[tuple[str, str], Decimal]:
    totals: dict[tuple[str, str], Decimal] = {}
    for row in rows:
        if row.provider == "opencode-go" and cycle_start <= row.day <= today:
            key = (row.provider, row.model)
            totals[key] = totals.get(key, Decimal(0)) + row.cost_usd
    return totals


def monthly_left(
    agg: ModelAgg,
    models: dict[str, ModelInfo],
    plan: str,
    month_spend: dict[tuple[str, str], Decimal],
) -> dict[str, Any] | None:
    """Per-model monthly Go allowance remaining in the current billing cycle."""
    if agg.provider != "opencode-go":
        return None
    info = models.get(agg.model)
    if info is None:
        return None
    if not info.monthly_usage:
        return {"kind": "free"}
    limit = info.monthly_usage.get(plan)
    if limit is None or limit <= 0:
        return {"kind": "na"}
    spent = float(month_spend.get((agg.provider, agg.model), Decimal(0)))
    remaining = max(limit - spent, 0.0)
    used_pct = min(100.0, max(0.0, spent / limit * 100.0))
    return {
        "kind": "ok",
        "limit": limit,
        "spent": spent,
        "remaining": remaining,
        "used_pct": used_pct,
    }


def fmt_usd(value: Any) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        number = 0.0
    if number <= 0:
        return "$0.00"
    if number < 0.005:
        return "<$0.01"
    if number < 1000:
        return f"${number:.2f}"
    return f"${number:,.2f}"


def fmt_limit(value: float) -> str:
    if abs(value - round(value)) < 0.005:
        return f"${value:,.0f}"
    return fmt_usd(value)


def fmt_tokens(value: Any) -> str:
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        number = 0
    if number >= 1_000_000_000:
        return f"{number / 1_000_000_000:.1f}B"
    if number >= 1_000_000:
        return f"{number / 1_000_000:.1f}M"
    if number >= 1_000:
        return f"{number / 1_000:.1f}k"
    return str(number)


def fmt_reset(resets_at: datetime | None, now: datetime) -> str:
    if resets_at is None:
        return ""
    delta = int((resets_at - now).total_seconds())
    if delta <= 0:
        return "Resetting now"
    if delta < 60:
        return f"Resets in {delta}s"
    if delta < 3600:
        return f"Resets in {delta // 60}m"
    if delta < 86400:
        return f"Resets in {delta // 3600}h {(delta % 3600) // 60}m"
    return f"Resets in {delta // 86400}d {(delta % 86400) // 3600}h"


def render_status_title(bundle: Bundle | None, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    if bundle is None:
        return "Usage …"
    today = now.astimezone(timezone.utc).date()
    parts: list[str] = []
    if "usage_export" not in bundle.errors:
        stats = aggregate(bundle.rows, "today", today)
        parts.append(fmt_usd(stats.cost))
    rolling = bundle.meters.get("rolling") if bundle.meters else None
    if rolling is not None:
        parts.append(f"5h {int(round(rolling.percent))}%")
    if not parts:
        return "Usage ⚠"
    return " · ".join(parts)


def summary_text(bundle: Bundle, now: datetime | None = None) -> str:
    """Plain-text summary for CLI debugging (no secrets)."""
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(timezone.utc).date()
    lines = [f"menu bar: {render_status_title(bundle, now)}", f"plan: {bundle.plan}"]
    if bundle.meters:
        for key, label in (("rolling", "5h"), ("weekly", "weekly"), ("monthly", "monthly")):
            meter = bundle.meters.get(key)
            if meter:
                lines.append(f"{label}: {meter.percent:.0f}% {meter.status} {fmt_reset(meter.resets_at, now)}")
    else:
        lines.append("go usage: unavailable")
    stats = aggregate(bundle.rows, "today", today)
    lines.append(
        f"today: cost={fmt_usd(stats.cost)} requests={stats.requests} tokens={fmt_tokens(stats.tokens)}"
    )
    if bundle.errors:
        lines.append("errors:")
        for key, message in bundle.errors.items():
            lines.append(f"  {key}: {message}")
    lines.append(f"models: {len(bundle.models)}, export rows: {len(bundle.rows)}")
    return "\n".join(lines)
