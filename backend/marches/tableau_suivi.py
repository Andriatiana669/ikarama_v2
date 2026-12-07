# backend/marches/tableau_suivi.py
"""
Tableau de suivi (module « Tableau de suivi » : Voir, Exporter ; périmètre d'affaires) : une ligne par projet / commune
des affaires en cours, sauf celles « Pointage seulement (pas de feuille) ».

  Description            nombre de descriptions du projet
  Statut                 les statuts de ses lignes de feuille, avec leur nombre (ex. Livré 3 · En production 2)
  Dates                  Date de livraison initiale et Date de livraison du projet
  Avancement             moyenne de l'avancement de ses lignes de feuille
  Créé par               la personne qui a créé le projet
  Dernière modification  les dernières modifications de ses lignes de feuille (la plus récente d'abord)

  GET tableau-suivi/                 les lignes
  GET tableau-suivi/exporter/?colonnes=
"""
import json
from collections import defaultdict

from django.db.models import Avg, Count
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import q_droit, verifier
from gsheets.models import LigneFeuille
from ikarama.vues import reponse_excel

from .models import Projet

MODULE = 'tableau_suivi'


def lignes_suivi(user, action='voir'):
    projets = list(Projet.objects.filter(q_droit(user, MODULE, action, 'affaire__'), affaire__actif=True, affaire__pointage_seul=False)
                   .select_related('affaire', 'prestation', 'cree_par').annotate(nb_descriptions=Count('descriptions', distinct=True))
                   .order_by('affaire__num_affaire', 'affaire__nom', 'prestation__nom', 'ordre', 'id'))
    ids = [p.id for p in projets]
    # Statuts des lignes de chaque projet, avec leur nombre (le plus fréquent d'abord)
    statuts = defaultdict(list)
    for projet_id, nom, couleur, nombre in (LigneFeuille.objects.filter(description__projet_id__in=ids)
                                            .values('description__projet_id', 'statut__nom', 'statut__couleur')
                                            .annotate(nombre=Count('id')).order_by('-nombre', 'statut__nom')
                                            .values_list('description__projet_id', 'statut__nom', 'statut__couleur', 'nombre')):
        statuts[projet_id].append({'nom': nom or 'Sans statut', 'couleur': couleur or '', 'nombre': nombre})
    avancements = dict(LigneFeuille.objects.filter(description__projet_id__in=ids).values('description__projet_id')
                       .annotate(moyenne=Avg('avancement')).values_list('description__projet_id', 'moyenne'))
    modifications = defaultdict(list)
    for projet_id, par, le in (LigneFeuille.objects.filter(description__projet_id__in=ids, modifie_le__isnull=False)
                               .order_by('-modifie_le').values_list('description__projet_id', 'modifie_par__code_barre', 'modifie_le')):
        modifications[projet_id].append((par, le))
    from utilisateurs.models import Employe
    identifiants = {e.code_barre: e.identifiant for e in Employe.objects.filter(code_barre__in={par for l in modifications.values() for par, _ in l if par})}
    resultat = []
    for p in projets:
        modifs = [{'par': identifiants.get(par, '') if par else '', 'le': le} for par, le in modifications.get(p.id, [])[:20]]
        avancement = avancements.get(p.id)
        resultat.append({
            'id': p.id, 'num_affaire': p.affaire.num_affaire, 'nom_affaire': p.affaire.nom, 'prestation': p.prestation.nom,
            'projet': p.nom, 'nb_descriptions': p.nb_descriptions,
            'statuts': statuts.get(p.id, []),
            'statut_nom': ' · '.join(f"{x['nom']} {x['nombre']}" for x in statuts.get(p.id, [])),
            'date_livraison_initiale': p.date_livraison_initiale, 'date_livraison': p.date_livraison,
            'date_livraison_initiale_texte': p.date_livraison_initiale.strftime('%d/%m/%Y') if p.date_livraison_initiale else '',
            'date_livraison_texte': p.date_livraison.strftime('%d/%m/%Y') if p.date_livraison else '',
            'avancement': round(float(avancement), 1) if avancement is not None else None,
            'cree_par': p.cree_par.identifiant if p.cree_par else '',
            'derniere_modification': modifs,
            'derniere_modification_le': modifs[0]['le'] if modifs else None,
            'derniere_modification_texte': f"{modifs[0]['par']} le {modifs[0]['le'].strftime('%d/%m/%Y %H:%M')}" if modifs else '',
        })
    return resultat


class TableauSuiviView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response(lignes_suivi(request.user))


class ExportTableauSuiviView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'exporter')
        try:
            colonnes = json.loads(request.query_params.get('colonnes') or '[]')
        except ValueError:
            colonnes = []
        return reponse_excel('Tableau de suivi', colonnes or [{'cle': 'projet', 'libelle': 'Projet / Commune'}], lignes_suivi(request.user, 'exporter'))
