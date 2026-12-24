# Operations Runbook

## 1. Первичная настройка
1. Создать `.venv` (Python 3.11+):
   - Windows: `py -3.12 -m venv .venv && .\.venv\Scripts\python.exe -m pip install -r requirements.txt`
   - Linux/macOS: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. Скопировать `.env.example` в `.env`.
3. Оставить `USE_TESTNET=true` и `USE_DEMO=true` до завершения 14-дневного прогона.

## 2. Проверка здоровья
```bash
python -m src.trader.smoke_check
python -m unittest discover -v
```
Ожидаемый результат `smoke_check`: 128 spot-пар, тикер `BTC/USDC`, `open_orders=0`, комиссии `0.0025 / 0.0025`, балансы с источником `bybit_transaction_log` (или `ccxt`).

## 3. Остановка и Kill Switch
- Любой цикл `watch` безопасно останавливается по `Ctrl+C` (SQLite закрывается после каждой записи).
- При срабатывании Kill Switch (дневная просадка > 3% или общая > 10%):
  1. Новые ордера блокируются.
  2. Отправляется алерт (Telegram при заполненном `.env`, иначе stdout).
  3. Проверяются открытые ордера на бирже и причина просадки в `docs/WEEKLY_LOG.md`.

## 4. Ротация API-ключей
- Выпуск нового ключа строго с отключённым `Withdraw`.
- Без привязки к IP ключ Bybit EU действует 3 месяца; перед деплоем на Oracle Cloud VPS выпустить новый ключ с IP whitelist.
- Старый ключ удалить в UI биржи сразу после проверки нового через `smoke_check`.
- Никогда не коммитить `.env` и не вставлять ключи в `.env.example`, чат или скриншоты.

## 5. Релизный чеклист
1. `python -m compileall -q src tests` и `python -m unittest discover -v` проходят без ошибок.
2. `git status` не содержит `.env`, `*.db` и секретов.
3. Обновлены `CHANGELOG.md`, `docs/BACKLOG.md` и (раз в неделю) `docs/WEEKLY_LOG.md`.
4. Создан тег SemVer (`git tag -a vX.Y.Z -m "..." && git push origin main --tags`).
