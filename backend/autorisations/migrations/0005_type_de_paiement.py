# Tableau Livraison : « Prix » devient « Type de paiement » ; les droits déjà donnés sont repris.
from django.db import migrations


def renommer(apps, schema_editor):
    DroitRole = apps.get_model('autorisations', 'DroitRole')
    DroitRole.objects.filter(module='tableau_livraison_prix').update(module='tableau_livraison_paiement')


def revenir(apps, schema_editor):
    DroitRole = apps.get_model('autorisations', 'DroitRole')
    DroitRole.objects.filter(module='tableau_livraison_paiement').update(module='tableau_livraison_prix')


class Migration(migrations.Migration):
    dependencies = [('autorisations', '0004_module_duree')]
    operations = [migrations.RunPython(renommer, revenir)]
