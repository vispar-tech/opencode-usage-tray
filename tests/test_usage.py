import os
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from opencode_usage import api, config, i18n, render, usage
from opencode_usage.config import Settings

# Never touch the real user config while importing/testing.
_ISOLATED_CONFIG = tempfile.TemporaryDirectory()
os.environ["OPENCODE_USAGE_CONFIG_DIR"] = _ISOLATED_CONFIG.name

NOW = datetime(2026, 12, 29, 3, 0, 0, tzinfo=UTC)
TODAY = NOW.date()


def meter(percent: float, resets_in_hours: float = 5, status: str = "ok") -> api.Meter:
    return api.Meter(
        status=status, percent=percent, resets_at=NOW + timedelta(hours=resets_in_hours)
    )


class SettingsCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.settings = Settings.reload(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class FormatTests(SettingsCase):
    def test_usd(self) -> None:
        self.assertEqual(usage.fmt_usd(0), "$0.00")
        self.assertEqual(usage.fmt_usd(Decimal("0.0026")), "<$0.01")
        self.assertEqual(usage.fmt_usd(Decimal("0.69")), "$0.69")
        self.assertEqual(usage.fmt_limit(100.0), "$100")

    def test_tokens(self) -> None:
        self.assertEqual(usage.fmt_tokens(491200), "491.2k")
        self.assertEqual(usage.fmt_tokens(104_500_000), "104.5M")
        self.assertEqual(usage.fmt_tokens(586), "586")

    def test_reset_en_and_ru(self) -> None:
        self.assertEqual(
            usage.fmt_reset(NOW + timedelta(hours=4, minutes=43), NOW),
            "Resets in 4h 43m",
        )
        self.assertEqual(
            usage.fmt_reset(NOW + timedelta(days=5, hours=21), NOW), "Resets in 5d 21h"
        )
        self.assertEqual(
            usage.fmt_reset(NOW - timedelta(seconds=1), NOW), "Resetting now"
        )
        self.assertEqual(usage.fmt_reset(None, NOW), "")
        self.settings.language = "ru"
        self.assertEqual(
            usage.fmt_reset(NOW + timedelta(hours=4, minutes=43), NOW),
            "Сброс через 4 ч 43 мин",
        )
        self.assertEqual(
            usage.fmt_reset(NOW + timedelta(days=29, hours=10), NOW),
            "Сброс через 29 д 10 ч",
        )


class ConfigTests(SettingsCase):
    def test_singleton_update_and_reload(self) -> None:
        self.assertIs(Settings.instance(), self.settings)
        self.settings.update(
            api_key="oc_sk_test", plan="go-plus", refresh_seconds=30, language="ru"
        )
        self.assertEqual(self.settings.config_path.stat().st_mode & 0o777, 0o600)
        reloaded = Settings.reload(self._tmp.name)
        self.assertIs(Settings.instance(), reloaded)
        self.assertEqual(reloaded.api_key, "oc_sk_test")
        self.assertEqual(reloaded.plan, "go-plus")
        self.assertEqual(reloaded.refresh_seconds, 30)
        self.assertEqual(reloaded.language, "ru")
        self.assertEqual(reloaded.config_path, Path(self._tmp.name) / "config.json")

    def test_missing_config_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as other:
            settings = Settings.reload(other)
            self.assertEqual(settings.api_key, "")
            self.assertEqual(settings.plan, "go")
            self.assertEqual(settings.refresh_seconds, 60)
            self.assertEqual(settings.language, "en")
            self.assertTrue(settings.config_path.name == "config.json")

    def test_plan_and_mask(self) -> None:
        self.assertEqual(config.normalize_plan("Go Plus"), "go-plus")
        self.assertEqual(config.normalize_plan("teams"), "go-teams")
        self.assertEqual(config.normalize_plan("bogus", "go"), "go")
        self.assertEqual(config.mask_key(""), "")
        self.assertEqual(config.mask_key("oc_sk_1234567890abcd"), "oc_sk_…abcd")

    def test_refresh_minimum_is_clamped(self) -> None:
        self.settings.update(api_key="oc_sk_x", refresh_seconds=1, save=False)
        self.assertEqual(self.settings.refresh_seconds, 15)


class I18nTests(SettingsCase):
    def test_dictionaries_match_and_default_is_english(self) -> None:
        self.assertEqual(set(i18n.STRINGS["en"]), set(i18n.STRINGS["ru"]))
        self.assertEqual(i18n.normalize_language(None), "en")
        self.assertEqual(i18n.normalize_language("de"), "en")
        self.assertEqual(i18n.normalize_language("RU"), "ru")
        self.assertEqual(i18n.t("stat_cost"), "Cost")
        self.settings.language = "ru"
        self.assertEqual(i18n.t("stat_cost"), "Расход")
        self.assertEqual(i18n.t_lang("en", "stat_cost"), "Cost")
        self.assertEqual(i18n.t_lang("ru", "stat_cost"), "Расход")

    def test_plural_tags(self) -> None:
        self.assertEqual(i18n.models_providers_tag(1, 1), "1 model · 1 provider")
        self.assertEqual(i18n.models_providers_tag(4, 2), "4 models · 2 providers")
        self.settings.language = "ru"
        self.assertEqual(i18n.models_providers_tag(1, 1), "1 модель · 1 провайдер")
        self.assertEqual(i18n.models_providers_tag(2, 2), "2 модели · 2 провайдера")
        self.assertEqual(i18n.models_providers_tag(5, 5), "5 моделей · 5 провайдеров")


class PayloadTests(unittest.TestCase):
    def test_usage_payload(self) -> None:
        payload = {
            "usage": {
                "rolling": {
                    "status": "ok",
                    "percent": 0,
                    "resetsAt": "2026-12-29T07:43:00.000Z",
                },
                "weekly": {
                    "status": "ok",
                    "percent": 1,
                    "resetsAt": "2027-01-04T00:00:00.000Z",
                },
                "monthly": {
                    "status": "rate-limited",
                    "percent": 100,
                    "resetsAt": "2027-01-27T00:00:00.000Z",
                },
            }
        }
        meters = api.parse_usage_payload(payload)
        assert meters is not None
        self.assertEqual(meters["rolling"].percent, 0)
        self.assertEqual(meters["weekly"].resets_at, datetime(2027, 1, 4, tzinfo=UTC))
        self.assertEqual(meters["monthly"].status, "rate-limited")
        self.assertEqual(meters["monthly"].percent, 100)

    def test_models_payload(self) -> None:
        payload = {
            "data": [
                {
                    "id": "deepseek-v4.1-flash",
                    "name": "DeepSeek V4.1 Flash 1214",
                    "go": {"monthly_usage": {"go": 100, "go-plus": 200}},
                },
                {"id": "free-one", "name": "Free One", "go": {"monthly_usage": None}},
                {"id": "no-go", "name": "No Go"},
            ]
        }
        models = api.parse_go_models_payload(payload)
        monthly = models["deepseek-v4.1-flash"].monthly_usage
        assert monthly is not None
        self.assertEqual(monthly["go"], 100.0)
        self.assertIsNone(models["free-one"].monthly_usage)
        self.assertIsNone(models["no-go"].monthly_usage)

    def test_invalid_json_is_api_error(self) -> None:
        with self.assertRaises(api.ApiError):
            api.parse_json_body("<html>not json</html>", "me")

    def test_csv_parse(self) -> None:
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


class AggregateTests(SettingsCase):
    def setUp(self) -> None:
        super().setUp()
        self.rows = [
            api.UsageRow(
                day=TODAY,
                provider="opencode-go",
                model="deepseek-v4.1-flash",
                requests=10,
                input_tokens=1000,
                output_tokens=500,
                cache_read_tokens=9000,
                cache_write_5m_tokens=100,
                cost_usd=Decimal("1.50"),
            ),
            api.UsageRow(
                day=TODAY,
                provider="opencode",
                model="mimo-free",
                requests=5,
                input_tokens=100,
                output_tokens=50,
                cache_read_tokens=0,
                cost_usd=Decimal("0"),
            ),
            api.UsageRow(
                day=TODAY - timedelta(days=2),
                provider="opencode-go",
                model="deepseek-v4.1-flash",
                requests=2,
                input_tokens=10,
                output_tokens=10,
                cost_usd=Decimal("6.00"),
            ),
            api.UsageRow(
                day=TODAY - timedelta(days=45),
                provider="opencode-go",
                model="deepseek-v4.1-flash",
                requests=1,
                input_tokens=10,
                output_tokens=10,
                cost_usd=Decimal("2.00"),
            ),
        ]

    def test_ranges(self) -> None:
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

    def test_month_cycle(self) -> None:
        resets = datetime(2027, 1, 27, tzinfo=UTC)
        self.assertEqual(usage.month_cycle_start(resets, TODAY), date(2026, 12, 27))
        self.assertEqual(
            usage.month_cycle_start(
                datetime(2027, 3, 31, tzinfo=UTC), date(2027, 3, 10)
            ),
            date(2027, 2, 28),
        )

    def test_monthly_left(self) -> None:
        resets = datetime(2027, 1, 27, tzinfo=UTC)
        start = usage.month_cycle_start(resets, TODAY)
        spend = usage.monthly_spend_by_model(self.rows, start, TODAY)
        self.assertEqual(spend["opencode-go", "deepseek-v4.1-flash"], Decimal("7.50"))
        models = {
            "deepseek-v4.1-flash": api.ModelInfo(
                "deepseek-v4.1-flash", "DeepSeek", {"go": 100.0}
            )
        }
        agg = usage.ModelAgg(
            provider="opencode-go",
            model="deepseek-v4.1-flash",
            cost_usd=Decimal("1.50"),
        )
        left = usage.monthly_left(agg, models, spend)
        assert left is not None
        self.assertEqual(left["kind"], "ok")
        self.assertAlmostEqual(left["remaining"], 92.5)
        self.assertAlmostEqual(left["used_pct"], 7.5)
        self.assertIsNone(
            usage.monthly_left(usage.ModelAgg("opencode", "x"), models, spend)
        )
        models["free"] = api.ModelInfo("free", "Free", None)
        free_left = usage.monthly_left(
            usage.ModelAgg("opencode-go", "free"), models, spend
        )
        assert free_left is not None
        self.assertEqual(free_left["kind"], "free")

    def test_status_title(self) -> None:
        bundle = api.Bundle(
            fetched_at=NOW, meters={"rolling": meter(0)}, rows=self.rows
        )
        self.assertEqual(usage.render_status_title(bundle, NOW), "$1.50 · 5h 0%")
        bundle2 = api.Bundle(
            fetched_at=NOW, errors={"usage_export": "x"}, meters={"rolling": meter(37)}
        )
        self.assertEqual(usage.render_status_title(bundle2, NOW), "5h 37%")
        bundle3 = api.Bundle(fetched_at=NOW, errors={"usage_export": "x"})
        self.assertEqual(usage.render_status_title(bundle3, NOW), "Usage ⚠")
        self.settings.language = "ru"
        self.assertEqual(usage.render_status_title(bundle, NOW), "$1.50 · 5ч 0%")
        self.assertEqual(usage.render_status_title(bundle2, NOW), "5ч 37%")
        self.assertEqual(usage.render_status_title(bundle3, NOW), "Использование ⚠")

    def test_summary_uses_settings_plan(self) -> None:
        self.settings.update(api_key="oc_sk_x", plan="go-plus", save=False)
        bundle = api.Bundle(
            fetched_at=NOW, meters={"rolling": meter(0)}, rows=self.rows
        )
        text = usage.summary_text(bundle, NOW)
        self.assertIn("plan: go-plus", text)
        self.assertIn("menu bar: $1.50 · 5h 0%", text)


class RenderTests(SettingsCase):
    def _bundle(self) -> api.Bundle:
        rows = [
            api.UsageRow(
                day=TODAY,
                provider="opencode-go",
                model="deepseek-v4.1-flash",
                requests=231,
                input_tokens=491200,
                output_tokens=388400,
                cache_read_tokens=77_700_000,
                cost_usd=Decimal("0.68"),
            ),
            api.UsageRow(
                day=TODAY,
                provider="opencode",
                model="mimo-v2.6-flash-free",
                requests=230,
                input_tokens=812800,
                output_tokens=199700,
                cache_read_tokens=19_400_000,
                cost_usd=Decimal("0"),
            ),
        ]
        return api.Bundle(
            fetched_at=NOW,
            meters={
                "rolling": meter(0, 4.71),
                "weekly": meter(1, 141),
                "monthly": meter(0, 706),
            },
            models={
                "deepseek-v4.1-flash": api.ModelInfo(
                    "deepseek-v4.1-flash", "DeepSeek V4.1 Flash 1214", {"go": 100.0}
                )
            },
            rows=rows,
        )

    def test_render_html_english_default(self) -> None:
        bundle = self._bundle()
        html = render.render_html(bundle, "today", NOW)
        for needle in [
            "5-hour window",
            "Weekly",
            "Monthly",
            "0% used",
            "1% used",
            "Cost",
            "Requests",
            "Tokens",
            "$0.68",
            "231",
            "Usage by Model",
            "Monthly left",
            "of $100",
            "left",
            "Daily Cost",
            "action:'range',value:'7d'",
            "Resets in 4h 42m",
            "Track your requests",
            "2 models",
        ]:
            self.assertIn(needle, html)
        self.assertIn("$99.32 left", html)
        self.assertIn("0.7% used", html)
        self.assertIn("2 models · 2 providers", html)
        self.assertIn("action:'view',value:'settings'", html)
        self.assertNotIn("Credits", html)
        self.assertNotIn("No credits left", html)
        self.assertNotIn("console page", html)
        self.assertIn("mimo-v2.6-flash-free", html)

    def test_render_html_russian(self) -> None:
        self.settings.language = "ru"
        html = render.render_html(self._bundle(), "today", NOW)
        for needle in [
            "Использование",
            "Сегодня",
            "5-часовое окно",
            "Неделя",
            "0% использовано",
            "Расход",
            "Запросы",
            "Токены",
            "Использование по моделям",
            "Остаток лимита",
            "осталось",
            "из $100",
            "Расход по дням",
            "Обновлено",
            "Настройки",
            "Обновить",
            "Сброс через 4 ч 42 мин",
            "2 модели · 2 провайдера",
        ]:
            self.assertIn(needle, html)
        self.assertIn('<html lang="ru">', html)
        self.assertIn("$99.32 осталось", html)

    def test_render_errors_only_real_errors(self) -> None:
        bundle = api.Bundle(
            fetched_at=NOW, errors={"usage_export": "HTTP 403: forbidden"}
        )
        html = render.render_html(bundle, "today", NOW)
        self.assertIn("Partial data", html)
        self.assertIn("usage_export", html)
        self.assertNotIn("console page", html)
        self.assertNotIn("console:", html)
        self.settings.language = "ru"
        html_ru = render.render_html(bundle, "today", NOW)
        self.assertIn("Часть данных недоступна", html_ru)

    def test_render_settings_html(self) -> None:
        self.settings.update(
            api_key="oc_sk_secret_value_1234",
            plan="go-plus",
            refresh_seconds=45,
            save=False,
        )
        html = render.render_settings_html()
        for needle in [
            "Settings",
            'id="api_key"',
            "oc_sk_…1234",
            '<option value="go-plus" selected>Go Plus</option>',
            'value="45"',
            "save_settings",
            'id="language"',
            '<option value="en" selected>English</option>',
            '<option value="ru">Русский</option>',
        ]:
            self.assertIn(needle, html)
        self.assertNotIn("oc_sk_secret_value_1234", html)
        self.assertIn(
            "API key is required.", render.render_settings_html("API key is required.")
        )

    def test_render_settings_html_empty_and_russian(self) -> None:
        html = render.render_settings_html()
        self.assertIn("No API key saved yet.", html)
        self.settings.update(
            api_key="oc_sk_secret_value_1234",
            plan="go",
            refresh_seconds=60,
            language="ru",
            save=False,
        )
        html_ru = render.render_settings_html()
        for needle in [
            "Настройки",
            "API-ключ OpenCode Console",
            "План Go",
            "Язык",
            "Сохранить",
            "Отмена",
            '<option value="ru" selected>Русский</option>',
            "Сохранённый ключ: oc_sk_…1234",
        ]:
            self.assertIn(needle, html_ru)
        self.assertNotIn("oc_sk_secret_value_1234", html_ru)


if __name__ == "__main__":
    unittest.main()
