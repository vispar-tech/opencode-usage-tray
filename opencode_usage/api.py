"""OpenCode API calls and payload parsing.

Data sources (all documented public endpoints):
- GET /inference/go/v1/usage       (Bearer API key) -> 5h/weekly/monthly meters
- GET /inference/go/v1/models      (no auth)        -> Go catalog + monthly_usage
- GET /console/api/v2/me           (Bearer API key) -> member id for personal keys
- GET /console/api/v2/usage/export (Bearer API key) -> 90d daily usage CSV
"""

from __future__ import annotations

import csv
import io
import json
import urllib.error
import urllib.parse
import urllib.request
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from . import __version__
from .config import Settings
from .i18n import t

BASE = "https://opencode.ai"
EXPORT_RANGE = "90d"  # fetch once, slice locally for Today/7d/30d/90d


class ApiError(Exception):
    """Raised when an OpenCode API request or payload parsing fails."""


@dataclass
class Meter:
    """Go usage meter (5-hour, weekly or monthly)."""

    status: str
    percent: float
    resets_at: datetime | None = None


@dataclass
class ModelInfo:
    """Go model catalog entry with optional per-plan monthly limits."""

    id: str
    name: str
    monthly_usage: dict[str, float] | None = None  # None => free / no Go limit


@dataclass
class UsageRow:
    """Aggregated usage row from the console CSV export."""

    day: date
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
class Bundle:
    """Snapshot of all data fetched for one UI refresh."""

    fetched_at: datetime
    errors: dict[str, str] = field(default_factory=dict)
    meters: dict[str, Meter] | None = None
    models: dict[str, ModelInfo] = field(default_factory=dict)
    rows: list[UsageRow] = field(default_factory=list)


def _api_error_message(body: str) -> str:
    message = body.strip()
    with suppress(Exception):
        parsed = json.loads(body)
        if isinstance(parsed, dict):
            err = parsed.get("error")
            if isinstance(err, dict):
                message = str(err.get("message") or err.get("type") or message)
            elif isinstance(err, str):
                message = err
            elif parsed.get("message"):
                message = str(parsed["message"])
    return " ".join(message.split())[:300]


def http_get(
    url: str, headers: dict[str, str] | None = None, timeout: float = 25.0
) -> str:
    """Fetch a URL with optional headers.

    Returns:
        Response body decoded as UTF-8.

    Raises:
        ApiError: When the request fails or returns an HTTP error.
    """
    merged = {"User-Agent": f"opencode-usage-menubar/{__version__}"}
    for key, value in (headers or {}).items():
        if value:
            merged[key] = value
    request = urllib.request.Request(url, headers=merged)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = ""
        with suppress(Exception):
            body = exc.read().decode("utf-8", "replace")
        message = _api_error_message(body)
        raise ApiError(
            f"HTTP {exc.code}" + (f": {message}" if message else "")
        ) from None
    except urllib.error.URLError as exc:
        raise ApiError(f"network error: {exc.reason}") from None
    except Exception as exc:  # pragma: no cover - defensive
        raise ApiError(str(exc)) from None


def parse_json_body(body: str, context: str) -> Any:
    """Decode a JSON response body.

    Returns:
        Parsed JSON value.

    Raises:
        ApiError: When the body is not valid JSON.
    """
    try:
        return json.loads(body)
    except (ValueError, TypeError) as exc:
        raise ApiError(f"{context}: invalid JSON response ({exc})") from None


def parse_iso_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp into a timezone-aware UTC datetime.

    Returns:
        Parsed UTC datetime, or ``None`` when the value is missing or invalid.
    """
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    except Exception:
        return None


def parse_usage_payload(payload: Any) -> dict[str, Meter] | None:
    """Parse the Go usage payload into meters.

    Returns:
        Mapping of meter key to :class:`Meter`, or ``None`` when absent.
    """
    usage = payload.get("usage") if isinstance(payload, dict) else None
    if not isinstance(usage, dict):
        return None
    meters: dict[str, Meter] = {}
    for key in ("rolling", "weekly", "monthly"):
        raw = usage.get(key)
        if isinstance(raw, dict):
            try:
                percent = float(raw.get("percent") or 0)
            except TypeError, ValueError:
                percent = 0.0
            meters[key] = Meter(
                status=str(raw.get("status") or "ok"),
                percent=percent,
                resets_at=parse_iso_datetime(raw.get("resetsAt")),
            )
    return meters or None


def parse_go_models_payload(payload: Any) -> dict[str, ModelInfo]:
    """Parse the Go model catalog payload.

    Returns:
        Mapping of model id to :class:`ModelInfo`.
    """
    items = payload.get("data") if isinstance(payload, dict) else None
    models: dict[str, ModelInfo] = {}
    for item in items or []:
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        if not model_id:
            continue
        raw_go = item.get("go")
        go: dict[Any, Any] = raw_go if isinstance(raw_go, dict) else {}
        raw_usage = go.get("monthly_usage")
        monthly: dict[str, float] | None
        if isinstance(raw_usage, dict):
            monthly = {}
            for plan, value in raw_usage.items():
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    monthly[str(plan)] = float(value)
        else:
            monthly = None  # null => free / no Go limit
        models[str(model_id)] = ModelInfo(
            id=str(model_id),
            name=str(item.get("name") or model_id),
            monthly_usage=monthly,
        )
    return models


def _as_int(value: str) -> int:
    text = (value or "").strip().replace(",", "").lstrip("'")
    if text in {"", "-"}:
        return 0
    try:
        return int(float(text))
    except TypeError, ValueError:
        return 0


def _as_decimal(value: str) -> Decimal:
    text = (value or "").strip().replace(",", "").lstrip("'")
    if text in {"", "-"}:
        return Decimal(0)
    try:
        return Decimal(text)
    except InvalidOperation:
        return Decimal(0)


def _csv_cell(record: list[str], index: dict[str, int], name: str) -> str:
    i = index.get(name)
    return record[i] if i is not None and i < len(record) else ""


def parse_usage_csv(text: str) -> list[UsageRow]:
    """Parse the console usage export CSV.

    Returns:
        List of parsed :class:`UsageRow` items.
    """
    text = text.lstrip("\ufeff")
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        return []
    index = {name.strip(): i for i, name in enumerate(header)}
    rows: list[UsageRow] = []
    for record in reader:
        if not record or not any(cell.strip() for cell in record):
            continue

        try:
            day = date.fromisoformat(_csv_cell(record, index, "day").strip()[:10])
        except ValueError:
            continue
        rows.append(
            UsageRow(
                day=day,
                provider=_csv_cell(record, index, "provider").strip(),
                model=_csv_cell(record, index, "model").strip(),
                requests=_as_int(_csv_cell(record, index, "requests")),
                input_tokens=_as_int(_csv_cell(record, index, "input_tokens")),
                output_tokens=_as_int(_csv_cell(record, index, "output_tokens")),
                cache_read_tokens=_as_int(
                    _csv_cell(record, index, "cache_read_tokens")
                ),
                cache_write_5m_tokens=_as_int(
                    _csv_cell(record, index, "cache_write_5m_tokens")
                ),
                cache_write_1h_tokens=_as_int(
                    _csv_cell(record, index, "cache_write_1h_tokens")
                ),
                cost_usd=_as_decimal(_csv_cell(record, index, "cost_usd")),
            )
        )
    return rows


def _auth_headers(accept: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {Settings.instance().api_key}", "Accept": accept}


def fetch_me() -> dict[str, Any]:
    """Fetch the current credential info.

    Returns:
        Mapping with ``user_id`` and ``credential_kind``.
    """
    payload = parse_json_body(
        http_get(f"{BASE}/console/api/v2/me", _auth_headers("application/json")),
        "me",
    )
    credential = payload.get("credential") if isinstance(payload, dict) else {}
    kind = (credential or {}).get("kind")
    user_id = None
    if kind in {"personal_key", "session"}:
        user_id = ((credential or {}).get("user") or {}).get("id")
    return {"user_id": user_id, "credential_kind": kind}


def fetch_go_usage() -> dict[str, Meter] | None:
    """Fetch Go usage meters.

    Returns:
        Parsed meters, or ``None`` when the payload has no usage block.
    """
    payload = parse_json_body(
        http_get(f"{BASE}/inference/go/v1/usage", _auth_headers("application/json")),
        "go_usage",
    )
    return parse_usage_payload(payload)


def fetch_go_models() -> dict[str, ModelInfo]:
    """Fetch the Go model catalog.

    Returns:
        Mapping of model id to :class:`ModelInfo`.
    """
    payload = parse_json_body(
        http_get(f"{BASE}/inference/go/v1/models", {"Accept": "application/json"}),
        "models",
    )
    return parse_go_models_payload(payload)


def fetch_usage_export(user_id: str | None) -> list[UsageRow]:
    """Fetch the 90-day console usage export.

    Returns:
        List of parsed usage rows.
    """
    url = f"{BASE}/console/api/v2/usage/export?range={EXPORT_RANGE}"
    if user_id:
        url += "&user_id=" + urllib.parse.quote(str(user_id))
    text = http_get(url, _auth_headers("text/csv"))
    return parse_usage_csv(text)


def _with_export_hint(message: str) -> str:
    if "403" in message or "401" in message:
        return message + " (usage export needs an owner/admin key with Usage -> Read)"
    return message


def collect(now: datetime | None = None) -> Bundle:
    """Fetch all usage data for one refresh.

    Returns:
        Populated :class:`Bundle` with partial errors recorded.
    """
    now = now or datetime.now(UTC)
    bundle = Bundle(fetched_at=now)
    if not Settings.instance().api_key:
        bundle.errors["api_key"] = t("error_api_key")
        return bundle
    errors = bundle.errors

    user_id: str | None = None
    try:
        me = fetch_me()
        user_id = me.get("user_id")
    except ApiError as exc:
        errors["me"] = str(exc)

    try:
        bundle.meters = fetch_go_usage()
    except ApiError as exc:
        errors["go_usage"] = str(exc)

    try:
        bundle.models = fetch_go_models()
    except ApiError as exc:
        errors["models"] = str(exc)

    try:
        bundle.rows = fetch_usage_export(user_id)
    except ApiError as exc:
        errors["usage_export"] = _with_export_hint(str(exc))

    return bundle
