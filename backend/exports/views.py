# backend/exports/views.py
"""
Paramètres > Exports automatiques (module « Paramètres > Exports automatiques » : Voir, Modifier).
  GET/PUT parametres/    réglages, et l'état du dossier de destination (EXPORTS_DOSSIER, non modifiable ici)
  GET     journal/       les dernières exécutions
  POST    lancer/        exporter tout de suite (en arrière-plan ; le résultat arrive dans le journal)
"""
import threading
from datetime import time

from django.db import close_old_connections
from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.droits import verifier

from .models import ExecutionExport, ParametresExports
from .service import destination, executer

MODULE = 'parametres_exports'
CHAMPS = ('actif', 'base', 'feuilles', 'feuilles_presentation', 'pointages', 'pointages_periode', 'tableau_suivi', 'conservation_jours')


def _donnees(p):
    destinations = {}
    for nature in ('base', 'excel'):
        dossier, probleme = destination(nature)
        destinations[nature] = {'dossier': str(dossier) if dossier else '', 'ok': not probleme, 'probleme': probleme}
    return {**{c: getattr(p, c) for c in CHAMPS}, 'heure': p.heure.strftime('%H:%M'), 'destinations': destinations}


class ParametresExportsView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response(_donnees(ParametresExports.actuels()))

    def put(self, request):
        verifier(request.user, MODULE, 'modifier')
        p = ParametresExports.actuels()
        d = request.data
        try:
            if 'heure' in d:
                heures, minutes = (int(x) for x in str(d['heure']).split(':')[:2])
                p.heure = time(heures, minutes)
            if 'conservation_jours' in d:
                p.conservation_jours = int(d['conservation_jours'])
        except (TypeError, ValueError):
            return Response({'detail': 'Heure (HH:MM) ou conservation (nombre de jours) invalide.'}, status=400)
        if not 1 <= p.conservation_jours <= 3650:
            return Response({'detail': 'Conservation : entre 1 et 3650 jours.'}, status=400)
        for champ in ('actif', 'base', 'feuilles', 'pointages', 'tableau_suivi'):
            if champ in d:
                setattr(p, champ, bool(d[champ]))
        if d.get('feuilles_presentation') in ('onglets', 'tableau'):
            p.feuilles_presentation = d['feuilles_presentation']
        if d.get('pointages_periode') in ('tout', 'veille', 'semaine', 'mois'):
            p.pointages_periode = d['pointages_periode']
        p.save()
        return Response(_donnees(p))


class JournalExportsView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response([{'id': e.id, 'debut': e.debut, 'fin': e.fin, 'statut': e.statut, 'statut_libelle': e.get_statut_display(),
                          'manuel': e.manuel, 'fichiers': e.fichiers, 'message': e.message}
                         for e in ExecutionExport.objects.all()[:30]])


class LancerExportView(APIView):
    def post(self, request):
        verifier(request.user, MODULE, 'modifier')
        if ExecutionExport.objects.filter(statut=ExecutionExport.EN_COURS).exists():
            return Response({'detail': 'Un export est déjà en cours.'}, status=409)

        def tache():
            close_old_connections()
            try:
                executer(manuel=True)
            finally:
                close_old_connections()
        threading.Thread(target=tache, daemon=True).start()
        return Response({'detail': 'Export lancé : le résultat apparaîtra dans le journal.'}, status=202)
