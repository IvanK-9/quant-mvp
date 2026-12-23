"""Юнит-тесты конфигурации и защитных ограничений клиента."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from src.config import Settings, _parse_bool
from src.trader.client import SafetyGuardError, create_exchange_client


class ConfigTests(unittest.TestCase):
    def test_parse_bool_defaults_and_values(self) -> None:
        self.assertTrue(_parse_bool(None, default=True))
        self.assertFalse(_parse_bool(None, default=False))
        self.assertTrue(_parse_bool(" ", default=True))
        for raw in ("1", "true", "TRUE", "yes", "on"):
            self.assertTrue(_parse_bool(raw, default=False))
        for raw in ("0", "false", "False", "no", "off"):
            self.assertFalse(_parse_bool(raw, default=True))
        with self.assertRaises(ValueError):
            _parse_bool("maybe")

    def test_settings_safe_defaults(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            s = Settings.from_env()
        self.assertEqual(s.exchange_name, "bybit")
        self.assertEqual(s.exchange_hostname, "")
        self.assertTrue(s.use_testnet)
        self.assertTrue(s.use_demo)

    def test_mainnet_blocked_by_safety_guard(self) -> None:
        s = Settings(
            tg_token="",
            chat_id="",
            exchange_name="bybit",
            exchange_hostname="bybit.eu",
            exchange_api_key="k",
            exchange_api_secret="s",
            exchange_passphrase="",
            use_testnet=False,
            use_demo=False,
        )
        with self.assertRaises(SafetyGuardError):
            create_exchange_client(s)


if __name__ == "__main__":
    unittest.main()
