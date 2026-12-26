"""Отправка алертов в Telegram с безопасным fallback в консоль."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import requests

from src.config import Settings

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"
TELEGRAM_DOC_URL = "https://api.telegram.org/bot{token}/sendDocument"


def send_alert(
    text: str,
    settings: Settings,
    timeout: int = 10,
    parse_mode: str | None = None,
) -> bool:
    """Отправляет сообщение в Telegram при заполненных TG_TOKEN и CHAT_ID.

    Возвращает True, если сообщение реально ушло в Telegram; False при dry-run выводе.
    """
    if not settings.tg_token or not settings.chat_id:
        print("[alert:dry-run] TG_TOKEN/CHAT_ID не заданы — вывод только в консоль.")
        return False

    payload: dict[str, Any] = {
        "chat_id": settings.chat_id,
        "text": text,
        "disable_web_page_preview": True,
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode

    url = TELEGRAM_API_URL.format(token=settings.tg_token)
    response = requests.post(url, json=payload, timeout=timeout)
    if not response.ok:
        raise RuntimeError(f"Telegram API error {response.status_code}: {response.text[:300]}")
    return True


def send_document(
    file_path: Path,
    settings: Settings,
    caption: str = "",
    timeout: int = 15,
) -> bool:
    """Отправляет файл (например dashboard.html) документом в Telegram."""
    if not settings.tg_token or not settings.chat_id:
        print(f"[alert:dry-run] TG_TOKEN/CHAT_ID не заданы — файл {file_path.name} не отправлен.")
        return False

    url = TELEGRAM_DOC_URL.format(token=settings.tg_token)
    data: dict[str, str] = {"chat_id": settings.chat_id}
    if caption:
        data["caption"] = caption
    with file_path.open("rb") as fh:
        response = requests.post(
            url,
            data=data,
            files={"document": (file_path.name, fh, "text/html")},
            timeout=timeout,
        )
    if not response.ok:
        raise RuntimeError(f"Telegram sendDocument error {response.status_code}: {response.text[:300]}")
    return True
