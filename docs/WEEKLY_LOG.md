# Weekly Log

## 2026-12-24 (v0.1.0 → v0.5.2)
- **Дата:** 2026-12-24
- **Что сделано:**
  - **Каркас и дисциплина (`v0.1.0`):** инициализирован репозиторий `quant-mvp`, документы управления (`BACKLOG`, `DECISIONS` `ADR-001`..`ADR-004`, `RISK_RULES`, `ARCHITECTURE`, `OPERATIONS`), `CHANGELOG.md` и GitHub Actions CI (`compileall` + `unittest` на Python 3.12).
  - **Биржевой адаптер (`v0.1.0`):** подключён `Bybit EU Demo` (`api-demo.bybit.eu`) с жёсткой блокировкой `mainnet` (`SafetyGuardError`) и fallback-чтением балансов через `/v5/account/transaction-log`.
  - **Сбор данных (`v0.2.0`–`v0.3.0`):** запущен SQLite-коллектор живых spot-котировок `Bybit EU public` (`BTCUSDC`, `BTCEUR`, `ETHUSDC`, `SOLUSDC`), макроиндексов (`S&P 500`, `NASDAQ`, `VIX`) и радара переводов `Tron/USDT` (TronGrid, дедупликация в SQLite, фильтр `type == "Transfer"`).
  - **Paper-исполнитель и Kill Switch (`v0.4.0`):** реализованы `paper-buy`, `paper-sell`, `paper-status` с исполнением по `ask`/`bid`, комиссией `0.25%` и блокировкой ордеров (`BLOCKED_KILL_SWITCH`) при дневной просадке `> 3%` или общей `> 10%`.
  - **Деплой 24/7 и алерты (`v0.5.0`–`v0.5.2`):** собран комплект `deploy/` (`systemd`-сервис, таймер раз в 15 мин, `OnFailure=` алерт в Telegram), оформлены HTML-сводки с таблицей `<pre>`, порогом безубыточности и ссылками на Tronscan; развёрнуто и запущено на Oracle Cloud VPS (`eu-stockholm-1`, Python 3.11), **24/24 автотеста** без сети и ключей.
- **Что сломалось и как исправлено:**
  - На `api-demo.bybit.eu` эндпоинты `/v5/account/wallet-balance`, `/v5/user/query-api` и `/v5/asset/transfer/query-account-coins-balance` возвращают HTTP `404` → обошли через `/v5/account/transaction-log` (`cashBalance`).
  - На Windows `sqlite3` не закрывал файл через `with sqlite3.connect(...)` → добавлен `@contextmanager` с явным `conn.close()`.
  - TronGrid без задержки отдавал HTTP `429` и возвращал `Approval`-события `uint256::max` → добавлены пауза `1.2s` + backoff + фильтр `type == "Transfer"`.
  - Локальный сдвиг часов > 1 сек вызывал `10002` на Bybit → включён `adjustForTimeDifference=True`.
- **Метрики (сделки / комиссии / прогоны):**
  - Реальные сделки: `0` (строго `USE_TESTNET=true`, `USE_DEMO=true`).
  - Paper-сделки: `2` (`BUY/SELL 0.005 BTCUSDC` по `47706.70` / `47706.30`), комиссии `1.1927 USDC` (`0.25%` на сторону), остаток `998.81 USDC`.
  - Локальный 2-часовой прогон (`watch`): `8/8` циклов за `1h 45m 37s`, `0` ошибок; на VPS стартовал непрерывный сбор каждые `15 мин` (`m=8`, `i=6`, `w=0`, `o=0`).
  - Сравнение комиссий (`ADR-004`): Bybit EU `0.25%/0.25%` (`0.50%` круг) против OKX EU `0.10%/0.20%` (`0.20%–0.40%` круг).
- **План на следующую неделю:**
  - Наблюдение за 14-дневным сбором на Oracle Cloud VPS и разбор накопленной базы по возвращении.
  - Подключение `OKX EU Demo` (`ccxt.myokx`, `eea.okx.com`) вторым адаптером (`v0.6.0`) после завершения KYC.
  - Закрытие 4 организационных вопросов с партнёром по `ADR-001` и перевыпуск demo-ключа Bybit EU с привязкой к IP VPS.

## Шаблон записи (YYYY-MM-DD)
- **Дата:** YYYY-MM-DD
- **Что сделано:**
  -
- **Что сломалось и как исправлено:**
  -
- **Метрики (сделки / комиссии / прогоны):**
  - Сделки: 0
  - Комиссии: 0
- **План на следующую неделю:**
  -
