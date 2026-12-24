"""Сбор реальных публичных spot-котировок Bybit EU без API-ключей."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from src.storage import MarketSnapshot

BYBIT_EU_PUBLIC_BASE = "https://api.bybit.eu"
DEFAULT_SYMBOLS: tuple[str, ...] = ("BTCUSDC", "BTCEUR", "ETHUSDC", "SOLUSDC")


def _to_float(raw: Any, default: float = 0.0) -> float:
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def calc_spread_bps(bid: float, ask: float) -> float:
    """Считает спред в базисных пунктах (1 bps = 0.01%)."""
    if bid <= 0 or ask <= 0 or ask < bid:
        return 0.0
    mid = (bid + ask) / 2.0
    return round(((ask - bid) / mid) * 10_000.0, 2)


def parse_bybit_tickers(
    payload: dict[str, Any],
    symbols: tuple[str, ...] = DEFAULT_SYMBOLS,
    ts_utc: str | None = None,
) -> list[MarketSnapshot]:
    """Преобразует ответ /v5/market/tickers в список MarketSnapshot."""
    if payload.get("retCode") != 0:
        raise RuntimeError(f"Bybit public API error: {payload.get('retMsg')!r}")

    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    wanted = {s.upper() for s in symbols}
    items = payload.get("result", {}).get("list", [])
    snapshots: list[MarketSnapshot] = []

    for item in items:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("symbol") or "").upper()
        if sym not in wanted:
            continue
        last_price = _to_float(item.get("lastPrice"))
        bid_price = _to_float(item.get("bid1Price"))
        ask_price = _to_float(item.get("ask1Price"))
        if last_price <= 0:
            continue
        snapshots.append(
            MarketSnapshot(
                ts_utc=timestamp,
                exchange="bybit.eu",
                symbol=sym,
                last_price=last_price,
                bid_price=bid_price,
                ask_price=ask_price,
                spread_bps=calc_spread_bps(bid_price, ask_price),
                volume_24h=_to_float(item.get("turnover24h")),
                change_24h_pct=round(_to_float(item.get("price24hPcnt")) * 100.0, 2),
            )
        )

    snapshots.sort(key=lambda s: s.symbol)
    return snapshots


def fetch_bybit_eu_tickers(
    symbols: tuple[str, ...] = DEFAULT_SYMBOLS,
    timeout: int = 10,
) -> list[MarketSnapshot]:
    """Запрашивает живые spot-тикеры с публичного https://api.bybit.eu."""
    response = requests.get(
        f"{BYBIT_EU_PUBLIC_BASE}/v5/market/tickers",
        params={"category": "spot"},
        timeout=timeout,
    )
    response.raise_for_status()
    return parse_bybit_tickers(response.json(), symbols=symbols)
