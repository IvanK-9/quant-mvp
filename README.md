# quant-mvp

![CI](https://github.com/IvanK-9/quant-mvp/actions/workflows/ci.yml/badge.svg)

Каркас системы мониторинга рынка (Bybit EU public + макроиндексы) и безопасного тестирования торгового исполнителя в режиме Demo Trading под регуляторику ЕС/MiCA.

- Текущая версия: `v0.2.0` (следующая: `v0.3.0` — радар Tron/USDT и Telegram-алерты).
- Режим работы: строго `USE_TESTNET=true` / `USE_DEMO=true` до завершения 14-дневного прогона без сбоев.

## Архитектура

```mermaid
flowchart LR
    PUB["Bybit EU Public"] --> RADAR["src/radar"]
    MACRO["S&P 500 / NASDAQ / VIX"] --> RADAR
    RADAR --> DB[("SQLite")]
    DB --> PAPER["src/trader/paper (Kill Switch)"]
    PAPER --> ALERT["stdout / Telegram"]
    DEMO["Bybit EU Demo"] --> CLIENT["src/trader/client (CCXT)"]
```

## Статус модулей

| Модуль | Статус | Назначение |
| --- | --- | --- |
| `src/config.py` | Done | Загрузка `.env`, безопасные дефолты |
| `src/storage.py` | Done | SQLite-снимки рынка, макроиндексов и PnL |
| `src/radar/market.py` | Done | Живые spot-тикеры Bybit EU public без ключей |
| `src/radar/macro.py` | Done | Индексы S&P 500, NASDAQ, VIX |
| `src/alerts.py` | Done | Telegram-уведомления с fallback в консоль |
| `src/trader/client.py` | Done | CCXT-адаптер, блок `mainnet`, fallback балансов (`transaction-log`) |
| `src/trader/paper.py` | Done | Kill Switch (`3%` / `10%`), `breakeven%` (`0.25%` fee), VIX-режим |
| `src/trader/smoke_check.py` | Done | Read-only проверка биржи (`BTC/USDC`, комиссии, балансы) |
| `src/main.py` | Done | CLI: `collect`, `watch`, `report`, `demo-check` |
| `src/radar/` (Tron/USDT) | Planned (`v0.3.0`) | Мониторинг кошельков Tron/USDT |

## Быстрый старт

Требуется Python 3.11+ (CI работает на Python 3.12).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m src.main collect
.\.venv\Scripts\python.exe -m src.main watch --interval 60 --cycles 5
.\.venv\Scripts\python.exe -m src.main report
.\.venv\Scripts\python.exe -m src.main demo-check
```

Проверка кода и тестов:

```powershell
.\.venv\Scripts\python.exe -m compileall -q src tests
.\.venv\Scripts\python.exe -m unittest discover -v
```

## Документация

- [CHANGELOG.md](CHANGELOG.md) — история версий и известные ограничения.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — слои, потоки данных, ограничения Bybit EU.
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — запуск, проверка здоровья, Kill Switch, ротация ключей.
- [docs/DECISIONS.md](docs/DECISIONS.md) — журнал решений (`ADR-001`..`ADR-003`).
- [docs/RISK_RULES.md](docs/RISK_RULES.md) — правила риска.
- [docs/BACKLOG.md](docs/BACKLOG.md) — план работ по этапам.
- [docs/WEEKLY_LOG.md](docs/WEEKLY_LOG.md) — шаблон еженедельных отчётов.
