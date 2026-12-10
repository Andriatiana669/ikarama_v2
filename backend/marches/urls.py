# backend/marches/urls.py
from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views
from .configurations import ConfigurationResponsablesViewSet
from .duree import DureeEstimativeView, ExportDureeEstimativeView
from .suivi_membres import AffairesTypeMembreView, ExportTypeMembreView, TypeMembreView
from .tableau_suivi import ExportTableauSuiviView, TableauSuiviView
from .vues_felicitations import (FelicitationVueView, MesFelicitationsView, MessagesView, MessageView,
                                 ParametresLivrableView, ParametresMessagesView)
from .historique import HistoriqueMarcheView
from .livrable import BasculerLivrableView, ExportLivrablesView, JournalLivrableView, LivrablesView
from .tableau_livraison import (MODULES as TABLEAUX_LIVRAISON, AgencesView, DonneesView, DonneeView, ExportTableauLivraisonView,
                                HistoriqueSharepointView, ModifierSharepointView, ParametresTableauLivraisonView,
                                TableauLivraisonView, TypePaiementView)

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
    path('historique/', HistoriqueMarcheView.as_view(), name='historique-marche'),
    path('livrables/parametres/', ParametresLivrableView.as_view(), name='livrables-parametres'),
    path('felicitations/', MesFelicitationsView.as_view(), name='felicitations'),
    path('felicitations/<int:pk>/vue/', FelicitationVueView.as_view(), name='felicitation-vue'),
    path('messages-livraison/', MessagesView.as_view(), name='messages-livraison'),
    path('messages-livraison/parametres/', ParametresMessagesView.as_view(), name='messages-livraison-parametres'),
    path('messages-livraison/<int:pk>/', MessageView.as_view(), name='message-livraison'),
    path('type-membre/', TypeMembreView.as_view(), name='type-membre'),
    path('type-membre/affaires/', AffairesTypeMembreView.as_view(), name='type-membre-affaires'),
    path('type-membre/exporter/', ExportTypeMembreView.as_view(), name='type-membre-exporter'),
    path('tableau-suivi/', TableauSuiviView.as_view(), name='tableau-suivi'),
    path('tableau-suivi/exporter/', ExportTableauSuiviView.as_view(), name='tableau-suivi-exporter'),
    path('tableau-livraison/types-paiement/<int:pk>/', TypePaiementView.as_view(), name='type-paiement'),
    *[path(f'tableau-livraison/{t}/<int:pk>/', ModifierSharepointView.as_view(tableau=t), name=f'{t}-modifier')
      for t in TABLEAUX_LIVRAISON if t.startswith('sharepoint-')],
    *[path(f'tableau-livraison/{t}/historique/', HistoriqueSharepointView.as_view(tableau=t), name=f'{t}-historique')
      for t in TABLEAUX_LIVRAISON if t.startswith('sharepoint-')],
    path('tableau-livraison/donnees/', DonneesView.as_view(), name='tableau-livraison-donnees'),
    path('agences/', AgencesView.as_view(), name='agences'),
    path('tableau-livraison/parametres/', ParametresTableauLivraisonView.as_view(), name='tableau-livraison-parametres'),
    path('tableau-livraison/donnees/<int:pk>/', DonneeView.as_view(), name='tableau-livraison-donnee'),
    *[path(f'tableau-livraison/{t}/', TableauLivraisonView.as_view(tableau=t), name=f'tableau-livraison-{t}')
      for t in TABLEAUX_LIVRAISON if t != 'donnees'],
    *[path(f'tableau-livraison/{t}/exporter/', ExportTableauLivraisonView.as_view(tableau=t), name=f'tableau-livraison-{t}-exporter')
      for t in TABLEAUX_LIVRAISON if t != 'donnees'],
    path('livrables/journal/', JournalLivrableView.as_view(), name='livrables-journal'),
    path('livrables/exporter/', ExportLivrablesView.as_view(), name='livrables-exporter'),
    path('livrables/<int:pk>/debloquer/', BasculerLivrableView.as_view(action_livrable='debloquer'), name='livrable-debloquer'),
    path('livrables/<int:pk>/rebloquer/', BasculerLivrableView.as_view(action_livrable='rebloquer'), name='livrable-rebloquer'),
    path('duree-estimative/exporter/', ExportDureeEstimativeView.as_view(), name='duree-estimative-exporter'),
    *router.urls,
]
