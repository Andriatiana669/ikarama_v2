from django.test import TestCase

# Create your tests here.



class TypeMembreRendementTests(TestCase):
    def test_types_et_filtre(self):
        """Filtre « Type de membre » : les lignes gardées selon le type à la date du travail ; type ajouté aux employés."""
        from types import SimpleNamespace

        from rendements.analyse import ajouter_types, types_par_employe
        lignes = [SimpleNamespace(employe_id=1, type_membre='RENFORT'), SimpleNamespace(employe_id=1, type_membre='RENFORT'),
                  SimpleNamespace(employe_id=1, type_membre='PERMANENT'), SimpleNamespace(employe_id=2, type_membre='PERMANENT')]
        types = types_par_employe(lignes)
        self.assertEqual(types, {1: 'RENFORT', 2: 'PERMANENT'})
        reponse = ajouter_types({'employes': [{'id': 1, 'identifiant': 'PR1'}, {'id': 3, 'identifiant': 'PR3'}], 'autre': {'id': 9}}, types)
        self.assertEqual([e['type_membre'] for e in reponse['employes']], ['RENFORT', 'PERMANENT'])
        self.assertNotIn('type_membre', reponse['autre'])


class FiltreTypeMembreIntegrationTests(TestCase):
    def test_globale_filtree_par_type(self):
        """Une personne en renfort sur l'affaire : visible avec « Renfort », absente avec « Permanent »."""
        from datetime import date

        from django.contrib.auth import get_user_model

        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif
        from rendements.analyse import globale
        from utilisateurs.models import Employe
        user = get_user_model().objects.create(username='admin', is_staff=True, is_superuser=True)
        renfort = Employe.objects.create(code_barre='PR50', nom='Renfort', prenom='R')
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        affaire = Affaire.objects.create(nom='Affaire')
        affaire.membres.add(renfort)
        affaire.membres_renfort.add(renfort)
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='P', numero=1,
                                       rendement=RendementObjectif.objects.create(prestation=prestation, valeur=100))
        Description.objects.create(projet=projet, nom='D', quantite=10)
        feuille = Feuille.objects.create(nom='F', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        LigneFeuille.objects.update(employe=renfort, date_debut=date(2026, 11, 2))
        noms = lambda types, **autres: [e['identifiant'] for e in globale(user, {'types_membre': types, 'source': 'feuilles', **autres})['employes']]
        from rendements.analyse import options
        self.assertEqual([d['nom'] for d in options(user, {})['descriptions']], ['D'])     # filtre Description
        # Filtres réactifs : une autre personne (sans ligne) cochée -> plus d'affaire ni de description proposée,
        # mais elle reste dans sa propre liste ; la personne qui a des lignes -> son affaire
        autre = Employe.objects.create(code_barre='PR51', nom='Autre', prenom='A')
        reactif = options(user, {'employes': str(autre.id)})
        self.assertEqual((reactif['affaires'], reactif['descriptions']), ([], []))
        self.assertEqual({e['id'] for e in reactif['employes']}, {renfort.id, autre.id})
        self.assertEqual([a['nom'] for a in options(user, {'employes': str(renfort.id)})['affaires']], ['Affaire'])
        self.assertEqual(options(user, {'employes': str(renfort.id)})['mois'], ['2026-11'])
        self.assertEqual(noms('', descriptions='999999'), [])
        self.assertEqual(noms('RENFORT'), [renfort.identifiant])
        self.assertEqual(noms('PERMANENT'), [])
        self.assertEqual(noms(''), [renfort.identifiant])


class EcartsEvolutionTests(TestCase):
    def test_inversion_expliquee(self):
        """Par date de début : la courbe 2 ne passe au-dessus que par des descriptions sans temps de la courbe 1."""
        from datetime import date
        from decimal import Decimal as D

        from rendements.analyse import expliquer_ecarts
        jour = date(2026, 11, 20)
        # ZUP 3 (description 2) : production + contrôle ; ZUP 1-2 (description 1) : contrôle seulement
        a1 = {(2, jour): (D('63765.46'), 2510)}
        a2 = {(2, jour): (D('63765.46'), 2510 + 420), (1, jour): (D('187110.99'), 720)}
        somme = lambda a: (sum((q for q, _ in a.values()), D(0)), sum(m for _, m in a.values()))
        (q1, m1), (q2, m2) = somme(a1), somme(a2)
        courbes = [({'nom': 'Temps prod'}, {jour: q1}, {jour: m1}, a1), ({'nom': 'Prod + contrôle'}, {jour: q2}, {jour: m2}, a2)]
        ecart = expliquer_ecarts(courbes, [jour], D(8), 'u')['dates'][0]
        self.assertTrue(ecart['inversion'])
        self.assertEqual(ecart['seulement_courbe2']['nb'], 1)
        self.assertIn('sans temps « Temps prod »', ecart['explication'])
        # Mêmes descriptions : la courbe 2 reste en dessous
        a2b = {(2, jour): (D('63765.46'), 2510 + 420)}
        q2b, m2b = somme(a2b)
        courbes = [courbes[0], ({'nom': 'Prod + contrôle'}, {jour: q2b}, {jour: m2b}, a2b)]
        self.assertFalse(expliquer_ecarts(courbes, [jour], D(8), 'u')['dates'][0]['inversion'])


class RendementTotalTests(TestCase):
    def test_temps_comptes(self):
        """Par défaut : Quantité ÷ (prod + reprise) × 8 ; le contrôle se coche dans Paramètres > Rendement & Note."""
        from decimal import Decimal

        from rendements.calculs import rendement_total
        from rendements.models import ParametresRendement
        p = ParametresRendement.actuels()
        self.assertEqual(rendement_total(1000, 6, 2, 2, p), Decimal('1000'))          # 1000 ÷ (6 + 2) × 8
        p.total_avec_controle = True
        self.assertEqual(rendement_total(1000, 6, 2, 2, p), Decimal('800'))           # 1000 ÷ 10 × 8
        p.total_avec_controle, p.total_avec_reprise = False, False
        self.assertEqual(rendement_total(1200, 6, 2, 2, p), Decimal('1600'))          # 1200 ÷ 6 × 8


class CommuneTests(TestCase):
    def test_rendement_par_commune(self):
        """Rapport global : (600 + 100) ÷ (4 h + 2 h) × 8 = 933,33 ; objectif 2 000 -> rentabilité 0,467 ; sans temps : non compté."""
        from datetime import date, time

        from django.contrib.auth import get_user_model

        from gsheets.models import Feuille, LigneFeuille, PerimetreFeuille
        from gsheets.services import synchroniser
        from marches.models import Affaire, AffairePrestation, Description, Prestation, Projet, RendementObjectif, Tache
        from pointages.models import PartPointage, Pointage
        from rendements.analyse import communes
        from utilisateurs.models import Employe
        admin = get_user_model().objects.create(username='admin_c', is_staff=True, is_superuser=True)
        employe = Employe.objects.create(code_barre='PR60', nom='E', prenom='E')
        prestation = Prestation.objects.create(nom='Saisie', unite='fiches')
        affaire = Affaire.objects.create(nom='Affaire')
        AffairePrestation.objects.create(affaire=affaire, prestation=prestation)
        projet = Projet.objects.create(affaire=affaire, prestation=prestation, nom='Commune 1', numero=1,
                                       rendement=RendementObjectif.objects.create(prestation=prestation, valeur=2000))
        d1 = Description.objects.create(projet=projet, nom='A', quantite=600)
        d2 = Description.objects.create(projet=projet, nom='B', quantite=100)
        Description.objects.create(projet=projet, nom='C (pas travaillée)', quantite=5000)
        feuille = Feuille.objects.create(nom='F', utiliser_criteres=False)
        PerimetreFeuille.objects.create(feuille=feuille, affaire=affaire, prestation=prestation)
        synchroniser(feuille)
        LigneFeuille.objects.update(employe=employe, date_debut=date(2026, 11, 2))
        tache = Tache.objects.create(nom='Saisie', type='PRODUCTION')
        for d, debut, fin in ((d1, 8, 12), (d2, 13, 15)):
            p = Pointage.objects.create(employe=employe, date=date(2026, 11, 2), heure_debut=time(debut), heure_fin=time(fin), tache=tache,
                                        minutes_normales=(fin - debut) * 60)
            PartPointage.objects.create(pointage=p, description=d, minutes_normales=(fin - debut) * 60, part=1)
        commune = communes(admin, {})['communes'][0]
        self.assertEqual((commune['projet'], commune['quantite'], commune['heures']), ('Commune 1', 700.0, 6.0))
        self.assertAlmostEqual(commune['rendement'], 933.33, places=2)
        self.assertEqual((commune['objectif'], commune['rentabilite'], commune['nb_descriptions'], commune['nb_travaillees']),
                         (2000.0, 0.467, 3, 2))
