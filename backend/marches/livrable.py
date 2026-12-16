# backend/marches/livrable.py
"""
Paramètres > Livrable : un Projet / Commune ENTIÈREMENT LIVRÉ est verrouillé.

  Livré      = toutes ses lignes de feuille ont le statut qui a le rôle « Active la note de rendement »
               (Marchés > Statuts) ; un projet sans ligne de feuille n'est jamais « livré ».
  Verrouillé = livré, et pas débloqué dans Paramètres > Livrable.
  Verrouillé -> plus d'ajout, de modification ni de suppression de pointage sur ses descriptions (Mon temps, Suivi,
               import), plus de saisie ni d'import dans ses lignes de feuille.
Seule la page Paramètres > Livrable (module « Paramètres > Livrable », action Modifier) débloque ou rebloque.
"""
from django.db.models import Count, Q

from rest_framework import serializers

from .models import Projet, Statut

MESSAGE = '« {nom} » est livré : ses pointages et ses lignes de feuille sont verrouillés (Paramètres > Livrable).'


def projets_livres(projets=None):
    """Ids des projets entièrement livrés (parmi « projets », ou tous)."""
    from gsheets.models import LigneFeuille
    statut = Statut.pour_note_rendement()
    if statut is None:
        return set()
    lignes = LigneFeuille.objects.filter(description__isnull=False)
    if projets is not None:
        lignes = lignes.filter(description__projet__in=projets)
    stats = (lignes.values('description__projet_id')
             .annotate(total=Count('id'), livrees=Count('id', filter=Q(statut=statut))))
    return {s['description__projet_id'] for s in stats if s['total'] and s['total'] == s['livrees']}


MESSAGE_BLOQUE = ("« {nom} » est bloqué(e) dans le Marché : plus de pointage ni de saisie dans ses lignes de feuille "
                  "(à débloquer dans Marchés > Ajouter un marché).")


def _ids(projets):
    if projets is None:
        return None
    if hasattr(projets, 'values_list'):
        return list(projets.values_list('pk', flat=True))
    return [getattr(p, 'pk', p) for p in projets if p is not None]


def projets_bloques(projets=None):
    """Ids des projets bloqués à la main (Marchés > Ajouter un marché)."""
    qs = Projet.objects.filter(bloque=True)
    ids = _ids(projets)
    if ids is not None:
        qs = qs.filter(pk__in=ids)
    return set(qs.values_list('pk', flat=True))


def projets_livres_verrouilles(projets=None):
    """Ids des projets livrés et non débloqués (Paramètres > Livrable)."""
    livres = projets_livres(projets)
    if not livres:
        return set()
    return set(Projet.objects.filter(pk__in=livres, livrable_debloque=False).values_list('pk', flat=True))


def projets_verrouilles(projets=None):
    """Ids des projets verrouillés : livrés et non débloqués (le blocage à la main se vérifie par description)."""
    return projets_livres_verrouilles(projets)


def bloque_pour(objet, employe):
    """Bloqué(e) à la main pour cette personne ? La personne qui a bloqué garde la main."""
    return bool(objet is not None and objet.bloque and (employe is None or objet.bloque_par_id != employe.pk))


def _message_bloque(objet):
    par = f' par {objet.bloque_par.identifiant}' if objet.bloque_par_id else ''
    return MESSAGE_BLOQUE.format(nom=objet.nom).replace('est bloqué(e)', f'est bloqué(e){par}', 1)


def verifier_descriptions_non_bloquees(descriptions, employe=None):
    """Lève une erreur claire si une description est bloquée à la main (sauf pour la personne qui l'a bloquée)."""
    for d in descriptions:
        if bloque_pour(d, employe):
            raise serializers.ValidationError({'detail': _message_bloque(d)})


def verifier_projets_non_bloques(projets, employe=None):
    """Pointages sans description, rattachés au projet : le blocage du projet s'applique."""
    for p in projets:
        if bloque_pour(p, employe):
            raise serializers.ValidationError({'detail': _message_bloque(p)})


def est_verrouille(projet):
    return projet.pk in projets_verrouilles([projet])


def verifier_non_verrouille(projets):
    """Lève une erreur claire si l'un des projets est verrouillé."""
    projets = [p for p in projets if p is not None]
    livres = projets_livres_verrouilles(projets)
    for p in projets:
        if p.pk in livres:
            raise serializers.ValidationError({'detail': MESSAGE.format(nom=p.nom)})


# ---------------------------------------------------------------------------------------------
# Paramètres > Livrable (module « Paramètres > Livrable » : Voir, Modifier ; périmètre d'affaires)
#   GET  livrables/?recherche=&etat=verrouille|debloque|     les projets entièrement livrés
#   POST livrables/<id>/debloquer/   {motif}                 débloquer (Modifier)
#   POST livrables/<id>/rebloquer/                           rebloquer (Modifier)
#   GET  livrables/journal/                                  qui a débloqué / rebloqué quoi
# ---------------------------------------------------------------------------------------------
from rest_framework.response import Response  # noqa: E402
from rest_framework.views import APIView  # noqa: E402

from autorisations.droits import q_droit, verifier  # noqa: E402

MODULE = 'parametres_livrable'


def _nom_affaire(a):
    return f'{a.num_affaire} - {a.nom}' if a.num_affaire else a.nom


class LivrablesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        visibles = Projet.objects.filter(q_droit(request.user, MODULE, 'voir', 'affaire__'))
        livres = projets_livres(visibles)
        projets = (Projet.objects.filter(pk__in=livres).select_related('affaire', 'prestation')
                   .annotate(nb_descriptions=Count('descriptions')).order_by('affaire__nom', 'prestation__nom', 'nom'))
        texte = str(request.query_params.get('recherche') or '').strip()
        if texte:
            projets = projets.filter(Q(nom__icontains=texte) | Q(affaire__nom__icontains=texte)
                                     | Q(affaire__num_affaire__icontains=texte) | Q(prestation__nom__icontains=texte))
        etat = request.query_params.get('etat')
        if etat == 'verrouille':
            projets = projets.filter(livrable_debloque=False)
        elif etat == 'debloque':
            projets = projets.filter(livrable_debloque=True)
        derniers = {}
        from .models import JournalLivrable
        for j in JournalLivrable.objects.filter(projet__in=projets).select_related('auteur').order_by('projet_id', '-date'):
            derniers.setdefault(j.projet_id, j)
        peut_modifier = {p.pk for p in Projet.objects.filter(pk__in=[p.pk for p in projets])
                         .filter(q_droit(request.user, MODULE, 'modifier', 'affaire__'))}
        return Response([{
            'id': p.id, 'projet': p.nom, 'affaire': _nom_affaire(p.affaire), 'prestation': p.prestation.nom,
            'nb_descriptions': p.nb_descriptions, 'date_livraison': p.date_livraison_initiale,
            'verrouille': not p.livrable_debloque, 'modifiable': p.pk in peut_modifier,
            'derniere_action': {'action': derniers[p.pk].get_action_display(), 'auteur': derniers[p.pk].auteur.identifiant if derniers[p.pk].auteur else '',
                                'date': derniers[p.pk].date, 'motif': derniers[p.pk].motif} if p.pk in derniers else None,
        } for p in projets[:500]])


class BasculerLivrableView(APIView):
    action_livrable = None   # 'debloquer' ou 'rebloquer'

    def post(self, request, pk):
        from .models import JournalLivrable
        projet = Projet.objects.select_related('affaire').filter(pk=pk).first()
        if projet is None:
            return Response({'detail': 'Projet introuvable.'}, status=404)
        verifier(request.user, MODULE, 'modifier', projet.affaire)
        debloquer = self.action_livrable == 'debloquer'
        if projet.livrable_debloque != debloquer:
            projet.livrable_debloque = debloquer
            projet.save(update_fields=['livrable_debloque'])
            JournalLivrable.objects.create(projet=projet, auteur=getattr(request.user, 'employe', None),
                                           action=JournalLivrable.DEBLOQUER if debloquer else JournalLivrable.REBLOQUER,
                                           motif=str(request.data.get('motif') or '')[:300])
        return Response({'id': projet.id, 'verrouille': not projet.livrable_debloque})


class JournalLivrableView(APIView):
    def get(self, request):
        from .models import JournalLivrable
        verifier(request.user, MODULE, 'voir')
        journal = (JournalLivrable.objects.filter(projet__in=Projet.objects.filter(q_droit(request.user, MODULE, 'voir', 'affaire__')))
                   .select_related('projet__affaire', 'auteur')[:100])
        return Response([{'date': j.date, 'action': j.get_action_display(), 'projet': j.projet.nom, 'affaire': _nom_affaire(j.projet.affaire),
                          'auteur': j.auteur.identifiant if j.auteur else '', 'motif': j.motif} for j in journal])


class ExportLivrablesView(APIView):
    """Le tableau des projets livrés en Excel (colonnes affichées à l'écran)."""

    def get(self, request):
        import json

        from ikarama.vues import reponse_excel
        verifier(request.user, MODULE, 'voir')
        lignes = LivrablesView().get(request).data
        for l in lignes:
            l['etat'] = 'Verrouillé' if l['verrouille'] else 'Débloqué'
            l['date_livraison'] = l['date_livraison'].strftime('%d/%m/%Y') if l['date_livraison'] else ''
        try:
            colonnes = [c for c in json.loads(request.query_params.get('colonnes') or '[]') if c.get('cle') != 'derniere_action']
        except ValueError:
            colonnes = []
        return reponse_excel('Projets livrés', colonnes or [{'cle': 'projet', 'libelle': 'Projet / Commune'}], lignes)
