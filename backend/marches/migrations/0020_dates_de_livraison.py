# Marché : la « Date de livraison » actuelle devient la « Date de livraison initiale » (toutes les dates sont
# conservées) ; une nouvelle « Date de livraison » est ajoutée ; les deux peuvent rester vides.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('marches', '0019_livraison_sharepoint')]
    operations = [
        migrations.RenameField('projet', 'date_livraison', 'date_livraison_initiale'),
        migrations.AlterField('projet', 'date_livraison_initiale',
                              models.DateField('date de livraison initiale', null=True, blank=True)),
        migrations.AddField('projet', 'date_livraison', models.DateField('date de livraison', null=True, blank=True)),
    ]
