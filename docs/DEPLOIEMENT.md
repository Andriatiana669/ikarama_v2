# Mise en production (Linux, nginx)

Ce guide décrit une installation sur un serveur Linux (Debian / Ubuntu) avec nginx devant l'application.
Adapter les chemins, l'utilisateur système et les noms de domaine à votre serveur.

```
Navigateur ──HTTPS──> nginx ──┬── /            fichiers du frontend (frontend/build)
                              ├── /api/  /admin/ /static/  ──> Daphne (127.0.0.1:4000)
                              └── /ws/   (WebSocket)        ──> Daphne (127.0.0.1:4000)
                                         Daphne ──> PostgreSQL, Redis (facultatif)
```

## 1. Prérequis

- Python 3.10+, Node.js 20+ (seulement pour construire le frontend), PostgreSQL, nginx.
- **Redis** (facultatif) : `sudo apt install redis-server`. Obligatoire dès qu'on lance **plusieurs processus** serveur.
- Un certificat HTTPS (le WebSocket passe alors en `wss://`).

## 2. Installation

```bash
sudo mkdir -p /opt/ikarama && sudo chown $USER /opt/ikarama
git clone <dépôt> /opt/ikarama && cd /opt/ikarama
cp .env.example .env && nano .env        # voir la section 3

cd backend
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser          # compte de secours (/admin/)

cd ../frontend
npm ci && npm run build                   # produit frontend/build
```

## 3. Réglages de production (`.env`)

| Variable | Valeur conseillée |
|---|---|
| `DEBUG` | `False` |
| `SECRET_KEY` | une valeur longue et propre à ce serveur |
| `ALLOWED_HOSTS` | `ikarama.exemple.mg` (le nom du site) |
| `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` | `https://ikarama.exemple.mg` |
| `HTTPS` | `True` |
| `CA_BUNDLE` | `systeme` ou le chemin d'un `.pem` (recommandé). `desactive` est accepté (aucune vérification des certificats de Keycloak et de l'API RH) : c'est alors à l'équipe de déploiement de gérer ce risque ; un avertissement s'affiche au démarrage et dans Paramètres > Contrôles de cohérence |
| `VITE_BACKEND_URL` | `https://ikarama.exemple.mg` (même adresse : nginx répartit) |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` si Redis est installé, sinon vide |
| `VITE_WS_URL` | vide (déduit de `VITE_BACKEND_URL`), ou `wss://…` si le WebSocket a une autre adresse |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `URL_APPLICATION` | serveur d'envoi et adresse du site |

Les variables `VITE_*` sont lues **au moment du `npm run build`** : reconstruire le frontend après les avoir changées.

## 4. Service du serveur (systemd)

`/etc/systemd/system/ikarama.service` :

```ini
[Unit]
Description=Ikarama (Daphne : HTTP et WebSocket)
After=network.target postgresql.service redis-server.service

[Service]
User=ikarama
WorkingDirectory=/opt/ikarama/backend
ExecStart=/opt/ikarama/backend/venv/bin/daphne -b 127.0.0.1 -p 4000 ikarama.asgi:application
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ikarama
sudo systemctl status ikarama
```

**Un seul processus Daphne** suffit pour quelques dizaines d'utilisateurs, et fonctionne sans Redis.
Pour plusieurs processus (par exemple `uvicorn ikarama.asgi:application --workers 4`), **Redis est obligatoire**.

## 5. nginx

`/etc/nginx/sites-available/ikarama` :

```nginx
map $http_upgrade $connection_upgrade { default upgrade; '' close; }

server {
    listen 443 ssl;
    server_name ikarama.exemple.mg;
    ssl_certificate     /etc/ssl/ikarama/fullchain.pem;
    ssl_certificate_key /etc/ssl/ikarama/privkey.pem;
    client_max_body_size 10m;                 # imports Excel (5 Mo maximum côté application)

    root /opt/ikarama/frontend/build;
    location / { try_files $uri $uri/ /index.html; }

    location ~ ^/(api|admin|static)/ {
        proxy_pass http://127.0.0.1:4000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 180s;               # imports volumineux
    }

    # WebSocket (temps réel)
    location /ws/ {
        proxy_pass http://127.0.0.1:4000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;              # connexion longue
    }
}
server { listen 80; server_name ikarama.exemple.mg; return 301 https://$host$request_uri; }
```

```bash
sudo ln -s /etc/nginx/sites-available/ikarama /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

**Vérifier le temps réel** : ouvrir une feuille ; l'icône éclair à côté de « En direct » doit apparaître.
Sans elle, l'application fonctionne quand même (interrogation toutes les 4 s) : vérifier le bloc `location /ws/`.

## 6. Tâches planifiées (crontab)

`crontab -e` avec l'utilisateur du service :

```cron
0 8 * * 1-5  cd /opt/ikarama/backend && venv/bin/python manage.py envoyer_rappels --veille     >> /var/log/ikarama/rappels.log 2>&1
0 15 * * 5   cd /opt/ikarama/backend && venv/bin/python manage.py envoyer_rappels --semaine    >> /var/log/ikarama/rappels.log 2>&1
0 17 * * *   cd /opt/ikarama/backend && venv/bin/python manage.py envoyer_recapitulatif        >> /var/log/ikarama/emails.log 2>&1
30 1 * * *   pg_dump -Fc ikarama > /sauvegardes/ikarama-$(date +\%F).dump
```

Essayer d'abord chaque commande avec `--simulation`.

## 7. Mettre à jour

```bash
cd /opt/ikarama && git pull
cd backend && . venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test                     # facultatif, sur une copie de la base
cd ../frontend && npm ci && npm run build
sudo systemctl restart ikarama
```

Branches : `develop` déploie le serveur de test, `main` la production.

## 8. Sauvegarde et restauration

- Base : `pg_dump -Fc ikarama > ikarama.dump` ; restauration : `pg_restore -c -d ikarama ikarama.dump`.
- Conserver aussi le fichier `.env` (en lieu sûr : il contient les secrets).
- Tester une restauration de temps en temps, sur un autre serveur.

## 9. Nouveau serveur : liste de contrôle

Tout ce qui concerne **Ikarama** (code, dépendances, configuration Django, délais Redis, cache tolérant) est dans le
dépôt et s'installe à chaque déploiement. Sur un **nouveau serveur**, seuls les réglages **du système** sont à refaire :

1. **Disque** : vérifier que tout l'espace est utilisé (`sudo vgs` : si `VFree` > 0,
   `sudo lvextend -l +100%FREE -r /dev/ubuntu-vg/ubuntu-lv`).
2. **Journaux système** limités : `SystemMaxUse=500M` dans `/etc/systemd/journald.conf`, puis
   `sudo systemctl restart systemd-journald`.
3. **PostgreSQL** : base et utilisateur (section 2), restauration d'une sauvegarde si besoin (section 8).
4. **Redis** (facultatif, voir section 4) : `sudo apt install redis-server`, puis sans écriture sur le disque :
   `redis-cli config set save "" && redis-cli config set stop-writes-on-bgsave-error no && redis-cli config rewrite`.
   Sans Redis : laisser `REDIS_URL` vide (un seul processus Daphne).
5. **`.env`** : recopier celui de l'ancien serveur et adapter `HOTE`, `FRONTEND_URL`, `ALLOWED_HOSTS`, la base,
   `REDIS_URL` (jamais dans Git).
6. **Service** `ikarama` (section 4), **nginx** (section 5, avec `deploiement/nginx-ikarama.conf`), **pare-feu**
   (port 4002), **tâches planifiées** (section 6).
7. **CI/CD** : installer le runner GitHub sur le nouveau serveur (voir `docs/CI-CD.md`) et autoriser
   `sudo systemctl restart ikarama` sans mot de passe.
8. **Vérifier** : `df -h /`, `free -h`, `redis-cli ping` (PONG), `systemctl status ikarama`, puis l'application dans le
   navigateur.

## 10. Plusieurs processus (centaines d'utilisateurs)

Un processus Daphne traite le code de Django **une requête à la fois** : au-delà de quelques dizaines d'utilisateurs
actifs en même temps, les pages attendent leur tour (essai de charge : 60 utilisateurs, médiane 66 ms ; 200
utilisateurs, médiane 3 s avec un seul processus). On lance alors **plusieurs processus** (un par processeur environ),
que nginx se partage. **Redis est obligatoire** dans ce mode (temps réel et cache partagés).

1. **Mesurer d'abord** avec le test de charge (`charge/README.md`) pour savoir si c'est nécessaire.
2. **Machine** : 4 processeurs et 8 Go de mémoire recommandés pour 4 processus.
3. **`.env`** : `PROCESSUS=4` et `REDIS_URL=redis://127.0.0.1:6379/0` (sans Redis, Ikarama refuse de démarrer avec
   un message clair).
4. **Services** (remplacent le service `ikarama`) :
   ```bash
   sudo cp deploiement/ikarama@.service /etc/systemd/system/ && sudo systemctl daemon-reload
   sudo systemctl disable --now ikarama
   for p in 4000 4001 4002 4003; do sudo systemctl enable --now ikarama@$p; done
   ```
5. **nginx** : dans `deploiement/nginx-ikarama.conf`, décommenter `server 127.0.0.1:4001;` à `4003` dans le bloc
   `upstream ikarama_serveurs`, recopier le fichier et `sudo nginx -t && sudo systemctl reload nginx`.
6. **Déploiement automatique** : dans GitHub, *Settings > Secrets and variables > Actions > Variables*, créer
   `IKARAMA_SERVICE` = `ikarama@4000 ikarama@4001 ikarama@4002 ikarama@4003` (les processus sont redémarrés l'un après
   l'autre : le site reste disponible pendant le déploiement), et autoriser leur redémarrage sans mot de passe :
   ```bash
   echo 'user ALL=(root) NOPASSWD: /usr/bin/systemctl restart ikarama, /usr/bin/systemctl restart ikarama@*' | sudo tee /etc/sudoers.d/ikarama
   sudo chmod 440 /etc/sudoers.d/ikarama && sudo visudo -c
   ```
7. **Vérifier** : `systemctl status 'ikarama@*'`, puis refaire le test de charge et comparer.

## 11. Exports automatiques vers des dossiers partagés du réseau

Chaque jour, à l'heure réglée dans **Paramètres > Exports automatiques**, dans **deux emplacements** :

| Emplacement (`.env`) | Contenu |
|---|---|
| `EXPORTS_DOSSIER_BASE` | sauvegarde complète de la base, `AAAA-MM-JJ/ikarama-base-HHMM.dump` (restaurable avec `pg_restore`), dossiers supprimés après la durée de conservation |
| `EXPORTS_DOSSIER_EXCEL` | `ikarama-feuilles.xlsx`, `ikarama-pointages.xlsx`, `ikarama-tableau-suivi.xlsx` : **noms fixes, remplacés chaque jour** (pour Power BI) |

Les fichiers Excel sont écrits sous un nom temporaire puis remplacés d'un seul coup : Power BI ne lit jamais un fichier
à moitié écrit. Si un fichier est ouvert (Excel) au moment de l'export, il ne peut pas être remplacé : le journal le
signale et l'export est retenté au passage suivant (15 minutes). Une seule variable `EXPORTS_DOSSIER` suffit si les
deux vont au même endroit. Le serveur **monte les partages** comme des dossiers locaux : les mots de passe restent dans
un fichier système protégé, jamais dans Ikarama.

1. **Partages** (service informatique) : un dossier pour les sauvegardes (accès très restreint) et un pour les
   fichiers Excel (lu par Power BI), réservés aux personnes autorisées (données personnelles), et un compte de service
   qui peut y écrire.
2. **Monter les partages** sur le serveur (même compte de service pour les deux, par exemple) :
   ```bash
   sudo apt install cifs-utils
   sudo mkdir -p /mnt/ikarama-sauvegardes /mnt/ikarama-powerbi
   sudo tee /etc/ikarama-partage.cred > /dev/null <<'FIN'
   username=COMPTE_DE_SERVICE
   password=MOT_DE_PASSE
   domain=DOMAINE
   FIN
   sudo chmod 600 /etc/ikarama-partage.cred
   OPTIONS='credentials=/etc/ikarama-partage.cred,uid=user,gid=user,file_mode=0640,dir_mode=0750,_netdev,nofail'
   echo "//SERVEUR/Sauvegardes/Ikarama /mnt/ikarama-sauvegardes cifs $OPTIONS 0 0" | sudo tee -a /etc/fstab
   echo "//SERVEUR/PowerBI/Ikarama /mnt/ikarama-powerbi cifs $OPTIONS 0 0" | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount -a && df -h /mnt/ikarama-sauvegardes /mnt/ikarama-powerbi
   ```
3. **`.env`** : `EXPORTS_DOSSIER_BASE=/mnt/ikarama-sauvegardes` et `EXPORTS_DOSSIER_EXCEL=/mnt/ikarama-powerbi`, puis
   `sudo systemctl restart ikarama` (la page doit afficher les deux emplacements « Accessible en écriture »).
4. **Planification** (vérifie toutes les 15 minutes s'il est l'heure de l'export du jour). Les commandes utilisent des
   chemins complets : elles fonctionnent depuis n'importe quel dossier.
   ```bash
   sudo cp /home/user/projets/ikarama_v2/deploiement/ikarama-exports.service /home/user/projets/ikarama_v2/deploiement/ikarama-exports.timer /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now ikarama-exports.timer
   systemctl list-timers ikarama-exports.timer        # doit afficher la prochaine vérification
   ```
   « Unit ikarama-exports.timer does not exist » : la copie a échoué (fichiers absents ou chemin relatif lancé depuis
   un autre dossier) ; vérifier avec `ls /etc/systemd/system/ikarama-exports.*` et refaire la copie ci-dessus.
5. **Essai** : bouton « Lancer maintenant » de la page, ou
   `cd /home/user/projets/ikarama_v2/backend && venv/bin/python manage.py exporter_automatique --maintenant`.

### Essai dans la VM (VirtualBox)

- **Dossiers dans la VM** (le plus simple) :
  ```bash
  mkdir -p /home/user/exports/sauvegardes /home/user/exports/powerbi
  ```
  puis dans le `.env` : `EXPORTS_DOSSIER_BASE=/home/user/exports/sauvegardes` et
  `EXPORTS_DOSSIER_EXCEL=/home/user/exports/powerbi`, et `sudo systemctl restart ikarama`.
- **Dossier partagé hors de la VM** (ton PC Windows ou un serveur de fichiers, joignable depuis la VM) : sur Windows,
  partager le dossier (clic droit > Propriétés > Partage), noter son chemin `\\NOM_DU_PC\Partage` ou
  `\\ADRESSE_IP\Partage`, vérifier depuis la VM que le PC répond (`ping ADRESSE_IP`), puis suivre l'étape 2 ci-dessus
  avec `//ADRESSE_IP/Partage` à la place de `//SERVEUR/...` et un compte Windows autorisé sur ce partage. Le pare-feu
  Windows doit autoriser le « Partage de fichiers et d'imprimantes ».

**Power BI** : source « Excel » sur le chemin réseau du fichier (ex. `\\SERVEUR\PowerBI\Ikarama\ikarama-pointages.xlsx`),
onglet « Pointages » (nom fixe). Pour les feuilles, choisir la présentation **« Un seul tableau »** (les onglets
changent quand une feuille est ajoutée ou renommée). Programmer l'actualisation Power BI **après** l'heure de l'export
(ex. export à 2 h, actualisation à 6 h) ; dans le service Power BI, une passerelle de données (gateway) est nécessaire
pour lire un dossier du réseau (service informatique).

L'accès à la page se donne par le module « Paramètres > Exports automatiques » (Voir, Modifier). Restaurer une
sauvegarde : section 8, avec le fichier `.dump` du jour voulu.
