# backend/marches/membres.py
"""
Membres d'une affaire : permanents et renforts (Affaire.membres = tous, Affaire.membres_renfort = les renforts).
Chaque ajout, retrait ou passage permanent <-> renfort est historisé (HistoriqueMembre).

type_a_la_date() : le type d'une personne sur une affaire à une date, d'après l'historique ; c'est ce que compte le
Rendement (filtre « Type de membre »), pour que le travail fait en renfort reste compté en renfort.
Une personne qui n'est pas membre en renfort à cette date (responsable, non-membre) est comptée « Permanent ».
"""
from collections import defaultdict
from datetime import datetime, time

from .models import HistoriqueMembre

PERMANENT, RENFORT = HistoriqueMembre.PERMANENT, HistoriqueMembre.RENFORT


def types_actuels(affaire):
    renforts = set(affaire.membres_renfort.values_list('pk', flat=True))
    return {pk: (RENFORT if pk in renforts else PERMANENT) for pk in affaire.membres.values_list('pk', flat=True)}


def enregistrer_changements(affaire, avant, apres, auteur=None):
    """avant / apres : {employe_id: type}. Inscrit les ajouts, retraits et changements de type."""
    evenements = []
    for pk in set(avant) | set(apres):
        a, n = avant.get(pk), apres.get(pk)
        if a == n:
            continue
        action = HistoriqueMembre.AJOUT if a is None else HistoriqueMembre.RETRAIT if n is None else HistoriqueMembre.CHANGEMENT
        evenements.append(HistoriqueMembre(affaire=affaire, employe_id=pk, action=action, ancien_type=a or '', nouveau_type=n or '',
                                           auteur=auteur))
    HistoriqueMembre.objects.bulk_create(evenements)


class TypesALaDate:
    """Cache : le type (Permanent / Renfort) d'une personne sur une affaire à une date."""

    def __init__(self, affaire_ids):
        from .models import Affaire
        self.evenements = defaultdict(list)
        for h in HistoriqueMembre.objects.filter(affaire_id__in=affaire_ids).order_by('date', 'id'):
            self.evenements[(h.affaire_id, h.employe_id)].append(h)
        self.renforts_actuels = set(Affaire.membres_renfort.through.objects.filter(affaire_id__in=affaire_ids)
                                    .values_list('affaire_id', 'employe_id'))

    def type(self, affaire_id, employe_id, jour):
        evenements = self.evenements.get((affaire_id, employe_id))
        if not evenements:   # aucun changement connu : son type actuel
            return RENFORT if (affaire_id, employe_id) in self.renforts_actuels else PERMANENT
        moment = datetime.combine(jour, time.max) if jour else None
        passes = [h for h in evenements if moment is None or h.date <= moment]
        if passes:
            dernier = passes[-1]
            return dernier.nouveau_type or PERMANENT   # retiré : plus en renfort
        premier = evenements[0]   # avant le premier changement connu : l'état d'avant (pas encore membre si c'est un ajout)
        return (premier.ancien_type if premier.action != HistoriqueMembre.AJOUT else PERMANENT) or PERMANENT
