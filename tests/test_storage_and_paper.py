"""Юнит-тесты SQLite-хранилища, Kill Switch и текстового отчёта."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.main import build_report
from src.storage import (
    MacroSnapshot,
    MarketSnapshot,
    count_rows,
    fetch_latest_macro,
    fetch_latest_market_pairs,
    save_macro_snapshots,
    save_market_snapshots,
)
from src.trader.paper import (
    classify_vix_regime,
    estimate_round_trip_breakeven_pct,
    evaluate_kill_switch,
)


class StorageAndPaperTests(unittest.TestCase):
    def test_kill_switch_thresholds(self) -> None:
        ok = evaluate_kill_switch(980.0, 1000.0, 1000.0)
        self.assertFalse(ok.triggered)
        self.assertEqual(ok.daily_drawdown_pct, 2.0)

        daily = evaluate_kill_switch(965.0, 1000.0, 1000.0)
        self.assertTrue(daily.triggered)
        self.assertEqual(len(daily.reasons), 1)
        self.assertIn("дневная просадка", daily.reasons[0])

        both = evaluate_kill_switch(890.0, 950.0, 1000.0)
        self.assertTrue(both.triggered)
        self.assertEqual(len(both.reasons), 2)

    def test_breakeven_and_vix_regime(self) -> None:
        self.assertEqual(estimate_round_trip_breakeven_pct(1.5, 0.0025), 0.515)
        self.assertEqual(classify_vix_regime(14.2), "calm (<18)")
        self.assertEqual(classify_vix_regime(20.0), "elevated (18-25)")
        self.assertEqual(classify_vix_regime(29.5), "stress (>=25)")
        self.assertEqual(classify_vix_regime(None), "unknown")

    def test_sqlite_roundtrip_and_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T07:00:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=90000.0,
                        bid_price=89995.0,
                        ask_price=90005.0,
                        spread_bps=1.11,
                        volume_24h=100000.0,
                        change_24h_pct=1.2,
                    )
                ],
                db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T07:01:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=90090.0,
                        bid_price=90085.0,
                        ask_price=90095.0,
                        spread_bps=1.11,
                        volume_24h=101000.0,
                        change_24h_pct=1.3,
                    )
                ],
                db,
            )
            save_macro_snapshots(
                [
                    MacroSnapshot(
                        ts_utc="2026-12-24T07:01:00+00:00",
                        ticker="^VIX",
                        label="VIX",
                        price=16.5,
                        prev_close=17.0,
                        change_pct=-2.94,
                        currency="USD",
                    )
                ],
                db,
            )

            pairs = fetch_latest_market_pairs(db)
            latest, prev = pairs["BTCUSDC"]
            self.assertEqual(latest.last_price, 90090.0)
            self.assertIsNotNone(prev)
            self.assertEqual(prev.last_price, 90000.0)
            self.assertEqual(len(fetch_latest_macro(db)), 1)

            report = build_report(db)
            self.assertIn("BTCUSDC", report)
            self.assertIn("d=+0.100%", report)
            self.assertIn("breakeven=0.511%", report)
            self.assertIn("calm (<18)", report)
            self.assertIn("status=OK", report)

            counts = count_rows(db)
            self.assertEqual(counts["market_snapshots"], 2)
            self.assertEqual(counts["macro_snapshots"], 1)
            self.assertEqual(counts["equity_snapshots"], 1)


if __name__ == "__main__":
    unittest.main()
