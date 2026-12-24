"""Юнит-тесты CLI-аргументов watch (--wallets) и alert-failure."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from src.main import build_parser, run_alert_failure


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


if __name__ == "__main__":
    unittest.main()
