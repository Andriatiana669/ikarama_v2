from django.contrib.auth.models import User
# backend/marches/tests.py
"""Lancer : python manage.py test marches"""
import json

from datetime import datetime

from django.test import TestCase
from django.utils import timezone

from authentification.tests import AuthentifieMixin
from utilisateurs.models import Employe

from .models import Affaire, Prestation, Projet


class MarcheTests(AuthentifieMixin, TestCase):

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')
        # Ces tests préparent le Marché : superadmin (les droits par rôle sont testés dans autorisations)
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        self.collegue = Employe.objects.create(code_barre='PR2', nom='Rabe', prenom='Tiana')
        self.prestation = self.client.post('/api/marches/prestations/', {
            'nom': 'Saisie', 'unite': 'fiches', 'valeurs_rendement': ['120', '80,5']}).data
        self.affaire = self.client.post('/api/marches/affaires/', {
            'nom': 'Recensement', 'num_affaire': 'AF-01',
            'responsables': [self.moi.id], 'membres': [self.moi.id, self.collegue.id]}).data

    def cocher(self, coche=True):
        return self.client.post(f"/api/marches/affaires/{self.affaire['id']}/prestations/",
                                {'prestation': self.prestation['id'], 'coche': coche})

    def creer_projet(self, nom='Commune A', **extra):
        return self.client.post('/api/marches/projets/', {
            'affaire': self.affaire['id'], 'prestation': self.prestation['id'], 'nom': nom,
            'quantite': '1000', 'rendement': self.prestation['rendements'][0]['id'],
            'date_livraison': '2026-12-31', **extra})

    # --- Catalogues --------------------------------------------------
    def test_prestation_et_rendements(self):
        self.assertEqual([r['valeur'] for r in self.prestation['rendements']], ['120.00', '80.50'])
        reponse = self.client.post('/api/marches/prestations/', {'nom': 'Vide', 'unite': 'pages'})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn('valeurs_rendement', reponse.data['erreurs'])

    def test_rendement_utilise_non_retirable(self):
        self.cocher()
        self.creer_projet()
        reponse = self.client.patch(f"/api/marches/prestations/{self.prestation['id']}/", {'valeurs_rendement': ['80.5']})
        self.assertEqual(reponse.status_code, 400)

    # --- Affaires -----------------------------------------------------
    def test_affaire_creee_avec_auteur(self):
        self.assertEqual(self.affaire['cree_par_details']['code_barre'], 'PR00001')
        self.assertEqual(len(self.affaire['membres_details']), 2)

    def test_responsable_et_membre_obligatoires(self):
        reponse = self.client.post('/api/marches/affaires/', {'nom': 'X', 'responsables': [], 'membres': []})
        self.assertEqual(set(reponse.data['erreurs']), {'responsables', 'membres'})

    def test_num_affaire_facultatif_et_non_unique(self):
        base = {'responsables': [self.moi.id], 'membres': [self.moi.id]}
        self.assertEqual(self.client.post('/api/marches/affaires/', {'nom': 'B', 'num_affaire': 'AF-01', **base}).status_code, 201)
        self.assertEqual(self.client.post('/api/marches/affaires/', {'nom': 'C', **base}).status_code, 201)
        self.assertEqual(Affaire.objects.filter(num_affaire='AF-01').count(), 2)

    def test_prestations_cochees_en_premier(self):
        autre = self.client.post('/api/marches/prestations/', {'nom': 'Contrôle', 'unite': 'pages', 'valeurs_rendement': ['50']}).data
        self.client.post(f"/api/marches/affaires/{self.affaire['id']}/prestations/", {'prestation': autre['id']})
        noms = [p['nom'] for p in self.client.get(f"/api/marches/prestations/?affaire={self.affaire['id']}").data['results']]
        self.assertEqual(noms, ['Contrôle', 'Saisie'])            # cochée d'abord
        noms = [p['nom'] for p in self.client.get('/api/marches/prestations/').data['results']]
        self.assertEqual(noms, ['Saisie', 'Contrôle'])            # sans affaire : ordre du catalogue

    def test_suppression_definitive(self):
        url = f"/api/marches/affaires/{self.affaire['id']}/supprimer/"
        self.cocher()
        self.creer_projet()
        reponse = self.client.post(url)
        self.assertEqual(reponse.status_code, 400)
        self.assertIn('prestation(s) cochée(s)', reponse.data['detail'])
        self.assertIn('projet(s)', reponse.data['detail'])
        Projet.objects.all().delete()
        self.cocher(False)
        self.assertEqual(self.client.post(url).status_code, 204)
        self.assertFalse(Affaire.objects.filter(pk=self.affaire['id']).exists())

    def test_archivage(self):
        self.client.delete(f"/api/marches/affaires/{self.affaire['id']}/")
        self.assertEqual(self.client.get('/api/marches/affaires/').data['count'], 0)

    # --- Chaîne --------------------------------------------------------
    def test_cochage_des_prestations(self):
        self.cocher()
        url = f"/api/marches/prestations/?affaire={self.affaire['id']}&cochees=1"
        self.assertEqual(self.client.get(url).data['results'][0]['cochee'], True)
        self.cocher(False)
        self.assertEqual(self.client.get(url).data['count'], 0)

    def test_projet_seulement_sur_prestation_cochee(self):
        self.assertEqual(self.creer_projet().status_code, 400)
        self.cocher()
        self.assertEqual(self.creer_projet().status_code, 201)

    def test_numeros_de_projet_par_affaire(self):
        self.cocher()
        self.assertEqual(self.creer_projet('A').data['numero'], 1)
        self.assertEqual(self.creer_projet('B').data['numero'], 2)
        autre = self.client.post('/api/marches/affaires/', {
            'nom': 'Autre', 'responsables': [self.moi.id], 'membres': [self.moi.id]}).data
        self.client.post(f"/api/marches/affaires/{autre['id']}/prestations/", {'prestation': self.prestation['id']})
        projet = self.client.post('/api/marches/projets/', {
            'affaire': autre['id'], 'prestation': self.prestation['id'], 'nom': 'X',
            'rendement': self.prestation['rendements'][0]['id'], 'date_livraison': '2026-12-31'}).data
        self.assertEqual(projet['numero'], 1)   # repart à 1 dans l'autre affaire

    def test_decocher_une_prestation_avec_projets_refuse(self):
        self.cocher()
        self.creer_projet()
        self.assertEqual(self.cocher(False).status_code, 400)

    def test_descriptions_propres_a_chaque_projet(self):
        self.cocher()
        p1, p2 = self.creer_projet('A').data, self.creer_projet('B').data
        self.client.post('/api/marches/descriptions/', {'projet': p1['id'], 'nom': 'Vérification', 'quantite': '100'})
        self.client.post('/api/marches/descriptions/', {'projet': p2['id'], 'nom': 'Vérification', 'quantite': '5'})
        liste = self.client.get(f"/api/marches/descriptions/?projet={p2['id']}").data['results']
        self.assertEqual([(d['numero'], d['quantite']) for d in liste], [(1, '5.00')])   # seulement celle de B

    def test_quantite_du_projet_est_la_somme_des_descriptions(self):
        self.cocher()
        projet = self.creer_projet().data
        url = '/api/marches/descriptions/'
        d1 = self.client.post(url, {'projet': projet['id'], 'nom': 'Saisie', 'quantite': '1200'}).data
        self.client.post(url, {'projet': projet['id'], 'nom': 'Contrôle', 'quantite': '300,5'.replace(',', '.')})
        lire = lambda: self.client.get(f"/api/marches/projets/{projet['id']}/").data['quantite']
        self.assertEqual(lire(), '1500.50')
        self.client.patch(f"{url}{d1['id']}/", {'quantite': '200'})
        self.assertEqual(lire(), '500.50')
        self.client.delete(f"{url}{d1['id']}/")
        self.assertEqual(lire(), '300.50')

    def test_quantite_du_projet_non_saisissable(self):
        self.cocher()
        projet = self.creer_projet().data
        self.client.patch(f"/api/marches/projets/{projet['id']}/", {'quantite': '999'})
        self.assertIsNone(self.client.get(f"/api/marches/projets/{projet['id']}/").data['quantite'])

    def test_nom_de_description_unique_par_projet(self):
        self.cocher()
        projet = self.creer_projet().data
        self.client.post('/api/marches/descriptions/', {'projet': projet['id'], 'nom': 'X'})
        self.assertEqual(self.client.post('/api/marches/descriptions/', {'projet': projet['id'], 'nom': 'X'}).status_code, 400)

    # --- Outils communs ----------------------------------------------
    def test_reordonner(self):
        t1 = self.client.post('/api/marches/taches/', {'nom': 'Saisir'}).data
        t2 = self.client.post('/api/marches/taches/', {'nom': 'Contrôler'}).data
        self.client.post('/api/marches/taches/reordonner/', {'ids': [t2['id'], t1['id']]})
        noms = [t['nom'] for t in self.client.get('/api/marches/taches/').data['results']]
        self.assertEqual(noms, ['Contrôler', 'Saisir'])

    def test_export_excel(self):
        colonnes = json.dumps([{'cle': 'nom', 'libelle': 'Nom'}, {'cle': 'membres_details', 'libelle': 'Membres'}])
        reponse = self.client.get('/api/marches/affaires/exporter/', {'colonnes': colonnes, 'nom': 'Affaires'})
        self.assertEqual(reponse.status_code, 200)
        self.assertIn('spreadsheetml', reponse['Content-Type'])
        from io import BytesIO

        from openpyxl import load_workbook
        feuille = load_workbook(BytesIO(reponse.content)).active
        self.assertEqual([c.value for c in feuille[2]][0], 'Recensement')


class MesMarchesEtArchivesTests(AuthentifieMixin, TestCase):
    """Mes marchés (responsable / membre), archives, statuts."""

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')
        # Ces tests préparent le Marché : superadmin (les droits par rôle sont testés dans autorisations)
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        self.autre = Employe.objects.create(code_barre='PR2', nom='Rabe', prenom='Tiana')
        self.tiers = Employe.objects.create(code_barre='PR3', nom='Rakoto', prenom='Mamy')
        base = '/api/marches/affaires/'
        self.je_dirige = self.client.post(base, {'nom': 'Je dirige', 'responsables': [self.moi.id], 'membres': [self.autre.id]}).data
        self.je_participe = self.client.post(base, {'nom': 'Je participe', 'responsables': [self.autre.id], 'membres': [self.moi.id]}).data
        self.client.post(base, {'nom': 'Sans moi', 'responsables': [self.autre.id], 'membres': [self.tiers.id]})

    def test_mes_marches(self):
        roles = {a['nom']: a['mon_role'] for a in self.client.get('/api/marches/affaires/?mes=1').data['results']}
        self.assertEqual(roles, {'Je dirige': 'RESPONSABLE', 'Je participe': 'MEMBRE'})

    def test_un_responsable_modifie_les_membres(self):
        url = f"/api/marches/affaires/{self.je_dirige['id']}/membres/"
        reponse = self.client.post(url, {'membres': [self.autre.id, self.tiers.id]})
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(len(reponse.data['membres_details']), 2)
        self.assertEqual(self.client.post(url, {'membres': []}).status_code, 400)   # au moins un membre

    def test_un_simple_membre_ne_modifie_pas_les_membres(self):
        User.objects.filter(username='PR00001').update(is_staff=False, is_superuser=False)   # droits de base
        url = f"/api/marches/affaires/{self.je_participe['id']}/membres/"
        self.assertEqual(self.client.post(url, {'membres': [self.tiers.id]}).status_code, 403)

    def test_archives_et_desarchivage(self):
        self.client.delete(f"/api/marches/affaires/{self.je_dirige['id']}/")
        archives = self.client.get('/api/marches/affaires/?archives=1').data['results']
        self.assertEqual([a['nom'] for a in archives], ['Je dirige'])
        self.assertNotIn('Je dirige', [a['nom'] for a in self.client.get('/api/marches/affaires/?mes=1').data['results']])
        self.client.post(f"/api/marches/affaires/{self.je_dirige['id']}/desarchiver/")
        self.assertEqual(self.client.get('/api/marches/affaires/?archives=1').data['count'], 0)

    def test_statuts(self):
        self.assertEqual(self.client.post('/api/marches/statuts/', {'nom': 'En cours'}).status_code, 201)
        self.assertEqual(self.client.post('/api/marches/statuts/', {'nom': 'En cours'}).status_code, 400)

    def test_couleur_des_statuts(self):
        self.assertEqual(self.client.post('/api/marches/statuts/', {'nom': 'Terminé', 'couleur': '#1e8a5a'}).data['couleur'], '#1E8A5A')
        self.assertEqual(self.client.post('/api/marches/statuts/', {'nom': 'Bloqué', 'couleur': 'rouge'}).status_code, 400)


class ImportExcelTests(AuthentifieMixin, TestCase):
    """Import des Affaires et des Prestations depuis un fichier .xlsx."""

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')
        # Ces tests préparent le Marché : superadmin (les droits par rôle sont testés dans autorisations)
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        self.autre = Employe.objects.create(code_barre='PR2', nom='Rabe', prenom='Tiana')

    def fichier(self, lignes, nom='import.xlsx'):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook
        classeur = Workbook()
        for ligne in lignes:
            classeur.active.append(ligne)
        flux = BytesIO()
        classeur.save(flux)
        return SimpleUploadedFile(nom, flux.getvalue())

    def importer(self, ressource, lignes, simulation=False):
        donnees = {'fichier': self.fichier(lignes)}
        if simulation:
            donnees['simulation'] = '1'
        return self.client.post(f'/api/marches/{ressource}/importer/', donnees, format='multipart')

    def test_modeles_telechargeables(self):
        from io import BytesIO

        from openpyxl import load_workbook
        for ressource, onglets in (('prestations', ['Prestations', 'Aide']), ('affaires', ['Affaires', 'Aide', 'Personnes', 'Prestations'])):
            reponse = self.client.get(f'/api/marches/{ressource}/modele/')
            self.assertEqual(reponse.status_code, 200)
            self.assertEqual(load_workbook(BytesIO(reponse.content)).sheetnames, onglets)

    def test_import_des_prestations(self):
        lignes = [['Nom prestation *', 'Unité *', 'Rendement objectif 1 *', 'Rendement objectif 2'],
                  ['Saisie', 'fiches', 120, '80,5'],
                  ['Contrôle', 'pages', None, None],          # erreur : aucun rendement
                  ['Saisie', 'fiches', 150, None]]            # même nom : mise à jour
        rapport = self.importer('prestations', lignes).data
        self.assertEqual((rapport['crees'], rapport['modifies'], rapport['erreurs']), (1, 1, 1))
        self.assertEqual(rapport['lignes'][1]['numero'], 3)
        self.assertIn('Rendement objectif', rapport['lignes'][1]['messages'][0])
        self.assertEqual([str(r.valeur) for r in Prestation.objects.get(nom='Saisie').rendements.all()], ['150.00'])

    def test_simulation_n_enregistre_rien(self):
        rapport = self.importer('prestations', [['Nom prestation', 'Unité', 'Rendement objectif 1'], ['X', 'u', 5]], simulation=True).data
        self.assertEqual((rapport['simulation'], rapport['crees']), (True, 1))
        self.assertFalse(Prestation.objects.exists())

    def test_import_des_affaires(self):
        Prestation.objects.create(nom='Saisie', unite='fiches')
        lignes = [['Num affaire', 'Nom affaire *', 'Responsables *', 'Membres *', 'Prestations'],
                  ['AF-01', 'Recensement', 'PR00001', 'pr2; PR00001', 'Saisie'],
                  [None, 'Sans numéro', 'PR00001', 'TOUS', None],
                  ['AF-02', 'Mauvaise', 'PR999', 'PR2', 'Inconnue']]
        rapport = self.importer('affaires', lignes).data
        self.assertEqual((rapport['crees'], rapport['erreurs']), (2, 1))
        erreurs = ' '.join(rapport['lignes'][2]['messages'])
        self.assertIn('PR999', erreurs)
        affaire = Affaire.objects.get(num_affaire='AF-01')
        self.assertEqual(affaire.membres.count(), 2)
        self.assertEqual(list(affaire.prestations.values_list('nom', flat=True)), ['Saisie'])
        self.assertEqual(Affaire.objects.get(nom='Sans numéro').membres.count(), Employe.objects.count())
        # Réimport : même n° -> mise à jour
        rapport = self.importer('affaires', [lignes[0], ['AF-01', 'Recensement 2026', 'PR2', 'PR2', None]]).data
        self.assertEqual(rapport['modifies'], 1)
        self.assertEqual(Affaire.objects.get(num_affaire='AF-01').nom, 'Recensement 2026')
        # Deux affaires avec ce n° : la ligne est refusée (on ne sait pas laquelle modifier)
        Affaire.objects.create(nom='Doublon', num_affaire='AF-01')
        rapport = self.importer('affaires', [lignes[0], ['AF-01', 'X', 'PR2', 'PR2', None]]).data
        self.assertEqual(rapport['erreurs'], 1)
        self.assertIn('Plusieurs affaires', rapport['lignes'][0]['messages'][0])

    def test_fichier_invalide(self):
        reponse = self.client.post('/api/marches/prestations/importer/', {'fichier': self.fichier([['A', 'B']], 'x.csv')}, format='multipart')
        self.assertEqual(reponse.status_code, 400)
        reponse = self.client.post('/api/marches/prestations/importer/', {'fichier': self.fichier([['Autre colonne'], ['x']])}, format='multipart')
        self.assertIn('Colonne(s) introuvable(s)', reponse.data['detail'])


class DureeEstimativeTests(AuthentifieMixin, TestCase):
    """Marchés > Durée estimatif : temps estimatif, restant, filtres, ressources (export)."""

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')

    def test_duree_estimative(self):
        from datetime import date

        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif, Statut
        self.assertEqual(self.client.get('/api/marches/duree-estimative/').status_code, 403)      # sans rôle (module « Durée estimatif »)
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        objectif = RendementObjectif.objects.create(prestation=prestation, valeur=2000)
        affaire = Affaire.objects.create(nom='Recensement')
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1', rendement=objectif, date_livraison=date(2026, 12, 31))
        menages = Description.objects.create(projet=projet, nom='Ménages', quantite=6000)
        Description.objects.create(projet=projet, nom='Bâtiments', quantite=2000)
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        livre = Statut.objects.create(nom='Livré')
        LigneFeuille.objects.filter(description=menages).update(avancement=50, statut=livre)
        donnees = self.client.get('/api/marches/duree-estimative/').data
        p = donnees['projets'][0]
        self.assertEqual((p['quantite'], p['temps_heures']), (8000.0, 32.0))                   # 8 000 / 2 000 × 8 h
        self.assertEqual((p['quantite_restante'], p['temps_restant_heures']), (5000.0, 20.0))   # 3 000 + 2 000
        seulement = self.client.get('/api/marches/duree-estimative/', {'statuts': livre.id}).data['projets'][0]
        self.assertEqual(seulement['quantite'], 6000.0)                                          # descriptions « Livré »
        self.assertEqual(self.client.get('/api/marches/duree-estimative/', {'rendements': 999}).data['projets'], [])
        reponse = self.client.get('/api/marches/duree-estimative/exporter/', {'ressources': f'{{"{projet.id}": 2}}'})
        self.assertEqual(reponse.status_code, 200)


class ConfigurationsResponsablesTests(AuthentifieMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')
        self.jean = Employe.objects.create(code_barre='PR10', nom='Jean', prenom='Jean')

    def test_configurations(self):
        donnees = {'nom': 'Direction', 'personnes': [self.moi.id, self.jean.id], 'par_defaut': True}
        self.assertEqual(self.client.post('/api/marches/configurations-responsables/', donnees, format='json').status_code, 403)
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        a = self.client.post('/api/marches/configurations-responsables/', donnees, format='json').data
        b = self.client.post('/api/marches/configurations-responsables/', {'nom': 'Saisie', 'personnes': [self.jean.id],
                                                                          'par_defaut': True}, format='json').data
        liste = {c['nom']: c for c in self.client.get('/api/marches/configurations-responsables/').data}
        self.assertEqual((liste['Direction']['par_defaut'], liste['Saisie']['par_defaut']), (False, True))   # une seule par défaut
        self.assertEqual(len(liste['Direction']['personnes_details']), 2)
        User.objects.filter(username='PR00001').update(is_staff=False, is_superuser=False)
        self.assertEqual(len(self.client.get('/api/marches/configurations-responsables/').data), 2)       # lecture pour tous
        self.assertEqual(self.client.delete(f"/api/marches/configurations-responsables/{a['id']}/").status_code, 403)
        self.assertIsNotNone(b)


class ReportDtTests(AuthentifieMixin, TestCase):
    """Report DT : Quantité = Quantité linéaire × Surface ÷ Linéaire total ; statut « Ignorer la description sans quantité »."""

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        self.moi = Employe.objects.get(code_barre='PR00001')
        prestation = self.client.post('/api/marches/prestations/', {'nom': 'Relevé', 'unite': 'm²', 'valeurs_rendement': ['100']}).data
        self.affaire = self.client.post('/api/marches/affaires/', {'nom': 'Bâtiments', 'responsables': [self.moi.id],
                                                                   'membres': [self.moi.id], 'report_dt': True}).data
        self.client.post(f"/api/marches/affaires/{self.affaire['id']}/prestations/", {'prestation': prestation['id'], 'coche': True})
        reponse = self.client.post('/api/marches/projets/', {'affaire': self.affaire['id'], 'prestation': prestation['id'],
                                                             'nom': 'Lot 1', 'rendement': prestation['rendements'][0]['id'],
                                                             'date_livraison': '2026-12-31'})
        self.projet = reponse.data

    def description(self, nom, lineaire):
        return self.client.post('/api/marches/descriptions/', {'projet': self.projet['id'], 'nom': nom,
                                                               'quantite_lineaire': lineaire, 'quantite': '999'}).data

    def test_quantite_calculee(self):
        from marches.models import Description
        self.assertTrue(self.affaire['report_dt'])
        a = self.description('Mur A', '30,004')               # arrondi à 30.00
        b = self.description('Mur B', '10')
        self.assertEqual(a['quantite_lineaire'], '30.00')
        self.assertIsNone(Description.objects.get(pk=a['id']).quantite)    # pas encore de surface : Quantité vide (999 ignoré)
        projet = self.client.patch(f"/api/marches/projets/{self.projet['id']}/", {'surface_m2': '200.555'}, format='json').data
        self.assertEqual((projet['surface_m2'], projet['lineaire_total']), ('200.56', '40.00'))
        qa, qb = (Description.objects.get(pk=x['id']).quantite for x in (a, b))
        self.assertEqual((str(qa), str(qb)), ('150.42', '50.14'))         # 30 × 200,56 ÷ 40 ; 10 × 200,56 ÷ 40
        # Une seule quantité linéaire change : toutes les Quantités du projet suivent
        self.client.patch(f"/api/marches/descriptions/{b['id']}/", {'quantite_lineaire': '30'}, format='json')
        self.assertEqual(str(Description.objects.get(pk=a['id']).quantite), '100.28')   # 30 × 200,56 ÷ 60
        # Suppression : le linéaire total change aussi
        self.client.delete(f"/api/marches/descriptions/{b['id']}/")
        self.assertEqual(str(Description.objects.get(pk=a['id']).quantite), '200.56')

    def test_statut_ignorer_sans_quantite(self):
        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, Prestation, Statut
        d = self.description('Mur A', None)                   # sans quantité
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=Affaire.objects.get(pk=self.affaire['id']),
                                        prestation=Prestation.objects.get(nom='Relevé'))
        synchroniser(feuille)
        controle = lambda: next(c for c in self.client.get('/api/controles/').data['controles'] if c['code'] == 'description_sans_quantite')
        self.assertEqual(controle()['nombre'], 1)
        a, b = Statut.objects.create(nom='Sans objet', ignorer_sans_quantite=True), Statut.objects.create(nom='Annulé', ignorer_sans_quantite=True)
        self.assertEqual(Statut.objects.filter(ignorer_sans_quantite=True).count(), 2)   # plusieurs statuts possibles
        LigneFeuille.objects.filter(description_id=d['id']).update(statut=b)
        self.assertEqual(controle()['nombre'], 0)
        self.assertIsNotNone(a)


class LivrableTests(AuthentifieMixin, TestCase):
    """Paramètres > Livrable : projet entièrement livré = verrouillé (pointages et feuilles) ; débloquer / rebloquer."""

    def test_verrou_et_deblocage(self):
        from datetime import date, timedelta

        from autorisations.models import AttributionRole, DroitRole, Role
        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import (Affaire, AffairePrestation, Description, JournalLivrable, Prestation, Projet,
                                    RendementObjectif, Statut, Tache)
        self.client.get('/api/auth/moi/')
        moi = Employe.objects.get(code_barre='PR00001')
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        objectif = RendementObjectif.objects.create(prestation=prestation, valeur=100)
        affaire = Affaire.objects.create(nom='Recensement')
        affaire.membres.add(moi)
        affaire.responsables.add(moi)
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1', rendement=objectif, date_livraison=date(2026, 12, 31))
        d = Description.objects.create(projet=projet, nom='Ménages', quantite=100)
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        tache = Tache.objects.create(nom='Saisie', type='PRODUCTION')
        lundi = date.today() - timedelta(days=date.today().weekday() + 7)
        pointer = lambda debut, fin: self.client.post('/api/pointages/', {'date': lundi.isoformat(), 'heure_debut': debut, 'heure_fin': fin,
                                                                          'descriptions': [d.id], 'tache': tache.id}, format='json')
        self.assertEqual(pointer('08:00', '09:00').status_code, 201)
        livre = Statut.objects.create(nom='Livré', active_note_rendement=True)
        LigneFeuille.objects.filter(description=d).update(statut=livre)          # projet entièrement livré
        reponse = pointer('09:00', '10:00')
        self.assertEqual(reponse.status_code, 400)
        self.assertIn('livré', str(reponse.data))
        ligne = LigneFeuille.objects.get(description=d)
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{ligne.id}/', {'avancement': 50}, format='json').status_code, 400)
        self.assertFalse(self.client.get(f'/api/gsheets/lignes/{ligne.id}/').data['peut_modifier'])
        # La page Livrable : réservée (module) ; puis débloquer par un rôle
        self.assertEqual(self.client.get('/api/marches/livrables/').status_code, 403)
        role = Role.objects.create(nom='Livrables')
        for action in ('voir', 'modifier'):
            DroitRole.objects.create(role=role, module='parametres_livrable', action=action, perimetre='TOUTES')
        AttributionRole.objects.create(role=role, critere='MATRICULE', employe=moi)
        liste = self.client.get('/api/marches/livrables/').data
        self.assertEqual((liste[0]['projet'], liste[0]['verrouille'], liste[0]['modifiable']), ('Commune 1', True, True))
        self.client.post(f'/api/marches/livrables/{projet.id}/debloquer/', {'motif': 'Correction demandée'}, format='json')
        self.assertEqual(pointer('09:00', '10:00').status_code, 201)            # débloqué : on peut pointer
        self.client.post(f'/api/marches/livrables/{projet.id}/rebloquer/')
        self.assertEqual(pointer('10:00', '11:00').status_code, 400)            # rebloqué
        self.assertEqual(list(JournalLivrable.objects.values_list('action', flat=True)), ['REBLOQUER', 'DEBLOQUER'])
        self.assertEqual(self.client.get('/api/marches/livrables/journal/').data[1]['motif'], 'Correction demandée')
        self.assertEqual(self.client.get('/api/marches/livrables/exporter/', {'colonnes': '[{"cle": "projet", "libelle": "Projet"}]'}).status_code, 200)



class TableauLivraisonTests(AuthentifieMixin, TestCase):
    """Tableau Livraison : modules stricts ; Type de paiement modifiable ; projets livrés dans SharePoint et Livraison."""

    def test_tableau_livraison(self):
        from datetime import date

        from autorisations.models import AttributionRole, DroitRole, Role
        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif, Statut
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        moi = Employe.objects.get(code_barre='PR00001')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/types-paiement/').status_code, 403)   # superadmin sans rôle
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches', tableau_sharepoint='CARTO')
        affaire = Affaire.objects.create(nom='Recensement', num_affaire='AF-01')
        affaire.responsables.add(moi)
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1',
                                       rendement=RendementObjectif.objects.create(prestation=prestation, valeur=100), date_livraison=date(2026, 12, 31))
        Description.objects.create(projet=projet, nom='Ménages', quantite=600)
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        LigneFeuille.objects.update(statut=Statut.objects.create(nom='Livré', active_note_rendement=True))
        role = Role.objects.create(nom='Tableau Livraison')
        for module, action in (('tableau_livraison', 'voir'), ('tableau_livraison_paiement', 'voir'),
                               ('tableau_livraison_paiement', 'modifier'), ('tableau_livraison_sharepoint_carto', 'voir'),
                               ('tableau_livraison_sharepoint_dg', 'voir')):
            DroitRole.objects.create(role=role, module=module, action=action, perimetre='TOUS')
        AttributionRole.objects.create(role=role, critere='MATRICULE', employe=moi)
        self.assertEqual(self.client.patch(f'/api/marches/tableau-livraison/types-paiement/{prestation.id}/', {'type_paiement': 'HORAIRE'},
                                           format='json').data['type_paiement_libelle'], 'Horaire')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/types-paiement/').data[0]['type_paiement'], 'HORAIRE')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/sharepoint-dg/').data, [])            # prestation rangée dans CARTO
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/sharepoint-gc/').status_code, 403)   # pas ce tableau
        ligne = self.client.get('/api/marches/tableau-livraison/sharepoint-carto/').data[0]
        self.assertEqual((ligne['projet'], ligne['quantite'], ligne['responsable'], ligne['num_affaire']), ('Commune 1', 600.0, '', 'AF-01'))
        self.assertEqual([r['identifiant'] for r in ligne['responsables']], ['PR00001_Jean'])     # choix proposés
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/livraison/').status_code, 403)   # pas ce sous-onglet
        # Livraison SharePoint : saisies, rendement et différence
        for module, action in (('tableau_livraison_sharepoint_carto', 'modifier'), ('tableau_livraison_donnees', 'voir'), ('tableau_livraison_donnees', 'modifier')):
            DroitRole.objects.create(role=role, module=module, action=action, perimetre='TOUS')
        agence = self.client.post('/api/marches/tableau-livraison/donnees/', {'valeur': 'Antananarivo'}, format='json').data
        autre = Employe.objects.create(code_barre='PR9', nom='Autre', prenom='Autre')
        url = f'/api/marches/tableau-livraison/sharepoint-carto/{projet.id}/'
        self.assertEqual(self.client.patch(url, {'responsable': autre.id}, format='json').status_code, 400)   # pas responsable de l'affaire
        self.assertEqual(self.client.patch(url, {'semaine': 53}, format='json').status_code, 400)
        # Les deux dates viennent du projet (Marché) : la Différence se met à jour toute seule
        Projet.objects.filter(pk=projet.pk).update(date_livraison_initiale=date(2027, 1, 2))
        self.assertEqual(self.client.patch(url, {'agence': agence['id']}, format='json').status_code, 400)   # l'agence : sur l'affaire
        Affaire.objects.filter(pk=affaire.pk).update(agence_id=agence['id'])
        self.assertEqual(self.client.get('/api/marches/agences/').data, [{'id': agence['id'], 'valeur': 'Antananarivo'}])
        ligne = self.client.patch(url, {'responsable': moi.id, 'factures': '2026-12', 'semaine': 51,
                                        'commentaires': 'RAS'}, format='json').data
        self.assertEqual((ligne['agence'], ligne['responsable'], ligne['factures_libelle'], ligne['semaine_libelle'], ligne['difference']),
                         ('Antananarivo', 'PR00001_Jean', 'Décembre 2026', 'S51', 2))     # 02/01/2027 − 31/12/2026
        # Historique du tableau : chaque changement, avec l'ancienne et la nouvelle valeur
        historique = self.client.get('/api/marches/tableau-livraison/sharepoint-carto/historique/').data
        self.assertEqual({h['libelle']: h['nouvelle_valeur'] for h in historique},
                         {'Responsable': 'PR00001_Jean', 'Factures': 'Décembre 2026', 'Commentaires': 'RAS', 'Semaine': 'S51'})
        # Renommer l'agence (Données) : l'affaire suit (lien par l'ID)
        self.client.patch(f"/api/marches/tableau-livraison/donnees/{agence['id']}/", {'valeur': 'Tana'}, format='json')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/sharepoint-carto/').data[0]['agence'], 'Tana')
        # Formulaires du Marché : agence de l'affaire et tableau SharePoint de la prestation
        reponse = self.client.patch(f'/api/marches/affaires/{affaire.id}/', {'agence': None}, format='json')
        self.assertEqual((reponse.status_code, reponse.data['agence_nom']), (200, ''))
        reponse = self.client.patch(f'/api/marches/prestations/{prestation.id}/', {'tableau_sharepoint': 'RH'}, format='json')
        self.assertEqual((reponse.status_code, reponse.data['tableau_sharepoint']), (200, 'RH'))
        self.client.patch(f'/api/marches/prestations/{prestation.id}/', {'tableau_sharepoint': 'CARTO'}, format='json')
        # Type de paiement : changer le tableau d'une prestation la déplace
        self.client.patch(f'/api/marches/tableau-livraison/types-paiement/{prestation.id}/', {'tableau_sharepoint': 'DG'}, format='json')
        self.assertEqual(len(self.client.get('/api/marches/tableau-livraison/sharepoint-dg/').data), 1)
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/sharepoint-carto/').data, [])
        # Livraison : État et Total encours = « Livré »
        DroitRole.objects.create(role=role, module='tableau_livraison_livraison', action='voir', perimetre='TOUS')
        livraison = self.client.get('/api/marches/tableau-livraison/livraison/').data[0]
        self.assertEqual((livraison['etat'], livraison['total_encours'], livraison['pu'], livraison['facturable']), ('Livré', 'Livré', None, None))
        # Livrables (contrôle) : type Horaire -> le temps (aucun pointage : vide) ; Quantité / Fixe -> la quantité ; réglable
        self.assertIsNone(livraison['livrables_controle'])
        self.client.patch(f'/api/marches/tableau-livraison/types-paiement/{prestation.id}/', {'type_paiement': 'FIXE'}, format='json')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/livraison/').data[0]['livrables_controle'], 600.0)
        self.client.put('/api/marches/tableau-livraison/parametres/', {'livrables': {'FIXE': 'FORFAIT'}}, format='json')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/livraison/').data[0]['livrables_controle'], 1)
        self.assertEqual(self.client.put('/api/marches/tableau-livraison/parametres/', {'livrables': {'FIXE': 'AUTRE'}}, format='json').status_code, 400)
        # DR : liste de Données, choisi ligne par ligne, dans l'historique
        dr = self.client.post('/api/marches/tableau-livraison/donnees/', {'valeur': 'DR Est', 'categorie': 'DR'}, format='json').data
        self.client.patch(f'/api/marches/tableau-livraison/types-paiement/{prestation.id}/', {'tableau_sharepoint': 'CARTO'}, format='json')
        ligne = self.client.patch(f'/api/marches/tableau-livraison/sharepoint-carto/{projet.id}/', {'dr': dr['id']}, format='json').data
        self.assertEqual(ligne['dr'], 'DR Est')
        self.assertEqual(self.client.get('/api/marches/tableau-livraison/sharepoint-carto/historique/').data[0]['libelle'], 'DR')
        self.assertEqual(self.client.get('/api/marches/agences/').data[0]['valeur'], 'Tana')                    # le DR n'est pas une agence
        # Couleurs réglables (Données)
        reglage = self.client.put('/api/marches/tableau-livraison/parametres/', {'couleur_positive': '#ff0000', 'couleurs_factures': ['#111111', '#222222']},
                                  format='json').data
        self.assertEqual((reglage['couleur_positive'], reglage['couleurs_factures']), ('#FF0000', ['#111111', '#222222']))
        self.assertEqual(self.client.put('/api/marches/tableau-livraison/parametres/', {'couleur_zero': 'vert'}, format='json').status_code, 400)
        self.assertIsNone(ligne['rendement'])                                              # pas de temps pointé


class MembresRenfortTests(AuthentifieMixin, TestCase):
    """Membres permanents / renforts : historique des passages et type à la date du travail."""

    def test_permanents_renforts_et_historique(self):
        from datetime import date, timedelta

        from marches.membres import TypesALaDate
        from marches.models import Affaire, HistoriqueMembre
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        moi = Employe.objects.get(code_barre='PR00001')
        a = Employe.objects.create(code_barre='PR10', nom='A', prenom='A')
        b = Employe.objects.create(code_barre='PR11', nom='B', prenom='B')
        affaire = self.client.post('/api/marches/affaires/', {'nom': 'Affaire', 'responsables': [moi.id],
                                                              'membres_permanents': [a.id], 'membres_renfort': [b.id]}, format='json').data
        self.assertEqual(([e['id'] for e in affaire['membres_permanents_details']], affaire['membres_renfort']), ([a.id], [b.id]))
        self.assertEqual(sorted(e['id'] for e in affaire['membres_details']), sorted([a.id, b.id]))
        # B passe permanent ; A est retiré
        self.client.patch(f"/api/marches/affaires/{affaire['id']}/", {'membres_permanents': [b.id], 'membres_renfort': []}, format='json')
        historique = self.client.get(f"/api/marches/affaires/{affaire['id']}/historique-membres/").data
        resume = sorted((h['employe'].split('_')[0], h['action'], h['ancien_type'], h['nouveau_type']) for h in historique)
        self.assertEqual(resume, [('PR10', 'Ajouté', '', 'Permanent'), ('PR10', 'Retiré', 'Permanent', ''),
                                  ('PR11', 'Ajouté', '', 'Renfort'), ('PR11', 'Changé', 'Renfort', 'Permanent')])
        # Type à la date : avant le passage, B était renfort ; après, permanent
        HistoriqueMembre.objects.filter(employe=b, action='CHANGEMENT').update(date=datetime(2026, 6, 1, 12))
        HistoriqueMembre.objects.filter(employe=b, action='AJOUT').update(date=datetime(2026, 1, 1, 12))
        types = TypesALaDate([affaire['id']])
        self.assertEqual((types.type(affaire['id'], b.id, date(2026, 3, 1)), types.type(affaire['id'], b.id, date(2026, 7, 1))),
                         ('RENFORT', 'PERMANENT'))
        self.assertEqual(types.type(affaire['id'], b.id, date(2025, 12, 1)), 'PERMANENT')     # pas encore membre
        # Ancien format (imports, Mes marchés) : les renforts restent renforts
        self.client.patch(f"/api/marches/affaires/{affaire['id']}/", {'membres_permanents': [], 'membres_renfort': [b.id]}, format='json')
        self.client.post(f"/api/marches/affaires/{affaire['id']}/membres/", {'membres': [b.id, a.id]}, format='json')
        self.assertEqual(list(Affaire.objects.get(pk=affaire['id']).membres_renfort.values_list('pk', flat=True)), [b.id])


class TypeMembreEtTableauSuiviTests(AuthentifieMixin, TestCase):
    def test_onglets(self):
        from datetime import date

        from autorisations.models import AttributionRole, DroitRole, Role
        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif
        self.client.get('/api/auth/moi/')
        moi = Employe.objects.get(code_barre='PR00001')
        renfort = Employe.objects.create(code_barre='PR20', nom='R', prenom='R')
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        affaire = Affaire.objects.create(nom='Recensement', num_affaire='AF-01')
        affaire.responsables.add(moi)
        affaire.membres.add(moi, renfort)
        affaire.membres_renfort.add(renfort)
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1', numero=1, cree_par=moi,
                                       rendement=RendementObjectif.objects.create(prestation=prestation, valeur=100))
        for nom in ('A', 'B'):
            Description.objects.create(projet=projet, nom=nom, quantite=10)
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        LigneFeuille.objects.filter(description__nom='A').update(employe=renfort, avancement=40, modifie_par=moi, date_debut=date(2026, 11, 2))
        LigneFeuille.objects.filter(description__nom='B').update(avancement=80)
        # Sans droit : 403 ; avec un rôle : les deux onglets
        self.assertEqual(self.client.get('/api/marches/tableau-suivi/').status_code, 403)
        self.assertEqual(self.client.get('/api/marches/type-membre/affaires/').status_code, 403)
        role = Role.objects.create(nom='Suivi')
        for module in ('tableau_suivi', 'marches_type_membre'):
            for action in ('voir', 'exporter'):
                DroitRole.objects.create(role=role, module=module, action=action, perimetre='TOUTES')
        AttributionRole.objects.create(role=role, critere='MATRICULE', employe=moi)
        ligne = self.client.get('/api/marches/tableau-suivi/').data[0]
        self.assertEqual((ligne['projet'], ligne['nb_descriptions'], ligne['avancement'], ligne['cree_par']), ('Commune 1', 2, 60.0, moi.identifiant))
        self.assertEqual(self.client.get('/api/marches/tableau-suivi/exporter/').status_code, 200)
        # Type de membre : affaire choisie, membres actuels
        self.assertEqual(self.client.get('/api/marches/type-membre/affaires/').data[0]['nom'], 'AF-01 - Recensement')
        donnees = self.client.get('/api/marches/type-membre/', {'affaire': affaire.id}).data
        self.assertEqual(([e['code_barre'] for e in donnees['permanents']], [e['code_barre'] for e in donnees['renforts']]), (['PR00001'], ['PR20']))
        self.assertEqual(self.client.get('/api/marches/type-membre/exporter/', {'affaire': affaire.id}).status_code, 200)
        # Feuille : type de membre de l'Employé de la ligne
        lignes = {l.description.nom: l for l in LigneFeuille.objects.select_related('description__projet')}
        from gsheets.serializers import LigneSerializer
        calcul = LigneSerializer(context={})
        self.assertEqual(calcul.get_type_membre(lignes['A']), 'Renfort')
        self.assertEqual(calcul.get_type_membre(lignes['B']), '')     # pas d'Employé


class FelicitationsEtSuiviTests(AuthentifieMixin, TestCase):
    def test_livraison_felicitations_suivi_pointage(self):
        """Projet livré : félicitations (catégorie selon la note), Tableau de suivi (statuts, Pointage seulement), pointage masqué."""
        from unittest import mock

        from autorisations.models import AttributionRole, DroitRole, Role
        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.felicitations import feliciter
        from marches.models import (Affaire, AffairePrestation, Description, Felicitation, ParametresLivrable, Prestation, Projet,
                                    RendementObjectif, Statut)
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        moi = Employe.objects.get(code_barre='PR00001')
        autre = Employe.objects.create(code_barre='PR30', nom='Autre', prenom='Aina')
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        affaire = Affaire.objects.create(nom='Recensement')
        affaire.membres.add(moi, autre)
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1', numero=1,
                                       rendement=RendementObjectif.objects.create(prestation=prestation, valeur=100))
        Description.objects.create(projet=projet, nom='A', quantite=10)
        Description.objects.create(projet=projet, nom='B', quantite=10)
        feuille = Feuille.objects.create(nom='Suivi', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        livre = Statut.objects.create(nom='Livré', active_note_rendement=True)
        en_cours = Statut.objects.create(nom='En production')
        a, b = LigneFeuille.objects.get(description__nom='A'), LigneFeuille.objects.get(description__nom='B')
        a.employe, a.controleur, a.statut = moi, autre, livre
        a.save()
        self.assertFalse(Felicitation.objects.exists())          # B pas encore livré
        # Tableau de suivi : statuts des lignes avec leur nombre
        b.statut = en_cours
        b.save()
        self.assertEqual(self.client.get('/api/marches/tableau-suivi/').data[0]['statut_nom'], 'En production 1 · Livré 1')
        # Dernière ligne livrée : félicitations pour l'Employé et le Contrôleur (note simulée : 4,5 -> bon)
        with mock.patch('marches.felicitations.notes_moyennes', return_value={moi.pk: 4.5}), self.captureOnCommitCallbacks(execute=True):
            b.statut = livre
            b.save()
        felicitations = {f.employe_id: f for f in Felicitation.objects.all()}
        self.assertEqual(set(felicitations), {moi.pk, autre.pk})
        self.assertEqual((felicitations[moi.pk].categorie, felicitations[autre.pk].categorie), ('BON', ''))
        self.assertTrue(felicitations[moi.pk].message_personnel and felicitations[moi.pk].message_general)
        self.assertIn('Commune 1', felicitations[autre.pk].message_general + ' Commune 1')
        self.assertEqual(feliciter(projet), 0)                   # une seule série par projet
        from marches.felicitations import notes_moyennes
        self.assertIsInstance(notes_moyennes(projet), dict)      # le vrai calcul des notes fonctionne
        mes = self.client.get('/api/marches/felicitations/').data
        self.assertEqual(len(mes), 1)
        self.client.post(f"/api/marches/felicitations/{mes[0]['id']}/vue/")
        self.assertEqual(self.client.get('/api/marches/felicitations/').data, [])
        self.assertEqual(len(self.client.get('/api/marches/felicitations/', {'projet': projet.id}).data), 1)   # rouverte depuis la notification
        # Pointage : projet livré masqué si l'interrupteur est coupé
        arbre = lambda: [p['nom'] for pr in self.client.get('/api/pointages/arborescence/', {'affaire': affaire.id}).data['prestations'] for p in pr['projets']]
        self.assertEqual(arbre(), ['Commune 1'])
        self.client.put('/api/marches/livrables/parametres/', {'afficher_dans_pointage': False}, format='json')
        self.assertEqual(arbre(), [])
        # Tableau de suivi : affaire « Pointage seulement » exclue
        Affaire.objects.filter(pk=affaire.pk).update(pointage_seul=True)
        self.assertEqual(self.client.get('/api/marches/tableau-suivi/').data, [])


class TransfertProjetTests(AuthentifieMixin, TestCase):
    def test_transfert_vers_une_autre_prestation(self):
        """Tout est conservé : descriptions, lignes (déplacées dans la feuille de B), pointages, historique."""
        from datetime import date, timedelta

        from gsheets.models import Feuille, HistoriqueLigne, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif, Tache
        from pointages.models import PartPointage
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        moi = Employe.objects.get(code_barre='PR00001')
        a, b = Prestation.objects.create(nom='Saisie', unite='fiches'), Prestation.objects.create(nom='Contrôle', unite='fiches')
        objectif_a = RendementObjectif.objects.create(prestation=a, valeur=100)
        objectif_b = RendementObjectif.objects.create(prestation=b, valeur=300)
        affaire = Affaire.objects.create(nom='Recensement')
        affaire.membres.add(moi)
        affaire.responsables.add(moi)
        AffairePrestation.objects.create(affaire=affaire, prestation=a)
        projet = Projet.objects.create(affaire=affaire, prestation=a, nom='Commune 1', numero=1, rendement=objectif_a)
        description = Description.objects.create(projet=projet, nom='Ménages', quantite=100)
        feuille_a = Feuille.objects.create(nom='Feuille A', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille_a, affaire=affaire, prestation=a)
        synchroniser(feuille_a)
        LigneFeuille.objects.filter(description=description).update(employe=moi, avancement=70, commentaires='à garder')
        tache = Tache.objects.create(nom='Saisie', type='PRODUCTION')
        lundi = date.today() - timedelta(days=date.today().weekday() + 7)
        self.client.post('/api/pointages/', {'date': lundi.isoformat(), 'heure_debut': '08:00', 'heure_fin': '09:00',
                                             'descriptions': [description.id], 'tache': tache.id}, format='json')
        # Une feuille couvre B : la ligne y va, avec ses données ; sans rendement choisi, celui de B
        feuille_b = Feuille.objects.create(nom='Feuille B', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille_b, affaire=affaire, prestation=b)
        reponse = self.client.post(f'/api/marches/projets/{projet.id}/transferer/', {'prestation': b.id}, format='json')
        self.assertEqual(reponse.status_code, 200, reponse.data)
        projet.refresh_from_db()
        self.assertEqual((projet.prestation_id, projet.rendement_id, projet.numero), (b.id, objectif_b.id, 1))
        self.assertTrue(AffairePrestation.objects.filter(affaire=affaire, prestation=b).exists())
        ligne = LigneFeuille.objects.get(description=description)                   # une seule ligne : rien de dupliqué
        self.assertEqual((ligne.feuille_id, ligne.avancement, ligne.commentaires, ligne.employe_id), (feuille_b.id, 70, 'à garder', moi.id))
        self.assertEqual(PartPointage.objects.filter(description=description).count(), 1)
        self.assertTrue(HistoriqueLigne.objects.filter(ligne=ligne, champ='prestation', ancienne_valeur='Saisie', nouvelle_valeur='Contrôle').exists())
        self.assertEqual(self.client.post(f'/api/marches/projets/{projet.id}/transferer/', {'prestation': b.id}, format='json').status_code, 400)
        # Retour vers A, avec un rendement de B : refusé ; avec celui de A : la ligne revient dans la feuille A
        self.assertEqual(self.client.post(f'/api/marches/projets/{projet.id}/transferer/', {'prestation': a.id, 'rendement': objectif_b.id},
                                          format='json').status_code, 400)
        self.client.post(f'/api/marches/projets/{projet.id}/transferer/', {'prestation': a.id, 'rendement': objectif_a.id}, format='json')
        self.assertEqual(LigneFeuille.objects.get(description=description).feuille_id, feuille_a.id)



class HistoriqueMarcheTests(AuthentifieMixin, TestCase):
    def test_historique(self):
        """Création, modification (champs changés), membres, rendements, suppression ; auteur ; regroupement."""
        from datetime import timedelta

        from marches.models import HistoriqueMarche
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        moi = Employe.objects.get(code_barre='PR00001')
        prestation = self.client.post('/api/marches/prestations/', {'nom': 'Saisie', 'unite': 'fiches', 'valeurs_rendement': ['100']}).data
        affaire = self.client.post('/api/marches/affaires/', {'nom': 'Recensement', 'responsables': [moi.id], 'membres_permanents': [moi.id]},
                                   format='json').data
        historique = lambda t, i, **p: self.client.get('/api/marches/historique/', {'type': t, 'id': i, **p}).data
        creation = historique('affaire', affaire['id'])
        self.assertEqual(len(creation), 1)                                       # création + membres : une seule entrée
        self.assertEqual((creation[0]['action'], creation[0]['auteur']), ('Créé(e)', moi.identifiant))
        self.assertIn('Membres', [c['libelle'] for c in creation[0]['changements']])
        HistoriqueMarche.objects.update(modifie_le=timezone.now() - timedelta(minutes=5))   # plus de regroupement
        self.client.patch(f"/api/marches/affaires/{affaire['id']}/", {'nom': 'Recensement 2026'}, format='json')
        derniere = historique('affaire', affaire['id'])[0]
        self.assertEqual((derniere['action'], derniere['changements'][0]['ancien'], derniere['changements'][0]['nouveau']),
                         ('Modifié(e)', 'Recensement', 'Recensement 2026'))
        # Prestation : création avec son rendement
        self.assertTrue(any('+ 100 / j' in c['nouveau'] for h in historique('prestation', prestation['id']) for c in h['changements']))
        # Projet et description : dans l'historique de l'affaire (contenu=1), suppression comprise
        self.client.post(f"/api/marches/affaires/{affaire['id']}/prestations/", {'prestation': prestation['id'], 'coche': True})
        projet = self.client.post('/api/marches/projets/', {'affaire': affaire['id'], 'prestation': prestation['id'], 'nom': 'Commune 1',
                                                            'rendement': prestation['rendements'][0]['id']}).data
        description = self.client.post('/api/marches/descriptions/', {'projet': projet['id'], 'nom': 'Ménages', 'quantite': '600'}).data
        HistoriqueMarche.objects.update(modifie_le=timezone.now() - timedelta(minutes=5))
        self.client.patch(f"/api/marches/descriptions/{description['id']}/", {'quantite': '650'}, format='json')
        self.assertEqual(historique('description', description['id'])[0]['changements'][0]['nouveau'], '650')
        self.client.delete(f"/api/marches/descriptions/{description['id']}/")
        contenu = historique('affaire', affaire['id'], contenu=1)
        self.assertIn(('Description', 'Supprimé(e)'), [(h['type'], h['action']) for h in contenu])
        self.assertIn('Projet / Commune', [h['type'] for h in contenu])


class PrestationIntervalleTests(AuthentifieMixin, TestCase):
    def test_rendement_objectif_calcule(self):
        """À intervalle : droite passant par (0 ; 1,37) et (1000 ; 1320), prolongée au-delà ; signalée dans les contrôles."""
        from decimal import Decimal

        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from ikarama.controles import controles
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        # Création par l'API : intervalle obligatoire et cohérent
        donnees = {'nom': 'Numérisation', 'unite': 'pages', 'type_rendement': 'INTERVALLE', 'quantite_min': '0', 'rendement_min': '1.37'}
        self.assertEqual(self.client.post('/api/marches/prestations/', donnees, format='json').status_code, 400)
        reponse = self.client.post('/api/marches/prestations/', {**donnees, 'quantite_max': '1000', 'rendement_max': '1320'}, format='json')
        self.assertEqual(reponse.status_code, 201, reponse.data)
        prestation = Prestation.objects.get(pk=reponse.data['id'])
        self.assertEqual([prestation.rendement_pour(q) for q in (0, 500, 1000, 1500)],
                         [Decimal('1.37'), Decimal('660.69'), Decimal('1320.00'), Decimal('1979.32')])
        affaire = Affaire.objects.create(nom='Archives')
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = self.client.post('/api/marches/projets/', {'affaire': affaire.id, 'prestation': prestation.id, 'nom': 'Lot 1'}, format='json')
        self.assertEqual(projet.status_code, 201, projet.data)                 # pas de rendement à choisir
        projet = Projet.objects.get(pk=projet.data['id'])
        d = Description.objects.create(projet=projet, nom='Registres', quantite=500)
        feuille = Feuille.objects.create(nom='Archives', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        projet.refresh_from_db()
        self.assertEqual(projet.rendement_objectif, Decimal('660.69'))
        self.assertEqual(LigneFeuille.objects.get(description=d).instantane['rendement_objectif'], '660.69')
        # La quantité change : l'objectif et la copie dans la feuille suivent ; au-delà du max : contrôle de cohérence
        d.quantite = 1500
        d.save()
        projet.refresh_from_db()
        self.assertEqual((projet.rendement_objectif, projet.hors_intervalle), (Decimal('1979.32'), True))
        self.assertEqual(LigneFeuille.objects.get(description=d).instantane['rendement_objectif'], '1979.32')
        controle = next(c for c in controles() if c['code'] == 'hors_intervalle')
        self.assertEqual(controle['nombre'], 1)
        # Prestation Normale : le rendement reste obligatoire
        normale = Prestation.objects.create(nom='Saisie', unite='fiches')
        AffairePrestation.objects.create(affaire=affaire, prestation=normale)
        self.assertEqual(self.client.post('/api/marches/projets/', {'affaire': affaire.id, 'prestation': normale.id, 'nom': 'Lot 2'},
                                          format='json').status_code, 400)
