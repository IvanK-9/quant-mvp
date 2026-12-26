"""Юнит-тесты атомарного бэкапа SQLite и ротации архивов (scripts/backup_sqlite.py)."""

from __future__ import annotations

import tarfile
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.backup_sqlite import create_backup_archive
from src.storage import MarketSnapshot, save_market_snapshots


class BackupTests(unittest.TestCase):
    def test_create_backup_archive_and_rotation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            backup_dir = data_dir / "backups"
            data_dir.mkdir()

            save_market_snapshots(
                [
                    MarketSnapshot(
                        ts_utc="2026-12-26T14:00:00+00:00",
                        exchange="bybit.eu",
                        symbol="BTCUSDC",
                        last_price=49500.0,
                        bid_price=49499.0,
                        ask_price=49501.0,
                        spread_bps=0.4,
                        volume_24h=1000.0,
                        change_24h_pct=0.5,
                    )
                ],
                data_dir / "quant_mvp.db",
            )
            (data_dir / "analytics_latest.json").write_text('{"ok": true}\n', encoding="utf-8")

            base_ts = datetime(2026, 12, 26, 2, 30, tzinfo=timezone.utc)
            last_archive: Path | None = None
            for i in range(4):
                last_archive = create_backup_archive(
                    data_dir=data_dir,
                    backup_dir=backup_dir,
                    now_utc=base_ts + timedelta(days=i),
                    keep_local=2,
                )

            assert last_archive is not None
            remaining = list(backup_dir.glob("quant-mvp-backup-*.tar.gz"))
            self.assertEqual(len(remaining), 2)
            with tarfile.open(last_archive, "r:gz") as tf:
                names = set(tf.getnames())
            self.assertEqual(names, {"quant_mvp.db", "analytics_latest.json"})


if __name__ == "__main__":
    unittest.main()
