"""Загрузка конфигурации проекта из переменных окружения и файла .env."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent.parent
ENV_FILE: Path = BASE_DIR / ".env"

_FALSY_VALUES = frozenset({"0", "false", "no", "off"})
_TRUTHY_VALUES = frozenset({"1", "true", "yes", "on"})

DEFAULT_TRON_WALLETS: tuple[str, ...] = (
    "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE",  # SunSwap USDT/TRX
    "TKzxdSv2FZKQrEqkKVgp5DcwEXBEKMg2Ax",  # SunSwap V2
    "TAUN6FwrnwwmaEqYcckffC7wYmbaS6cBiX",  # Exchange Hot Wallet
)


def _parse_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if not normalized:
        return default
    if normalized in _TRUTHY_VALUES:
        return True
    if normalized in _FALSY_VALUES:
        return False
    raise ValueError(f"Invalid boolean value: {raw!r}")


def _parse_csv(raw: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return default
    items = tuple(part.strip() for part in raw.split(",") if part.strip())
    return items or default


def _parse_float(raw: str | None, default: float) -> float:
    if raw is None or not raw.strip():
        return default
    value = float(raw.strip())
    if value < 0:
        raise ValueError(f"Expected non-negative float, got {raw!r}")
    return value


@dataclass(frozen=True)
class Settings:
    """Параметры подключения к Telegram, бирже и радару кошельков."""

    tg_token: str
    chat_id: str
    exchange_name: str
    exchange_hostname: str
    exchange_api_key: str
    exchange_api_secret: str
    exchange_passphrase: str
    use_testnet: bool
    use_demo: bool
    tron_wallets: tuple[str, ...] = DEFAULT_TRON_WALLETS
    tron_min_amount_usdt: float = 1000.0
    trongrid_api_key: str = ""
    hf_token: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    @classmethod
    def from_env(cls) -> Settings:
        """Собирает настройки из текущих переменных окружения."""
        exchange_name = os.getenv("EXCHANGE_NAME", "bybit").strip().lower() or "bybit"
        exchange_hostname = os.getenv("EXCHANGE_HOSTNAME", "").strip().lower()
        return cls(
            tg_token=os.getenv("TG_TOKEN", "").strip(),
            chat_id=os.getenv("CHAT_ID", "").strip(),
            exchange_name=exchange_name,
            exchange_hostname=exchange_hostname,
            exchange_api_key=os.getenv("EXCHANGE_API_KEY", "").strip(),
            exchange_api_secret=os.getenv("EXCHANGE_API_SECRET", "").strip(),
            exchange_passphrase=os.getenv("EXCHANGE_PASSPHRASE", "").strip(),
            use_testnet=_parse_bool(os.getenv("USE_TESTNET"), default=True),
            use_demo=_parse_bool(os.getenv("USE_DEMO"), default=True),
            tron_wallets=_parse_csv(os.getenv("TRON_WALLETS"), DEFAULT_TRON_WALLETS),
            tron_min_amount_usdt=_parse_float(os.getenv("TRON_MIN_AMOUNT_USDT"), 1000.0),
            trongrid_api_key=os.getenv("TRONGRID_API_KEY", "").strip(),
            hf_token=os.getenv("HF_TOKEN", "").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash",
        )


def load_settings() -> Settings:
    """Перечитывает .env и возвращает актуальный объект Settings."""
    load_dotenv(dotenv_path=ENV_FILE, override=False)
    return Settings.from_env()
