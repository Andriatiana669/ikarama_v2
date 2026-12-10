from django.apps import AppConfig


class MarchesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "marches"

    def ready(self):
        # Projet livré : félicitations des personnes qui ont des données dessus
        from django.db.models.signals import post_save

        from gsheets.models import LigneFeuille

        from .felicitations import verifier_livraison

        def apres_ligne(sender, instance, **kwargs):
            verifier_livraison(instance)

        post_save.connect(apres_ligne, sender=LigneFeuille, dispatch_uid='felicitations_livraison', weak=False)

        # Historique du Marché (affaires, prestations, projets, descriptions)
        from .historique import brancher
        brancher()
