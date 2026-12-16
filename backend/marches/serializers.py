# backend/marches/serializers.py
from decimal import Decimal, InvalidOperation

from django.db import transaction
from rest_framework import serializers

from autorisations.acces import q_visible
from utilisateurs.models import Employe
from utilisateurs.serializers import EmployeResumeSerializer

from .models import DonneeTableauLivraison, Affaire, Description, Prestation, Projet, RendementObjectif, Statut, Tache
from .suivi import SuiviMixin


class AuteurMixin(serializers.Serializer):
    cree_par_details = EmployeResumeSerializer(source='cree_par', read_only=True)


# ------------------------------------------------------------------
# Catalogues
# ------------------------------------------------------------------
class RendementSerializer(serializers.ModelSerializer):
    class Meta:
        model = RendementObjectif
        fields = ['id', 'valeur']


class PrestationSerializer(SuiviMixin, AuteurMixin, serializers.ModelSerializer):
    # Le tableau Livraison SharePoint de la prestation (aussi modifiable dans Tableau Livraison > Type de paiement)
    tableau_sharepoint = serializers.ChoiceField(choices=Prestation.TABLEAUX_SHAREPOINT, allow_blank=True, allow_null=True, required=False)

    def validate_tableau_sharepoint(self, valeur):
        return valeur or ''
    niveau_suivi = 'prestation'   # dans l'affaire de ?affaire=
    # Lecture : [{"id": 3, "valeur": "120.00"}, ...]  ·  Écriture : [120, 80.5]
    rendements = RendementSerializer(many=True, read_only=True)
    statut = serializers.SerializerMethodField()
    valeurs_rendement = serializers.ListField(child=serializers.CharField(), write_only=True, required=False)
    temps = serializers.SerializerMethodField()
    cochee = serializers.BooleanField(read_only=True, required=False)   # quand ?affaire= est fourni
    nb_projets = serializers.IntegerField(read_only=True, required=False)
    # Temps d'une tâche choisie dans la page (?tache=<id>)
    temps_tache = serializers.SerializerMethodField()

    class Meta:
        model = Prestation
        fields = ['id', 'nom', 'unite', 'tableau_sharepoint', 'rendements', 'valeurs_rendement', 'temps', 'temps_tache', 'statut', 'cochee', 'nb_projets',
                  'type_rendement', 'quantite_min', 'rendement_min', 'quantite_max', 'rendement_max', 'ajuster_difficulte',
                  'cree_par_details', 'cree_le']

    def get_temps(self, obj):
        return super().get_temps(obj) if self._affaire_suivi() else None   # sans affaire : pas de sens

    def get_temps_tache(self, obj):
        return super().get_temps_tache(obj) if self._affaire_suivi() else None

    def get_statut(self, obj):
        return self.get_statut_suivi(obj) if self._affaire_suivi() else None

    def validate_valeurs_rendement(self, valeurs):
        nombres = []
        for v in valeurs:
            try:
                nombre = Decimal(str(v).replace(',', '.').strip())
            except InvalidOperation:
                raise serializers.ValidationError(f"« {v} » n'est pas un nombre.")
            if nombre <= 0:
                raise serializers.ValidationError('Les rendements doivent être supérieurs à 0.')
            if nombre not in nombres:
                nombres.append(nombre)
        if not nombres:
            raise serializers.ValidationError('Indiquez au moins un rendement objectif par jour.')
        return nombres

    def validate(self, donnees):
        valeur = lambda champ: donnees.get(champ, getattr(self.instance, champ, None))
        if valeur('type_rendement') == 'INTERVALLE':
            # À intervalle : Q min -> R min, Q max -> R max (le Rendement Objectif des projets en est calculé)
            manquants = [c for c in ('quantite_min', 'rendement_min', 'quantite_max', 'rendement_max') if valeur(c) is None]
            if manquants:
                raise serializers.ValidationError({manquants[0]: 'Prestation « À intervalle » : renseignez Quantité min et max, '
                                                                 'Rendement Objectif min et max.'})
            if valeur('quantite_max') <= valeur('quantite_min'):
                raise serializers.ValidationError({'quantite_max': 'La Quantité max doit être supérieure à la Quantité min.'})
            return donnees
        if self.instance is None and 'valeurs_rendement' not in donnees:
            raise serializers.ValidationError({'valeurs_rendement': 'Indiquez au moins un rendement objectif par jour.'})
        return donnees

    def _enregistrer_rendements(self, prestation, valeurs):
        actuels = {r.valeur: r for r in prestation.rendements.all()}
        for valeur, rendement in actuels.items():
            if valeur not in valeurs:
                if rendement.projets.exists():
                    raise serializers.ValidationError({'valeurs_rendement': [
                        f"Le rendement {valeur.normalize():f} est utilisé par un projet : il ne peut pas être retiré."]})
                rendement.delete()
        for position, valeur in enumerate(valeurs, start=1):
            rendement = actuels.get(valeur) or RendementObjectif(prestation=prestation, valeur=valeur)
            rendement.ordre = position
            rendement.save()

    @transaction.atomic
    def create(self, donnees):
        valeurs = donnees.pop('valeurs_rendement', [])   # À intervalle : aucune valeur à choisir
        prestation = super().create(donnees)
        self._enregistrer_rendements(prestation, valeurs)
        return prestation

    @transaction.atomic
    def update(self, instance, donnees):
        valeurs = donnees.pop('valeurs_rendement', None)
        prestation = super().update(instance, donnees)
        if valeurs is not None:
            self._enregistrer_rendements(prestation, valeurs)
        return prestation


class TacheSerializer(AuteurMixin, serializers.ModelSerializer):
    type_libelle = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = Tache
        fields = ['id', 'nom', 'type', 'type_libelle', 'plusieurs_descriptions', 'temps_projet', 'sans_description', 'cree_par_details', 'cree_le']


class StatutSerializer(AuteurMixin, serializers.ModelSerializer):
    class Meta:
        model = Statut
        fields = ['id', 'nom', 'couleur', 'par_defaut', 'prioritaire_pointage', 'active_note_rendement',
                  'avancement_complet', 'en_train_de_faire', 'ignorer_sans_quantite', 'cree_par_details', 'cree_le']

    def validate_couleur(self, valeur):
        return valeur.upper()


# ------------------------------------------------------------------
# Affaires et projets
# ------------------------------------------------------------------
class PersonnesField(serializers.PrimaryKeyRelatedField):
    """Liste d'employés, choisis parmi les personnes visibles (règles d'accès au site)."""

    def get_queryset(self):
        return Employe.objects.filter(q_visible())


class AffaireSerializer(SuiviMixin, AuteurMixin, serializers.ModelSerializer):
    # Agence (Tableau Livraison > Données), reprise dans les tableaux Livraison SharePoint
    agence = serializers.PrimaryKeyRelatedField(queryset=DonneeTableauLivraison.objects.filter(categorie='AGENCE'),
                                                allow_null=True, required=False)
    agence_nom = serializers.SerializerMethodField()

    def get_agence_nom(self, obj):
        return obj.agence.valeur if obj.agence_id else ''
    niveau_suivi = 'affaire'
    responsables = PersonnesField(many=True, allow_empty=False)
    # Tous les membres (lecture ; en écriture, pour les imports) ; à l'écran : permanents et renforts séparés
    membres = PersonnesField(many=True, required=False, allow_empty=False)
    membres_permanents = PersonnesField(many=True, required=False, write_only=True)
    membres_renfort = PersonnesField(many=True, required=False)
    membres_renfort_details = EmployeResumeSerializer(source='membres_renfort', many=True, read_only=True)
    membres_permanents_details = serializers.SerializerMethodField()
    responsables_details = EmployeResumeSerializer(source='responsables', many=True, read_only=True)
    membres_details = EmployeResumeSerializer(source='membres', many=True, read_only=True)
    nb_prestations = serializers.IntegerField(read_only=True, required=False)
    temps = serializers.SerializerMethodField()
    statut = serializers.SerializerMethodField()
    # RESPONSABLE | MEMBRE | null : rôle de la personne connectée dans l'affaire
    mon_role = serializers.SerializerMethodField()
    # Temps d'une tâche choisie dans la page (?tache=<id>)
    temps_tache = serializers.SerializerMethodField()

    class Meta:
        model = Affaire
        fields = ['id', 'num_affaire', 'nom', 'temps', 'temps_tache', 'statut', 'responsables', 'responsables_details',
                  'membres', 'membres_details', 'membres_permanents', 'membres_permanents_details', 'membres_renfort',
                  'membres_renfort_details', 'nb_prestations', 'mon_role', 'actif', 'cree_par_details',
                  'cree_le', 'modifie_le', 'pointage_seul', 'report_dt', 'agence', 'agence_nom']
        extra_kwargs = {'actif': {'read_only': True}}

    def get_statut(self, obj):
        return self.get_statut_suivi(obj)

    def get_mon_role(self, obj):
        request = self.context.get('request')
        moi = getattr(getattr(request, 'user', None), 'employe', None)
        if moi is None:
            return None
        if any(p.pk == moi.pk for p in obj.responsables.all()):   # listes déjà préchargées
            return 'RESPONSABLE'
        if any(p.pk == moi.pk for p in obj.membres.all()):
            return 'MEMBRE'
        return None

    def to_representation(self, obj):
        donnees = super().to_representation(obj)
        renforts = set(donnees.get('membres_renfort') or [])
        donnees['membres_permanents'] = [pk for pk in donnees.get('membres') or [] if pk not in renforts]
        return donnees

    def get_membres_permanents_details(self, obj):
        renforts = {e.pk for e in obj.membres_renfort.all()}
        return EmployeResumeSerializer([e for e in obj.membres.all() if e.pk not in renforts], many=True).data

    def validate(self, donnees):
        donnees = super().validate(donnees)
        if 'membres_permanents' in donnees or 'membres_renfort' in donnees:
            # Écran : membres = permanents + renforts (une personne ne peut pas être les deux)
            renforts = list(dict.fromkeys(donnees.get('membres_renfort', [])))
            permanents = [p for p in dict.fromkeys(donnees.pop('membres_permanents', [])) if p not in renforts]
            donnees['membres'] = permanents + renforts
            donnees['membres_renfort'] = renforts
        elif 'membres' in donnees and self.instance is not None:
            # Imports (seulement « membres ») : les renforts existants restent renforts
            donnees['membres_renfort'] = [e for e in self.instance.membres_renfort.all() if e in donnees['membres']]
        if 'membres' in donnees and not donnees['membres']:
            raise serializers.ValidationError({'membres_permanents': 'Ajoutez au moins un membre.'})
        if self.instance is None and 'membres' not in donnees:
            raise serializers.ValidationError({'membres_permanents': 'Ajoutez au moins un membre.'})
        return donnees

    def _enregistrer_membres(self, affaire, avant):
        from .membres import enregistrer_changements, types_actuels
        requete = self.context.get('request')
        enregistrer_changements(affaire, avant, types_actuels(affaire), getattr(getattr(requete, 'user', None), 'employe', None))

    def create(self, donnees):
        affaire = super().create(donnees)
        self._enregistrer_membres(affaire, {})
        return affaire

    def update(self, affaire, donnees):
        from .membres import types_actuels
        avant = types_actuels(affaire)
        affaire = super().update(affaire, donnees)
        self._enregistrer_membres(affaire, avant)
        return affaire

    def validate_num_affaire(self, valeur):
        return (valeur or '').strip()   # facultatif, et plusieurs affaires peuvent avoir le même n°


class DecimalArrondi(serializers.Field):
    """Nombre arrondi automatiquement à 2 décimales (« 12,345 » -> 12.35) ; vide -> null."""

    def to_internal_value(self, donnee):
        from .report_dt import arrondir
        try:
            return arrondir(donnee)
        except ValueError as e:
            raise serializers.ValidationError(str(e))

    def to_representation(self, valeur):
        return None if valeur is None else str(valeur)


def _auteur(serializer):
    requete = serializer.context.get('request')
    return getattr(getattr(requete, 'user', None), 'employe', None)


class ProjetSerializer(SuiviMixin, AuteurMixin, serializers.ModelSerializer):
    niveau_suivi = 'projet'
    # Rendement Objectif du projet : choisi (Normale) ou calculé d'après la quantité (À intervalle)
    rendement_valeur = serializers.DecimalField(source='rendement_objectif', max_digits=12, decimal_places=2, read_only=True)
    hors_intervalle = serializers.BooleanField(read_only=True)
    unite = serializers.CharField(source='prestation.unite', read_only=True)
    prestation_nom = serializers.CharField(source='prestation.nom', read_only=True)
    nb_descriptions = serializers.IntegerField(read_only=True, required=False)
    temps = serializers.SerializerMethodField()
    statut = serializers.SerializerMethodField()
    # Temps d'une tâche choisie dans la page (?tache=<id>)
    temps_tache = serializers.SerializerMethodField()
    # Report DT : surface saisie, linéaire total calculé (somme des quantités linéaires)
    surface_m2 = DecimalArrondi(required=False, allow_null=True)
    lineaire_total = serializers.SerializerMethodField()
    report_dt = serializers.BooleanField(source='affaire.report_dt', read_only=True)

    bloque_par_nom = serializers.CharField(source='bloque_par.identifiant', read_only=True, default=None)
    class Meta:
        model = Projet
        fields = ['id', 'numero', 'affaire', 'prestation', 'prestation_nom', 'nom', 'quantite', 'unite',
                  'rendement', 'rendement_valeur', 'date_livraison_initiale', 'date_livraison', 'temps', 'temps_tache', 'statut', 'nb_descriptions',
                  'report_dt', 'surface_m2', 'lineaire_total', 'bloque', 'bloque_par_nom', 'hors_intervalle', 'cree_par_details', 'cree_le']
        # La quantité est la somme des quantités des descriptions : jamais saisie directement ;
        # « bloque » se change par l'action bloquer (autorisation « Marchés > Blocage »)
        read_only_fields = ['numero', 'quantite', 'bloque']

    def get_statut(self, obj):
        return self.get_statut_suivi(obj)

    def get_lineaire_total(self, obj):
        from .report_dt import lineaire_total
        return str(lineaire_total(obj)) if obj.affaire.report_dt else None

    def update(self, projet, donnees):
        surface_avant = projet.surface_m2
        projet = super().update(projet, donnees)
        if projet.surface_m2 != surface_avant:
            from .report_dt import recalculer
            recalculer(projet, _auteur(self))   # Report DT : toutes les Quantités du projet suivent la surface
        return projet

    def validate(self, donnees):
        if self.instance is not None:
            # Un projet ne change pas d'affaire ni de prestation
            donnees.pop('affaire', None)
            donnees.pop('prestation', None)
        return donnees

    @transaction.atomic
    def create(self, donnees):
        # Verrou sur l'affaire : deux créations simultanées n'obtiennent pas le même numéro
        Affaire.objects.select_for_update().filter(pk=donnees['affaire'].pk).first()
        return super().create(donnees)


class DescriptionSerializer(SuiviMixin, AuteurMixin, serializers.ModelSerializer):
    niveau_suivi = 'description'
    unite = serializers.CharField(source='projet.prestation.unite', read_only=True)
    temps = serializers.SerializerMethodField()
    statut = serializers.SerializerMethodField()
    # Report DT : quantité linéaire saisie ; la Quantité en est calculée (non modifiable)
    quantite_lineaire = DecimalArrondi(required=False, allow_null=True)
    report_dt = serializers.BooleanField(source='projet.affaire.report_dt', read_only=True)

    bloque_par_nom = serializers.CharField(source='bloque_par.identifiant', read_only=True, default=None)
    class Meta:
        model = Description
        fields = ['id', 'numero', 'projet', 'nom', 'quantite', 'quantite_lineaire', 'report_dt', 'unite', 'temps', 'statut',
                  'bloque', 'bloque_par_nom', 'difficulte', 'coefficient_difficulte', 'cree_par_details', 'cree_le']
        read_only_fields = ['numero', 'bloque', 'coefficient_difficulte']

    def get_statut(self, obj):
        return self.get_statut_suivi(obj)

    def validate_quantite(self, valeur):
        if valeur is not None and valeur < 0:
            raise serializers.ValidationError('La quantité ne peut pas être négative.')
        return valeur

    def validate(self, donnees):
        if self.instance is not None:
            donnees.pop('projet', None)   # une description ne change pas de projet
        projet = donnees.get('projet') or getattr(self.instance, 'projet', None)
        if projet is not None and projet.affaire.report_dt:
            donnees.pop('quantite', None)   # Report DT : la Quantité est calculée
        return donnees

    @transaction.atomic
    def create(self, donnees):
        # Verrou sur le projet : deux créations simultanées n'obtiennent pas le même numéro
        Projet.objects.select_for_update().filter(pk=donnees['projet'].pk).first()
        description = super().create(donnees)
        self._recalculer(description.projet)
        return description

    @transaction.atomic
    def update(self, description, donnees):
        avant = description.quantite_lineaire
        description = super().update(description, donnees)
        if description.quantite_lineaire != avant:
            from gsheets.services import historiser_quantite
            historiser_quantite(description, avant, description.quantite_lineaire, _auteur(self),
                                libelle='Quantité linéaire (ML)', champ='quantite_lineaire')
            self._recalculer(description.projet)
            description.refresh_from_db(fields=['quantite'])
        return description

    def _recalculer(self, projet):
        from .report_dt import recalculer
        recalculer(projet, _auteur(self))
