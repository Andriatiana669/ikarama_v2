# backend/rendements/notes.py
"""
Rendement > Notes : une ligne par employé, avec des notes **pondérées par le temps passé** sur chaque affaire.

  Pour chaque affaire de la personne :
    temps   = heures pointées (H_Durée + HS) sur les tâches Production, Contrôle et Reprise (pas « Autre »)
    part    = temps de l'affaire ÷ temps total de la personne (sur la sélection)
    notes   = moyenne des Notes de rendement / de qualité de ses lignes de feuille (où elle est « Employé »,
              lignes notées seulement) ; une affaire avec du temps mais sans note compte pour 0
  Note finale = Σ (note de l'affaire × part)         (moyenne pondérée par le temps)
  Une affaire notée mais jamais pointée a un temps nul : elle est montrée dans le détail sans changer la note.
  Sans aucun temps pointé (anciennes données importées) : moyenne simple des notes de ses affaires (« sans temps pointé »).
  Du temps mais aucune note d'un type : pas de note de ce type (plutôt qu'un 0 trompeur).

Module « Rendement > Notes » de Paramètres > Autorisation : par défaut chacun ne voit que lui-même ;
voir d'autres personnes (et exporter) selon le périmètre d'un rôle.

  Filtres de période : debut / fin (Date de début des lignes) et mois=AAAA-MM,… ; le temps pointé suit la même
  période (date du pointage).
  GET notes/?affaires=&prestations=&projets=&employes=&debut=&fin=&mois=&page=&page_size=&search=&ordering=&note_rendement=&note_qualite=
      le tableau (paginé comme les tableaux des feuilles)
  GET notes/resume/?…      listes des filtres et moyennes de la sélection
  GET notes/detail/?employe=&…   détail d'une personne : par affaire (temps, part, notes, contribution), puis ligne par ligne
  GET notes/exporter/?…    le tableau en Excel
  ?role=controleur : les Contrôleurs (lignes où ils sont « Contrôleur ») ; Note de rendement moyenne = moyenne simple des
  notes de contrôle (note à l'objectif × Temps Estimatif Contrôle ÷ Temps de contrôle, plafonnée), pas de note de qualité.
"""
from decimal import Decimal, InvalidOperation

from rest_framework.response import Response
from rest_framework.views import APIView

from autorisations.acces import q_acces
from autorisations.droits import q_droit, verifier
from gsheets.models import LigneFeuille
from ikarama.vues import reponse_excel
from utilisateurs.models import Employe

MODULE = 'rendement_notes'


def est_controleur(parametres):
    """?role=controleur : les notes des Contrôleurs (Temps Estimatif Contrôle ÷ Temps de contrôle), sinon des Employés."""
    return str(parametres.get('role') or '') == 'controleur'


def _personne(ligne, parametres):
    return ligne.controleur if est_controleur(parametres) else ligne.employe


def _ids(valeur):
    return [int(x) for x in str(valeur or '').split(',') if x.strip().isdigit()]


def _nombre(texte):
    try:
        return float(Decimal(str(texte))) if texte not in (None, '', '—') else None
    except (InvalidOperation, ValueError):
        return None


def _moyenne(liste):
    return round(sum(liste) / len(liste), 2) if liste else None


def _nom_affaire(a):
    return f'{a.num_affaire} - {a.nom}' if a.num_affaire else a.nom


def periode(parametres):
    """Filtres de période : Du… Au… (Date de début) et mois cochés (« AAAA-MM »)."""
    from datetime import date as Date
    def lire(cle):
        try:
            return Date.fromisoformat(str(parametres.get(cle) or ''))
        except ValueError:
            return None
    mois = {m for m in str(parametres.get('mois') or '').split(',') if len(m) == 7}
    return lire('debut'), lire('fin'), mois


def dans_periode(jour, debut, fin, mois):
    if jour is None:
        return not (debut or fin or mois)
    return (not debut or jour >= debut) and (not fin or jour <= fin) and (not mois or jour.strftime('%Y-%m') in mois)


def lignes_visibles(user, parametres, action='voir'):
    """Lignes notables des personnes du périmètre, et les listes proposées dans les filtres."""
    personnes = Employe.objects.filter(q_acces()).filter(q_droit(user, MODULE, action))
    champ = 'controleur' if est_controleur(parametres) else 'employe'   # rôle de la personne sur la ligne
    lignes = (LigneFeuille.objects.filter(**{f'{champ}__in': personnes}, description__isnull=False)
              .select_related('feuille', 'statut', champ, 'description__projet__affaire', 'description__projet__prestation',
                              'description__projet__rendement')
              .prefetch_related('notes', 'feuille__criteres'))
    toutes = list(lignes)
    # Filtres (aucune case cochée = tout) ; chaque liste proposée tient compte des filtres « au-dessus » d'elle
    affaires, prestations, projets, employes = (_ids(parametres.get(c)) for c in ('affaires', 'prestations', 'projets', 'employes'))
    options = {'affaires': {}, 'prestations': {}, 'projets': {}, 'employes': {}}
    for l in toutes:
        p = l.description.projet
        options['affaires'][p.affaire_id] = _nom_affaire(p.affaire)
        if not affaires or p.affaire_id in affaires:
            options['prestations'][p.prestation_id] = p.prestation.nom
            if not prestations or p.prestation_id in prestations:
                options['projets'][p.id] = (p.nom, p.prestation.nom)
        options['employes'][_personne(l, parametres).pk] = _personne(l, parametres).identifiant
    # Période : Date de début des lignes ; mois proposés = ceux des lignes visibles (avant le choix des mois)
    debut, fin, mois = periode(parametres)
    options['mois'] = sorted({l.date_debut.strftime('%Y-%m') for l in toutes
                              if l.date_debut and dans_periode(l.date_debut, debut, fin, set())}, reverse=True)
    retenues = [l for l in toutes
                if dans_periode(l.date_debut, debut, fin, mois)
                and (not affaires or l.description.projet.affaire_id in affaires)
                and (not prestations or l.description.projet.prestation_id in prestations)
                and (not projets or l.description.projet_id in projets)
                and (not employes or _personne(l, parametres).pk in employes)]
    return retenues, {
        'affaires': sorted([{'id': k, 'nom': v} for k, v in options['affaires'].items()], key=lambda x: x['nom']),
        'prestations': sorted([{'id': k, 'nom': v} for k, v in options['prestations'].items()], key=lambda x: x['nom']),
        'projets': sorted([{'id': k, 'nom': n, 'detail': d} for k, (n, d) in options['projets'].items()], key=lambda x: (x['nom'], x['detail'])),
        'employes': sorted([{'id': k, 'nom': v} for k, v in options['employes'].items()], key=lambda x: x['nom']),
        'mois': options['mois'],
    }


def _notes(ligne, serializer):
    return _nombre(serializer.get_note_rendement(ligne)), _nombre(serializer.get_note_qualite(ligne))


TACHES_TEMPS = ('PRODUCTION', 'CONTROLE', 'REPRISE')


def _temps_par_affaire(user, parametres, action, employes_ids):
    """Minutes pointées (Production, Contrôle, Reprise) par (employé, affaire), et prestations touchées, selon les filtres."""
    from collections import defaultdict

    from pointages.models import PartPointage
    parts = PartPointage.objects.filter(pointage__employe_id__in=employes_ids, pointage__tache__type__in=TACHES_TEMPS)
    # Même période que les notes : date du pointage dans Du… Au… et dans les mois cochés
    debut, fin, mois = periode(parametres)
    if debut:
        parts = parts.filter(pointage__date__gte=debut)
    if fin:
        parts = parts.filter(pointage__date__lte=fin)
    if mois:
        from django.db.models import Q
        filtre_mois = Q(pk__in=[])
        for m in mois:
            annee, numero = m.split('-')
            filtre_mois |= Q(pointage__date__year=int(annee), pointage__date__month=int(numero))
        parts = parts.filter(filtre_mois)
    for cle, champ in (('affaires', 'description__projet__affaire_id__in'), ('prestations', 'description__projet__prestation_id__in'),
                       ('projets', 'description__projet_id__in')):
        if _ids(parametres.get(cle)):
            parts = parts.filter(**{champ: _ids(parametres.get(cle))})
    minutes = defaultdict(int)
    prestations = defaultdict(set)
    noms = {}
    for e, a, num, nom, pr, mn, hs in parts.values_list('pointage__employe_id', 'description__projet__affaire_id',
                                                       'description__projet__affaire__num_affaire', 'description__projet__affaire__nom',
                                                       'description__projet__prestation_id', 'minutes_normales', 'minutes_hs'):
        minutes[(e, a)] += (mn or 0) + (hs or 0)
        prestations[e].add(pr)
        noms[a] = f'{num} - {nom}' if num else nom
    # Pointages « Temps du projet » sans description (rattachés directement au projet), mêmes filtres
    from pointages.models import Pointage
    pointages = Pointage.objects.filter(employe_id__in=employes_ids, tache__type__in=TACHES_TEMPS, parts__isnull=True, projet__isnull=False)
    if debut:
        pointages = pointages.filter(date__gte=debut)
    if fin:
        pointages = pointages.filter(date__lte=fin)
    if mois:
        from django.db.models import Q
        filtre = Q(pk__in=[])
        for m in mois:
            annee, numero = m.split('-')
            filtre |= Q(date__year=int(annee), date__month=int(numero))
        pointages = pointages.filter(filtre)
    for cle, champ in (('affaires', 'projet__affaire_id__in'), ('prestations', 'projet__prestation_id__in'), ('projets', 'projet_id__in')):
        if _ids(parametres.get(cle)):
            pointages = pointages.filter(**{champ: _ids(parametres.get(cle))})
    for e, a, num, nom, pr, mn, hs in pointages.values_list('employe_id', 'projet__affaire_id', 'projet__affaire__num_affaire',
                                                           'projet__affaire__nom', 'projet__prestation_id', 'minutes_normales', 'minutes_hs'):
        minutes[(e, a)] += (mn or 0) + (hs or 0)
        prestations[e].add(pr)
        noms[a] = f'{num} - {nom}' if num else nom
    return minutes, prestations, noms


def calculer_controleurs(user, parametres, action='voir', request=None):
    """
    Une ligne par Contrôleur. Note d'une ligne = note à l'objectif × Temps Estimatif Contrôle ÷ Temps de contrôle
    (plafonnée ; projets livrés). Note d'une affaire = moyenne de ses lignes notées. Note de rendement moyenne =
    PONDÉRÉE PAR LE TEMPS DE CONTRÔLE passé sur chaque affaire, comme pour les Employés : une affaire contrôlée sans note
    compte pour 0 ; sans aucun temps de contrôle, moyenne simple des affaires. Pas de note de qualité.
    """
    from gsheets.serializers import LigneSerializer
    serializer = LigneSerializer(context={'request': request})
    lignes, options = lignes_visibles(user, parametres, action)
    # Mêmes droits que pour les Employés : seulement les personnes du périmètre (par défaut : ses propres notes)
    personnes = set(Employe.objects.filter(q_acces()).filter(q_droit(user, MODULE, action)).values_list('pk', flat=True))
    if _ids(parametres.get('employes')):
        personnes &= set(_ids(parametres.get('employes')))
    par_personne = {}
    for l in lignes:
        if not l.controleur_id or l.controleur_id not in personnes:
            continue   # ligne sans Contrôleur, ou Contrôleur hors du périmètre
        affaire = l.description.projet.affaire
        p = par_personne.setdefault(l.controleur_id, {'personne': l.controleur, 'notes': [], 'temps': Decimal(0), 'prestations': set(),
                                                      'affaires': {}})
        note = _nombre(serializer.get_note_controle(l))
        a = p['affaires'].setdefault(affaire.id, {'nom': _nom_affaire(affaire), 'notes': [], 'temps': Decimal(0), 'nb_lignes': 0})
        a['nb_lignes'] += 1
        a['temps'] += l.temps_controle or 0
        p['temps'] += l.temps_controle or 0
        p['prestations'].add(l.description.projet.prestation_id)
        if note is not None:
            p['notes'].append(note)
            a['notes'].append(note)
    resultat = []
    for c_id, p in par_personne.items():
        personne = p['personne']
        total = sum(a['temps'] for a in p['affaires'].values())
        details, note_r = [], Decimal(0)
        for a_id, a in sorted(p['affaires'].items(), key=lambda x: x[1]['nom']):
            moyenne = _moyenne(a['notes'])
            part = (a['temps'] / total) if total else Decimal(0)
            contribution = Decimal(str(moyenne or 0)) * part   # affaire contrôlée sans note : 0
            note_r += contribution
            details.append({'affaire': {'id': a_id, 'nom': a['nom']}, 'heures': round(float(a['temps']), 2),
                            'part': round(float(part) * 100, 1), 'note_rendement': moyenne, 'note_qualite': None,
                            'contribution_rendement': round(float(contribution), 3), 'contribution_qualite': None,
                            'nb_lignes': a['nb_lignes'], 'nb_notes_rendement': len(a['notes']), 'nb_notes_qualite': 0})
        if total:
            finale = round(float(note_r), 2) if any(d['nb_notes_rendement'] for d in details) else None
        else:   # aucun temps de contrôle : moyenne simple des notes des affaires
            finale = _moyenne([d['note_rendement'] for d in details if d['note_rendement'] is not None])
        resultat.append({
            'id': c_id,
            'employe': {'id': c_id, 'identifiant': personne.identifiant, 'nom_affiche': personne.nom_affiche, 'code_barre': personne.code_barre},
            'nb_affaires': len(details), 'nb_prestations': len(p['prestations']), 'heures': round(float(total), 2),
            'note_rendement': finale, 'note_qualite': None, 'sans_temps': not total, 'nb_notes': len(p['notes']),
            'affaires': details,
        })
    return resultat, options


def calculer(user, parametres, action='voir', request=None):
    """Une ligne par employé : nombre d'affaires et de prestations, notes pondérées par le temps, détail par affaire."""
    if est_controleur(parametres):
        return calculer_controleurs(user, parametres, action, request)
    from gsheets.serializers import LigneSerializer
    serializer = LigneSerializer(context={'request': request})
    lignes, options = lignes_visibles(user, parametres, action)
    personnes = Employe.objects.filter(q_acces()).filter(q_droit(user, MODULE, action))
    if _ids(parametres.get('employes')):
        personnes = personnes.filter(pk__in=_ids(parametres.get('employes')))
    personnes = {p.pk: p for p in personnes}
    minutes, prestations_temps, noms_affaires = _temps_par_affaire(user, parametres, action, list(personnes))
    # Notes par (employé, affaire)
    notes = {}
    for l in lignes:
        affaire = l.description.projet.affaire
        n = notes.setdefault((l.employe_id, affaire.id), {'r': [], 'q': [], 'nb_lignes': 0})
        n['nb_lignes'] += 1
        prestations_temps.setdefault(l.employe_id, set()).add(l.description.projet.prestation_id)
        noms_affaires[affaire.id] = _nom_affaire(affaire)
        r, q = _notes(l, serializer)
        if r is not None:
            n['r'].append(r)
        if q is not None:
            n['q'].append(q)
    resultat = []
    for e_id, personne in personnes.items():
        affaires = sorted({a for (e, a) in list(minutes) + list(notes) if e == e_id}, key=lambda a: noms_affaires.get(a, ''))
        if not affaires:
            continue
        total = sum(minutes.get((e_id, a), 0) for a in affaires)
        details = []
        note_r = note_q = 0.0
        for a in affaires:
            n = notes.get((e_id, a), {'r': [], 'q': [], 'nb_lignes': 0})
            mr, mq = _moyenne(n['r']), _moyenne(n['q'])
            part = minutes.get((e_id, a), 0) / total if total else 0
            cr, cq = (mr or 0) * part, (mq or 0) * part    # sans note : 0
            note_r += cr
            note_q += cq
            details.append({'affaire': {'id': a, 'nom': noms_affaires.get(a, '')}, 'heures': round(minutes.get((e_id, a), 0) / 60, 2),
                            'part': round(part * 100, 1), 'note_rendement': mr, 'note_qualite': mq,
                            'contribution_rendement': round(cr, 3), 'contribution_qualite': round(cq, 3),
                            'nb_lignes': n['nb_lignes'], 'nb_notes_rendement': len(n['r']), 'nb_notes_qualite': len(n['q'])})
        if total:
            final_r = round(note_r, 2) if any(d['nb_notes_rendement'] for d in details) else None
            final_q = round(note_q, 2) if any(d['nb_notes_qualite'] for d in details) else None
        else:   # sans temps pointé : moyenne simple des notes des affaires
            final_r = _moyenne([d['note_rendement'] for d in details if d['note_rendement'] is not None])
            final_q = _moyenne([d['note_qualite'] for d in details if d['note_qualite'] is not None])
        resultat.append({
            'id': e_id,
            'employe': {'id': e_id, 'identifiant': personne.identifiant, 'nom_affiche': personne.nom_affiche, 'code_barre': personne.code_barre},
            'nb_affaires': len(affaires), 'nb_prestations': len(prestations_temps.get(e_id, set())),
            'heures': round(total / 60, 2),
            'note_rendement': final_r, 'note_qualite': final_q, 'sans_temps': not total,
            'affaires': details,
        })
    return resultat, options


def _classe(note, filtre):
    if not filtre:
        return True
    if note is None:
        return filtre == 'aucune'
    return {'bonne': note >= 4, 'moyenne': 2.5 <= note < 4, 'faible': note < 2.5}.get(filtre, True)


def lignes_tableau(user, parametres, action='voir', request=None):
    lignes, options = calculer(user, parametres, action, request)
    texte = str(parametres.get('search') or '').strip().lower()
    if texte:
        lignes = [l for l in lignes if texte in f"{l['employe']['identifiant']} {l['employe']['nom_affiche']}".lower()]
    lignes = [l for l in lignes if _classe(l['note_rendement'], parametres.get('note_rendement'))
              and _classe(l['note_qualite'], parametres.get('note_qualite'))]
    tri = str(parametres.get('ordering') or 'employe')
    cle = tri.lstrip('-')
    valeur = {'employe': lambda l: l['employe']['identifiant'].lower()}.get(cle, lambda l: (l.get(cle) is None, l.get(cle) or 0))
    lignes.sort(key=valeur, reverse=tri.startswith('-'))
    return lignes, options


class NotesView(APIView):
    """Le tableau, paginé comme les tableaux des feuilles ({count, results})."""

    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        lignes, _ = lignes_tableau(request.user, request.query_params, request=request)
        try:
            taille = max(1, min(500, int(request.query_params.get('page_size') or 25)))
            page = max(1, int(request.query_params.get('page') or 1))
        except ValueError:
            taille, page = 25, 1
        return Response({'count': len(lignes), 'results': lignes[(page - 1) * taille: page * taille]})


class ResumeNotesView(APIView):
    """Listes des filtres et moyennes de la sélection (moyenne des notes pondérées des employés affichés)."""

    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        lignes, options = lignes_tableau(request.user, request.query_params, request=request)
        avec_r = [l['note_rendement'] for l in lignes if l['note_rendement'] is not None]
        avec_q = [l['note_qualite'] for l in lignes if l['note_qualite'] is not None]
        return Response({'options': options, 'moyennes': {
            'note_rendement': _moyenne(avec_r), 'note_qualite': _moyenne(avec_q), 'nb_employes': len(lignes),
            'heures': round(sum(l['heures'] for l in lignes), 2)}})


class DetailNotesView(APIView):
    """Le détail d'un employé pour une affaire : moyennes par prestation, puis chaque ligne de feuille."""

    def get(self, request):
        from gsheets.serializers import LigneSerializer
        verifier(request.user, MODULE, 'voir')
        employe = Employe.objects.filter(pk=request.query_params.get('employe') or 0).first()
        if employe is None:
            return Response({'detail': 'Personne introuvable.'}, status=404)
        verifier(request.user, MODULE, 'voir', employe)
        parametres = {**request.query_params.dict(), 'employes': str(employe.pk)}
        if est_controleur(parametres):
            return Response(detail_controleur(request, employe, parametres))
        calcul, _ = calculer(request.user, parametres, request=request)
        resume = calcul[0] if calcul else None
        lignes, _ = lignes_visibles(request.user, parametres)
        serializer = LigneSerializer(context={'request': request})
        par_prestation, details = {}, []
        for l in sorted(lignes, key=lambda x: (_nom_affaire(x.description.projet.affaire), x.description.projet.prestation.nom,
                                               x.description.projet.nom, x.numero)):
            p = l.description.projet
            r, q = _notes(l, serializer)
            g = par_prestation.setdefault(p.prestation_id, {'prestation': p.prestation.nom, 'unite': p.prestation.unite,
                                                            'nb_lignes': 0, 'quantite': 0.0, 'r': [], 'q': []})
            g['nb_lignes'] += 1
            g['quantite'] += float(l.description.quantite or 0)
            if r is not None:
                g['r'].append(r)
            if q is not None:
                g['q'].append(q)
            details.append({'feuille_id': l.feuille_id, 'feuille': l.feuille.nom, 'numero': l.numero, 'affaire': _nom_affaire(p.affaire),
                            'prestation': p.prestation.nom,
                            'projet': p.nom, 'description': l.description.nom, 'quantite': float(l.description.quantite or 0),
                            'unite': p.prestation.unite, 'statut': l.statut.nom if l.statut else None,
                            'statut_couleur': l.statut.couleur if l.statut else None,
                            'note_rendement': r, 'note_qualite': q})
        return Response({
            'employe': {'id': employe.id, 'identifiant': employe.identifiant, 'nom_affiche': employe.nom_affiche},
            'note_rendement': resume['note_rendement'] if resume else None, 'note_qualite': resume['note_qualite'] if resume else None,
            'heures': resume['heures'] if resume else 0, 'affaires': resume['affaires'] if resume else [],
            'prestations': [{'prestation': g['prestation'], 'unite': g['unite'], 'nb_lignes': g['nb_lignes'], 'quantite': g['quantite'],
                             'note_rendement': _moyenne(g['r']), 'note_qualite': _moyenne(g['q']),
                             'nb_notes_rendement': len(g['r']), 'nb_notes_qualite': len(g['q'])} for g in par_prestation.values()],
            'lignes': details,
        })


def detail_controleur(request, employe, parametres):
    """Le détail d'un Contrôleur : par affaire, puis chaque ligne (Temps Estimatif Contrôle, Temps de contrôle, note)."""
    from gsheets.serializers import LigneSerializer
    from gsheets.services import estimatif_controle
    from gsheets.models import ParametresTempsEstimatif
    calcul, _ = calculer_controleurs(request.user, parametres, request=request)
    resume = calcul[0] if calcul else None
    lignes, _ = lignes_visibles(request.user, parametres)
    serializer = LigneSerializer(context={'request': request})
    reglages = ParametresTempsEstimatif.actuels()
    details = []
    for l in sorted(lignes, key=lambda x: (_nom_affaire(x.description.projet.affaire), x.description.projet.prestation.nom,
                                           x.description.projet.nom, x.numero)):
        p = l.description.projet
        estime = estimatif_controle(l.temps_prod, reglages)
        details.append({'feuille_id': l.feuille_id, 'feuille': l.feuille.nom, 'numero': l.numero, 'affaire': _nom_affaire(p.affaire),
                        'prestation': p.prestation.nom, 'projet': p.nom, 'description': l.description.nom,
                        'quantite': float(l.description.quantite or 0), 'unite': p.prestation.unite,
                        'statut': l.statut.nom if l.statut else None, 'statut_couleur': l.statut.couleur if l.statut else None,
                        'temps_estimatif_controle': float(estime) if estime is not None else None,
                        'temps_controle': float(l.temps_controle) if l.temps_controle is not None else None,
                        'note_rendement': _nombre(serializer.get_note_controle(l)), 'note_qualite': None})
    return {'employe': {'id': employe.id, 'identifiant': employe.identifiant, 'nom_affiche': employe.nom_affiche}, 'role': 'controleur',
            'note_rendement': resume['note_rendement'] if resume else None, 'note_qualite': None,
            'heures': resume['heures'] if resume else 0, 'affaires': resume['affaires'] if resume else [], 'prestations': [],
            'lignes': details}


class ExportNotesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'exporter')
        lignes, _ = lignes_tableau(request.user, request.query_params, 'exporter', request)
        if est_controleur(request.query_params):
            colonnes = [{'cle': c, 'libelle': l, 'nombre': n} for c, l, n in (
                ('employe', 'Contrôleur', False), ('nb_affaires', 'Affaires', True), ('nb_prestations', 'Prestations', True),
                ('heures', 'Temps de contrôle (h)', True), ('note_rendement', 'Note de rendement moyenne (contrôle)', True),
                ('nb_notes', 'Lignes notées', True))]
            return reponse_excel('Notes des contrôleurs', colonnes, [{**l, 'employe': l['employe']['identifiant']} for l in lignes])
        colonnes = [{'cle': c, 'libelle': l} for c, l in (
            ('employe', 'Employé'), ('nb_affaires', 'Affaires'), ('nb_prestations', 'Prestations'), ('heures', 'Temps (h)'),
            ('note_rendement', 'Note de rendement moyenne (pondérée)'), ('note_qualite', 'Note de qualité moyenne (pondérée)'),
            ('detail', 'Détail par affaire (part du temps : rendement / qualité)'))]
        donnees = [{**l, 'employe': l['employe']['identifiant'],
                    'detail': ' ; '.join(f"{a['affaire']['nom']} {a['part']} % : {a['note_rendement'] if a['note_rendement'] is not None else 0} / "
                                         f"{a['note_qualite'] if a['note_qualite'] is not None else 0}" for a in l['affaires'])}
                   for l in lignes]
        return reponse_excel('Notes', colonnes, donnees)
