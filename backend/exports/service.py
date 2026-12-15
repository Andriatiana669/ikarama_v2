# backend/exports/service.py
"""
Exports automatiques : chaque jour à l'heure réglée (Paramètres > Exports automatiques), dans deux emplacements :

  EXPORTS_DOSSIER_BASE / AAAA-MM-JJ / ikarama-base-HHMM.dump
        sauvegarde complète (pg_dump -Fc ; copie en SQLite) ; un dossier daté par jour, durée de conservation
  EXPORTS_DOSSIER_EXCEL / ikarama-feuilles.xlsx, ikarama-pointages.xlsx, ikarama-tableau-suivi.xlsx
        NOMS FIXES, remplacés chaque jour (Power BI lit toujours le même fichier) ; onglets aux noms fixes aussi ;
        écrits sous un nom temporaire puis remplacés d'un seul coup (jamais de fichier à moitié écrit)

Les exports portent sur TOUTES les données (pas de filtre de droits : c'est le serveur qui exporte) : le dossier de
destination doit donc être protégé (données personnelles, RGPD / PSSI). Les dossiers datés plus anciens que la durée
de conservation sont supprimés (seuls les dossiers « AAAA-MM-JJ » sont concernés).
"""
import os
import re
import shutil
import subprocess
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings

from ikarama.temps import maintenant

from .models import ExecutionExport, ParametresExports

DOSSIER_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

# Le serveur exporte tout : un « utilisateur système » qui a les droits de superadmin (jamais connecté à l'interface)
SYSTEME = SimpleNamespace(is_authenticated=True, is_superuser=True, is_staff=True, is_active=True, employe=None, pk=None, id=None,
                          username='systeme')
REQUETE_SYSTEME = SimpleNamespace(user=SYSTEME, query_params={}, GET={}, META={}, build_absolute_uri=lambda chemin='': chemin)


def destination(nature='base'):
    """Le dossier de destination (« base » ou « excel ») et un message s'il n'est pas utilisable."""
    variable = 'EXPORTS_DOSSIER_BASE' if nature == 'base' else 'EXPORTS_DOSSIER_EXCEL'
    dossier = getattr(settings, variable, '') or getattr(settings, 'EXPORTS_DOSSIER', '')
    if not dossier:
        return None, f'{variable} (ou EXPORTS_DOSSIER) n’est pas renseigné dans le fichier .env du serveur.'
    chemin = Path(dossier)
    if not chemin.is_dir():
        return chemin, f'Le dossier {chemin} n’existe pas (partage réseau non monté ?).'
    if not os.access(chemin, os.W_OK):
        return chemin, f'Ikarama ne peut pas écrire dans {chemin} (droits du partage ?).'
    return chemin, ''


def _base(fichier):
    base = settings.DATABASES['default']
    if 'sqlite' in base['ENGINE']:
        # Copie à partir de la connexion déjà ouverte par Django (une seconde connexion attendrait ses verrous)
        import sqlite3

        from django.db import connection
        connection.ensure_connection()
        cible = sqlite3.connect(fichier)
        with cible:
            connection.connection.backup(cible)
        cible.close()
        return
    environnement = {**os.environ, 'PGPASSWORD': base.get('PASSWORD') or ''}
    commande = ['pg_dump', '-Fc', '-f', str(fichier), '-h', base.get('HOST') or 'localhost', '-p', str(base.get('PORT') or 5432)]
    if base.get('USER'):
        commande += ['-U', base['USER']]
    resultat = subprocess.run(commande + [base['NAME']], env=environnement, capture_output=True, text=True, timeout=1800)
    if resultat.returncode:
        raise RuntimeError(f'pg_dump : {resultat.stderr.strip()[:500]}')


def _feuilles(fichier, presentation):
    from gsheets.export_tout import onglets
    from gsheets.models import Feuille
    from ikarama.vues import classeur_excel
    feuilles = list(Feuille.objects.prefetch_related('criteres').order_by('nom'))
    fichier.write_bytes(classeur_excel(onglets(feuilles, presentation, REQUETE_SYSTEME)))


def _pointages(fichier, periode):
    from ikarama.vues import classeur_excel
    from pointages.models import Pointage
    pointages = Pointage.objects.all()
    if periode != 'tout':   # « tout » : tous les pointages existants (y compris ceux à venir)
        jours = {'veille': 1, 'semaine': 7, 'mois': 31}[periode]
        fin = maintenant().date() - timedelta(days=1)
        pointages = pointages.filter(date__gte=fin - timedelta(days=jours - 1), date__lte=fin)
    lignes = []
    for p in (pointages.order_by('date', 'employe__code_barre', 'heure_debut')
              .select_related('employe', 'tache', 'projet__affaire', 'projet__prestation')
              .prefetch_related('parts__description__projet__affaire', 'parts__description__projet__prestation')):
        parts = list(p.parts.all())
        projet = parts[0].description.projet if parts else p.projet
        lignes.append({
            'date': p.date.strftime('%d/%m/%Y'), 'employe': p.employe.identifiant, 'heure_debut': p.heure_debut.strftime('%H:%M'),
            'heure_fin': p.heure_fin.strftime('%H:%M'), 'heures': round(p.minutes_normales / 60, 2), 'hs': round(p.minutes_hs / 60, 2),
            'pause': 'Oui' if p.pause else 'Non', 'tache': p.tache.nom,
            'num_affaire': projet.affaire.num_affaire if projet else '', 'affaire': projet.affaire.nom if projet else '',
            'prestation': projet.prestation.nom if projet else '', 'projet': projet.nom if projet else '',
            'descriptions': ', '.join(x.description.nom for x in parts), 'commentaire': p.commentaire,
        })
    colonnes = [{'cle': c, 'libelle': l, 'nombre': n} for c, l, n in (
        ('date', 'Date', False), ('employe', 'Employé', False), ('heure_debut', 'H_Début', False), ('heure_fin', 'H_Fin', False),
        ('heures', 'H_Durée (h)', True), ('hs', 'HS (h)', True), ('pause', 'Pause', False), ('tache', 'Tâche', False),
        ('num_affaire', 'Num affaire', False), ('affaire', 'Affaire', False), ('prestation', 'Prestation', False),
        ('projet', 'Projet / Commune', False), ('descriptions', 'Description(s)', False), ('commentaire', 'Commentaire', False))]
    fichier.write_bytes(classeur_excel([('Pointages', colonnes, lignes)]))   # nom d'onglet fixe (Power BI)


def _tableau_suivi(fichier):
    from ikarama.vues import classeur_excel
    from marches.tableau_suivi import lignes_suivi
    colonnes = [{'cle': c, 'libelle': l, 'nombre': n} for c, l, n in (
        ('num_affaire', 'Num affaire', False), ('nom_affaire', 'Nom affaire', False), ('prestation', 'Prestation', False),
        ('projet', 'Projet / Commune', False), ('nb_descriptions', 'Description', True), ('statut_nom', 'Statut', False),
        ('avancement', 'Avancement', True), ('date_livraison_initiale_texte', 'Date de livraison initiale', False),
        ('date_livraison_texte', 'Date de livraison', False), ('cree_par', 'Créé par', False),
        ('derniere_modification_texte', 'Dernière modification', False))]
    fichier.write_bytes(classeur_excel([('Tableau de suivi', colonnes, lignes_suivi(SYSTEME))]))


def nettoyer(dossier, jours):
    """Supprime les dossiers datés (AAAA-MM-JJ) plus anciens que la durée de conservation."""
    limite = maintenant().date() - timedelta(days=jours)
    supprimes = []
    for element in dossier.iterdir():
        if element.is_dir() and DOSSIER_DATE.match(element.name):
            try:
                if datetime.strptime(element.name, '%Y-%m-%d').date() < limite:
                    shutil.rmtree(element)
                    supprimes.append(element.name)
            except ValueError:
                continue
    return supprimes


def remplacer(dossier, nom, fonction, *arguments):
    """Écrit sous un nom temporaire, puis remplace le fichier d'un seul coup (Power BI ne lit jamais un fichier à moitié écrit)."""
    temporaire = dossier / f'~{nom}.tmp'
    try:
        fonction(temporaire, *arguments)
        try:
            os.replace(temporaire, dossier / nom)
        except PermissionError:
            raise RuntimeError(f'{nom} est ouvert (Excel, Power BI…) : impossible de le remplacer, réessai au prochain passage')
    finally:
        if temporaire.exists():
            temporaire.unlink()
    return dossier / nom


def executer(manuel=False):
    """Une exécution complète ; renvoie l'ExecutionExport (réussi ou en échec, avec le message)."""
    execution = ExecutionExport.objects.create(manuel=manuel)
    parametres = ParametresExports.actuels()
    excels = []
    if parametres.feuilles:
        excels.append(('ikarama-feuilles.xlsx', _feuilles, (parametres.feuilles_presentation,)))
    if parametres.pointages:
        excels.append(('ikarama-pointages.xlsx', _pointages, (parametres.pointages_periode,)))
    if parametres.tableau_suivi:
        excels.append(('ikarama-tableau-suivi.xlsx', _tableau_suivi, ()))
    erreurs, notes = [], []

    # 1. Sauvegarde de la base : un dossier daté par jour, durée de conservation
    if parametres.base:
        dossier, probleme = destination('base')
        if probleme:
            erreurs.append(f'Sauvegarde : {probleme}')
        else:
            moment = maintenant()
            jour = dossier / moment.strftime('%Y-%m-%d')
            jour.mkdir(exist_ok=True)
            nom = f'ikarama-base-{moment:%H%M}.dump'
            try:
                _base(jour / nom)
                execution.fichiers.append({'nom': f'Sauvegarde : {jour.name}/{nom}', 'taille': (jour / nom).stat().st_size})
            except Exception as erreur:
                erreurs.append(f'{nom} : {erreur}')
                traceback.print_exc()
            supprimes = nettoyer(dossier, parametres.conservation_jours)
            if supprimes:
                notes.append(f'Sauvegardes supprimées (conservation) : {", ".join(supprimes)}.')

    # 2. Fichiers Excel : noms fixes, remplacés (Power BI)
    if excels:
        dossier, probleme = destination('excel')
        if probleme:
            erreurs.append(f'Excel : {probleme}')
        else:
            for nom, fonction, arguments in excels:
                try:
                    fichier = remplacer(dossier, nom, fonction, *arguments)
                    execution.fichiers.append({'nom': f'Excel : {nom}', 'taille': fichier.stat().st_size})
                except Exception as erreur:   # un export en échec n'empêche pas les autres
                    erreurs.append(f'{nom} : {erreur}')
                    traceback.print_exc()

    execution.statut = ExecutionExport.ECHEC if erreurs or not execution.fichiers else ExecutionExport.REUSSI
    execution.message = ' ; '.join(erreurs) or (f'{len(execution.fichiers)} fichier(s) exporté(s).' + (' ' + ' '.join(notes) if notes else ''))
    if not erreurs and not execution.fichiers:
        execution.message = 'Aucun export coché.'
    execution.fin = maintenant()
    execution.save()
    return execution


def a_faire(instant=None):
    """L'export planifié du jour est-il à faire ? (activé, heure passée, pas encore réussi aujourd'hui, < 3 échecs)"""
    instant = instant or maintenant()
    parametres = ParametresExports.actuels()
    if not parametres.actif or instant.time() < parametres.heure:
        return False
    du_jour = ExecutionExport.objects.filter(debut__date=instant.date(), manuel=False)
    if du_jour.filter(statut__in=[ExecutionExport.REUSSI, ExecutionExport.EN_COURS]).exists():
        return False
    return du_jour.filter(statut=ExecutionExport.ECHEC).count() < 3
