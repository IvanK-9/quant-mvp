"""Read-only сбор глобальных/азиатских public USDT-котировок (эталон по ADR-005).

Источники (строго public API без ключей и аккаунтов):
- Binance Global (`api.binance.com`)
- OKX Global (`www.okx.com`)
- Bybit Global (`api.bybit.com`)
"""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from src.radar.market import _to_float, calc_spread_bps
from src.storage import MarketSnapshot, _connect

GLOBAL_DEFAULT_SYMBOLS: tuple[str, ...] = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT")
GLOBAL_DB_NAME = "global_ref.db"

_BINANCE_24HR_URL = "https://api.binance.com/api/v3/ticker/24hr"
_OKX_GLOBAL_TICKERS_URL = "https://www.okx.com/api/v5/market/tickers"
_BYBIT_GLOBAL_TICKERS_URL = "https://api.bybit.com/v5/market/tickers"


@dataclass(frozen=True)
class GlobalIndexPoint:
    """Агрегированный эталон цены и спреда по нескольким глобальным биржам."""

    symbol: str
    sources: int
    index_price: float
    avg_spread_bps: float
    avg_change_24h_pct: float
    ts_utc: str


def parse_binance_tickers(
    payload: Any,
    symbols: tuple[str, ...] = GLOBAL_DEFAULT_SYMBOLS,
    ts_utc: str | None = None,
) -> list[MarketSnapshot]:
    if not isinstance(payload, list):
        raise RuntimeError("Binance public API returned unexpected payload")
    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    wanted = {s.upper() for s in symbols}
    out: list[MarketSnapshot] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("symbol") or "").upper()
        if sym not in wanted:
            continue
        last_p = _to_float(item.get("lastPrice"))
        bid_p = _to_float(item.get("bidPrice"))
        ask_p = _to_float(item.get("askPrice"))
        if last_p <= 0:
            continue
        out.append(
            MarketSnapshot(
                ts_utc=timestamp,
                exchange="binance.global",
                symbol=sym,
                last_price=last_p,
                bid_price=bid_p,
                ask_price=ask_p,
                spread_bps=calc_spread_bps(bid_p, ask_p),
                volume_24h=_to_float(item.get("quoteVolume")),
                change_24h_pct=round(_to_float(item.get("priceChangePercent")), 2),
            )
        )
    out.sort(key=lambda s: s.symbol)
    return out


def parse_okx_global_tickers(
    payload: dict[str, Any],
    symbols: tuple[str, ...] = GLOBAL_DEFAULT_SYMBOLS,
    ts_utc: str | None = None,
) -> list[MarketSnapshot]:
    if str(payload.get("code")) != "0":
        raise RuntimeError(f"OKX Global public API error: {payload.get('msg')!r}")
    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    wanted = {s.upper() for s in symbols}
    out: list[MarketSnapshot] = []
    for item in payload.get("data") or []:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("instId") or "").replace("-", "").upper()
        if sym not in wanted:
            continue
        last_p = _to_float(item.get("last"))
        bid_p = _to_float(item.get("bidPx"))
        ask_p = _to_float(item.get("askPx"))
        open_24h = _to_float(item.get("open24h"))
        if last_p <= 0:
            continue
        chg = ((last_p - open_24h) / open_24h * 100.0) if open_24h > 0 else 0.0
        out.append(
            MarketSnapshot(
                ts_utc=timestamp,
                exchange="okx.global",
                symbol=sym,
                last_price=last_p,
                bid_price=bid_p,
                ask_price=ask_p,
                spread_bps=calc_spread_bps(bid_p, ask_p),
                volume_24h=_to_float(item.get("volCcy24h")),
                change_24h_pct=round(chg, 2),
            )
        )
    out.sort(key=lambda s: s.symbol)
    return out


def parse_bybit_global_tickers(
    payload: dict[str, Any],
    symbols: tuple[str, ...] = GLOBAL_DEFAULT_SYMBOLS,
    ts_utc: str | None = None,
) -> list[MarketSnapshot]:
    if payload.get("retCode") != 0:
        raise RuntimeError(f"Bybit Global public API error: {payload.get('retMsg')!r}")
    timestamp = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    wanted = {s.upper() for s in symbols}
    out: list[MarketSnapshot] = []
    for item in payload.get("result", {}).get("list") or []:
        if not isinstance(item, dict):
            continue
        sym = str(item.get("symbol") or "").upper()
        if sym not in wanted:
            continue
        last_p = _to_float(item.get("lastPrice"))
        bid_p = _to_float(item.get("bid1Price"))
        ask_p = _to_float(item.get("ask1Price"))
        if last_p <= 0:
            continue
        out.append(
            MarketSnapshot(
                ts_utc=timestamp,
                exchange="bybit.global",
                symbol=sym,
                last_price=last_p,
                bid_price=bid_p,
                ask_price=ask_p,
                spread_bps=calc_spread_bps(bid_p, ask_p),
                volume_24h=_to_float(item.get("turnover24h")),
                change_24h_pct=round(_to_float(item.get("price24hPcnt")) * 100.0, 2),
            )
        )
    out.sort(key=lambda s: s.symbol)
    return out


def fetch_global_usdt_snapshots(
    symbols: tuple[str, ...] = GLOBAL_DEFAULT_SYMBOLS,
    timeout: int = 8,
) -> tuple[list[MarketSnapshot], list[str]]:
    """Запрашивает 3 глобальных public API; возвращает (снимки, ошибки)."""
    ts_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows: list[MarketSnapshot] = []
    errors: list[str] = []

    def _fetch_binance() -> list[MarketSnapshot]:
        params = {"symbols": json.dumps(list(symbols), separators=(",", ":"))}
        resp = requests.get(_BINANCE_24HR_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        return parse_binance_tickers(resp.json(), symbols=symbols, ts_utc=ts_utc)

    def _fetch_okx() -> list[MarketSnapshot]:
        resp = requests.get(_OKX_GLOBAL_TICKERS_URL, params={"instType": "SPOT"}, timeout=timeout)
        resp.raise_for_status()
        return parse_okx_global_tickers(resp.json(), symbols=symbols, ts_utc=ts_utc)

    def _fetch_bybit() -> list[MarketSnapshot]:
        resp = requests.get(_BYBIT_GLOBAL_TICKERS_URL, params={"category": "spot"}, timeout=timeout)
        resp.raise_for_status()
        return parse_bybit_global_tickers(resp.json(), symbols=symbols, ts_utc=ts_utc)

    for label, fn in (
        ("binance.global", _fetch_binance),
        ("okx.global", _fetch_okx),
        ("bybit.global", _fetch_bybit),
    ):
        try:
            rows.extend(fn())
        except Exception as exc:
            errors.append(f"{label}: {type(exc).__name__}: {exc}")

    return rows, errors


def compute_global_index(snapshots: list[MarketSnapshot]) -> list[GlobalIndexPoint]:
    """Считает медианную цену и средний спред по каждой USDT-паре среди бирж."""
    by_sym: dict[str, list[MarketSnapshot]] = {}
    for s in snapshots:
        by_sym.setdefault(s.symbol, []).append(s)

    points: list[GlobalIndexPoint] = []
    for sym in sorted(by_sym):
        group = by_sym[sym]
        points.append(
            GlobalIndexPoint(
                symbol=sym,
                sources=len(group),
                index_price=float(statistics.median(g.last_price for g in group)),
                avg_spread_bps=round(sum(g.spread_bps for g in group) / len(group), 2),
                avg_change_24h_pct=round(sum(g.change_24h_pct for g in group) / len(group), 2),
                ts_utc=max(g.ts_utc for g in group),
            )
        )
    return points


def fetch_latest_global_index(db_path: Path) -> list[GlobalIndexPoint]:
    """Читает последний срез по каждой (exchange, symbol) из global_ref.db и строит индекс."""
    if not db_path.exists():
        return []
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT m.ts_utc, m.exchange, m.symbol, m.last_price, m.bid_price, m.ask_price,
                   m.spread_bps, m.volume_24h, m.change_24h_pct
            FROM market_snapshots m
            INNER JOIN (
                SELECT exchange, symbol, MAX(id) AS max_id
                FROM market_snapshots
                GROUP BY exchange, symbol
            ) latest ON m.id = latest.max_id
            ORDER BY m.symbol, m.exchange
            """
        ).fetchall()
    snaps = [
        MarketSnapshot(
            ts_utc=str(r["ts_utc"]),
            exchange=str(r["exchange"]),
            symbol=str(r["symbol"]),
            last_price=float(r["last_price"]),
            bid_price=float(r["bid_price"]),
            ask_price=float(r["ask_price"]),
            spread_bps=float(r["spread_bps"]),
            volume_24h=float(r["volume_24h"]),
            change_24h_pct=float(r["change_24h_pct"]),
        )
        for r in rows
    ]
    return compute_global_index(snaps)
