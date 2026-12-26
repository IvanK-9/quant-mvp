"""Генератор автономного HTML-дашборда quant-mvp в стиле Google Stitch.

Без внешних JS-зависимостей (no Tailwind CDN, no inline JS):
- компактный встроенный CSS с CSS-переменными и адаптивной 12-колоночной сеткой;
- нативный <details>/<summary> для раскрывающегося блока «Ликбез»;
- встроенные SVG-спарклайны и экранирование всех строк через html.escape().
"""

from __future__ import annotations

import html
from datetime import datetime, timezone
from pathlib import Path

from src.analytics import (
    COLAB_NOTEBOOK_URL,
    PairWindowStats,
    _pick_lesson,
    collect_window_stats,
    score_pair_candidate,
)
from src.health import collect_system_health
from src.radar.global_ref import GLOBAL_DB_NAME, fetch_latest_global_index
from src.storage import (
    DEFAULT_DB_PATH,
    _connect,
    fetch_latest_macro,
    fetch_recent_wallet_events,
)
from src.trader.executor import compute_portfolio
from src.trader.paper import classify_vix_regime

DEFAULT_DASHBOARD_PATH: Path = DEFAULT_DB_PATH.parent / "dashboard.html"

_CSS = """
:root {
  color-scheme: dark;
  --bg: #0B0E14;
  --surface: #121722;
  --surface-el: #171D2B;
  --outline: #1E2636;
  --text: #F1F5F9;
  --muted: #8B97AD;
  --accent: #22D3EE;
  --accent-bg: #00363E;
  --accent-fg: #A2EEFF;
  --pos: #10B981;
  --pos-bg: #003824;
  --pos-fg: #6FFBBE;
  --warn: #F59E0B;
  --warn-bg: #472A00;
  --warn-fg: #FFDDB8;
  --neg: #F43F5E;
  --neg-bg: #40000D;
  --neg-fg: #FFB2B7;
  --radius-lg: 16px;
  --radius-md: 12px;
  --radius-sm: 6px;
  --font-sans: "Instrument Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --font-display: "Alata", "Instrument Sans", -apple-system, BlinkMacSystemFont, sans-serif;
  --font-mono: "Spline Sans Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, monospace;
}
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: var(--font-sans); -webkit-font-smoothing: antialiased; }
a { color: inherit; text-decoration: none; }
.wrap { width: 100%; max-width: 1280px; margin: 0 auto; padding: 20px 16px; display: flex; flex-direction: column; gap: 16px; }
@media (min-width: 768px) { .wrap { padding: 24px; gap: 20px; } }
@media (min-width: 1024px) { .wrap { padding: 32px; } }

.header { background: rgba(18,23,34,0.92); border: 1px solid var(--outline); border-radius: var(--radius-lg); padding: 16px 20px; display: flex; flex-direction: column; gap: 12px; }
.header-top { display: flex; flex-direction: column; gap: 12px; }
@media (min-width: 1024px) { .header-top { flex-direction: row; align-items: center; justify-content: space-between; } }
.brand-row { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.dot { width: 10px; height: 10px; border-radius: 999px; background: var(--pos); flex-shrink: 0; }
.dot-sm { width: 6px; height: 6px; border-radius: 999px; flex-shrink: 0; }
.dot-pos { background: var(--pos); } .dot-warn { background: var(--warn); } .dot-neg { background: var(--neg); }
h1 { margin: 0; font-family: var(--font-display); font-size: 24px; line-height: 28px; font-weight: 400; letter-spacing: -0.02em; }
h2 { margin: 0; font-size: 15px; line-height: 20px; font-weight: 600; color: var(--text); }
.chips { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.chips-border { padding-top: 12px; border-top: 1px solid var(--outline); }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px; background: var(--surface-el); border: 1px solid var(--outline); font-size: 12px; line-height: 16px; color: var(--text); font-weight: 500; }
.chip-accent { background: var(--accent-bg); border-color: rgba(34,211,238,0.35); color: var(--accent-fg); }
.chip-link { background: rgba(0,54,62,0.65); border-color: rgba(34,211,238,0.4); color: var(--accent); transition: background 120ms ease-out; }
.chip-link:hover { background: var(--accent-bg); }
.mono { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.muted { color: var(--muted); }
.pos { color: var(--pos); } .neg { color: var(--neg); } .accent { color: var(--accent); } .warn { color: var(--warn); }
.badge { display: inline-flex; align-items: center; padding: 3px 8px; border-radius: 999px; font-family: var(--font-mono); font-size: 11px; line-height: 14px; font-weight: 500; font-variant-numeric: tabular-nums; }
.badge-sq { border-radius: var(--radius-sm); }
.badge-pos { background: var(--pos-bg); color: var(--pos-fg); }
.badge-warn { background: var(--warn-bg); color: var(--warn-fg); }
.badge-neg { background: var(--neg-bg); color: var(--neg-fg); }
.badge-accent { background: var(--accent-bg); color: var(--accent-fg); }

.grid { display: grid; grid-template-columns: 1fr; gap: 16px; align-items: stretch; }
@media (min-width: 1024px) {
  .grid { grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 20px; }
  .col-5 { grid-column: span 5; }
  .col-6 { grid-column: span 6; }
  .col-7 { grid-column: span 7; }
}
.subgrid-2 { display: grid; grid-template-columns: 1fr; gap: 16px; }
@media (min-width: 640px) { .subgrid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }

.card { background: var(--surface); border: 1px solid var(--outline); border-radius: var(--radius-lg); padding: 20px; display: flex; flex-direction: column; gap: 14px; height: 100%; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.card-title { display: inline-flex; align-items: center; gap: 8px; }
.card-sub { font-size: 12px; color: var(--muted); }
.card-accent { border-left: 4px solid var(--accent); }

.rows { display: flex; flex-direction: column; flex: 1; justify-content: space-between; }
.row { padding: 10px 0; border-top: 1px solid var(--outline); display: flex; flex-direction: column; gap: 4px; }
.row:first-child { border-top: 0; padding-top: 0; }
.row:last-child { padding-bottom: 0; }
.row-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.row-left, .row-right { display: inline-flex; align-items: center; gap: 10px; }
.row-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: var(--muted); }

.okx-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; align-content: start; }
@media (min-width: 1200px) { .okx-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.okx-tile { background: var(--surface-el); border: 1px solid var(--outline); border-radius: var(--radius-md); padding: 10px; display: flex; flex-direction: column; gap: 8px; }
.okx-line { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12px; }

.global-row { padding: 9px 0; border-top: 1px solid var(--outline); display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; flex-wrap: wrap; }
.global-row:first-child { border-top: 0; padding-top: 0; }
.global-row:last-child { padding-bottom: 0; }

.kv-list { display: flex; flex-direction: column; gap: 10px; }
.kv { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; font-size: 13px; }
.bar-wrap { display: flex; flex-direction: column; gap: 5px; }
.bar-track { width: 100%; height: 8px; border-radius: 999px; background: var(--surface-el); overflow: hidden; }
.bar-fill { height: 100%; border-radius: 999px; background: var(--pos); }
.bar-fill-neg { background: var(--neg); }

.wallet-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 8px 0; border-top: 1px solid var(--outline); }
.wallet-row:first-of-type { border-top: 0; padding-top: 0; }
.wallet-left { display: flex; align-items: center; gap: 10px; }
.wallet-amt { font-size: 13px; font-weight: 600; }
.btn-ext { display: inline-flex; align-items: center; padding: 5px 10px; border-radius: var(--radius-sm); background: var(--surface-el); border: 1px solid var(--outline); color: var(--accent); font-size: 12px; font-weight: 500; }
.btn-ext:hover { border-color: var(--accent); }

details.lesson summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 15px; font-weight: 600; color: var(--text); }
details.lesson summary::-webkit-details-marker { display: none; }
details.lesson summary::after { content: "▾"; color: var(--muted); font-size: 14px; transition: transform 150ms ease; }
details.lesson[open] summary::after { transform: rotate(180deg); }
details.lesson p { margin: 10px 0 0 0; font-size: 13px; line-height: 1.55; color: var(--muted); }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
"""


def _fetch_recent_prices(db_path: Path, symbol: str, limit: int = 12) -> list[float]:
    if not db_path.exists():
        return []
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT last_price FROM (
                SELECT id, last_price
                FROM market_snapshots
                WHERE symbol = ?
                ORDER BY id DESC
                LIMIT ?
            ) ORDER BY id ASC
            """,
            (symbol, limit),
        ).fetchall()
    return [float(r["last_price"]) for r in rows]


def _svg_sparkline(values: list[float], positive: bool, width: int = 64, height: int = 18) -> str:
    stroke = "#10B981" if positive else "#F43F5E"
    if len(values) < 2:
        mid = height / 2.0
        return (
            f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" aria-hidden="true">'
            f'<line x1="1" y1="{mid:.1f}" x2="{width - 1}" y2="{mid:.1f}" stroke="#8B97AD" stroke-width="1.5" stroke-linecap="round"/></svg>'
        )
    lo, hi = min(values), max(values)
    span = hi - lo
    pad = 2.0
    step_x = (width - 2 * pad) / (len(values) - 1)
    pts: list[str] = []
    for i, v in enumerate(values):
        x = pad + i * step_x
        y = (height / 2.0) if span <= 0 else (height - pad - ((v - lo) / span) * (height - 2 * pad))
        pts.append(f"{x:.1f},{y:.1f}")
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" aria-hidden="true">'
        f'<polyline points="{" ".join(pts)}" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def _fmt_price(price: float) -> str:
    if price >= 1000:
        return f"{price:,.0f}" if price >= 10000 else f"{price:,.2f}"
    if price >= 1:
        return f"{price:,.2f}"
    return f"{price:.4f}"


def _spread_badge_cls(spread_bps: float) -> str:
    if spread_bps < 5.0:
        return "badge badge-sq badge-pos"
    if spread_bps <= 25.0:
        return "badge badge-sq badge-warn"
    return "badge badge-neg"


def _render_bybit_rows(pair_stats: list[PairWindowStats], db_path: Path) -> str:
    if not pair_stats:
        return '<p class="card-sub">Данных Bybit EU за окно пока нет.</p>'
    best_spread_sym = min(pair_stats, key=lambda x: x.avg_spread_bps).symbol
    top_range_sym = max(pair_stats, key=lambda x: x.range_pct).symbol
    chunks: list[str] = []
    for p in pair_stats:
        prices = _fetch_recent_prices(db_path, p.symbol, limit=12)
        svg = _svg_sparkline(prices, positive=(p.change_pct >= 0))
        chg_cls = "pos" if p.change_pct >= 0 else "neg"
        spr_cls = "pos" if p.symbol == best_spread_sym else ""
        rng_cls = "accent" if p.symbol == top_range_sym else ""
        chunks.append(
            f'<div class="row">'
            f'<div class="row-top">'
            f'<div class="row-left"><span class="mono fs-13">{html.escape(p.symbol)}</span>{svg}</div>'
            f'<div class="row-right"><span class="mono fs-13">{_fmt_price(p.last_price)}</span>'
            f'<span class="mono fs-12 {chg_cls}">{p.change_pct:+.2f}%</span></div>'
            f'</div>'
            f'<div class="row-meta mono">'
            f'<span class="{rng_cls}">RNG {p.range_pct:.2f}%</span>'
            f'<span class="{spr_cls}">SPR {p.avg_spread_bps:.1f} bps</span>'
            f'<span>BE {p.be_bybit_pct:.2f}%</span>'
            f'</div></div>'
        )
    return "\n".join(chunks)


def _render_okx_grid(okx_pairs: list[PairWindowStats], min_samples: int) -> str:
    if not okx_pairs:
        return '<p class="card-sub">Данных OKX EU Demo за окно пока нет.</p>'
    cards: list[str] = []
    for p in okx_pairs:
        chg_cls = "pos" if p.change_pct > 0 else ("neg" if p.change_pct < 0 else "muted")
        badge_cls = _spread_badge_cls(p.avg_spread_bps)
        score, mark = score_pair_candidate(p, is_okx=True, min_samples=min_samples)
        cards.append(
            f'<div class="okx-tile">'
            f'<div class="okx-line mono"><span>{html.escape(mark)}{html.escape(p.symbol)}</span>'
            f'<span class="{chg_cls}">{p.change_pct:+.2f}%</span></div>'
            f'<div class="okx-line"><span class="{badge_cls}">{p.avg_spread_bps:.1f} bps</span>'
            f'<span class="mono muted">BE {p.be_okx_maker_pct:.2f}% · {score}/5</span></div>'
            f'</div>'
        )
    return "\n".join(cards)


def _render_global_card(global_db_path: Path, bybit_pairs: list[PairWindowStats]) -> str:
    if not global_db_path.exists():
        return ""
    g_points = fetch_latest_global_index(global_db_path)
    if not g_points:
        return ""
    eu_map = {p.symbol: p.last_price for p in bybit_pairs}
    rows_html: list[str] = []
    for pt in g_points:
        eu_p = eu_map.get(pt.symbol.replace("USDT", "USDC"))
        if eu_p is not None and pt.index_price > 0:
            diff_bps = (eu_p - pt.index_price) / pt.index_price * 10_000.0
            diff_txt = f"{diff_bps:+.0f} bps"
        else:
            diff_txt = "—"
        rows_html.append(
            f'<div class="global-row mono">'
            f'<span>{html.escape(pt.symbol)}</span>'
            f'<span>{_fmt_price(pt.index_price)}</span>'
            f'<span class="pos">{pt.avg_spread_bps:.2f} bps</span>'
            f'<span class="muted">vs EU {diff_txt} · {pt.sources}/3</span>'
            f'</div>'
        )
    return (
        '<section class="card">'
        '<div class="card-head">'
        '<div class="card-title"><span>🌐</span><h2>Global USDT Index · Ref</h2></div>'
        '<span class="card-sub">ADR-005 · Read-only</span>'
        '</div>'
        f'<div>{"".join(rows_html)}</div>'
        '</section>'
    )


def render_dashboard_html(
    hours: int = 12,
    db_path: Path = DEFAULT_DB_PATH,
    okx_db_path: Path | None = None,
    global_db_path: Path | None = None,
    now_utc: datetime | None = None,
) -> str:
    """Рендерит полностью автономную HTML-страницу дашборда (без CDN JS)."""
    now = now_utc or datetime.now(timezone.utc)
    resolved_okx = okx_db_path if okx_db_path is not None else db_path.parent / "okx_demo.db"
    resolved_global = global_db_path if global_db_path is not None else db_path.parent / GLOBAL_DB_NAME

    pair_stats, _, _, _, _ = collect_window_stats(hours=hours, db_path=db_path, now_utc=now)
    okx_pairs: list[PairWindowStats] = []
    if resolved_okx.exists():
        okx_pairs, _, _, _, _ = collect_window_stats(hours=hours, db_path=resolved_okx, now_utc=now)

    macros = fetch_latest_macro(db_path)
    wallet_events = fetch_recent_wallet_events(limit=3, db_path=db_path)
    portfolio = compute_portfolio(db_path=db_path)
    ks = portfolio.kill_switch
    health_items = collect_system_health(
        db_path=db_path,
        okx_db_path=resolved_okx,
        global_db_path=resolved_global,
        now_utc=now,
    )

    vix_price = next((m.price for m in macros if m.ticker == "^VIX"), None)
    vix_regime = classify_vix_regime(vix_price)
    if vix_price is not None and vix_price < 18:
        vix_dot_cls, vix_badge_cls = "dot-pos", "badge badge-pos"
    elif vix_price is not None and vix_price < 25:
        vix_dot_cls, vix_badge_cls = "dot-warn", "badge badge-warn"
    else:
        vix_dot_cls, vix_badge_cls = "dot-neg", "badge badge-neg"

    samples = max((p.samples for p in pair_stats), default=0)
    expected = max(1, hours * 4)
    uptime_pct = min(100, round((samples / expected) * 100)) if samples else 0
    okx_samples = max((p.samples for p in okx_pairs), default=0)

    session_label = "Morning Digest" if now.hour < 13 else "Evening Digest"
    ks_label = "STOP" if ks.triggered else "OK"
    ks_cls = "neg" if ks.triggered else "pos"

    best_badges = ""
    if pair_stats:
        by_sp = min(pair_stats, key=lambda x: x.avg_spread_bps)
        by_rng = max(pair_stats, key=lambda x: x.range_pct)
        best_badges = (
            '<div class="chips">'
            f'<span class="badge badge-pos">Best spread: {html.escape(by_sp.symbol)} {by_sp.avg_spread_bps:.1f} bps</span>'
            f'<span class="badge badge-accent">Top range: {html.escape(by_rng.symbol)} {by_rng.range_pct:.2f}%</span>'
            '</div>'
        )

    macro_rows = "".join(
        f'<div class="kv"><span class="muted fs-12">{html.escape(m.label)}</span>'
        f'<span class="mono {"pos" if m.ticker == "^VIX" and m.price < 18 else ""}">{m.price:,.2f}</span></div>'
        for m in macros
    ) or '<span class="card-sub">No macro data</span>'

    if wallet_events:
        w_rows = []
        for ev in wallet_events:
            badge_cls = "badge badge-pos" if ev.direction == "in" else "badge badge-neg"
            short_addr = f"{ev.wallet[:6]}...{ev.wallet[-4:]}"
            tx_url = f"https://tronscan.org/#/transaction/{html.escape(ev.tx_id)}"
            w_rows.append(
                '<div class="wallet-row">'
                '<div class="wallet-left">'
                f'<span class="{badge_cls}">{ev.direction.upper()}</span>'
                f'<div><div class="wallet-amt mono">{ev.amount_usdt:,.2f} USDT</div>'
                f'<div class="muted mono fs-12">{html.escape(short_addr)}</div></div>'
                '</div>'
                f'<a class="btn-ext" href="{tx_url}" target="_blank" rel="noopener noreferrer">Tronscan ↗</a>'
                '</div>'
            )
        wallets_html = "\n".join(w_rows)
    else:
        wallets_html = '<p class="card-sub">Крупных переводов (&gt;=1000 USDT) пока нет.</p>'

    day_bar_w = min(100.0, max(2.0, (ks.daily_drawdown_pct / 3.0) * 100.0))
    tot_bar_w = min(100.0, max(2.0, (ks.total_drawdown_pct / 10.0) * 100.0))
    bar_mod = " bar-fill-neg" if ks.triggered else ""
    lesson_title, lesson_body = _pick_lesson(now)
    health_chips = "".join(
        f'<span class="chip mono">{html.escape(item.format_badge())}</span>'
        for item in health_items
    )
    min_samples = max(2, hours * 2)

    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="dark">
  <title>quant-mvp · Dashboard</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Alata&family=Instrument+Sans:wght@400;500;600&family=Spline+Sans+Mono:wght@500;600&display=swap" rel="stylesheet">
  <style>{_CSS}</style>
</head>
<body>
  <div class="wrap">
    <header class="header">
      <div class="header-top">
        <div class="brand-row">
          <span class="dot" aria-hidden="true"></span>
          <h1>quant-mvp</h1>
          <span class="chip chip-accent">{html.escape(session_label)} · {hours}h</span>
          <span class="mono muted fs-12">{now.strftime('%d.%m · %H:%M UTC')}</span>
        </div>
        <div class="chips">
          <span class="chip mono"><span class="dot-sm {vix_dot_cls}" aria-hidden="true"></span>VIX {f'{vix_price:.2f}' if vix_price is not None else 'n/a'} · {html.escape(vix_regime)}</span>
          <span class="chip"><span class="{ks_cls}">●</span>Kill Switch: {ks_label}</span>
          <span class="chip mono">Uptime {uptime_pct}%</span>
          <a class="chip chip-link" href="{html.escape(COLAB_NOTEBOOK_URL)}" target="_blank" rel="noopener noreferrer">Open in Colab ↗</a>
        </div>
      </div>
      <div class="chips chips-border">{health_chips}</div>
    </header>

    <main class="grid">
      <section class="card col-5">
        <div class="card-head">
          <div class="card-title"><span>📊</span><h2>Bybit EU · Line 1 ({len(pair_stats)} pairs)</h2></div>
          <span class="fs-12 pos">Live · {samples} slices</span>
        </div>
        {best_badges}
        <div class="rows">{_render_bybit_rows(pair_stats, db_path)}</div>
      </section>

      <section class="card col-7">
        <div class="card-head">
          <h2>OKX EU Demo · Line 2 ({len(okx_pairs)} pairs)</h2>
          <span class="card-sub">Isolated Sandbox · {okx_samples} slices · Maker BE (0.20% + spread)</span>
        </div>
        <div class="okx-grid">{_render_okx_grid(okx_pairs, min_samples=min_samples)}</div>
      </section>

      <div class="col-6">{_render_global_card(resolved_global, pair_stats)}</div>

      <section class="col-6 subgrid-2">
        <article class="card">
          <div class="card-head">
            <h2>Macro</h2>
            <span class="{vix_badge_cls}">{html.escape(vix_regime)}</span>
          </div>
          <div class="kv-list">{macro_rows}</div>
        </article>
        <article class="card">
          <div class="card-head"><h2>Paper Risk</h2></div>
          <div class="kv-list">
            <div class="kv"><span class="muted fs-12">Equity</span><span class="mono">{portfolio.equity_usdc:,.2f} USDC</span></div>
            <div class="bar-wrap">
              <div class="kv fs-12"><span class="muted">Day DD</span><span class="mono pos">{ks.daily_drawdown_pct:.2f}% / 3%</span></div>
              <div class="bar-track"><div class="bar-fill{bar_mod}" style="width:{day_bar_w:.0f}%"></div></div>
            </div>
            <div class="bar-wrap">
              <div class="kv fs-12"><span class="muted">Total DD</span><span class="mono pos">{ks.total_drawdown_pct:.2f}% / 10%</span></div>
              <div class="bar-track"><div class="bar-fill{bar_mod}" style="width:{tot_bar_w:.0f}%"></div></div>
            </div>
          </div>
        </article>
      </section>

      <section class="card col-6">
        <div class="card-head">
          <div class="card-title"><span>🛰</span><h2>Tron USDT Radar</h2></div>
          <span class="mono muted fs-12">TRC-20</span>
        </div>
        <div>{wallets_html}</div>
      </section>

      <section class="card card-accent col-6">
        <details class="lesson" open>
          <summary><span>💡 Ликбез · {html.escape(lesson_title)}</span></summary>
          <p>{html.escape(lesson_body)}</p>
        </details>
      </section>
    </main>
  </div>
</body>
</html>
"""


def write_dashboard_html(
    out_path: Path = DEFAULT_DASHBOARD_PATH,
    hours: int = 12,
    db_path: Path = DEFAULT_DB_PATH,
    okx_db_path: Path | None = None,
    global_db_path: Path | None = None,
    now_utc: datetime | None = None,
) -> Path:
    """Атомарно записывает готовый dashboard.html на диск."""
    content = render_dashboard_html(
        hours=hours,
        db_path=db_path,
        okx_db_path=okx_db_path,
        global_db_path=global_db_path,
        now_utc=now_utc,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    tmp_path.write_text(content, encoding="utf-8")
    tmp_path.replace(out_path)
    return out_path
