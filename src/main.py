"""CLI-точка входа прототипа quant-mvp (сбор данных, отчёт, Kill Switch, demo-check)."""

from __future__ import annotations

import argparse
import html
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from src.alerts import send_alert, send_document
from src.analytics import build_analytics_pulse_html, build_digest_html, resolve_digest_mode
from src.config import load_settings
from src.dashboard import DEFAULT_DASHBOARD_PATH, write_dashboard_html
from src.health import (
    DEFAULT_ANALYTICS_STATE_NAME,
    collect_system_health,
    count_recent_failures,
    format_health_line,
    get_collection_days,
)
from src.radar.funding import fetch_bybit_funding_rates
from src.radar.global_ref import GLOBAL_DB_NAME, fetch_latest_global_index
from src.radar.macro import fetch_fear_greed, fetch_macro_indices
from src.radar.market import fetch_bybit_eu_tickers
from src.radar.news import fetch_and_score_news
from src.radar.tron import fetch_tron_usdt_events, format_wallet_event
from src.storage import (
    DEFAULT_DB_PATH,
    EquitySnapshot,
    count_rows,
    fetch_latest_equity,
    fetch_latest_macro,
    fetch_latest_market_pairs,
    fetch_paper_orders,
    fetch_recent_wallet_events,
    save_equity_snapshot,
    save_funding_snapshots,
    save_macro_snapshots,
    save_market_snapshots,
    save_news_sentiment,
    save_wallet_events,
)
from src.trader.executor import compute_portfolio, submit_paper_order
from src.trader.paper import (
    DEFAULT_BYBIT_EU_FEE_RATE,
    classify_vix_regime,
    estimate_round_trip_breakeven_pct,
)
from src.trader.smoke_check import run_smoke_check

_DEFAULT_PAPER_BUDGET_USDC = 1000.0


def _ensure_utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _ensure_initial_equity(db_path: Path) -> EquitySnapshot:
    existing = fetch_latest_equity(db_path)
    if existing is not None:
        return existing
    initial = EquitySnapshot(
        ts_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        equity_usdc=_DEFAULT_PAPER_BUDGET_USDC,
        daily_start_usdc=_DEFAULT_PAPER_BUDGET_USDC,
        peak_equity_usdc=_DEFAULT_PAPER_BUDGET_USDC,
        note="initial paper budget (ADR-001)",
    )
    save_equity_snapshot(initial, db_path)
    return initial


def build_report(db_path: Path = DEFAULT_DB_PATH) -> str:
    """Формирует текстовую сводку по последним снимкам из SQLite."""
    pairs = fetch_latest_market_pairs(db_path)
    macros = fetch_latest_macro(db_path)
    _ensure_initial_equity(db_path)
    portfolio = compute_portfolio(db_path=db_path)
    ks = portfolio.kill_switch
    counts = count_rows(db_path)

    lines: list[str] = [
        "=== quant-mvp snapshot ===",
        f"DB: {db_path}",
    ]

    lines.append("\n[Crypto Spot — Bybit EU Public]")
    if not pairs:
        lines.append("  (нет данных — запусти collect)")
    for symbol, (latest, prev) in pairs.items():
        delta_str = ""
        if prev is not None and prev.last_price > 0:
            delta_pct = ((latest.last_price - prev.last_price) / prev.last_price) * 100.0
            delta_str = f" | d={delta_pct:+.3f}%"
        breakeven = estimate_round_trip_breakeven_pct(
            latest.spread_bps, DEFAULT_BYBIT_EU_FEE_RATE
        )
        lines.append(
            f"  {symbol:<8} {latest.last_price:>10.2f} "
            f"| 24h={latest.change_24h_pct:+.2f}% "
            f"| spread={latest.spread_bps:.2f} bps "
            f"| breakeven={breakeven:.3f}%{delta_str}"
        )

    lines.append("\n[Macro Indices]")
    vix_price: float | None = None
    if not macros:
        lines.append("  (нет данных)")
    for item in macros:
        if item.ticker == "^VIX":
            vix_price = item.price
        chg = f"{item.change_pct:+.2f}%" if item.change_pct is not None else "n/a"
        lines.append(f"  {item.label:<8} {item.price:>10.2f} | day={chg} | ts={item.ts_utc}")
    lines.append(f"  VIX regime: {classify_vix_regime(vix_price)}")

    lines.append("\n[Tron USDT Radar]")
    wallet_events = fetch_recent_wallet_events(limit=5, db_path=db_path)
    if not wallet_events:
        lines.append("  (нет данных — запусти wallets или collect --wallets)")
    for ev in wallet_events:
        lines.append(f"  {format_wallet_event(ev)}")

    lines.append("\n[Risk & Kill Switch]")
    status_label = "TRIGGERED" if ks.triggered else "OK"
    lines.append(
        f"  Equity: {portfolio.equity_usdc:.2f} USDC (cash={portfolio.cash_usdc:.2f}, fees={portfolio.total_fees_usdc:.4f}) "
        f"| day_dd={ks.daily_drawdown_pct:.2f}% "
        f"| total_dd={ks.total_drawdown_pct:.2f}% "
        f"| status={status_label}"
    )
    if portfolio.positions:
        pos_str = ", ".join(f"{sym}={qty:g}" for sym, qty in sorted(portfolio.positions.items()))
        lines.append(f"  Positions: {pos_str}")
    if ks.reasons:
        lines.append(f"  Reasons: {', '.join(ks.reasons)}")

    lines.append(
        f"\n[SQLite rows] market={counts['market_snapshots']} "
        f"macro={counts['macro_snapshots']} "
        f"wallets={counts['wallet_events']} "
        f"equity={counts['equity_snapshots']} "
        f"paper_orders={counts['paper_orders']}"
    )
    return "\n".join(lines)


def _vix_badge(vix_price: float | None) -> str:
    if vix_price is None:
        return "⚪ VIX n/a"
    if vix_price < 18.0:
        return "🟢 calm"
    if vix_price < 25.0:
        return "🟡 elevated"
    return "🔴 stress"


def _fmt_wallet_tg(ev: object) -> str:
    # ev — WalletEvent
    arrow = "↓ IN" if ev.direction == "in" else "↑ OUT"  # type: ignore[attr-defined]
    short_addr = f"{ev.wallet[:6]}…{ev.wallet[-4:]}"  # type: ignore[attr-defined]
    short_tx = html.escape(ev.tx_id[:8])  # type: ignore[attr-defined]
    url = f"https://tronscan.org/#/transaction/{html.escape(ev.tx_id)}"  # type: ignore[attr-defined]
    ts_short = html.escape(ev.ts_utc[5:16].replace("T", " "))  # type: ignore[attr-defined]
    return (
        f"• {arrow} <b>{ev.amount_usdt:,.0f} USDT</b> · "  # type: ignore[attr-defined]
        f"<code>{html.escape(short_addr)}</code> · "
        f'<a href="{url}">{short_tx}</a> · {ts_short} UTC'
    )


def build_telegram_report(
    db_path: Path = DEFAULT_DB_PATH,
    okx_db_path: Path | None = None,
    global_db_path: Path | None = None,
) -> str:
    """Формирует компактную HTML-сводку для Telegram с таблицей, сигналом и ссылками."""
    pairs = fetch_latest_market_pairs(db_path)
    macros = fetch_latest_macro(db_path)
    _ensure_initial_equity(db_path)
    portfolio = compute_portfolio(db_path=db_path)
    ks = portfolio.kill_switch
    counts = count_rows(db_path)

    vix_price: float | None = None
    for item in macros:
        if item.ticker == "^VIX":
            vix_price = item.price

    ks_badge = "🛑 STOP" if ks.triggered else "✅ OK"
    now_hm = datetime.now(timezone.utc).strftime("%d.%m %H:%M UTC")
    days_cnt, start_ddmm = get_collection_days(db_path=db_path)
    failures_24h = count_recent_failures(hours=24)
    day_badge = f"День <b>{days_cnt}</b> (с {start_ddmm})" if days_cnt > 0 else "День <b>0</b>"
    health_line = format_health_line(
        collect_system_health(
            db_path=db_path,
            okx_db_path=okx_db_path,
            global_db_path=global_db_path,
        )
    )
    parts: list[str] = [
        f"<b>quant-mvp</b> · {now_hm} · {day_badge} · Сбои (24ч): <b>{failures_24h}</b>",
        f"Рынок: {_vix_badge(vix_price)} · Риск: {ks_badge}",
        html.escape(health_line),
    ]

    # Таблица spot-пар и проверка порога безубыточности.
    signals: list[str] = []
    if pairs:
        table_lines = ["PAIR       PRICE      Δ     24h    BE"]
        for symbol, (latest, prev) in pairs.items():
            delta_pct = 0.0
            has_delta = prev is not None and prev.last_price > 0
            if has_delta and prev is not None:
                delta_pct = ((latest.last_price - prev.last_price) / prev.last_price) * 100.0
            breakeven = estimate_round_trip_breakeven_pct(
                latest.spread_bps, DEFAULT_BYBIT_EU_FEE_RATE
            )
            if has_delta and abs(delta_pct) >= breakeven:
                signals.append(f"⚡ <b>{html.escape(symbol)}</b> {delta_pct:+.2f}% ≥ BE {breakeven:.2f}%")
            d_txt = f"{delta_pct:+.2f}%" if has_delta else "—"
            price_txt = f"{latest.last_price:>8.2f}" if latest.last_price >= 100 else f"{latest.last_price:>8.3f}"
            table_lines.append(
                f"{symbol:<7} {price_txt} {d_txt:>6} {latest.change_24h_pct:>+6.2f}% {breakeven:>4.2f}%"
            )
        parts.append("\n<b>Spot · Bybit EU</b>\n<pre>" + html.escape("\n".join(table_lines)) + "</pre>")
        if signals:
            parts.append("Сигнал: " + " · ".join(signals))
        else:
            parts.append("<i>Движение ниже порога комиссии (~0.50%).</i>")
    else:
        parts.append("\n<b>Spot · Bybit EU</b>\n<i>Нет данных.</i>")

    resolved_okx_db = okx_db_path if okx_db_path is not None else db_path.parent / "okx_demo.db"
    if resolved_okx_db.exists():
        okx_pairs = fetch_latest_market_pairs(resolved_okx_db)
        if okx_pairs:
            okx_lines = ["PAIR       PRICE      Δ     SPR   24h"]
            for symbol, (latest, prev) in okx_pairs.items():
                has_delta = prev is not None and prev.last_price > 0
                delta_pct = (
                    ((latest.last_price - prev.last_price) / prev.last_price) * 100.0
                    if has_delta and prev is not None
                    else 0.0
                )
                d_txt = f"{delta_pct:+.2f}%" if has_delta else "—"
                if latest.last_price >= 100:
                    p_txt = f"{latest.last_price:>8.2f}"
                elif latest.last_price >= 1:
                    p_txt = f"{latest.last_price:>8.3f}"
                else:
                    p_txt = f"{latest.last_price:>8.4f}"
                okx_lines.append(
                    f"{symbol:<8} {p_txt} {d_txt:>6} {latest.spread_bps:>5.1f} {latest.change_24h_pct:>+5.2f}%"
                )
            parts.append("\n<b>Spot · OKX EU Demo</b>\n<pre>" + html.escape("\n".join(okx_lines)) + "</pre>")

    resolved_global_db = (
        global_db_path if global_db_path is not None else db_path.parent / GLOBAL_DB_NAME
    )
    if resolved_global_db.exists():
        g_points = fetch_latest_global_index(resolved_global_db)
        if g_points:
            g_lines = ["PAIR       INDEX     SPR   vsEU   SRC"]
            for pt in g_points:
                eu_sym = pt.symbol.replace("USDT", "USDC")
                eu_entry = pairs.get(eu_sym)
                if eu_entry is not None and pt.index_price > 0:
                    eu_bps = (eu_entry[0].last_price - pt.index_price) / pt.index_price * 10_000.0
                    diff_txt = f"{eu_bps:>+5.0f}b"
                else:
                    diff_txt = "   —  "
                p_txt = (
                    f"{pt.index_price:>8.2f}"
                    if pt.index_price >= 100
                    else (f"{pt.index_price:>8.3f}" if pt.index_price >= 1 else f"{pt.index_price:>8.4f}")
                )
                g_lines.append(
                    f"{pt.symbol:<8} {p_txt} {pt.avg_spread_bps:>5.2f} {diff_txt} {pt.sources}/3"
                )
            parts.append(
                "\n<b>Global USDT Index (ref, ADR-005)</b>\n"
                "<pre>" + html.escape("\n".join(g_lines)) + "</pre>"
            )

    if macros:
        macro_items: list[str] = []
        for item in macros:
            chg = f" ({item.change_pct:+.2f}%)" if item.change_pct is not None else ""
            macro_items.append(f"{html.escape(item.label)}: <b>{item.price:,.2f}</b>{chg}")
        parts.append("\n<b>Макро</b>\n" + " · ".join(macro_items))

    wallet_events = fetch_recent_wallet_events(limit=3, db_path=db_path)
    if wallet_events:
        parts.append("\n<b>Tron USDT</b>\n" + "\n".join(_fmt_wallet_tg(ev) for ev in wallet_events))

    pos_part = ""
    if portfolio.positions:
        pos_str = ", ".join(f"{html.escape(s)}={q:g}" for s, q in sorted(portfolio.positions.items()))
        pos_part = f"\nПозиции: <code>{pos_str}</code>"
    reason_part = ""
    if ks.reasons:
        reason_part = "\nПричина: " + html.escape("; ".join(ks.reasons))

    parts.append(
        "\n<b>Риск · Paper</b>\n"
        f"Equity: <b>{portfolio.equity_usdc:.2f} USDC</b> "
        f"(кэш {portfolio.cash_usdc:.2f}, ком. {portfolio.total_fees_usdc:.2f})\n"
        f"Просадка: день <code>{ks.daily_drawdown_pct:.2f}%</code> · общая <code>{ks.total_drawdown_pct:.2f}%</code>"
        f"{pos_part}{reason_part}"
    )

    parts.append(
        f"\n<code>SQLite: m={counts['market_snapshots']} · i={counts['macro_snapshots']} "
        f"· w={counts['wallet_events']} · o={counts['paper_orders']}</code>"
    )
    return "\n".join(parts)


def run_wallets(db_path: Path = DEFAULT_DB_PATH, notify: bool = False) -> int:
    """Собирает переводы USDT TRC-20 с дедупликацией в SQLite."""
    settings = load_settings()
    events, errors = fetch_tron_usdt_events(
        wallets=settings.tron_wallets,
        min_amount_usdt=settings.tron_min_amount_usdt,
        api_key=settings.trongrid_api_key,
    )
    inserted = save_wallet_events(events, db_path)
    print(
        f"Wallets scanned={len(settings.tron_wallets)} "
        f"matched={len(events)} new={len(inserted)} "
        f"(min={settings.tron_min_amount_usdt:.2f} USDT)"
    )
    for err in errors:
        print(f"  [warn] tron: {err}")
    for ev in inserted[:10]:
        line = format_wallet_event(ev)
        print(f"  NEW {line}")
        if notify:
            send_alert(f"<b>USDT Whale Radar</b>\n{_fmt_wallet_tg(ev)}", settings, parse_mode="HTML")
    return 0


def run_news(db_path: Path = DEFAULT_DB_PATH, notify: bool = False) -> int:
    """Собирает RSS-заголовки и оценивает их тональность (Gemini API / FinBERT / словарь)."""
    settings = load_settings()
    items, errors = fetch_and_score_news(
        hf_token=settings.hf_token,
        gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model,
    )
    inserted = save_news_sentiment(items, db_path)
    for err in errors:
        print(f"  [warn] news: {err}")
    if not items:
        print("News: no headlines fetched.")
        return 0
    avg = sum(i.signed_score for i in items) / len(items)
    scorer = items[0].scorer
    print(f"News scored={len(items)} new={inserted} scorer={scorer} avg={avg:+.3f}")
    for item in items[:5]:
        print(f"  [{item.label:<8}] {item.signed_score:+.3f} | {item.source}: {item.title}")
    if notify:
        tone = "позитив" if avg >= 0.15 else ("негатив" if avg <= -0.15 else "нейтрально")
        send_alert(
            f"<b>Новости ({html.escape(scorer)})</b>: <b>{avg:+.2f}</b> ({tone}, N={len(items)})",
            settings,
            parse_mode="HTML",
        )
    return 0


def run_collect(
    db_path: Path = DEFAULT_DB_PATH,
    notify: bool = False,
    with_wallets: bool = False,
    prices_only: bool = False,
    macro_only: bool = False,
) -> int:
    """Собирает срез рынка, Funding Rate и/или макроиндексов в SQLite."""
    saved_market = 0
    saved_funding = 0
    saved_macro = 0

    if not macro_only:
        market_rows = fetch_bybit_eu_tickers()
        saved_market = save_market_snapshots(market_rows, db_path)
        funding_rows, funding_err = fetch_bybit_funding_rates()
        saved_funding = save_funding_snapshots(funding_rows, db_path)
        if funding_err:
            print(f"  [warn] funding: {funding_err}")

    if not prices_only:
        macro_rows, macro_errors = fetch_macro_indices()
        fng_row, fng_err = fetch_fear_greed()
        if fng_row is not None:
            macro_rows.append(fng_row)
        saved_macro = save_macro_snapshots(macro_rows, db_path)
        for err in macro_errors:
            print(f"  [warn] macro: {err}")
        if fng_err:
            print(f"  [warn] {fng_err}")

    print(f"Collected: market={saved_market} funding={saved_funding} macro={saved_macro}")

    if with_wallets and not prices_only and not macro_only:
        run_wallets(db_path=db_path, notify=notify)

    if not prices_only and not macro_only:
        print(build_report(db_path))

    if notify:
        settings = load_settings()
        send_alert(build_telegram_report(db_path), settings, parse_mode="HTML")
    return 0


def run_watch(
    interval_sec: int,
    cycles: int,
    db_path: Path = DEFAULT_DB_PATH,
    notify: bool = False,
    with_wallets: bool = False,
) -> int:
    """Периодически собирает данные; cycles=0 означает бесконечный цикл до Ctrl+C."""
    if interval_sec < 5:
        raise ValueError("interval должен быть >= 5 секунд.")
    iteration = 0
    try:
        while cycles == 0 or iteration < cycles:
            iteration += 1
            print(f"\n--- Cycle {iteration} ({datetime.now(timezone.utc).isoformat(timespec='seconds')}) ---")
            run_collect(db_path=db_path, notify=notify, with_wallets=with_wallets)
            if cycles == 0 or iteration < cycles:
                time.sleep(interval_sec)
    except KeyboardInterrupt:
        print("\nStopped by user.")
    return 0


def run_alert_failure(unit: str, details: str = "") -> int:
    """Отправляет уведомление о падении systemd-юнита (Telegram или stdout)."""
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    plain = f"[ALERT] systemd unit failed: {unit} ({ts})"
    tg_text = (
        f"🚨 <b>systemd failure</b>\n"
        f"Юнит: <code>{html.escape(unit)}</code>\n"
        f"Время: <code>{html.escape(ts)}</code>"
    )
    if details.strip():
        plain += f"\n{details.strip()}"
        tg_text += f"\n<code>{html.escape(details.strip())}</code>"
    print(plain)
    send_alert(tg_text, load_settings(), parse_mode="HTML")
    return 0


def run_paper_order(
    symbol: str,
    side: str,
    qty: float,
    db_path: Path = DEFAULT_DB_PATH,
    notify: bool = False,
) -> int:
    """Выполняет симулированный spot-ордер в SQLite по реальному bid/ask."""
    order = submit_paper_order(symbol=symbol, side=side, qty=qty, db_path=db_path)
    summary = (
        f"[paper:{order.status}] {order.side.upper()} {order.qty:g} {order.symbol} "
        f"@ {order.effective_price:.2f} (signal={order.signal_price:.2f}, fee={order.fee_usdc:.4f} USDC)"
    )
    if order.reason:
        summary += f" | {order.reason}"
    print(summary)
    if notify and order.status == "BLOCKED_KILL_SWITCH":
        send_alert(f"Kill Switch Alert\n{summary}", load_settings())
    return 0 if order.status == "FILLED" else 2


def run_paper_status(db_path: Path = DEFAULT_DB_PATH) -> int:
    """Показывает состояние paper-портфеля и последние ордера."""
    _ensure_initial_equity(db_path)
    portfolio = compute_portfolio(db_path=db_path)
    ks = portfolio.kill_switch
    print(
        f"Cash: {portfolio.cash_usdc:.2f} USDC | Equity: {portfolio.equity_usdc:.2f} USDC "
        f"| Fees paid: {portfolio.total_fees_usdc:.4f} USDC"
    )
    print(
        f"Drawdown: day={ks.daily_drawdown_pct:.2f}% total={ks.total_drawdown_pct:.2f}% "
        f"| Kill Switch: {'TRIGGERED' if ks.triggered else 'OK'}"
    )
    print(
        f"Orders: filled={portfolio.filled_count} blocked={portfolio.blocked_count} "
        f"| Positions: {portfolio.positions or '{}'}"
    )
    for order in fetch_paper_orders(limit=5, db_path=db_path):
        print(
            f"  {order.ts_utc} | {order.status:<25} | {order.side.upper():<4} "
            f"{order.qty:g} {order.symbol} @ {order.effective_price:.2f} (fee={order.fee_usdc:.4f})"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="quant-mvp", description="Прототип радара и риск-модуля.")
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Путь к SQLite-базе (по умолчанию {DEFAULT_DB_PATH}).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="Один прогон сбора данных в SQLite и вывод сводки.")
    p_collect.add_argument("--wallets", action="store_true", help="Также опросить Tron/USDT кошельки.")
    p_collect.add_argument("--prices-only", action="store_true", help="Только котировки и Funding Rate (быстрый 5-мин цикл).")
    p_collect.add_argument("--macro-only", action="store_true", help="Только макроиндексы и Fear & Greed.")
    p_collect.add_argument("--notify", action="store_true", help="Отправить отчёт в Telegram (если настроен .env).")

    p_wallets = sub.add_parser("wallets", help="Опросить Tron/USDT кошельки и сохранить новые события.")
    p_wallets.add_argument("--notify", action="store_true", help="Отправить новые переводы в Telegram.")

    p_news = sub.add_parser("news", help="Оценить свежие RSS-новости (FinBERT API или fallback-словарь).")
    p_news.add_argument("--notify", action="store_true", help="Отправить сводку по новостям в Telegram.")

    p_watch = sub.add_parser("watch", help="Циклический сбор данных.")
    p_watch.add_argument("--interval", type=int, default=60, help="Интервал в секундах (>= 5).")
    p_watch.add_argument("--cycles", type=int, default=0, help="Число циклов (0 = до Ctrl+C).")
    p_watch.add_argument("--wallets", action="store_true", help="Также опрашивать Tron/USDT кошельки.")
    p_watch.add_argument("--notify", action="store_true", help="Отправлять сводку в Telegram.")

    p_fail = sub.add_parser("alert-failure", help="Отправить алерт о падении systemd-юнита.")
    p_fail.add_argument("unit", help="Имя упавшего юнита (например quant-mvp-collect.service).")
    p_fail.add_argument("--details", default="", help="Дополнительный текст ошибки.")

    p_report = sub.add_parser("report", help="Показать отчёт по последним записям SQLite.")
    p_report.add_argument("--notify", action="store_true", help="Отправить HTML-сводку в Telegram.")

    p_digest = sub.add_parser("digest", help="Сводный разбор за окно и мини-ликбез.")
    p_digest.add_argument("--hours", type=int, default=None, help="Глубина выборки в часах (>= 1).")
    p_digest.add_argument(
        "--mode",
        choices=("auto", "short", "full"),
        default="full",
        help="Режим: full (12ч + ликбез), short (4ч пульс), auto (full в 07/19 UTC, short иначе).",
    )
    p_digest.add_argument("--news", action="store_true", help="Обновить сентимент новостей перед разбором.")
    p_digest.add_argument("--notify", action="store_true", help="Отправить разбор в Telegram.")

    p_dash = sub.add_parser("dashboard", help="Сгенерировать HTML-дашборд в стиле Google Stitch.")
    p_dash.add_argument("--hours", type=int, default=12, help="Глубина выборки в часах (>= 1).")
    p_dash.add_argument("--out", type=Path, default=None, help="Путь к HTML-файлу (по умолчанию data/dashboard.html).")
    p_dash.add_argument("--notify", action="store_true", help="Отправить dashboard.html файлом в Telegram.")

    sub.add_parser("demo-check", help="Read-only проверка подключения к Bybit EU Demo.")

    p_pbuy = sub.add_parser("paper-buy", help="Симулированная покупка по ask из SQLite.")
    p_pbuy.add_argument("symbol", help="Пара, например BTCUSDC.")
    p_pbuy.add_argument("qty", type=float, help="Объём базового актива.")
    p_pbuy.add_argument("--notify", action="store_true", help="Отправить алерт при срабатывании Kill Switch.")

    p_psell = sub.add_parser("paper-sell", help="Симулированная продажа по bid из SQLite.")
    p_psell.add_argument("symbol", help="Пара, например BTCUSDC.")
    p_psell.add_argument("qty", type=float, help="Объём базового актива.")
    p_psell.add_argument("--notify", action="store_true", help="Отправить алерт при срабатывании Kill Switch.")

    sub.add_parser("paper-status", help="Показать состояние paper-портфеля и последние ордера.")
    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_stdout()
    args = build_parser().parse_args(argv)
    if args.command == "collect":
        return run_collect(
            db_path=args.db,
            notify=args.notify,
            with_wallets=args.wallets,
            prices_only=args.prices_only,
            macro_only=args.macro_only,
        )
    if args.command == "wallets":
        return run_wallets(db_path=args.db, notify=args.notify)
    if args.command == "news":
        return run_news(db_path=args.db, notify=args.notify)
    if args.command == "watch":
        return run_watch(
            interval_sec=args.interval,
            cycles=args.cycles,
            db_path=args.db,
            notify=args.notify,
            with_wallets=args.wallets,
        )
    if args.command == "alert-failure":
        return run_alert_failure(unit=args.unit, details=args.details)
    if args.command == "report":
        print(build_report(db_path=args.db))
        if args.notify:
            send_alert(build_telegram_report(db_path=args.db), load_settings(), parse_mode="HTML")
        return 0
    if args.command == "dashboard":
        out_path = args.out if args.out is not None else args.db.parent / DEFAULT_DASHBOARD_PATH.name
        saved = write_dashboard_html(out_path=out_path, hours=max(1, args.hours), db_path=args.db)
        print(f"Dashboard saved: {saved}")
        if args.notify:
            send_document(
                saved,
                load_settings(),
                caption=f"quant-mvp dashboard ({max(1, args.hours)}h)",
            )
        return 0
    if args.command == "digest":
        if args.news:
            run_news(db_path=args.db, notify=False)
        resolved_mode, default_hours = resolve_digest_mode(args.mode)
        hours = max(1, args.hours if args.hours is not None else default_hours)
        state_path = args.db.parent / DEFAULT_ANALYTICS_STATE_NAME
        if resolved_mode == "short":
            digest_html = build_analytics_pulse_html(
                hours=hours,
                db_path=args.db,
                state_path=state_path,
            )
        else:
            digest_html = build_digest_html(
                hours=hours,
                db_path=args.db,
                state_path=state_path,
            )
        dash_path = write_dashboard_html(
            out_path=args.db.parent / DEFAULT_DASHBOARD_PATH.name,
            hours=12,
            db_path=args.db,
        )
        print(digest_html)
        if args.notify:
            settings = load_settings()
            send_alert(digest_html, settings, parse_mode="HTML")
            if resolved_mode == "full":
                send_document(
                    dash_path,
                    settings,
                    caption="quant-mvp · Живой дашборд (12ч, открывается без интернета)",
                )
        return 0
    if args.command == "demo-check":
        return run_smoke_check()
    if args.command == "paper-buy":
        return run_paper_order(args.symbol, "buy", args.qty, db_path=args.db, notify=args.notify)
    if args.command == "paper-sell":
        return run_paper_order(args.symbol, "sell", args.qty, db_path=args.db, notify=args.notify)
    if args.command == "paper-status":
        return run_paper_status(db_path=args.db)
    raise ValueError(f"Unknown command: {args.command!r}")


if __name__ == "__main__":
    raise SystemExit(main())
