# backend/marches/suivi_membres.py
"""
Marchés > Type de membre (module « Marchés > Type de membre » : Voir, Exporter ; périmètre d'affaires) :
l'historique complet des membres d'une affaire choisie, et ses membres actuels (permanents, renforts).

  GET type-membre/affaires/              les affaires que la personne peut voir (pour la liste de choix)
  GET type-membre/?affaire=<id>          membres actuels et historique
  GET type-membre/exporter/?affaire=     l'historique en Excel
"""
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import q_droit, verifier
from ikarama.vues import reponse_excel
from utilisateurs.serializers import EmployeResumeSerializer

from .models import Affaire

MODULE = 'marches_type_membre'


def _affaires(user, action='voir'):
    return Affaire.objects.filter(q_droit(user, MODULE, action))


def _nom(a):
    return f'{a.num_affaire} - {a.nom}' if a.num_affaire else a.nom


def donnees(affaire):
    renforts = list(affaire.membres_renfort.all())
    permanents = [e for e in affaire.membres.all() if e not in renforts]
    historique = [{
        'date': h.date, 'employe': h.employe.identifiant, 'employe_id': h.employe_id, 'nom_affiche': h.employe.nom_affiche,
        'action': h.get_action_display(), 'code_action': h.action,
        'ancien_type': h.get_ancien_type_display() if h.ancien_type else '',
        'nouveau_type': h.get_nouveau_type_display() if h.nouveau_type else '',
        'auteur': h.auteur.identifiant if h.auteur else '',
    } for h in affaire.historique_membres.select_related('employe', 'auteur')]
    return {'affaire': {'id': affaire.id, 'nom': _nom(affaire), 'actif': affaire.actif},
            'permanents': EmployeResumeSerializer(permanents, many=True).data,
            'renforts': EmployeResumeSerializer(renforts, many=True).data,
            'historique': historique}


class AffairesTypeMembreView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response([{'id': a.id, 'nom': _nom(a), 'actif': a.actif}
                         for a in _affaires(request.user).order_by('-actif', 'num_affaire', 'nom')])


class TypeMembreView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        affaire = _affaires(request.user).filter(pk=request.query_params.get('affaire') or 0).first()
        if affaire is None:
            return Response({'detail': 'Affaire introuvable ou non autorisée.'}, status=404)
        return Response(donnees(affaire))


class ExportTypeMembreView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'exporter')
        affaire = _affaires(request.user, 'exporter').filter(pk=request.query_params.get('affaire') or 0).first()
        if affaire is None:
            return Response({'detail': 'Affaire introuvable ou non autorisée.'}, status=404)
        lignes = [{**h, 'date': h['date'].strftime('%d/%m/%Y %H:%M')} for h in donnees(affaire)['historique']]
        colonnes = [{'cle': c, 'libelle': l} for c, l in (('date', 'Date'), ('employe', 'Employé'), ('action', 'Action'),
                                                            ('ancien_type', 'Ancien type'), ('nouveau_type', 'Nouveau type'),
                                                            ('auteur', 'Par'))]
        return reponse_excel(f'Type de membre - {affaire.nom}'[:31], colonnes, lignes)
