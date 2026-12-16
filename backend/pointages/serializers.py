# backend/pointages/serializers.py
from datetime import date as Date

from django.db import transaction
from rest_framework import serializers

from marches.models import Projet, Description, Tache
from utilisateurs.serializers import EmployeResumeSerializer

from .models import Pointage
from .services import (affaires_pointables, ajouter_commentaire, apres_modification, descriptions_pointables, enregistrer_parts,
                       fragment_commentaire, infos_pour_retrait, retirer_de_la_feuille, verifier_chevauchement,
                       verifier_descriptions)


def texte_decimal(valeur):
    return None if valeur is None else str(valeur)


class TacheResumeSerializer(serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Tache
        fields = ['id', 'nom', 'type', 'type_libelle', 'plusieurs_descriptions', 'temps_projet', 'sans_description']


from gsheets.services import nombre_texte  # noqa: E402  (réexporté)


class PointageSerializer(serializers.ModelSerializer):
    """
    Écriture : {"date", "heure_debut", "heure_fin", "tache", "descriptions": [id, ...], "commentaire"}
    Plusieurs descriptions : tâche « Plusieurs descriptions », même projet, temps au prorata des quantités.
    """
    employe_details = EmployeResumeSerializer(source='employe', read_only=True)
    tache_details = TacheResumeSerializer(source='tache', read_only=True)
    descriptions = serializers.PrimaryKeyRelatedField(many=True, queryset=Description.objects.all(), write_only=True, required=False)
    # Tâche « Temps du projet » : le projet / la commune est choisi directement, sans description
    projet = serializers.PrimaryKeyRelatedField(queryset=Projet.objects.select_related('affaire'), required=False, allow_null=True)
    parts = serializers.SerializerMethodField()
    marche = serializers.SerializerMethodField()
    # Export Excel : la date au format JJ/MM/AA, et les temps en heures (minutes ÷ 60)
    date_courte = serializers.SerializerMethodField()
    heures_normales = serializers.SerializerMethodField()
    heures_hs = serializers.SerializerMethodField()
    # Type de membre (Permanent / Renfort) de la personne sur l'affaire, à la date du pointage
    type_membre = serializers.SerializerMethodField()
    # {"<id description>": "6500"} : nouvelles quantités (Pointages > Quantité des descriptions), facultatif
    quantites = serializers.DictField(child=serializers.CharField(allow_blank=True), write_only=True, required=False)
    # Lignes de feuille des descriptions pointées, selon le type de tâche : Production -> Statut et Avancement ;
    # Contrôle -> Statut de contrôle (appliqué à toutes les descriptions cochées ; mêmes droits et contrôles que la feuille)
    ligne_statut = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    ligne_avancement = serializers.IntegerField(write_only=True, required=False, allow_null=True, min_value=0, max_value=100)
    ligne_statut_controle = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    # Affaires Report DT : {"<id description>": "12.5"} quantités linéaires (la Quantité en est calculée)
    quantites_lineaires = serializers.DictField(child=serializers.CharField(allow_blank=True), write_only=True, required=False)

    class Meta:
        model = Pointage
        fields = ['id', 'employe', 'employe_details', 'date', 'heure_debut', 'heure_fin', 'pause', 'tache', 'tache_details',
                  'date_courte', 'heures_normales', 'heures_hs', 'type_membre', 'ligne_statut', 'ligne_avancement', 'ligne_statut_controle', 'descriptions', 'projet', 'quantites', 'quantites_lineaires', 'parts', 'marche', 'commentaire', 'minutes_normales', 'minutes_hs', 'modifie_le']
        read_only_fields = ['employe', 'minutes_normales', 'minutes_hs']

    def _parts(self, obj):
        return list(obj.parts.all())

    def get_parts(self, obj):
        return [{
            'description_id': p.description_id, 'description': p.description.nom,
            'quantite': texte_decimal(p.description.quantite), 'part': texte_decimal(p.part),
            'minutes': p.minutes_normales + p.minutes_hs,
            'feuille': p.ligne.feuille.nom if p.ligne else None, 'numero_ligne': p.ligne.numero if p.ligne else None,
        } for p in self._parts(obj)]

    def get_type_membre(self, obj):
        from gsheets.serializers import type_membre_contexte
        projet = obj.projet
        if projet is None:
            parts = self._parts(obj)
            projet = parts[0].description.projet if parts else None
        return type_membre_contexte(self.context, projet.affaire_id if projet else None, obj.employe_id, obj.date)

    def get_heures_normales(self, obj):
        return round((obj.minutes_normales or 0) / 60, 2)

    def get_heures_hs(self, obj):
        return round((obj.minutes_hs or 0) / 60, 2)

    def get_date_courte(self, obj):
        return obj.date.strftime('%d/%m/%y') if obj.date else ''

    def _verrouilles(self):
        """Projets verrouillés (Paramètres > Livrable), calculés une fois par réponse."""
        if '_verrouilles' not in self.context:
            from marches.livrable import projets_verrouilles
            self.context['_verrouilles'] = projets_verrouilles()
        return self.context['_verrouilles']

    def get_marche(self, obj):
        """Colonnes reprises du Marché (une seule description, ou plusieurs du même projet)."""
        parts = self._parts(obj)
        if not parts:
            projet = obj.projet
            if projet is None:
                return {}
            return {   # tâche « Temps du projet » : pas de description
                'affaire_id': projet.affaire_id, 'prestation_id': projet.prestation_id, 'projet_id': projet.id, 'description_ids': [],
                'num_affaire': projet.affaire.num_affaire, 'nom_affaire': projet.affaire.nom, 'prestation': projet.prestation.nom,
                'projet': projet.nom, 'description': '', 'quantite': None, 'unite': projet.prestation.unite,
                'verrouille': projet.pk in self._verrouilles(), 'sans_description': True,
            }
        projet = parts[0].description.projet
        quantites = [p.description.quantite for p in parts]
        feuilles = sorted({p.ligne.feuille.nom for p in parts if p.ligne})
        return {
            'affaire_id': projet.affaire_id, 'prestation_id': projet.prestation_id, 'projet_id': projet.id,
            'description_ids': [p.description_id for p in parts],
            'num_affaire': projet.affaire.num_affaire, 'nom_affaire': projet.affaire.nom,
            'prestation': projet.prestation.nom, 'projet': projet.nom,
            'description': ', '.join(p.description.nom for p in parts),
            'quantite': texte_decimal(sum(quantites)) if all(q is not None for q in quantites) else None,
            'unite': projet.prestation.unite,
            'verrouille': projet.pk in self._verrouilles(),
            'feuille': ', '.join(feuilles) or None,
        }

    def _moi(self):
        """La personne pointée : soi-même, ou celle choisie par un administrateur à l'import (context['employe'])."""
        return self.context.get('employe') or getattr(self.context['request'].user, 'employe', None)

    def validate(self, donnees):
        instance = self.instance
        valeur = lambda champ: donnees.get(champ, getattr(instance, champ, None))
        debut, fin, jour, tache = valeur('heure_debut'), valeur('heure_fin'), valeur('date'), valeur('tache')
        if debut and fin and fin <= debut:
            raise serializers.ValidationError({'heure_fin': "L'heure de fin doit être après l'heure de début."})
        moi = self._moi()
        if moi is None:
            raise serializers.ValidationError('Votre compte n’est relié à aucune fiche employé.')
        if tache is not None and tache.sans_description:
            # Tâche « Sans description au pointage » : un projet / une commune, aucune description
            # (son temps ne s'ajoute au projet que si la tâche a aussi « Temps du projet »)
            projet = donnees.get('projet') if 'projet' in donnees else getattr(instance, 'projet', None)
            if projet is None and donnees.get('descriptions'):
                projet = donnees['descriptions'][0].projet   # anciens écrans / imports : projet de la description, ignorée ensuite
            if projet is None:
                raise serializers.ValidationError({'projet': 'Choisissez le projet / la commune.'})
            if not projet.affaire.actif or not affaires_pointables(moi).filter(pk=projet.affaire_id).exists():
                raise serializers.ValidationError({'projet': "Ce projet n'appartient pas à une de vos affaires en cours."})
            donnees['descriptions'] = []
            donnees['projet'] = projet
        elif 'descriptions' in donnees or 'tache' in donnees or instance is None:
            descriptions = donnees.get('descriptions') if 'descriptions' in donnees else \
                ([p.description for p in instance.parts.select_related('description')] if instance else [])
            descriptions = list(dict.fromkeys(descriptions))   # sans doublon, dans l'ordre choisi
            autorisees = set(descriptions_pointables(moi).filter(pk__in=[d.pk for d in descriptions]).values_list('pk', flat=True))
            if len(autorisees) != len(descriptions):
                raise serializers.ValidationError({'descriptions': "Une description n'appartient pas à une de vos affaires en cours."})
            verifier_descriptions(descriptions, tache)
            donnees['descriptions'] = descriptions
            donnees['projet'] = descriptions[0].projet
        # Paramètres > Livrable : pas de pointage sur un projet entièrement livré (ni avant, ni après la modification)
        from marches.livrable import verifier_non_verrouille
        projets = {d.projet for d in (donnees.get('descriptions') or [])} | ({donnees['projet']} if donnees.get('projet') else set())
        if instance is not None:
            projets |= {part.description.projet for part in instance.parts.select_related('description__projet')}
            projets |= {instance.projet} if instance.projet_id else set()
        verifier_non_verrouille(projets)
        from marches.livrable import verifier_descriptions_non_bloquees, verifier_projets_non_bloques
        descriptions_concernees = list(donnees.get('descriptions') or []) + (
            [part.description for part in instance.parts.select_related('description')] if instance else [])
        verifier_descriptions_non_bloquees(descriptions_concernees, moi)
        if not descriptions_concernees:   # pointage sans description, rattaché au projet
            verifier_projets_non_bloques({donnees.get('projet') or getattr(instance, 'projet', None)} - {None}, moi)
        verifier_chevauchement(moi, jour, debut, fin, sauf=getattr(instance, 'pk', None))
        if valeur('pause'):
            # Une seule pause par jour
            autre = Pointage.objects.filter(employe=moi, date=jour, pause=True).exclude(pk=getattr(instance, 'pk', None)).first()
            if autre:
                raise serializers.ValidationError({'pause': (
                    f"La pause est déjà cochée sur le pointage {autre.heure_debut:%H:%M}–{autre.heure_fin:%H:%M} de ce jour.")})
            if debut and fin and (fin.hour * 60 + fin.minute) - (debut.hour * 60 + debut.minute) <= 60:
                raise serializers.ValidationError({'pause': 'La pause d’une heure ne peut pas être retirée d’un pointage d’une heure ou moins.'})
        return donnees

    def _ajouter_commentaires(self, pointage):
        """Ajoute le commentaire du pointage dans les feuilles et retient le texte ajouté."""
        fragment = fragment_commentaire(pointage.employe, pointage.date, pointage.commentaire)
        for part in pointage.parts.select_related('ligne'):
            ajouter_commentaire(part.ligne, pointage.tache.type, pointage.employe, fragment)
        if pointage.fragment_commentaire != fragment:
            pointage.fragment_commentaire = fragment
            pointage.save(update_fields=['fragment_commentaire'])

    @staticmethod
    def _extraire_ligne(donnees):
        """Les champs de ligne de feuille envoyés (absents = inchangés ; null = vider)."""
        return {champ: donnees.pop(f'ligne_{champ}') for champ in ('statut', 'avancement', 'statut_controle') if f'ligne_{champ}' in donnees}

    def _appliquer_ligne(self, pointage, changements):
        """
        Applique Statut / Avancement (tâche Production) ou Statut de contrôle (tâche Contrôle) aux lignes de feuille des
        descriptions pointées, avec les mêmes droits et contrôles que la saisie dans la feuille (verrou Livré, passage
        au statut « Livré », historique). Reprise et Autre : rien. Une erreur annule tout le pointage.
        """
        permis = {'PRODUCTION': ('statut', 'avancement'), 'CONTROLE': ('statut_controle',)}.get(pointage.tache.type, ())
        champs = {c: v for c, v in changements.items() if c in permis}
        if not champs:
            return
        from gsheets.models import LigneFeuille
        from gsheets.serializers import LigneSerializer
        descriptions = list(pointage.parts.values_list('description_id', flat=True))
        for ligne in LigneFeuille.objects.filter(description_id__in=descriptions).select_related('feuille', 'description__projet'):
            serializer = LigneSerializer(ligne, data=champs, partial=True, context=self.context)
            if not serializer.is_valid():
                detail = serializer.errors
                texte = next(iter(detail.values())) if isinstance(detail, dict) and detail else detail
                texte = texte[0] if isinstance(texte, list) and texte else texte
                raise serializers.ValidationError({'ligne': f'« {ligne.feuille.nom} », ligne {ligne.numero} : {texte}'})
            serializer.save()

    def _appliquer_quantites(self, quantites, quantites_lineaires, descriptions):
        """
        Nouvelles quantités des descriptions choisies, enregistrées avant le partage du temps (au prorata des quantités).
        Affaires Report DT : on saisit la quantité linéaire, et les Quantités du projet sont recalculées.
        Droit : Pointages > Quantité des descriptions (Modifier) sur l'affaire. Historique dans chaque feuille concernée.
        """
        if not quantites and not quantites_lineaires:
            return
        from autorisations.droits import peut_sur
        from gsheets.services import historiser_quantite
        from marches.report_dt import arrondir, recalculer
        request = self.context['request']
        auteur = getattr(request.user, 'employe', None)
        choisies = {str(d.pk): d for d in descriptions}

        def description_de(identifiant):
            description = choisies.get(str(identifiant))
            if description is None:
                raise serializers.ValidationError({'quantites': 'Une quantité ne correspond à aucune description choisie.'})
            if not peut_sur(request.user, 'pointages_quantite', 'modifier', description.projet.affaire):
                raise serializers.ValidationError({'quantites': f'Vous n’avez pas le droit de modifier la quantité de « {description.nom} ».'})
            return description

        def valeur(texte):
            try:
                return arrondir(texte)
            except ValueError as e:
                raise serializers.ValidationError({'quantites': str(e)})

        projets = {}
        for identifiant, texte in (quantites_lineaires or {}).items():
            description = description_de(identifiant)
            nouvelle = valeur(texte)
            if not description.projet.affaire.report_dt:
                raise serializers.ValidationError({'quantites': f'« {description.nom} » n’est pas dans une affaire Report DT.'})
            if nouvelle != description.quantite_lineaire:
                historiser_quantite(description, description.quantite_lineaire, nouvelle, auteur,
                                    libelle='Quantité linéaire (ML)', champ='quantite_lineaire')
                description.quantite_lineaire = nouvelle
                description.save(update_fields=['quantite_lineaire'])
                projets[description.projet_id] = description.projet
        for identifiant, texte in (quantites or {}).items():
            description = description_de(identifiant)
            nouvelle = valeur(texte)
            if description.projet.affaire.report_dt or nouvelle == description.quantite:
                continue   # Report DT : la Quantité est calculée, jamais saisie
            historiser_quantite(description, description.quantite, nouvelle, auteur)
            description.quantite = nouvelle
            description.save(update_fields=['quantite'])
        for projet in projets.values():
            for d in recalculer(projet, auteur):
                if str(d.pk) in choisies:
                    choisies[str(d.pk)].quantite = d.quantite   # le partage du temps utilise la nouvelle Quantité

    @transaction.atomic
    def create(self, donnees):
        moi = self._moi()
        descriptions = donnees.pop('descriptions', [])
        changements_ligne = self._extraire_ligne(donnees)   # avant la création : ce ne sont pas des champs du pointage
        self._appliquer_quantites(donnees.pop('quantites', None), donnees.pop('quantites_lineaires', None), descriptions)
        pointage = Pointage.objects.create(employe=moi, **donnees)
        lignes = enregistrer_parts(pointage, descriptions)
        self._ajouter_commentaires(pointage)
        apres_modification([(moi.pk, pointage.date)], lignes)
        self._appliquer_ligne(pointage, changements_ligne)
        return self._relire(pointage)

    @transaction.atomic
    def update(self, pointage, donnees):
        date_avant = pointage.date
        avant = infos_pour_retrait(pointage)
        descriptions = donnees.pop('descriptions', None)
        changements_ligne = self._extraire_ligne(donnees)
        self._appliquer_quantites(donnees.pop('quantites', None), donnees.pop('quantites_lineaires', None),
                                  descriptions if descriptions is not None else [p.description for p in pointage.parts.select_related('description__projet__affaire')])
        pointage = super().update(pointage, donnees)
        lignes = set(avant[2])
        if descriptions is not None:
            lignes |= enregistrer_parts(pointage, descriptions)
        # L'ancien commentaire et l'ancienne place sont retirés, puis la version à jour est remise
        pointage.fragment_commentaire = ''
        pointage.save(update_fields=['fragment_commentaire'])
        retirer_de_la_feuille(avant, pointage.employe)
        self._ajouter_commentaires(pointage)
        apres_modification([(pointage.employe_id, date_avant), (pointage.employe_id, pointage.date)], lignes)
        self._appliquer_ligne(pointage, changements_ligne)
        return self._relire(pointage)

    @staticmethod
    def _relire(pointage):
        return (Pointage.objects.select_related('employe', 'tache')
                .prefetch_related('parts__description__projet__affaire', 'parts__description__projet__prestation',
                                  'parts__ligne__feuille')
                .get(pk=pointage.pk))
