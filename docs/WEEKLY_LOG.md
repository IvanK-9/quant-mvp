# Weekly Log

## 2026-12-26 (v0.5.3 → v0.7.0)
- **Дата:** 2026-12-25 — 2026-12-26
- **Что сделано:**
  - **Периодическая аналитика и ликбез (`v0.5.3`–`v0.5.4`):** добавлен `src/analytics.py`, CLI `digest`, systemd-таймер (`07:00` и `19:00 UTC`), экранирование HTML для Telegram (`&lt;18`, `&gt;=`) и редакция токена бота из ошибок.
  - **Доступ к VPS и Git-деплой:** восстановлен SSH-доступ к `ubuntu@129.151.210.180` (`~/.ssh/id_ed25519`), настроен конвейер `git push` (SSH → GitHub) / `git pull` на VPS (`/opt/quant-mvp`).
  - **Вторая линия OKX EU Demo (`v0.6.0`):** подключён адаптер `src/radar/okx_market.py` (`ccxt.myokx`, `eea.okx.com`, `set_sandbox_mode(True)`) на 8 пар (`BTC/USDC`, `ETH/USDC`, `SOL/USDC`, `BTC/EUR`, `DOGE/USDC`, `LINK/USDC`, `ETH/EUR`, `SOL/EUR`), изолированный сборщик `scripts/okx_collect.py` → `data/okx_demo.db`, отдельный таймер `quant-mvp-okx-collect.timer` (15 мин) и smoke-скрипт `scripts/okx_smoke.py`.
  - **Автоаналитика 4ч, Пульс и Colab (`v0.7.0`):** добавлен `src/health.py` (строка `Пульс: Bybit ✓ · OKX ✓ · Macro ✓ · Tron ✓ · Analytics ✓`) и блок `Spot · OKX EU Demo` в 15-минутный Telegram-алерт; таймер `quant-mvp-digest.timer` переведён на запуск каждые 4ч (`03,07,11,15,19,23 UTC`, `--mode auto`: короткий срез со sparklines, `RNG/BE`, рейтингом `★/•/·`, `Bybit vs OKX` и `data/analytics_latest.json` + полные разборы в `07/19 UTC`); обновлён `notebooks/quant_mvp_analysis.ipynb`, добавлены `scripts/pull_dbs.sh` и `design/DESIGN.md` (Google Stitch).
- **Что сломалось и как исправлено:**
  - `ccxt.okx` по умолчанию стучался на `www.okx.com` и возвращал `50119 API key doesn't exist` → добавлен `hostname="eea.okx.com"`.
  - Временно на стороне OKX EU Demo (`eea.okx.com`) возникал сбой `503 / 50001 Service temporarily unavailable` на `/api/v5/account/balance` — после восстановления эндпоинт и `smoke_check` прошли с `0` ошибок.
  - В `src/trader/client.py` вызов `enable_demo_trading(True)` падал с `KeyError: 'demo'` для `myokx`/`okx` → добавлена проверка `"demo" in client.urls` с fallback на `set_sandbox_mode(True)`.
  - В `scripts/okx_collect.py` был импорт `get_table_counts` вместо `count_rows` → исправлено в `d75baac`.
- **Метрики (сделки / данные / тесты):**
  - Реальные сделки: `0` (строго `USE_TESTNET=true`, `USE_DEMO=true`).
  - Автотесты на VPS: **30/30 OK** (`0.536s`), упавших systemd-юнитов: `0`.
  - Накоплено на VPS (`26.12 13:13 UTC`): `quant_mvp.db` (`market=820`, `macro=615`, `wallets=1`, `paper_orders=0`), `okx_demo.db` (`8` пар каждые 15 мин).
  - Первое сравнение `Bybit (Live) vs OKX (Demo)` за 4ч: `BTCUSDC` (`0.3` vs `0.5 bps`, `basis +0.01%`), `ETHUSDC` (`0.4` vs `15.3 bps`), `SOLUSDC` (`2.1` vs `16.7 bps`), `BTCEUR` (`0.0` vs `26.1 bps`); лидер OKX по рейтингу: `BTCUSDC` (`5/5`, `RNG/BE 6.2x`).
  - Ресурсы VPS (`VM.Standard.E2.1.Micro`): ~`365Mi / 956Mi` RAM (`439Mi` свободно), диск `6.7G / 45G` (`15%`).
- **План на следующую неделю:**
  - Перевыпустить `OKX_API_SECRET` в OKX EU Demo (старый ключ засветился в чате) и обновить `/opt/quant-mvp/.env`.
  - Перевыпустить demo-ключ Bybit EU с привязкой к IP VPS.
  - Продолжить 14-дневный сбор, раз в 2–3 дня делать разбор в Google Colab (`scripts/pull_dbs.sh`) и отсеять слабые пары из 8 на OKX EU.
  - При желании — закрыть 4 организационных вопроса из `ADR-001`.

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
