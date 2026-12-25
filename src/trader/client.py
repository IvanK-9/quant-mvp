"""Фабрика безопасного CCXT-клиента для тестовых и демо-контуров."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import ccxt

from src.config import Settings

_MAX_TX_LOG_PAGES = 20


class SafetyGuardError(RuntimeError):
    """Попытка инициализировать боевой контур вопреки правилам риска."""


@dataclass(frozen=True)
class BalanceSnapshot:
    """Снимок денежных балансов с указанием источника данных."""

    source: str
    totals: dict[str, Decimal]


def _to_decimal(raw: Any) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError):
        return None


def create_exchange_client(settings: Settings) -> ccxt.Exchange:
    """Создает клиент биржи с принудительным режимом Testnet или Demo Trading."""
    if not settings.use_testnet and not settings.use_demo:
        raise SafetyGuardError(
            "Запуск на mainnet заблокирован (USE_TESTNET=false и USE_DEMO=false)."
        )

    if not hasattr(ccxt, settings.exchange_name):
        raise ValueError(f"Unsupported exchange: {settings.exchange_name!r}")

    exchange_cls = getattr(ccxt, settings.exchange_name)
    params: dict[str, Any] = {
        "apiKey": settings.exchange_api_key,
        "secret": settings.exchange_api_secret,
        "enableRateLimit": True,
        "options": {"adjustForTimeDifference": True},
    }
    if settings.exchange_hostname:
        params["hostname"] = settings.exchange_hostname
    if settings.exchange_passphrase:
        params["password"] = settings.exchange_passphrase

    client: ccxt.Exchange = exchange_cls(params)

    if settings.use_demo:
        if hasattr(client, "enable_demo_trading") and "demo" in getattr(client, "urls", {}):
            client.enable_demo_trading(True)
        else:
            client.set_sandbox_mode(True)
    elif settings.use_testnet:
        client.set_sandbox_mode(True)

    return client


def fetch_bybit_transaction_log_balances(
    client: Any,
    account_type: str = "UNIFIED",
    limit: int = 50,
    max_pages: int = _MAX_TX_LOG_PAGES,
) -> dict[str, Decimal]:
    """Читает последний cashBalance по валютам из /v5/account/transaction-log.

    Примечание: cashBalance не вычитает средства, заблокированные в открытых
    лимитных ордерах; их следует учитывать отдельно через fetch_open_orders.
    """
    latest_by_currency: dict[str, tuple[int, int, Decimal]] = {}
    cursor = ""
    seen_cursors: set[str] = set()
    seq = 0

    for _ in range(max_pages):
        params: dict[str, Any] = {"accountType": account_type, "limit": limit}
        if cursor:
            params["cursor"] = cursor

        response = client.privateGetV5AccountTransactionLog(params)
        result = response.get("result") if isinstance(response, dict) else None
        if not isinstance(result, dict):
            break

        rows = result.get("list") or []
        for row in rows:
            if not isinstance(row, dict):
                continue
            currency = str(row.get("currency") or "").strip().upper()
            balance = _to_decimal(row.get("cashBalance"))
            if not currency or balance is None:
                continue
            raw_ts = row.get("transactionTime")
            try:
                ts = int(raw_ts) if raw_ts not in (None, "") else 0
            except (TypeError, ValueError):
                ts = 0

            # Ответ отсортирован от новых к старым: при равном ts побеждает меньший seq.
            prev = latest_by_currency.get(currency)
            if prev is None or ts > prev[0] or (ts == prev[0] and seq < prev[1]):
                latest_by_currency[currency] = (ts, seq, balance)
            seq += 1

        next_cursor = str(result.get("nextPageCursor") or "").strip()
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    return {
        currency: value
        for currency, (_, _, value) in latest_by_currency.items()
        if value != 0
    }


def fetch_account_balances(client: ccxt.Exchange) -> BalanceSnapshot:
    """Возвращает балансы через CCXT, либо fallback через transaction-log при 404."""
    try:
        balance = client.fetch_balance()
    except ccxt.ExchangeNotAvailable as exc:
        err_text = str(exc)
        can_fallback = (
            getattr(client, "id", "") == "bybit"
            and "404" in err_text
            and hasattr(client, "privateGetV5AccountTransactionLog")
        )
        if not can_fallback:
            raise
        totals = fetch_bybit_transaction_log_balances(client)
        return BalanceSnapshot(source="bybit_transaction_log", totals=totals)

    raw_totals = balance.get("total") if isinstance(balance, dict) else {}
    totals: dict[str, Decimal] = {}
    if isinstance(raw_totals, dict):
        for currency, raw_value in raw_totals.items():
            dec_value = _to_decimal(raw_value)
            if dec_value is not None and dec_value != 0:
                totals[str(currency)] = dec_value
    return BalanceSnapshot(source="ccxt", totals=totals)
