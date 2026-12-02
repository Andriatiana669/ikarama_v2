# backend/marches/tableau_livraison.py
"""
Tableau Livraison (modules STRICTS : même le superadmin a besoin d'un rôle, sur l'onglet ET sur le sous-onglet).

  GET   tableau-livraison/types-paiement/                 une ligne par prestation (Type de paiement)
  PATCH tableau-livraison/types-paiement/<id>/  {type_paiement: FIXE|HORAIRE|QUANTITE|""}     (Modifier)
  GET   tableau-livraison/sharepoint/                     une ligne par projet / commune livré (Livraison SharePoint)
  GET   tableau-livraison/livraison/                      une ligne par projet / commune livré (Livraison)
  GET   tableau-livraison/<tableau>/exporter/?colonnes=   le tableau en Excel (Exporter)

« Livré » : même règle que Paramètres > Livrable (toutes les lignes au statut qui active la note de rendement).
Les colonnes dont le calcul n'est pas encore défini restent vides.
"""
import json
from decimal import Decimal

from django.db.models import Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import verifier
from ikarama.vues import reponse_excel

from .livrable import projets_livres
from .models import Prestation, Projet

ONGLET = 'tableau_livraison'
MODULES = {'types-paiement': 'tableau_livraison_paiement', 'sharepoint': 'tableau_livraison_sharepoint',
           'livraison': 'tableau_livraison_livraison'}


def verifier_onglet(user, tableau, action='voir'):
    verifier(user, ONGLET, 'voir')
    verifier(user, MODULES[tableau], action)


def _nombre(valeur):
    return float(valeur) if valeur is not None else None


def projets_livres_details():
    """Les projets / communes livrés avec ce qui est déjà connu (affaire, responsables, quantités, temps, livraison)."""
    from .suivi import resumes
    projets = list(Projet.objects.filter(pk__in=projets_livres()).select_related('affaire', 'prestation')
                   .prefetch_related('affaire__responsables').annotate(quantite_totale=Sum('descriptions__quantite'))
                   .order_by('affaire__nom', 'prestation__nom', 'nom'))
    temps = resumes('projet', [p.id for p in projets])
    return projets, temps


def lignes_sharepoint():
    projets, temps = projets_livres_details()
    return [{
        'id': p.id,
        'agence': '',
        'responsable': ', '.join(r.identifiant for r in p.affaire.responsables.all()),
        'num_affaire': p.affaire.num_affaire, 'nom_affaire': p.affaire.nom, 'projet': p.nom, 'prestation': p.prestation.nom,
        'quantite': _nombre(p.quantite_totale), 'unite': p.prestation.unite,
        'temps': _nombre(Decimal(temps.get(p.id, {}).get('temps') or 0)) if temps.get(p.id, {}).get('temps') else None,
        'rendement': None,
        'date_livraison': p.date_livraison.isoformat() if p.date_livraison else None,
        'date_livraison_initiale': None, 'difference': None, 'factures': '', 'commentaires': '', 'semaine': '',
    } for p in projets]


def lignes_livraison():
    projets, _ = projets_livres_details()
    return [{
        'id': p.id, 'prestation': p.prestation.nom, 'num_affaire': p.affaire.num_affaire, 'nom_affaire': p.affaire.nom,
        'commune_ou_semaine': p.nom, 'unite': p.prestation.unite, 'pu': None, 'etat': '',
        'date_livraison': p.date_livraison.isoformat() if p.date_livraison else None,
        'livrables_controle': None, 'echantillonage': None, 'total_encours': None, 'facturable': None,
    } for p in projets]


def lignes_types_paiement():
    return [{'id': p.id, 'prestation': p.nom, 'unite': p.unite, 'type_paiement': p.type_paiement,
             'type_paiement_libelle': p.get_type_paiement_display() if p.type_paiement else ''}
            for p in Prestation.objects.order_by('nom')]


LIGNES = {'types-paiement': lignes_types_paiement, 'sharepoint': lignes_sharepoint, 'livraison': lignes_livraison}


class TableauLivraisonView(APIView):
    tableau = None

    def get(self, request):
        verifier_onglet(request.user, self.tableau)
        return Response(LIGNES[self.tableau]())


class ExportTableauLivraisonView(APIView):
    tableau = None

    def get(self, request):
        verifier_onglet(request.user, self.tableau, 'exporter')
        try:
            colonnes = json.loads(request.query_params.get('colonnes') or '[]')
        except ValueError:
            colonnes = []
        lignes = LIGNES[self.tableau]()
        if not colonnes:
            colonnes = [{'cle': k, 'libelle': k} for k in (lignes[0].keys() if lignes else [])]
        noms = {'types-paiement': 'Type de paiement', 'sharepoint': 'Livraison SharePoint', 'livraison': 'Livraison'}
        return reponse_excel(noms[self.tableau], colonnes, lignes)


class TypePaiementView(APIView):
    def patch(self, request, pk):
        verifier_onglet(request.user, 'types-paiement', 'modifier')
        prestation = Prestation.objects.filter(pk=pk).first()
        if prestation is None:
            return Response({'detail': 'Prestation introuvable.'}, status=404)
        valeur = str(request.data.get('type_paiement') or '')
        if valeur not in {'', *dict(Prestation.TYPES_PAIEMENT)}:
            return Response({'detail': 'Type de paiement inconnu (Fixe, Horaire ou Quantité).'}, status=400)
        prestation.type_paiement = valeur
        prestation.save(update_fields=['type_paiement'])
        return Response({'id': prestation.id, 'type_paiement': valeur,
                         'type_paiement_libelle': prestation.get_type_paiement_display() if valeur else ''})
