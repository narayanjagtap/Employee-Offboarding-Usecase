"""Safe online SQLite WAL hot-backup and integrity verification utility."""

import argparse
from pathlib import Path
import sqlite3
import sys


def backup_sqlite_db(source: Path, dest: Path) -> None:
    if not source.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {source}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(str(source), timeout=5.0)
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
        check = dst_conn.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise RuntimeError(f"Backup integrity_check failed: {check}")
        fk_check = dst_conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_check:
            raise RuntimeError(f"Backup foreign_key_check violations: {fk_check}")
    finally:
        dst_conn.close()
        src_conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Online WAL hot-backup for Entra Simulator SQLite DB")
    parser.add_argument("--source", default="data/entra_simulator.db")
    parser.add_argument("--dest", default="data/backups/entra_simulator_backup.db")
    args = parser.parse_args()
    backup_sqlite_db(Path(args.source), Path(args.dest))
    print(f"BACKUP_OK source={args.source} dest={args.dest} integrity_check=ok foreign_key_check=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
