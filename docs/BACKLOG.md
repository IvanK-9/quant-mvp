# Backlog

## In Progress
- [ ] Исполнитель ордеров на CCXT (Testnet/Demo) с аппаратным Kill Switch и локальным журналом PnL.

## To Do
- [ ] Деплой на Oracle Cloud VPS и прогон 14 дней на бумаге.

## Done
- [x] Создание репозитория.
- [x] Выбор бирж под регуляторику ЕС/MiCA (OKX / Bybit EU).
- [x] Отказ от MEXC.
- [x] Настройка базового каркаса проекта.
- [x] Выпуск и read-only проверка тестовых API-ключей (Bybit EU Demo Trading).
- [x] CCXT-клиент с защитой от mainnet, fallback балансов (`transaction-log`) и smoke-check (`v0.1.0`).
- [x] Взрослая документация (`CHANGELOG.md`, `ARCHITECTURE.md`, `OPERATIONS.md`) и GitHub Actions CI.
- [x] Модуль сбора фоновых индексов (S&P 500, NASDAQ, VIX) и живых spot-котировок Bybit EU public в SQLite (`v0.2.0`).
- [x] CLI-прототип (`collect`, `watch`, `report`, `demo-check`), оценка Kill Switch и `breakeven%` (`v0.2.0`).
- [x] Модуль радара криптокошельков (Tron/USDT + Telegram dry-run/alerts + SQLite дедупликация, `v0.3.0`).
