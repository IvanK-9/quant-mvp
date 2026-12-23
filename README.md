# quant-mvp

MVP системы мониторинга ончейн-активности и рыночных индексов с последующим тестированием торгового исполнителя на CCXT в режиме Testnet/Demo Trading под регуляторику ЕС/MiCA (OKX / Bybit EU).

## Структура проекта

```text
quant-mvp/
├── docs/
│   ├── BACKLOG.md      # задачи по этапам (In Progress, To Do, Done)
│   ├── DECISIONS.md    # архитектурные и организационные решения (ADR)
│   ├── RISK_RULES.md   # правила риска и параметры Kill Switch
│   └── WEEKLY_LOG.md   # шаблон еженедельного отчета
├── src/
│   ├── __init__.py
│   ├── config.py       # загрузка переменных окружения из .env
│   ├── radar/          # сбор данных по кошелькам и индексам
│   └── trader/         # торговый бот и Kill Switch
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Локальный запуск

Требуется Python 3.11+.

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Заполните `.env` тестовыми ключами и оставьте `USE_TESTNET=true` до завершения 14-дневного прогона.
