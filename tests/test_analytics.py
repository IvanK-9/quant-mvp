"""Юнит-тесты аналитического дайджеста и расчёта статистики по окну."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.analytics import build_digest_html, collect_window_stats
from src.storage import (
    MacroSnapshot,
    MarketSnapshot,
    WalletEvent,
    save_macro_snapshots,
    save_market_snapshots,
    save_wallet_events,
)


class AnalyticsTests(unittest.TestCase):
    def test_empty_db_digest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "empty.db"
            html_out = build_digest_html(hours=12, db_path=db)
            self.assertIn("quant-mvp", html_out)
            self.assertIn("снимков в SQLite пока нет", html_out)

    def test_window_stats_and_digest_content(self) -> None:
        now = datetime(2026, 12, 24, 19, 0, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "stats.db"
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T10:00:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=48000.0,
                        bid_price=47999.0,
                        ask_price=48001.0,
                        spread_bps=0.42,
                        volume_24h=1000.0,
                        change_24h_pct=1.0,
                    ),
                    MarketSnapshot(
                        ts_utc="2026-12-24T10:00:00+00:00",
                        exchange="bybit.eu",
                        symbol="ETHUSDC",
                        last_price=1500.0,
                        bid_price=1499.0,
                        ask_price=1501.0,
                        spread_bps=1.33,
                        volume_24h=500.0,
                        change_24h_pct=0.5,
                    ),
                ],
                db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T18:45:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=48480.0,
                        bid_price=48479.0,
                        ask_price=48481.0,
                        spread_bps=0.41,
                        volume_24h=1200.0,
                        change_24h_pct=2.0,
                    ),
                    MarketSnapshot(
                        ts_utc="2026-12-24T18:45:00+00:00",
                        exchange="bybit.eu",
                        symbol="ETHUSDC",
                        last_price=1503.0,
                        bid_price=1502.5,
                        ask_price=1503.5,
                        spread_bps=0.67,
                        volume_24h=600.0,
                        change_24h_pct=0.7,
                    ),
                ],
                db,
            )
            save_macro_snapshots(
                [
                    MacroSnapshot(
                        ts_utc="2026-12-24T18:45:00+00:00",
                        ticker="^VIX",
                        label="VIX",
                        price=15.5,
                        prev_close=15.6,
                        change_pct=-0.64,
                        currency="USD",
                    )
                ],
                db,
            )
            save_wallet_events(
                [
                    WalletEvent(
                        ts_utc="2026-12-24T15:00:00+00:00",
                        wallet="TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",
                        tx_id="tx_digest_1",
                        direction="in",
                        amount_usdt=2500.0,
                        sender="TSender",
                        recipient="TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",
                    )
                ],
                db,
            )

            pairs, macros, wsum, _, _ = collect_window_stats(hours=12, db_path=db, now_utc=now)
            self.assertEqual(len(pairs), 2)
            btc = next(p for p in pairs if p.symbol == "BTCUSDC")
            self.assertEqual(btc.change_pct, 1.0)
            self.assertEqual(btc.range_pct, 1.0)
            self.assertEqual(len(macros), 1)
            self.assertEqual(wsum["in_usdt"], 2500.0)

            digest = build_digest_html(hours=12, db_path=db, now_utc=now)
            self.assertIn("Вечерний разбор (12ч)", digest)
            self.assertIn("Лидер размаха: <b>BTCUSDC</b>", digest)
            self.assertIn("IN <b>2,500</b>", digest)
            self.assertIn("🎓 <b>Ликбез", digest)
            self.assertNotIn("(<18)", digest)
            self.assertIn("(&lt;18)", digest)
            self.assertNotIn("OKX EU Demo · 2-я линия", digest)

            okx_db = Path(tmp) / "okx_demo.db"
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T18:45:00+00:00",
                        exchange="okx.eu.demo",
                        symbol="BTCUSDC",
                        last_price=49343.0,
                        bid_price=49340.0,
                        ask_price=49346.0,
                        spread_bps=1.22,
                        volume_24h=1_000_000.0,
                        change_24h_pct=0.2,
                    ),
                ],
                okx_db,
            )
            digest_with_okx = build_digest_html(hours=12, db_path=db, now_utc=now, okx_db_path=okx_db)
            self.assertIn("OKX EU Demo · 2-я линия (1 пар)", digest_with_okx)
            self.assertIn("BTCUSDC", digest_with_okx)
            self.assertIn("Мин. спред: <b>BTCUSDC</b>", digest_with_okx)
            self.assertIn("Bybit (Live) vs OKX (Demo)", digest_with_okx)
            self.assertIn("Open in Google Colab", digest_with_okx)

            state_path = Path(tmp) / "analytics_latest.json"
            from src.analytics import (
                build_analytics_pulse_html,
                build_sparkline,
                resolve_digest_mode,
            )
            import json

            self.assertEqual(build_sparkline([10.0, 10.0, 10.0]), "▄▄▄")
            self.assertEqual(len(build_sparkline([float(i) for i in range(20)], width=8)), 8)
            self.assertEqual(resolve_digest_mode("auto", datetime(2026, 12, 26, 7, 0, tzinfo=timezone.utc)), ("full", 12))
            self.assertEqual(resolve_digest_mode("auto", datetime(2026, 12, 26, 11, 0, tzinfo=timezone.utc)), ("short", 4))

            pulse = build_analytics_pulse_html(
                hours=4,
                db_path=db,
                now_utc=now,
                okx_db_path=okx_db,
                state_path=state_path,
            )
            self.assertIn("Пульс аналитики (4ч)", pulse)
            self.assertIn("Bybit (Live) vs OKX (Demo)", pulse)
            self.assertIn("Open in Google Colab", pulse)
            self.assertTrue(state_path.exists())
            saved_state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(saved_state["mode"], "short")
            self.assertEqual(saved_state["hours"], 4)
            self.assertTrue(saved_state["cross_exchange"])


if __name__ == "__main__":
    unittest.main()
