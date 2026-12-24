"""Оценка просадки (Kill Switch) и безубыточности сделок с учётом комиссий."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_BYBIT_EU_FEE_RATE = 0.0025


@dataclass(frozen=True)
class KillSwitchLimits:
    """Пороги остановки торговли из docs/RISK_RULES.md."""

    max_daily_drawdown_pct: float = 3.0
    max_total_drawdown_pct: float = 10.0


@dataclass(frozen=True)
class KillSwitchStatus:
    """Результат проверки лимитов просадки."""

    triggered: bool
    daily_drawdown_pct: float
    total_drawdown_pct: float
    reasons: tuple[str, ...]


def _drawdown_pct(current: float, reference: float) -> float:
    if reference <= 0:
        return 0.0
    if current >= reference:
        return 0.0
    return round(((reference - current) / reference) * 100.0, 2)


def evaluate_kill_switch(
    equity_usdc: float,
    daily_start_usdc: float,
    peak_equity_usdc: float,
    limits: KillSwitchLimits = KillSwitchLimits(),
) -> KillSwitchStatus:
    """Проверяет дневную и общую просадку относительно порогов Kill Switch."""
    daily_dd = _drawdown_pct(equity_usdc, daily_start_usdc)
    total_dd = _drawdown_pct(equity_usdc, peak_equity_usdc)
    reasons: list[str] = []

    if daily_dd > limits.max_daily_drawdown_pct:
        reasons.append(
            f"дневная просадка {daily_dd:.2f}% > {limits.max_daily_drawdown_pct:.2f}%"
        )
    if total_dd > limits.max_total_drawdown_pct:
        reasons.append(
            f"общая просадка {total_dd:.2f}% > {limits.max_total_drawdown_pct:.2f}%"
        )

    return KillSwitchStatus(
        triggered=bool(reasons),
        daily_drawdown_pct=daily_dd,
        total_drawdown_pct=total_dd,
        reasons=tuple(reasons),
    )


def estimate_round_trip_breakeven_pct(
    spread_bps: float,
    fee_rate_per_side: float = DEFAULT_BYBIT_EU_FEE_RATE,
) -> float:
    """Минимальный рост цены (%) для выхода в ноль с учётом спреда и двух комиссий."""
    fee_pct_round_trip = fee_rate_per_side * 2.0 * 100.0
    spread_pct = max(0.0, spread_bps) / 100.0
    return round(fee_pct_round_trip + spread_pct, 3)


def classify_vix_regime(vix_price: float | None) -> str:
    """Упрощённая оценка рыночного режима по индексу VIX."""
    if vix_price is None:
        return "unknown"
    if vix_price < 18.0:
        return "calm (<18)"
    if vix_price < 25.0:
        return "elevated (18-25)"
    return "stress (>=25)"
