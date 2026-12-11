# charge/locustfile.py — Test de charge d'Ikarama (Locust). Voir charge/README.md.
#
# Simule des utilisateurs qui consultent Ikarama comme au quotidien : Accueil, Mon temps, notifications, feuilles,
# Rendement, Planning. LECTURE SEULE par défaut : rien n'est créé ni modifié.
# À lancer de préférence sur un serveur de TEST (ou en dehors des heures de travail) : le but est de le pousser à bout.
#
# Connexion (une des deux) :
#   CHARGE_COMPTES="PR00001:motdepasse,PR00002:motdepasse"   comptes de test Keycloak (flux « Direct access grants »
#                                                             autorisé sur le client CHARGE_CLIENT_ID)
#   CHARGE_JETONS="eyJ…,eyJ…"                                jetons déjà obtenus (essais courts : ils expirent vite)
import os
import random
import threading
from datetime import date, timedelta

import requests
from locust import HttpUser, between, events, task

COMPTES = [c.split(':', 1) for c in os.getenv('CHARGE_COMPTES', '').split(',') if ':' in c]
JETONS = [j.strip() for j in os.getenv('CHARGE_JETONS', '').split(',') if j.strip()]
KEYCLOAK = os.getenv('CHARGE_KEYCLOAK_URL', '').rstrip('/')          # ex. https://10.5.100.7:8443/realms/lalamby-prod
CLIENT_ID = os.getenv('CHARGE_CLIENT_ID', 'ikarama')
VERIFIER_CERTIFICAT = os.getenv('CHARGE_VERIFIER_CERTIFICAT', 'non').lower() not in ('non', '0', 'false')
_verrou = threading.Lock()
_suivant = 0


def jeton_suivant():
    """Un jeton pour chaque utilisateur simulé, en tournant sur les comptes (ou jetons) fournis."""
    global _suivant
    with _verrou:
        _suivant += 1
        rang = _suivant
    if JETONS:
        return JETONS[rang % len(JETONS)]
    identifiant, mot_de_passe = COMPTES[rang % len(COMPTES)]
    reponse = requests.post(f'{KEYCLOAK}/protocol/openid-connect/token', verify=VERIFIER_CERTIFICAT, timeout=15, data={
        'grant_type': 'password', 'client_id': CLIENT_ID, 'username': identifiant, 'password': mot_de_passe, 'scope': 'openid'})
    reponse.raise_for_status()
    return reponse.json()['access_token']


@events.test_start.add_listener
def verifier(environment, **kwargs):
    if not JETONS and not (COMPTES and KEYCLOAK):
        raise SystemExit('Renseignez CHARGE_JETONS, ou CHARGE_COMPTES et CHARGE_KEYCLOAK_URL (voir charge/README.md).')


class UtilisateurIkarama(HttpUser):
    """Un collaborateur : il ouvre une page, la lit quelques secondes, puis passe à une autre."""
    wait_time = between(2, 8)

    def on_start(self):
        self.client.headers['Authorization'] = f'Bearer {jeton_suivant()}'
        self.client.verify = VERIFIER_CERTIFICAT
        moi = self.client.get('/api/auth/moi/', name='Connexion (moi)')
        self.feuilles = []
        if moi.ok:
            reponse = self.client.get('/api/gsheets/feuilles/?page=1&page_size=25', name='Mes feuilles')
            if reponse.ok:
                self.feuilles = [f['id'] for f in reponse.json().get('results', [])]

    @staticmethod
    def semaine():
        lundi = date.today() - timedelta(days=date.today().weekday())
        return lundi.isoformat(), (lundi + timedelta(days=6)).isoformat()

    @task(5)
    def accueil(self):
        self.client.get('/api/accueil/', name='Accueil')

    @task(4)
    def notifications(self):
        self.client.get('/api/notifications/?page=1&page_size=10', name='Notifications')

    @task(5)
    def mon_temps(self):
        debut, fin = self.semaine()
        self.client.get(f'/api/pointages/?debut={debut}&fin={fin}&page=1&page_size=50', name='Mon temps')
        self.client.get(f'/api/pointages/resume/?debut={debut}&fin={fin}', name='Mon temps (résumé)')

    @task(4)
    def feuilles(self):
        self.client.get('/api/gsheets/feuilles/?page=1&page_size=10', name='Mes feuilles')

    @task(4)
    def une_feuille(self):
        if self.feuilles:
            feuille = random.choice(self.feuilles)
            self.client.get(f'/api/gsheets/lignes/?feuille={feuille}&page=1&page_size=25', name='Une feuille (lignes)')

    @task(2)
    def rendement_globale(self):
        self.client.get('/api/rendements/analyse/options/', name='Rendement (filtres)')
        self.client.get('/api/rendements/globale/', name='Rendement Globale')

    @task(2)
    def planning(self):
        lundi, _ = self.semaine()
        self.client.get(f'/api/planning/semaine/?semaine={lundi}', name='Planning Projet')
