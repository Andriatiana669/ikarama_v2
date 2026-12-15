import shutil
import tempfile
from datetime import datetime, time, timedelta
from pathlib import Path

from django.test import TestCase, TransactionTestCase, override_settings

from exports.models import ExecutionExport, ParametresExports
from exports.service import a_faire, executer, nettoyer
from gsheets.tests import AuthentifieMixin, DonneesFeuilleMixin


class DossierTemporaire:
    def setUp(self):
        super().setUp()
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)


class ExportCompletTests(DossierTemporaire, DonneesFeuilleMixin, AuthentifieMixin, TransactionTestCase):
    """Sans transaction englobante, comme la commande planifiée (la copie SQLite en a besoin)."""

    def test_export_complet_et_conservation(self):
        self.creer()
        base, excel = self.dossier / 'sauvegardes', self.dossier / 'powerbi'
        base.mkdir()
        excel.mkdir()
        with override_settings(EXPORTS_DOSSIER_BASE=str(base), EXPORTS_DOSSIER_EXCEL=str(excel)):
            execution = executer()
            self.assertEqual(execution.statut, ExecutionExport.REUSSI, execution.message)
            # Excel : noms fixes, sans date, dans leur propre emplacement ; onglet des pointages au nom fixe
            self.assertEqual(sorted(p.name for p in excel.iterdir()),
                             ['ikarama-feuilles.xlsx', 'ikarama-pointages.xlsx', 'ikarama-tableau-suivi.xlsx'])
            from openpyxl import load_workbook
            classeur = load_workbook(excel / 'ikarama-pointages.xlsx')
            self.assertEqual(classeur.sheetnames, ['Pointages'])
            from pointages.models import Pointage
            self.assertEqual(classeur.active.max_row - 1, Pointage.objects.count())   # « Tous les pointages » (par défaut)
            # Sauvegarde : dossier daté dans l'autre emplacement
            jours = [p for p in base.iterdir() if p.is_dir()]
            self.assertEqual(len(jours), 1)
            self.assertTrue(next(jours[0].iterdir()).name.startswith('ikarama-base-'))
            # Second export : les Excel sont REMPLACÉS (mêmes noms, aucun fichier temporaire)
            premiere = (excel / 'ikarama-feuilles.xlsx').stat().st_mtime_ns
            self.assertEqual(executer().statut, ExecutionExport.REUSSI)
            self.assertEqual(len(list(excel.iterdir())), 3)
            self.assertGreaterEqual((excel / 'ikarama-feuilles.xlsx').stat().st_mtime_ns, premiere)
        # Conservation (sauvegardes seulement) : un vieux dossier daté est supprimé, un autre dossier jamais
        (base / '2020-01-01').mkdir()
        (base / 'autre').mkdir()
        self.assertEqual(nettoyer(base, 30), ['2020-01-01'])
        self.assertTrue((base / 'autre').exists())


class ExportsAutomatiquesTests(DossierTemporaire, DonneesFeuilleMixin, AuthentifieMixin, TestCase):
    def test_destination_absente_et_planification(self):
        with override_settings(EXPORTS_DOSSIER=str(self.dossier / 'non-monte')):
            execution = executer()
        self.assertEqual(execution.statut, ExecutionExport.ECHEC)
        self.assertIn('n’existe pas', execution.message)
        p = ParametresExports.actuels()
        p.actif, p.heure = True, time(2, 0)
        p.save()
        demain = datetime.now().replace(hour=1, minute=0) + timedelta(days=1)
        self.assertFalse(a_faire(demain))                                      # avant l'heure
        self.assertTrue(a_faire(demain.replace(hour=3)))                        # après l'heure, rien encore aujourd'hui

    def test_api(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.filter(username='PR00001').update(is_staff=True, is_superuser=True)
        with override_settings(EXPORTS_DOSSIER=str(self.dossier)):
            reglages = self.client.put('/api/exports/parametres/', {'actif': True, 'heure': '03:30', 'conservation_jours': 15,
                                                                    'pointages_periode': 'mois'}, format='json').data
            self.assertEqual((reglages['heure'], reglages['conservation_jours'], reglages['destinations']['base']['ok'],
                              reglages['destinations']['excel']['ok']), ('03:30', 15, True, True))
        self.assertEqual(self.client.put('/api/exports/parametres/', {'heure': '25h'}, format='json').status_code, 400)
        self.assertEqual(self.client_de('PR2').get('/api/exports/parametres/').status_code, 403)
