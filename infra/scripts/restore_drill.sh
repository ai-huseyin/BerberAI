#!/usr/bin/env bash
set -euo pipefail

# Restore drill verification script: decrypts backup into isolated target DB and verifies PostGIS + Alembic + core tables.
# Usage: TARGET_DATABASE_URL=... ENC_DUMP=... BACKUP_PASSPHRASE_FILE=... ./infra/scripts/restore_drill.sh

: "${TARGET_DATABASE_URL:?TARGET_DATABASE_URL must be set (never point to production!)}"
: "${ENC_DUMP:?ENC_DUMP path must be set}"
: "${BACKUP_PASSPHRASE_FILE:?BACKUP_PASSPHRASE_FILE must be set}"

sha256sum -c "${ENC_DUMP}.sha256"
TMP_DUMP="$(mktemp /tmp/barber_restore_XXXXXX.dump)"
trap 'rm -f "${TMP_DUMP}"' EXIT

gpg --batch --yes --decrypt --passphrase-file "${BACKUP_PASSPHRASE_FILE}" --output "${TMP_DUMP}" "${ENC_DUMP}"
pg_restore --clean --if-exists --no-owner --no-privileges --dbname="${TARGET_DATABASE_URL}" "${TMP_DUMP}"

psql "${TARGET_DATABASE_URL}" -c "SELECT PostGIS_Version();"
psql "${TARGET_DATABASE_URL}" -c "SELECT version_num FROM alembic_version;"
psql "${TARGET_DATABASE_URL}" -c "SELECT count(*) AS users_count FROM users;"
psql "${TARGET_DATABASE_URL}" -c "SELECT count(*) AS bookings_count FROM bookings;"

echo "Restore drill verification completed successfully."
