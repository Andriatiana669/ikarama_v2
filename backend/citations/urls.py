from django.urls import path

from .views import CitationsView, CitationView

urlpatterns = [
    path('', CitationsView.as_view(), name='citations'),
    path('<int:pk>/', CitationView.as_view(), name='citation'),
]
