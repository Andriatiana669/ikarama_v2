from datetime import datetime

from django.test import TestCase

from citations.models import Citation, ParametresCitations
from citations.service import citation_pour
from gsheets.tests import AuthentifieMixin, DonneesFeuilleMixin


class CitationsTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_citation_par_personne_et_duree(self):
        Citation.objects.all().delete()
        self.assertIsNone(citation_pour(1))
        for n in range(8):
            Citation.objects.create(texte=f'Citation {n}', auteur='Auteur' if n % 2 else '')
        midi = datetime(2026, 12, 10, 12, 0)
        # Par défaut : 1 jour. La même pour une personne toute la journée ; pas forcément la même pour tout le monde
        self.assertEqual(citation_pour(1, midi), citation_pour(1, midi.replace(hour=17)))
        self.assertGreater(len({citation_pour(p, midi)['id'] for p in range(1, 30)}), 1)
        self.assertGreater(len({citation_pour(1, midi.replace(day=j))['id'] for j in range(1, 29)}), 1)
        # Toutes les 2 heures : même citation dans le créneau, une autre ensuite (au moins une fois sur la journée)
        ParametresCitations.objects.update_or_create(pk=1, defaults={'duree': 2, 'unite': 'heures'})
        self.assertEqual(citation_pour(1, datetime(2026, 12, 10, 10, 5)), citation_pour(1, datetime(2026, 12, 10, 11, 55)))
        self.assertGreater(len({citation_pour(1, datetime(2026, 12, 10, h, 0))['id'] for h in range(0, 24, 2)}), 1)
        # Seulement les actives
        Citation.objects.update(actif=False)
        self.assertIsNone(citation_pour(1, midi))
        # API : réglage de la durée, accès réservé
        Citation.objects.filter(pk=Citation.objects.first().pk).update(actif=True)
        self.assertEqual(self.client.get('/api/accueil/').data['citation']['texte'], 'Citation 0')
        self.assertEqual(self.client.put('/api/citations/parametres/', {'duree': 30, 'unite': 'minutes'}, format='json').data,
                         {'duree': 30, 'unite': 'minutes'})
        self.assertEqual(self.client.put('/api/citations/parametres/', {'duree': 0, 'unite': 'minutes'}, format='json').status_code, 400)
        self.assertEqual(self.client_de('PR2').get('/api/citations/').status_code, 403)
