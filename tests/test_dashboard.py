"""Юнит-тесты генератора HTML-дашборда (src/dashboard.py)."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.dashboard import write_dashboard_html
from src.storage import (
    MacroSnapshot,
    MarketSnapshot,
    WalletEvent,
    save_macro_snapshots,
    save_market_snapshots,
    save_wallet_events,
)


class DashboardTests(unittest.TestCase):
    def test_write_dashboard_html_with_all_lines(self) -> None:
        now = datetime(2026, 12, 26, 15, 0, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "quant_mvp.db"
            okx_db = base / "okx_demo.db"
            global_db = base / "global_ref.db"
            out = base / "dashboard.html"

            save_market_snapshots(
                [
                    MarketSnapshot("2026-12-26T14:30:00+00:00", "bybit.eu", "BTCUSDC", 49500.0, 49499.0, 49501.0, 0.4, 1e6, 1.0),
                    MarketSnapshot("2026-12-26T14:45:00+00:00", "bybit.eu", "BTCUSDC", 49700.0, 49699.0, 49701.0, 0.4, 1e6, 1.4),
                ],
                db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot("2026-12-26T14:45:00+00:00", "okx.eu.demo", "BTCUSDC", 49690.0, 49688.0, 49692.0, 0.8, 1e6, 1.2),
                    MarketSnapshot("2026-12-26T14:45:00+00:00", "okx.eu.demo", "SOLEUR", 56.4, 56.2, 56.6, 70.9, 100.0, 0.0),
                ],
                okx_db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot("2026-12-26T14:45:00+00:00", "binance.global", "BTCUSDT", 49695.0, 49694.9, 49695.1, 0.04, 1e7, 1.3),
                ],
                global_db,
            )
            save_macro_snapshots(
                [
                    MacroSnapshot("2026-12-26T14:45:00+00:00", "^VIX", "VIX", 14.82, 14.82, 0.0, "USD"),
                ],
                db,
            )
            save_wallet_events(
                [
                    WalletEvent("2026-12-26T14:00:00+00:00", "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE", "tx_dash_1", "out", 7772.1, "TA", "TB"),
                ],
                db,
            )

            path = write_dashboard_html(
                out_path=out,
                hours=12,
                db_path=db,
                okx_db_path=okx_db,
                global_db_path=global_db,
                now_utc=now,
            )
            html_out = path.read_text(encoding="utf-8")
            self.assertIn("quant-mvp", html_out)
            self.assertIn("Bybit EU · Line 1", html_out)
            self.assertIn("OKX EU Demo · Line 2", html_out)
            self.assertIn("Global USDT Index · Ref", html_out)
            self.assertIn("7,772.10 USDT", html_out)
            self.assertIn("polyline points=", html_out)
            self.assertIn("badge-neg", html_out)  # SOLEUR > 25 bps
            self.assertNotIn("cdn.tailwindcss.com", html_out)
            self.assertNotIn("<script", html_out)
            self.assertIn('<details class="lesson" open>', html_out)


if __name__ == "__main__":
    unittest.main()
