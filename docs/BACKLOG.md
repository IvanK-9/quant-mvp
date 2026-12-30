# Backlog

## In Progress
- [ ] Прогон 14 дней на Oracle Cloud VPS (`eu-stockholm-1`, таймер каждые 15 мин).

## To Do
- [ ] Перевыпустить `OKX_API_SECRET` в OKX EU Demo и `OCI_BACKUP_PAR_URL` (write-only PAR) — старые значения передавались в чате — и обновить `/opt/quant-mvp/.env`.
- [ ] Перевыпустить demo-ключ Bybit EU с привязкой к IP сервера и удалить старый.
- [ ] Периодически проверять свободный слот `VM.Standard.A1.Flex` (`eu-stockholm-1 AD-1`) при необходимости расширения RAM.
- [ ] При появлении `429` добавить `TRONGRID_API_KEY` в `.env` на VPS.
- [ ] Закрыть 4 организационных вопроса из `ADR-001` до перехода на микро-бюджет.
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
- [x] Комплект деплоя `deploy/` (systemd service/timer, `OnFailure` алерт, `install_vps.sh`, runbook, `v0.5.0`–`v0.5.1`).
- [x] HTML-оформление Telegram-алертов и запуск 24/7 на Oracle Cloud VPS (`TG_TOKEN` / `CHAT_ID`, `v0.5.2`).
- [x] Аналитический дайджест 2× в день с мини-ликбезом (`v0.5.3`–`v0.5.4`).
- [x] Подключена вторая линия `OKX EU Demo` (`ccxt.myokx`, `eea.okx.com`, 8 пар, изолированная `data/okx_demo.db`, systemd-таймер каждые 15 мин, блок в Telegram-дайджесте, `v0.6.0`).
- [x] Автоаналитика каждые 4ч (`Bybit vs OKX`, sparklines, рейтинг пар, `analytics_latest.json`), строка `Пульс: ✓/⚠` и `OKX EU Demo` в 15m алерте, `scripts/pull_dbs.sh` и расширенный Colab-ноутбук (`v0.7.0`).
- [x] Третья линия `Global USDT Index` (`ADR-005`, public API без ключей: `Binance`, `OKX Global`, `Bybit Global`, `data/global_ref.db`, таймер 15 мин, блок в 15m/4ч/12ч Telegram-отчётах, `v0.8.0`).
- [x] Добавлен 6-месячный бэктест `1h`-свечей (3 стратегии × 2 тарифа) в Colab-ноутбук (`651b685`).
- [x] Настроен Budget Alert `zero-cost-guard` (`1 SEK`) и ежедневные атомарные бэкапы SQLite в Oracle Cloud Object Storage (`quant-mvp-backups`, `HTTP 200`, `02:30 UTC`).
- [x] Накачен дизайн Google Stitch — адаптивный desktop/mobile HTML-дашборд `data/dashboard.html` (`v0.9.0`–`v0.9.1`).
- [x] Добавлены `ADR-005` (глобальные биржи как read-only эталон) и `ADR-006` (аллокация бюджета `€1,000` и микро-пилот `$50–$100`).
- [x] Починен Google Colab (`notebooks/quant_mvp_analysis.ipynb`: fallback свечей `Bybit EU` / `OKX EEA`, Часть C `ProsusAI/finbert`, Часть D проверка «новости → цена»).
- [x] Новостной радар `src/radar/news.py` (`Gemini API` → `FinBERT` → `lexicon`, таблица `news_sentiment`, часовой systemd-таймер `quant-mvp-news.timer`, `v0.10.0`–`v0.10.2`).
