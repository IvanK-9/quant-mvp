"""Периодическая аналитика по накопленной SQLite-базе и утренний/вечерний ликбез."""

from __future__ import annotations

import html
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.health import count_recent_failures, get_collection_days
from src.radar.global_ref import GLOBAL_DB_NAME, fetch_latest_global_index
from src.storage import (
    DEFAULT_DB_PATH,
    _connect,
    fetch_latest_funding,
    fetch_recent_news_sentiment,
    init_db,
)
from src.trader.paper import classify_vix_regime, estimate_round_trip_breakeven_pct

_OKX_MAKER_ROUND_TRIP_PCT = 0.20  # 0.10% maker * 2 (ADR-004)
_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"
COLAB_NOTEBOOK_URL = (
    "https://colab.research.google.com/github/IvanK-9/quant-mvp/blob/main/notebooks/quant_mvp_analysis.ipynb"
)

_LIKBEZ_LESSONS: tuple[tuple[str, str], ...] = (
    (
        "Спред (bps) и цена входа",
        "1 bps = 0.01%. При покупке по рынку ты платишь ask, при продаже получаешь bid. "
        "Чем шире спред, тем выше порог безубыточности даже без учёта комиссии.",
    ),
    (
        "Maker vs Taker (ADR-004)",
        "Рыночный ордер (taker) забирает ликвидность из стакана и стоит дороже. "
        "Лимитный ордер (maker) на OKX EU стоит 0.10% против 0.25% на Bybit EU — разница в 2.5 раза на каждом круге.",
    ),
    (
        "Размах (Range) против комиссии",
        "Если за 12 часов пара ходит на 0.4%, а круг комиссии 0.50%, любая частая торговля "
        "математически уходит в минус. Рабочий запас начинается от движения >= 2 × BE.",
    ),
    (
        "Зачем смотреть на S&P 500, NASDAQ и VIX",
        "Крипта часто реагирует на открытие американской сессии (14:30 UTC). "
        "VIX < 18 — спокойный рынок, VIX >= 25 — режим повышенного риска и резких проливов.",
    ),
    (
        "Копитрейдинг и ончейн-шум",
        "Горячие кошельки бирж и пулы DEX смешивают тысячи чужих операций. "
        "Сигнал дают только изолированные smart-money адреса и резкие перекосы притока/оттока на биржи.",
    ),
    (
        "Kill Switch — защита от серии ошибок",
        "Лимит 3% дневной и 10% общей просадки останавливает бота до того, "
        "как одна неудачная гипотеза или сбой API сожжёт весь эксперимент.",
    ),
)


@dataclass(frozen=True)
class PairWindowStats:
    symbol: str
    samples: int
    first_price: float
    last_price: float
    min_price: float
    max_price: float
    change_pct: float
    range_pct: float
    avg_spread_bps: float
    max_spread_bps: float
    be_bybit_pct: float
    be_okx_maker_pct: float
    sparkline: str = ""


@dataclass(frozen=True)
class CrossExchangeStat:
    symbol: str
    bybit_spread_bps: float
    okx_spread_bps: float
    spread_diff_bps: float
    basis_pct: float


@dataclass(frozen=True)
class MacroWindowStats:
    ticker: str
    label: str
    samples: int
    first_price: float
    last_price: float
    change_pct: float


def build_sparkline(values: list[float], width: int = 8) -> str:
    """Строит компактный текстовый спарклайн из ряда цен."""
    if not values:
        return ""
    if width <= 0:
        return ""
    if len(values) <= width:
        sampled = values
    elif width == 1:
        sampled = [values[-1]]
    else:
        step = (len(values) - 1) / float(width - 1)
        sampled = [values[round(i * step)] for i in range(width)]

    lo = min(sampled)
    hi = max(sampled)
    if hi <= lo:
        return "▄" * len(sampled)
    scale = len(_SPARK_BLOCKS) - 1
    return "".join(
        _SPARK_BLOCKS[min(scale, max(0, int(round((v - lo) / (hi - lo) * scale))))]
        for v in sampled
    )


def compute_cross_exchange_stats(
    bybit_pairs: list[PairWindowStats],
    okx_pairs: list[PairWindowStats],
) -> list[CrossExchangeStat]:
    """Сравнивает спред и цену по общим парам Bybit EU (live) и OKX EU (demo)."""
    okx_map = {p.symbol: p for p in okx_pairs}
    results: list[CrossExchangeStat] = []
    for bp in bybit_pairs:
        op = okx_map.get(bp.symbol)
        if op is None:
            continue
        basis = ((op.last_price - bp.last_price) / bp.last_price * 100.0) if bp.last_price > 0 else 0.0
        results.append(
            CrossExchangeStat(
                symbol=bp.symbol,
                bybit_spread_bps=bp.avg_spread_bps,
                okx_spread_bps=op.avg_spread_bps,
                spread_diff_bps=round(op.avg_spread_bps - bp.avg_spread_bps, 2),
                basis_pct=round(basis, 2),
            )
        )
    return results


def score_pair_candidate(
    stat: PairWindowStats,
    *,
    is_okx: bool,
    min_samples: int,
) -> tuple[int, str]:
    """5-критерийный чек-лист отбора пары (совпадает с ноутбуком Google Colab)."""
    be = stat.be_okx_maker_pct if is_okx else stat.be_bybit_pct
    max_be = 0.35 if is_okx else 0.60
    ratio = (stat.range_pct / be) if be > 0 else 0.0

    checks = (
        stat.samples >= min_samples,
        stat.avg_spread_bps <= 10.0,
        be <= max_be,
        ratio >= 2.0,
        stat.symbol.endswith("USDC"),
    )
    score = sum(1 for ok in checks if ok)
    if score >= 4:
        return score, "★"
    if score >= 2:
        return score, "•"
    return score, "·"


def resolve_digest_mode(mode: str, now_utc: datetime | None = None) -> tuple[str, int]:
    """Возвращает (resolved_mode, hours) для запуска автоаналитики."""
    norm = (mode or "auto").strip().lower()
    if norm == "full":
        return "full", 12
    if norm == "short":
        return "short", 4
    now = now_utc or datetime.now(timezone.utc)
    if now.hour in (7, 19):
        return "full", 12
    return "short", 4


def save_analytics_state(
    state_path: Path,
    *,
    mode: str,
    hours: int,
    bybit_pairs: list[PairWindowStats],
    okx_pairs: list[PairWindowStats],
    cross_stats: list[CrossExchangeStat],
    now_utc: datetime,
) -> None:
    """Атомарно сохраняет последний срез аналитики в JSON для пульса и Colab."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at_utc": now_utc.isoformat(timespec="seconds"),
        "mode": mode,
        "hours": hours,
        "bybit_pairs": [asdict(p) for p in bybit_pairs],
        "okx_pairs": [asdict(p) for p in okx_pairs],
        "cross_exchange": [asdict(c) for c in cross_stats],
    }
    tmp_path = state_path.with_suffix(state_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(state_path)


def _pick_lesson(now_utc: datetime) -> tuple[str, str]:
    slot = (now_utc.timetuple().tm_yday * 2) + (1 if now_utc.hour >= 12 else 0)
    return _LIKBEZ_LESSONS[slot % len(_LIKBEZ_LESSONS)]


def collect_window_stats(
    hours: int = 12,
    db_path: Path = DEFAULT_DB_PATH,
    now_utc: datetime | None = None,
) -> tuple[list[PairWindowStats], list[MacroWindowStats], dict[str, float], str, str]:
    """Читает срез SQLite за последние N часов и считает метрики по парам, макро и кошелькам."""
    init_db(db_path)
    now = now_utc or datetime.now(timezone.utc)
    since = (now - timedelta(hours=hours)).isoformat(timespec="seconds")

    pair_stats: list[PairWindowStats] = []
    macro_stats: list[MacroWindowStats] = []
    wallet_summary = {"count": 0.0, "in_usdt": 0.0, "out_usdt": 0.0}
    min_ts = ""
    max_ts = ""

    with _connect(db_path) as conn:
        bounds = conn.execute(
            "SELECT MIN(ts_utc) AS min_ts, MAX(ts_utc) AS max_ts FROM market_snapshots WHERE ts_utc >= ?",
            (since,),
        ).fetchone()
        if bounds is not None:
            min_ts = str(bounds["min_ts"] or "")
            max_ts = str(bounds["max_ts"] or "")

        symbols = [
            str(r["symbol"])
            for r in conn.execute(
                "SELECT DISTINCT symbol FROM market_snapshots WHERE ts_utc >= ? ORDER BY symbol",
                (since,),
            ).fetchall()
        ]
        for sym in symbols:
            rows = conn.execute(
                """
                SELECT last_price, spread_bps
                FROM market_snapshots
                WHERE symbol = ? AND ts_utc >= ?
                ORDER BY id ASC
                """,
                (sym, since),
            ).fetchall()
            if not rows:
                continue
            prices = [float(r["last_price"]) for r in rows]
            spreads = [float(r["spread_bps"]) for r in rows]
            first_p = prices[0]
            last_p = prices[-1]
            min_p = min(prices)
            max_p = max(prices)
            avg_sp = sum(spreads) / len(spreads)
            max_sp = max(spreads)
            chg = ((last_p - first_p) / first_p) * 100.0 if first_p > 0 else 0.0
            rng = ((max_p - min_p) / min_p) * 100.0 if min_p > 0 else 0.0
            be_bybit = estimate_round_trip_breakeven_pct(avg_sp)
            be_okx = round(_OKX_MAKER_ROUND_TRIP_PCT + max(0.0, avg_sp) / 100.0, 3)
            pair_stats.append(
                PairWindowStats(
                    symbol=sym,
                    samples=len(rows),
                    first_price=first_p,
                    last_price=last_p,
                    min_price=min_p,
                    max_price=max_p,
                    change_pct=round(chg, 2),
                    range_pct=round(rng, 2),
                    avg_spread_bps=round(avg_sp, 2),
                    max_spread_bps=round(max_sp, 2),
                    be_bybit_pct=be_bybit,
                    be_okx_maker_pct=be_okx,
                    sparkline=build_sparkline(prices, width=8),
                )
            )

        tickers = [
            (str(r["ticker"]), str(r["label"]))
            for r in conn.execute(
                "SELECT DISTINCT ticker, label FROM macro_snapshots WHERE ts_utc >= ? ORDER BY ticker",
                (since,),
            ).fetchall()
        ]
        for ticker, label in tickers:
            rows = conn.execute(
                """
                SELECT price
                FROM macro_snapshots
                WHERE ticker = ? AND ts_utc >= ?
                ORDER BY id ASC
                """,
                (ticker, since),
            ).fetchall()
            if not rows:
                continue
            first_p = float(rows[0]["price"])
            last_p = float(rows[-1]["price"])
            chg = ((last_p - first_p) / first_p) * 100.0 if first_p > 0 else 0.0
            macro_stats.append(
                MacroWindowStats(
                    ticker=ticker,
                    label=label,
                    samples=len(rows),
                    first_price=first_p,
                    last_price=last_p,
                    change_pct=round(chg, 2),
                )
            )

        w_rows = conn.execute(
            "SELECT direction, amount_usdt FROM wallet_events WHERE ts_utc >= ?",
            (since,),
        ).fetchall()
        wallet_summary["count"] = float(len(w_rows))
        for wr in w_rows:
            amt = float(wr["amount_usdt"])
            if wr["direction"] == "in":
                wallet_summary["in_usdt"] += amt
            else:
                wallet_summary["out_usdt"] += amt

        n_rows = conn.execute(
            """
            SELECT signed_score, scorer
            FROM news_sentiment
            WHERE ts_utc >= ?
            ORDER BY id DESC
            """,
            (since,),
        ).fetchall()
        if n_rows:
            scores = [float(nr["signed_score"]) for nr in n_rows]
            wallet_summary["news_count"] = float(len(scores))
            wallet_summary["news_avg"] = sum(scores) / len(scores)
            wallet_summary["news_scorer"] = str(n_rows[0]["scorer"])  # type: ignore[assignment]

    return pair_stats, macro_stats, wallet_summary, min_ts, max_ts


def _format_cross_exchange_block(cross_stats: list[CrossExchangeStat]) -> str:
    rows = ["PAIR     SPR_B  SPR_O   DIFF  BASIS%"]
    for c in cross_stats:
        rows.append(
            f"{c.symbol:<7} {c.bybit_spread_bps:>5.1f}  {c.okx_spread_bps:>5.1f} {c.spread_diff_bps:>+6.1f} {c.basis_pct:>+6.2f}%"
        )
    return "\n<b>Bybit (Live) vs OKX (Demo)</b>\n<pre>" + html.escape("\n".join(rows)) + "</pre>"


def _format_global_index_block(global_db_path: Path, bybit_pairs: list[PairWindowStats]) -> str:
    if not global_db_path.exists():
        return ""
    g_points = fetch_latest_global_index(global_db_path)
    if not g_points:
        return ""
    eu_map = {p.symbol: p.last_price for p in bybit_pairs}
    rows = ["PAIR       INDEX     SPR   vsEU   SRC"]
    for pt in g_points:
        eu_p = eu_map.get(pt.symbol.replace("USDT", "USDC"))
        if eu_p is not None and pt.index_price > 0:
            diff_txt = f"{(eu_p - pt.index_price) / pt.index_price * 10_000.0:>+5.0f}b"
        else:
            diff_txt = "   —  "
        p_txt = (
            f"{pt.index_price:>8.2f}"
            if pt.index_price >= 100
            else (f"{pt.index_price:>8.3f}" if pt.index_price >= 1 else f"{pt.index_price:>8.4f}")
        )
        rows.append(f"{pt.symbol:<8} {p_txt} {pt.avg_spread_bps:>5.2f} {diff_txt} {pt.sources}/3")
    return "\n<b>Global USDT Index (ref, ADR-005)</b>\n<pre>" + html.escape("\n".join(rows)) + "</pre>"


def _colab_footer() -> str:
    return f'📎 <a href="{html.escape(COLAB_NOTEBOOK_URL)}">Open in Google Colab</a>'


def build_analytics_pulse_html(
    hours: int = 4,
    db_path: Path = DEFAULT_DB_PATH,
    now_utc: datetime | None = None,
    okx_db_path: Path | None = None,
    state_path: Path | None = None,
    global_db_path: Path | None = None,
) -> str:
    """Короткий 4-часовой аналитический срез: sparkline, RNG/BE, Bybit vs OKX и Colab."""
    now = now_utc or datetime.now(timezone.utc)
    pair_stats, macro_stats, _, min_ts, max_ts = collect_window_stats(
        hours=hours, db_path=db_path, now_utc=now
    )
    resolved_okx_db = okx_db_path if okx_db_path is not None else db_path.parent / "okx_demo.db"
    okx_pairs: list[PairWindowStats] = []
    if resolved_okx_db.exists():
        okx_pairs, _, _, _, _ = collect_window_stats(
            hours=hours, db_path=resolved_okx_db, now_utc=now
        )

    cross_stats = compute_cross_exchange_stats(pair_stats, okx_pairs)
    if state_path is not None:
        save_analytics_state(
            state_path,
            mode="short",
            hours=hours,
            bybit_pairs=pair_stats,
            okx_pairs=okx_pairs,
            cross_stats=cross_stats,
            now_utc=now,
        )

    days_cnt, start_ddmm = get_collection_days(db_path=db_path, now_utc=now)
    failures_24h = count_recent_failures(hours=24)
    day_badge = f"День <b>{days_cnt}</b> (с {start_ddmm})" if days_cnt > 0 else "День <b>0</b>"
    fail_badge = f"🔴 {failures_24h}" if failures_24h > 0 else "0"

    lines: list[str] = [
        f"📈 <b>quant-mvp · Пульс аналитики ({hours}ч)</b>",
        f"Окно: <code>{now.strftime('%d.%m %H:%M UTC')}</code> · {day_badge} · Сбои (24ч): <b>{fail_badge}</b>",
    ]
    if not pair_stats:
        lines.append("\n<i>За выбранное окно данных в SQLite пока нет.</i>")
        return "\n".join(lines)

    samples = max(p.samples for p in pair_stats)
    expected = max(1, hours * 4)
    uptime_pct = min(100, round((samples / expected) * 100))
    span = f"{min_ts[11:16]}–{max_ts[11:16]} UTC" if min_ts and max_ts else "—"
    lines.append(f"Собрано: <b>{samples}</b> срезов ({span}, охват ~{uptime_pct}%)")

    min_samples = max(2, hours * 2)
    b_rows = ["PAIR     Δ%    RNG/BE  TREND"]
    for p in pair_stats:
        ratio = (p.range_pct / p.be_bybit_pct) if p.be_bybit_pct > 0 else 0.0
        _, mark = score_pair_candidate(p, is_okx=False, min_samples=min_samples)
        b_rows.append(f"{mark}{p.symbol:<7} {p.change_pct:>+5.2f}% {ratio:>4.1f}x  {p.sparkline}")
    lines.append("\n<b>Bybit EU · 1-я линия</b>\n<pre>" + html.escape("\n".join(b_rows)) + "</pre>")

    if okx_pairs:
        o_rows = ["PAIR      SPR   RNG/BE  SCORE"]
        for p in okx_pairs:
            ratio = (p.range_pct / p.be_okx_maker_pct) if p.be_okx_maker_pct > 0 else 0.0
            score, mark = score_pair_candidate(p, is_okx=True, min_samples=min_samples)
            o_rows.append(f"{mark}{p.symbol:<8} {p.avg_spread_bps:>5.1f} {ratio:>5.1f}x   {score}/5")
        lines.append(
            f"\n<b>OKX EU Demo · 2-я линия ({len(okx_pairs)} пар)</b>\n"
            "<pre>" + html.escape("\n".join(o_rows)) + "</pre>"
        )

    if cross_stats:
        lines.append(_format_cross_exchange_block(cross_stats))

    resolved_global_db = global_db_path if global_db_path is not None else db_path.parent / GLOBAL_DB_NAME
    global_block = _format_global_index_block(resolved_global_db, pair_stats)
    if global_block:
        lines.append(global_block)

    vix_price = next((m.last_price for m in macro_stats if m.ticker == "^VIX"), None)
    if vix_price is not None:
        lines.append(f"\nРежим VIX: <code>{html.escape(classify_vix_regime(vix_price))}</code> ({vix_price:.2f})")

    lines.append("\n" + _colab_footer())
    return "\n".join(lines)


def build_digest_html(
    hours: int = 12,
    db_path: Path = DEFAULT_DB_PATH,
    now_utc: datetime | None = None,
    okx_db_path: Path | None = None,
    state_path: Path | None = None,
    global_db_path: Path | None = None,
) -> str:
    """Формирует аналитический разбор и мини-ликбез в формате Telegram HTML."""
    now = now_utc or datetime.now(timezone.utc)
    pair_stats, macro_stats, wallet_sum, min_ts, max_ts = collect_window_stats(
        hours=hours, db_path=db_path, now_utc=now
    )
    resolved_okx_db = okx_db_path if okx_db_path is not None else db_path.parent / "okx_demo.db"
    okx_pairs: list[PairWindowStats] = []
    okx_min_ts = ""
    okx_max_ts = ""
    if resolved_okx_db.exists():
        okx_pairs, _, _, okx_min_ts, okx_max_ts = collect_window_stats(
            hours=hours, db_path=resolved_okx_db, now_utc=now
        )

    cross_stats = compute_cross_exchange_stats(pair_stats, okx_pairs)
    if state_path is not None:
        save_analytics_state(
            state_path,
            mode="full",
            hours=hours,
            bybit_pairs=pair_stats,
            okx_pairs=okx_pairs,
            cross_stats=cross_stats,
            now_utc=now,
        )

    session_label = "Утренний разбор" if now.hour < 13 else "Вечерний разбор"
    days_cnt, start_ddmm = get_collection_days(db_path=db_path, now_utc=now)
    failures_24h = count_recent_failures(hours=24)
    day_badge = f"День <b>{days_cnt}</b> (с {start_ddmm})" if days_cnt > 0 else "День <b>0</b>"
    fail_badge = f"🔴 {failures_24h}" if failures_24h > 0 else "0"

    lines: list[str] = [
        f"📊 <b>quant-mvp · {session_label} ({hours}ч)</b>",
        f"Окно: <code>{now.strftime('%d.%m %H:%M UTC')}</code> · {day_badge} · Сбои (24ч): <b>{fail_badge}</b>",
    ]

    if not pair_stats:
        lines.append("\n<i>За выбранный период рыночных снимков в SQLite пока нет.</i>")
        return "\n".join(lines)

    samples = max(p.samples for p in pair_stats)
    expected = max(1, hours * 4)
    uptime_pct = min(100, round((samples / expected) * 100))
    span = f"{min_ts[11:16]}–{max_ts[11:16]} UTC" if min_ts and max_ts else "—"
    lines.append(f"Собрано: <b>{samples}</b> срезов ({span}, охват ~{uptime_pct}%)")

    table_rows = ["PAIR       Δ%    RNG%   SPR   BE_B/O"]
    for p in pair_stats:
        table_rows.append(
            f"{p.symbol:<7} {p.change_pct:>+5.2f}% {p.range_pct:>5.2f}% {p.avg_spread_bps:>4.1f} {p.be_bybit_pct:.2f}/{p.be_okx_maker_pct:.2f}"
        )
    lines.append("\n<b>Рынок за окно</b>\n<pre>" + html.escape("\n".join(table_rows)) + "</pre>")

    min_samples = max(2, hours * 2)
    if okx_pairs:
        okx_samples = max(p.samples for p in okx_pairs)
        okx_span = f"{okx_min_ts[11:16]}–{okx_max_ts[11:16]} UTC" if okx_min_ts and okx_max_ts else "—"
        okx_rows = ["PAIR       Δ%     RNG%    SPR   BE_M"]
        for p in okx_pairs:
            okx_rows.append(
                f"{p.symbol:<8} {p.change_pct:>+6.2f}% {p.range_pct:>5.2f}% {p.avg_spread_bps:>5.1f}  {p.be_okx_maker_pct:.2f}"
            )
        okx_best_sp = min(okx_pairs, key=lambda x: x.avg_spread_bps)
        okx_best_rng = max(okx_pairs, key=lambda x: x.range_pct)
        okx_top = [
            f"{p.symbol}({score_pair_candidate(p, is_okx=True, min_samples=min_samples)[0]}/5)"
            for p in okx_pairs
            if score_pair_candidate(p, is_okx=True, min_samples=min_samples)[0] >= 4
        ]
        top_txt = f"\nКандидаты (≥4/5): <code>{', '.join(okx_top)}</code>" if okx_top else ""
        lines.append(
            f"\n<b>OKX EU Demo · 2-я линия ({len(okx_pairs)} пар)</b>\n"
            f"Собрано: <b>{okx_samples}</b> срезов ({okx_span})\n"
            "<pre>" + html.escape("\n".join(okx_rows)) + "</pre>\n"
            f"Мин. спред: <b>{html.escape(okx_best_sp.symbol)}</b> ({okx_best_sp.avg_spread_bps:.2f} bps) · "
            f"Макс. размах: <b>{html.escape(okx_best_rng.symbol)}</b> ({okx_best_rng.range_pct:.2f}%)"
            f"{top_txt}"
        )

    if cross_stats:
        lines.append(_format_cross_exchange_block(cross_stats))

    resolved_global_db = global_db_path if global_db_path is not None else db_path.parent / GLOBAL_DB_NAME
    global_block = _format_global_index_block(resolved_global_db, pair_stats)
    if global_block:
        lines.append(global_block)

    # Автоматические выводы по реальным цифрам.
    by_range = max(pair_stats, key=lambda x: x.range_pct)
    by_spread = min(pair_stats, key=lambda x: x.avg_spread_bps)
    beat_bybit = [p.symbol for p in pair_stats if p.range_pct >= p.be_bybit_pct]
    beat_okx = [p.symbol for p in pair_stats if p.range_pct >= p.be_okx_maker_pct]

    vix_price: float | None = None
    if macro_stats:
        m_txt: list[str] = []
        for m in macro_stats:
            if m.ticker == "^VIX":
                vix_price = m.last_price
            if m.ticker == "FNG":
                m_txt.append(f"Fear&amp;Greed <b>{m.last_price:.0f}</b>")
            elif m.samples > 1:
                m_txt.append(f"{html.escape(m.label)} <b>{m.last_price:,.2f}</b> ({m.change_pct:+.2f}%)")
            else:
                m_txt.append(f"{html.escape(m.label)} <b>{m.last_price:,.2f}</b>")
        lines.append(
            "\n<b>Макрофон</b>\n"
            + " · ".join(m_txt)
            + f"\nРежим VIX: <code>{html.escape(classify_vix_regime(vix_price))}</code>"
        )

    funding_rows = fetch_latest_funding(db_path=db_path)
    if funding_rows:
        f_txt = " · ".join(
            f"{html.escape(f.symbol.replace('USDT', ''))} <code>{f.funding_rate_pct:+.4f}%</code>"
            for f in funding_rows
        )
        lines.append(f"<b>Funding Rate</b>: {f_txt}")

    w_cnt = int(wallet_sum["count"])
    if w_cnt > 0:
        lines.append(
            f"\n<b>Tron USDT</b>: событий <b>{w_cnt}</b> · "
            f"IN <b>{wallet_sum['in_usdt']:,.0f}</b> · OUT <b>{wallet_sum['out_usdt']:,.0f}</b> USDT"
        )
    else:
        lines.append("\n<b>Tron USDT</b>: крупных переводов (&gt;=1000 USDT) за окно не зафиксировано.")

    n_cnt = int(wallet_sum.get("news_count", 0))
    if n_cnt > 0:
        n_avg = float(wallet_sum.get("news_avg", 0.0))
        n_scorer = html.escape(str(wallet_sum.get("news_scorer", "lexicon")))
        n_tone = "позитив" if n_avg >= 0.15 else ("негатив" if n_avg <= -0.15 else "нейтрально")
        recent_news = fetch_recent_news_sentiment(limit=1, db_path=db_path)
        top_news_line = ""
        if recent_news:
            top = recent_news[0]
            top_news_line = f"\n<i>{html.escape(top.source)}: {html.escape(top.title[:95])}</i>"
        lines.append(
            f"<b>Новости</b> ({n_scorer}): <b>{n_avg:+.2f}</b> ({n_tone}, N={n_cnt}){top_news_line}"
        )

    lines.append("\n<b>Выводы и ориентиры</b>")
    lines.append(
        f"• Лидер размаха: <b>{html.escape(by_range.symbol)}</b> ({by_range.range_pct:.2f}%, "
        f"{by_range.min_price:g}–{by_range.max_price:g})."
    )
    lines.append(
        f"• Минимальный спред: <b>{html.escape(by_spread.symbol)}</b> ({by_spread.avg_spread_bps:.2f} bps)."
    )
    lines.append(
        f"• Покрыли комиссию по размаху: Bybit (0.50%): "
        f"<code>{', '.join(beat_bybit) if beat_bybit else 'нет'}</code> · "
        f"OKX maker (0.20%): <code>{', '.join(beat_okx) if beat_okx else 'нет'}</code>."
    )

    if by_range.range_pct < 0.6:
        lines.append("• Гипотеза: рынок в узком флэте — на текущих комиссиях лучше оставаться в режиме наблюдения.")
    else:
        lines.append(
            "• Гипотеза: волатильность достаточна для лимитного входа на OKX EU при запасе хода &gt;= 2 × BE."
        )

    lesson_title, lesson_body = _pick_lesson(now)
    lines.append(f"\n🎓 <b>Ликбез · {html.escape(lesson_title)}</b>\n{html.escape(lesson_body)}")
    lines.append("\n" + _colab_footer())
    return "\n".join(lines)
