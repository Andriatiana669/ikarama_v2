# backend/marches/felicitations.py
"""
Projet / commune livré : félicitations (message + confettis à la prochaine visite) pour chaque personne qui a des
données dessus : Employé, Contrôleur et Employé reprise de ses lignes de feuille, et toute personne qui a pointé sur
le projet.

  Message général    : un message « Pour tout le monde » tiré au hasard ;
  Message personnel  : selon la Note de rendement moyenne de la personne sur le projet (lignes dont elle est l'Employé) :
                       bon (≥ seuil bon), moyen (≥ seuil moyen), faible ; aucun message personnel sans note.
Variables des messages : {prenom}, {nom}, {projet}, {affaire}, {prestation}, {note}.
Une seule série de félicitations par projet (un déblocage puis une nouvelle livraison n'en refait pas).
"""
import random
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.db import transaction

from .models import Felicitation, MessageLivraison, ParametresMessages


class _Valeurs(dict):
    def __missing__(self, cle):
        return '{' + cle + '}'   # variable inconnue : laissée telle quelle


def remplir(texte, employe, projet, note):
    valeurs = _Valeurs(prenom=employe.prenom_usuel or employe.prenom or '', nom=employe.nom or '', projet=projet.nom,
                       affaire=projet.affaire.nom, prestation=projet.prestation.nom,
                       note=f'{note:.2f}'.replace('.', ',') if note is not None else '—')
    return texte.format_map(valeurs)


def tirer(categorie):
    textes = list(MessageLivraison.objects.filter(categorie=categorie, actif=True).values_list('texte', flat=True))
    return random.choice(textes) if textes else ''


def categorie_de(note, parametres):
    if note is None:
        return ''
    if note >= parametres.seuil_bon:
        return MessageLivraison.BON
    if note >= parametres.seuil_moyen:
        return MessageLivraison.MOYEN
    return MessageLivraison.FAIBLE


def personnes_du_projet(projet):
    """Employé, Contrôleur, Employé reprise des lignes, et personnes qui ont pointé sur le projet."""
    from gsheets.models import LigneFeuille
    from pointages.models import PartPointage, Pointage
    from utilisateurs.models import Employe
    ids = set()
    for e, c, r in LigneFeuille.objects.filter(description__projet=projet).values_list('employe_id', 'controleur_id', 'employe_reprise_id'):
        ids |= {x for x in (e, c, r) if x}
    ids |= set(PartPointage.objects.filter(description__projet=projet).values_list('pointage__employe_id', flat=True))
    ids |= set(Pointage.objects.filter(projet=projet).values_list('employe_id', flat=True))
    return list(Employe.objects.filter(pk__in=ids))


def notes_moyennes(projet):
    """Note de rendement moyenne de chaque Employé sur les lignes du projet."""
    from gsheets.models import LigneFeuille
    from gsheets.serializers import LigneSerializer
    calcul = LigneSerializer(context={})
    notes = defaultdict(list)
    lignes = LigneFeuille.objects.filter(description__projet=projet, employe__isnull=False).select_related('description__projet__rendement', 'feuille')
    for ligne in lignes:
        try:
            valeur = calcul.get_note_rendement(ligne)
            if valeur not in (None, ''):
                notes[ligne.employe_id].append(Decimal(str(valeur)))
        except (InvalidOperation, ValueError, KeyError):
            continue
    return {e: sum(v) / len(v) for e, v in notes.items() if v}


def feliciter(projet):
    """Crée les félicitations du projet (si elles n'existent pas encore) et prévient les personnes."""
    parametres = ParametresMessages.actuels()
    if not parametres.actif or Felicitation.objects.filter(projet=projet).exists():
        return 0
    notes = notes_moyennes(projet)
    crees = []
    for employe in personnes_du_projet(projet):
        note = notes.get(employe.pk)
        categorie = categorie_de(note, parametres)
        crees.append(Felicitation(
            projet=projet, employe=employe, categorie=categorie, note=round(note, 2) if note is not None else None,
            message_general=remplir(tirer(MessageLivraison.GENERAL), employe, projet, note),
            message_personnel=remplir(tirer(categorie), employe, projet, note) if categorie else '',
        ))
    Felicitation.objects.bulk_create(crees, ignore_conflicts=True)
    if crees:
        from notifications.services import notifier
        notifier([f.employe_id for f in crees], 'affaire', f'🎉 « {projet.nom} » est livré !',
                 'Merci pour ta contribution : un message t’attend.', lien=f'/accueil?felicitation={projet.pk}', cle=f'livraison-{projet.pk}')
    return len(crees)


def verifier_livraison(ligne):
    """Après l'enregistrement d'une ligne au statut « Livré » : le projet vient-il d'être entièrement livré ?"""
    from .livrable import projets_livres
    from .models import Statut
    if not ligne.description_id or not ligne.statut_id:
        return
    livre = Statut.pour_note_rendement()
    if livre is None or ligne.statut_id != livre.pk:
        return
    projet = ligne.description.projet
    if projet.pk in projets_livres([projet]) and not Felicitation.objects.filter(projet=projet).exists():
        transaction.on_commit(lambda: feliciter(projet))
