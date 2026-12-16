# API pour Vote privé en Django REST Framework (DRF)

## Requirements / Pré-requis

- Python 3.10+ et pip
- Django 5.2
- python-venv

  Assurez-vous de les installer sur votre machine avant le démarrage.

## Démarrage du projet

1.  ## Cloner le repo git via la commande :

    ```
    git clone git@github.com:Edoucompte/Election_vote.git

    ```

        Décompressez le fichier obtenu et ouvrez votre terminal dans le dossier racine

    du projet Election_vote.

2.  ## Créer un environnment virtuel

    Tapez la commamde suivante pour créer l'environnment virtuel:

    ```
    python -m venv env

    ```

    Activez le avec la commande, sous linux :

    ```
    source env/bin/activate  # Sous Windows : env\Scripts\activate

    ```

3.  ## Installation des dependances

    Pour démarrer ce projet vous aurez besoin d'installer les dépendances renseignées dans
    le fichier `requirements.txt` à la racine du projet.

    ```
    python -m pip install -r requirements.txt

    ```

4.  ## Migrations et Base de données

    Il faudra ensuite exécuter les migrations et créer la base de données

    ```
    python manage.py migrate

    ```

5.  ## Lancement

    Lancez à présent le serveur par la commande :

    ```
    python manage.py runserver

    ```

L'application est disponible sur le navigateur à l'adresse
`http://127.0.0.1:8000/api/`. La documentation swagger de l'API
est égalment disponible à l'adresse : `http://127.0.0.1:8000/wagger/schema`

## Déploiement Docker (production)

L'API est empaquetée dans une image Docker et servie par **gunicorn**, derrière
**nginx**. La base **PostgreSQL** est installée directement sur le serveur.

### Lancer l'image en local

```
docker build -t election_vote .
docker run --rm --env-file .env election_vote python manage.py migrate
docker run --rm -p 8000:8000 --env-file .env election_vote
```

La première commande `docker run` applique les migrations, la seconde lance
gunicorn sur le port 8000. Les fichiers statiques (admin, swagger) sont servis par whitenoise.

### Variables d'environnement utiles en production

Voir `.env.example`. En plus de la base de données et de `SECRET_KEY` :

- `DEBUG` : `False` en production (désactivé par défaut ; mettre `DEBUG=True` en local)
- `ALLOWED_HOSTS` : domaines autorisés, séparés par des virgules (garder `localhost` pour le healthcheck)
- `CSRF_TRUSTED_ORIGINS` : ex. `https://api.example.com`
- `CORS_ALLOWED_ORIGINS` : URL du front React
- `STATIC_URL` : optionnel, ex. `/django-static/` si le front utilise déjà `/static/`
- `WEB_CONCURRENCY` : nombre de workers gunicorn

### Déploiement continu

Chaque push sur `main` déclenche le workflow `.github/workflows/deploy.yml` :

1. construction de l'image et publication sur GHCR (`ghcr.io/edoucompte/election_vote`) ;
2. copie de `deploy/docker-compose.prod.yml` sur le serveur ;
3. connexion SSH et `docker compose pull` ;
4. migrations avec la nouvelle image (en cas d'échec, le déploiement s'arrête et
   l'ancienne version continue de tourner) ;
5. `docker compose up -d`, puis vérification que l'API répond.

Les fichiers de `vote/migrations/` doivent être commités : le serveur les
applique, il ne les génère pas. Après une modification des modèles, lancer
`python manage.py makemigrations` en local et commiter le résultat.

La préparation du serveur (Docker, PostgreSQL, fichier `.env`, nginx) et les
secrets GitHub à créer sont décrits dans [`deploy/README.md`](deploy/README.md).
La configuration nginx à compléter se trouve dans
[`deploy/nginx/election-api.conf`](deploy/nginx/election-api.conf).
