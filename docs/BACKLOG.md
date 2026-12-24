# Backlog

## In Progress
- [ ] Прогон 14 дней на Oracle Cloud VPS (ожидает секретов и IP-привязанного ключа).

## To Do
- [ ] Заполнить `TG_TOKEN`, `CHAT_ID` и при желании `TRONGRID_API_KEY` в `.env` на VPS.
- [ ] Перевыпустить demo-ключ Bybit EU с привязкой к IP сервера и удалить старый.
- [ ] Сравнить и при необходимости подключить OKX EU Demo (`ADR-004`).
- [ ] Добавить CCXT-исполнение demo-ордеров после валидации 14-дневного прогона.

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
- [x] Модуль радара криптокошельков (Tron/USDT + Telegram dry-run/alerts + SQLite дедупликация + фильтр `Transfer`, `v0.3.0`).
- [x] Paper-исполнитель с учётом `bid/ask`, комиссий `0.25%` и блокировкой ордеров по Kill Switch (`v0.4.0`).
- [x] Сравнение комиссий Bybit EU vs OKX EU (`ADR-004`).
- [x] Комплект деплоя `deploy/` (systemd service/timer, `install_vps.sh`, runbook, `v0.5.0`).
