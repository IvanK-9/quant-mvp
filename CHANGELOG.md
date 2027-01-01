# Changelog

Формат основан на [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версионирование — SemVer (`v0.x.y`).

## [Unreleased]

## [0.11.0] - 2027-01-01
### Added
- Расширен радар макро и деривативов: `DXY` (`DX-Y.NYB`), `US 10Y` (`^TNX`), `Crypto Fear & Greed Index` (`alternative.me`) в `src/radar/macro.py`, а также `src/radar/funding.py` (`Funding Rate` и `Open Interest` для `BTC/ETH/SOL` в таблице `funding_snapshots`).
- Счётчик дней непрерывного сбора (`get_collection_days`) и счётчик сбоев за 24ч (`count_recent_failures`) в `src/health.py`, в шапке Telegram-отчётов и дайджестов.
- Флаги `collect --prices-only` и `collect --macro-only` в `src/main.py`, плюс вывод главного новостного заголовка в `digest`.
- Новая сетка `systemd`-таймеров (`deploy/`): тихий сбор цен и Funding Rate каждые `5 мин`, макро каждые `15 мин`, кошельки Tron каждые `20 мин`, новости каждый `1 час`, подробный Telegram-дайджест `1 раз в час` (`:03` каждого часа).

## [0.10.2] - 2026-12-30
### Added
- Поддержка `GEMINI_API_KEY` и `GEMINI_MODEL` в `src/radar/news.py` (`gemini_api` → `finbert_api` → `lexicon` fallback): оценка всей пачки RSS-заголовков одним JSON-запросом с учётом крипто-контекста.
- Тест `_parse_gemini_response` в `tests/test_news.py` (всего 38 тестов).

## [0.10.1] - 2026-12-30
### Added
- Часовой systemd-таймер новостей `deploy/quant-mvp-news.service` + `deploy/quant-mvp-news.timer` для накопления плотного временного ряда `news_sentiment`.
- Часть D в `notebooks/quant_mvp_analysis.ipynb`: склейка `news_sentiment` с будущей доходностью цены (`+1ч`, `+4ч`, `+12ч`) по корзинам (Негатив / Нейтрал / Позитив) и расчёт `Hit Rate`.

## [0.10.0] - 2026-12-30
### Added
- Новостной радар `src/radar/news.py`: сбор RSS (`Cointelegraph`, `Yahoo BTC`), оценка через `ProsusAI/finbert` (Hugging Face Inference API при наличии `HF_TOKEN`) и автоматический fallback на словарный скоринг без токена.
- Таблица `news_sentiment` в `src/storage.py` с дедупликацией по заголовку.
- CLI-команда `news` и флаг `digest --news` (включён в `deploy/quant-mvp-digest.service`, без влияния на 15-минутный сбор).
- Юнит-тесты `tests/test_news.py` (всего 37 тестов).

## [0.9.1] - 2026-12-26
### Changed
- `src/dashboard.py`: убраны `cdn.tailwindcss.com`, `Material Symbols` CDN и inline `<script>`; вместо них — чистый встроенный CSS (адаптивная 12-колоночная desktop-сетка `max-w-[1280px]`, спарклайны `64×18`, 4×2 сетка OKX EU Demo) и нативный `<details>/<summary>` для блока «Ликбез».
- `notebooks/quant_mvp_analysis.ipynb`: 6-месячный бэктест `1h`-свечей (3 стратегии × 2 тарифа) с подробными комментариями на русском.

### Added
- `src/alerts.py`: функция `send_document` для отправки файлов через Telegram Bot API.
- `src/main.py`: флаг `--notify` у команды `dashboard` и автоотправка `dashboard.html` файлом в Telegram вместе с полным 12ч дайджестом (`07:00` и `19:00 UTC`).

## [0.9.0] - 2026-12-26
### Added
- Автономный мобильный HTML-дашборд `src/dashboard.py` в стиле **Google Stitch** (dark mode `#0B0E14` / `#121722` / `#22D3EE`, inline SVG-спарклайны, чипы `Пульс`, карточки `Bybit EU`, `OKX EU Demo` с цветовой шкалой спредов, `Global USDT Index`, `Macro`, `Paper Risk` с прогресс-барами, `Tron USDT Radar` и раскрывающийся `Ликбез`).
- CLI-команда `dashboard --hours 12 --out data/dashboard.html` в `src/main.py` и автообновление `data/dashboard.html` при каждом запуске `digest`.
- Ежедневный атомарный бэкап SQLite-баз `scripts/backup_sqlite.py` (`quant-mvp-backup.timer`, `02:30 UTC`) с выгрузкой в **Oracle Cloud Object Storage** (`HTTP 200`, Always Free `20 GB`).
- Юнит-тесты `tests/test_dashboard.py` и `tests/test_backup.py`.

## [0.8.0] - 2026-12-26
### Added
- Read-only 3-я линия по `ADR-005`: `src/radar/global_ref.py` (public API без ключей и аккаунтов: `Binance`, `OKX Global`, `Bybit Global`, пары `BTCUSDT`, `ETHUSDT`, `SOLUSDT`, `DOGEUSDT`).
- Расчёт медианного эталона **`Global USDT Index`** (`compute_global_index`, `fetch_latest_global_index`) и изолированный сборщик `scripts/global_collect.py` → `data/global_ref.db`.
- Systemd-комплект `deploy/quant-mvp-global-collect.service` + `deploy/quant-mvp-global-collect.timer` (запуск каждые 15 мин).
- Блок `Global USDT Index (ref, ADR-005)` (индекс, спред, `vsEU` в bps, число источников `src/3`) в `15m` Telegram-алерте (`src/main.py`), `4ч` пульсе и `12ч` дайджесте (`src/analytics.py`).
- Индикатор `Global ✓/⚠/✗` в `src/health.py` и загрузка `global_ref.db` в `scripts/pull_dbs.sh`.
- `ADR-005` в `docs/DECISIONS.md` и юнит-тесты `tests/test_global_ref.py`.

## [0.7.0] - 2026-12-26
### Added
- Модуль проверки свежести подсистем `src/health.py` (`collect_system_health`, `format_health_line`) и строка `Пульс: Bybit ✓ · OKX ✓ · Macro ✓ · Tron ✓ · Analytics ✓` в каждом 15-минутном Telegram-алерте (`src/main.py`).
- Блок `Spot · OKX EU Demo` (8 пар) в 15-минутных Telegram-алертах (`build_telegram_report`).
- 4-часовой аналитический пульс `build_analytics_pulse_html` в `src/analytics.py`: текстовые спарклайны (`▁▂▃▄▅▆▇█`), отношение `RNG/BE`, 5-критерийный рейтинг отбора пар (`★/•/·`), кросс-биржевое сравнение `Bybit (Live) vs OKX (Demo)` (`spread_diff_bps`, `basis_%`), атомарное сохранение `data/analytics_latest.json` и ссылка `Open in Google Colab`.
- Флаг `--mode auto|short|full` в команде `digest`; таймер `deploy/quant-mvp-digest.timer` переведён на запуск каждые 4 часа (`03,07,11,15,19,23 UTC`: полный разбор в `07/19`, короткий срез в остальные слоты).
- Ноутбук `notebooks/quant_mvp_analysis.ipynb` расширен кросс-биржевым сравнением `Bybit vs OKX`, матрицей корреляций 15m-доходностей и чек-листом отбора пар (совпадает с `src/analytics.py`); добавлен скрипт `scripts/pull_dbs.sh` для выгрузки баз с VPS в Colab.
- Дизайн-спецификация `design/DESIGN.md` для Google Stitch.
- Юнит-тесты `tests/test_health.py` и расширенные проверки в `tests/test_analytics.py` и `tests/test_cli.py`.

## [0.6.0] - 2026-12-25
### Added
- Адаптер второй линии `src/radar/okx_market.py` (`ccxt.myokx`, `eea.okx.com`, `set_sandbox_mode(True)`) для 8 spot-пар: `BTC/USDC`, `ETH/USDC`, `SOL/USDC`, `BTC/EUR`, `DOGE/USDC`, `LINK/USDC`, `ETH/EUR`, `SOL/EUR`.
- Отдельный сборщик `scripts/okx_collect.py` с записью в изолированную БД `data/okx_demo.db` (не смешивается с основной `quant_mvp.db` Bybit EU).
- Systemd-комплект второй линии: `deploy/quant-mvp-okx-collect.service` и `deploy/quant-mvp-okx-collect.timer` (запуск каждые 15 мин).
- Read-only smoke-скрипт `scripts/okx_smoke.py` для проверки подключения к `OKX EU Demo` (`fetch_ticker`, `fetch_balance`).
- Блок `OKX EU Demo · 2-я линия (8 пар)` в `build_digest_html` (`src/analytics.py`, опциональный параметр `okx_db_path`) для 2× дневного Telegram-дайджеста (`07:00` и `19:00 UTC`).
- Юнит-тесты: `test_create_exchange_client_myokx_uses_sandbox_mode` (`tests/test_client.py`), `tests/test_okx_radar.py`, тест OKX-блока в `tests/test_analytics.py` (всего 28 тестов).

### Fixed
- `src/trader/client.py`: переход на `set_sandbox_mode(True)`, если у биржи нет ключа `"demo"` в `client.urls` (исправляет `KeyError: 'demo'` для `myokx`/`okx`).
- `scripts/okx_collect.py`: исправлен импорт `count_rows` из `src.storage`.

### Verified
- `python -m src.trader.smoke_check` с `myokx` (`eea.okx.com`, Demo): 768 рынков, `BTC/USDC` тикер, комиссии `maker=0.001 / taker=0.002`, баланс `{}`.
- Вечерний Telegram-дайджест `2026-12-25 19:00:13 UTC` успешно ушёл с блоком `OKX EU Demo · 2-я линия (8 пар)` (5 срезов, `17:57–18:59 UTC`).

## [0.5.4] - 2026-12-24
### Fixed
- Экранирование `classify_vix_regime` (`&lt;18`) и `&gt;=` в `src/analytics.py` для корректного разбора HTML Telegram API.
- `src/alerts.py`: при ошибке Telegram API выбрасывается `RuntimeError` с телом ответа без URL/токена бота в traceback.

## [0.5.3] - 2026-12-24
### Added
- Модуль периодической аналитики и ликбеза `src/analytics.py` (`collect_window_stats`, `build_digest_html`): статистика за окно (`Δ%`, `Range%`, средний спред, покрытие порога Bybit EU `0.50%` vs OKX EU `0.20%`, режим VIX, потоки Tron USDT, выводы и мини-ликбез).
- CLI-команда `digest --hours 12 --notify` в `src/main.py`.
- Systemd-таймер `deploy/quant-mvp-digest.timer` + `deploy/quant-mvp-digest.service` (два раза в сутки: `07:00` и `19:00 UTC` / `08:00` и `20:00 CET`).
- Юнит-тесты `tests/test_analytics.py` (всего 26 тестов без сети и ключей).

## [0.5.2] - 2026-12-24
### Changed
- Оформление Telegram-алертов переведено на компактный HTML (`src/alerts.py`, `build_telegram_report` в `src/main.py`): шапка с режимом VIX и статусом риска, моноширинная таблица `<pre>` (цена, `Δ`, `24h`, `BE%`), сигнальная строка пробоя порога комиссии, кликабельные ссылки Tronscan для переводов `Tron/USDT` и компактный блок paper-риска.
- Добавлен флаг `--notify` в команду `report` для отправки сводки без повторного сбора данных.
- Расширены тесты `tests/test_cli.py` (всего 24 теста).

## [0.5.1] - 2026-12-24
### Added
- Флаг `--wallets` в команде `watch` для опроса Tron/USDT на каждом цикле.
- Команда `alert-failure` и systemd template-юнит `deploy/quant-mvp-failure-alert@.service` с `OnFailure=` в `quant-mvp-collect.service`.
- Обновлён `deploy/install_vps.sh` (установка обоих юнитов) и добавлены тесты `tests/test_cli.py` (всего 23 теста).

### Verified
- Локальный 2-часовой прогон `watch --interval 900 --cycles 8 --notify`: 8/8 циклов за `1h 45m 37s`, код выхода `0`, 0 ошибок; БД выросла до `market=44`, `macro=33`, `wallets=3`, `equity=3`, `paper_orders=2`.

## [0.5.0] - 2026-12-24
### Added
- Комплект деплоя под Oracle Cloud VPS (Ubuntu) в `deploy/`: `quant-mvp-collect.service` (hardened oneshot systemd-юнит), `quant-mvp-collect.timer` (запуск каждые 15 мин), идемпотентный `install_vps.sh` и инструкция `deploy/README.md`.
- `.gitattributes` с принудительными окончаниями строк `LF` для `*.sh`, `*.service`, `*.timer`.
- Зафиксирован `ADR-004` (сравнение комиссий spot Bybit EU `0.25%` vs OKX EU `0.08%–0.20%`).

## [0.4.0] - 2026-12-24
### Added
- Paper-исполнитель ордеров `src/trader/executor.py` (`compute_portfolio`, `submit_paper_order`) с исполнением по реальному `ask` (покупка) и `bid` (продажа), учётом комиссии `0.25%` на сторону и блокировкой новых ордеров при срабатывании Kill Switch (`BLOCKED_KILL_SWITCH`).
- Хранилище ордеров в `src/storage.py` (`save_paper_order`, `fetch_paper_orders`).
- CLI-команды `paper-buy`, `paper-sell`, `paper-status` и интеграция портфеля в `report`.
- Юнит-тесты `tests/test_executor.py` (круг сделки со спредом и комиссией, отказ при нехватке средств, блокировка Kill Switch); всего 21 тест без сети и ключей.

### Verified
- Живой круг на `data/quant_mvp.db`: `BUY/SELL 0.005 BTCUSDC` (`47706.70` / `47706.30`), комиссии `1.1927 USDC`, итоговый капитал `998.81 USDC` (`dd=0.12%`, `Kill Switch: OK`).

## [0.3.0] - 2026-12-24
### Added
- Модуль радара Tron/USDT `src/radar/tron.py` (публичный TronGrid API, валидация адресов, опциональный `TRONGRID_API_KEY`, backoff-повтор при HTTP `429`).
- Фильтрация `type == "Transfer"` (исключает `Approval`-события `uint256::max` из TronGrid).
- Таблица SQLite `wallet_events` с дедупликацией `UNIQUE(wallet, tx_id)` и выборкой последних переводов в `report`.
- CLI-команда `wallets` и флаг `collect --wallets`.
- Юнит-тесты `tests/test_tron.py` (всего 18 тестов без сети и ключей).

### Verified
- Живой опрос 3 публичных кошельков Tron без `429`: сохранены 3 реальных перевода (`1,291.00`, `13,123.00`, `1,531.49 USDT`), `Approval`-спам отфильтрован.

## [0.2.0] - 2026-12-24
### Added
- SQLite-хранилище `src/storage.py` (`market_snapshots`, `macro_snapshots`, `equity_snapshots`, `paper_orders`) с корректным закрытием соединений.
- Сборщик живых spot-котировок Bybit EU public `src/radar/market.py` (`BTCUSDC`, `BTCEUR`, `ETHUSDC`, `SOLUSDC`, расчёт `spread_bps`).
- Сборщик фоновых индексов `src/radar/macro.py` (S&P 500 `^GSPC`, NASDAQ `^IXIC`, VIX `^VIX` через Yahoo Finance chart API, изоляция ошибок по тикерам).
- Отправка сводок `src/alerts.py` (Telegram при наличии `TG_TOKEN`/`CHAT_ID`, иначе `dry-run` в stdout).
- Модуль оценки рисков `src/trader/paper.py` (Kill Switch `3%` / `10%`, расчёт `breakeven%` с комиссией `0.25%` на сторону, классификация режима VIX).
- Единый CLI `src/main.py` (`collect`, `watch`, `report`, `demo-check`).
- 8 новых юнит-тестов (`tests/test_radar.py`, `tests/test_storage_and_paper.py`), всего 15 тестов без сети и ключей.

### Verified
- Живой 2-цикловый прогон `watch --interval 6 --cycles 2 --notify` записал `market=8`, `macro=6`, `equity=1` в `data/quant_mvp.db` и показал дельту, спред и `breakeven%`.
- `demo-check` подтвердил `Balances [bybit_transaction_log]: {'BTC': '1', 'ETH': '1', 'USDC': '50000', 'USDT': '50000'}`.

## [0.1.0] - 2026-12-23
### Added
- Каркас Python 3.11+ и документы управления: `BACKLOG.md`, `DECISIONS.md` (`ADR-001`..`ADR-003`), `RISK_RULES.md`, `WEEKLY_LOG.md`.
- Конфигурация `src/config.py` с безопасными дефолтами (`USE_TESTNET=true`, `USE_DEMO=true`, `EXCHANGE_HOSTNAME=bybit.eu`).
- Безопасная фабрика CCXT-клиента `src/trader/client.py` с блокировкой mainnet (`SafetyGuardError`).
- Fallback-чтение балансов через `/v5/account/transaction-log` для Bybit EU Demo (`fetch_account_balances`).
- Read-only диагностика `src/trader/smoke_check.py`.
- Юнит-тесты `tests/test_config.py` и `tests/test_client.py` (7 тестов, без сети и ключей).
- GitHub Actions CI (`compileall` + `unittest` на Python 3.12).
- Документация `docs/ARCHITECTURE.md` и `docs/OPERATIONS.md`.

### Known Limitations
- На `api-demo.bybit.eu` роуты `/v5/account/wallet-balance`, `/v5/user/query-api` и `/v5/asset/transfer/query-account-coins-balance` возвращают HTTP `404` даже без ключа.
- Пары `BTC/USDT` на Bybit EU нет (MiCA); базовые пары — `BTC/USDC`, `BTC/EUR`, `ETH/USDC`, `SOL/USDC`.
- Spot-комиссия на демо-счёте составляет `0.25%` maker / `0.25%` taker (`0.50%` круг).
