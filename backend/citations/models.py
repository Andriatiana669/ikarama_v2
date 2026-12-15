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
