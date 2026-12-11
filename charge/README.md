# Test de charge d'Ikarama

Simule des centaines de collaborateurs qui utilisent Ikarama en même temps (Accueil, Mon temps, notifications,
feuilles, Rendement, Planning), pour savoir **à partir de combien de personnes** le serveur ralentit et **quelles pages**
ralentissent en premier. **Lecture seule** : rien n'est créé ni modifié. À lancer de préférence sur un serveur de
**test**, ou en dehors des heures de travail (le but est de pousser le serveur à bout).

## 1. Installer (sur un PC ou une machine qui voit le serveur, PAS forcément le serveur lui-même)

```bash
python3 -m venv venv-charge && . venv-charge/bin/activate
pip install locust==2.48.0 requests
```

## 2. Connexion des utilisateurs simulés

Au choix :

- **Comptes de test** (recommandé) : quelques comptes Keycloak de test, et dans Keycloak, sur le client utilisé,
  autoriser « Direct access grants » (à demander à l'équipe qui gère Keycloak) :
  ```bash
  export CHARGE_KEYCLOAK_URL="https://10.5.100.7:8443/realms/lalamby-prod"
  export CHARGE_CLIENT_ID="ikarama"
  export CHARGE_COMPTES="PR09001:motdepasse,PR09002:motdepasse"
  ```
- **Jetons déjà obtenus** (essai court) : copier un jeton depuis le navigateur (F12 > Application > Session storage >
  `ika_jeton_acces`) ; il expire au bout de quelques minutes :
  ```bash
  export CHARGE_JETONS="eyJ…"
  ```

## 3. Lancer

Avec l'interface web de Locust (http://localhost:8089) :

```bash
locust -f charge/locustfile.py --host http://10.5.120.15:4002
```

Ou directement, sans interface : 200 utilisateurs, arrivant 10 par seconde, pendant 5 minutes, avec un rapport :

```bash
locust -f charge/locustfile.py --host http://10.5.120.15:4002 --headless -u 200 -r 10 -t 5m --html rapport-charge.html
```

Monter par paliers (50, 100, 200, 300…) pour trouver le point où ça décroche.

## 4. Lire le résultat

Dans le rapport, pour chaque page :

- **Median / 95%ile** : temps de réponse (en ms) ; au-delà d'environ **1 000 ms au 95ᵉ centile**, l'attente se sent ;
- **Failures** : erreurs (doivent rester à 0) ;
- **RPS** : requêtes par seconde que le serveur tient.

Pendant le test, sur le serveur : `htop` (processeur, mémoire) et `sudo journalctl -u ikarama -f` (erreurs).
Si le processeur est à 100 % avec un seul processus : passer à plusieurs processus (docs/DEPLOIEMENT.md, section 10).
Envoyer le rapport (`rapport-charge.html`) pour savoir quelles pages optimiser.
