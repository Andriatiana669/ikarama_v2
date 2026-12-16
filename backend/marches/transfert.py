# backend/marches/transfert.py
"""
Transférer un Projet / Commune d'une prestation A vers une prestation B de la même affaire, sans rien supprimer :
descriptions, pointages et historique suivent le projet.

  - la prestation B est cochée pour l'affaire si elle ne l'était pas ;
  - le rendement objectif est remplacé par un objectif de B (choisi) ;
  - les lignes de feuille du projet, avec toutes leurs données, vont dans la feuille de B (à la suite de ses lignes) ;
    s'il n'y a pas de feuille pour B, elles restent dans leur feuille, qui couvre désormais aussi B ;
  - chaque ligne déplacée garde une trace dans son historique (« Prestation : A → B »).
Refusé pour un projet livré verrouillé (Paramètres > Livrable).
"""
from django.db import transaction
from django.db.models import Max
from rest_framework import serializers

from .models import AffairePrestation, Prestation, RendementObjectif


@transaction.atomic
def transferer(projet, prestation_b, rendement_b=None, auteur=None):
    from gsheets.models import Feuille, HistoriqueLigne, LigneFeuille, PerimetreFeuille
    from gsheets.services import instantane, synchroniser

    from .livrable import verifier_non_verrouille
    prestation_a = projet.prestation
    if prestation_b.pk == prestation_a.pk:
        raise serializers.ValidationError({'prestation': 'Le projet est déjà dans cette prestation.'})
    verifier_non_verrouille([projet])
    if prestation_b.a_intervalle:
        rendement_b = None   # À intervalle : l'objectif se calcule d'après la quantité du projet
    else:
        if rendement_b is None:
            rendement_b = RendementObjectif.objects.filter(prestation=prestation_b).order_by('valeur').first()
        if rendement_b is None or rendement_b.prestation_id != prestation_b.pk:
            raise serializers.ValidationError({'rendement': f'Choisissez un rendement objectif de « {prestation_b.nom} ».'})
    affaire = projet.affaire
    AffairePrestation.objects.get_or_create(affaire=affaire, prestation=prestation_b)

    # 1. Les lignes d'abord (sinon une synchronisation les supprimerait : leur description changerait de périmètre)
    lignes = list(LigneFeuille.objects.filter(description__projet=projet).select_related('feuille').order_by('feuille_id', 'numero'))
    cible = Feuille.objects.filter(perimetres__affaire=affaire, perimetres__prestation=prestation_b).order_by('id').first()
    anciennes_feuilles = {l.feuille for l in lignes}
    if cible is None:
        for feuille in anciennes_feuilles:   # pas de feuille pour B : la feuille actuelle couvre aussi B
            PerimetreFeuille.objects.get_or_create(feuille=feuille, affaire=affaire, prestation=prestation_b)
    else:
        prochain = (LigneFeuille.objects.filter(feuille=cible).aggregate(m=Max('numero'))['m'] or 0) + 1
        for ligne in lignes:
            if ligne.feuille_id != cible.pk:
                LigneFeuille.objects.filter(pk=ligne.pk).update(feuille=cible, numero=prochain)
                prochain += 1

    # 2. Le projet
    projet.prestation = prestation_b
    projet.rendement = rendement_b
    projet.save()

    # 3. Copie du Marché dans les lignes, trace dans leur historique, feuilles remises à jour
    for ligne in LigneFeuille.objects.filter(description__projet=projet).select_related('description__projet'):
        LigneFeuille.objects.filter(pk=ligne.pk).update(instantane=instantane(ligne.description))
        HistoriqueLigne.objects.create(feuille_id=ligne.feuille_id, ligne=ligne, champ='prestation', libelle='Prestation (transfert)',
                                       ancienne_valeur=prestation_a.nom, nouvelle_valeur=prestation_b.nom, auteur=auteur)
    for feuille in anciennes_feuilles | ({cible} if cible else set()):
        synchroniser(feuille)
    return projet
