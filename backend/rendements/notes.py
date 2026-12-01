# backend/rendements/notes.py
"""
Rendement > Notes : moyennes des Notes de rendement et de qualité des lignes de feuille, par employé et par affaire
(lignes où la personne est « Employé », lignes notées seulement : même calcul que l'ancien résumé du Profil).

Module « Rendement > Notes » de Paramètres > Autorisation : par défaut chacun ne voit que lui-même ;
voir d'autres personnes (et exporter) selon le périmètre d'un rôle.

  GET notes/?affaires=&prestations=&projets=&employes=    tableau (employé × affaire), listes des filtres, moyennes
  GET notes/detail/?employe=&affaire=&prestations=&projets=   détail : par prestation, puis ligne par ligne
  GET notes/exporter/?…                                    le tableau en Excel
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


def lignes_visibles(user, parametres, action='voir'):
    """Lignes notables des personnes du périmètre, et les listes proposées dans les filtres."""
    personnes = Employe.objects.filter(q_acces()).filter(q_droit(user, MODULE, action))
    lignes = (LigneFeuille.objects.filter(employe__in=personnes, description__isnull=False)
              .select_related('feuille', 'statut', 'employe', 'description__projet__affaire', 'description__projet__prestation',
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
        options['employes'][l.employe_id] = l.employe.identifiant
    retenues = [l for l in toutes
                if (not affaires or l.description.projet.affaire_id in affaires)
                and (not prestations or l.description.projet.prestation_id in prestations)
                and (not projets or l.description.projet_id in projets)
                and (not employes or l.employe_id in employes)]
    return retenues, {
        'affaires': sorted([{'id': k, 'nom': v} for k, v in options['affaires'].items()], key=lambda x: x['nom']),
        'prestations': sorted([{'id': k, 'nom': v} for k, v in options['prestations'].items()], key=lambda x: x['nom']),
        'projets': sorted([{'id': k, 'nom': n, 'detail': d} for k, (n, d) in options['projets'].items()], key=lambda x: (x['nom'], x['detail'])),
        'employes': sorted([{'id': k, 'nom': v} for k, v in options['employes'].items()], key=lambda x: x['nom']),
    }


def _notes(ligne, serializer):
    return _nombre(serializer.get_note_rendement(ligne)), _nombre(serializer.get_note_qualite(ligne))


def tableau(user, parametres, action='voir', request=None):
    from gsheets.serializers import LigneSerializer
    serializer = LigneSerializer(context={'request': request})
    lignes, options = lignes_visibles(user, parametres, action)
    groupes, toutes_r, toutes_q = {}, [], []
    for l in lignes:
        affaire = l.description.projet.affaire
        g = groupes.setdefault((l.employe_id, affaire.id), {
            'employe': {'id': l.employe_id, 'identifiant': l.employe.identifiant, 'nom_affiche': l.employe.nom_affiche,
                        'code_barre': l.employe.code_barre},
            'affaire': {'id': affaire.id, 'nom': _nom_affaire(affaire)}, 'nb_lignes': 0, 'r': [], 'q': []})
        g['nb_lignes'] += 1
        r, q = _notes(l, serializer)
        if r is not None:
            g['r'].append(r)
            toutes_r.append(r)
        if q is not None:
            g['q'].append(q)
            toutes_q.append(q)
    lignes_tableau = sorted([{
        'employe': g['employe'], 'affaire': g['affaire'], 'nb_lignes': g['nb_lignes'],
        'note_rendement': _moyenne(g['r']), 'note_qualite': _moyenne(g['q']),
        'nb_notes_rendement': len(g['r']), 'nb_notes_qualite': len(g['q']),
    } for g in groupes.values()], key=lambda x: (x['employe']['identifiant'], x['affaire']['nom']))
    return {
        'lignes': lignes_tableau, 'options': options,
        'moyennes': {'note_rendement': _moyenne(toutes_r), 'note_qualite': _moyenne(toutes_q),
                     'nb_notes_rendement': len(toutes_r), 'nb_notes_qualite': len(toutes_q), 'nb_lignes': len(lignes)},
    }


class NotesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'voir')
        return Response(tableau(request.user, request.query_params, request=request))


class DetailNotesView(APIView):
    """Le détail d'un employé pour une affaire : moyennes par prestation, puis chaque ligne de feuille."""

    def get(self, request):
        from gsheets.serializers import LigneSerializer
        verifier(request.user, MODULE, 'voir')
        employe = Employe.objects.filter(pk=request.query_params.get('employe') or 0).first()
        if employe is None:
            return Response({'detail': 'Personne introuvable.'}, status=404)
        verifier(request.user, MODULE, 'voir', employe)
        parametres = {**request.query_params.dict(), 'employes': str(employe.pk), 'affaires': request.query_params.get('affaire', '')}
        lignes, _ = lignes_visibles(request.user, parametres)
        serializer = LigneSerializer(context={'request': request})
        par_prestation, details = {}, []
        for l in sorted(lignes, key=lambda x: (x.description.projet.prestation.nom, x.description.projet.nom, x.numero)):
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
            details.append({'feuille_id': l.feuille_id, 'feuille': l.feuille.nom, 'numero': l.numero, 'prestation': p.prestation.nom,
                            'projet': p.nom, 'description': l.description.nom, 'quantite': float(l.description.quantite or 0),
                            'unite': p.prestation.unite, 'statut': l.statut.nom if l.statut else None,
                            'statut_couleur': l.statut.couleur if l.statut else None,
                            'note_rendement': r, 'note_qualite': q})
        return Response({
            'employe': {'id': employe.id, 'identifiant': employe.identifiant, 'nom_affiche': employe.nom_affiche},
            'prestations': [{'prestation': g['prestation'], 'unite': g['unite'], 'nb_lignes': g['nb_lignes'], 'quantite': g['quantite'],
                             'note_rendement': _moyenne(g['r']), 'note_qualite': _moyenne(g['q']),
                             'nb_notes_rendement': len(g['r']), 'nb_notes_qualite': len(g['q'])} for g in par_prestation.values()],
            'lignes': details,
        })


class ExportNotesView(APIView):
    def get(self, request):
        verifier(request.user, MODULE, 'exporter')
        donnees = tableau(request.user, request.query_params, 'exporter', request)
        colonnes = [{'cle': c, 'libelle': l} for c, l in (
            ('employe', 'Employé'), ('affaire', 'Affaire'), ('nb_lignes', 'Lignes'),
            ('note_rendement', 'Note de rendement moyenne'), ('nb_notes_rendement', 'Lignes notées (rendement)'),
            ('note_qualite', 'Note de qualité moyenne'), ('nb_notes_qualite', 'Lignes notées (qualité)'))]
        lignes = [{**l, 'employe': l['employe']['identifiant'], 'affaire': l['affaire']['nom']} for l in donnees['lignes']]
        return reponse_excel('Notes', colonnes, lignes)
