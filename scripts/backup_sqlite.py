"""Атомарный ежедневный бэкап SQLite-баз quant-mvp (+ загрузка в Oracle Object Storage по PAR)."""

from __future__ import annotations

import os
import sqlite3
import sys
import tarfile
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
BACKUP_DIR: Path = DATA_DIR / "backups"

DB_FILES: tuple[str, ...] = ("quant_mvp.db", "okx_demo.db", "global_ref.db")
EXTRA_FILES: tuple[str, ...] = ("analytics_latest.json",)
KEEP_LOCAL_BACKUPS = 7


def _sqlite_online_backup(src: Path, dst: Path) -> None:
    """Создаёт согласованную копию SQLite-базы даже при параллельной записи."""
    with closing(sqlite3.connect(src)) as src_conn, closing(sqlite3.connect(dst)) as dst_conn:
        src_conn.backup(dst_conn)


def create_backup_archive(
    data_dir: Path = DATA_DIR,
    backup_dir: Path = BACKUP_DIR,
    now_utc: datetime | None = None,
    keep_local: int = KEEP_LOCAL_BACKUPS,
) -> Path:
    """Собирает tar.gz с безопасными копиями всех существующих баз и JSON-среза."""
    now = now_utc or datetime.now(timezone.utc)
    backup_dir.mkdir(parents=True, exist_ok=True)
    archive_name = f"quant-mvp-backup-{now.strftime('%Y-%m-%d_%H%M')}.tar.gz"
    archive_path = backup_dir / archive_name

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        staged: list[Path] = []
        for name in DB_FILES:
            src = data_dir / name
            if src.exists():
                dst = tmp_dir / name
                _sqlite_online_backup(src, dst)
                staged.append(dst)
        for name in EXTRA_FILES:
            src = data_dir / name
            if src.exists():
                staged.append(src)

        if not staged:
            raise RuntimeError(f"Нет файлов для бэкапа в {data_dir}")

        with tarfile.open(archive_path, "w:gz") as tf:
            for item in staged:
                tf.add(item, arcname=item.name)

    # Ротация локальных архивов
    existing = sorted(backup_dir.glob("quant-mvp-backup-*.tar.gz"), key=lambda p: p.name)
    for old in existing[: max(0, len(existing) - keep_local)]:
        old.unlink(missing_ok=True)

    return archive_path


def upload_via_par(archive_path: Path, par_url: str, timeout: int = 30) -> int:
    """Загружает архив в Oracle Cloud Object Storage через Pre-Authenticated Request URL (PUT)."""
    base = par_url.strip()
    if not base.endswith("/"):
        base += "/"
    target_url = f"{base}{archive_path.name}"
    with archive_path.open("rb") as fh:
        resp = requests.put(
            target_url,
            data=fh,
            headers={"Content-Type": "application/gzip"},
            timeout=timeout,
        )
    if not resp.ok:
        raise RuntimeError(f"Object Storage upload failed: HTTP {resp.status_code}")
    return resp.status_code


def main() -> int:
    load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)
    data_dir = Path(os.getenv("QUANT_DATA_DIR", str(DATA_DIR)))
    backup_dir = data_dir / "backups"
    par_url = os.getenv("OCI_BACKUP_PAR_URL", "").strip()

    archive = create_backup_archive(data_dir=data_dir, backup_dir=backup_dir)
    size_kb = archive.stat().st_size / 1024.0
    print(f"Local backup created: {archive.name} ({size_kb:.1f} KB)")

    if not par_url:
        print("OCI_BACKUP_PAR_URL not set — local backup only.")
        return 0

    status = upload_via_par(archive, par_url)
    print(f"Uploaded to Oracle Object Storage: HTTP {status} ({archive.name})")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Backup error: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
