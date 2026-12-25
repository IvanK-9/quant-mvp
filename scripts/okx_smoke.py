"""Read-only smoke test for OKX Demo via ccxt."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import ccxt
from dotenv import load_dotenv


def main() -> int:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)

    api_key = os.getenv("OKX_API_KEY", "").strip()
    api_secret = os.getenv("OKX_API_SECRET", "").strip()
    passphrase = os.getenv("OKX_PASSPHRASE", "").strip()

    missing = [
        name
        for name, val in (
            ("OKX_API_KEY", api_key),
            ("OKX_API_SECRET", api_secret),
            ("OKX_PASSPHRASE", passphrase),
        )
        if not val
    ]
    if missing:
        print(f"Missing required environment variables: {', '.join(missing)}", file=sys.stderr)
        return 1

    exchange = ccxt.okx(
        {
            "apiKey": api_key,
            "secret": api_secret,
            "password": passphrase,
            "hostname": os.getenv("OKX_HOSTNAME", "eea.okx.com").strip(),
            "enableRateLimit": True,
        }
    )
    exchange.set_sandbox_mode(True)

    ticker = exchange.fetch_ticker("BTC/USDC")
    balance = exchange.fetch_balance()

    price = ticker.get("last")
    usdc_free = balance.get("free", {}).get("USDC")
    if usdc_free is None:
        usdc_free = balance.get("USDC", {}).get("free")

    print(f"BTC/USDC price: {price} (bid={ticker.get('bid')}, ask={ticker.get('ask')})")
    print(f"USDC free balance: {usdc_free}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
