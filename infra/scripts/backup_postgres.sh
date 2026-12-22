#!/usr/bin/env bash
set -euo pipefail

# Encrypted PostgreSQL logical/physical backup helper for staging/production DR.
# Usage: DATABASE_URL=... BACKUP_PASSPHRASE_FILE=... ./infra/scripts/backup_postgres.sh

: "${DATABASE_URL:?DATABASE_URL must be set}"
: "${BACKUP_DIR:=./backups}"
: "${BACKUP_PASSPHRASE_FILE:?BACKUP_PASSPHRASE_FILE must be set}"

mkdir -p "${BACKUP_DIR}"
TS="$(date -u +%Y%m%dT%H%M%SZ)"
RAW_DUMP="${BACKUP_DIR}/barber_${TS}.dump"
ENC_DUMP="${RAW_DUMP}.gpg"

pg_dump --format=custom --no-owner --no-privileges --dbname="${DATABASE_URL}" --file="${RAW_DUMP}"
gpg --batch --yes --symmetric --cipher-algo AES256 --passphrase-file "${BACKUP_PASSPHRASE_FILE}" --output "${ENC_DUMP}" "${RAW_DUMP}"
rm -f "${RAW_DUMP}"
sha256sum "${ENC_DUMP}" > "${ENC_DUMP}.sha256"

echo "Encrypted backup created: ${ENC_DUMP}"
