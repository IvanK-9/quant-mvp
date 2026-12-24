"""Мониторинг переводов USDT (TRC-20) через публичный TronGrid API."""

from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any

import requests

from src.storage import WalletEvent

USDT_CONTRACT_ADDRESS = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
TRONGRID_URL_TEMPLATE = "https://api.trongrid.io/v1/accounts/{wallet}/transactions/trc20"
TRON_ADDRESS_RE = re.compile(r"^T[1-9A-HJ-NP-Za-km-z]{33}$")


def validate_tron_address(address: str) -> bool:
    """Проверяет формат адреса Tron (base58, длина 34, начинается с 'T')."""
    return bool(TRON_ADDRESS_RE.match(address.strip()))


def parse_trc20_amount(tx: dict[str, Any]) -> float:
    """Переводит целочисленное значение токена в USDT с учётом decimals."""
    raw_value = tx.get("value", "0")
    token_info = tx.get("token_info") or {}
    decimals_raw = token_info.get("decimals", 6)
    try:
        decimals = int(decimals_raw)
        if decimals < 0:
            return 0.0
        return int(raw_value) / (10**decimals)
    except (TypeError, ValueError):
        return 0.0


def parse_trc20_events(
    wallet: str,
    payload: dict[str, Any],
    min_amount_usdt: float = 0.0,
    ts_utc: str | None = None,
) -> list[WalletEvent]:
    """Преобразует ответ TronGrid в список WalletEvent с фильтром по порогу суммы."""
    rows = payload.get("data")
    if not isinstance(rows, list):
        return []
    fallback_ts = ts_utc or datetime.now(timezone.utc).isoformat(timespec="seconds")
    events: list[WalletEvent] = []

    for tx in rows:
        if not isinstance(tx, dict):
            continue
        tx_type = str(tx.get("type") or "Transfer")
        if tx_type != "Transfer":
            continue
        tx_id = str(tx.get("transaction_id") or "").strip()
        if not tx_id:
            continue
        amount = parse_trc20_amount(tx)
        if amount < min_amount_usdt:
            continue
        sender = str(tx.get("from") or "unknown")
        recipient = str(tx.get("to") or "unknown")
        direction = "in" if recipient == wallet else "out"
        block_ts = tx.get("block_timestamp")
        if isinstance(block_ts, (int, float)) and block_ts > 0:
            event_ts = datetime.fromtimestamp(block_ts / 1000.0, tz=timezone.utc).isoformat(
                timespec="seconds"
            )
        else:
            event_ts = fallback_ts

        events.append(
            WalletEvent(
                ts_utc=event_ts,
                wallet=wallet,
                tx_id=tx_id,
                direction=direction,
                amount_usdt=round(amount, 2),
                sender=sender,
                recipient=recipient,
            )
        )
    return events


def fetch_tron_usdt_events(
    wallets: tuple[str, ...],
    min_amount_usdt: float = 1000.0,
    limit: int = 10,
    timeout: int = 12,
    delay_sec: float = 1.2,
    api_key: str = "",
) -> tuple[list[WalletEvent], list[str]]:
    """Собирает переводы USDT TRC-20 по списку кошельков с изоляцией ошибок и backoff на 429."""
    events: list[WalletEvent] = []
    errors: list[str] = []
    headers = {"TRON-PRO-API-KEY": api_key} if api_key else {}

    for idx, wallet in enumerate(wallets):
        addr = wallet.strip()
        if not validate_tron_address(addr):
            errors.append(f"{addr!r}: некорректный адрес Tron")
            continue
        if idx > 0 and delay_sec > 0:
            time.sleep(delay_sec)
        url = TRONGRID_URL_TEMPLATE.format(wallet=addr)
        try:
            response = requests.get(
                url,
                params={"limit": limit, "contract_address": USDT_CONTRACT_ADDRESS},
                headers=headers,
                timeout=timeout,
            )
            if response.status_code == 429:
                time.sleep(max(1.5, delay_sec))
                response = requests.get(
                    url,
                    params={"limit": limit, "contract_address": USDT_CONTRACT_ADDRESS},
                    headers=headers,
                    timeout=timeout,
                )
            if response.status_code == 429:
                errors.append(f"{addr}: TronGrid rate limit (429)")
                continue
            response.raise_for_status()
            events.extend(parse_trc20_events(addr, response.json(), min_amount_usdt=min_amount_usdt))
        except Exception as exc:
            errors.append(f"{addr}: {type(exc).__name__}: {exc}")

    return events, errors


def format_wallet_event(event: WalletEvent) -> str:
    """Короткая строка для отчёта и Telegram-алерта."""
    arrow = "IN" if event.direction == "in" else "OUT"
    short_tx = event.tx_id[:10]
    return (
        f"[{arrow}] {event.amount_usdt:,.2f} USDT | "
        f"{event.wallet[:6]}...{event.wallet[-4:]} | "
        f"tx={short_tx} | {event.ts_utc}"
    )
