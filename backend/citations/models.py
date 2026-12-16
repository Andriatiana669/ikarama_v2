# backend/citations/models.py
"""Paramètres > Citations : la liste dans laquelle la citation du jour de l'Accueil est tirée au hasard."""
from django.db import models


class Citation(models.Model):
    texte = models.TextField()
    auteur = models.CharField('auteur (facultatif)', max_length=200, blank=True, default='')
    actif = models.BooleanField(default=True)
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Citation'
        ordering = ['id']

    def __str__(self):
        return self.texte[:60]


class ParametresCitations(models.Model):
    """Durée pendant laquelle chacun garde la même citation (une seule ligne, pk=1)."""
    OUVERTURE, MINUTES, HEURES, JOURS = 'ouverture', 'minutes', 'heures', 'jours'
    UNITES = [(OUVERTURE, 'À chaque ouverture de l’Accueil'), (MINUTES, 'Minutes'), (HEURES, 'Heures'), (JOURS, 'Jours')]
    duree = models.PositiveIntegerField('durée avant changement', default=1)
    unite = models.CharField(max_length=10, choices=UNITES, default=JOURS)

    class Meta:
        verbose_name = 'Paramètres des citations'

    @classmethod
    def actuels(cls):
        return cls.objects.get_or_create(pk=1)[0]
