"""Локальное SQLite-хранилище снимков рынка, макроиндексов и paper-журнала."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from src.config import BASE_DIR

DEFAULT_DB_PATH: Path = BASE_DIR / "data" / "quant_mvp.db"


@dataclass(frozen=True)
class MarketSnapshot:
    """Снимок реального spot-рынка Bybit EU."""

    ts_utc: str
    exchange: str
    symbol: str
    last_price: float
    bid_price: float
    ask_price: float
    spread_bps: float
    volume_24h: float
    change_24h_pct: float


@dataclass(frozen=True)
class MacroSnapshot:
    """Снимок фонового макроиндекса."""

    ts_utc: str
    ticker: str
    label: str
    price: float
    prev_close: float | None
    change_pct: float | None
    currency: str


@dataclass(frozen=True)
class EquitySnapshot:
    """Запись оценки виртуального капитала для контроля просадки."""

    ts_utc: str
    equity_usdc: float
    daily_start_usdc: float
    peak_equity_usdc: float
    note: str = ""


@dataclass(frozen=True)
class WalletEvent:
    """Зафиксированный перевод USDT (TRC-20) по отслеживаемому кошельку."""

    ts_utc: str
    wallet: str
    tx_id: str
    direction: str
    amount_usdt: float
    sender: str
    recipient: str


@dataclass(frozen=True)
class PaperOrder:
    """Запись симулированной сделки или отказа Kill Switch."""

    ts_utc: str
    symbol: str
    side: str
    qty: float
    signal_price: float
    effective_price: float
    fee_rate: float
    fee_usdc: float
    status: str
    reason: str = ""


@dataclass(frozen=True)
class NewsSentiment:
    """Оценка тональности новостного заголовка."""

    ts_utc: str
    source: str
    title: str
    label: str
    score: float
    signed_score: float
    scorer: str


@dataclass(frozen=True)
class FundingSnapshot:
    """Ставка финансирования и открытый интерес по фьючерсу (public API)."""

    ts_utc: str
    exchange: str
    symbol: str
    funding_rate_pct: float
    mark_price: float
    open_interest_usd: float


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS market_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    last_price REAL NOT NULL,
    bid_price REAL NOT NULL,
    ask_price REAL NOT NULL,
    spread_bps REAL NOT NULL,
    volume_24h REAL NOT NULL,
    change_24h_pct REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_market_symbol_ts
    ON market_snapshots(symbol, ts_utc);

CREATE TABLE IF NOT EXISTS macro_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    ticker TEXT NOT NULL,
    label TEXT NOT NULL,
    price REAL NOT NULL,
    prev_close REAL,
    change_pct REAL,
    currency TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_macro_ticker_ts
    ON macro_snapshots(ticker, ts_utc);

CREATE TABLE IF NOT EXISTS equity_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    equity_usdc REAL NOT NULL,
    daily_start_usdc REAL NOT NULL,
    peak_equity_usdc REAL NOT NULL,
    note TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS paper_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    qty REAL NOT NULL,
    signal_price REAL NOT NULL,
    effective_price REAL NOT NULL,
    fee_rate REAL NOT NULL,
    fee_usdc REAL NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS wallet_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    wallet TEXT NOT NULL,
    tx_id TEXT NOT NULL,
    direction TEXT NOT NULL,
    amount_usdt REAL NOT NULL,
    sender TEXT NOT NULL,
    recipient TEXT NOT NULL,
    UNIQUE(wallet, tx_id)
);

CREATE INDEX IF NOT EXISTS idx_wallet_events_ts
    ON wallet_events(ts_utc DESC);

CREATE TABLE IF NOT EXISTS news_sentiment (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    source TEXT NOT NULL,
    title TEXT NOT NULL UNIQUE,
    label TEXT NOT NULL,
    score REAL NOT NULL,
    signed_score REAL NOT NULL,
    scorer TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_news_sentiment_ts
    ON news_sentiment(ts_utc DESC);

CREATE TABLE IF NOT EXISTS funding_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_utc TEXT NOT NULL,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    funding_rate_pct REAL NOT NULL,
    mark_price REAL NOT NULL,
    open_interest_usd REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_funding_symbol_ts
    ON funding_snapshots(symbol, ts_utc);
"""


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Создаёт таблицы и индексы, если база ещё не инициализирована."""
    with _connect(db_path) as conn:
        conn.executescript(_SCHEMA_SQL)


def save_market_snapshots(
    snapshots: list[MarketSnapshot],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Сохраняет пакет рыночных снимков и возвращает число добавленных строк."""
    if not snapshots:
        return 0
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO market_snapshots (
                ts_utc, exchange, symbol, last_price, bid_price,
                ask_price, spread_bps, volume_24h, change_24h_pct
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    s.ts_utc,
                    s.exchange,
                    s.symbol,
                    s.last_price,
                    s.bid_price,
                    s.ask_price,
                    s.spread_bps,
                    s.volume_24h,
                    s.change_24h_pct,
                )
                for s in snapshots
            ],
        )
    return len(snapshots)


def save_macro_snapshots(
    snapshots: list[MacroSnapshot],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Сохраняет пакет снимков макроиндексов."""
    if not snapshots:
        return 0
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO macro_snapshots (
                ts_utc, ticker, label, price, prev_close, change_pct, currency
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    s.ts_utc,
                    s.ticker,
                    s.label,
                    s.price,
                    s.prev_close,
                    s.change_pct,
                    s.currency,
                )
                for s in snapshots
            ],
        )
    return len(snapshots)


def save_equity_snapshot(
    snapshot: EquitySnapshot,
    db_path: Path = DEFAULT_DB_PATH,
) -> None:
    """Записывает оценку капитала для истории просадки."""
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO equity_snapshots (
                ts_utc, equity_usdc, daily_start_usdc, peak_equity_usdc, note
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                snapshot.ts_utc,
                snapshot.equity_usdc,
                snapshot.daily_start_usdc,
                snapshot.peak_equity_usdc,
                snapshot.note,
            ),
        )


def fetch_latest_market_pairs(
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, tuple[MarketSnapshot, MarketSnapshot | None]]:
    """Возвращает по каждой паре последний и предпоследний снимок."""
    init_db(db_path)
    result: dict[str, tuple[MarketSnapshot, MarketSnapshot | None]] = {}
    with _connect(db_path) as conn:
        symbols = [
            str(r["symbol"])
            for r in conn.execute(
                "SELECT DISTINCT symbol FROM market_snapshots ORDER BY symbol"
            ).fetchall()
        ]
        for symbol in symbols:
            rows = conn.execute(
                """
                SELECT ts_utc, exchange, symbol, last_price, bid_price,
                       ask_price, spread_bps, volume_24h, change_24h_pct
                FROM market_snapshots
                WHERE symbol = ?
                ORDER BY id DESC
                LIMIT 2
                """,
                (symbol,),
            ).fetchall()
            if not rows:
                continue
            latest = MarketSnapshot(**dict(rows[0]))
            prev = MarketSnapshot(**dict(rows[1])) if len(rows) > 1 else None
            result[symbol] = (latest, prev)
    return result


def fetch_latest_macro(db_path: Path = DEFAULT_DB_PATH) -> list[MacroSnapshot]:
    """Возвращает последний снимок для каждого макроиндекса."""
    init_db(db_path)
    snapshots: list[MacroSnapshot] = []
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT m.ts_utc, m.ticker, m.label, m.price, m.prev_close, m.change_pct, m.currency
            FROM macro_snapshots m
            INNER JOIN (
                SELECT ticker, MAX(id) AS max_id
                FROM macro_snapshots
                GROUP BY ticker
            ) latest ON m.id = latest.max_id
            ORDER BY m.ticker
            """
        ).fetchall()
        for row in rows:
            snapshots.append(MacroSnapshot(**dict(row)))
    return snapshots


def fetch_latest_equity(db_path: Path = DEFAULT_DB_PATH) -> EquitySnapshot | None:
    """Возвращает последнюю запись капитала либо None."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT ts_utc, equity_usdc, daily_start_usdc, peak_equity_usdc, note
            FROM equity_snapshots
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    return EquitySnapshot(**dict(row)) if row is not None else None


def save_wallet_events(
    events: list[WalletEvent],
    db_path: Path = DEFAULT_DB_PATH,
) -> list[WalletEvent]:
    """Сохраняет новые события с дедупликацией по (wallet, tx_id) и возвращает только добавленные."""
    if not events:
        return []
    init_db(db_path)
    inserted: list[WalletEvent] = []
    with _connect(db_path) as conn:
        for ev in events:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO wallet_events (
                    ts_utc, wallet, tx_id, direction, amount_usdt, sender, recipient
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev.ts_utc,
                    ev.wallet,
                    ev.tx_id,
                    ev.direction,
                    ev.amount_usdt,
                    ev.sender,
                    ev.recipient,
                ),
            )
            if cur.rowcount == 1:
                inserted.append(ev)
    return inserted


def fetch_recent_wallet_events(
    limit: int = 5,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[WalletEvent]:
    """Возвращает последние переводы USDT из SQLite."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT ts_utc, wallet, tx_id, direction, amount_usdt, sender, recipient
            FROM wallet_events
            ORDER BY ts_utc DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [WalletEvent(**dict(r)) for r in rows]


def save_paper_order(order: PaperOrder, db_path: Path = DEFAULT_DB_PATH) -> None:
    """Сохраняет paper-ордер (или отказ Kill Switch) в SQLite."""
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO paper_orders (
                ts_utc, symbol, side, qty, signal_price,
                effective_price, fee_rate, fee_usdc, status, reason
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order.ts_utc,
                order.symbol,
                order.side,
                order.qty,
                order.signal_price,
                order.effective_price,
                order.fee_rate,
                order.fee_usdc,
                order.status,
                order.reason,
            ),
        )


def fetch_paper_orders(
    limit: int | None = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[PaperOrder]:
    """Возвращает paper-ордера (если limit=None — все в хронологическом порядке)."""
    init_db(db_path)
    with _connect(db_path) as conn:
        if limit is None:
            rows = conn.execute(
                """
                SELECT ts_utc, symbol, side, qty, signal_price,
                       effective_price, fee_rate, fee_usdc, status, reason
                FROM paper_orders
                ORDER BY id ASC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT ts_utc, symbol, side, qty, signal_price,
                       effective_price, fee_rate, fee_usdc, status, reason
                FROM paper_orders
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
    return [PaperOrder(**dict(r)) for r in rows]


def save_news_sentiment(
    items: list[NewsSentiment],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Сохраняет новые заголовки с дедупликацией по title и возвращает число добавленных."""
    if not items:
        return 0
    init_db(db_path)
    inserted = 0
    with _connect(db_path) as conn:
        for item in items:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO news_sentiment (
                    ts_utc, source, title, label, score, signed_score, scorer
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.ts_utc,
                    item.source,
                    item.title,
                    item.label,
                    item.score,
                    item.signed_score,
                    item.scorer,
                ),
            )
            if cur.rowcount == 1:
                inserted += 1
    return inserted


def fetch_recent_news_sentiment(
    limit: int = 20,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[NewsSentiment]:
    """Возвращает последние оценённые новостные заголовки."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT ts_utc, source, title, label, score, signed_score, scorer
            FROM news_sentiment
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [NewsSentiment(**dict(r)) for r in rows]


def save_funding_snapshots(
    snapshots: list[FundingSnapshot],
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    """Сохраняет пакет снимков Funding Rate."""
    if not snapshots:
        return 0
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO funding_snapshots (
                ts_utc, exchange, symbol, funding_rate_pct, mark_price, open_interest_usd
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    s.ts_utc,
                    s.exchange,
                    s.symbol,
                    s.funding_rate_pct,
                    s.mark_price,
                    s.open_interest_usd,
                )
                for s in snapshots
            ],
        )
    return len(snapshots)


def fetch_latest_funding(db_path: Path = DEFAULT_DB_PATH) -> list[FundingSnapshot]:
    """Возвращает последний снимок Funding Rate для каждой пары."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT f.ts_utc, f.exchange, f.symbol, f.funding_rate_pct, f.mark_price, f.open_interest_usd
            FROM funding_snapshots f
            INNER JOIN (
                SELECT symbol, MAX(id) AS max_id
                FROM funding_snapshots
                GROUP BY symbol
            ) latest ON f.id = latest.max_id
            ORDER BY f.symbol
            """
        ).fetchall()
    return [FundingSnapshot(**dict(r)) for r in rows]


def count_rows(db_path: Path = DEFAULT_DB_PATH) -> dict[str, int]:
    """Возвращает количество записей в ключевых таблицах."""
    init_db(db_path)
    counts: dict[str, int] = {}
    with _connect(db_path) as conn:
        for table in (
            "market_snapshots",
            "macro_snapshots",
            "wallet_events",
            "news_sentiment",
            "funding_snapshots",
            "equity_snapshots",
            "paper_orders",
        ):
            row = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
            counts[table] = int(row["c"]) if row is not None else 0
    return counts
