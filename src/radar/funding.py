"""Сбор ставок финансирования (Funding Rate) и Open Interest с публичного API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from src.storage import FundingSnapshot

DEFAULT_FUNDING_SYMBOLS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
_BYBIT_LINEAR_TICKERS_URL = "https://api.bybit.com/v5/market/tickers"


def _to_float(raw: Any, default: float = 0.0) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def parse_bybit_funding(
    payload: dict[str, Any],
    symbols: tuple[str, ...] = DEFAULT_FUNDING_SYMBOLS,
    ts_utc: str | None = None,
) -> list[FundingSnapshot]:
    """Извлекает fundingRate (%) и openInterestValue из /v5/market/tickers?category=linear."""
    if payload.get("retCode") != 0:
        raise RuntimeError(f"Bybit linear API error: {payload.get('retMsg')!r}")

    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    wanted = {s.upper() for s in symbols}
    items = payload.get("result", {}).get("list", [])
    rows: list[FundingSnapshot] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("symbol") or "").upper()
        if sym not in wanted:
            continue
        rate_raw = _to_float(item.get("fundingRate"))
        rows.append(
            FundingSnapshot(
                ts_utc=timestamp,
                exchange="bybit.linear",
                symbol=sym,
                funding_rate_pct=round(rate_raw * 100.0, 4),
                mark_price=round(_to_float(item.get("markPrice")), 2),
                open_interest_usd=round(_to_float(item.get("openInterestValue")), 0),
            )
        )

    rows.sort(key=lambda r: r.symbol)
    return rows


def fetch_bybit_funding_rates(
    symbols: tuple[str, ...] = DEFAULT_FUNDING_SYMBOLS,
    timeout: int = 10,
) -> tuple[list[FundingSnapshot], str | None]:
    """Запрашивает публичные ставки финансирования (без API-ключей)."""
    try:
        response = requests.get(
            _BYBIT_LINEAR_TICKERS_URL,
            params={"category": "linear"},
            timeout=timeout,
        )
        response.raise_for_status()
        return parse_bybit_funding(response.json(), symbols=symbols), None
    except Exception as exc:
        return [], f"Funding: {type(exc).__name__}: {exc}"
