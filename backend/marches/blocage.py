# backend/marches/blocage.py
"""
Blocage à la main (autorisation « Marchés > Blocage ») : comme « Livré », plus de pointage ni de saisie dans les lignes
de feuille, SAUF pour la personne qui a bloqué (bloque_par), qui garde la main.

  - Bloquer / débloquer un projet bloque / débloque toutes ses descriptions (on peut ensuite en débloquer certaines) ;
    les descriptions ajoutées à un projet bloqué naissent bloquées.
  - Le blocage du projet seul vaut pour les pointages sans description, rattachés au projet.
"""
from .models import Description, Projet


def basculer_blocage(objet, bloque, auteur=None):
    objet.bloque = bloque
    objet.bloque_par = auteur if bloque else None
    objet.save(update_fields=['bloque', 'bloque_par'])   # historique du Marché : « Bloqué(e) : Non -> Oui »
    if isinstance(objet, Projet):
        Description.objects.filter(projet=objet).update(bloque=bloque, bloque_par=auteur if bloque else None)
    return objet
