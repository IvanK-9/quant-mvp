"""Юнит-тесты проверки свежести подсистем (src/health.py)."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.health import collect_system_health, format_health_line
from src.storage import (
    MacroSnapshot,
    MarketSnapshot,
    WalletEvent,
    save_macro_snapshots,
    save_market_snapshots,
    save_wallet_events,
)


class HealthTests(unittest.TestCase):
    def test_health_ok_stale_and_missing_states(self) -> None:
        now = datetime(2026, 12, 26, 12, 0, 0, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "quant_mvp.db"
            okx_db = base / "okx_demo.db"
            state = base / "analytics_latest.json"

            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-26T11:55:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=50000.0,
                        bid_price=49999.0,
                        ask_price=50001.0,
                        spread_bps=0.4,
                        volume_24h=1000.0,
                        change_24h_pct=0.5,
                    )
                ],
                db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-26T10:30:00+00:00",  # 90 мин -> stale
                        exchange="okx.eu.demo",
                        symbol="BTCUSDC",
                        last_price=50010.0,
                        bid_price=50005.0,
                        ask_price=50015.0,
                        spread_bps=2.0,
                        volume_24h=1000.0,
                        change_24h_pct=0.4,
                    )
                ],
                okx_db,
            )
            save_macro_snapshots(
                [
                    MacroSnapshot(
                        ts_utc="2026-12-26T11:50:00+00:00",
                        ticker="^VIX",
                        label="VIX",
                        price=14.8,
                        prev_close=14.8,
                        change_pct=0.0,
                        currency="USD",
                    )
                ],
                db,
            )
            save_wallet_events(
                [
                    WalletEvent(
                        ts_utc="2026-12-25T10:00:00+00:00",
                        wallet="TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE",
                        tx_id="tx_health_1",
                        direction="out",
                        amount_usdt=1500.0,
                        sender="TA",
                        recipient="TB",
                    )
                ],
                db,
            )

            items_missing_analytics = collect_system_health(
                db_path=db,
                okx_db_path=okx_db,
                analytics_state_path=state,
                now_utc=now,
            )
            by_name = {i.name: i for i in items_missing_analytics}
            self.assertEqual(by_name["Bybit"].status, "ok")
            self.assertEqual(by_name["OKX"].status, "stale")
            self.assertEqual(by_name["Global"].status, "missing")
            self.assertEqual(by_name["Macro"].status, "ok")
            self.assertEqual(by_name["Tron"].status, "ok")
            self.assertEqual(by_name["Analytics"].status, "missing")

            state.write_text(
                json.dumps({"generated_at_utc": "2026-12-26T10:00:00+00:00"}),
                encoding="utf-8",
            )
            line = format_health_line(
                collect_system_health(
                    db_path=db,
                    okx_db_path=okx_db,
                    analytics_state_path=state,
                    now_utc=now,
                )
            )
            self.assertIn("Bybit ✓ (5м)", line)
            self.assertIn("OKX ⚠ (1ч30м)", line)
            self.assertIn("Global ✗", line)
            self.assertIn("Macro ✓ (10м)", line)
            self.assertIn("Tron ✓ (1)", line)
            self.assertIn("Analytics ✓ (2ч)", line)


if __name__ == "__main__":
    unittest.main()
