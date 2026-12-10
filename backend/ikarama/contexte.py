# backend/ikarama/contexte.py
"""La personne à l'origine de la requête en cours (pour les historiques enregistrés au niveau des données)."""
from contextvars import ContextVar

_utilisateur = ContextVar('utilisateur_courant', default=None)


def definir_utilisateur(user):
    _utilisateur.set(user if user is not None and getattr(user, 'is_authenticated', False) else None)


def employe_courant():
    """La fiche Employe de la personne connectée (ou None : tâche planifiée, commande, migration…)."""
    user = _utilisateur.get()
    return getattr(user, 'employe', None) if user is not None else None


class ContexteRequeteMiddleware:
    """Chaque requête repart sans personne connue (renseignée ensuite par l'authentification)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _utilisateur.set(None)
        try:
            return self.get_response(request)
        finally:
            _utilisateur.set(None)
