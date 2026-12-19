#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(id -u)" -ne 0 || { echo "Ejecuta como usuario de servicio sin privilegios."; exit 1; }
test -f manage.py
test ! -e .env || { echo "Retira el .env de desarrollo antes de preparar el VPS."; exit 1; }
: "${DJANGO_SETTINGS_MODULE:?Carga las variables del entorno de producción}"
test "$DJANGO_SETTINGS_MODULE" = config.production
test -d "$NEXUS_STATIC_ROOT"
test -d "$NEXUS_MEDIA_ROOT"
umask 022
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python manage.py check --deploy
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py migrate --plan
if [[ "${1:-}" == "--aplicar" ]]; then
    .venv/bin/python manage.py migrate --noinput
    .venv/bin/python manage.py collectstatic --noinput
fi
