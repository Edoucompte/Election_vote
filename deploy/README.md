# Déploiement (Docker + gunicorn + nginx)

Push sur `main` → GitHub Actions construit l'image, la publie sur GHCR
(`ghcr.io/edoucompte/election_vote`), puis se connecte en SSH au serveur et
applique les migrations avec la nouvelle image, puis relance le conteneur. Si une
migration échoue, le déploiement s'arrête et l'ancien conteneur reste en place.

## 1. Préparer le serveur (une seule fois)

### Docker
```bash
curl -fsSL https://get.docker.com | sh
sudo adduser deploy && sudo usermod -aG docker deploy   # utilisateur dédié au déploiement
sudo mkdir -p /opt/election_vote && sudo chown deploy: /opt/election_vote
getent group docker   # doit lister deploy
```
Le message « rootless mode / Docker daemon attack surface » affiché en fin
d'installation est normal : voir « Sécuriser l'accès SSH » ci-dessous.

### Clé SSH dédiée à la CI
Sur ta machine : `ssh-keygen -t ed25519 -f election_deploy -C github-actions`
- `election_deploy.pub` → `/home/deploy/.ssh/authorized_keys` sur le serveur
- `election_deploy` (privée) → secret GitHub `SSH_PRIVATE_KEY`
- Empreinte d'hôte : `ssh-keyscan -p <port> <serveur>` → secret `SSH_FINGERPRINT`
  (au format `SHA256:...` : `ssh-keyscan <serveur> | ssh-keygen -lf -`)

### Sécuriser l'accès SSH

Être membre du groupe `docker` équivaut à être root : l'accès au compte `deploy`
doit donc être verrouillé. Garder une session SSH ouverte pendant toute la
manipulation.

**Restreindre uniquement l'utilisateur `deploy`** (ton propre accès ne change pas).
Ajouter **à la fin** de `/etc/ssh/sshd_config` :
```
Match User deploy
    PasswordAuthentication no
    AllowTcpForwarding no
    X11Forwarding no
    PermitTTY no
```
Puis vérifier et appliquer :
```bash
sudo sshd -t                                            # aucune sortie = syntaxe OK
sudo sshd -T -C user=deploy,host=test,addr=1.2.3.4 \
  | grep -E "passwordauthentication|permittty|allowtcpforwarding"   # doit afficher "no"
sudo systemctl reload ssh                               # ou "sshd" selon la distribution
```
Tester depuis un **nouveau** terminal que ton propre accès fonctionne toujours.
Une fois la clé de la CI installée :
```bash
ssh -i election_deploy deploy@<serveur> 'docker ps'   # OK
ssh -i election_deploy deploy@<serveur>               # échoue (pas de TTY) : normal
```

**Bloquer la force brute avec fail2ban :**
```bash
sudo apt install fail2ban python3-systemd
```
Créer `/etc/fail2ban/jail.local` (ne jamais modifier `jail.conf`) :
```ini
[DEFAULT]
bantime  = 1h
findtime = 10m
maxretry = 5
# Adresses jamais bannies : ajouter son IP fixe si on en a une
ignoreip = 127.0.0.1/8 ::1

[sshd]
enabled = true
backend = systemd
# port = 2222   # seulement si SSH n'écoute pas sur le port 22
```
```bash
sudo systemctl enable --now fail2ban && sudo systemctl restart fail2ban
sudo fail2ban-client status sshd                    # état et IP bannies
sudo fail2ban-client set sshd unbanip <ip>          # débannir une IP
```
`backend = systemd` est nécessaire sur Debian 12 / Ubuntu 24.04 (plus de
`/var/log/auth.log`). La CI se connecte par clé : elle n'est pas concernée.

### PostgreSQL (sur l'hôte)
Docker doit être installé avant (l'interface `docker0` est nécessaire).
Remplacer `<ver>` par la version majeure affichée par `psql --version` (ex. 16).

**1. Installation**
```bash
sudo apt update && sudo apt install postgresql
psql --version
```

**2. Utilisateur et base** — générer un mot de passe fort (lettres et chiffres
uniquement, à reporter dans le `.env`) puis le saisir quand il est demandé :
```bash
openssl rand -base64 32 | tr -d '/+='
sudo -u postgres createuser --pwprompt election
sudo -u postgres createdb --owner=election election
```

**3. Écouter sur l'interface Docker** — `/etc/postgresql/<ver>/main/postgresql.conf` :
```
listen_addresses = 'localhost,172.17.0.1'
```
(172.17.0.1 = passerelle docker0, vérifier avec `ip -4 addr show docker0`)

Démarrer PostgreSQL **après** Docker, sinon l'adresse 172.17.0.1 n'existe pas
encore au boot : `sudo systemctl edit postgresql@<ver>-main` et ajouter
```
[Unit]
After=docker.service
Wants=docker.service
```

**4. Autoriser les conteneurs** — à la fin de `/etc/postgresql/<ver>/main/pg_hba.conf` :
```
host    election    election    172.16.0.0/12    scram-sha-256
```

**5. Redémarrer et vérifier**
```bash
sudo systemctl restart postgresql
sudo ss -ltnp | grep 5432
```
Attendu : uniquement `127.0.0.1:5432`, `172.17.0.1:5432` et `[::1]:5432`.
Jamais `0.0.0.0:5432` ni `[::]:5432` (base exposée sur Internet).

**6. Pare-feu** — si `sudo ufw status` affiche `active` :
```bash
sudo ufw allow from 172.16.0.0/12 to 172.17.0.1 port 5432 proto tcp
```

**7. Tester depuis un conteneur** (réseau séparé, comme docker compose) :
```bash
docker network create pgtest
docker run --rm -it --network pgtest --add-host=host.docker.internal:host-gateway \
  postgres:16-alpine psql -h host.docker.internal -U election -d election -c "select 1"
docker network rm pgtest
```
En cas d'échec : `no pg_hba.conf entry` → étape 4 ; `Connection refused` →
étape 3 ; délai dépassé (timeout) → étape 6.

**Accès depuis son poste (pgAdmin, DBeaver, psql)** — le port 5432 reste fermé
à Internet : on passe par un tunnel SSH avec **son propre utilisateur** (pas
`deploy`, qui n'a pas le droit d'ouvrir de tunnel). Côté serveur, la connexion
arrive de `127.0.0.1`, déjà autorisé par défaut dans `pg_hba.conf`.

- *Tunnel intégré à pgAdmin* (Register → Server) :
  - onglet **Connection** : Host `127.0.0.1` (vu depuis le serveur), Port `5432`,
    base `election`, utilisateur `election` + son mot de passe ;
  - onglet **SSH Tunnel** : activé, Tunnel host = IP/domaine du serveur, port SSH,
    Username = son utilisateur, Identity file = `~/.ssh/id_ed25519`.
- *Tunnel manuel* (tout client) : garder ce terminal ouvert
  ```bash
  ssh -N -L 5433:127.0.0.1:5432 <ton_user>@<serveur>
  ```
  puis se connecter à `localhost:5433` (5433 évite un conflit avec un PostgreSQL local).

### Fichier `/opt/election_vote/.env`
**À créer à la main sur le serveur** : la CI ne le crée ni ne le modifie (elle ne
copie que `docker-compose.yml`), les secrets ne transitent donc pas par GitHub.
Toute modification se fait sur le serveur, puis `docker compose up -d` pour
l'appliquer.

```bash
sudo -iu deploy   # ou en tant que propriétaire de /opt/election_vote
nano /opt/election_vote/.env
chmod 600 /opt/election_vote/.env
```
Partir de `.env.example`, puis en production :
```
DEBUG=False
SECRET_KEY=<openssl rand -base64 48 | tr -d '/+='>
ALLOWED_HOSTS=<api.example.com>,localhost
CSRF_TRUSTED_ORIGINS=https://<api.example.com>
CORS_ALLOWED_ORIGINS=https://<front.example.com>
DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_HOST=host.docker.internal
DJANGO_DB_PORT=5432
DJANGO_DB_NAME=election
DJANGO_DB_USER=election
DJANGO_DB_PASSWORD=<mot de passe de l'étape 2>
```
`localhost` dans `ALLOWED_HOSTS` sert au healthcheck.

### nginx
Voir `deploy/nginx/election-api.conf` (option A : même domaine que le front,
option B : sous-domaine). Puis `sudo nginx -t && sudo systemctl reload nginx`.

## 2. Secrets GitHub

Settings → Environments → `production` → secrets :

| Secret            | Exemple                    |
|-------------------|----------------------------|
| `SSH_HOST`        | `203.0.113.10`             |
| `SSH_PORT`        | `22`                       |
| `SSH_USER`        | `deploy`                   |
| `SSH_PRIVATE_KEY` | contenu de `election_deploy` |
| `SSH_FINGERPRINT` | `SHA256:...`               |
| `DEPLOY_PATH`     | `/opt/election_vote`       |

Aucun token GHCR à créer : le workflow utilise le `GITHUB_TOKEN` éphémère du job.

## 3. Opérations courantes (sur le serveur)

```bash
cd /opt/election_vote
docker compose logs -f api
docker compose exec api python manage.py createsuperuser
docker compose exec api python manage.py showmigrations          # état des migrations
docker compose run --rm api python manage.py migrate --noinput   # les appliquer à la main
# Rollback vers un commit précédent (si l'image est publique ou après docker login) :
IMAGE_TAG=sha-<commit_complet> docker compose up -d
```
