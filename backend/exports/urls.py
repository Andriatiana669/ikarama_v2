from django.urls import path

from .views import JournalExportsView, LancerExportView, ParametresExportsView

urlpatterns = [
    path('parametres/', ParametresExportsView.as_view(), name='exports-parametres'),
    path('journal/', JournalExportsView.as_view(), name='exports-journal'),
    path('lancer/', LancerExportView.as_view(), name='exports-lancer'),
]
