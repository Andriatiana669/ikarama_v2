from datetime import date

from django.test import TestCase

from citations.models import Citation
from citations.service import citation_du_jour
from gsheets.tests import AuthentifieMixin, DonneesFeuilleMixin


class CitationsTests(DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_citation_du_jour_et_api(self):
        Citation.objects.all().delete()
        self.assertIsNone(citation_du_jour())
        for n in range(5):
            Citation.objects.create(texte=f'Citation {n}', auteur='Auteur' if n % 2 else '')
        jour = date(2026, 12, 10)
        self.assertEqual(citation_du_jour(jour), citation_du_jour(jour))            # la même toute la journée
        tirages = {citation_du_jour(date(2026, 12, j))['id'] for j in range(1, 29)}
        self.assertGreater(len(tirages), 1)                                         # change d'un jour à l'autre
        Citation.objects.update(actif=False)
        self.assertIsNone(citation_du_jour(jour))                                   # seulement les actives
        # Accueil : la citation du jour est renvoyée à tout le monde
        Citation.objects.filter(pk=Citation.objects.first().pk).update(actif=True)
        self.assertEqual(self.client.get('/api/accueil/').data['citation']['texte'], 'Citation 0')
        self.assertEqual(self.client_de('PR2').get('/api/citations/').status_code, 403)
