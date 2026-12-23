# Backlog

## In Progress
- [ ] Модуль радара криптокошельков (Tron/USDT + Telegram алерты + SQLite).

## To Do
- [ ] Модуль сбора фоновых индексов (S&P 500, NASDAQ, VIX).
- [ ] Исполнитель ордеров на CCXT (Testnet/Demo) с аппаратным Kill Switch и локальным журналом PnL.
- [ ] Деплой на Oracle Cloud VPS и прогон 14 дней на бумаге.

## Done
- [x] Создание репозитория.
- [x] Выбор бирж под регуляторику ЕС/MiCA (OKX / Bybit EU).
- [x] Отказ от MEXC.
- [x] Настройка базового каркаса проекта.
- [x] Выпуск и read-only проверка тестовых API-ключей (Bybit EU Demo Trading).
- [x] CCXT-клиент с защитой от mainnet и smoke-check (`src/trader/client.py`, `src/trader/smoke_check.py`).
