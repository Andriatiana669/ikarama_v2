# backend/marches/vues_felicitations.py
"""
Félicitations de livraison et leurs réglages.
  GET   felicitations/                       mes félicitations pas encore vues (fenêtre avec confettis)
  POST  felicitations/<id>/vue/              vue
  GET/POST        messages-livraison/        exemples de messages (Paramètres > Messages de livraison)
  PATCH/DELETE    messages-livraison/<id>/
  GET/PUT         messages-livraison/parametres/   activées, seuils (Note de rendement moyenne)
  GET/PUT         livrables/parametres/      Paramètres > Livrable : projets livrés affichés (grisés) dans le pointage
"""
from decimal import Decimal, InvalidOperation

from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import verifier
from ikarama.temps import maintenant

from .models import Felicitation, MessageLivraison, ParametresLivrable, ParametresMessages

MODULE_MESSAGES = 'parametres_messages'


def _moi(request):
    return getattr(request.user, 'employe', None)


class MesFelicitationsView(APIView):
    """Mes félicitations pas encore vues ; ?projet=<id> : celle de ce projet, même déjà vue (clic sur la notification)."""

    def get(self, request):
        moi = _moi(request)
        if moi is None:
            return Response([])
        felicitations = Felicitation.objects.filter(employe=moi)
        projet = str(request.query_params.get('projet') or '')
        felicitations = felicitations.filter(projet_id=projet) if projet.isdigit() else felicitations.filter(vue_le__isnull=True)
        return Response([{
            'id': f.id, 'projet': f.projet.nom, 'affaire': f.projet.affaire.nom, 'prestation': f.projet.prestation.nom,
            'categorie': f.categorie, 'note': float(f.note) if f.note is not None else None,
            'message_general': f.message_general, 'message_personnel': f.message_personnel, 'date': f.cree_le,
        } for f in felicitations.select_related('projet__affaire', 'projet__prestation')])


class FelicitationVueView(APIView):
    def post(self, request, pk):
        Felicitation.objects.filter(pk=pk, employe=_moi(request), vue_le__isnull=True).update(vue_le=maintenant())
        return Response(status=204)


def _message(m):
    return {'id': m.id, 'categorie': m.categorie, 'texte': m.texte, 'actif': m.actif}


class MessagesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE_MESSAGES, 'voir')
        return Response([_message(m) for m in MessageLivraison.objects.all()])

    def post(self, request):
        verifier(request.user, MODULE_MESSAGES, 'modifier')
        categorie, texte = request.data.get('categorie'), str(request.data.get('texte') or '').strip()
        if categorie not in dict(MessageLivraison.CATEGORIES) or not texte:
            return Response({'detail': 'Choisissez une catégorie et écrivez le message.'}, status=400)
        return Response(_message(MessageLivraison.objects.create(categorie=categorie, texte=texte[:2000])), status=201)


class MessageView(APIView):
    def patch(self, request, pk):
        verifier(request.user, MODULE_MESSAGES, 'modifier')
        m = MessageLivraison.objects.filter(pk=pk).first()
        if m is None:
            return Response({'detail': 'Message introuvable.'}, status=404)
        if 'texte' in request.data:
            texte = str(request.data['texte'] or '').strip()
            if not texte:
                return Response({'detail': 'Le message ne peut pas être vide.'}, status=400)
            m.texte = texte[:2000]
        if 'actif' in request.data:
            m.actif = bool(request.data['actif'])
        m.save()
        return Response(_message(m))

    def delete(self, request, pk):
        verifier(request.user, MODULE_MESSAGES, 'modifier')
        MessageLivraison.objects.filter(pk=pk).delete()
        return Response(status=204)


def _parametres_messages(p):
    return {'actif': p.actif, 'seuil_bon': float(p.seuil_bon), 'seuil_moyen': float(p.seuil_moyen)}


class ParametresMessagesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE_MESSAGES, 'voir')
        return Response(_parametres_messages(ParametresMessages.actuels()))

    def put(self, request):
        verifier(request.user, MODULE_MESSAGES, 'modifier')
        p = ParametresMessages.actuels()
        if 'actif' in request.data:
            p.actif = bool(request.data['actif'])
        try:
            bon = Decimal(str(request.data.get('seuil_bon', p.seuil_bon)).replace(',', '.'))
            moyen = Decimal(str(request.data.get('seuil_moyen', p.seuil_moyen)).replace(',', '.'))
        except InvalidOperation:
            return Response({'detail': 'Seuils : des nombres sont attendus.'}, status=400)
        if not (0 <= moyen <= bon <= 5):
            return Response({'detail': 'Seuils : 0 ≤ moyen ≤ bon ≤ 5.'}, status=400)
        p.seuil_bon, p.seuil_moyen = bon, moyen
        p.save()
        return Response(_parametres_messages(p))


class ParametresLivrableView(APIView):
    def get(self, request):
        verifier(request.user, 'parametres_livrable', 'voir')
        p = ParametresLivrable.actuels()
        return Response({'afficher_dans_pointage': p.afficher_dans_pointage, 'afficher_bloques_dans_pointage': p.afficher_bloques_dans_pointage})

    def put(self, request):
        verifier(request.user, 'parametres_livrable', 'modifier')
        p = ParametresLivrable.actuels()
        p.afficher_dans_pointage = bool(request.data.get('afficher_dans_pointage', p.afficher_dans_pointage))
        p.afficher_bloques_dans_pointage = bool(request.data.get('afficher_bloques_dans_pointage', p.afficher_bloques_dans_pointage))
        p.save()
        return Response({'afficher_dans_pointage': p.afficher_dans_pointage, 'afficher_bloques_dans_pointage': p.afficher_bloques_dans_pointage})
