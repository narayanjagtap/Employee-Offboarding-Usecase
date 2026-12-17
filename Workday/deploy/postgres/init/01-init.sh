#!/bin/sh
# Runs once on first container start (empty volume). Creates the least-privilege app role and the test database.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE wdsim_app LOGIN PASSWORD '${WD_SIM_APP_DB_PASSWORD}';
GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO wdsim_app;
CREATE DATABASE workday_sim_test OWNER ${POSTGRES_USER};
GRANT CONNECT ON DATABASE workday_sim_test TO wdsim_app;
SQL
for db in "$POSTGRES_DB" workday_sim_test; do
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<SQL
GRANT USAGE ON SCHEMA public TO wdsim_app;
ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO wdsim_app;
ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO wdsim_app;
SQL
done
