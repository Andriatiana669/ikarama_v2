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
        noms = lambda types: [e['identifiant'] for e in globale(user, {'types_membre': types, 'source': 'feuilles'})['employes']]
        self.assertEqual(noms('RENFORT'), [renfort.identifiant])
        self.assertEqual(noms('PERMANENT'), [])
        self.assertEqual(noms(''), [renfort.identifiant])
