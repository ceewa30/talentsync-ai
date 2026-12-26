#!/usr/bin/env bash
set -Eeuo pipefail
: "${APP_DB_PASSWORD:?APP_DB_PASSWORD is required}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=app_password="$APP_DB_PASSWORD" <<'SQL'
CREATE EXTENSION IF NOT EXISTS vector;
CREATE ROLE talentsync_user LOGIN PASSWORD :'app_password';
ALTER DATABASE talentsync_db OWNER TO talentsync_user;
SQL
