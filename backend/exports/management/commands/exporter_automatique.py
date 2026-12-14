"""
Exports automatiques. À lancer toutes les 15 minutes (timer systemd ikarama-exports.timer, voir docs/DEPLOIEMENT.md) :
l'export ne se fait qu'une fois par jour, à partir de l'heure réglée dans Paramètres > Exports automatiques.
  python manage.py exporter_automatique               export planifié (si c'est l'heure)
  python manage.py exporter_automatique --maintenant  export immédiat (essai)
"""
from django.core.management.base import BaseCommand

from exports.service import a_faire, executer


class Command(BaseCommand):
    help = 'Exports automatiques (sauvegarde de la base et fichiers Excel) vers EXPORTS_DOSSIER.'

    def add_arguments(self, parser):
        parser.add_argument('--maintenant', action='store_true', help='Exporter tout de suite, sans attendre l’heure réglée.')

    def handle(self, *args, **options):
        if not options['maintenant'] and not a_faire():
            return
        execution = executer(manuel=options['maintenant'])
        self.stdout.write(f'{execution.get_statut_display()} : {execution.message}')
