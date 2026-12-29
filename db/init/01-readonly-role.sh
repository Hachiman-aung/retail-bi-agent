#!/bin/bash
# Runs once, the first time the Postgres volume is created.
# Creates a read-only role for the API. The seed job connects as the owner (POSTGRES_USER)
# and creates the tables; default privileges make every new table readable by retail_ro.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  CREATE ROLE retail_ro LOGIN PASSWORD '${RO_DB_PASSWORD}';
  GRANT CONNECT ON DATABASE "${POSTGRES_DB}" TO retail_ro;
  GRANT USAGE ON SCHEMA public TO retail_ro;
  ALTER DEFAULT PRIVILEGES FOR ROLE "${POSTGRES_USER}" IN SCHEMA public GRANT SELECT ON TABLES TO retail_ro;
  ALTER ROLE retail_ro SET default_transaction_read_only = on;
EOSQL
