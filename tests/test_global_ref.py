"""Юнит-тесты глобального read-only эталона цен/спредов (src/radar/global_ref.py)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.radar.global_ref import (
    compute_global_index,
    fetch_latest_global_index,
    parse_binance_tickers,
    parse_bybit_global_tickers,
    parse_okx_global_tickers,
)
from src.storage import save_market_snapshots


class GlobalRefTests(unittest.TestCase):
    def test_parsers_and_median_index(self) -> None:
        ts = "2026-12-26T13:30:00+00:00"
        b_rows = parse_binance_tickers(
            [
                {
                    "symbol": "BTCUSDT",
                    "lastPrice": "50000.0",
                    "bidPrice": "49999.5",
                    "askPrice": "50000.5",
                    "quoteVolume": "1000000",
                    "priceChangePercent": "1.50",
                }
            ],
            symbols=("BTCUSDT",),
            ts_utc=ts,
        )
        o_rows = parse_okx_global_tickers(
            {
                "code": "0",
                "data": [
                    {
                        "instId": "BTC-USDT",
                        "last": "50010.0",
                        "bidPx": "50009.0",
                        "askPx": "50011.0",
                        "open24h": "49000.0",
                        "volCcy24h": "900000",
                    }
                ],
            },
            symbols=("BTCUSDT",),
            ts_utc=ts,
        )
        y_rows = parse_bybit_global_tickers(
            {
                "retCode": 0,
                "result": {
                    "list": [
                        {
                            "symbol": "BTCUSDT",
                            "lastPrice": "50004.0",
                            "bid1Price": "50003.5",
                            "ask1Price": "50004.5",
                            "turnover24h": "800000",
                            "price24hPcnt": "0.012",
                        }
                    ]
                },
            },
            symbols=("BTCUSDT",),
            ts_utc=ts,
        )

        all_rows = b_rows + o_rows + y_rows
        self.assertEqual(len(all_rows), 3)
        idx = compute_global_index(all_rows)
        self.assertEqual(len(idx), 1)
        self.assertEqual(idx[0].symbol, "BTCUSDT")
        self.assertEqual(idx[0].sources, 3)
        self.assertEqual(idx[0].index_price, 50004.0)  # медиана (50000, 50004, 50010)

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "global_ref.db"
            save_market_snapshots(all_rows, db)
            loaded = fetch_latest_global_index(db)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].index_price, 50004.0)
            self.assertEqual(loaded[0].sources, 3)


if __name__ == "__main__":
    unittest.main()
