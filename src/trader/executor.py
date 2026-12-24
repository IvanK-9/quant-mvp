"""Paper-исполнитель ордеров с учётом реального спреда, комиссий и Kill Switch."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.storage import (
    DEFAULT_DB_PATH,
    EquitySnapshot,
    PaperOrder,
    fetch_latest_equity,
    fetch_latest_market_pairs,
    fetch_paper_orders,
    save_equity_snapshot,
    save_paper_order,
)
from src.trader.paper import (
    DEFAULT_BYBIT_EU_FEE_RATE,
    KillSwitchLimits,
    KillSwitchStatus,
    evaluate_kill_switch,
)

DEFAULT_PAPER_START_USDC = 1000.0


@dataclass(frozen=True)
class PaperPortfolio:
    """Текущее состояние paper-портфеля, посчитанное из SQLite-журнала."""

    cash_usdc: float
    positions: dict[str, float]
    total_fees_usdc: float
    equity_usdc: float
    daily_start_usdc: float
    peak_equity_usdc: float
    kill_switch: KillSwitchStatus
    filled_count: int
    blocked_count: int


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def compute_portfolio(
    db_path: Path = DEFAULT_DB_PATH,
    start_usdc: float = DEFAULT_PAPER_START_USDC,
    limits: KillSwitchLimits = KillSwitchLimits(),
) -> PaperPortfolio:
    """Восстанавливает кэш, позиции, комиссии и текущую оценку капитала по истории ордеров."""
    orders = fetch_paper_orders(limit=None, db_path=db_path)
    cash = start_usdc
    positions: dict[str, float] = {}
    total_fees = 0.0
    filled_count = 0
    blocked_count = 0

    for order in orders:
        if order.status == "BLOCKED_KILL_SWITCH":
            blocked_count += 1
            continue
        if order.status != "FILLED":
            continue
        filled_count += 1
        total_fees += order.fee_usdc
        notional = order.qty * order.effective_price
        if order.side == "buy":
            cash -= notional + order.fee_usdc
            positions[order.symbol] = positions.get(order.symbol, 0.0) + order.qty
        elif order.side == "sell":
            cash += notional - order.fee_usdc
            positions[order.symbol] = positions.get(order.symbol, 0.0) - order.qty

    # Очищаем пыль от float-арифметики.
    clean_positions = {sym: round(qty, 8) for sym, qty in positions.items() if abs(qty) > 1e-10}

    pairs = fetch_latest_market_pairs(db_path)
    positions_value = 0.0
    for sym, qty in clean_positions.items():
        snap_pair = pairs.get(sym)
        if snap_pair is not None:
            latest = snap_pair[0]
            mark_price = latest.bid_price if latest.bid_price > 0 else latest.last_price
            positions_value += qty * mark_price

    equity = round(cash + positions_value, 4)
    prev_eq = fetch_latest_equity(db_path)
    daily_start = prev_eq.daily_start_usdc if prev_eq is not None else start_usdc
    peak = max(prev_eq.peak_equity_usdc if prev_eq is not None else start_usdc, equity)

    ks = evaluate_kill_switch(
        equity_usdc=equity,
        daily_start_usdc=daily_start,
        peak_equity_usdc=peak,
        limits=limits,
    )

    return PaperPortfolio(
        cash_usdc=round(cash, 4),
        positions=clean_positions,
        total_fees_usdc=round(total_fees, 4),
        equity_usdc=equity,
        daily_start_usdc=round(daily_start, 4),
        peak_equity_usdc=round(peak, 4),
        kill_switch=ks,
        filled_count=filled_count,
        blocked_count=blocked_count,
    )


def submit_paper_order(
    symbol: str,
    side: str,
    qty: float,
    db_path: Path = DEFAULT_DB_PATH,
    fee_rate: float = DEFAULT_BYBIT_EU_FEE_RATE,
    limits: KillSwitchLimits = KillSwitchLimits(),
    start_usdc: float = DEFAULT_PAPER_START_USDC,
    note: str = "",
) -> PaperOrder:
    """Проводит симулированный spot-ордер по реальному bid/ask с проверкой Kill Switch."""
    sym = symbol.strip().upper()
    norm_side = side.strip().lower()
    if norm_side not in ("buy", "sell"):
        raise ValueError(f"side должен быть 'buy' или 'sell', получено: {side!r}")
    if qty <= 0:
        raise ValueError(f"qty должен быть > 0, получено: {qty!r}")

    pairs = fetch_latest_market_pairs(db_path)
    if sym not in pairs:
        raise ValueError(f"Нет рыночного снимка для {sym}. Сначала запусти collect.")
    market = pairs[sym][0]

    signal_price = market.last_price
    if norm_side == "buy":
        effective_price = market.ask_price if market.ask_price > 0 else market.last_price
    else:
        effective_price = market.bid_price if market.bid_price > 0 else market.last_price

    portfolio = compute_portfolio(db_path=db_path, start_usdc=start_usdc, limits=limits)
    ts_utc = _now_utc()

    if portfolio.kill_switch.triggered:
        blocked = PaperOrder(
            ts_utc=ts_utc,
            symbol=sym,
            side=norm_side,
            qty=qty,
            signal_price=signal_price,
            effective_price=effective_price,
            fee_rate=fee_rate,
            fee_usdc=0.0,
            status="BLOCKED_KILL_SWITCH",
            reason="; ".join(portfolio.kill_switch.reasons),
        )
        save_paper_order(blocked, db_path)
        return blocked

    notional = qty * effective_price
    fee_usdc = round(notional * fee_rate, 6)

    if norm_side == "buy" and (notional + fee_usdc) > portfolio.cash_usdc + 1e-9:
        rejected = PaperOrder(
            ts_utc=ts_utc,
            symbol=sym,
            side=norm_side,
            qty=qty,
            signal_price=signal_price,
            effective_price=effective_price,
            fee_rate=fee_rate,
            fee_usdc=0.0,
            status="REJECTED_INSUFFICIENT_FUNDS",
            reason=f"нужно {notional + fee_usdc:.2f} USDC, доступно {portfolio.cash_usdc:.2f} USDC",
        )
        save_paper_order(rejected, db_path)
        return rejected

    held_qty = portfolio.positions.get(sym, 0.0)
    if norm_side == "sell" and qty > held_qty + 1e-10:
        rejected = PaperOrder(
            ts_utc=ts_utc,
            symbol=sym,
            side=norm_side,
            qty=qty,
            signal_price=signal_price,
            effective_price=effective_price,
            fee_rate=fee_rate,
            fee_usdc=0.0,
            status="REJECTED_INSUFFICIENT_FUNDS",
            reason=f"нужно {qty:.8f} {sym}, доступно {held_qty:.8f}",
        )
        save_paper_order(rejected, db_path)
        return rejected

    filled = PaperOrder(
        ts_utc=ts_utc,
        symbol=sym,
        side=norm_side,
        qty=round(qty, 8),
        signal_price=signal_price,
        effective_price=effective_price,
        fee_rate=fee_rate,
        fee_usdc=fee_usdc,
        status="FILLED",
        reason=note,
    )
    save_paper_order(filled, db_path)

    updated = compute_portfolio(db_path=db_path, start_usdc=start_usdc, limits=limits)
    save_equity_snapshot(
        EquitySnapshot(
            ts_utc=ts_utc,
            equity_usdc=updated.equity_usdc,
            daily_start_usdc=updated.daily_start_usdc,
            peak_equity_usdc=updated.peak_equity_usdc,
            note=f"{norm_side} {qty} {sym} @ {effective_price}",
        ),
        db_path,
    )
    return filled
