# Weekly Log

## 2026-12-24 (v0.1.0 → v0.2.0)
- **Дата:** 2026-12-24
- **Что сделано:**
  - Инициализирован репозиторий `quant-mvp`, документы управления (`BACKLOG`, `DECISIONS` ADR-001..003, `RISK_RULES`, `ARCHITECTURE`, `OPERATIONS`), `CHANGELOG.md` и GitHub Actions CI.
  - Настроен безопасный CCXT-адаптер для Bybit EU Demo (`api-demo.bybit.eu`) с fallback-чтением балансов через `/v5/account/transaction-log`.
  - Реализован рабочий read-only прототип: `Bybit EU public` (`BTCUSDC`, `BTCEUR`, `ETHUSDC`, `SOLUSDC`) + `S&P 500 / NASDAQ / VIX` → SQLite + отчёт с `breakeven%` и Kill Switch + `dry-run` алерты.
  - Добавлены 15 юнит-тестов (все зелёные без сети и ключей).
- **Что сломалось:**
  - На `api-demo.bybit.eu` `/v5/account/wallet-balance`, `/v5/user/query-api` и `/v5/asset/transfer/query-account-coins-balance` отдают HTTP `404` даже без ключа → обошли через `/v5/account/transaction-log`.
  - На Windows `sqlite3` не закрывал файл через `with sqlite3.connect(...)` → исправлено явным `conn.close()` в `@contextmanager`.
- **Метрики (сделки / комиссии):**
  - Сделки: 0 (режим сбора данных и read-only проверок)
  - Комиссии: 0 (текущий тариф Bybit EU spot: `0.25%` / `0.25%`)
- **План на следующую неделю:**
  - Перенести/подключить радар Tron/USDT (`v0.3.0`) и заполнить `TG_TOKEN` / `CHAT_ID`.
  - Перевыпустить demo-ключ Bybit EU с привязкой к IP перед VPS.
  - Начать paper-исполнитель с локальным учётом PnL (`v0.4.0`).

## Шаблон записи (YYYY-MM-DD)
- **Дата:** YYYY-MM-DD
- **Что сделано:**
  -
- **Что сломалось:**
  -
- **Метрики (сделки / комиссии):**
  - Сделки: 0
  - Комиссии: 0
- **План на следующую неделю:**
  -
