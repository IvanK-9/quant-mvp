# Architecture & Governance Decisions

## ADR-001 (2026-12-23): Экономика и условия эксперимента
- Распределение чистой прибыли: 35% / 65%.
- Бюджет эксперимента: 1000 EUR.
- Порядок запуска: старт строго на тестнете, затем микро-бюджет $50–$100.

### Открытые вопросы к уточнению
- Налоговая база и владелец счета.
- Вычет расходов на сервер и API до распределения прибыли.
- Отсутствие финансовой ответственности разработчика за рыночные убытки.
- Права на кодовую базу при масштабировании.

## ADR-002 (2026-12-23): Выбор торговых площадок
- Выбраны OKX и Bybit EU: наличие лицензии MiCA в Швеции.
- Отказ от MEXC: нет лицензии MiCA, повышенные комиссии на API.
- Bitget оставлен в листе ожидания до завершения паспортизации в ЕС.

## ADR-003 (2026-12-23): Технические ограничения Bybit EU Demo Trading
- Рабочий эндпоинт: `https://api-demo.bybit.eu` (`hostname="bybit.eu"` + `enable_demo_trading(True)` + `adjustForTimeDifference=True`).
- Из-за MiCA на Bybit EU нет пары `BTC/USDT`; базовые spot-пары — `BTC/USDC`, `BTC/EUR`, `ETH/USDC`, `SOL/USDC`.
- Spot-комиссия на демо-счёте: `0.25%` maker / `0.25%` taker (`0.50%` круг).
- На шлюзе `api-demo.bybit.eu` роуты `/v5/account/wallet-balance`, `/v5/user/query-api` и `/v5/asset/transfer/query-account-coins-balance` возвращают HTTP `404` даже без ключа.
- Рабочий обход для балансов на Bybit EU Demo: при HTTP `404` в `fetch_balance()` используется `GET /v5/account/transaction-log?accountType=UNIFIED` с пагинацией по `nextPageCursor` (функция `fetch_account_balances` в `src/trader/client.py`). Ограничение: возвращается `cashBalance` без учёта средств в открытых лимитных ордерах (их учитывать отдельно через `fetch_open_orders`).
- Для полного контроля PnL и Kill Switch дополнительно вести локальный SQLite-журнал по исполненным ордерам (`/v5/execution/list`), при необходимости сравнить с OKX Demo Trading.

## ADR-004 (2026-12-24): Сравнение комиссий spot в ЕС/MiCA (Bybit EU vs OKX EU)
- **Bybit EU (`Non-VIP`):** `0.25%` maker / `0.25%` taker (`0.50%` круг). Подтверждено как на тарифе `bybit.eu`, так и через `fetch_trading_fee('BTC/USDC')` в Demo Trading. (На глобальном `bybit.com` ставка `0.10%`, но для резидентов ЕС применяется `bybit.eu`.)
- **OKX EU (`Regular`, spot-only):** `0.10%` maker / `0.20%` taker (`0.20%`–`0.40%` круг); при подключённом X-Perps/derivatives профиле — `0.08%` maker / `0.10%` taker (`0.16%`–`0.20%` круг).
- **Следствие для стратегии:**
  - На Bybit EU скальпинг с целью `< 0.6%` математически убыточен; тестировать движения от `1%+` или менять площадку.
  - Перед переходом с бумаги на микро-бюджет `$50–$100` проверить OKX EU Demo (лимитные maker-ордера снижают порог безубыточности в 2–3 раза, а стандартный `fetch_balance()` не требует обхода).
