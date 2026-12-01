# backend/marches/urls.py
from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views
from .configurations import ConfigurationResponsablesViewSet
from .duree import DureeEstimativeView, ExportDureeEstimativeView
from .livrable import BasculerLivrableView, JournalLivrableView, LivrablesView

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
    path('livrables/journal/', JournalLivrableView.as_view(), name='livrables-journal'),
    path('livrables/<int:pk>/debloquer/', BasculerLivrableView.as_view(action_livrable='debloquer'), name='livrable-debloquer'),
    path('livrables/<int:pk>/rebloquer/', BasculerLivrableView.as_view(action_livrable='rebloquer'), name='livrable-rebloquer'),
    path('duree-estimative/exporter/', ExportDureeEstimativeView.as_view(), name='duree-estimative-exporter'),
    *router.urls,
]
