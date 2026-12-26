# quant-mvp

![CI](https://github.com/IvanK-9/quant-mvp/actions/workflows/ci.yml/badge.svg)

Каркас системы мониторинга рынка (Bybit EU public + макроиндексы) и безопасного тестирования торгового исполнителя в режиме Demo Trading под регуляторику ЕС/MiCA.

- Текущая версия: `v0.6.0` (следующая: `v1.0.0` после 14-дневного прогона на VPS).
- Режим работы: строго `USE_TESTNET=true` / `USE_DEMO=true` до завершения 14-дневного прогона без сбоев.

## Архитектура

```mermaid
flowchart LR
    PUB["Bybit EU Public (4 пары)"] --> RADAR["src/radar"]
    MACRO["S&P 500 / NASDAQ / VIX"] --> RADAR
    TRON["TronGrid TRC-20"] --> RADAR
    RADAR --> DB[("quant_mvp.db")]
    OKX["OKX EU Demo (myokx, 8 пар)"] --> OKXR["src/radar/okx_market"]
    OKXR --> OKXDB[("okx_demo.db")]
    DB --> DIGEST["src/analytics (Telegram HTML)"]
    OKXDB --> DIGEST
    DB --> PAPER["src/trader/executor (Kill Switch)"]
    PAPER --> ALERT["stdout / Telegram"]
    DEMO["Bybit EU / OKX EU Demo"] --> CLIENT["src/trader/client (CCXT)"]
```

## Статус модулей

| Модуль | Статус | Назначение |
| --- | --- | --- |
| `src/config.py` | Done | Загрузка `.env`, безопасные дефолты |
| `src/storage.py` | Done | SQLite: рынок, макро, Tron-события, ордера, капитал |
| `src/radar/market.py` | Done | Живые spot-тикеры Bybit EU public (4 пары) без ключей |
| `src/radar/okx_market.py` | Done | Вторая линия: OKX EU Demo (`myokx`, `eea.okx.com`, 8 пар) |
| `src/radar/macro.py` | Done | Индексы S&P 500, NASDAQ, VIX |
| `src/radar/tron.py` | Done | Радар USDT (TRC-20) с дедупликацией и фильтром `Transfer` |
| `src/analytics.py` | Done | 2× дневной Telegram HTML-дайджест (Bybit EU + OKX EU Demo) и ликбез |
| `src/alerts.py` | Done | Telegram-уведомления с fallback в консоль и редакцией токена |
| `src/trader/client.py` | Done | CCXT-адаптер (`bybit`, `myokx`/`okx`), блок `mainnet`, fallback балансов |
| `src/trader/paper.py` | Done | Kill Switch (`3%` / `10%`), `breakeven%` (`0.25%` fee), VIX-режим |
| `src/trader/executor.py` | Done | Paper-ордера по `bid/ask`, комиссии, блок при Kill Switch |
| `src/trader/smoke_check.py` | Done | Read-only проверка биржи (`BTC/USDC`, комиссии, балансы) |
| `src/main.py` | Done | CLI: `collect`, `wallets`, `watch`, `report`, `digest`, `demo-check`, `paper-*` |
| `scripts/` | Done | `okx_collect.py` (2-я линия → `data/okx_demo.db`), `okx_smoke.py` |
| `deploy/` | Done | Systemd-юниты и таймеры (`collect`, `okx-collect`, `digest`, `failure-alert`) |

## Быстрый старт

Требуется Python 3.11+ (CI работает на Python 3.12).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m src.main collect --wallets
.\.venv\Scripts\python.exe -m src.main paper-buy BTCUSDC 0.005
.\.venv\Scripts\python.exe -m src.main paper-sell BTCUSDC 0.005
.\.venv\Scripts\python.exe -m src.main paper-status
.\.venv\Scripts\python.exe -m src.main report
.\.venv\Scripts\python.exe -m src.main demo-check
```

Проверка кода и тестов:

```powershell
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m unittest discover -v
```

## Аналитика (Google Colab) и дизайн (Google Stitch)

- [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/IvanK-9/quant-mvp/blob/main/notebooks/quant_mvp_analysis.ipynb) — анализ SQLite-баз `quant_mvp.db` (Bybit EU) и `okx_demo.db` (OKX EU Demo): таблицы `RNG% / BE% / spread_bps`, графики цен и спредов.
- [design/DESIGN.md](design/DESIGN.md) — дизайн-токены, спецификация экранов для **Google Stitch** и инструкция подключения Stitch MCP.

## Документация

- [CHANGELOG.md](CHANGELOG.md) — история версий и известные ограничения.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — слои, потоки данных, ограничения Bybit EU.
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — запуск, проверка здоровья, Kill Switch, ротация ключей.
- [docs/DECISIONS.md](docs/DECISIONS.md) — журнал решений (`ADR-001`..`ADR-003`).
- [docs/RISK_RULES.md](docs/RISK_RULES.md) — правила риска.
- [docs/BACKLOG.md](docs/BACKLOG.md) — план работ по этапам.
- [docs/WEEKLY_LOG.md](docs/WEEKLY_LOG.md) — шаблон еженедельных отчётов.
