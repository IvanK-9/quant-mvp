"""Проверка свежести подсистем quant-mvp для компактного «пульса» в Telegram."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.storage import DEFAULT_DB_PATH

DEFAULT_OKX_DB_NAME = "okx_demo.db"
DEFAULT_GLOBAL_DB_NAME = "global_ref.db"
DEFAULT_ANALYTICS_STATE_NAME = "analytics_latest.json"

_DEFAULT_MARKET_MAX_AGE_MIN = 35
_DEFAULT_ANALYTICS_MAX_AGE_MIN = 360  # 6 часов (запас под 4ч таймер)


@dataclass(frozen=True)
class ComponentHealth:
    """Статус отдельной подсистемы мониторинга."""

    name: str
    status: str  # "ok" | "stale" | "missing"
    age_minutes: float | None = None
    note: str = ""

    def format_badge(self) -> str:
        icon = {"ok": "✓", "stale": "⚠", "missing": "✗"}.get(self.status, "?")
        if self.note:
            return f"{self.name} {icon} ({self.note})"
        if self.age_minutes is not None:
            return f"{self.name} {icon} ({_format_age(self.age_minutes)})"
        return f"{self.name} {icon}"


def _format_age(minutes: float) -> str:
    mins = max(0, int(round(minutes)))
    if mins < 60:
        return f"{mins}м"
    hours = mins // 60
    rem = mins % 60
    if hours < 24:
        return f"{hours}ч" if rem == 0 else f"{hours}ч{rem}м"
    return f"{hours // 24}д"


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _query_max_ts(db_path: Path, table: str) -> tuple[str | None, int | None]:
    if not db_path.exists():
        return None, None
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            row = conn.execute(f"SELECT MAX(ts_utc), COUNT(*) FROM {table}").fetchone()
    except sqlite3.Error:
        return None, None
    if row is None:
        return None, 0
    return (str(row[0]) if row[0] else None), int(row[1] or 0)


def _check_table_freshness(
    name: str,
    db_path: Path,
    table: str,
    now_utc: datetime,
    max_age_minutes: int,
) -> ComponentHealth:
    max_ts_raw, count = _query_max_ts(db_path, table)
    if count is None:
        return ComponentHealth(name=name, status="missing")
    max_dt = _parse_iso_utc(max_ts_raw)
    if max_dt is None:
        return ComponentHealth(name=name, status="missing")
    age_min = (now_utc - max_dt).total_seconds() / 60.0
    status = "ok" if age_min <= max_age_minutes else "stale"
    return ComponentHealth(name=name, status=status, age_minutes=age_min)


def _check_tron(db_path: Path) -> ComponentHealth:
    _, count = _query_max_ts(db_path, "wallet_events")
    if count is None:
        return ComponentHealth(name="Tron", status="missing")
    return ComponentHealth(name="Tron", status="ok", note=str(count))


def _check_analytics(state_path: Path, now_utc: datetime, max_age_minutes: int) -> ComponentHealth:
    if not state_path.exists():
        return ComponentHealth(name="Analytics", status="missing")
    try:
        payload = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ComponentHealth(name="Analytics", status="missing")
    gen_dt = _parse_iso_utc(payload.get("generated_at_utc") if isinstance(payload, dict) else None)
    if gen_dt is None:
        return ComponentHealth(name="Analytics", status="missing")
    age_min = (now_utc - gen_dt).total_seconds() / 60.0
    status = "ok" if age_min <= max_age_minutes else "stale"
    return ComponentHealth(name="Analytics", status=status, age_minutes=age_min)


def collect_system_health(
    db_path: Path = DEFAULT_DB_PATH,
    okx_db_path: Path | None = None,
    global_db_path: Path | None = None,
    analytics_state_path: Path | None = None,
    now_utc: datetime | None = None,
    market_max_age_minutes: int = _DEFAULT_MARKET_MAX_AGE_MIN,
    analytics_max_age_minutes: int = _DEFAULT_ANALYTICS_MAX_AGE_MIN,
) -> list[ComponentHealth]:
    """Возвращает компактный список статусов всех линий мониторинга и аналитики."""
    now = now_utc or datetime.now(timezone.utc)
    resolved_okx = okx_db_path if okx_db_path is not None else db_path.parent / DEFAULT_OKX_DB_NAME
    resolved_global = (
        global_db_path if global_db_path is not None else db_path.parent / DEFAULT_GLOBAL_DB_NAME
    )
    resolved_state = (
        analytics_state_path
        if analytics_state_path is not None
        else db_path.parent / DEFAULT_ANALYTICS_STATE_NAME
    )

    return [
        _check_table_freshness("Bybit", db_path, "market_snapshots", now, market_max_age_minutes),
        _check_table_freshness("OKX", resolved_okx, "market_snapshots", now, market_max_age_minutes),
        _check_table_freshness("Global", resolved_global, "market_snapshots", now, market_max_age_minutes),
        _check_table_freshness("Macro", db_path, "macro_snapshots", now, market_max_age_minutes),
        _check_tron(db_path),
        _check_analytics(resolved_state, now, analytics_max_age_minutes),
    ]


def get_collection_days(
    db_path: Path = DEFAULT_DB_PATH,
    now_utc: datetime | None = None,
) -> tuple[int, str]:
    """Возвращает (число дней непрерывного сбора, дата старта DD.MM) по market_snapshots."""
    if not db_path.exists():
        return 0, ""
    try:
        with closing(sqlite3.connect(db_path)) as conn:
            row = conn.execute("SELECT MIN(ts_utc) FROM market_snapshots").fetchone()
    except sqlite3.Error:
        return 0, ""
    if row is None or not row[0]:
        return 0, ""
    first_dt = _parse_iso_utc(str(row[0]))
    if first_dt is None:
        return 0, ""
    now = now_utc or datetime.now(timezone.utc)
    days = max(1, (now.date() - first_dt.date()).days + 1)
    return days, first_dt.strftime("%d.%m")


def count_recent_failures(hours: int = 24) -> int:
    """Считает ошибки/падения юнитов quant-mvp-* в systemd-журнале за N часов."""
    if not shutil.which("journalctl"):
        return 0
    try:
        proc = subprocess.run(
            [
                "journalctl",
                "-u",
                "quant-mvp-*",
                "-p",
                "err",
                "--since",
                f"-{hours}h",
                "--no-pager",
                "-o",
                "cat",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0:
            return 0
        lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        return len(lines)
    except Exception:
        return 0


def format_health_line(items: list[ComponentHealth]) -> str:
    """Форматирует одну строку пульса для Telegram HTML-сообщения."""
    return "Пульс: " + " · ".join(item.format_badge() for item in items)
