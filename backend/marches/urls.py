# backend/marches/urls.py
from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views
from .configurations import ConfigurationResponsablesViewSet
from .duree import DureeEstimativeView, ExportDureeEstimativeView
from .livrable import BasculerLivrableView, ExportLivrablesView, JournalLivrableView, LivrablesView
from .tableau_livraison import (DonneesView, DonneeView, ExportTableauLivraisonView, ModifierSharepointView,
                                ParametresTableauLivraisonView, TableauLivraisonView, TypePaiementView)

router = SimpleRouter()
router.register('affaires', views.AffaireViewSet, basename='affaire')
router.register('prestations', views.PrestationViewSet, basename='prestation')
router.register('projets', views.ProjetViewSet, basename='projet')
router.register('taches', views.TacheViewSet, basename='tache')
router.register('statuts', views.StatutViewSet, basename='statut')
router.register('descriptions', views.DescriptionViewSet, basename='description')
router.register('configurations-responsables', ConfigurationResponsablesViewSet, basename='configuration-responsables')

urlpatterns = [
    path('duree-estimative/', DureeEstimativeView.as_view(), name='duree-estimative'),
    path('livrables/', LivrablesView.as_view(), name='livrables'),
    path('tableau-livraison/types-paiement/<int:pk>/', TypePaiementView.as_view(), name='type-paiement'),
    path('tableau-livraison/sharepoint/<int:pk>/', ModifierSharepointView.as_view(), name='sharepoint-modifier'),
    path('tableau-livraison/donnees/', DonneesView.as_view(), name='tableau-livraison-donnees'),
    path('tableau-livraison/parametres/', ParametresTableauLivraisonView.as_view(), name='tableau-livraison-parametres'),
    path('tableau-livraison/donnees/<int:pk>/', DonneeView.as_view(), name='tableau-livraison-donnee'),
    *[path(f'tableau-livraison/{t}/', TableauLivraisonView.as_view(tableau=t), name=f'tableau-livraison-{t}')
      for t in ('types-paiement', 'sharepoint', 'livraison')],
    *[path(f'tableau-livraison/{t}/exporter/', ExportTableauLivraisonView.as_view(tableau=t), name=f'tableau-livraison-{t}-exporter')
      for t in ('types-paiement', 'sharepoint', 'livraison')],
    path('livrables/journal/', JournalLivrableView.as_view(), name='livrables-journal'),
    path('livrables/exporter/', ExportLivrablesView.as_view(), name='livrables-exporter'),
    path('livrables/<int:pk>/debloquer/', BasculerLivrableView.as_view(action_livrable='debloquer'), name='livrable-debloquer'),
    path('livrables/<int:pk>/rebloquer/', BasculerLivrableView.as_view(action_livrable='rebloquer'), name='livrable-rebloquer'),
    path('duree-estimative/exporter/', ExportDureeEstimativeView.as_view(), name='duree-estimative-exporter'),
    *router.urls,
]
