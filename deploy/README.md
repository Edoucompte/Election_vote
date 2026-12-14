# Déploiement (Docker + gunicorn + nginx)

Push sur `main` → GitHub Actions construit l'image, la publie sur GHCR
(`ghcr.io/edoucompte/election_vote`), puis se connecte en SSH au serveur et
relance le conteneur. Les migrations sont appliquées au démarrage du conteneur.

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
```bash
sudo apt install postgresql
sudo -u postgres psql -c "CREATE USER election WITH PASSWORD '<mot_de_passe_fort>';"
sudo -u postgres psql -c "CREATE DATABASE election OWNER election;"
```
Autoriser le conteneur à s'y connecter :
- `postgresql.conf` : `listen_addresses = 'localhost,172.17.0.1'`
  (172.17.0.1 = passerelle docker0, vérifier avec `ip addr show docker0`)
- `pg_hba.conf` : `host  election  election  172.16.0.0/12  scram-sha-256`
- Pare-feu (si UFW) : `sudo ufw allow from 172.16.0.0/12 to any port 5432 proto tcp`
  (le port 5432 reste fermé depuis Internet)
- `sudo systemctl restart postgresql`

### Fichier `/opt/election_vote/.env`
Partir de `.env.example`, puis en production :
```
DEBUG=False
SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(50))">
ALLOWED_HOSTS=<api.example.com>,localhost
CSRF_TRUSTED_ORIGINS=https://<api.example.com>
CORS_ALLOWED_ORIGINS=https://<front.example.com>
DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_HOST=host.docker.internal
DJANGO_DB_PORT=5432
DJANGO_DB_NAME=election
DJANGO_DB_USER=election
DJANGO_DB_PASSWORD=<mot_de_passe_fort>
```
`chmod 600 /opt/election_vote/.env`. `localhost` dans `ALLOWED_HOSTS` sert au healthcheck.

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
# Rollback vers un commit précédent (si l'image est publique ou après docker login) :
IMAGE_TAG=sha-<commit_complet> docker compose up -d
```
