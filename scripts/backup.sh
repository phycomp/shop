#!/usr/bin/env bash
# Daily SQLite backup: tar.gz data/mall.db with 14-day retention.
set -euo pipefail

DB_PATH="${DB_PATH:-/app/data/mall.db}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

mkdir -p "$BACKUP_DIR"
TS="$(date +%Y%m%d_%H%M%S)"
ARCHIVE="$BACKUP_DIR/mall-$TS.db.tar.gz"

tar -czf "$ARCHIVE" -C "$(dirname "$DB_PATH")" "$(basename "$DB_PATH")"
echo "Backup created: $ARCHIVE"

# Retention: keep last N archives
ls -1t "$BACKUP_DIR"/mall-*.db.tar.gz 2>/dev/null | tail -n +$((RETENTION_DAYS + 1)) | xargs -r rm -f