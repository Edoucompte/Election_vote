# syntax=docker/dockerfile:1

# --- Étape 1 : installation des dépendances dans un virtualenv ---
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install -r /tmp/requirements.txt


# --- Étape 2 : image d'exécution ---
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Utilisateur non-root
RUN groupadd --system app && useradd --system --gid app --home-dir /app app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY . .

# Fichiers statiques (admin, swagger) servis par whitenoise.
# Clé factice : collectstatic n'a besoin ni de la base ni des vrais secrets.
RUN SECRET_KEY=collectstatic-only DJANGO_DB_ENGINE=django.db.backends.postgresql \
    python manage.py collectstatic --noinput \
    && chmod +x /app/entrypoint.sh

USER app

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["gunicorn", "core.wsgi:application", "--config", "gunicorn.conf.py"]
