"""UI translations (English default, Russian).

The active language comes from the Settings singleton unless an explicit
language is passed to t_lang() (used for validation messages in Settings).
"""

from __future__ import annotations

from .config import DEFAULT_LANGUAGE, Settings, normalize_language

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "app_title": "Usage",
        "subtitle": "Track your requests, tokens and spending.",
        "loading": "Loading usage…",
        "range_today": "Today",
        "range_7d": "7d",
        "range_30d": "30d",
        "range_90d": "90d",
        "meter_rolling": "5-hour window",
        "meter_weekly": "Weekly",
        "meter_monthly": "Monthly",
        "meter_unavailable": "Go usage meters unavailable",
        "percent_used": "{pct}% used",
        "reset_now": "Resetting now",
        "resets_in_s": "Resets in {s}s",
        "resets_in_m": "Resets in {m}m",
        "resets_in_hm": "Resets in {h}h {m}m",
        "resets_in_dh": "Resets in {d}d {h}h",
        "partial_data": "Partial data",
        "stat_cost": "Cost",
        "stat_requests": "Requests",
        "stat_tokens": "Tokens",
        "models_title": "Usage by Model",
        "table_model": "Model",
        "table_req": "Req",
        "table_cost": "Cost",
        "table_monthly_left": "Monthly left",
        "no_usage": "No usage in this range.",
        "free": "free",
        "na": "n/a",
        "left_exhausted": "$0.00 left",
        "left_remaining": "≈ {amount} left",
        "limit_used_line": "of {limit} · {pct}% used",
        "monthly_tooltip": "Monthly limit {limit} · used this cycle {spent}",
        "token_in": "in {v}",
        "token_cache": "cache {v}",
        "token_out": "out {v}",
        "token_cw": "cw {v}",
        "daily_title": "Daily Cost",
        "daily_last_7": "Last 7 days",
        "daily_last_range": "Last {range}",
        "daily_max": "max {amount}",
        "footer_updated": "Updated {time} · {plan}",
        "settings": "Settings",
        "refresh": "Refresh",
        "open_console": "Open Console ↗",
        "quit": "Quit",
        "title_loading": "Usage …",
        "title_warning": "Usage ⚠",
        "status_rolling": "5h {pct}%",
        "settings_subtitle": "Stored locally on this Mac.",
        "back": "Back",
        "api_key_label": "OpenCode Console API key",
        "api_key_hint_saved": "Saved key: {masked} — leave blank to keep it.",
        "api_key_hint_empty": "No API key saved yet.",
        "api_key_placeholder_saved": "Leave blank to keep saved key",
        "api_key_placeholder_empty": "Paste API key",
        "plan_label": "Go plan",
        "refresh_label": "Refresh interval (seconds)",
        "language_label": "Language",
        "save": "Save",
        "cancel": "Cancel",
        "settings_note_a": "Use an owner/admin API key with ",
        "settings_note_link": " access from ",
        "settings_note_tail": (
            ". The key is stored in Application Support with file permissions 600."
        ),
        "err_api_key_required": "API key is required.",
        "err_refresh_numeric": (
            "Refresh interval must be a number of seconds (minimum 15)."
        ),
        "err_save_failed": "Could not save settings: {error}",
        "error_api_key": "API key is not set — open Settings from the menu bar app",
    },
    "ru": {
        "app_title": "Использование",
        "subtitle": "Запросы, токены и расходы.",
        "loading": "Загрузка…",
        "range_today": "Сегодня",
        "range_7d": "7д",
        "range_30d": "30д",
        "range_90d": "90д",
        "meter_rolling": "5-часовое окно",
        "meter_weekly": "Неделя",
        "meter_monthly": "Месяц",
        "meter_unavailable": "Go-лимиты недоступны",
        "percent_used": "{pct}% использовано",
        "reset_now": "Сброс сейчас",
        "resets_in_s": "Сброс через {s} с",
        "resets_in_m": "Сброс через {m} мин",
        "resets_in_hm": "Сброс через {h} ч {m} мин",
        "resets_in_dh": "Сброс через {d} д {h} ч",
        "partial_data": "Часть данных недоступна",
        "stat_cost": "Расход",
        "stat_requests": "Запросы",
        "stat_tokens": "Токены",
        "models_title": "Использование по моделям",
        "table_model": "Модель",
        "table_req": "Запр.",
        "table_cost": "Расход",
        "table_monthly_left": "Остаток лимита",
        "no_usage": "Нет использования за этот период.",
        "free": "бесплатно",
        "na": "н/д",
        "left_exhausted": "$0.00 осталось",
        "left_remaining": "≈ {amount} осталось",
        "limit_used_line": "из {limit} · {pct}% исп.",
        "monthly_tooltip": "Месячный лимит {limit} · использовано за цикл {spent}",
        "token_in": "вх {v}",
        "token_cache": "кэш {v}",
        "token_out": "исх {v}",
        "token_cw": "зап {v}",
        "daily_title": "Расход по дням",
        "daily_last_7": "Последние 7 дней",
        "daily_last_range": "Последние {range}",
        "daily_max": "макс. {amount}",
        "footer_updated": "Обновлено {time} · {plan}",
        "settings": "Настройки",
        "refresh": "Обновить",
        "open_console": "Открыть консоль ↗",
        "quit": "Выйти",
        "title_loading": "Использование …",
        "title_warning": "Использование ⚠",
        "status_rolling": "5ч {pct}%",
        "settings_subtitle": "Хранится локально на этом Mac.",
        "back": "Назад",
        "api_key_label": "API-ключ OpenCode Console",
        "api_key_hint_saved": (
            "Сохранённый ключ: {masked} — оставьте поле пустым, чтобы не менять."
        ),
        "api_key_hint_empty": "API-ключ ещё не сохранён.",
        "api_key_placeholder_saved": "Оставьте пустым, чтобы сохранить текущий",
        "api_key_placeholder_empty": "Вставьте API-ключ",
        "plan_label": "План Go",
        "refresh_label": "Интервал обновления (секунды)",
        "language_label": "Язык",
        "save": "Сохранить",
        "cancel": "Отмена",
        "settings_note_a": "Используйте API-ключ владельца/админа с правом ",
        "settings_note_link": " в ",
        "settings_note_tail": ". Ключ хранится в Application Support с правами 600.",
        "err_api_key_required": "Введите API-ключ.",
        "err_refresh_numeric": (
            "Интервал обновления должен быть числом секунд (минимум 15)."
        ),
        "err_save_failed": "Не удалось сохранить настройки: {error}",
        "error_api_key": "API-ключ не задан — откройте Настройки в меню-баре",
    },
}


def t_lang(lang: str | None, key: str, **kwargs: object) -> str:
    """Return a translated string for an explicit language code.

    Returns:
        Localized message, falling back to English and then the key itself.
    """
    language = normalize_language(lang)
    template = STRINGS.get(language, {}).get(key)
    if template is None:
        template = STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if kwargs:
        return template.format(**kwargs)
    return template


def current_language() -> str:
    """Return the active UI language code from settings.

    Returns:
        Active language code (``"en"`` or ``"ru"``).
    """
    return Settings.instance().language


def t(key: str, **kwargs: object) -> str:
    """Return a translated string in the active UI language.

    Returns:
        Localized message for *key*.
    """
    return t_lang(current_language(), key, **kwargs)


def _ru_plural(number: int, one: str, few: str, many: str) -> str:
    n = abs(int(number)) % 100
    n1 = n % 10
    if 11 <= n <= 14:
        return many
    if n1 == 1:
        return one
    if 2 <= n1 <= 4:
        return few
    return many


def models_providers_tag(models: int, providers: int) -> str:
    """Render a pluralized ``N models · M providers`` tag.

    Returns:
        Localized tag text with proper plural forms.
    """
    if current_language() == "ru":
        m_word = _ru_plural(models, "модель", "модели", "моделей")
        p_word = _ru_plural(providers, "провайдер", "провайдера", "провайдеров")
        return f"{models} {m_word} · {providers} {p_word}"
    m_word = "model" if models == 1 else "models"
    p_word = "provider" if providers == 1 else "providers"
    return f"{models} {m_word} · {providers} {p_word}"
