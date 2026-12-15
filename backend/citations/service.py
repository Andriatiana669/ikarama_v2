# backend/citations/service.py
"""Citation du jour : tirée au hasard parmi les citations actives, la même pour tout le monde toute la journée."""
import hashlib

from ikarama.temps import aujourdhui

from .models import Citation


def citation_du_jour(jour=None):
    citations = list(Citation.objects.filter(actif=True).order_by('id').values('id', 'texte', 'auteur'))
    if not citations:
        return None
    jour = jour or aujourdhui()
    # Tirage stable sur la journée (et différent d'un jour à l'autre), sans rien enregistrer
    graine = int(hashlib.sha256(jour.isoformat().encode()).hexdigest(), 16)
    return citations[graine % len(citations)]
