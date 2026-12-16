# backend/citations/views.py
"""Paramètres > Citations (module « Paramètres > Citations » : Voir, Modifier)."""
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import verifier

from .models import Citation, ParametresCitations
from .service import citation_du_jour

MODULE = 'parametres_citations'


def _citation(c):
    return {'id': c.id, 'texte': c.texte, 'auteur': c.auteur, 'actif': c.actif}


class CitationsView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        p = ParametresCitations.actuels()
        return Response({'citations': [_citation(c) for c in Citation.objects.all()], 'du_jour': citation_du_jour(),
                         'parametres': {'duree': p.duree, 'unite': p.unite}})

    def post(self, request):
        verifier(request.user, MODULE, 'modifier')
        texte = str(request.data.get('texte') or '').strip()
        if not texte:
            return Response({'detail': 'Écrivez la citation.'}, status=400)
        c = Citation.objects.create(texte=texte[:1000], auteur=str(request.data.get('auteur') or '').strip()[:200])
        return Response(_citation(c), status=201)


class CitationView(APIView):
    def patch(self, request, pk):
        verifier(request.user, MODULE, 'modifier')
        c = Citation.objects.filter(pk=pk).first()
        if c is None:
            return Response({'detail': 'Citation introuvable.'}, status=404)
        if 'texte' in request.data:
            texte = str(request.data['texte'] or '').strip()
            if not texte:
                return Response({'detail': 'La citation ne peut pas être vide.'}, status=400)
            c.texte = texte[:1000]
        if 'auteur' in request.data:
            c.auteur = str(request.data['auteur'] or '').strip()[:200]
        if 'actif' in request.data:
            c.actif = bool(request.data['actif'])
        c.save()
        return Response(_citation(c))

    def delete(self, request, pk):
        verifier(request.user, MODULE, 'modifier')
        Citation.objects.filter(pk=pk).delete()
        return Response(status=204)


class ParametresCitationsView(APIView):
    """Durée avant changement : {duree, unite} (unite : ouverture, minutes, heures, jours)."""

    def put(self, request):
        verifier(request.user, MODULE, 'modifier')
        p = ParametresCitations.actuels()
        unite = request.data.get('unite', p.unite)
        try:
            duree = int(request.data.get('duree', p.duree))
        except (TypeError, ValueError):
            duree = 0
        if unite not in dict(ParametresCitations.UNITES) or not 1 <= duree <= 1000:
            return Response({'detail': 'Durée : un nombre de 1 à 1000, en minutes, heures ou jours (ou « à chaque ouverture »).'}, status=400)
        p.duree, p.unite = duree, unite
        p.save()
        return Response({'duree': p.duree, 'unite': p.unite})
