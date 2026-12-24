"""Юнит-тесты радара Tron/USDT и дедупликации событий в SQLite."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.radar.tron import parse_trc20_amount, parse_trc20_events, validate_tron_address
from src.storage import fetch_recent_wallet_events, save_wallet_events


class TronRadarTests(unittest.TestCase):
    def test_validate_tron_address(self) -> None:
        self.assertTrue(validate_tron_address("TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE"))
        self.assertFalse(validate_tron_address("0x1234"))
        self.assertFalse(validate_tron_address("Tshort"))

    def test_parse_trc20_amount_and_events_threshold(self) -> None:
        wallet = "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE"
        self.assertEqual(
            parse_trc20_amount({"value": "1500000000", "token_info": {"decimals": 6}}),
            1500.0,
        )
        payload = {
            "data": [
                {
                    "transaction_id": "tx_big_in",
                    "from": "TSender",
                    "to": wallet,
                    "value": "2500500000",
                    "token_info": {"decimals": 6},
                    "block_timestamp": 1700000000000,
                },
                {
                    "transaction_id": "tx_small_out",
                    "type": "Transfer",
                    "from": wallet,
                    "to": "TRecv",
                    "value": "5000000",
                    "token_info": {"decimals": 6},
                    "block_timestamp": 1700000001000,
                },
                {
                    "transaction_id": "tx_approval_spam",
                    "type": "Approval",
                    "from": wallet,
                    "to": "TRecv",
                    "value": str((1 << 256) - 1),
                    "token_info": {"decimals": 6},
                    "block_timestamp": 1700000002000,
                },
            ]
        }
        events = parse_trc20_events(wallet, payload, min_amount_usdt=1000.0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].tx_id, "tx_big_in")
        self.assertEqual(events[0].direction, "in")
        self.assertEqual(events[0].amount_usdt, 2500.5)

    def test_sqlite_deduplication(self) -> None:
        wallet = "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE"
        payload = {
            "data": [
                {
                    "transaction_id": "tx_unique_1",
                    "from": wallet,
                    "to": "TRecv",
                    "value": "3000000000",
                    "token_info": {"decimals": 6},
                    "block_timestamp": 1700000000000,
                }
            ]
        }
        events = parse_trc20_events(wallet, payload, min_amount_usdt=1000.0)
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "tron.db"
            first = save_wallet_events(events, db)
            second = save_wallet_events(events, db)
            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 0)
            recent = fetch_recent_wallet_events(limit=5, db_path=db)
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0].tx_id, "tx_unique_1")


if __name__ == "__main__":
    unittest.main()
