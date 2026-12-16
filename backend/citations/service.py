# backend/citations/service.py
"""
Citation de l'Accueil : tirée au hasard POUR CHAQUE PERSONNE parmi les citations actives. Chacun la garde pendant la
durée réglée dans Paramètres > Citations (minutes, heures, jours), ou en change à chaque ouverture de l'Accueil.
Le tirage est déterminé par (personne, période) : rien à enregistrer, et la même citation tant que la période dure.
"""
import hashlib
import random
from datetime import datetime

from ikarama.temps import maintenant

from .models import Citation, ParametresCitations

MINUTES_PAR_UNITE = {'minutes': 1, 'heures': 60, 'jours': 24 * 60}


def periode(instant, parametres):
    """Numéro de la période en cours (les jours commencent à minuit, heure locale)."""
    if parametres.unite == ParametresCitations.JOURS:
        return instant.date().toordinal() // max(1, parametres.duree)
    minutes = int((instant.replace(tzinfo=None) - datetime(2000, 1, 1)).total_seconds() // 60)   # heure locale
    return minutes // (max(1, parametres.duree) * MINUTES_PAR_UNITE[parametres.unite])


def citation_pour(employe_id=None, instant=None):
    citations = list(Citation.objects.filter(actif=True).order_by('id').values('id', 'texte', 'auteur'))
    if not citations:
        return None
    parametres = ParametresCitations.actuels()
    if parametres.unite == ParametresCitations.OUVERTURE:
        return random.choice(citations)
    graine = f'{employe_id or 0}-{periode(instant or maintenant(), parametres)}'
    return citations[int(hashlib.sha256(graine.encode()).hexdigest(), 16) % len(citations)]


def citation_du_jour(jour=None):
    """Aperçu (Paramètres > Citations) : la citation d'une personne « type » pour la période en cours."""
    return citation_pour(None)
