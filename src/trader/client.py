"""Фабрика безопасного CCXT-клиента для тестовых и демо-контуров."""

from __future__ import annotations

from typing import Any

import ccxt

from src.config import Settings


class SafetyGuardError(RuntimeError):
    """Попытка инициализировать боевой контур вопреки правилам риска."""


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
        if hasattr(client, "enable_demo_trading"):
            client.enable_demo_trading(True)
        else:
            client.set_sandbox_mode(True)
    elif settings.use_testnet:
        client.set_sandbox_mode(True)

    return client
