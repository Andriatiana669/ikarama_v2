# backend/marches/historique.py
"""
Historique du Marché (affaires, prestations, projets / communes, descriptions), enregistré AU NIVEAU DES DONNÉES :
tout changement est capté, quelle que soit sa source (formulaire, import, transfert, quantité changée depuis un
pointage, recalcul Report DT…). Auteur : la personne de la requête en cours (ikarama.contexte), sinon « — ».
Les changements d'un même objet par la même personne en moins de 10 secondes sont regroupés en une entrée
(ex. créer une affaire puis y ajouter ses membres). Les mises à jour en masse (QuerySet.update) ne passent pas ici.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.db.models.signals import m2m_changed, post_delete, post_save, pre_save
from django.utils import timezone

from ikarama.contexte import employe_courant

from .models import Affaire, Description, HistoriqueMarche, Prestation, Projet, RendementObjectif

SUIVIS = {
    Affaire: (HistoriqueMarche.AFFAIRE, ['num_affaire', 'nom', 'agence', 'pointage_seul', 'report_dt', 'actif']),
    Prestation: (HistoriqueMarche.PRESTATION, ['nom', 'unite', 'type_paiement', 'tableau_sharepoint', 'type_rendement', 'quantite_min',
                                               'rendement_min', 'quantite_max', 'rendement_max', 'ajuster_difficulte']),
    Projet: (HistoriqueMarche.PROJET, ['nom', 'prestation', 'rendement', 'date_livraison_initiale', 'date_livraison', 'surface_m2',
                                       'livrable_debloque', 'bloque']),
    Description: (HistoriqueMarche.DESCRIPTION, ['nom', 'quantite', 'quantite_lineaire', 'difficulte', 'coefficient_difficulte', 'bloque']),
}
LIBELLES_SPECIAUX = {'actif': 'En cours (non archivée)', 'rendement': 'Rendement objectif', 'livrable_debloque': 'Débloqué (Livrable)'}
REGROUPEMENT = timedelta(seconds=10)


def nombre(valeur):
    """6500, 12,5 : sans zéros inutiles après la virgule (jamais ceux de la partie entière)."""
    t = format(Decimal(valeur), 'f')
    return (t.rstrip('0').rstrip('.') if '.' in t else t).replace('.', ',')


def texte(instance, champ):
    """La valeur d'un champ, lisible : « Oui », « 15/12/2026 », « 6500 », le nom d'un objet lié…"""
    modele = type(instance)._meta.get_field(champ)
    if modele.choices:
        valeur = getattr(instance, champ)
        return dict(modele.flatchoices).get(valeur, valeur) or ''
    if modele.is_relation:
        objet = getattr(instance, champ, None)
        if objet is None:
            return ''
        if isinstance(objet, RendementObjectif):
            return f'{nombre(objet.valeur)} / j'
        return getattr(objet, 'valeur', None) or getattr(objet, 'nom', None) or str(objet)
    valeur = getattr(instance, champ)
    if valeur is None:
        return ''
    if isinstance(valeur, bool):
        return 'Oui' if valeur else 'Non'
    if isinstance(valeur, date):
        return valeur.strftime('%d/%m/%Y')
    if isinstance(valeur, Decimal):
        return nombre(valeur)
    return str(valeur)


def libelle(modele, champ):
    return LIBELLES_SPECIAUX.get(champ) or str(modele._meta.get_field(champ).verbose_name).capitalize()


def nom_de(instance):
    if isinstance(instance, Affaire):
        return f'{instance.num_affaire} - {instance.nom}' if instance.num_affaire else instance.nom
    if isinstance(instance, Description):
        return f'{instance.nom} ({instance.projet.nom})' if instance.projet_id else instance.nom
    return getattr(instance, 'nom', str(instance))


def affaire_de(instance):
    if isinstance(instance, Affaire):
        return instance.pk
    if isinstance(instance, Projet):
        return instance.affaire_id
    if isinstance(instance, Description):
        return Projet.objects.filter(pk=instance.projet_id).values_list('affaire_id', flat=True).first()
    return None


def inscrire(instance, action, changements):
    """Ajoute une entrée, ou complète celle de la même personne sur le même objet il y a moins de 10 secondes."""
    type_objet = SUIVIS[type(instance)][0]
    auteur = employe_courant()
    if action != HistoriqueMarche.SUPPRESSION:
        recente = (HistoriqueMarche.objects.filter(type_objet=type_objet, objet_id=instance.pk, auteur=auteur,
                                                   modifie_le__gte=timezone.now() - REGROUPEMENT)
                   .exclude(action=HistoriqueMarche.SUPPRESSION).order_by('-modifie_le').first())
        if recente is not None:
            deja = {c['champ']: c for c in recente.changements}
            for c in changements:
                if c['champ'] in deja and not c['champ'].startswith('+'):
                    deja[c['champ']]['nouveau'] = c['nouveau']   # même champ : on garde l'ancienne valeur d'origine
                else:
                    recente.changements.append(c)
            recente.objet_nom = nom_de(instance)
            recente.save(update_fields=['changements', 'objet_nom', 'modifie_le'])
            return
    HistoriqueMarche.objects.create(type_objet=type_objet, objet_id=instance.pk, objet_nom=nom_de(instance)[:300],
                                    affaire_id_historique=affaire_de(instance), action=action, changements=changements, auteur=auteur)


def avant_enregistrement(sender, instance, **kwargs):
    if instance.pk:
        ancien = sender.objects.filter(pk=instance.pk).first()
        instance._valeurs_avant = {c: texte(ancien, c) for c in SUIVIS[sender][1]} if ancien else None


def apres_enregistrement(sender, instance, created, **kwargs):
    champs = SUIVIS[sender][1]
    if created:
        changements = [{'champ': c, 'libelle': libelle(sender, c), 'ancien': '', 'nouveau': texte(instance, c)}
                       for c in champs if texte(instance, c) not in ('', 'Non')]
        inscrire(instance, HistoriqueMarche.CREATION, changements)
        return
    avant = getattr(instance, '_valeurs_avant', None)
    if avant is None:
        return
    changements = [{'champ': c, 'libelle': libelle(sender, c), 'ancien': avant[c], 'nouveau': texte(instance, c)}
                   for c in champs if avant.get(c) != texte(instance, c)]
    if changements:
        inscrire(instance, HistoriqueMarche.MODIFICATION, changements)


def apres_suppression(sender, instance, **kwargs):
    inscrire(instance, HistoriqueMarche.SUPPRESSION, [])


def membres_changes(sender, instance, action, pk_set, **kwargs):
    """Responsables, membres, renforts d'une affaire : « + PR00101 » / « − PR00101 »."""
    if action not in ('post_add', 'post_remove') or not pk_set or not isinstance(instance, Affaire):
        return
    from utilisateurs.models import Employe
    relation = {Affaire.responsables.through: 'responsables', Affaire.membres.through: 'membres',
                Affaire.membres_renfort.through: 'membres_renfort'}.get(sender)
    if relation is None:
        return
    noms = {'responsables': 'Responsables', 'membres': 'Membres', 'membres_renfort': 'Membres renfort'}
    signe = '+' if action == 'post_add' else '−'
    personnes = ', '.join(Employe.objects.filter(pk__in=pk_set).order_by('code_barre').values_list('code_barre', flat=True))
    inscrire(instance, HistoriqueMarche.MODIFICATION,
             [{'champ': f'+{relation}', 'libelle': noms[relation], 'ancien': '', 'nouveau': f'{signe} {personnes}'}])


def rendement_change(sender, instance, created=None, **kwargs):
    """Rendements objectifs d'une prestation : « + 2000 / j » / « − 2000 / j »."""
    prestation = Prestation.objects.filter(pk=instance.prestation_id).first()
    if prestation is None or (created is False):
        return
    valeur = f'{nombre(instance.valeur)} / j'
    signe = '+' if created else '−'
    inscrire(prestation, HistoriqueMarche.MODIFICATION,
             [{'champ': '+rendements', 'libelle': 'Rendements objectifs', 'ancien': '', 'nouveau': f'{signe} {valeur}'}])


def brancher():
    for modele in SUIVIS:
        pre_save.connect(avant_enregistrement, sender=modele, dispatch_uid=f'historique_avant_{modele.__name__}', weak=False)
        post_save.connect(apres_enregistrement, sender=modele, dispatch_uid=f'historique_apres_{modele.__name__}', weak=False)
        post_delete.connect(apres_suppression, sender=modele, dispatch_uid=f'historique_suppr_{modele.__name__}', weak=False)
    for relation in (Affaire.responsables.through, Affaire.membres.through, Affaire.membres_renfort.through):
        m2m_changed.connect(membres_changes, sender=relation, dispatch_uid=f'historique_m2m_{relation.__name__}', weak=False)
    post_save.connect(rendement_change, sender=RendementObjectif, dispatch_uid='historique_rendement_ajout', weak=False)
    post_delete.connect(rendement_change, sender=RendementObjectif, dispatch_uid='historique_rendement_suppr', weak=False)


# ---------------------------------------------------------------------------------------------
# GET historique/?type=affaire|prestation|projet|description&id=<id>[&contenu=1]
#   contenu=1 (affaire) : aussi ses projets / communes et leurs descriptions
# ---------------------------------------------------------------------------------------------
from rest_framework.response import Response  # noqa: E402
from rest_framework.views import APIView  # noqa: E402

MODULES = {'affaire': ('AFFAIRE', 'marches_affaires'), 'prestation': ('PRESTATION', 'marches_prestations'),
           'projet': ('PROJET', 'marches_projets'), 'description': ('DESCRIPTION', 'marches_descriptions')}


class HistoriqueMarcheView(APIView):
    def get(self, request):
        from autorisations.droits import verifier
        type_param = str(request.query_params.get('type') or '')
        if type_param not in MODULES or not str(request.query_params.get('id') or '').isdigit():
            return Response({'detail': 'Indiquez le type (affaire, prestation, projet, description) et l’identifiant.'}, status=400)
        type_objet, module = MODULES[type_param]
        verifier(request.user, module, 'voir')
        objet_id = int(request.query_params['id'])
        entrees = HistoriqueMarche.objects.filter(type_objet=type_objet, objet_id=objet_id)
        if type_param == 'affaire' and request.query_params.get('contenu'):
            entrees = HistoriqueMarche.objects.filter(affaire_id_historique=objet_id)
        return Response([{
            'date': h.date, 'type': h.get_type_objet_display(), 'objet': h.objet_nom, 'action': h.get_action_display(),
            'code_action': h.action, 'changements': h.changements, 'auteur': h.auteur.identifiant if h.auteur else '',
        } for h in entrees.select_related('auteur')[:500]])
