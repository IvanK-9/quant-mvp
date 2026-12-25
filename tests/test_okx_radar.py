"""Юнит-тесты парсера OKX EU Demo (вторая линия)."""

from __future__ import annotations

import unittest

from src.radar.okx_market import OKX_EU_DEFAULT_SYMBOLS, parse_okx_tickers


class OkxMarketTests(unittest.TestCase):
    def test_parse_okx_tickers_normalizes_symbols_and_spread(self) -> None:
        tickers = {
            "BTC/USDC": {
                "last": 49300.0,
                "bid": 49295.0,
                "ask": 49305.0,
                "quoteVolume": 123456.78,
                "percentage": 1.236,
            },
            "SOL/EUR": {
                "last": 56.6,
                "bid": 56.3,
                "ask": 56.9,
                "quoteVolume": 500.0,
                "percentage": -0.45,
            },
            "ETH/USDC": {
                "last": 0.0,  # Должен отфильтровываться
                "bid": 1500.0,
                "ask": 1501.0,
            },
        }
        rows = parse_okx_tickers(
            tickers,
            symbols=("BTC/USDC", "SOL/EUR", "ETH/USDC"),
            ts_utc="2026-12-25T18:00:00+00:00",
        )
        self.assertEqual([r.symbol for r in rows], ["BTCUSDC", "SOLEUR"])
        btc = rows[0]
        self.assertEqual(btc.exchange, "okx.eu.demo")
        self.assertEqual(btc.last_price, 49300.0)
        self.assertEqual(btc.spread_bps, 2.03)
        self.assertEqual(btc.change_24h_pct, 1.24)
        self.assertEqual(btc.volume_24h, 123456.78)
        self.assertEqual(len(OKX_EU_DEFAULT_SYMBOLS), 8)


if __name__ == "__main__":
    unittest.main()
