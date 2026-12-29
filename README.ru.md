# OpenCode Usage — меню-бар для macOS

[English](README.md) | **Русский**

<img src="assets/icon.png" width="128" alt="OpenCode Usage icon">

Компактный status bar item для macOS: в строке меню `$0.69 · 5h 0%`, по клику — поповер с Go-лимитами, расходом, разбивкой по моделям и остатком месячного лимита по каждой модели. Настройки вводятся прямо в приложении — `.env` не нужен. Интерфейс доступен на **английском** (по умолчанию) и **русском** языках (переключается в «Настройки → Язык»).

## Установка

1. Скачать `OpenCode-Usage-0.2.0-arm64.dmg` со страницы [Releases](https://github.com/vispar-tech/opencode-usage-tray/releases).
2. Открыть DMG, перетащить **OpenCode Usage** в **Applications**.
3. Запустить приложение из Applications. Сборка подписана ad-hoc (без нотаризации Apple), поэтому при первом запуске macOS может попросить **Right-click → Open** или разрешить в **System Settings → Privacy & Security → Open Anyway**.
4. В окне **Settings** вставить API-ключ OpenCode Console (нужен ключ владельца/админа с правом **Usage › Read**), выбрать план (`Go` / `Go Plus` / `Go Teams`), язык (`English` / `Русский`) и интервал обновления. Нажать **Save**.

Сборка: Apple Silicon (`arm64`), проверено на macOS 14.4.

Настройки хранятся локально в `~/Library/Application Support/OpenCode Usage/config.json` (права `600`).

## Что показывает

- **Строка меню:** расход за сегодня (UTC) и 5-часовое окно — `$0.69 · 5h 0%` (в русском UI: `5ч 0%`).
- **Поповер:**
  - Go: `5-часовое окно`, `Неделя`, `Месяц` — прогресс-бары, `% использовано`, `Сброс через ...`.
  - `Расход / Запросы / Токены` за диапазон `Сегодня / 7д / 30д / 90д`.
  - `Использование по моделям`: запросы, стоимость, токены и **Остаток лимита** — остаток месячного лимита по каждой модели.
  - `Расход по дням` — дневные бары.
  - `Настройки`, `Обновить`, `Открыть консоль ↗`, `Выйти`.
- Автообновление (по умолчанию 60 секунд, минимум 15).
- Язык интерфейса: английский (по умолчанию) / русский; хранится в настройках.

## Данные

Только документированные публичные эндпоинты OpenCode:

| Блок | Источник | Авторизация |
|---|---|---|
| 5-часовое окно / Неделя / Месяц (%, сброс) | `GET https://opencode.ai/inference/go/v1/usage` | API key |
| Лимиты моделей | `GET https://opencode.ai/inference/go/v1/models` (`go.monthly_usage`) | не нужна |
| Расход / Запросы / Токены, Использование по моделям, Расход по дням | `GET https://opencode.ai/console/api/v2/usage/export?range=90d` (+ `user_id` из `/console/api/v2/me` для personal key) | API key (scope **Usage › Read**, владелец/админ) |

## Как считается «Остаток лимита» в «Использование по моделям»

Для строк с провайдером `opencode-go` берётся лимит модели из каталога (`go.monthly_usage[план]`, например `$100` для `deepseek-v4.1-flash` на плане Go) и вычитается `cost_usd` этой модели за текущий биллинг-цикл (из экспорта, начало цикла = `monthly.resetsAt` минус 1 месяц). Показывается `≈ $X осталось` и процент использования. Это оценка по документации Go: `$1.50` на модели с лимитом `$15` = `10%` месячного лимита. Общий процент «Месяц» в карточке Go — точный, из `/inference/go/v1/usage`.

## Ограничения

- `usage/export` отдаёт только **дневную** агрегацию (UTC), поэтому вместо почасового графика — **Расход по дням**, а «Сегодня» — сегодняшний UTC-день.
- **Request Log** и **Credits** не показываются: в публичном API этих данных нет.
- Экспорт требует ключ владельца/админа с правом **Usage › Read**; иначе в поповере будет баннер с текстом ошибки.
- Приложение не нотаризовано Apple (ad-hoc подпись); для распространения без предупреждений Gatekeeper нужен Developer ID сертификат и notarization.

## Разработка

Зависимости управляются через [Poetry](https://python-poetry.org/) (`pyproject.toml` + `poetry.lock`, виртуальное окружение в `.venv` благодаря `poetry.toml`).

```bash
poetry install                                      # установить runtime- и dev-зависимости (PyInstaller)
poetry run python -m unittest discover -s tests -v  # тесты логики без сети
poetry run ruff check .                             # линтер
poetry run mypy opencode_usage                      # проверка типов
poetry run python -m opencode_usage --print         # текстовый отчёт (Application Support config)

./run.sh                                            # запуск из исходников (через Poetry env)
./scripts/build_dist.sh                             # PyInstaller .app + DMG в dist/
```

Для отладки можно указать отдельную папку настроек: `--config-dir /tmp/oc-config` или `OPENCODE_USAGE_CONFIG_DIR=/tmp/oc-config`.

## Структура

```
.
├── .gitignore
├── README.md                # English (по умолчанию)
├── README.ru.md             # Русский
├── pyproject.toml           # Poetry: метаданные и зависимости
├── poetry.lock
├── poetry.toml              # виртуальное окружение в проекте (.venv)
├── run.sh
├── assets/
│   ├── AppIcon.icns         # иконка macOS-приложения
│   └── icon.png             # исходник/превью иконки 1024×1024
├── packaging/
│   └── launcher.py          # точка входа для PyInstaller
├── scripts/
│   ├── build_dist.sh        # сборка .app (PyInstaller) + DMG + SHA256SUMS в dist/
│   └── make_icon.py         # генерация icon.png и AppIcon.icns
├── opencode_usage/
│   ├── __init__.py
│   ├── __main__.py
│   ├── api.py               # HTTP-клиент, парсинг JSON/CSV, collect()
│   ├── cli.py               # argparse, --print / --html / запуск GUI
│   ├── config.py            # singleton Settings (Application Support/config.json)
│   ├── i18n.py              # строки интерфейса English/Russian
│   ├── render.py            # HTML поповера и настроек
│   ├── ui.py                # PyObjC: NSStatusItem + NSPopover + WKWebView
│   └── usage.py             # агрегация, форматирование, месячный остаток
└── tests/
    └── test_usage.py
```
