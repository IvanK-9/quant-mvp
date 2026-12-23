"""Read-only smoke-check подключения к бирже (без выставления ордеров)."""

from __future__ import annotations

import ccxt

from src.config import load_settings
from src.trader.client import create_exchange_client, fetch_account_balances


def _pick_default_symbol(markets: dict[str, object]) -> str:
    for candidate in ("BTC/USDC", "BTC/EUR", "BTC/USDT"):
        if candidate in markets:
            return candidate
    if not markets:
        raise RuntimeError("Список рынков пуст.")
    return next(iter(markets))


def run_smoke_check() -> int:
    settings = load_settings()
    client = create_exchange_client(settings)

    print(
        f"Exchange: {settings.exchange_name} | host={settings.exchange_hostname or 'default'} "
        f"| demo={settings.use_demo} | testnet={settings.use_testnet}"
    )

    markets = client.load_markets()
    symbol = _pick_default_symbol(markets)
    print(f"Markets loaded: {len(markets)} | Probe symbol: {symbol}")

    ticker = client.fetch_ticker(symbol)
    print(f"Ticker {symbol}: last={ticker.get('last')} bid={ticker.get('bid')} ask={ticker.get('ask')}")

    if settings.exchange_api_key and settings.exchange_api_secret:
        open_orders = client.fetch_open_orders(symbol)
        print(f"Open orders ({symbol}): {len(open_orders)}")

        try:
            fee = client.fetch_trading_fee(symbol)
            print(f"Fees ({symbol}): maker={fee.get('maker')} taker={fee.get('taker')}")
        except ccxt.BaseError as exc:
            print(f"Fees check skipped: {type(exc).__name__}: {exc}")

        snapshot = fetch_account_balances(client)
        formatted = {
            k: (f"{v:f}".rstrip("0").rstrip(".") if "." in f"{v:f}" else f"{v:f}")
            for k, v in sorted(snapshot.totals.items())
        }
        print(f"Balances [{snapshot.source}]: {formatted}")
        if snapshot.source == "bybit_transaction_log":
            print("Note: cashBalance excludes funds locked in open limit orders.")

    return 0


if __name__ == "__main__":
    raise SystemExit(run_smoke_check())
