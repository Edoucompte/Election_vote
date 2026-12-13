#!/bin/sh
set -e

# Applique les migrations avant de démarrer (un seul conteneur api : pas de course)
python manage.py migrate --noinput

exec "$@"
