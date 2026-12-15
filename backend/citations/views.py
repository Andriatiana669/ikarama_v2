# backend/citations/views.py
"""Paramètres > Citations (module « Paramètres > Citations » : Voir, Modifier)."""
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import verifier

from .models import Citation
from .service import citation_du_jour

MODULE = 'parametres_citations'


def _citation(c):
    return {'id': c.id, 'texte': c.texte, 'auteur': c.auteur, 'actif': c.actif}


class CitationsView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response({'citations': [_citation(c) for c in Citation.objects.all()], 'du_jour': citation_du_jour()})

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
