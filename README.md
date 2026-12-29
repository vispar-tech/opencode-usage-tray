# OpenCode Usage — macOS menu bar

<img src="assets/icon.png" width="128" alt="OpenCode Usage icon">

Компактный status bar item для macOS: в строке меню `$0.69 · 5h 0%`, по клику — поповер с Go-лимитами, расходом, разбивкой по моделям и остатком месячного лимита по каждой модели. Настройки вводятся прямо в приложении — `.env` не нужен.

## Установка

1. Скачать `OpenCode-Usage-0.1.1-arm64.dmg` со страницы [Releases](https://github.com/vispar-tech/opencode-usage-tray/releases).
2. Открыть DMG, перетащить **OpenCode Usage** в **Applications**.
3. Запустить приложение из Applications. Сборка подписана ad-hoc (без нотаризации Apple), поэтому при первом запуске macOS может попросить **Right-click → Open** или разрешить в **System Settings → Privacy & Security → Open Anyway**.
4. В открывшемся окне **Settings** вставить API-ключ OpenCode Console (нужен ключ владельца/админа с правом **Usage › Read**), выбрать план (`Go`, `Go Plus`, `Go Teams`) и интервал обновления. Нажать **Save**.

Сборка: Apple Silicon (`arm64`), проверено на macOS 14.4.

Настройки хранятся локально в `~/Library/Application Support/OpenCode Usage/config.json` (права `600`). Ключ можно изменить в любой момент через **Settings** в поповере.

## Что показывает

- **Строка меню:** расход за сегодня (UTC) и 5-часовое окно — `$0.69 · 5h 0%`.
- **Поповер:**
  - Go: `5-hour window`, `Weekly`, `Monthly` — прогресс-бары, `% used`, `Resets in ...`.
  - `Cost / Requests / Tokens` за диапазон `Today / 7d / 30d / 90d`.
  - `Usage by Model`: запросы, стоимость, токены и **Monthly left** — остаток месячного лимита модели.
  - `Daily Cost` — дневные бары.
  - `Settings`, `Refresh`, `Open Console ↗`, `Quit`.
- Автообновление (по умолчанию раз в 60 секунд, минимум 15).

## Данные

Только документированные публичные эндпоинты OpenCode:

| Блок | Источник | Авторизация |
|---|---|---|
| 5-hour / Weekly / Monthly (%, resets) | `GET https://opencode.ai/inference/go/v1/usage` | API key |
| Лимиты моделей | `GET https://opencode.ai/inference/go/v1/models` (`go.monthly_usage`) | не нужна |
| Cost / Requests / Tokens, Usage by Model, Daily Cost | `GET https://opencode.ai/console/api/v2/usage/export?range=90d` (+ `user_id` из `/console/api/v2/me` для personal key) | API key (нужен scope **Usage › Read**, владелец/админ) |

## Как считается «Monthly left» в Usage by Model

Для строк с провайдером `opencode-go` берётся лимит модели из каталога (`go.monthly_usage[план]`, например `$100` для `deepseek-v4.1-flash` на плане Go) и вычитается `cost_usd` этой модели за текущий биллинг-цикл (из экспорта, начало цикла = `monthly.resetsAt` минус 1 месяц). Показывается `≈ $X left` и процент использования. Это оценка по документации Go: `$1.50` на модели с лимитом `$15` = `10%` месячного лимита. Общий процент Monthly в карточке Go — точный, из `/inference/go/v1/usage`.

## Ограничения

- `usage/export` отдаёт только **дневную** агрегацию (UTC), поэтому вместо почасового графика — **Daily Cost** по дням, а «Today» — сегодняшний UTC-день.
- **Request Log** и **Credits** не показываются: в публичном API этих данных нет.
- Экспорт требует ключ владельца/админа с правом **Usage › Read**; иначе в поповере будет баннер с текстом ошибки.
- Приложение не нотаризовано Apple (ad-hoc подпись); для распространения без предупреждений Gatekeeper нужен Developer ID сертификат и notarization.

## Разработка

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v   # тесты логики без сети

./run.sh --print                                    # текстовый отчёт (использует Application Support config)
./run.sh                                            # запуск из исходников
./scripts/build_dist.sh                             # PyInstaller .app + DMG в dist/
```

Для отладки можно указать отдельную папку настроек: `--config-dir /tmp/oc-config` или `OPENCODE_USAGE_CONFIG_DIR=/tmp/oc-config`.

## Структура

```
.
├── .gitignore
├── README.md
├── pyproject.toml
├── requirements.txt
├── run.sh
├── assets/
│   ├── AppIcon.icns         # иконка macOS-приложения
│   └── icon.png             # исходник/превью иконки 1024×1024
├── packaging/
│   └── launcher.py          # точка входа для PyInstaller
├── scripts/
│   ├── build_dist.sh        # сборка .app (PyInstaller) + DMG + SHA256SUMS в dist/
│   └── make_icon.py         # генерация icon.png и AppIcon.icns
├── src/
│   └── opencode_usage/
│       ├── __init__.py
│       ├── __main__.py
│       ├── api.py           # HTTP-клиент, парсинг JSON/CSV, collect()
│       ├── cli.py           # argparse, --print / --html / запуск GUI
│       ├── config.py        # настройки в Application Support/config.json
│       ├── render.py        # HTML поповера и Settings
│       ├── ui.py            # PyObjC: NSStatusItem + NSPopover + WKWebView
│       └── usage.py         # агрегация, форматирование, месячный остаток
└── tests/
    └── test_usage.py
```
