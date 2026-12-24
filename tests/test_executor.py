"""Юнит-тесты paper-исполнителя, учёта комиссий и блокировки по Kill Switch."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.storage import (
    EquitySnapshot,
    MarketSnapshot,
    save_equity_snapshot,
    save_market_snapshots,
)
from src.trader.executor import compute_portfolio, submit_paper_order


class PaperExecutorTests(unittest.TestCase):
    def _seed_market(self, db: Path, bid: float = 50000.0, ask: float = 50010.0) -> None:
        save_market_snapshots(
            [
                MarketSnapshot(
                    ts_utc="2026-12-24T07:00:00+00:00",
                    exchange="bybit.eu",
                    symbol="BTCUSDC",
                    last_price=(bid + ask) / 2.0,
                    bid_price=bid,
                    ask_price=ask,
                    spread_bps=2.0,
                    volume_24h=1_000_000.0,
                    change_24h_pct=0.5,
                )
            ],
            db,
        )

    def test_buy_and_sell_roundtrip_accounts_spread_and_fees(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "paper.db"
            self._seed_market(db, bid=50000.0, ask=50010.0)

            buy = submit_paper_order("BTCUSDC", "buy", 0.01, db_path=db, fee_rate=0.0025)
            self.assertEqual(buy.status, "FILLED")
            self.assertEqual(buy.effective_price, 50010.0)
            self.assertAlmostEqual(buy.fee_usdc, 500.10 * 0.0025, places=6)

            sell = submit_paper_order("BTCUSDC", "sell", 0.01, db_path=db, fee_rate=0.0025)
            self.assertEqual(sell.status, "FILLED")
            self.assertEqual(sell.effective_price, 50000.0)

            portfolio = compute_portfolio(db_path=db)
            self.assertEqual(portfolio.positions, {})
            self.assertEqual(portfolio.filled_count, 2)
            # Потеря на спреде ($0.10) + две комиссии (~$1.25025 + $1.25) = ~$2.60025
            self.assertLess(portfolio.cash_usdc, 997.5)
            self.assertGreater(portfolio.total_fees_usdc, 2.5)

    def test_insufficient_funds_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "paper.db"
            self._seed_market(db)

            buy = submit_paper_order("BTCUSDC", "buy", 1.0, db_path=db)
            self.assertEqual(buy.status, "REJECTED_INSUFFICIENT_FUNDS")

            sell = submit_paper_order("BTCUSDC", "sell", 0.1, db_path=db)
            self.assertEqual(sell.status, "REJECTED_INSUFFICIENT_FUNDS")

    def test_kill_switch_blocks_new_orders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "paper.db"
            self._seed_market(db)
            # Фиксируем просадку > 3% (начало дня 1050, текущая equity 1000 -> -4.76%).
            save_equity_snapshot(
                EquitySnapshot(
                    ts_utc="2026-12-24T07:01:00+00:00",
                    equity_usdc=1000.0,
                    daily_start_usdc=1050.0,
                    peak_equity_usdc=1050.0,
                    note="simulated daily loss",
                ),
                db,
            )

            order = submit_paper_order("BTCUSDC", "buy", 0.001, db_path=db)
            self.assertEqual(order.status, "BLOCKED_KILL_SWITCH")
            self.assertIn("дневная просадка", order.reason)

            portfolio = compute_portfolio(db_path=db)
            self.assertTrue(portfolio.kill_switch.triggered)
            self.assertEqual(portfolio.blocked_count, 1)
            self.assertEqual(portfolio.filled_count, 0)


if __name__ == "__main__":
    unittest.main()
