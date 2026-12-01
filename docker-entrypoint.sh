#!/bin/sh
set -e

if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
    echo "Executando migrações do banco de dados..."
    python manage.py migrate --noinput
fi

exec "$@"
