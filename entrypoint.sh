#!/bin/sh
set -e

# Les migrations ne sont pas lancées ici : c'est une étape du déploiement
# (voir .github/workflows/deploy.yml)
exec "$@"
