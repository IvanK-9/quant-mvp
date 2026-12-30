"""Сбор новостных заголовков (RSS) и оценка тональности (FinBERT API или словарный fallback)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import requests

from src.storage import NewsSentiment

DEFAULT_RSS_FEEDS: tuple[tuple[str, str], ...] = (
    ("Cointelegraph", "https://cointelegraph.com/rss"),
    ("Yahoo BTC", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=BTC-USD&region=US&lang=en-US"),
)

_HF_FINBERT_URLS: tuple[str, ...] = (
    "https://router.huggingface.co/hf-inference/models/ProsusAI/finbert",
    "https://api-inference.huggingface.co/models/ProsusAI/finbert",
)

_POS_WORDS = frozenset({
    "rally", "surge", "gain", "gains", "soar", "soars", "bull", "bullish", "approve",
    "approved", "approval", "inflow", "inflows", "record", "rebound", "breakout",
    "adoption", "upgrade", "growth", "rise", "rises", "beat", "beats", "recover",
})
_NEG_WORDS = frozenset({
    "hack", "hacked", "exploit", "freeze", "freezes", "retreat", "drop", "drops",
    "fall", "falls", "crash", "loss", "losses", "losing", "bear", "bearish",
    "lawsuit", "ban", "banned", "reject", "rejected", "outflow", "outflows",
    "plunge", "selloff", "liquidation", "down", "fear", "panic", "warning",
})
_WORD_RE = re.compile(r"[a-zA-Z]+")


def parse_rss_headlines(
    source_name: str,
    xml_bytes: bytes,
    limit: int = 8,
) -> list[tuple[str, str]]:
    """Извлекает уникальные заголовки из RSS XML."""
    root = ET.fromstring(xml_bytes)
    seen: set[str] = set()
    items: list[tuple[str, str]] = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        if not title or title in seen:
            continue
        seen.add(title)
        items.append((source_name, title))
        if len(items) >= limit:
            break
    return items


def score_lexicon(title: str) -> tuple[str, float, float]:
    """Офлайн-оценка заголовка по финансово-криптовому словарю."""
    words = {w.lower() for w in _WORD_RE.findall(title)}
    pos_hits = len(words & _POS_WORDS)
    neg_hits = len(words & _NEG_WORDS)
    diff = pos_hits - neg_hits
    if diff > 0:
        conf = min(0.95, 0.55 + 0.15 * diff)
        return "positive", round(conf, 3), round(conf, 3)
    if diff < 0:
        conf = min(0.95, 0.55 + 0.15 * abs(diff))
        return "negative", round(conf, 3), round(-conf, 3)
    return "neutral", 0.6, 0.0


def _parse_hf_batch_response(payload: Any, expected_len: int) -> list[tuple[str, float, float]]:
    if not isinstance(payload, list) or len(payload) != expected_len:
        raise ValueError("Unexpected Hugging Face response shape")
    parsed: list[tuple[str, float, float]] = []
    for item in payload:
        # API возвращает либо список словарей (по 3 класса), либо словарь.
        candidates = item if isinstance(item, list) else [item]
        best = max(candidates, key=lambda x: float(x.get("score", 0.0)))
        lbl = str(best.get("label") or "neutral").strip().lower()
        conf = round(float(best.get("score") or 0.0), 3)
        signed = conf if lbl == "positive" else (-conf if lbl == "negative" else 0.0)
        parsed.append((lbl, conf, round(signed, 3)))
    return parsed


def score_with_hf_finbert(
    titles: list[str],
    hf_token: str,
    timeout: int = 15,
) -> list[tuple[str, float, float]]:
    """Запрашивает тональность у Hugging Face Inference API (ProsusAI/finbert)."""
    if not titles:
        return []
    headers = {"Authorization": f"Bearer {hf_token}"}
    last_err = "unknown"
    for url in _HF_FINBERT_URLS:
        try:
            response = requests.post(
                url,
                headers=headers,
                json={"inputs": [t[:512] for t in titles], "options": {"wait_for_model": True}},
                timeout=timeout,
            )
            if response.ok:
                return _parse_hf_batch_response(response.json(), len(titles))
            last_err = f"{url} -> HTTP {response.status_code}: {response.text[:160]}"
        except Exception as exc:
            last_err = f"{url} -> {type(exc).__name__}: {exc}"
    raise RuntimeError(last_err)


def fetch_and_score_news(
    hf_token: str = "",
    feeds: tuple[tuple[str, str], ...] = DEFAULT_RSS_FEEDS,
    per_feed_limit: int = 8,
    timeout: int = 12,
) -> tuple[list[NewsSentiment], list[str]]:
    """Собирает RSS-заголовки и оценивает через FinBERT API либо словарный fallback."""
    ts_utc = datetime.now(timezone.utc).isoformat(timespec="seconds")
    raw_items: list[tuple[str, str]] = []
    seen_titles: set[str] = set()
    errors: list[str] = []

    for src_name, url in feeds:
        try:
            response = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0 (compatible; quant-mvp/0.10)"},
                timeout=timeout,
            )
            response.raise_for_status()
            for source, title in parse_rss_headlines(src_name, response.content, limit=per_feed_limit):
                if title not in seen_titles:
                    seen_titles.add(title)
                    raw_items.append((source, title))
        except Exception as exc:
            errors.append(f"{src_name}: {type(exc).__name__}: {exc}")

    if not raw_items:
        return [], errors

    titles = [t for _, t in raw_items]
    scorer = "lexicon"
    if hf_token.strip():
        try:
            scored = score_with_hf_finbert(titles, hf_token=hf_token.strip())
            scorer = "finbert_api"
        except Exception as exc:
            errors.append(f"FinBERT API fallback to lexicon: {exc}")
            scored = [score_lexicon(t) for t in titles]
    else:
        scored = [score_lexicon(t) for t in titles]

    results = [
        NewsSentiment(
            ts_utc=ts_utc,
            source=src,
            title=title,
            label=lbl,
            score=conf,
            signed_score=signed,
            scorer=scorer,
        )
        for (src, title), (lbl, conf, signed) in zip(raw_items, scored)
    ]
    return results, errors
