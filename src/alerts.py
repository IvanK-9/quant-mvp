"""Отправка алертов в Telegram с безопасным fallback в консоль."""

from __future__ import annotations

import requests

from src.config import Settings

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


def send_alert(text: str, settings: Settings, timeout: int = 10) -> bool:
    """Отправляет сообщение в Telegram при заполненных TG_TOKEN и CHAT_ID.

    Возвращает True, если сообщение реально ушло в Telegram; False при dry-run выводе.
    """
    if not settings.tg_token or not settings.chat_id:
        print("[alert:dry-run] TG_TOKEN/CHAT_ID не заданы — вывод только в консоль.")
        return False

    url = TELEGRAM_API_URL.format(token=settings.tg_token)
    response = requests.post(
        url,
        json={"chat_id": settings.chat_id, "text": text, "disable_web_page_preview": True},
        timeout=timeout,
    )
    response.raise_for_status()
    return True
