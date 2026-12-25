"""Юнит-тесты fallback-чтения балансов через Bybit transaction-log."""

from __future__ import annotations

import unittest
from decimal import Decimal

import ccxt

from src.trader.client import fetch_account_balances, fetch_bybit_transaction_log_balances


class _FakeBybitClient:
    id = "bybit"

    def __init__(self, pages: list[dict], balance_error: Exception | None = None) -> None:
        self._pages = pages
        self._balance_error = balance_error
        self.calls: list[dict] = []

    def fetch_balance(self) -> dict:
        if self._balance_error is not None:
            raise self._balance_error
        return {"total": {"USDC": 123.45, "BTC": 0.0, "ETH": None}}

    def privateGetV5AccountTransactionLog(self, params: dict) -> dict:
        self.calls.append(dict(params))
        return self._pages[len(self.calls) - 1]


class ClientBalanceTests(unittest.TestCase):
    def test_standard_ccxt_balance(self) -> None:
        fake = _FakeBybitClient(pages=[])
        snap = fetch_account_balances(fake)  # type: ignore[arg-type]
        self.assertEqual(snap.source, "ccxt")
        self.assertEqual(snap.totals, {"USDC": Decimal("123.45")})

    def test_fallback_on_404_with_pagination_and_latest_ts(self) -> None:
        pages = [
            {
                "result": {
                    "nextPageCursor": "page2",
                    "list": [
                        {"currency": "USDC", "cashBalance": "49500.5", "transactionTime": "2000"},
                        {"currency": "USDT", "cashBalance": "50000", "transactionTime": "1000"},
                        {"currency": "ZERO", "cashBalance": "0", "transactionTime": "1000"},
                    ],
                }
            },
            {
                "result": {
                    "nextPageCursor": "",
                    "list": [
                        {"currency": "USDC", "cashBalance": "50000", "transactionTime": "1000"},
                        {"currency": "BTC", "cashBalance": "1.25", "transactionTime": "1500"},
                        {"currency": "BTC", "cashBalance": "1.00", "transactionTime": "1500"},
                    ],
                }
            },
        ]
        fake = _FakeBybitClient(
            pages=pages,
            balance_error=ccxt.ExchangeNotAvailable("GET .../wallet-balance 404 Not Found"),
        )
        snap = fetch_account_balances(fake)  # type: ignore[arg-type]
        self.assertEqual(snap.source, "bybit_transaction_log")
        self.assertEqual(
            snap.totals,
            {
                "USDC": Decimal("49500.5"),
                "USDT": Decimal("50000"),
                "BTC": Decimal("1.25"),
            },
        )
        self.assertEqual(len(fake.calls), 2)
        self.assertEqual(fake.calls[1]["cursor"], "page2")

    def test_stops_on_repeated_cursor(self) -> None:
        pages = [
            {
                "result": {
                    "nextPageCursor": "loop",
                    "list": [{"currency": "ETH", "cashBalance": "2", "transactionTime": "100"}],
                }
            },
            {
                "result": {
                    "nextPageCursor": "loop",
                    "list": [],
                }
            },
        ]
        fake = _FakeBybitClient(pages=pages)
        result = fetch_bybit_transaction_log_balances(fake)
        self.assertEqual(result, {"ETH": Decimal("2")})
        self.assertEqual(len(fake.calls), 2)

    def test_non_404_error_is_reraised(self) -> None:
        fake = _FakeBybitClient(
            pages=[],
            balance_error=ccxt.ExchangeNotAvailable("503 Service Unavailable"),
        )
        with self.assertRaises(ccxt.ExchangeNotAvailable):
            fetch_account_balances(fake)  # type: ignore[arg-type]

    def test_create_exchange_client_myokx_uses_sandbox_mode(self) -> None:
        from src.config import Settings
        from src.trader.client import create_exchange_client

        settings = Settings(
            tg_token="",
            chat_id="",
            exchange_name="myokx",
            exchange_hostname="eea.okx.com",
            exchange_api_key="test-key",
            exchange_api_secret="test-secret",
            exchange_passphrase="test-pass",
            use_testnet=True,
            use_demo=True,
        )
        client = create_exchange_client(settings)
        self.assertEqual(client.id, "myokx")
        self.assertEqual(client.hostname, "eea.okx.com")
        self.assertEqual(client.headers.get("x-simulated-trading"), "1")


if __name__ == "__main__":
    unittest.main()
