"""Генератор автономного HTML-дашборда quant-mvp в стиле Google Stitch."""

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


def _spread_badge_classes(spread_bps: float) -> str:
    if spread_bps < 5.0:
        return "bg-positive-container text-on-positive-container rounded"
    if spread_bps <= 25.0:
        return "bg-warning-container text-on-warning-container rounded"
    return "bg-negative-container text-on-negative-container rounded-full"


def _render_bybit_rows(pair_stats: list[PairWindowStats], db_path: Path) -> str:
    if not pair_stats:
        return '<p class="font-body text-body-sm text-muted">Данных Bybit EU за окно пока нет.</p>'
    best_spread_sym = min(pair_stats, key=lambda x: x.avg_spread_bps).symbol
    top_range_sym = max(pair_stats, key=lambda x: x.range_pct).symbol
    chunks: list[str] = []
    for p in pair_stats:
        prices = _fetch_recent_prices(db_path, p.symbol, limit=12)
        svg = _svg_sparkline(prices, positive=(p.change_pct >= 0))
        chg_cls = "text-positive" if p.change_pct >= 0 else "text-negative"
        spr_cls = "text-positive" if p.symbol == best_spread_sym else ""
        rng_cls = "text-accent" if p.symbol == top_range_sym else ""
        chunks.append(
            f"""
          <div class="py-gutter-sm first:pt-0 last:pb-0 flex flex-col gap-gutter-xs">
            <div class="flex items-center justify-between gap-gutter-sm">
              <div class="flex items-center gap-gutter-sm">
                <span class="font-mono text-mono-md text-on-surface">{html.escape(p.symbol)}</span>
                {svg}
              </div>
              <div class="flex items-center gap-gutter-sm">
                <span class="font-mono text-mono-md text-on-surface tabular-nums">{_fmt_price(p.last_price)}</span>
                <span class="font-mono text-mono-sm {chg_cls} tabular-nums">{p.change_pct:+.2f}%</span>
              </div>
            </div>
            <div class="flex items-center justify-between gap-gutter-sm text-muted">
              <span class="font-mono text-mono-sm {rng_cls} tabular-nums">RNG {p.range_pct:.2f}%</span>
              <span class="font-mono text-mono-sm {spr_cls} tabular-nums">SPR {p.avg_spread_bps:.1f} bps</span>
              <span class="font-mono text-mono-sm tabular-nums">BE {p.be_bybit_pct:.2f}%</span>
            </div>
          </div>"""
        )
    return "\n".join(chunks)


def _render_okx_grid(okx_pairs: list[PairWindowStats], min_samples: int) -> str:
    if not okx_pairs:
        return '<p class="font-body text-body-sm text-muted">Данных OKX EU Demo за окно пока нет.</p>'
    cards: list[str] = []
    for p in okx_pairs:
        chg_cls = "text-positive" if p.change_pct > 0 else ("text-negative" if p.change_pct < 0 else "text-muted")
        badge_cls = _spread_badge_classes(p.avg_spread_bps)
        score, mark = score_pair_candidate(p, is_okx=True, min_samples=min_samples)
        cards.append(
            f"""
          <div class="bg-surface-elevated border border-outline rounded-md p-gutter-sm flex flex-col gap-gutter-xs">
            <div class="flex items-center justify-between gap-gutter-xs">
              <span class="font-mono text-mono-sm text-on-surface">{html.escape(mark)}{html.escape(p.symbol)}</span>
              <span class="font-mono text-mono-sm {chg_cls} tabular-nums">{p.change_pct:+.2f}%</span>
            </div>
            <div class="flex items-center justify-between gap-gutter-xs">
              <span class="inline-flex items-center px-gutter-xs py-gutter-xs {badge_cls} font-mono text-mono-sm tabular-nums">{p.avg_spread_bps:.1f} bps</span>
              <span class="font-mono text-mono-sm text-muted tabular-nums">BE {p.be_okx_maker_pct:.2f}% · {score}/5</span>
            </div>
          </div>"""
        )
    return "\n".join(cards)


def _render_global_rows(global_db_path: Path, bybit_pairs: list[PairWindowStats]) -> str:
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
            f"""
          <div class="py-gutter-xs flex items-center justify-between gap-gutter-sm font-mono text-mono-sm tabular-nums">
            <span class="text-on-surface">{html.escape(pt.symbol)}</span>
            <span class="text-on-surface">{_fmt_price(pt.index_price)}</span>
            <span class="text-positive">{pt.avg_spread_bps:.2f} bps</span>
            <span class="text-muted">vs EU {diff_txt} · {pt.sources}/3</span>
          </div>"""
        )
    return f"""
      <section class="h-full bg-surface border border-outline rounded-lg p-5 flex flex-col justify-between gap-3">
        <header class="flex items-center justify-between gap-gutter-sm">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-accent text-headline-md" aria-hidden="true">public</span>
            <h2 class="font-title text-base font-semibold text-on-surface">Global USDT Index · Ref</h2>
          </div>
          <span class="font-label text-label-sm text-muted">ADR-005 · Read-only</span>
        </header>
        <div class="divide-y divide-outline">{''.join(rows_html)}</div>
      </section>"""


def render_dashboard_html(
    hours: int = 12,
    db_path: Path = DEFAULT_DB_PATH,
    okx_db_path: Path | None = None,
    global_db_path: Path | None = None,
    now_utc: datetime | None = None,
) -> str:
    """Рендерит автономную HTML-страницу дашборда с живыми данными из SQLite."""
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
    vix_dot = "bg-positive" if (vix_price is not None and vix_price < 18) else ("bg-warning" if (vix_price is not None and vix_price < 25) else "bg-negative")
    vix_pill_cls = "bg-positive-container text-on-positive-container" if (vix_price is not None and vix_price < 18) else ("bg-warning-container text-on-warning-container" if (vix_price is not None and vix_price < 25) else "bg-negative-container text-on-negative-container")

    samples = max((p.samples for p in pair_stats), default=0)
    expected = max(1, hours * 4)
    uptime_pct = min(100, round((samples / expected) * 100)) if samples else 0
    okx_samples = max((p.samples for p in okx_pairs), default=0)

    session_label = "Morning Digest" if now.hour < 13 else "Evening Digest"
    ks_label = "STOP" if ks.triggered else "OK"
    ks_icon_cls = "text-negative" if ks.triggered else "text-positive"

    best_badges = ""
    if pair_stats:
        by_sp = min(pair_stats, key=lambda x: x.avg_spread_bps)
        by_rng = max(pair_stats, key=lambda x: x.range_pct)
        best_badges = f"""
        <div class="flex flex-wrap items-center gap-gutter-xs">
          <span class="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full bg-positive-container text-on-positive-container font-mono text-mono-sm tabular-nums">Best spread: {html.escape(by_sp.symbol)} {by_sp.avg_spread_bps:.1f} bps</span>
          <span class="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full bg-accent-container text-on-accent-container font-mono text-mono-sm tabular-nums">Top range: {html.escape(by_rng.symbol)} {by_rng.range_pct:.2f}%</span>
        </div>"""

    macro_rows = "".join(
        f"""
            <div class="flex items-baseline justify-between gap-gutter-xs">
              <span class="font-label text-label-sm text-muted">{html.escape(m.label)}</span>
              <span class="font-mono text-mono-sm {'text-positive' if m.ticker == '^VIX' and m.price < 18 else 'text-on-surface'} tabular-nums">{m.price:,.2f}</span>
            </div>"""
        for m in macros
    ) or '<span class="font-body text-body-sm text-muted">No macro data</span>'

    if wallet_events:
        w_rows = []
        for ev in wallet_events:
            badge_cls = "bg-positive-container text-on-positive-container" if ev.direction == "in" else "bg-negative-container text-on-negative-container"
            short_addr = f"{ev.wallet[:6]}...{ev.wallet[-4:]}"
            tx_url = f"https://tronscan.org/#/transaction/{html.escape(ev.tx_id)}"
            w_rows.append(
                f"""
        <div class="flex items-center justify-between gap-gutter-sm pt-gutter-xs">
          <div class="flex items-center gap-gutter-sm">
            <span class="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full {badge_cls} font-mono text-mono-sm">{ev.direction.upper()}</span>
            <div class="flex flex-col">
              <span class="font-mono text-mono-md text-on-surface tabular-nums">{ev.amount_usdt:,.2f} USDT</span>
              <span class="font-mono text-mono-sm text-muted tabular-nums">{html.escape(short_addr)}</span>
            </div>
          </div>
          <a href="{tx_url}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-gutter-xs px-gutter-sm py-gutter-xs rounded bg-surface-elevated border border-outline font-label text-label-sm text-accent hover:border-accent transition-colors duration-state-change ease-state-change">Tronscan ↗</a>
        </div>"""
            )
        wallets_html = "\n".join(w_rows)
    else:
        wallets_html = '<p class="font-body text-body-sm text-muted">Крупных переводов (&gt;=1000 USDT) пока нет.</p>'

    day_bar_w = min(100.0, max(2.0, (ks.daily_drawdown_pct / 3.0) * 100.0))
    tot_bar_w = min(100.0, max(2.0, (ks.total_drawdown_pct / 10.0) * 100.0))
    lesson_title, lesson_body = _pick_lesson(now)
    health_chips = "".join(
        f'<span class="inline-flex items-center gap-1 px-gutter-sm py-gutter-xs rounded-full bg-surface-elevated border border-outline font-mono text-mono-sm text-on-surface tabular-nums">{html.escape(item.format_badge())}</span>'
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
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script>
    globalThis.tailwind = globalThis.tailwind || {{}};
    globalThis.tailwind.config = {{
      darkMode: 'class',
      theme: {{
        extend: {{
          colors: {{
            'background': '#0B0E14',
            'on-background': '#F1F5F9',
            'surface': '#121722',
            'on-surface': '#F1F5F9',
            'surface-elevated': '#171D2B',
            'outline': '#1E2636',
            'muted': '#8B97AD',
            'accent': '#22D3EE',
            'accent-container': '#00363E',
            'on-accent-container': '#A2EEFF',
            'positive': '#10B981',
            'positive-container': '#003824',
            'on-positive-container': '#6FFBBE',
            'warning': '#F59E0B',
            'warning-container': '#472A00',
            'on-warning-container': '#FFDDB8',
            'negative': '#F43F5E',
            'negative-container': '#40000D',
            'on-negative-container': '#FFB2B7',
          }},
          borderRadius: {{ 'sm': '6px', 'DEFAULT': '8px', 'md': '12px', 'lg': '16px', 'full': '9999px' }},
          spacing: {{ 'gutter-xs': '4px', 'gutter-sm': '8px', 'gutter-md': '12px', 'gutter-lg': '16px', 'page-margin': '16px' }},
          fontFamily: {{
            'headline': ['"Alata"', 'sans-serif'],
            'title': ['"Instrument Sans"', 'sans-serif'],
            'body': ['"Instrument Sans"', 'sans-serif'],
            'label': ['"Instrument Sans"', 'sans-serif'],
            'mono': ['"Spline Sans Mono"', 'monospace'],
          }},
          fontSize: {{
            'headline-lg': ['20px', {{ lineHeight: '26px', letterSpacing: '-0.2px', fontWeight: '400' }}],
            'headline-md': ['16px', {{ lineHeight: '22px', fontWeight: '400' }}],
            'title-sm': ['14px', {{ lineHeight: '20px', fontWeight: '600' }}],
            'body-md': ['13px', {{ lineHeight: '19px', fontWeight: '400' }}],
            'body-sm': ['12px', {{ lineHeight: '16px', fontWeight: '400' }}],
            'label-sm': ['12px', {{ lineHeight: '13px', letterSpacing: '0.2px', fontWeight: '500' }}],
            'mono-md': ['13px', {{ lineHeight: '18px', fontWeight: '500' }}],
            'mono-sm': ['12px', {{ lineHeight: '14px', fontWeight: '500' }}],
          }},
        }},
      }},
    }};
  </script>
  <link href="https://fonts.googleapis.com/css2?family=Alata&display=swap" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&display=swap" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Spline+Sans+Mono:wght@500;600&display=swap" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    .material-symbols-outlined {{ display:inline-block; width:1em; height:1em; line-height:1!important; vertical-align:middle; }}
    [hidden] {{ display:none!important; }}
  </style>
</head>
<body class="bg-background text-on-background font-body antialiased">
  <div class="min-h-screen w-full max-w-[1280px] mx-auto bg-background px-4 md:px-6 lg:px-8 py-5 lg:py-8 flex flex-col gap-5">
    <header class="bg-surface/90 backdrop-blur-md border border-outline rounded-lg p-4 lg:p-5 flex flex-col gap-3">
      <div class="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div class="flex items-center gap-3 flex-wrap">
          <span class="inline-block w-2.5 h-2.5 rounded-full bg-positive shrink-0"></span>
          <h1 class="font-headline text-2xl text-on-surface tracking-tight">quant-mvp</h1>
          <span class="inline-flex items-center px-3 py-1 rounded-full bg-accent-container text-on-accent-container font-label text-label-sm">{html.escape(session_label)} · {hours}h</span>
          <span class="font-mono text-mono-sm text-muted tabular-nums">{now.strftime('%d.%m · %H:%M UTC')}</span>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-surface-elevated border border-outline">
            <span class="w-1.5 h-1.5 rounded-full {vix_dot} shrink-0"></span>
            <span class="font-mono text-mono-sm tabular-nums">VIX {f'{vix_price:.2f}' if vix_price is not None else 'n/a'} · {html.escape(vix_regime)}</span>
          </span>
          <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-surface-elevated border border-outline">
            <span class="material-symbols-outlined {ks_icon_cls} text-body-sm" aria-hidden="true">verified_user</span>
            <span class="font-label text-label-sm">Kill Switch: {ks_label}</span>
          </span>
          <span class="inline-flex items-center px-3 py-1 rounded-full bg-surface-elevated border border-outline font-mono text-mono-sm tabular-nums">Uptime {uptime_pct}%</span>
          <a href="{html.escape(COLAB_NOTEBOOK_URL)}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center px-3 py-1 rounded-full bg-accent-container/60 border border-accent/40 font-label text-label-sm text-accent hover:bg-accent-container transition-colors">Open in Colab ↗</a>
        </div>
      </div>
      <div class="flex flex-wrap items-center gap-2 pt-3 border-t border-outline">{health_chips}</div>
    </header>

    <main class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
      <section class="lg:col-span-5 bg-surface border border-outline rounded-lg p-5 flex flex-col gap-4 h-full">
        <header class="flex items-center justify-between gap-gutter-sm">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-accent text-headline-md" aria-hidden="true">candlestick_chart</span>
            <h2 class="font-title text-base font-semibold text-on-surface">Bybit EU · Line 1 ({len(pair_stats)} pairs)</h2>
          </div>
          <span class="font-label text-label-sm text-positive">Live · {samples} slices</span>
        </header>
        {best_badges}
        <div class="divide-y divide-outline flex-1 flex flex-col justify-between">{_render_bybit_rows(pair_stats, db_path)}</div>
      </section>

      <section class="lg:col-span-7 bg-surface border border-outline rounded-lg p-5 flex flex-col gap-4 h-full">
        <header class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
          <h2 class="font-title text-base font-semibold text-on-surface">OKX EU Demo · Line 2 ({len(okx_pairs)} pairs)</h2>
          <span class="font-label text-label-sm text-muted">Isolated Sandbox · {okx_samples} slices · Maker BE (0.20% + spread)</span>
        </header>
        <div class="grid grid-cols-2 sm:grid-cols-2 xl:grid-cols-4 gap-3 flex-1 content-start">{_render_okx_grid(okx_pairs, min_samples=min_samples)}</div>
      </section>

      <div class="lg:col-span-6 flex flex-col h-full">{_render_global_rows(resolved_global, pair_stats)}</div>

      <section class="lg:col-span-6 grid grid-cols-1 sm:grid-cols-2 gap-5 items-stretch">
        <article class="h-full bg-surface border border-outline rounded-lg p-5 flex flex-col justify-between gap-4">
          <header class="flex items-center justify-between gap-2">
            <h2 class="font-title text-base font-semibold text-on-surface">Macro</h2>
            <span class="inline-flex items-center px-2.5 py-0.5 rounded-full {vix_pill_cls} font-label text-label-sm">{html.escape(vix_regime)}</span>
          </header>
          <div class="flex flex-col gap-3">{macro_rows}</div>
        </article>
        <article class="h-full bg-surface border border-outline rounded-lg p-5 flex flex-col justify-between gap-4">
          <header><h2 class="font-title text-base font-semibold text-on-surface">Paper Risk</h2></header>
          <div class="flex flex-col gap-3">
            <div class="flex items-baseline justify-between gap-2">
              <span class="font-label text-label-sm text-muted">Equity</span>
              <span class="font-mono text-mono-md text-on-surface tabular-nums">{portfolio.equity_usdc:,.2f} USDC</span>
            </div>
            <div class="flex flex-col gap-1.5">
              <div class="flex items-baseline justify-between gap-2">
                <span class="font-label text-label-sm text-muted">Day DD</span>
                <span class="font-mono text-mono-sm text-positive tabular-nums">{ks.daily_drawdown_pct:.2f}% / 3%</span>
              </div>
              <div class="w-full h-2 rounded-full bg-surface-elevated overflow-hidden">
                <div class="h-full rounded-full {'bg-negative' if ks.triggered else 'bg-positive'}" style="width:{day_bar_w:.0f}%"></div>
              </div>
            </div>
            <div class="flex flex-col gap-1.5">
              <div class="flex items-baseline justify-between gap-2">
                <span class="font-label text-label-sm text-muted">Total DD</span>
                <span class="font-mono text-mono-sm text-positive tabular-nums">{ks.total_drawdown_pct:.2f}% / 10%</span>
              </div>
              <div class="w-full h-2 rounded-full bg-surface-elevated overflow-hidden">
                <div class="h-full rounded-full {'bg-negative' if ks.triggered else 'bg-positive'}" style="width:{tot_bar_w:.0f}%"></div>
              </div>
            </div>
          </div>
        </article>
      </section>

      <section class="lg:col-span-6 bg-surface border border-outline rounded-lg p-5 flex flex-col gap-3 h-full">
        <header class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-accent text-headline-md" aria-hidden="true">radar</span>
            <h2 class="font-title text-base font-semibold text-on-surface">Tron USDT Radar</h2>
          </div>
          <span class="font-mono text-mono-sm text-muted tabular-nums">TRC-20</span>
        </header>
        {wallets_html}
      </section>

      <section class="lg:col-span-6 bg-surface border border-outline border-l-4 border-l-accent rounded-lg p-5 flex flex-col gap-3 h-full">
        <button id="takeaway-toggle" type="button" aria-expanded="true" aria-controls="takeaway-body" class="w-full flex items-center justify-between gap-2 text-left">
          <div class="flex items-center gap-2">
            <span class="material-symbols-outlined text-accent text-headline-md" aria-hidden="true">lightbulb</span>
            <h2 class="font-title text-base font-semibold text-on-surface">Ликбез · {html.escape(lesson_title)}</h2>
          </div>
          <span id="takeaway-chevron" class="material-symbols-outlined text-muted text-headline-md" aria-hidden="true">expand_less</span>
        </button>
        <div id="takeaway-body">
          <p class="font-body text-sm text-muted leading-relaxed">{html.escape(lesson_body)}</p>
        </div>
      </section>
    </main>
  </div>
  <script>
    (function () {{
      var btn = document.getElementById('takeaway-toggle');
      var body = document.getElementById('takeaway-body');
      var chevron = document.getElementById('takeaway-chevron');
      if (btn && body && chevron) {{
        btn.addEventListener('click', function () {{
          var expanded = btn.getAttribute('aria-expanded') === 'true';
          btn.setAttribute('aria-expanded', expanded ? 'false' : 'true');
          body.hidden = expanded;
          chevron.textContent = expanded ? 'expand_more' : 'expand_less';
        }});
      }}
    }})();
  </script>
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
