# backend/gsheets/tests.py
"""Lancer : python manage.py test gsheets"""
from datetime import date, timedelta
from decimal import Decimal
from django.test import TestCase

from authentification.tests import AuthentifieMixin
from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif, Statut
from rest_framework.test import APIClient
from utilisateurs.models import Employe

from .models import Feuille, HistoriqueLigne, LigneFeuille


class DonneesFeuilleMixin:
    """Données communes : une affaire (moi responsable, Tiana membre), un projet, deux descriptions."""

    def setUp(self):
        super().setUp()
        self.client.get('/api/auth/moi/')
        self.moi = Employe.objects.get(code_barre='PR00001')
        self.membre = Employe.objects.create(code_barre='PR2', nom='Rabe', prenom='Tiana', prenom_usuel='Tiana')
        self.etranger = Employe.objects.create(code_barre='PR3', nom='Rakoto', prenom='Mamy')
        self.prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        rendement = RendementObjectif.objects.create(prestation=self.prestation, valeur=120)
        self.affaire = Affaire.objects.create(nom='Recensement', num_affaire='AF-01')
        self.affaire.responsables.set([self.moi])
        self.affaire.membres.set([self.membre])
        AffairePrestation.objects.create(affaire=self.affaire, prestation=self.prestation)
        self.projet = Projet.objects.create(affaire=self.affaire, prestation=self.prestation, nom='Commune A',
                                            rendement=rendement, date_livraison='2026-12-31')
        self.d1 = Description.objects.create(projet=self.projet, nom='Ménages', quantite=100)
        self.d2 = Description.objects.create(projet=self.projet, nom='Établissements', quantite=40)
        self.statut = Statut.objects.create(nom='En cours', couleur='#E8EEF6')
        # Paramètres > Autorisation : sans droit de base, la gestion des feuilles passe par un rôle
        from autorisations.models import AttributionRole, DroitRole, Role
        # Rôle de test « Chef de projet » : feuilles et Marché de ses affaires, catalogues (pas Suivi ni Vérification)
        from autorisations.droits import MODULES
        role = Role.objects.create(nom='Chef de projet (tests)')
        for code, module in MODULES.items():
            if module['cible'] == 'personnes' or code in ('parametres_controles', 'parametres_livrable') or module.get('strict'):
                continue
            perimetre = 'RESPONSABLE' if module['cible'] == 'affaires' else 'TOUS'
            for action in module['actions']:
                if not (code == 'gsheets_feuilles' and action == 'voir'):
                    DroitRole.objects.create(role=role, module=code, action=action, perimetre=perimetre)
        AttributionRole.objects.create(role=role, critere='MATRICULE', employe=self.moi)

    def creer(self, criteres=('Orthographe', 'Exhaustivité')):
        return self.client.post('/api/gsheets/feuilles/', {
            'nom': 'Suivi novembre',
            'perimetres_saisis': [{'affaire': self.affaire.id, 'prestation': self.prestation.id}],
            'criteres_saisis': list(criteres),
        })

    def lignes(self, feuille_id, client=None):
        return (client or self.client).get('/api/gsheets/lignes/', {'feuille': feuille_id}).data['results']

    def client_de(self, matricule):
        from authentification.tests import jeton_keycloak
        jeton = jeton_keycloak(matricule.lower())
        self.jetons_valides.add(jeton)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Bearer {jeton}')
        client.get('/api/auth/moi/')
        return client


class FeuillesTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):

    # --- Création ------------------------------------------------------
    def test_une_ligne_par_description(self):
        feuille = self.creer().data
        lignes = self.lignes(feuille['id'])
        self.assertEqual([l['marche']['description'] for l in lignes], ['Ménages', 'Établissements'])
        self.assertEqual(lignes[0]['marche']['quantite'], '100.00')
        self.assertEqual(lignes[0]['marche']['rendement_objectif'], '120.00')
        self.assertEqual(lignes[0]['avancement'], 0)
        self.assertEqual(len(feuille['criteres']), 2)

    def test_affaire_dont_je_ne_suis_pas_responsable_refusee(self):
        self.affaire.responsables.set([self.membre])
        self.assertEqual(self.creer().status_code, 400)                # affaire hors du périmètre du rôle (responsable)

    def test_commentaire_de_critere_obligatoire(self):
        self.assertEqual(self.creer(criteres=['Orthographe', ' ']).status_code, 400)

    def test_affaires_disponibles(self):
        donnees = self.client.get('/api/gsheets/feuilles/affaires-disponibles/').data
        self.assertEqual([(a['nom'], [p['nom'] for p in a['prestations']]) for a in donnees], [('Recensement', ['Saisie'])])

    # --- Suivi du Marché -----------------------------------------------
    def test_nouvelle_description_ajoutee_automatiquement(self):
        feuille = self.creer().data
        Description.objects.create(projet=self.projet, nom='Bâtiments', quantite=5)
        self.assertEqual([l['numero'] for l in self.lignes(feuille['id'])], [1, 2, 3])

    def test_description_sans_donnees_supprimee_avec_sa_ligne(self):
        feuille = self.creer().data
        reponse = self.client.delete(f'/api/marches/descriptions/{self.d1.id}/')
        self.assertEqual(reponse.status_code, 204)
        self.assertEqual([l['marche']['description'] for l in self.lignes(feuille['id'])], ['Établissements'])

    def test_description_avec_donnees_non_supprimable(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 10})
        reponse = self.client.delete(f'/api/marches/descriptions/{self.d1.id}/')
        self.assertEqual(reponse.status_code, 400)
        self.assertIn('Suivi novembre', reponse.data['detail'])
        self.assertIn('ligne 1', reponse.data['detail'])
        self.assertTrue(Description.objects.filter(pk=self.d1.pk).exists())
        self.assertEqual(len(self.lignes(feuille['id'])), 2)

    def test_statut_par_defaut_ne_compte_pas_comme_une_donnee(self):
        defaut = Statut.objects.create(nom='À faire', par_defaut=True)
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        self.assertEqual(ligne['statut'], defaut.id)
        self.assertEqual(self.client.delete(f'/api/marches/descriptions/{self.d1.id}/').status_code, 204)

    def test_statut_change_compte_comme_une_donnee(self):
        Statut.objects.create(nom='À faire', par_defaut=True)
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'statut': self.statut.id})
        self.assertEqual(self.client.delete(f'/api/marches/descriptions/{self.d1.id}/').status_code, 400)

    def test_projet_avec_donnees_non_supprimable(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[1]
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'commentaires': 'en cours'})
        self.assertEqual(self.client.delete(f'/api/marches/projets/{self.projet.id}/').status_code, 400)
        self.assertEqual(Description.objects.filter(projet=self.projet).count(), 2)   # rien n'a été supprimé

    def test_projet_sans_donnees_supprimable(self):
        feuille = self.creer().data
        self.assertEqual(self.client.delete(f'/api/marches/projets/{self.projet.id}/').status_code, 204)
        self.assertEqual(self.lignes(feuille['id']), [])

    # --- Saisie ----------------------------------------------------------
    def test_saisie_par_le_responsable(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        critere = feuille['criteres'][0]['id']
        reponse = self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {
            'employe': self.membre.id, 'statut': self.statut.id, 'avancement': 40, 'nb_reprises': 1,
            'notes_saisies': {str(critere): '4,5'}})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(reponse.data['employe_details']['identifiant'], 'PR2_Tiana')
        self.assertEqual(reponse.data['statut_details']['couleur'], '#E8EEF6')
        self.assertEqual(reponse.data['notes'][str(critere)], '4.50')

    def test_employe_hors_affaire_refuse(self):
        ligne = self.lignes(self.creer().data['id'])[0]
        self.assertEqual(self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'employe': self.etranger.id}).status_code, 400)

    def test_avancement_entre_0_et_100(self):
        ligne = self.lignes(self.creer().data['id'])[0]
        self.assertEqual(self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 120}).status_code, 400)

    def test_droits_d_un_membre(self):
        feuille = self.creer().data
        l1, l2 = self.lignes(feuille['id'])
        critere = str(feuille['criteres'][0]['id'])
        client = self.client_de('PR2')
        self.assertEqual(len(self.lignes(feuille['id'], client)), 2)   # il voit la feuille
        # Sur toutes les lignes : employé, statut, avancement, commentaires, contrôleur, reprise
        for ligne in (l1, l2):
            reponse = client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {
                'employe': self.membre.id, 'controleur': self.moi.id, 'employe_reprise': None,
                'statut': self.statut.id, 'avancement': 50, 'commentaires': 'ok'})
            self.assertEqual(reponse.status_code, 200, reponse.data)
        # Réservé aux responsables : reprises et critères
        self.assertEqual(client.patch(f"/api/gsheets/lignes/{l1['id']}/", {'nb_reprises': 1}).status_code, 400)
        self.assertEqual(client.patch(f"/api/gsheets/lignes/{l1['id']}/", {'notes_saisies': {critere: '3'}}).status_code, 400)
        self.assertEqual(self.client.patch(f"/api/gsheets/lignes/{l1['id']}/", {'nb_reprises': 1}).status_code, 200)

    def test_notes_de_critere_entre_1_et_5(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        critere = str(feuille['criteres'][0]['id'])
        url = f"/api/gsheets/lignes/{ligne['id']}/"
        self.assertEqual(self.client.patch(url, {'notes_saisies': {critere: '3,5'}}).status_code, 200)
        self.assertEqual(self.client.patch(url, {'notes_saisies': {critere: '6'}}).status_code, 400)
        self.assertEqual(self.client.patch(url, {'notes_saisies': {critere: '0,5'}}).status_code, 400)

    def test_statut_par_defaut_des_nouvelles_lignes(self):
        Statut.objects.create(nom='À faire', couleur='#FBF2E1', par_defaut=True)
        feuille = self.creer().data
        self.assertEqual({l['statut_details']['nom'] for l in self.lignes(feuille['id'])}, {'À faire'})

    def test_avancement_100_change_le_statut(self):
        termine = Statut.objects.create(nom='Terminé', avancement_complet=True)
        ligne = self.lignes(self.creer().data['id'])[0]
        reponse = self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 100})
        self.assertEqual(reponse.data['statut'], termine.id)
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 50})
        reponse = self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 100, 'statut': self.statut.id})
        self.assertEqual(reponse.data['statut'], self.statut.id)   # un statut choisi en même temps l'emporte

    def test_note_de_rendement_quand_tout_le_projet_a_le_statut(self):
        valide = Statut.objects.create(nom='Validé', active_note_rendement=True)
        feuille = self.creer().data
        l1, l2 = LigneFeuille.objects.filter(feuille_id=feuille['id']).order_by('numero')
        LigneFeuille.objects.filter(pk__in=[l1.pk, l2.pk]).update(temps_prod=4, temps_controle=1, temps_reprise=0)
        Feuille.objects.filter(pk=feuille['id']).update(utiliser_criteres=False)   # note de qualité d'après les reprises
        self.assertIsNone(self.lignes(feuille['id'])[0]['note_rendement'])
        self.client.patch(f'/api/gsheets/lignes/{l1.id}/', {'statut': valide.id})
        self.assertIsNone(self.lignes(feuille['id'])[0]['note_rendement'])          # l2 pas encore validée
        self.client.patch(f'/api/gsheets/lignes/{l2.id}/', {'statut': valide.id})
        self.assertIsNotNone(self.lignes(feuille['id'])[0]['note_rendement'])

    def test_note_de_rendement_sans_statut_configure(self):
        feuille = self.creer().data
        LigneFeuille.objects.filter(feuille_id=feuille['id']).update(temps_prod=4)
        self.assertIsNotNone(self.lignes(feuille['id'])[0]['note_rendement'])

    def test_un_seul_statut_par_defaut(self):
        a = Statut.objects.create(nom='A', par_defaut=True)
        Statut.objects.create(nom='B', par_defaut=True)
        a.refresh_from_db()
        self.assertFalse(a.par_defaut)

    # --- Calculs ----------------------------------------------------------
    def avec_temps(self, feuille_id, prod, controle=None, reprise=None):
        ligne = LigneFeuille.objects.filter(feuille_id=feuille_id).order_by('numero').first()   # Ménages : 100 fiches, objectif 120
        LigneFeuille.objects.filter(pk=ligne.pk).update(temps_prod=prod, temps_controle=controle, temps_reprise=reprise)
        return self.lignes(feuille_id)[0]

    def test_rendements_et_note_de_rendement(self):
        feuille = self.creer().data
        ligne = self.avec_temps(feuille['id'], prod=4, controle=1, reprise=1)
        self.assertEqual(ligne['rendement_prod'], '200.00')       # 100 / 4 × 8
        self.assertEqual(ligne['rendement_total'], '160.00')      # 100 / (4 + 1 de reprise) × 8 : contrôle non compté
        self.assertEqual(ligne['note_rendement'], '3.33')         # 2,5 × 160 / 120
        from rendements.models import ParametresRendement
        ParametresRendement.objects.update(total_avec_controle=True)   # contrôle coché : 100 / 6 × 8
        ligne = self.avec_temps(feuille['id'], prod=4, controle=1, reprise=1)
        self.assertEqual((ligne['rendement_total'], ligne['note_rendement']), ('133.33', '2.78'))
        ligne = self.avec_temps(feuille['id'], prod=1)
        self.assertEqual(ligne['note_rendement'], '5.00')         # plafonnée à 5

    def test_colonnes_calculees_vides_sans_temps(self):
        ligne = self.lignes(self.creer().data['id'])[0]
        self.assertEqual((ligne['rendement_prod'], ligne['rendement_total'], ligne['note_rendement']), (None, None, None))

    def test_note_de_qualite_avec_criteres(self):
        feuille = self.creer(criteres=['A', 'B', 'C']).data
        ligne = self.lignes(feuille['id'])[0]
        ids = [str(c['id']) for c in feuille['criteres']]
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'notes_saisies': {ids[0]: '4', ids[1]: '3'}})
        self.assertEqual(self.lignes(feuille['id'])[0]['note_qualite'], '3.50')   # moyenne des critères remplis
        self.client.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'notes_saisies': {ids[2]: '5'}})
        self.assertEqual(self.lignes(feuille['id'])[0]['note_qualite'], '4.00')

    def test_note_de_qualite_sans_critere(self):
        feuille = self.client.post('/api/gsheets/feuilles/', {
            'nom': 'Sans critère', 'utiliser_criteres': False,
            'perimetres_saisis': [{'affaire': self.affaire.id, 'prestation': self.prestation.id}]}).data
        self.assertFalse(feuille['utiliser_criteres'])
        # reprise sur 10 h de prod : 10 % -> 5 ; 15 % (limite) -> 4 ; 40 % -> 3 ; 60 % -> 2 ; 90 % -> 1
        attendus = [(1, '5.00'), (1.5, '4.00'), (4, '3.00'), (6, '2.00'), (9, '1.00')]
        for reprise, note in attendus:
            self.assertEqual(self.avec_temps(feuille['id'], prod=10, reprise=reprise)['note_qualite'], note, reprise)

    def test_parametres_modifiables(self):
        from django.contrib.auth.models import User
        User.objects.filter(username='PR00001').update(is_staff=True)
        reponse = self.client.put('/api/rendements/parametres/', {'heures_par_jour': '7'})
        self.assertEqual(reponse.status_code, 200, reponse.data)
        feuille = self.creer().data
        self.assertEqual(self.avec_temps(feuille['id'], prod=4)['rendement_prod'], '175.00')   # 100 / 4 × 7
        mauvais = self.client.put('/api/rendements/parametres/', {'tranches_reprise': [{'jusqua': 50, 'note': 5}, {'jusqua': 20, 'note': 3}, {'jusqua': None, 'note': 1}]})
        self.assertEqual(mauvais.status_code, 400)

    def test_parametres_reserves_aux_administrateurs(self):
        self.assertEqual(self.client.get('/api/rendements/parametres/').status_code, 200)
        self.assertEqual(self.client.put('/api/rendements/parametres/', {'heures_par_jour': '7'}).status_code, 403)

    def test_mes_feuilles(self):
        self.creer()
        self.assertEqual(self.client_de('PR2').get('/api/gsheets/feuilles/').data['count'], 1)
        self.assertEqual(self.client_de('PR3').get('/api/gsheets/feuilles/').data['count'], 0)

    def test_modifier_les_criteres(self):
        feuille = self.creer().data
        reponse = self.client.patch(f"/api/gsheets/feuilles/{feuille['id']}/", {'criteres_saisis': ['Orthographe']})
        self.assertEqual([c['commentaire'] for c in reponse.data['criteres']], ['Orthographe'])

    def test_export_avec_notes(self):
        import json
        feuille = self.creer().data
        colonnes = json.dumps([{'cle': 'marche.description', 'libelle': 'Description'},
                               {'cle': f"notes.{feuille['criteres'][0]['id']}", 'libelle': 'Critère 1'}])
        reponse = self.client.get('/api/gsheets/lignes/exporter/', {'feuille': feuille['id'], 'colonnes': colonnes})
        self.assertEqual(reponse.status_code, 200)


class PlusieursFeuillesTests(AuthentifieMixin, TestCase):
    """Régression : chaque feuille n'affiche que ses propres lignes."""

    def test_une_feuille_n_affiche_que_ses_lignes(self):
        from django.contrib.auth.models import User
        self.client.get('/api/auth/moi/')
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)   # crée les feuilles
        moi = Employe.objects.get(code_barre='PR00001')
        prestation = Prestation.objects.create(nom='P', unite='u')
        rendement = RendementObjectif.objects.create(prestation=prestation, valeur=1)
        feuilles = {}
        for nom in ('A', 'B'):
            affaire = Affaire.objects.create(nom=nom)
            affaire.responsables.set([moi])
            AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
            projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom=f'Projet {nom}',
                                           rendement=rendement, date_livraison='2026-12-31')
            Description.objects.create(projet=projet, nom=f'Description {nom}')
            feuilles[nom] = self.client.post('/api/gsheets/feuilles/', {
                'nom': nom, 'perimetres_saisis': [{'affaire': affaire.id, 'prestation': prestation.id}]}).data['id']
        for nom, identifiant in feuilles.items():
            lignes = self.client.get('/api/gsheets/lignes/', {'feuille': identifiant}).data['results']
            self.assertEqual([l['marche']['description'] for l in lignes], [f'Description {nom}'])


class SuiviEnDirectTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Suivi en direct, présence, conflits et historique."""

    def test_conflit_quand_quelqu_un_a_modifie_entre_temps(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        url = f"/api/gsheets/lignes/{ligne['id']}/"
        # Tiana (membre) passe l'avancement à 30 ; je voyais encore 0
        self.client_de('PR2').patch(url, {'avancement': 30, 'attendu': {'avancement': 0}})
        reponse = self.client.patch(url, {'avancement': 50, 'attendu': {'avancement': 0}}, format='json')
        self.assertEqual(reponse.status_code, 409)
        self.assertEqual(reponse.data['code'], 'conflit')
        self.assertIn('PR2', reponse.data['detail'])
        # Une autre case de la même ligne reste modifiable
        self.assertEqual(self.client.patch(url, {'commentaires': 'ok', 'attendu': {'commentaires': ''}}, format='json').status_code, 200)

    def test_remplacer_et_vider_une_liste_deroulante(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        url = f"/api/gsheets/lignes/{ligne['id']}/"
        envoyer = lambda donnees: self.client.patch(url, donnees, format='json')
        self.assertEqual(envoyer({'employe': self.membre.id, 'attendu': {'employe': None}}).status_code, 200)
        self.assertEqual(envoyer({'employe': self.moi.id, 'attendu': {'employe': self.membre.id}}).status_code, 200)   # remplacer
        self.assertEqual(envoyer({'employe': None, 'attendu': {'employe': self.moi.id}}).status_code, 200)            # vider
        self.assertEqual(envoyer({'statut': self.statut.id, 'attendu': {'statut': None}}).status_code, 200)
        self.assertEqual(envoyer({'statut': None, 'attendu': {'statut': self.statut.id}}).status_code, 200)
        ligne = self.lignes(feuille['id'])[0]
        self.assertEqual((ligne['employe'], ligne['statut']), (None, None))

    def test_conflit_dans_une_liste_deroulante(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        url = f"/api/gsheets/lignes/{ligne['id']}/"
        self.client_de('PR2').patch(url, {'controleur': self.membre.id})   # Tiana choisit le contrôleur
        reponse = self.client.patch(url, {'controleur': self.moi.id, 'attendu': {'controleur': None}}, format='json')
        self.assertEqual(reponse.status_code, 409)   # je voyais encore la case vide

    def test_historique_des_modifications(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        critere = feuille['criteres'][0]['id']
        url = f"/api/gsheets/lignes/{ligne['id']}/"
        self.client.patch(url, {'avancement': 40, 'employe': self.membre.id}, format='json')
        self.client.patch(url, {'avancement': 40, 'notes_saisies': {str(critere): '4'}}, format='json')   # avancement inchangé
        entrees = self.client.get('/api/gsheets/historique/', {'feuille': feuille['id'], 'ligne': ligne['id']}).data['results']
        resume = sorted((e['libelle'], e['ancienne_valeur'], e['nouvelle_valeur']) for e in entrees)
        self.assertEqual(resume, [('Avancement', '0', '40'), ('Critère 1', '', '4'), ('Employé', '', 'PR2_Tiana')])
        self.assertEqual(entrees[0]['auteur_details']['code_barre'], 'PR00001')

    def test_derniere_modification(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        self.client_de('PR2').patch(f"/api/gsheets/lignes/{ligne['id']}/", {'commentaires': 'vu'})
        self.assertEqual(self.lignes(feuille['id'])[0]['modifie_par_details']['code_barre'], 'PR2')

    def test_suivi_renvoie_les_changements_et_les_presences(self):
        feuille = self.creer().data
        ligne = self.lignes(feuille['id'])[0]
        premier = self.client.post('/api/gsheets/lignes/suivi/', {'feuille': feuille['id']}, format='json').data
        # Tiana commence à modifier l'avancement, puis enregistre
        tiana = self.client_de('PR2')
        tiana.post('/api/gsheets/lignes/suivi/', {'feuille': feuille['id'], 'edition': {'ligne': ligne['id'], 'champ': 'avancement'}}, format='json')
        tiana.patch(f"/api/gsheets/lignes/{ligne['id']}/", {'avancement': 70})
        suivi = self.client.post('/api/gsheets/lignes/suivi/', {'feuille': feuille['id'], 'depuis': premier['maintenant']}, format='json').data
        self.assertEqual([(l['id'], l['avancement']) for l in suivi['lignes']], [(ligne['id'], 70)])
        self.assertEqual([(p['ligne'], p['champ'], p['employe']['code_barre']) for p in suivi['presences']],
                         [(ligne['id'], 'avancement', 'PR2')])

    def test_suivi_refuse_hors_de_mes_feuilles(self):
        feuille = self.creer().data
        etranger = self.client_de('PR3')
        self.assertEqual(etranger.post('/api/gsheets/lignes/suivi/', {'feuille': feuille['id']}, format='json').status_code, 404)


class ImportFeuillesTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Import des feuilles et des données d'une feuille."""

    def fichier(self, lignes):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook
        classeur = Workbook()
        for ligne in lignes:
            classeur.active.append(ligne)
        flux = BytesIO()
        classeur.save(flux)
        return SimpleUploadedFile('import.xlsx', flux.getvalue())

    def importer(self, url, lignes, client=None):
        return (client or self.client).post(url, {'fichier': self.fichier(lignes)}, format='multipart').data

    def test_import_d_une_feuille_puis_mise_a_jour(self):
        entetes = ['Nom feuille', 'ID affaire', 'Prestation', 'Utiliser critères', 'Critères de CTRL']
        rapport = self.importer('/api/gsheets/feuilles/importer/', [entetes, ['Suivi importé', self.affaire.id, 'saisie', 'Oui', 'Orthographe; Délais']])
        self.assertEqual(rapport['crees'], 1, rapport)
        feuille = Feuille.objects.get(nom='Suivi importé')
        self.assertEqual([c.commentaire for c in feuille.criteres.all()], ['Orthographe', 'Délais'])
        self.assertEqual(feuille.lignes.count(), 2)
        rapport = self.importer('/api/gsheets/feuilles/importer/', [entetes, ['Suivi importé', self.affaire.id, 'Saisie', 'Non', None]])
        self.assertEqual(rapport['modifies'], 1)
        feuille.refresh_from_db()
        self.assertFalse(feuille.utiliser_criteres)
        self.assertEqual(feuille.criteres.count(), 2)          # critères vides : inchangés

    def test_import_feuille_prestation_non_cochee(self):
        rapport = self.importer('/api/gsheets/feuilles/importer/', [['Nom feuille', 'ID affaire', 'Prestation'], ['X', self.affaire.id, 'Inconnue']])
        self.assertEqual(rapport['erreurs'], 1)
        self.assertIn("n'est pas cochée", ' '.join(rapport['lignes'][0]['messages']))

    def test_modele_des_donnees_prerempli(self):
        from io import BytesIO

        from openpyxl import load_workbook
        feuille = self.creer().data
        reponse = self.client.get('/api/gsheets/lignes/modele/', {'feuille': feuille['id']})
        lignes = list(load_workbook(BytesIO(reponse.content)).active.values)
        self.assertEqual(lignes[0][:2], ('ID ligne *', 'Num affaire (info)'))
        self.assertEqual([l[0] for l in lignes[1:]], [1, 2])
        self.assertIn('Critère 1', lignes[0])

    def test_import_des_donnees_d_une_feuille(self):
        feuille = self.creer().data
        url = f"/api/gsheets/lignes/importer/?feuille={feuille['id']}"
        entetes = ['ID ligne', 'Description (info)', 'Employé', 'Statut', 'Avancement', 'Commentaires', 'Critère 1']
        rapport = self.importer(url, [entetes, [1, 'Ménages', 'PR2_Tiana', 'En cours', 0.4, 'Importé', 4.5],
                                      [2, 'Établissements', None, None, 0, '', None]])
        self.assertEqual((rapport['modifies'], rapport['inchanges'], rapport['erreurs']), (1, 1, 0), rapport)
        ligne = LigneFeuille.objects.get(feuille_id=feuille['id'], numero=1)
        self.assertEqual((ligne.employe_id, ligne.statut_id, ligne.avancement, ligne.commentaires),
                         (self.membre.id, self.statut.id, 40, 'Importé'))
        self.assertEqual(float(ligne.notes.get().note), 4.5)

    def test_import_des_donnees_par_un_membre(self):
        feuille = self.creer().data
        url = f"/api/gsheets/lignes/importer/?feuille={feuille['id']}"
        rapport = self.importer(url, [['ID ligne', 'Avancement', 'Nombre de reprises'], [1, 30, 2]], client=self.client_de('PR2'))
        # Données d'une feuille : règle métier, seuls le créateur et les responsables importent
        self.assertIn('responsables', rapport['detail'])


class SuiviMarcheTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Colonnes Temps et Statut du Marché, calculées depuis la feuille."""

    def setUp(self):
        super().setUp()
        self.termine = Statut.objects.create(nom='Terminé', couleur='#1E8A5A', active_note_rendement=True)
        feuille = self.creer().data
        self.l1, self.l2 = LigneFeuille.objects.filter(feuille_id=feuille['id']).order_by('numero')
        LigneFeuille.objects.filter(pk=self.l1.pk).update(temps_prod=4, temps_controle=1, temps_reprise=0)
        LigneFeuille.objects.filter(pk=self.l2.pk).update(temps_prod=2, temps_controle=0, temps_reprise=Decimal('0.5'))
        Feuille.objects.filter(pk=feuille['id']).update(utiliser_criteres=False)   # note de qualité d'après les reprises

    def niveaux(self):
        a = self.affaire.id
        return {
            'descriptions': {d['nom']: (d['temps'], d['statut']) for d in self.client.get('/api/marches/descriptions/', {'projet': self.projet.id}).data['results']},
            'projet': next((p['temps'], p['statut']) for p in self.client.get('/api/marches/projets/', {'affaire': a, 'prestation': self.prestation.id}).data['results']),
            'prestation': next((p['temps'], p['statut']) for p in self.client.get('/api/marches/prestations/', {'affaire': a}).data['results'] if p['id'] == self.prestation.id),
            'affaire': next((x['temps'], x['statut']) for x in self.client.get('/api/marches/affaires/').data['results'] if x['id'] == a),
        }

    def test_temps_cumule_a_chaque_niveau(self):
        n = self.niveaux()
        self.assertEqual(n['descriptions']['Ménages'][0], '5.00')
        self.assertEqual(n['descriptions']['Établissements'][0], '2.50')
        self.assertEqual((n['projet'][0], n['prestation'][0], n['affaire'][0]), ('7.50', '7.50', '7.50'))

    def test_statut_en_cours_puis_final(self):
        self.client.patch(f'/api/gsheets/lignes/{self.l1.id}/', {'statut': self.termine.id})
        n = self.niveaux()
        self.assertEqual(n['descriptions']['Ménages'][1]['nom'], 'Terminé')
        self.assertEqual(n['projet'][1]['progression'], {'au_statut': 1, 'total': 2})
        self.client.patch(f'/api/gsheets/lignes/{self.l2.id}/', {'statut': self.termine.id})
        n = self.niveaux()
        for niveau in ('projet', 'prestation', 'affaire'):
            self.assertEqual((n[niveau][1]['nom'], n[niveau][1]['final']), ('Terminé', True), niveau)
        # Projet entièrement livré : verrouillé (Paramètres > Livrable), la ligne ne peut plus être rouverte…
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{self.l2.id}/', {'statut': self.statut.id}).status_code, 400)
        # … sauf après un déblocage ; la ligne rouverte, tout redescend
        projet = self.l2.description.projet
        projet.livrable_debloque = True
        projet.save()
        self.client.patch(f'/api/gsheets/lignes/{self.l2.id}/', {'statut': self.statut.id})
        self.assertFalse(self.niveaux()['affaire'][1]['final'])

    def test_statut_commun(self):
        for ligne in (self.l1, self.l2):
            self.client.patch(f'/api/gsheets/lignes/{ligne.id}/', {'statut': self.statut.id})
        self.assertEqual(self.niveaux()['projet'][1]['nom'], 'En cours')


class TempsEstimatifTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Temps Estimatif = Quantité ÷ Rendement objectif × heures par jour ; couleur selon le Temps de prod."""

    def test_temps_estimatif_et_alertes(self):
        feuille = self.creer().data
        ligne = LigneFeuille.objects.get(feuille_id=feuille['id'], numero=1)        # Ménages : 100, objectif 120 / j
        lire = lambda: next(l for l in self.lignes(feuille['id']) if l['id'] == ligne.id)
        self.assertEqual((lire()['temps_estimatif'], lire()['alerte_temps']), ('6.67', None))   # 100 / 120 × 8
        LigneFeuille.objects.filter(pk=ligne.pk).update(temps_prod=Decimal('5.5'))   # ≥ 80 % (marge 20 %)
        self.assertEqual(lire()['alerte_temps'], 'orange')
        LigneFeuille.objects.filter(pk=ligne.pk).update(temps_prod=Decimal('7'))
        self.assertEqual(lire()['alerte_temps'], 'rouge')
        # Plus de couleur au statut qui active la note de rendement
        valide = Statut.objects.create(nom='Validé', active_note_rendement=True)
        LigneFeuille.objects.filter(pk=ligne.pk).update(statut=valide)
        self.assertIsNone(lire()['alerte_temps'])

    def test_parametres_temps_estimatif(self):
        self.assertEqual(self.client.get('/api/gsheets/temps-estimatif/').data['marge'], 20)
        self.assertEqual(self.client.put('/api/gsheets/temps-estimatif/', {'marge': 10}, format='json').status_code, 403)
        from django.contrib.auth.models import User
        User.objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        reponse = self.client.put('/api/gsheets/temps-estimatif/', {'marge': 10, 'unite': 'jours', 'couleur_orange': '#ffaa00'}, format='json')
        self.assertEqual((reponse.status_code, reponse.data['couleur_orange'], reponse.data['unite']), (200, '#FFAA00', 'jours'))
        self.assertEqual(self.client.put('/api/gsheets/temps-estimatif/', {'marge': 150}, format='json').status_code, 400)


class ImportAncienTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Import des anciennes données : projets et descriptions créés, ligne remplie."""

    ENTETES = ['ID', 'Employé', 'Num affaire', 'Nom affaire', 'Prestation', 'Projet/Commune', 'Description', 'Unité',
               'Quantité', 'Temps de prod', 'Date de début', 'Statut', 'Commentaires', 'Contrôleur', 'Temps de contrôle',
               'Nombre de reprises', 'Date de livraison', 'Note de qualité', 'Critère 1', 'Critère 2']

    def importer(self, feuille_id, lignes, simulation=False):
        from io import BytesIO

        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook
        classeur = Workbook()
        classeur.active.append(self.ENTETES)
        for ligne in lignes:
            classeur.active.append(ligne)
        flux = BytesIO()
        classeur.save(flux)
        donnees = {'fichier': SimpleUploadedFile('ancien.xlsx', flux.getvalue())}
        if simulation:
            donnees['simulation'] = '1'
        return self.client.post(f'/api/gsheets/import-ancien/importer/?feuille={feuille_id}', donnees, format='multipart').data

    def test_import_ancien(self):
        from marches.models import Description, Projet
        feuille = self.creer().data
        lignes = [
            # projet existant, nouvelle description
            [12, 'PR2_Tiana', None, 'Recensement', 'Saisie', self.projet.nom, 'Écoles', 'fiches', 50, 7.5, '02/11/2026',
             'En cours', 'Ancien commentaire', 'PR00001', 1, 2, None, 3.5, 4, 5],
            # nouveau projet / commune
            [13, 'PR404', None, 'Recensement', 'saisie', 'Commune Nouvelle', 'Marchés', 'fiches', 30, 4, None,
             'Inconnu', '', None, None, 0, '31/12/2026', None, None, None],
            # affaire introuvable
            [14, None, 'X', 'Affaire absente', 'Saisie', 'P', 'D', '', 1, None, None, None, None, None, None, None, '01/01/2027', None, None, None],
        ]
        apercu = self.importer(feuille['id'], lignes, simulation=True)
        self.assertEqual((apercu['crees'], apercu['erreurs']), (2, 1), apercu)
        self.assertFalse(Projet.objects.filter(nom='Commune Nouvelle').exists())          # simulation : rien d'enregistré
        rapport = self.importer(feuille['id'], lignes)
        self.assertEqual((rapport['crees'], rapport['erreurs']), (2, 1), rapport)
        self.assertIn('introuvable', ' '.join(rapport['lignes'][1]['messages']))           # PR404 et statut inconnus
        ecoles = LigneFeuille.objects.get(feuille_id=feuille['id'], description__nom='Écoles')
        self.assertEqual((ecoles.employe_id, ecoles.controleur_id, str(ecoles.temps_prod), ecoles.nb_reprises, ecoles.commentaires),
                         (self.membre.id, self.moi.id, '7.50', 2, 'Ancien commentaire'))
        self.assertEqual(sorted(float(n.note) for n in ecoles.notes.all()), [4.0, 5.0])
        nouvelle = Description.objects.get(nom='Marchés')
        self.assertEqual((nouvelle.projet.nom, str(nouvelle.projet.date_livraison_initiale), float(nouvelle.quantite)), ('Commune Nouvelle', '2026-12-31', 30.0))
        self.assertTrue(LigneFeuille.objects.filter(feuille_id=feuille['id'], description=nouvelle).exists())

    def test_reimport_met_a_jour(self):
        feuille = self.creer().data
        ligne = [1, None, None, 'Recensement', 'Saisie', self.projet.nom, 'Ménages', '', 250, 3, None, None, 'Mis à jour', None, None, None, None, None, None, None]
        rapport = self.importer(feuille['id'], [ligne])
        self.assertEqual(rapport['modifies'], 1, rapport)                                  # description existante
        menages = LigneFeuille.objects.get(feuille_id=feuille['id'], description__nom='Ménages')
        self.assertEqual((float(menages.description.quantite), menages.commentaires), (250.0, 'Mis à jour'))

    def test_import_ancien_respecte_les_verrous(self):
        from marches.models import Tache
        from pointages.models import PartPointage, Pointage
        feuille = self.creer().data
        menages = LigneFeuille.objects.get(feuille_id=feuille['id'], description__nom='Ménages')
        LigneFeuille.objects.filter(pk=menages.pk).update(employe=self.moi)
        pointage = Pointage.objects.create(employe=self.moi, date='2026-11-02', heure_debut='08:00', heure_fin='09:00',
                                           tache=Tache.objects.create(nom='Saisie', type='PRODUCTION'))
        PartPointage.objects.create(pointage=pointage, description=menages.description, ligne=menages)
        rapport = self.importer(feuille['id'], [[1, 'PR2', None, 'Recensement', 'Saisie', self.projet.nom, 'Ménages', '', None,
                                                  9, None, None, None, None, None, None, None, None, None, None]])
        menages.refresh_from_db()
        self.assertEqual(menages.employe_id, self.moi.id)                                 # verrou respecté
        self.assertIn('verrouillé', ' '.join(rapport['lignes'][0]['messages']))
        self.assertIn('pointages', ' '.join(rapport['lignes'][0]['messages']))           # temps du fichier ignorés

    def test_import_ancien_reserve_aux_gestionnaires(self):
        feuille = self.creer().data
        from io import BytesIO
        reponse = self.client_de('PR2').get(f"/api/gsheets/import-ancien/modele/?feuille={feuille['id']}")
        self.assertEqual(reponse.status_code, 400)
        self.assertEqual(self.client.get(f"/api/gsheets/import-ancien/modele/?feuille={feuille['id']}").status_code, 200)
        self.assertIsNotNone(BytesIO)


class MesFeuillesEtProfilTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Statuts par feuille, équipe des affaires (bouton œil), résumé du profil."""

    def test_statuts_et_equipe(self):
        feuille = self.creer().data
        termine = Statut.objects.create(nom='Terminé', couleur='#1E8A5A')
        LigneFeuille.objects.filter(feuille_id=feuille['id'], numero=1).update(statut=termine)
        f = next(x for x in self.client.get('/api/gsheets/feuilles/').data['results'] if x['id'] == feuille['id'])
        self.assertEqual(sorted((s['nom'], s['nombre']) for s in f['statuts']), [('Sans statut', 1), ('Terminé', 1)])
        equipe = self.client.get(f"/api/gsheets/feuilles/{feuille['id']}/equipe/").data
        self.assertEqual([r['code_barre'] for r in equipe[0]['responsables']], ['PR00001'])
        self.assertIn('PR2', [m['code_barre'] for m in equipe[0]['membres']])

    def test_notes_moyennes(self):
        """Rendement > Notes : une ligne par employé, notes pondérées par le temps passé par affaire."""
        from autorisations.models import AttributionRole, DroitRole, Role
        from marches.models import Description, Projet, Tache
        feuille = self.creer().data
        Feuille.objects.filter(pk=feuille['id']).update(utiliser_criteres=False)          # note de qualité d'après les reprises
        LigneFeuille.objects.filter(feuille_id=feuille['id']).update(employe=self.moi, temps_prod=Decimal('4'),
                                                                    temps_reprise=Decimal('0.4'))
        notes = self.client.get('/api/rendements/notes/').data
        self.assertEqual(notes['count'], 1)
        ligne = notes['results'][0]
        self.assertEqual((ligne['employe']['code_barre'], ligne['nb_affaires'], ligne['nb_prestations']), ('PR00001', 1, 1))
        self.assertTrue(ligne['sans_temps'])                                            # aucun pointage : moyenne simple
        self.assertEqual(ligne['note_qualite'], 5.0)
        # Une 2e affaire, pointée 3 h sans note, et 1 h pointée sur la 1re : qualité = 5 × 25 % + 0 × 75 % = 1,25
        production = Tache.objects.create(nom='Saisie', type='PRODUCTION')
        autre = Affaire.objects.create(nom='Autre', num_affaire='AF-02')
        autre.membres.add(self.moi)
        AffairePrestation.objects.create(affaire=autre, prestation=self.prestation)
        projet = Projet.objects.create(affaire=autre, prestation=self.prestation, nom='P', rendement=self.projet.rendement,
                                       date_livraison=self.projet.date_livraison)
        sans_note = Description.objects.create(projet=projet, nom='Sans note', quantite=10)
        lundi = date.today() - timedelta(days=date.today().weekday() + 7)
        for heure_fin, description in (('09:00', self.d1), ('12:00', sans_note)):
            debut = '08:00' if description == self.d1 else '09:00'
            reponse = self.client.post('/api/pointages/', {'date': lundi.isoformat(), 'heure_debut': debut, 'heure_fin': heure_fin,
                                                           'descriptions': [description.id], 'tache': production.id}, format='json')
            self.assertEqual(reponse.status_code, 201, reponse.data)
        ligne = self.client.get('/api/rendements/notes/').data['results'][0]
        self.assertEqual((ligne['nb_affaires'], ligne['heures'], ligne['sans_temps']), (2, 4.0, False))
        self.assertEqual(ligne['note_qualite'], 1.25)
        detail = self.client.get('/api/rendements/notes/detail/', {'employe': self.moi.id}).data
        parts = {a['affaire']['nom']: (a['part'], a['contribution_qualite']) for a in detail['affaires']}
        self.assertEqual(parts, {'AF-01 - Recensement': (25.0, 1.25), 'AF-02 - Autre': (75.0, 0.0)})
        resume = self.client.get('/api/rendements/notes/resume/').data
        self.assertEqual(resume['moyennes']['nb_employes'], 1)
        # Filtre par mois : un mois sans ligne ni pointage -> personne
        self.assertEqual(self.client.get('/api/rendements/notes/', {'mois': '2001-01'}).data['count'], 0)
        self.assertEqual(self.client.get('/api/rendements/notes/', {'debut': '2001-01-01', 'fin': '2001-01-31'}).data['count'], 0)
        # Tiana (sans rôle) ne voit que ses propres notes : aucune ; ni le détail de PR00001
        tiana = self.client_de('PR2')
        self.assertEqual(tiana.get('/api/rendements/notes/').data['count'], 0)
        self.assertEqual(tiana.get('/api/rendements/notes/detail/', {'employe': self.moi.id}).status_code, 403)
        role = Role.objects.create(nom='Notes équipe')
        DroitRole.objects.create(role=role, module='rendement_notes', action='voir', perimetre='TOUS')
        AttributionRole.objects.create(role=role, critere='MATRICULE', employe=self.membre)
        self.assertEqual(tiana.get('/api/rendements/notes/').data['count'], 1)           # par un rôle
        self.assertEqual(self.client.get('/api/rendements/notes/exporter/').status_code, 200)


class StatutControleTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    """Statut de contrôle : même liste de statuts, valeur à part, historisée et importable."""

    def test_statut_de_controle(self):
        feuille = self.creer().data
        ligne = LigneFeuille.objects.get(feuille_id=feuille['id'], numero=1)
        valide = Statut.objects.create(nom='Contrôlé', couleur='#1E8A5A')
        reponse = self.client.patch(f'/api/gsheets/lignes/{ligne.id}/', {'statut_controle': valide.id}, format='json')
        self.assertEqual((reponse.status_code, reponse.data['statut_controle_details']['nom']), (200, 'Contrôlé'))
        ligne.refresh_from_db()
        self.assertIsNone(ligne.statut_id)                                  # le Statut de la ligne ne change pas
        self.assertTrue(HistoriqueLigne.objects.filter(ligne=ligne, libelle='Statut de contrôle', nouvelle_valeur='Contrôlé').exists())



class ExportNombresTests(TestCase):
    def test_colonnes_nombre(self):
        """Une colonne marquée « nombre » est écrite en nombres Excel ; les autres restent du texte."""
        import io

        from openpyxl import load_workbook

        from ikarama.vues import reponse_excel
        lignes = [{'quantite': '6000.00', 'note': '4,5', 'temps': '1 234,50', 'vide': '—', 'num': '00123'}]
        colonnes = [{'cle': 'quantite', 'nombre': True}, {'cle': 'note', 'nombre': True}, {'cle': 'temps', 'nombre': True},
                    {'cle': 'vide', 'nombre': True}, {'cle': 'num'}]
        feuille = load_workbook(io.BytesIO(reponse_excel('Essai', colonnes, lignes).content)).active
        self.assertEqual([feuille.cell(row=2, column=i).value for i in range(1, 6)], [6000.0, 4.5, 1234.5, None, '00123'])



class PassageLivreTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_protection_et_export_tout(self):
        """« Livré » refusé s'il manque un temps ou la note de qualité ; exception « Ignorer sans quantité » ; Exporter tout."""
        import io

        from openpyxl import load_workbook
        livre = Statut.objects.create(nom='Livré', active_note_rendement=True)
        feuille = self.creer().data
        Feuille.objects.filter(pk=feuille['id']).update(utiliser_criteres=False)
        l1, l2 = LigneFeuille.objects.filter(feuille_id=feuille['id']).order_by('numero')
        LigneFeuille.objects.filter(pk=l1.pk).update(temps_prod=None, temps_controle=None, temps_reprise=None)
        reponse = self.client.patch(f'/api/gsheets/lignes/{l1.id}/', {'statut': livre.id})
        self.assertEqual(reponse.status_code, 400)
        self.assertIn('Temps de prod', str(reponse.data))
        self.assertNotIn('Temps de contrôle', str(reponse.data))                          # contrôle et reprise : facultatifs
        LigneFeuille.objects.filter(pk=l1.pk).update(temps_prod=4, temps_reprise=0)        # contrôle vide : accepté
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{l1.id}/', {'statut': livre.id}).status_code, 200)
        # Exception : Statut de contrôle « Ignorer sans quantité » (et non plus le Statut)
        ignore = Statut.objects.create(nom='Sans objet', ignorer_sans_quantite=True)
        LigneFeuille.objects.filter(pk=l2.pk).update(statut=ignore, statut_controle=None, temps_prod=None)
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{l2.id}/', {'statut': livre.id}).status_code, 400)   # Statut : plus d'exception
        LigneFeuille.objects.filter(pk=l2.pk).update(statut=None, statut_controle=ignore)
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{l2.id}/', {'statut': livre.id}).status_code, 200)   # Statut de contrôle : exception
        # Statut de contrôle envoyé dans le même enregistrement
        LigneFeuille.objects.filter(pk=l2.pk).update(statut=None, statut_controle=None)
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{l2.id}/', {'statut': livre.id, 'statut_controle': ignore.id}).status_code, 200)
        # Ligne dont le Statut de contrôle a « Ignorer sans quantité » : pas de contrôle non plus
        l3 = LigneFeuille.objects.filter(feuille_id=feuille['id']).exclude(pk__in=[l1.pk, l2.pk]).first()
        if l3 is None:
            LigneFeuille.objects.filter(pk=l2.pk).update(statut=None, statut_controle=ignore, temps_prod=None)
            l3 = LigneFeuille.objects.get(pk=l2.pk)
        else:
            LigneFeuille.objects.filter(pk=l3.pk).update(statut_controle=ignore, temps_prod=None)
        self.assertEqual(self.client.patch(f'/api/gsheets/lignes/{l3.id}/', {'statut': livre.id}).status_code, 200)
        # Exporter tout : un onglet par feuille (nom de la feuille), ou un tableau avec la colonne Feuille
        classeur = load_workbook(io.BytesIO(self.client.get('/api/gsheets/feuilles/exporter-tout/').content))
        self.assertEqual(classeur.sheetnames, [Feuille.objects.get(pk=feuille['id']).nom[:31]])
        classeur = load_workbook(io.BytesIO(self.client.get('/api/gsheets/feuilles/exporter-tout/', {'mode': 'tableau'}).content))
        onglet = classeur.active
        self.assertEqual((onglet['A1'].value, onglet['B1'].value, onglet.max_row), ('Feuille', 'ID', 3))


class TempsEstimatifControleTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_estimatif_controle_et_alerte(self):
        """Temps Estimatif Contrôle = 20 % du Temps de prod (réglable) ; couleur et notification au Contrôleur et aux responsables."""
        from gsheets.models import ParametresTempsEstimatif
        from gsheets.serializers import LigneSerializer
        from notifications.models import Notification
        from pointages.services import signaler_alerte_controle
        feuille = self.creer().data
        ligne = LigneFeuille.objects.filter(feuille_id=feuille['id']).order_by('numero').first()
        LigneFeuille.objects.filter(pk=ligne.pk).update(temps_prod=10, temps_controle=1, controleur=self.membre)
        ligne.refresh_from_db()
        calcul = LigneSerializer(context={})
        self.assertEqual((calcul.get_temps_estimatif_controle(ligne), calcul.get_alerte_controle(ligne)), ('2.00', None))
        ligne.temps_controle = Decimal('1.7')                           # ≥ 80 % de 2 h (marge 20 %) : orange
        self.assertEqual(calcul.get_alerte_controle(ligne), 'orange')
        ligne.temps_controle = Decimal('2.5')
        self.assertEqual(calcul.get_alerte_controle(ligne), 'rouge')
        signaler_alerte_controle(ligne, None, 'rouge')
        destinataires = set(Notification.objects.filter(cle__startswith='alerte-controle').values_list('destinataire_id', flat=True))
        self.assertIn(self.membre.id, destinataires)                     # le Contrôleur
        self.assertIn(self.moi.id, destinataires)                        # un responsable
        p = ParametresTempsEstimatif.actuels()
        p.controle_pourcentage = 30
        p.save()
        self.assertEqual(LigneSerializer(context={}).get_temps_estimatif_controle(ligne), '3.00')


class DifficulteTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_difficulte(self):
        """1 très facile … 5 très difficile ; coefficients (géométriques) réglables et mémorisés ; Rendement prod ET total ajustés."""
        from datetime import date, time
        from decimal import Decimal as D

        from django.contrib.auth import get_user_model

        from marches.models import Description, Prestation, Tache
        from pointages.models import PartPointage, Pointage
        from rendements.analyse import globale
        from rendements.models import ParametresRendement
        feuille = self.creer().data
        prestation = Prestation.objects.get(pk=self.projet.prestation_id)
        prestation.ajuster_difficulte = True
        prestation.save()
        self.d1.refresh_from_db()
        self.assertEqual((self.d1.difficulte, self.d1.coefficient_difficulte), (3, D('1')))        # 3 = Normale par défaut
        ligne = LigneFeuille.objects.get(description=self.d1)
        LigneFeuille.objects.filter(pk=ligne.pk).update(temps_prod=4, temps_controle=None, temps_reprise=1)
        brut = self.lignes(feuille['id'])[0]
        # Dans la feuille : la difficulté n'est pas modifiable (ignorée)
        self.client.patch(f'/api/gsheets/lignes/{ligne.id}/', {'difficulte': 5}, format='json')
        self.d1.refresh_from_db()
        self.assertEqual(self.d1.difficulte, 3)
        # Dans le Marché : 5 = très difficile -> × 1,96 sur le Rendement prod ET le Rendement total (donc la Note)
        reponse = self.client.patch(f'/api/marches/descriptions/{self.d1.id}/', {'difficulte': 5}, format='json')
        self.assertEqual(reponse.status_code, 200, reponse.data)
        ajuste = self.lignes(feuille['id'])[0]
        self.assertEqual(ajuste['difficulte_details']['coefficient'], '1.96')
        self.assertAlmostEqual(float(ajuste['rendement_prod']), float(brut['rendement_prod']) * 1.96, places=1)
        self.assertAlmostEqual(float(ajuste['rendement_total']), float(brut['rendement_total']) * 1.96, places=1)
        # Échelle géométrique par défaut : 0,51 / 0,71 / 1 / 1,4 / 1,96
        self.assertEqual(list(ParametresRendement.actuels().coefficients().values()), [D('0.51'), D('0.71'), D('1.00'), D('1.40'), D('1.96')])
        # Coefficients réglables un par un (API, administrateurs) ; les difficultés déjà fixées gardent leur coefficient
        get_user_model().objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        reponse = self.client.put('/api/rendements/parametres/', {'coefficients_difficulte': {'1': '0.5', '2': '0.8', '3': '1', '4': '1.3',
                                                                                              '5': '2'}}, format='json')
        self.assertEqual(reponse.status_code, 200, reponse.data)
        self.assertEqual(ParametresRendement.actuels().coefficient_difficulte(5), D('2.00'))
        self.d1.refresh_from_db()
        self.assertEqual(self.d1.coefficient_difficulte, D('1.96'))
        d2 = Description.objects.get(pk=self.d2.pk)
        d2.difficulte = 4
        d2.save()
        self.assertEqual(d2.coefficient_difficulte, D('1.30'))
        self.assertEqual(self.client.put('/api/rendements/parametres/', {'coefficients_difficulte': {'1': '0', '2': '1', '3': '1', '4': '1',
                                                                                                     '5': '1'}}, format='json').status_code, 400)
        # Graphiques du Rendement : ajustés aussi
        admin = get_user_model().objects.create(username='admin_diff', is_staff=True, is_superuser=True)
        LigneFeuille.objects.filter(pk=ligne.pk).update(employe=self.membre, date_debut=date(2026, 11, 2))
        LigneFeuille.objects.filter(description=d2).update(employe=None)
        pointage = Pointage.objects.create(employe=self.membre, date=date(2026, 11, 2), heure_debut=time(8), heure_fin=time(12),
                                           tache=Tache.objects.create(nom='Saisie', type='PRODUCTION'), minutes_normales=240)
        PartPointage.objects.create(pointage=pointage, description=self.d1, minutes_normales=240, part=1)
        rendement_de = lambda: next(e['rendement'] for e in globale(admin, {'descriptions': str(self.d1.id)})['employes'])
        avec_difficulte_5 = rendement_de()
        Description.objects.filter(pk=self.d1.pk).update(coefficient_difficulte=1)
        self.assertAlmostEqual(avec_difficulte_5, rendement_de() * 1.96, delta=0.05)


class NotesControleursTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_notes_des_controleurs(self):
        """Note = note à l'objectif × Temps Estimatif Contrôle ÷ Temps de contrôle (plafonnée) ; pondérée par affaire ; droits ; export."""
        from django.contrib.auth import get_user_model

        from marches.models import Statut
        feuille = self.creer().data
        livre = Statut.objects.create(nom='Livré', active_note_rendement=True)
        l1, l2 = LigneFeuille.objects.filter(feuille_id=feuille['id']).order_by('numero')
        # Temps Estimatif Contrôle = 20 % du Temps de prod : 10 h -> 2 h
        LigneFeuille.objects.filter(pk=l1.pk).update(temps_prod=10, temps_controle=2, controleur=self.membre, statut=livre)   # 2,5
        LigneFeuille.objects.filter(pk=l2.pk).update(temps_prod=10, temps_controle=1, controleur=self.membre, statut=livre)   # 5
        get_user_model().objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        notes = self.client.get('/api/rendements/notes/', {'role': 'controleur'}).data['results']
        controleur = next(n for n in notes if n['id'] == self.membre.id)
        # Une seule affaire : sa note = moyenne de ses lignes (2,5 + 5) ÷ 2 = 3,75, et elle pèse 100 %
        self.assertEqual((controleur['note_rendement'], controleur['note_qualite'], controleur['heures']), (3.75, None, 3.0))
        self.assertEqual(controleur['affaires'][0]['part'], 100.0)
        # Une ligne sans Contrôleur ne gêne pas ; une ligne pas livrée n'est pas notée
        LigneFeuille.objects.filter(pk=l2.pk).update(controleur=None)
        controleur = next(n for n in self.client.get('/api/rendements/notes/', {'role': 'controleur'}).data['results'] if n['id'] == self.membre.id)
        self.assertEqual(controleur['note_rendement'], 2.5)
        LigneFeuille.objects.filter(pk=l2.pk).update(controleur=self.membre, statut=None)
        controleur = next(n for n in self.client.get('/api/rendements/notes/', {'role': 'controleur'}).data['results'] if n['id'] == self.membre.id)
        self.assertEqual(controleur['note_rendement'], None)     # le projet n'est plus entièrement livré
        # Détail, résumé et export
        self.assertEqual(self.client.get('/api/rendements/notes/detail/', {'employe': self.membre.id, 'role': 'controleur'}).status_code, 200)
        self.assertEqual(self.client.get('/api/rendements/notes/resume/', {'role': 'controleur'}).status_code, 200)
        self.assertEqual(self.client.get('/api/rendements/notes/exporter/', {'role': 'controleur'}).status_code, 200)
        # Droits par défaut : chacun ne voit que ses propres notes (Tiana n'est pas le Contrôleur)
        tiana = self.client_de('PR2')
        lignes = tiana.get('/api/rendements/notes/', {'role': 'controleur'}).data['results']
        self.assertTrue(all(n['id'] == self.membre.id for n in lignes) or not lignes)
        if self.membre.code_barre != 'PR2':
            self.assertEqual(lignes, [])


class NotesControleursPondereesTests(TestCase):
    def test_ponderation_par_affaire(self):
        """Deux affaires : 3 h de contrôle (note 5) et 1 h (note 1) -> (5 × 3 + 1 × 1) ÷ 4 = 4 ; sans note : compte 0."""
        from decimal import Decimal as D
        from types import SimpleNamespace
        from unittest import mock

        from rendements import notes
        controleur = SimpleNamespace(pk=7, identifiant='PR7', nom_affiche='Contrôleur', code_barre='PR7')
        def ligne(affaire_id, nom, temps):
            projet = SimpleNamespace(affaire=SimpleNamespace(id=affaire_id, num_affaire='', nom=nom), prestation_id=1)
            return SimpleNamespace(controleur_id=7, controleur=controleur, temps_controle=D(temps), description=SimpleNamespace(projet=projet))
        lignes = [ligne(1, 'A', 3), ligne(2, 'B', 1)]
        valeurs = {id(lignes[0]): '5', id(lignes[1]): '1'}
        with mock.patch.object(notes, 'lignes_visibles', return_value=(lignes, {})), \
             mock.patch('gsheets.serializers.LigneSerializer.get_note_controle', lambda self, l: valeurs[id(l)]), \
             mock.patch.object(notes.Employe.objects, 'filter') as filtre:
            filtre.return_value.filter.return_value.values_list.return_value = [7]
            resultat, _ = notes.calculer_controleurs(None, {})
            self.assertEqual(resultat[0]['note_rendement'], 4.0)
            valeurs[id(lignes[1])] = None                                   # affaire B contrôlée mais pas notée : compte 0
            resultat, _ = notes.calculer_controleurs(None, {})
            self.assertEqual(resultat[0]['note_rendement'], 3.75)          # 5 × 3 ÷ 4
