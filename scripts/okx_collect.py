"""Отдельный сборщик (вторая линия) котировок OKX EU Demo в data/okx_demo.db."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from src.radar.okx_market import (
    OKX_EU_DEFAULT_HOSTNAME,
    OKX_EU_DEFAULT_SYMBOLS,
    fetch_okx_eu_tickers,
)
from src.storage import get_table_counts, save_market_snapshots

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DEFAULT_OKX_DB_PATH: Path = BASE_DIR / "data" / "okx_demo.db"


def main() -> int:
    load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)
    hostname = os.getenv("OKX_HOSTNAME", OKX_EU_DEFAULT_HOSTNAME).strip() or OKX_EU_DEFAULT_HOSTNAME
    db_path = Path(os.getenv("OKX_DB_PATH", str(DEFAULT_OKX_DB_PATH)))

    rows = fetch_okx_eu_tickers(symbols=OKX_EU_DEFAULT_SYMBOLS, hostname=hostname, sandbox=True)
    saved = save_market_snapshots(rows, db_path=db_path)
    counts = get_table_counts(db_path=db_path)

    print(f"OKX EU Demo collected: {saved} | db={db_path} | total_rows={counts['market_snapshots']}")
    for row in rows:
        print(
            f"  {row.symbol:<10} {row.last_price:>10.4f} | "
            f"spread={row.spread_bps:>6.2f} bps | 24h={row.change_24h_pct:>+6.2f}% | vol={row.volume_24h:,.0f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
