# Tableau Livraison : « Livraison SharePoint » devient « Livraison SharePoint CARTO » (droits repris) ;
# DG, GC et RH sont de nouveaux modules stricts.
from django.db import migrations


def renommer(apps, schema_editor):
    apps.get_model('autorisations', 'DroitRole').objects.filter(module='tableau_livraison_sharepoint').update(
        module='tableau_livraison_sharepoint_carto')


def revenir(apps, schema_editor):
    apps.get_model('autorisations', 'DroitRole').objects.filter(module='tableau_livraison_sharepoint_carto').update(
        module='tableau_livraison_sharepoint')


class Migration(migrations.Migration):
    dependencies = [('autorisations', '0005_type_de_paiement')]
    operations = [migrations.RunPython(renommer, revenir)]
