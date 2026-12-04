# Tableau Livraison : « Livraison SharePoint » devient « Livraison SharePoint CARTO » (droits repris) ;
# DG, GC et RH sont de nouveaux modules stricts.
# Le champ « module » passe de 30 à 60 caractères AVANT la reprise : « tableau_livraison_sharepoint_carto » en fait 34.
from django.db import migrations, models


def renommer(apps, schema_editor):
    apps.get_model('autorisations', 'DroitRole').objects.filter(module='tableau_livraison_sharepoint').update(
        module='tableau_livraison_sharepoint_carto')


def revenir(apps, schema_editor):
    apps.get_model('autorisations', 'DroitRole').objects.filter(module='tableau_livraison_sharepoint_carto').update(
        module='tableau_livraison_sharepoint')


class Migration(migrations.Migration):
    dependencies = [('autorisations', '0005_type_de_paiement')]
    operations = [
        migrations.AlterField('droitrole', 'module', models.CharField(max_length=60)),
        migrations.RunPython(renommer, revenir),
    ]
