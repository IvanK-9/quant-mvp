# quant-mvp · Design Spec (Google Stitch)

Дизайн-система и спецификация экранов для Telegram-алертов и будущего Mini App (`quant-mvp`).

## Design Tokens

| Токен | Значение | Назначение |
| --- | --- | --- |
| Background | `#0B0E14` | Основной фон |
| Card | `#121722` | Карточки и таблицы |
| Border | `#1E2636` | Тонкая обводка `1px` |
| Accent | `#22D3EE` | Акцент, ссылки, графики |
| Positive / OK | `#10B981` | Рост, узкий спред (`< 5 bps`), Kill Switch OK |
| Warning | `#F59E0B` | Средний спред (`5–25 bps`) |
| Negative / Alert | `#F43F5E` | Падение, широкий спред (`> 25 bps`), сбой |
| Text primary | `#F1F5F9` | Заголовки и числа |
| Text muted | `#8B97AD` | Подписи и метки |
| Radius | `16px` | Карточки |
| Typography | `Inter` + tabular monospace | Цены, `Δ%`, `RNG%`, `SPR`, `BE%` |

## Экраны для генерации в Stitch

1. **Evening / Morning Digest (390px mobile-first)**:
   - Шапка: `quant-mvp`, green dot, badge `Evening Digest · 12h`, чипы `VIX 14.82 · Calm`, `Kill Switch: OK`, `Uptime 98%`.
   - Карточка **Bybit EU · Line 1 (4 пары)**: `BTCEUR`, `BTCUSDC`, `ETHUSDC`, `SOLUSDC` (`last`, `Δ%`, `RNG%`, `SPR`, `BE`).
   - Карточка **OKX EU Demo · Line 2 (8 пар)**: `BTCUSDC`, `ETHUSDC`, `SOLUSDC`, `DOGEUSDC`, `BTCEUR`, `ETHEUR`, `LINKUSDC`, `SOLEUR` с цветовой маркировкой спреда.
   - Полоса **Macro & Paper Risk** (2 карточки рядом: индексы `S&P 500 / NASDAQ / VIX` и прогресс-бары `Day DD / Total DD`).
   - Карточка **Tron USDT Radar** со ссылкой `Tronscan ↗`.
   - Блок **Daily Takeaway & Micro-Lesson** с левым cyan-акцентом.

2. **Compact 15m Push Alert**:
   - Минималистичная карточка на 4–6 строк для быстрых алертов и `OnFailure`-уведомлений.

## Подключение Stitch MCP

1. Создай API-ключ на [stitch.withgoogle.com](https://stitch.withgoogle.com) → **Stitch Settings → API Keys → Create Key**.
2. Добавь remote MCP-сервер:
   - Endpoint: `https://stitch.googleapis.com/mcp`
   - Header: `X-Goog-Api-Key: <YOUR_STITCH_API_KEY>`
3. Экспортированные экраны/HTML сохраняй в папку `design/exports/`.
