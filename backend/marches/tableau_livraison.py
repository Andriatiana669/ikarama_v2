# backend/marches/tableau_livraison.py
"""
Tableau Livraison (modules STRICTS : même le superadmin a besoin d'un rôle, sur l'onglet ET sur le sous-onglet).

  GET   tableau-livraison/types-paiement/                 une ligne par prestation (Type de paiement)
  PATCH tableau-livraison/types-paiement/<id>/  {type_paiement: FIXE|HORAIRE|QUANTITE|""}     (Modifier)
  GET   tableau-livraison/sharepoint/                     une ligne par projet / commune livré (Livraison SharePoint)
  GET   tableau-livraison/livraison/                      une ligne par projet / commune livré (Livraison)
  PATCH tableau-livraison/sharepoint/<projet>/  {agence, responsable, factures (AAAA-MM), commentaires, semaine (1-52)}
                                                                                                (Modifier)
  GET/PUT tableau-livraison/parametres/   couleurs de la Différence et des groupes « Factures »  (Données)
  GET/POST/PATCH/DELETE tableau-livraison/donnees/       listes de choix (agences)    (Tableau Livraison > Données)
  GET   tableau-livraison/<tableau>/exporter/?colonnes=   le tableau en Excel (Exporter)

Livraison SharePoint :
  Rendement  = Quantités ÷ Temps × heures par jour (Paramètres > Rendement & Note)
  Différence = Date de livraison initiale − Date de livraison (jours), couleurs réglables dans Données
  Les deux dates viennent du projet (Marchés > Projets / Communes) : elles se mettent à jour toutes seules.
  Lignes groupées par mois de facturation (une couleur par mois, réglable dans Données).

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
SHAREPOINT = ('CARTO', 'DG', 'GC', 'RH')
MODULES = {'types-paiement': 'tableau_livraison_paiement', 'livraison': 'tableau_livraison_livraison',
           'donnees': 'tableau_livraison_donnees',
           **{f'sharepoint-{c.lower()}': f'tableau_livraison_sharepoint_{c.lower()}' for c in SHAREPOINT}}


def code_sharepoint(tableau):
    """« sharepoint-carto » -> « CARTO » ; autre tableau -> None."""
    return tableau.split('-', 1)[1].upper() if tableau.startswith('sharepoint-') else None


def peut_un_sharepoint(user):
    from autorisations.droits import peut
    return any(peut(user, MODULES[f'sharepoint-{c.lower()}'], 'voir') for c in SHAREPOINT)
MOIS = ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']


def mois_annee(jour):
    return f'{MOIS[jour.month - 1]} {jour.year}' if jour else ''


def verifier_onglet(user, tableau, action='voir'):
    verifier(user, ONGLET, 'voir')
    verifier(user, MODULES[tableau], action)


def _nombre(valeur):
    return float(valeur) if valeur is not None else None


def projets_livres_details():
    """Les projets / communes livrés avec ce qui est déjà connu (affaire, responsables, quantités, temps, livraison)."""
    from .suivi import resumes
    projets = list(Projet.objects.filter(pk__in=projets_livres()).select_related('affaire__agence', 'prestation')
                   .prefetch_related('affaire__responsables').annotate(quantite_totale=Sum('descriptions__quantite'))
                   .order_by('affaire__nom', 'prestation__nom', 'nom'))
    temps = resumes('projet', [p.id for p in projets])
    return projets, temps


def lignes_sharepoint(code):
    from rendements.models import ParametresRendement

    from .models import LivraisonSharepoint
    h = float(ParametresRendement.actuels().heures_par_jour)
    projets, temps = projets_livres_details()
    projets = [p for p in projets if p.prestation.tableau_sharepoint == code]   # choisi dans Type de paiement
    saisies = {l.projet_id: l for l in LivraisonSharepoint.objects.filter(projet__in=projets).select_related('responsable', 'dr')}
    lignes = []
    for p in projets:
        l = saisies.get(p.id)
        heures = temps.get(p.id, {}).get('temps')
        heures = float(heures) if heures else None
        quantite = _nombre(p.quantite_totale)
        initiale = p.date_livraison_initiale
        difference = (initiale - p.date_livraison).days if initiale and p.date_livraison else None
        responsables = list(p.affaire.responsables.all())
        lignes.append({
            'id': p.id,
            # DR : choisi ligne par ligne (liste de Données)
            'dr': l.dr.valeur if l and l.dr_id else '', 'dr_id': l.dr_id if l else None,
            # Agence : celle de l'affaire (Marchés > Ajouter un marché)
            'agence': p.affaire.agence.valeur if p.affaire.agence_id else '', 'agence_id': p.affaire.agence_id,
            # Un seul responsable, choisi parmi les responsables de l'affaire
            'responsable': l.responsable.identifiant if l and l.responsable else '', 'responsable_id': l.responsable_id if l else None,
            'responsables': [{'id': r.id, 'identifiant': r.identifiant, 'nom_affiche': r.nom_affiche} for r in responsables],
            'num_affaire': p.affaire.num_affaire, 'nom_affaire': p.affaire.nom, 'projet': p.nom, 'prestation': p.prestation.nom,
            'quantite': quantite, 'unite': p.prestation.unite, 'temps': heures,
            'rendement': round(quantite / heures * h, 2) if quantite is not None and heures else None,
            'date_livraison': p.date_livraison.isoformat() if p.date_livraison else None,
            'date_livraison_initiale': initiale.isoformat() if initiale else None,
            'difference': difference,
            'factures': l.factures.strftime('%Y-%m') if l and l.factures else '',
            'factures_libelle': mois_annee(l.factures) if l else '',
            'commentaires': l.commentaires if l else '',
            'semaine': l.semaine if l else None, 'semaine_libelle': f'S{l.semaine}' if l and l.semaine else '',
        })
    return lignes


def valeur_livrables(source, quantite, heures):
    """QUANTITE -> la quantité ; TEMPS -> le temps (h) ; FORFAIT -> 1 ; VIDE -> rien."""
    return {'QUANTITE': quantite, 'TEMPS': round(heures, 2) if heures else None, 'FORFAIT': 1}.get(source)


def lignes_livraison():
    from .models import ParametresTableauLivraison
    regles = ParametresTableauLivraison.actuels().livrables
    projets, temps = projets_livres_details()
    return [{
        'id': p.id, 'prestation': p.prestation.nom, 'num_affaire': p.affaire.num_affaire, 'nom_affaire': p.affaire.nom,
        'commune_ou_semaine': p.nom, 'unite': p.prestation.unite, 'pu': None, 'etat': 'Livré',
        'date_livraison': p.date_livraison_initiale.isoformat() if p.date_livraison_initiale else None,
        'type_paiement': p.prestation.type_paiement,
        # Selon le type de paiement de la prestation (règle réglable dans Tableau Livraison > Données)
        'livrables_controle': valeur_livrables(regles.get(p.prestation.type_paiement or 'AUCUN', 'VIDE'), _nombre(p.quantite_totale),
                                               float(temps.get(p.id, {}).get('temps') or 0)),
        'echantillonage': None, 'total_encours': 'Livré', 'facturable': None,
    } for p in projets]


def lignes_types_paiement():
    return [{'id': p.id, 'prestation': p.nom, 'unite': p.unite, 'type_paiement': p.type_paiement,
             'type_paiement_libelle': p.get_type_paiement_display() if p.type_paiement else '',
             'tableau_sharepoint': p.tableau_sharepoint,
             'tableau_sharepoint_libelle': f'Livraison SharePoint {p.tableau_sharepoint}' if p.tableau_sharepoint else ''}
            for p in Prestation.objects.order_by('nom')]


LIGNES = {'types-paiement': lignes_types_paiement, 'livraison': lignes_livraison,
          **{f'sharepoint-{c.lower()}': (lambda c=c: lignes_sharepoint(c)) for c in SHAREPOINT}}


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
        noms = {'types-paiement': 'Type de paiement', 'livraison': 'Livraison',
                **{f'sharepoint-{c.lower()}': f'Livraison SharePoint {c}' for c in SHAREPOINT}}
        if code_sharepoint(self.tableau):   # libellés lisibles dans le fichier
            for l in lignes:
                l['factures'], l['semaine'] = l['factures_libelle'], l['semaine_libelle']
        return reponse_excel(noms[self.tableau], colonnes, lignes)


class TypePaiementView(APIView):
    def patch(self, request, pk):
        verifier_onglet(request.user, 'types-paiement', 'modifier')
        prestation = Prestation.objects.filter(pk=pk).first()
        if prestation is None:
            return Response({'detail': 'Prestation introuvable.'}, status=404)
        if 'type_paiement' in request.data:
            valeur = str(request.data.get('type_paiement') or '')
            if valeur not in {'', *dict(Prestation.TYPES_PAIEMENT)}:
                return Response({'detail': 'Type de paiement inconnu (Fixe, Horaire ou Quantité).'}, status=400)
            prestation.type_paiement = valeur
        if 'tableau_sharepoint' in request.data:
            valeur = str(request.data.get('tableau_sharepoint') or '')
            if valeur not in {'', *SHAREPOINT}:
                return Response({'detail': 'Tableau inconnu (CARTO, DG, GC ou RH).'}, status=400)
            prestation.tableau_sharepoint = valeur
        prestation.save(update_fields=['type_paiement', 'tableau_sharepoint'])
        return next(Response(l) for l in lignes_types_paiement() if l['id'] == prestation.id)



CHAMPS_HISTORIQUE = {'dr': 'DR', 'responsable': 'Responsable', 'factures_libelle': 'Factures',
                     'commentaires': 'Commentaires', 'semaine_libelle': 'Semaine'}


class ModifierSharepointView(APIView):
    """Saisie d'une ligne de Livraison SharePoint (droit Modifier), inscrite dans l'historique du tableau."""
    tableau = None

    def patch(self, request, pk):
        from datetime import date as Date

        from utilisateurs.models import Employe

        from .models import DonneeTableauLivraison, LivraisonSharepoint
        verifier_onglet(request.user, self.tableau, 'modifier')
        code = code_sharepoint(self.tableau)
        projet = Projet.objects.select_related('affaire', 'prestation').filter(pk=pk, pk__in=projets_livres(),
                                                                                prestation__tableau_sharepoint=code).first()
        if projet is None:
            return Response({'detail': 'Projet livré introuvable dans ce tableau.'}, status=404)
        avant = next((l for l in lignes_sharepoint(code) if l['id'] == projet.id), {})
        ligne, _ = LivraisonSharepoint.objects.get_or_create(projet=projet)
        d = request.data
        erreur = lambda champ, message: Response({'detail': message, 'erreurs': {champ: [message]}}, status=400)
        if 'agence' in d:
            return erreur('agence', 'L’agence se choisit sur l’affaire (Marchés > Ajouter un marché).')
        if 'dr' in d:
            ligne.dr = DonneeTableauLivraison.objects.filter(pk=d['dr'], categorie='DR').first() if d['dr'] else None
            if d['dr'] and ligne.dr is None:
                return erreur('dr', 'DR inconnu (Tableau Livraison > Données).')
        if 'responsable' in d:
            ligne.responsable = Employe.objects.filter(pk=d['responsable']).first() if d['responsable'] else None
            if ligne.responsable and not projet.affaire.responsables.filter(pk=ligne.responsable.pk).exists():
                return erreur('responsable', 'Choisissez un des responsables de l’affaire.')
        if 'factures' in d:
            texte = str(d['factures'] or '')
            try:
                ligne.factures = Date(int(texte[:4]), int(texte[5:7]), 1) if texte else None
            except ValueError:
                return erreur('factures', 'Mois attendu au format AAAA-MM.')
        if 'commentaires' in d:
            ligne.commentaires = str(d['commentaires'] or '')[:5000]
        if 'semaine' in d:
            semaine = d['semaine']
            if semaine not in (None, '') and not (str(semaine).isdigit() and 1 <= int(semaine) <= 52):
                return erreur('semaine', 'Semaine de S1 à S52.')
            ligne.semaine = int(semaine) if semaine not in (None, '') else None
        ligne.save()
        apres = next(l for l in lignes_sharepoint(code) if l['id'] == projet.id)
        from .models import HistoriqueSharepoint
        auteur = getattr(request.user, 'employe', None)
        for champ, libelle in CHAMPS_HISTORIQUE.items():
            if str(avant.get(champ) or '') != str(apres.get(champ) or ''):
                HistoriqueSharepoint.objects.create(tableau=code, projet=projet, champ=champ, libelle=libelle, auteur=auteur,
                                                    ancienne_valeur=str(avant.get(champ) or ''), nouvelle_valeur=str(apres.get(champ) or ''))
        return Response(apres)


class HistoriqueSharepointView(APIView):
    """L'historique d'un tableau Livraison SharePoint (?projet= pour une ligne)."""
    tableau = None

    def get(self, request):
        from .models import HistoriqueSharepoint
        verifier_onglet(request.user, self.tableau)
        historique = HistoriqueSharepoint.objects.filter(tableau=code_sharepoint(self.tableau)).select_related('projet__affaire', 'auteur')
        if str(request.query_params.get('projet') or '').isdigit():
            historique = historique.filter(projet_id=request.query_params['projet'])
        return Response([{'date': h.date, 'projet': h.projet.nom, 'projet_id': h.projet_id, 'affaire': h.projet.affaire.nom,
                          'libelle': h.libelle, 'ancienne_valeur': h.ancienne_valeur, 'nouvelle_valeur': h.nouvelle_valeur,
                          'auteur': h.auteur.identifiant if h.auteur else ''} for h in historique[:300]])


class DonneesView(APIView):
    """Tableau Livraison > Données : les agences (liste de choix de Livraison SharePoint)."""

    def get(self, request):
        from .models import DonneeTableauLivraison
        # Lecture : aussi pour remplir la liste « Agence » de Livraison SharePoint
        verifier(request.user, ONGLET, 'voir')
        from autorisations.droits import peut
        if not (peut(request.user, MODULES['donnees'], 'voir') or peut_un_sharepoint(request.user)):
            verifier(request.user, MODULES['donnees'], 'voir')
        categorie = request.query_params.get('categorie', 'AGENCE')
        return Response([{'id': x.id, 'categorie': x.categorie, 'valeur': x.valeur, 'ordre': x.ordre}
                         for x in DonneeTableauLivraison.objects.filter(categorie=categorie)])

    def post(self, request):
        from .models import DonneeTableauLivraison
        verifier_onglet(request.user, 'donnees', 'modifier')
        valeur = str(request.data.get('valeur') or '').strip()
        categorie = request.data.get('categorie', 'AGENCE')
        if not valeur:
            return Response({'detail': 'Indiquez une valeur.', 'erreurs': {'valeur': ['Indiquez une valeur.']}}, status=400)
        if DonneeTableauLivraison.objects.filter(categorie=categorie, valeur__iexact=valeur).exists():
            return Response({'detail': 'Cette valeur existe déjà.', 'erreurs': {'valeur': ['Cette valeur existe déjà.']}}, status=400)
        x = DonneeTableauLivraison.objects.create(categorie=categorie, valeur=valeur)
        return Response({'id': x.id, 'categorie': x.categorie, 'valeur': x.valeur, 'ordre': x.ordre}, status=201)


class DonneeView(APIView):
    def patch(self, request, pk):
        from .models import DonneeTableauLivraison
        verifier_onglet(request.user, 'donnees', 'modifier')
        x = DonneeTableauLivraison.objects.filter(pk=pk).first()
        if x is None:
            return Response({'detail': 'Introuvable.'}, status=404)
        valeur = str(request.data.get('valeur') or '').strip()
        if not valeur:
            return Response({'detail': 'Indiquez une valeur.'}, status=400)
        if DonneeTableauLivraison.objects.filter(categorie=x.categorie, valeur__iexact=valeur).exclude(pk=x.pk).exists():
            return Response({'detail': 'Cette valeur existe déjà.'}, status=400)
        x.valeur = valeur
        x.save(update_fields=['valeur'])
        return Response({'id': x.id, 'categorie': x.categorie, 'valeur': x.valeur, 'ordre': x.ordre})

    def delete(self, request, pk):
        from .models import DonneeTableauLivraison
        verifier_onglet(request.user, 'donnees', 'modifier')
        DonneeTableauLivraison.objects.filter(pk=pk).delete()   # les lignes qui l'utilisaient repassent à « vide »
        return Response(status=204)



def parametres_dict():
    from .models import ParametresTableauLivraison
    p = ParametresTableauLivraison.actuels()
    return {'couleur_positive': p.couleur_positive, 'couleur_negative': p.couleur_negative, 'couleur_zero': p.couleur_zero,
            'couleurs_factures': p.couleurs_factures, 'livrables': p.livrables,
            'sources_livrables': ParametresTableauLivraison.SOURCES_LIVRABLES}


class ParametresTableauLivraisonView(APIView):
    """Couleurs : lecture pour Livraison SharePoint ou Données ; modification avec Données > Modifier."""

    def get(self, request):
        from autorisations.droits import peut
        verifier(request.user, ONGLET, 'voir')
        if not (peut(request.user, MODULES['donnees'], 'voir') or peut_un_sharepoint(request.user)):
            verifier(request.user, MODULES['donnees'], 'voir')
        return Response(parametres_dict())

    def put(self, request):
        import re

        from .models import ParametresTableauLivraison
        verifier_onglet(request.user, 'donnees', 'modifier')
        couleur = re.compile(r'^#[0-9A-Fa-f]{6}$')
        p = ParametresTableauLivraison.actuels()
        for champ in ('couleur_positive', 'couleur_negative', 'couleur_zero'):
            if champ in request.data:
                if not couleur.match(str(request.data[champ])):
                    return Response({'detail': f'Couleur invalide : {request.data[champ]} (format #RRGGBB).'}, status=400)
                setattr(p, champ, str(request.data[champ]).upper())
        if 'couleurs_factures' in request.data:
            liste = [str(c).upper() for c in (request.data['couleurs_factures'] or [])]
            if not liste or not all(couleur.match(c) for c in liste):
                return Response({'detail': 'Au moins une couleur, au format #RRGGBB.'}, status=400)
            p.couleurs_factures = liste[:24]
        if 'livrables' in request.data:
            regles = request.data['livrables'] or {}
            if not isinstance(regles, dict) or any(k not in ParametresTableauLivraison.LIVRABLES_DEFAUT or v not in ParametresTableauLivraison.SOURCES_LIVRABLES
                                                    for k, v in regles.items()):
                return Response({'detail': 'Règle inconnue : pour Fixe, Horaire, Quantité ou Non renseigné, choisir Quantité, Temps, 1 (forfait) ou Vide.'},
                                status=400)
            p.livrables = {**p.livrables, **regles}
        p.save()
        return Response(parametres_dict())



class AgencesView(APIView):
    """La liste des agences (id et nom) pour le formulaire d'affaire : lisible par toute personne connectée.
    Leur gestion (ajouter, renommer, supprimer) reste dans Tableau Livraison > Données."""

    def get(self, request):
        from .models import DonneeTableauLivraison
        return Response([{'id': a.id, 'valeur': a.valeur} for a in DonneeTableauLivraison.objects.filter(categorie='AGENCE')])
