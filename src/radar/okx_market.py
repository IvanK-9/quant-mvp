"""Сбор spot-котировок OKX EU Demo (ccxt.myokx, eea.okx.com) второй линией."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import ccxt

from src.radar.market import _to_float, calc_spread_bps
from src.storage import MarketSnapshot

OKX_EU_DEFAULT_HOSTNAME = "eea.okx.com"
OKX_EU_EXCHANGE_LABEL = "okx.eu.demo"
OKX_EU_DEFAULT_SYMBOLS: tuple[str, ...] = (
    "BTC/USDC",
    "ETH/USDC",
    "SOL/USDC",
    "BTC/EUR",
    "DOGE/USDC",
    "LINK/USDC",
    "ETH/EUR",
    "SOL/EUR",
)


def _normalize_symbol(symbol: str) -> str:
    return symbol.replace("/", "").replace("-", "").strip().upper()


def parse_okx_tickers(
    tickers: dict[str, dict[str, Any]],
    symbols: tuple[str, ...] = OKX_EU_DEFAULT_SYMBOLS,
    ts_utc: str | None = None,
    exchange: str = OKX_EU_EXCHANGE_LABEL,
) -> list[MarketSnapshot]:
    """Преобразует словарь тикеров ccxt.fetch_tickers в список MarketSnapshot."""
    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    snapshots: list[MarketSnapshot] = []

    for sym in symbols:
        item = tickers.get(sym)
        if not isinstance(item, dict):
            continue
        last_price = _to_float(item.get("last"))
        bid_price = _to_float(item.get("bid"))
        ask_price = _to_float(item.get("ask"))
        if last_price <= 0:
            continue
        snapshots.append(
            MarketSnapshot(
                ts_utc=timestamp,
                exchange=exchange,
                symbol=_normalize_symbol(sym),
                last_price=last_price,
                bid_price=bid_price,
                ask_price=ask_price,
                spread_bps=calc_spread_bps(bid_price, ask_price),
                volume_24h=_to_float(item.get("quoteVolume")),
                change_24h_pct=round(_to_float(item.get("percentage")), 2),
            )
        )

    snapshots.sort(key=lambda s: s.symbol)
    return snapshots


def fetch_okx_eu_tickers(
    symbols: tuple[str, ...] = OKX_EU_DEFAULT_SYMBOLS,
    hostname: str = OKX_EU_DEFAULT_HOSTNAME,
    sandbox: bool = True,
) -> list[MarketSnapshot]:
    """Запрашивает spot-тикеры с OKX EU (myokx) в sandbox/demo режиме."""
    exchange = ccxt.myokx(
        {
            "hostname": hostname,
            "enableRateLimit": True,
        }
    )
    if sandbox:
        exchange.set_sandbox_mode(True)
    tickers = exchange.fetch_tickers(list(symbols))
    label = OKX_EU_EXCHANGE_LABEL if sandbox else "okx.eu"
    return parse_okx_tickers(tickers, symbols=symbols, exchange=label)
