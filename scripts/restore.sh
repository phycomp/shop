#!/usr/bin/env bash
# Restore mall.db from a backup archive.
# Usage: ./scripts/restore.sh /backups/mall-YYYYMMDD_HHMMSS.db.tar.gz
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup.tar.gz>" >&2
  exit 1
fi

ARCHIVE="$1"
DB_PATH="${DB_PATH:-/app/data/mall.db}"
DB_DIR="$(dirname "$DB_PATH")"

mkdir -p "$DB_DIR"

if [ -f "$DB_PATH" ]; then
  cp "$DB_PATH" "$DB_PATH.pre-restore.$(date +%Y%m%d_%H%M%S)"
fi

tar -xzf "$ARCHIVE" -C "$DB_DIR"
echo "Restored $DB_PATH from $ARCHIVE"
echo "Restart the application to pick up the restored database."