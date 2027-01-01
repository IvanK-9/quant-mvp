"""Юнит-тесты CLI-аргументов watch (--wallets) и alert-failure."""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from src.health import get_collection_days
from src.main import build_parser, build_telegram_report, run_alert_failure
from src.storage import (
    MacroSnapshot,
    MarketSnapshot,
    WalletEvent,
    save_macro_snapshots,
    save_market_snapshots,
    save_wallet_events,
)


class CliTests(unittest.TestCase):
    def test_watch_wallets_flag(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["watch", "--interval", "30", "--cycles", "2", "--wallets", "--notify"])
        self.assertEqual(args.command, "watch")
        self.assertTrue(args.wallets)
        self.assertTrue(args.notify)
        self.assertEqual(args.interval, 30)
        self.assertEqual(args.cycles, 2)

    def test_alert_failure_dispatches_message(self) -> None:
        with patch("src.main.send_alert") as mock_send:
            code = run_alert_failure("quant-mvp-collect.service", details="network timeout")
        self.assertEqual(code, 0)
        mock_send.assert_called_once()
        sent_text = mock_send.call_args.args[0]
        self.assertIn("quant-mvp-collect.service", sent_text)
        self.assertIn("network timeout", sent_text)
        self.assertEqual(mock_send.call_args.kwargs.get("parse_mode"), "HTML")

    def test_build_telegram_report_formats_table_signal_and_tronscan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "tg.db"
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T09:00:00+00:00",
                        exchange="bybit.eu",
                        symbol="ETHUSDC",
                        last_price=1500.0,
                        bid_price=1499.9,
                        ask_price=1500.1,
                        spread_bps=1.33,
                        volume_24h=1000.0,
                        change_24h_pct=1.0,
                    )
                ],
                db,
            )
            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-24T09:15:00+00:00",
                        exchange="bybit.eu",
                        symbol="ETHUSDC",
                        last_price=1512.0,
                        bid_price=1511.9,
                        ask_price=1512.1,
                        spread_bps=1.32,
                        volume_24h=1200.0,
                        change_24h_pct=1.8,
                    )
                ],
                db,
            )
            save_macro_snapshots(
                [
                    MacroSnapshot(
                        ts_utc="2026-12-24T09:15:00+00:00",
                        ticker="^VIX",
                        label="VIX",
                        price=15.6,
                        prev_close=15.7,
                        change_pct=-0.64,
                        currency="USD",
                    )
                ],
                db,
            )
            save_wallet_events(
                [
                    WalletEvent(
                        ts_utc="2026-12-24T09:10:00+00:00",
                        wallet="TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",
                        tx_id="ad1bd29c85abcdef",
                        direction="in",
                        amount_usdt=1291.0,
                        sender="TSender",
                        recipient="TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",
                    )
                ],
                db,
            )

            html_msg = build_telegram_report(db)
            self.assertIn("<pre>", html_msg)
            self.assertIn("Пульс: Bybit", html_msg)
            self.assertIn("Сбои (24ч):", html_msg)
            self.assertIn("🟢 calm", html_msg)
            self.assertIn("⚡ <b>ETHUSDC</b> +0.80%", html_msg)
            self.assertIn("https://tronscan.org/#/transaction/ad1bd29c85abcdef", html_msg)
            self.assertIn("Equity: <b>1000.00 USDC</b>", html_msg)

            days, start_str = get_collection_days(
                db_path=db,
                now_utc=datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc),
            )
            self.assertEqual((days, start_str), (3, "24.12"))

    def test_digest_mode_flag(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["digest", "--mode", "auto", "--notify"])
        self.assertEqual(args.command, "digest")
        self.assertEqual(args.mode, "auto")
        self.assertIsNone(args.hours)
        self.assertTrue(args.notify)

    def test_collect_only_flags(self) -> None:
        parser = build_parser()
        prices_args = parser.parse_args(["collect", "--prices-only"])
        self.assertTrue(prices_args.prices_only)
        self.assertFalse(prices_args.macro_only)

        macro_args = parser.parse_args(["collect", "--macro-only"])
        self.assertFalse(macro_args.prices_only)
        self.assertTrue(macro_args.macro_only)


if __name__ == "__main__":
    unittest.main()
