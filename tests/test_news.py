"""Юнит-тесты новостного радара (RSS, словарный скоринг, HF FinBERT парсер, SQLite)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.radar.news import (
    _parse_gemini_response,
    _parse_hf_batch_response,
    parse_rss_headlines,
    score_lexicon,
)
from src.storage import NewsSentiment, fetch_recent_news_sentiment, save_news_sentiment


class NewsRadarTests(unittest.TestCase):
    def test_parse_rss_headlines_deduplicates(self) -> None:
        xml = b"""<rss><channel>
            <item><title>Bitcoin surges to new high</title></item>
            <item><title>Bitcoin surges to new high</title></item>
            <item><title>Exchange reports hack loss</title></item>
        </channel></rss>"""
        items = parse_rss_headlines("TestFeed", xml, limit=5)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0], ("TestFeed", "Bitcoin surges to new high"))

    def test_lexicon_scoring(self) -> None:
        lbl_p, _, signed_p = score_lexicon("Bitcoin ETF approval triggers strong inflow")
        self.assertEqual(lbl_p, "positive")
        self.assertGreater(signed_p, 0)

        lbl_n, _, signed_n = score_lexicon("Exchange hack causes panic and selloff")
        self.assertEqual(lbl_n, "negative")
        self.assertLess(signed_n, 0)

        lbl_z, _, signed_z = score_lexicon("Here is what happened today")
        self.assertEqual(lbl_z, "neutral")
        self.assertEqual(signed_z, 0.0)

    def test_parse_hf_batch_response(self) -> None:
        payload = [
            [
                {"label": "negative", "score": 0.91},
                {"label": "neutral", "score": 0.07},
                {"label": "positive", "score": 0.02},
            ],
            [
                {"label": "positive", "score": 0.84},
                {"label": "neutral", "score": 0.12},
                {"label": "negative", "score": 0.04},
            ],
        ]
        parsed = _parse_hf_batch_response(payload, expected_len=2)
        self.assertEqual(parsed[0], ("negative", 0.91, -0.91))
        self.assertEqual(parsed[1], ("positive", 0.84, 0.84))

    def test_parse_gemini_response(self) -> None:
        payload = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '[{"idx": 1, "label": "positive", "score": 0.88}, '
                                '{"idx": 0, "label": "negative", "score": 0.92}]'
                            }
                        ]
                    }
                }
            ]
        }
        parsed = _parse_gemini_response(payload, expected_len=2)
        self.assertEqual(parsed[0], ("negative", 0.92, -0.92))
        self.assertEqual(parsed[1], ("positive", 0.88, 0.88))

    def test_news_sqlite_dedup(self) -> None:
        rows = [
            NewsSentiment(
                ts_utc="2026-12-30T19:00:00+00:00",
                source="Cointelegraph",
                title="Bitcoin surges on ETF inflows",
                label="positive",
                score=0.85,
                signed_score=0.85,
                scorer="lexicon",
            )
        ]
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "news.db"
            self.assertEqual(save_news_sentiment(rows, db), 1)
            self.assertEqual(save_news_sentiment(rows, db), 0)
            recent = fetch_recent_news_sentiment(limit=5, db_path=db)
            self.assertEqual(len(recent), 1)
            self.assertEqual(recent[0].label, "positive")


if __name__ == "__main__":
    unittest.main()
