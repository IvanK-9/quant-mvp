"""Сбор новостных заголовков (RSS) и оценка тональности (FinBERT API или словарный fallback)."""

from __future__ import annotations

import json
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
)
_GEMINI_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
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


def _parse_gemini_response(payload: Any, expected_len: int) -> list[tuple[str, float, float]]:
    candidates = payload.get("candidates") if isinstance(payload, dict) else None
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("Missing candidates in Gemini response")
    parts = candidates[0].get("content", {}).get("parts", [])
    raw_text = "".join(str(p.get("text") or "") for p in parts if isinstance(p, dict)).strip()
    items = json.loads(raw_text)
    if not isinstance(items, list) or len(items) != expected_len:
        raise ValueError(f"Expected {expected_len} Gemini items, got {type(items).__name__}")

    by_idx: dict[int, tuple[str, float, float]] = {}
    for pos, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError("Invalid item in Gemini array")
        idx = int(item.get("idx", pos))
        lbl = str(item.get("label") or "neutral").strip().lower()
        if lbl not in ("positive", "negative", "neutral"):
            lbl = "neutral"
        conf = max(0.0, min(1.0, float(item.get("score") or 0.5)))
        conf = round(conf, 3)
        signed = conf if lbl == "positive" else (-conf if lbl == "negative" else 0.0)
        by_idx[idx] = (lbl, conf, round(signed, 3))

    return [by_idx[i] for i in range(expected_len)]


def score_with_gemini(
    titles: list[str],
    api_key: str,
    model: str = "gemini-2.5-flash",
    timeout: int = 20,
) -> list[tuple[str, float, float]]:
    """Оценивает пачку заголовков через Gemini API (1 запрос на все заголовки)."""
    if not titles:
        return []
    numbered = "\n".join(f"{i}. {t[:240]}" for i, t in enumerate(titles))
    prompt = (
        "Classify crypto/macro market sentiment for each headline below. "
        "Return a JSON array with one object per headline: "
        '[{"idx": 0, "label": "positive|negative|neutral", "score": 0.0..1.0}]. '
        "Treat hacks, lawsuits, bans, selloffs, macro drops as negative; "
        "ETF approvals, inflows, rallies as positive; clickbait/trivia as neutral.\n\n"
        f"{numbered}"
    )
    url = _GEMINI_URL_TEMPLATE.format(model=model.strip())
    response = requests.post(
        url,
        headers={"x-goog-api-key": api_key.strip(), "Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
        },
        timeout=timeout,
    )
    if not response.ok:
        raise RuntimeError(f"Gemini API HTTP {response.status_code}: {response.text[:200]}")
    return _parse_gemini_response(response.json(), len(titles))


def fetch_and_score_news(
    hf_token: str = "",
    gemini_api_key: str = "",
    gemini_model: str = "gemini-2.5-flash",
    feeds: tuple[tuple[str, str], ...] = DEFAULT_RSS_FEEDS,
    per_feed_limit: int = 8,
    timeout: int = 12,
) -> tuple[list[NewsSentiment], list[str]]:
    """Собирает RSS-заголовки и оценивает (Gemini API -> FinBERT API -> словарь)."""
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
    scored: list[tuple[str, float, float]] | None = None
    scorer = "lexicon"

    if gemini_api_key.strip():
        try:
            scored = score_with_gemini(titles, api_key=gemini_api_key, model=gemini_model)
            scorer = "gemini_api"
        except Exception as exc:
            errors.append(f"Gemini API fallback: {exc}")

    if scored is None and hf_token.strip():
        try:
            scored = score_with_hf_finbert(titles, hf_token=hf_token.strip())
            scorer = "finbert_api"
        except Exception as exc:
            errors.append(f"FinBERT API fallback to lexicon: {exc}")

    if scored is None:
        scored = [score_lexicon(t) for t in titles]
        scorer = "lexicon"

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
