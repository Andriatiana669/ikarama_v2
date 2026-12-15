# backend/exports/models.py
"""Paramètres > Exports automatiques : réglages (une seule ligne) et journal des exécutions."""
from django.db import models


class ParametresExports(models.Model):
    """Ce qui est exporté chaque jour, à quelle heure, et combien de jours on garde les fichiers."""
    ONGLETS, TABLEAU = 'onglets', 'tableau'
    TOUT, VEILLE, SEMAINE, MOIS = 'tout', 'veille', 'semaine', 'mois'
    actif = models.BooleanField('exports automatiques activés', default=False)
    heure = models.TimeField('heure de l’export', default='02:00')
    base = models.BooleanField('sauvegarde complète de la base', default=True)
    feuilles = models.BooleanField('toutes les feuilles', default=True)
    feuilles_presentation = models.CharField(max_length=10, choices=[(ONGLETS, 'Un onglet par feuille'), (TABLEAU, 'Un seul tableau')],
                                             default=ONGLETS)
    pointages = models.BooleanField('pointages', default=True)
    pointages_periode = models.CharField(max_length=10, choices=[(TOUT, 'Tous les pointages'), (VEILLE, 'La veille'),
                                                                 (SEMAINE, 'Les 7 derniers jours'), (MOIS, 'Les 31 derniers jours')],
                                         default=TOUT)
    tableau_suivi = models.BooleanField('tableau de suivi', default=True)
    conservation_jours = models.PositiveIntegerField('conservation (jours)', default=30)

    class Meta:
        verbose_name = 'Paramètres des exports automatiques'

    @classmethod
    def actuels(cls):
        return cls.objects.get_or_create(pk=1)[0]


class ExecutionExport(models.Model):
    """Une exécution (planifiée ou lancée à la main) : quand, résultat, fichiers produits."""
    EN_COURS, REUSSI, ECHEC = 'EN_COURS', 'REUSSI', 'ECHEC'
    debut = models.DateTimeField(auto_now_add=True)
    fin = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=10, choices=[(EN_COURS, 'En cours'), (REUSSI, 'Réussi'), (ECHEC, 'Échec')], default=EN_COURS)
    manuel = models.BooleanField('lancé à la main', default=False)
    fichiers = models.JSONField(default=list, blank=True)      # [{nom, taille}]
    message = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Exécution d’export'
        ordering = ['-debut', '-id']
