# Architecture

## Общая схема

```mermaid
flowchart LR
    PUB["Bybit EU Public API"] --> RADAR["src/radar (market, macro)"]
    MACRO["Yahoo Finance Chart API"] --> RADAR
    RADAR --> DB[("SQLite data/quant_mvp.db")]
    DB --> PAPER["src/trader/paper (Kill Switch, PnL)"]
    PAPER --> ALERT["src/alerts (stdout / Telegram)"]
    DEMO["Bybit EU Demo API"] --> CLIENT["src/trader/client (CCXT)"]
    CLIENT --> CHECK["src/trader/smoke_check"]
```

## Слои и ответственность
- `src/config.py`: загрузка `.env` через `python-dotenv`, строгий парсинг булевых флагов (`USE_TESTNET`, `USE_DEMO` по умолчанию `True`).
- `src/radar/`: read-only сбор внешних данных без торговых ключей (`market.py`, `okx_market.py`, `global_ref.py`, `macro.py`, `tron.py`, `news.py`).
- `src/storage.py`: локальная SQLite-база (`market_snapshots`, `macro_snapshots`, `wallet_events`, `news_sentiment`, `paper_orders`, `equity_snapshots`).
- `src/analytics.py` и `src/dashboard.py`: 4ч пульс, 12ч дайджест и автономный HTML-дашборд.
- `src/trader/client.py`: создание CCXT-клиента с жёсткой блокировкой mainnet и fallback-чтением `cashBalance` через `/v5/account/transaction-log`.
- `src/trader/paper.py`: расчёт безубыточного движения с учётом комиссии `0.25%` на сторону и проверка правил Kill Switch (`3%` дневная / `10%` общая просадка).
- `src/alerts.py`: отправка сводок в Telegram при наличии `TG_TOKEN` и `CHAT_ID`, иначе печать в консоль.
- `src/main.py`: CLI-точка входа (`collect`, `watch`, `report`, `demo-check`).

## Известные внешние ограничения
- **EU/MiCA:** на Bybit EU нет `BTC/USDT`; рабочие spot-пары — `BTC/USDC`, `BTC/EUR`, `ETH/USDC`, `SOL/USDC`.
- **Bybit EU Demo (`api-demo.bybit.eu`):**
  - `/v5/account/wallet-balance`, `/v5/user/query-api`, `/v5/asset/transfer/query-account-coins-balance` возвращают HTTP `404`.
  - Цены в demo-стакане учебные, поэтому для рыночного анализа всегда используется публичный `https://api.bybit.eu`.
  - Базовая комиссия spot — `0.25%` maker / `0.25%` taker (`0.50%` на вход и выход).
  - Локальный сдвиг времени > 1 сек вызывает `10002`, поэтому включён `adjustForTimeDifference=True`.
