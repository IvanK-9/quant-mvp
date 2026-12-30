# Deploy на Oracle Cloud VPS (Ubuntu)

Конфигурация рассчитана на безопасный 14-дневный read-only сбор (`collect --wallets --notify`) каждые 15 минут без торговых ордеров.

## 1. Клонирование и установка
```bash
sudo mkdir -p /opt/quant-mvp
sudo chown "$USER:$USER" /opt/quant-mvp
git clone https://github.com/IvanK-9/quant-mvp.git /opt/quant-mvp
cd /opt/quant-mvp
bash deploy/install_vps.sh
```

Если пользователь на VPS отличается от `ubuntu`, передай `APP_USER="$USER" bash deploy/install_vps.sh`.

## 2. Настройка `.env` (секреты только на сервере)
```bash
chmod 600 /opt/quant-mvp/.env
nano /opt/quant-mvp/.env
```
Заполнить:
- `TG_TOKEN` и `CHAT_ID` — для алертов в Telegram (если пусто, бот пишет только в `journalctl`).
- `TRONGRID_API_KEY` — опционально, убирает риск лимита `429` на TronGrid.
- `EXCHANGE_API_KEY` и `EXCHANGE_API_SECRET` — **новый** demo-ключ Bybit EU с привязкой к публичному IP VPS (`curl -s ifconfig.me`). Старый ключ, попавший в чат/скриншот, удалить в UI.
- Оставить `USE_TESTNET=true` и `USE_DEMO=true`.

## 3. Проверка и наблюдение
```bash
# Разовый ручной запуск через systemd
sudo systemctl start quant-mvp-collect.service
sudo journalctl -u quant-mvp-collect.service -n 50 --no-pager

# Расписание таймеров (сбор каждые 15 мин + новости раз в час + разбор по расписанию)
systemctl list-timers 'quant-mvp-*'

# Ручной запуск аналитического разбора или новостей
sudo systemctl start quant-mvp-digest.service
sudo systemctl start quant-mvp-news.service

# Проверить алерт о падении вручную
sudo systemctl start quant-mvp-failure-alert@quant-mvp-collect.service.service

# Отчёт из накопленной SQLite-базы
/opt/quant-mvp/.venv/bin/python -m src.main report
/opt/quant-mvp/.venv/bin/python -m src.main demo-check
```

## 4. Обновление и остановка
```bash
# Обновление
cd /opt/quant-mvp && git pull --ff-only && .venv/bin/python -m pip install -r requirements.txt && .venv/bin/python -m unittest discover -q

# Остановка таймера
sudo systemctl disable --now quant-mvp-collect.timer
```
