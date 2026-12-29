import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from opencode_usage import api, config, render, usage  # noqa: E402

NOW = datetime(2026, 12, 29, 3, 0, 0, tzinfo=timezone.utc)
TODAY = NOW.date()


def meter(percent, resets_in_hours=5, status="ok"):
    return api.Meter(status=status, percent=percent, resets_at=NOW + timedelta(hours=resets_in_hours))


class FormatTests(unittest.TestCase):
    def test_usd(self):
        self.assertEqual(usage.fmt_usd(0), "$0.00")
        self.assertEqual(usage.fmt_usd(Decimal("0.0026")), "<$0.01")
        self.assertEqual(usage.fmt_usd(Decimal("0.69")), "$0.69")
        self.assertEqual(usage.fmt_limit(100.0), "$100")

    def test_tokens(self):
        self.assertEqual(usage.fmt_tokens(491200), "491.2k")
        self.assertEqual(usage.fmt_tokens(104_500_000), "104.5M")
        self.assertEqual(usage.fmt_tokens(586), "586")

    def test_reset(self):
        self.assertEqual(usage.fmt_reset(NOW + timedelta(hours=4, minutes=43), NOW), "Resets in 4h 43m")
        self.assertEqual(usage.fmt_reset(NOW + timedelta(days=5, hours=21), NOW), "Resets in 5d 21h")
        self.assertEqual(usage.fmt_reset(NOW - timedelta(seconds=1), NOW), "Resetting now")
        self.assertEqual(usage.fmt_reset(None, NOW), "")


class ConfigTests(unittest.TestCase):
    def test_save_and_load_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = config.Config(
                api_key="oc_sk_test",
                plan="go-plus",
                refresh_seconds=30,
                config_path=str(path),
            )
            config.save_config(cfg)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            loaded = config.load_config(tmp)
            self.assertEqual(loaded.api_key, "oc_sk_test")
            self.assertEqual(loaded.plan, "go-plus")
            self.assertEqual(loaded.refresh_seconds, 30)
            self.assertEqual(loaded.config_path, str(path))

    def test_missing_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = config.load_config(tmp)
            self.assertEqual(cfg.api_key, "")
            self.assertEqual(cfg.plan, "go")
            self.assertEqual(cfg.refresh_seconds, 60)

    def test_plan_and_mask(self):
        self.assertEqual(config.normalize_plan("Go Plus"), "go-plus")
        self.assertEqual(config.normalize_plan("teams"), "go-teams")
        self.assertEqual(config.normalize_plan("bogus", "go"), "go")
        self.assertEqual(config.mask_key(""), "")
        self.assertEqual(config.mask_key("oc_sk_1234567890abcd"), "oc_sk_…abcd")


class PayloadTests(unittest.TestCase):
    def test_usage_payload(self):
        payload = {
            "usage": {
                "rolling": {"status": "ok", "percent": 0, "resetsAt": "2026-12-29T07:43:00.000Z"},
                "weekly": {"status": "ok", "percent": 1, "resetsAt": "2027-01-04T00:00:00.000Z"},
                "monthly": {"status": "rate-limited", "percent": 100, "resetsAt": "2027-01-27T00:00:00.000Z"},
            }
        }
        meters = api.parse_usage_payload(payload)
        self.assertEqual(meters["rolling"].percent, 0)
        self.assertEqual(meters["weekly"].resets_at, datetime(2027, 1, 4, tzinfo=timezone.utc))
        self.assertEqual(meters["monthly"].status, "rate-limited")
        self.assertEqual(meters["monthly"].percent, 100)

    def test_models_payload(self):
        payload = {
            "data": [
                {"id": "deepseek-v4.1-flash", "name": "DeepSeek V4.1 Flash 1214", "go": {"monthly_usage": {"go": 100, "go-plus": 200}}},
                {"id": "free-one", "name": "Free One", "go": {"monthly_usage": None}},
                {"id": "no-go", "name": "No Go"},
            ]
        }
        models = api.parse_go_models_payload(payload)
        self.assertEqual(models["deepseek-v4.1-flash"].monthly_usage["go"], 100.0)
        self.assertIsNone(models["free-one"].monthly_usage)
        self.assertIsNone(models["no-go"].monthly_usage)

    def test_invalid_json_is_api_error(self):
        with self.assertRaises(api.ApiError):
            api.parse_json_body("<html>not json</html>", "me")

    def test_csv_parse(self):
        csv_text = (
            "day,user_type,user_id,user_name,provider,model,requests,input_tokens,output_tokens,"
            "cache_read_tokens,cache_write_5m_tokens,cache_write_1h_tokens,cost_micro_cents,cost_usd\r\n"
            "2026-12-29,member,user_1,a@b.c,opencode-go,deepseek-v4.1-flash,231,491200,388400,77700000,0,0,680000000,0.68\r\n"
            "2026-12-28,member,user_1,a@b.c,opencode,mimo-v2.6-flash-free,230,812800,199700,19400000,0,0,0,0.00\r\n"
        )
        rows = api.parse_usage_csv(csv_text)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].day, date(2026, 12, 29))
        self.assertEqual(rows[0].requests, 231)
        self.assertEqual(rows[0].cost_usd, Decimal("0.68"))


class AggregateTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            api.UsageRow(day=TODAY, provider="opencode-go", model="deepseek-v4.1-flash",
                         requests=10, input_tokens=1000, output_tokens=500,
                         cache_read_tokens=9000, cache_write_5m_tokens=100,
                         cost_usd=Decimal("1.50")),
            api.UsageRow(day=TODAY, provider="opencode", model="mimo-free",
                         requests=5, input_tokens=100, output_tokens=50,
                         cache_read_tokens=0, cost_usd=Decimal("0")),
            api.UsageRow(day=TODAY - timedelta(days=2), provider="opencode-go",
                         model="deepseek-v4.1-flash", requests=2, input_tokens=10,
                         output_tokens=10, cost_usd=Decimal("6.00")),
            api.UsageRow(day=TODAY - timedelta(days=45), provider="opencode-go",
                         model="deepseek-v4.1-flash", requests=1, input_tokens=10,
                         output_tokens=10, cost_usd=Decimal("2.00")),
        ]

    def test_ranges(self):
        today = usage.aggregate(self.rows, "today", TODAY)
        self.assertEqual(today.cost, Decimal("1.50"))
        self.assertEqual(today.requests, 15)
        self.assertEqual(today.tokens, 1000 + 500 + 9000 + 100 + 150)
        self.assertEqual(today.by_model[0].model, "deepseek-v4.1-flash")
        self.assertEqual(today.by_model[1].model, "mimo-free")
        self.assertEqual(len(today.daily), 7)

        week = usage.aggregate(self.rows, "7d", TODAY)
        self.assertEqual(week.cost, Decimal("7.50"))
        self.assertEqual(len(week.daily), 7)

        month = usage.aggregate(self.rows, "30d", TODAY)
        self.assertEqual(month.cost, Decimal("7.50"))
        self.assertEqual(len(month.daily), 30)

        quarter = usage.aggregate(self.rows, "90d", TODAY)
        self.assertEqual(quarter.cost, Decimal("9.50"))
        self.assertEqual(len(quarter.daily), 90)

    def test_month_cycle(self):
        resets = datetime(2027, 1, 27, tzinfo=timezone.utc)
        self.assertEqual(usage.month_cycle_start(resets, TODAY), date(2026, 12, 27))
        self.assertEqual(
            usage.month_cycle_start(datetime(2027, 3, 31, tzinfo=timezone.utc), date(2027, 3, 10)),
            date(2027, 2, 28),
        )

    def test_monthly_left(self):
        resets = datetime(2027, 1, 27, tzinfo=timezone.utc)
        start = usage.month_cycle_start(resets, TODAY)
        spend = usage.monthly_spend_by_model(self.rows, start, TODAY)
        self.assertEqual(spend[("opencode-go", "deepseek-v4.1-flash")], Decimal("7.50"))
        models = {"deepseek-v4.1-flash": api.ModelInfo("deepseek-v4.1-flash", "DeepSeek", {"go": 100.0})}
        agg = usage.ModelAgg(provider="opencode-go", model="deepseek-v4.1-flash", cost_usd=Decimal("1.50"))
        left = usage.monthly_left(agg, models, "go", spend)
        self.assertEqual(left["kind"], "ok")
        self.assertAlmostEqual(left["remaining"], 92.5)
        self.assertAlmostEqual(left["used_pct"], 7.5)
        self.assertIsNone(usage.monthly_left(usage.ModelAgg("opencode", "x"), models, "go", spend))
        models["free"] = api.ModelInfo("free", "Free", None)
        self.assertEqual(usage.monthly_left(usage.ModelAgg("opencode-go", "free"), models, "go", spend)["kind"], "free")

    def test_status_title(self):
        bundle = api.Bundle(fetched_at=NOW, meters={"rolling": meter(0)}, rows=self.rows)
        self.assertEqual(usage.render_status_title(bundle, NOW), "$1.50 · 5h 0%")
        bundle2 = api.Bundle(fetched_at=NOW, errors={"usage_export": "x"}, meters={"rolling": meter(37)})
        self.assertEqual(usage.render_status_title(bundle2, NOW), "5h 37%")
        bundle3 = api.Bundle(fetched_at=NOW, errors={"usage_export": "x"})
        self.assertEqual(usage.render_status_title(bundle3, NOW), "Usage ⚠")


class RenderTests(unittest.TestCase):
    def test_render_html(self):
        rows = [
            api.UsageRow(day=TODAY, provider="opencode-go", model="deepseek-v4.1-flash",
                         requests=231, input_tokens=491200, output_tokens=388400,
                         cache_read_tokens=77_700_000, cost_usd=Decimal("0.68")),
            api.UsageRow(day=TODAY, provider="opencode", model="mimo-v2.6-flash-free",
                         requests=230, input_tokens=812800, output_tokens=199700,
                         cache_read_tokens=19_400_000, cost_usd=Decimal("0")),
        ]
        bundle = api.Bundle(
            fetched_at=NOW,
            meters={
                "rolling": meter(0, 4.71),
                "weekly": meter(1, 141),
                "monthly": meter(0, 706),
            },
            models={"deepseek-v4.1-flash": api.ModelInfo("deepseek-v4.1-flash", "DeepSeek V4.1 Flash 1214", {"go": 100.0})},
            rows=rows,
            plan="go",
        )
        html = render.render_html(bundle, "today", NOW)
        for needle in [
            "5-hour window", "Weekly", "Monthly", "0% used", "1% used",
            "Cost", "Requests", "Tokens", "$0.68", "231",
            "Usage by Model", "Monthly left", "of $100", "left",
            "Daily Cost", "action:'range',value:'7d'",
            "Resets in 4h 42m",
        ]:
            self.assertIn(needle, html)
        self.assertIn("$99.32 left", html)
        self.assertIn("0.7% used", html)
        # Removed console-scraping blocks must be gone.
        self.assertNotIn("Credits", html)
        self.assertNotIn("No credits left", html)
        self.assertNotIn("console page", html)
        # Settings entry is reachable from the footer.
        self.assertIn("action:'view',value:'settings'", html)
        # Free provider gets no Go allowance.
        self.assertIn("mimo-v2.6-flash-free", html)

    def test_render_errors_only_real_errors(self):
        bundle = api.Bundle(fetched_at=NOW, errors={"usage_export": "HTTP 403: forbidden"})
        html = render.render_html(bundle, "today", NOW)
        self.assertIn("Partial data", html)
        self.assertIn("usage_export", html)
        self.assertNotIn("console page", html)
        self.assertNotIn("console:", html)

    def test_render_settings_html(self):
        cfg = config.Config(api_key="oc_sk_secret_value_1234", plan="go-plus", refresh_seconds=45, config_path="")
        html = render.render_settings_html(cfg)
        self.assertIn("Settings", html)
        self.assertIn('id="api_key"', html)
        self.assertIn("oc_sk_…1234", html)
        self.assertNotIn("oc_sk_secret_value_1234", html)
        self.assertIn('<option value="go-plus" selected>Go Plus</option>', html)
        self.assertIn('value="45"', html)
        self.assertIn("save_settings", html)
        empty = render.render_settings_html(config.Config())
        self.assertIn("No API key saved yet.", empty)
        err = render.render_settings_html(cfg, "API key is required.")
        self.assertIn("API key is required.", err)


if __name__ == "__main__":
    unittest.main()
