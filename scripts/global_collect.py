"""Отдельный сборщик (3-я линия, read-only) глобального USDT-эталона в data/global_ref.db."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from src.radar.global_ref import (
    GLOBAL_DB_NAME,
    GLOBAL_DEFAULT_SYMBOLS,
    compute_global_index,
    fetch_global_usdt_snapshots,
)
from src.storage import count_rows, save_market_snapshots

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DEFAULT_GLOBAL_DB_PATH: Path = BASE_DIR / "data" / GLOBAL_DB_NAME


def main() -> int:
    db_path = Path(os.getenv("GLOBAL_DB_PATH", str(DEFAULT_GLOBAL_DB_PATH)))
    rows, errors = fetch_global_usdt_snapshots(symbols=GLOBAL_DEFAULT_SYMBOLS)

    for err in errors:
        print(f"[warn] {err}", file=sys.stderr)

    if not rows:
        print("Global reference collector: no snapshots fetched", file=sys.stderr)
        return 1

    saved = save_market_snapshots(rows, db_path=db_path)
    counts = count_rows(db_path=db_path)
    index_points = compute_global_index(rows)

    print(
        f"Global USDT ref collected: {saved} rows ({len(index_points)} pairs) "
        f"| db={db_path} | total_rows={counts['market_snapshots']}"
    )
    for pt in index_points:
        print(
            f"  {pt.symbol:<9} idx={pt.index_price:>10.4f} | "
            f"spr={pt.avg_spread_bps:>5.2f} bps | 24h={pt.avg_change_24h_pct:>+6.2f}% | src={pt.sources}/3"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
