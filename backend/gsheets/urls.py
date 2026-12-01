# backend/gsheets/urls.py
from django.urls import path
from rest_framework.routers import SimpleRouter

from .import_ancien import ImportAncienViewSet
from .views import FeuilleViewSet, HistoriqueViewSet, LigneViewSet, ParametresTempsEstimatifView, StatutsFeuilleView

router = SimpleRouter()
router.register('feuilles', FeuilleViewSet, basename='feuille')
router.register('lignes', LigneViewSet, basename='ligne')
router.register('historique', HistoriqueViewSet, basename='historique-feuille')
router.register('import-ancien', ImportAncienViewSet, basename='import-ancien')

urlpatterns = [
    path('temps-estimatif/', ParametresTempsEstimatifView.as_view(), name='parametres-temps-estimatif'),
    path('statuts/', StatutsFeuilleView.as_view(), name='statuts-feuille'),
    *router.urls,
]
