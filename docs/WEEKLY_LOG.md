# Weekly Log

## 2026-12-24 (v0.1.0 → v0.4.0)
- **Дата:** 2026-12-24
- **Что сделано:**
  - Инициализирован репозиторий `quant-mvp`, документы управления (`BACKLOG`, `DECISIONS` ADR-001..003, `RISK_RULES`, `ARCHITECTURE`, `OPERATIONS`), `CHANGELOG.md` и GitHub Actions CI.
  - Настроен безопасный CCXT-адаптер для Bybit EU Demo (`api-demo.bybit.eu`) с fallback-чтением балансов через `/v5/account/transaction-log`.
  - Реализован сбор реальных данных: `Bybit EU public` (`BTCUSDC`, `BTCEUR`, `ETHUSDC`, `SOLUSDC`) + `S&P 500 / NASDAQ / VIX` + радар `Tron/USDT` с SQLite-дедупликацией.
  - Реализован paper-исполнитель (`paper-buy`, `paper-sell`, `paper-status`) с реальным `bid/ask`, комиссиями `0.25%` и жёсткой блокировкой новых ордеров при срабатывании Kill Switch.
  - Добавлен 21 юнит-тест (все зелёные без сети и ключей).
- **Что сломалось:**
  - На `api-demo.bybit.eu` `/v5/account/wallet-balance`, `/v5/user/query-api` и `/v5/asset/transfer/query-account-coins-balance` отдают HTTP `404` даже без ключа → обошли через `/v5/account/transaction-log`.
  - На Windows `sqlite3` не закрывал файл через `with sqlite3.connect(...)` → исправлено явным `conn.close()` в `@contextmanager`.
  - TronGrid без задержки отдавал HTTP `429`, а также возвращал `Approval`-события `uint256::max` → добавлен backoff + фильтр `type == "Transfer"` + опциональный `TRONGRID_API_KEY`.
- **Метрики (сделки / комиссии):**
  - Сделки: 2 paper-ордера (`BUY/SELL 0.005 BTCUSDC`), 0 блокировок Kill Switch.
  - Комиссии: `1.1927 USDC` (тариф Bybit EU spot `0.25%` / `0.25%`, остаток капитала `998.81 USDC`).
- **План на следующую неделю:**
  - Заполнить `TG_TOKEN`, `CHAT_ID`, `TRONGRID_API_KEY` и перевыпустить demo-ключ Bybit EU с привязкой к IP.
  - Настроить запуск на Oracle Cloud VPS (`systemd` / cron) для 14-дневного прогона (`v1.0.0`).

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
