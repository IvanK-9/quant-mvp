"""Сбор фоновых рыночных индексов (S&P 500, NASDAQ, VIX) без платных ключей."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from src.storage import MacroSnapshot

DEFAULT_MACRO_TICKERS: tuple[tuple[str, str], ...] = (
    ("^GSPC", "S&P 500"),
    ("^IXIC", "NASDAQ"),
    ("^VIX", "VIX"),
)

_YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; quant-mvp/0.2)"}


def parse_yahoo_chart(
    ticker: str,
    label: str,
    payload: dict[str, Any],
    ts_utc: str | None = None,
) -> MacroSnapshot:
    """Извлекает последнюю цену и изменение за день из ответа Yahoo Finance chart API."""
    chart = payload.get("chart")
    if not isinstance(chart, dict):
        raise ValueError(f"Unexpected chart payload for {ticker}")
    results = chart.get("result") or []
    if not results or not isinstance(results[0], dict):
        error = chart.get("error")
        raise ValueError(f"No chart result for {ticker}: {error!r}")

    meta = results[0].get("meta") or {}
    price = meta.get("regularMarketPrice")
    if price is None:
        raise ValueError(f"Missing regularMarketPrice for {ticker}")

    price_f = float(price)
    prev_raw = meta.get("chartPreviousClose") or meta.get("previousClose")
    prev_f = float(prev_raw) if prev_raw not in (None, 0) else None
    change_pct = (
        round(((price_f - prev_f) / prev_f) * 100.0, 2)
        if prev_f is not None and prev_f > 0
        else None
    )

    return MacroSnapshot(
        ts_utc=ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ticker=ticker,
        label=label,
        price=round(price_f, 2),
        prev_close=round(prev_f, 2) if prev_f is not None else None,
        change_pct=change_pct,
        currency=str(meta.get("currency") or "USD"),
    )


def fetch_macro_indices(
    tickers: tuple[tuple[str, str], ...] = DEFAULT_MACRO_TICKERS,
    timeout: int = 10,
) -> tuple[list[MacroSnapshot], list[str]]:
    """Забирает индексы по очереди; ошибки отдельных тикеров возвращает списком."""
    ts_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    snapshots: list[MacroSnapshot] = []
    errors: list[str] = []

    for ticker, label in tickers:
        url = _YAHOO_CHART_URL.format(ticker=requests.utils.quote(ticker, safe=""))
        try:
            response = requests.get(
                url,
                params={"range": "1d", "interval": "5m"},
                headers=_HEADERS,
                timeout=timeout,
            )
            response.raise_for_status()
            snapshots.append(parse_yahoo_chart(ticker, label, response.json(), ts_utc=ts_utc))
        except Exception as exc:
            errors.append(f"{label} ({ticker}): {type(exc).__name__}: {exc}")

    return snapshots, errors
