# Source from backend/: `. scripts/devenv.sh [test]` - exports WD_SIM_* for local (non-Docker) runs using ../.env.
set -a; . ../.env; set +a
_DB=${1:+workday_sim_test}; _DB=${_DB:-workday_sim}
export WD_SIM_DATABASE_URL="postgresql+psycopg://wdsim_app:${WD_SIM_APP_DB_PASSWORD}@127.0.0.1:5440/${_DB}"
export WD_SIM_MIGRATION_DATABASE_URL="postgresql+psycopg://wdsim_owner:${POSTGRES_PASSWORD}@127.0.0.1:5440/${_DB}"
export PGPASSWORD_OWNER="${POSTGRES_PASSWORD}"
[ -n "$1" ] && export WD_SIM_MODE=test
unset _DB
