"""Юнит-тесты парсеров Bybit EU public и Yahoo Finance chart API."""

from __future__ import annotations

import unittest

from src.radar.macro import parse_yahoo_chart
from src.radar.market import calc_spread_bps, parse_bybit_tickers


class RadarParserTests(unittest.TestCase):
    def test_calc_spread_bps(self) -> None:
        self.assertEqual(calc_spread_bps(100.0, 100.1), 10.0)
        self.assertEqual(calc_spread_bps(0.0, 100.0), 0.0)
        self.assertEqual(calc_spread_bps(101.0, 100.0), 0.0)

    def test_parse_bybit_tickers_filters_symbols(self) -> None:
        payload = {
            "retCode": 0,
            "result": {
                "list": [
                    {
                        "symbol": "BTCUSDC",
                        "lastPrice": "90000",
                        "bid1Price": "89990",
                        "ask1Price": "90010",
                        "turnover24h": "123456.7",
                        "price24hPcnt": "0.025",
                    },
                    {
                        "symbol": "DOGEPLN",
                        "lastPrice": "1.0",
                        "bid1Price": "0.9",
                        "ask1Price": "1.1",
                        "turnover24h": "10",
                        "price24hPcnt": "0",
                    },
                ]
            },
        }
        rows = parse_bybit_tickers(payload, symbols=("BTCUSDC",), ts_utc="2026-12-24T07:00:00+00:00")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.symbol, "BTCUSDC")
        self.assertEqual(row.spread_bps, 2.22)
        self.assertEqual(row.change_24h_pct, 2.5)

    def test_parse_bybit_tickers_raises_on_error(self) -> None:
        with self.assertRaises(RuntimeError):
            parse_bybit_tickers({"retCode": 10001, "retMsg": "bad"})

    def test_parse_yahoo_chart_extracts_delta(self) -> None:
        payload = {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "regularMarketPrice": 6060.0,
                            "chartPreviousClose": 6000.0,
                            "currency": "USD",
                        }
                    }
                ]
            }
        }
        snap = parse_yahoo_chart("^GSPC", "S&P 500", payload, ts_utc="2026-12-24T07:00:00+00:00")
        self.assertEqual(snap.price, 6060.0)
        self.assertEqual(snap.prev_close, 6000.0)
        self.assertEqual(snap.change_pct, 1.0)
        self.assertEqual(snap.currency, "USD")

    def test_parse_yahoo_chart_raises_when_empty(self) -> None:
        with self.assertRaises(ValueError):
            parse_yahoo_chart("^VIX", "VIX", {"chart": {"result": []}})


if __name__ == "__main__":
    unittest.main()
