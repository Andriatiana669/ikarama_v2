# backend/gsheets/export_tout.py
"""
Google Sheet > Mes feuilles > « Exporter tout » : toutes les données des feuilles choisies, en un seul fichier.
Présentation au choix : un onglet par feuille (avec ses critères de qualité), ou un seul tableau avec une colonne
« Feuille ». Mêmes colonnes que l'export d'une feuille ; seulement les feuilles que la personne peut exporter.
"""
from .models import LigneFeuille

COLONNES = [
    ('numero', 'ID', False), ('employe_details.identifiant', 'Employé', False), ('type_membre', 'Type de membre', False),
    ('marche.num_affaire', 'Num affaire', False), ('marche.nom_affaire', 'Nom affaire', False), ('marche.prestation', 'Prestation', False),
    ('marche.projet', 'Projet / Commune', False), ('marche.description', 'Description', False),
    ('difficulte_details.difficulte', 'Difficulté', True), ('difficulte_details.coefficient', 'Coefficient de difficulté', True),
    ('marche.unite', 'Unité', False),
    ('marche.quantite', 'Quantité', True), ('temps_estimatif', 'Temps Estimatif', True), ('temps_prod', 'Temps de prod', True),
    ('date_debut', 'Date de début', False), ('statut_details.nom', 'Statut', False), ('avancement', 'Avancement', True),
    ('commentaires', 'Commentaires', False), ('marche.rendement_objectif', 'Rendement objectif / j', True),
    ('rendement_prod', 'Rendement prod', True), ('controleur_details.identifiant', 'Contrôleur', False),
    ('statut_controle_details.nom', 'Statut de contrôle', False), ('temps_estimatif_controle', 'Temps Estimatif Contrôle', True),
    ('temps_controle', 'Temps de contrôle', True),
    ('commentaires_controle', 'Commentaires contrôle', False), ('nb_reprises', 'Nombre de reprises', True),
    ('employe_reprise_details.identifiant', 'Employé reprise', False), ('temps_reprise', 'Temps de reprise', True),
    ('commentaires_reprise', 'Commentaires reprise', False), ('rendement_total', 'Rendement total', True),
    ('marche.date_livraison', 'Date de livraison initiale', False), ('note_rendement', 'Note de rendement', True),
    ('note_qualite', 'Note de qualité', True), ('modifie_par_details.identifiant', 'Dernière modification', False),
]


def colonnes_de(feuille=None):
    colonnes = [{'cle': c, 'libelle': l, 'nombre': n} for c, l, n in COLONNES]
    if feuille is not None and feuille.utiliser_criteres:
        position = next(i for i, c in enumerate(colonnes) if c['cle'] == 'modifie_par_details.identifiant')
        colonnes[position:position] = [{'cle': f'notes.{c.id}', 'libelle': f'Critère {c.numero}', 'nombre': True}
                                       for c in feuille.criteres.all()]
    return colonnes


def lignes_de(feuille, request):
    from .serializers import LigneSerializer
    lignes = (LigneFeuille.objects.filter(feuille=feuille).order_by('numero')
              .select_related('feuille', 'statut', 'statut_controle', 'employe', 'controleur', 'employe_reprise', 'modifie_par',
                              'description__projet__affaire', 'description__projet__prestation', 'description__projet__rendement')
              .prefetch_related('notes', 'feuille__criteres'))
    return LigneSerializer(lignes, many=True, context={'request': request}).data


def onglets(feuilles, mode, request):
    if mode == 'tableau':
        colonnes = [{'cle': 'feuille', 'libelle': 'Feuille', 'nombre': False}] + colonnes_de()
        lignes = [{**l, 'feuille': f.nom} for f in feuilles for l in lignes_de(f, request)]
        return [('Toutes les feuilles', colonnes, lignes)]
    return [(f.nom, colonnes_de(f), lignes_de(f, request)) for f in feuilles]
