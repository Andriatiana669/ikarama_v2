# backend/marches/models.py
"""
Marché : configuration des données qui serviront plus tard au Pointage et aux Google Sheets.

  Catalogues communs (saisis une fois) : Prestation (+ ses rendements objectifs), Tâche, Statut.

  Chaîne de travail :
      Affaire ──coche──> Prestations
         └─ pour chaque (Affaire, Prestation) : Projets/Communes
                └─ pour chaque Projet : ses Descriptions (avec quantité)
                   -> la quantité du projet est la somme des quantités de ses descriptions

« Temps » et « Statut » seront calculés plus tard à partir des pointages : aucun champ ici.
"""
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import Q

from ikarama.modeles import Ordonnable
from utilisateurs.models import Employe


class Horodatage(models.Model):
    cree_par = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name='+', verbose_name='créé par')
    cree_le = models.DateTimeField('créé le', auto_now_add=True)
    modifie_le = models.DateTimeField('modifié le', auto_now=True)

    class Meta:
        abstract = True


# ------------------------------------------------------------------
# Catalogues communs
# ------------------------------------------------------------------
class Prestation(Ordonnable, Horodatage):
    nom = models.CharField(max_length=150, unique=True,
                           error_messages={'unique': 'Une prestation porte déjà ce nom.'})
    unite = models.CharField('unité', max_length=50)

    # Tableau Livraison > Type de paiement : comment la prestation est payée
    TYPES_PAIEMENT = [('FIXE', 'Fixe'), ('HORAIRE', 'Horaire'), ('QUANTITE', 'Quantité')]
    type_paiement = models.CharField('type de paiement', max_length=10, choices=TYPES_PAIEMENT, blank=True, default='')
    # Tableau Livraison : le tableau Livraison SharePoint où vont les projets livrés de cette prestation
    TABLEAUX_SHAREPOINT = [('CARTO', 'CARTO'), ('DG', 'DG'), ('GC', 'GC'), ('RH', 'RH')]
    tableau_sharepoint = models.CharField('Livraison SharePoint', max_length=5, choices=TABLEAUX_SHAREPOINT, blank=True, default='')
    # Rendement Objectif : « Normale » (une valeur choisie par projet parmi les rendements de la prestation) ou
    # « À intervalle » (calculé d'après la Quantité du projet : droite passant par (Q min, R min) et (Q max, R max),
    # prolongée au-delà de Q max, ce qui est signalé dans les Contrôles de cohérence)
    NORMALE, INTERVALLE = 'NORMALE', 'INTERVALLE'
    TYPES_RENDEMENT = [(NORMALE, 'Normale'), (INTERVALLE, 'À intervalle')]
    type_rendement = models.CharField('type de prestation', max_length=10, choices=TYPES_RENDEMENT, default=NORMALE)
    quantite_min = models.DecimalField('Quantité min', max_digits=14, decimal_places=2, null=True, blank=True)
    rendement_min = models.DecimalField('Rendement Objectif min', max_digits=12, decimal_places=2, null=True, blank=True)
    quantite_max = models.DecimalField('Quantité max', max_digits=14, decimal_places=2, null=True, blank=True)
    rendement_max = models.DecimalField('Rendement Objectif max', max_digits=12, decimal_places=2, null=True, blank=True)
    # Option « Ajuster selon la difficulté » (combinable avec Normale ou À intervalle) : chaque description a une
    # difficulté de 1 (très facile) à 5 (très difficile), 3 par défaut ; sa quantité est pondérée par le coefficient
    # correspondant dans le Rendement total, la Note de rendement et les graphiques du Rendement (pas le Rendement prod)
    ajuster_difficulte = models.BooleanField('ajuster selon la difficulté', default=False)

    @property
    def a_intervalle(self):
        return self.type_rendement == self.INTERVALLE

    def rendement_pour(self, quantite):
        """À intervalle : R min + (Q − Q min) × (R max − R min) ÷ (Q max − Q min), arrondi au centième (None sans quantité)."""
        from decimal import ROUND_HALF_UP, Decimal
        if quantite is None or None in (self.quantite_min, self.rendement_min, self.quantite_max, self.rendement_max):
            return None
        if self.quantite_max == self.quantite_min:
            return Decimal(self.rendement_max)
        pente = (Decimal(self.rendement_max) - Decimal(self.rendement_min)) / (Decimal(self.quantite_max) - Decimal(self.quantite_min))
        return (Decimal(self.rendement_min) + (Decimal(quantite) - Decimal(self.quantite_min)) * pente).quantize(
            Decimal('0.01'), rounding=ROUND_HALF_UP)   # arrondi classique : 660,685 -> 660,69

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Prestation'
        verbose_name_plural = 'Prestations'

    def clean(self):
        if self.a_intervalle:
            valeurs = (self.quantite_min, self.rendement_min, self.quantite_max, self.rendement_max)
            if None in valeurs:
                raise ValidationError({'quantite_max': 'Prestation « À intervalle » : renseignez Quantité min et max, '
                                                      'Rendement Objectif min et max.'})
            if self.quantite_max <= self.quantite_min:
                raise ValidationError({'quantite_max': 'La Quantité max doit être supérieure à la Quantité min.'})

    def __str__(self):
        return self.nom


class RendementObjectif(Ordonnable):
    """Une des valeurs de « rendement objectif par jour » d'une prestation (Rendement objectif 1, 2, …)."""
    prestation = models.ForeignKey(Prestation, on_delete=models.CASCADE, related_name='rendements')
    valeur = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Rendement objectif par jour'
        verbose_name_plural = 'Rendements objectifs par jour'
        constraints = [models.UniqueConstraint(fields=['prestation', 'valeur'], name='rendement_unique_par_prestation')]

    def portee_ordre(self):
        return RendementObjectif.objects.filter(prestation_id=self.prestation_id)

    def __str__(self):
        return f"{self.valeur.normalize():f} {self.prestation.unite}/j"


class Tache(Ordonnable, Horodatage):
    """
    Tâche proposée au pointage. Son type relie le temps pointé à une colonne des feuilles :
      PRODUCTION -> Employé + Temps de prod
      CONTROLE   -> Contrôleur + Temps de contrôle
      REPRISE    -> Employé reprise + Temps de reprise
      AUTRE      -> temps pointé, mais rien n'est reporté dans la feuille
    """
    TYPES = [
        ('PRODUCTION', 'Production'),
        ('CONTROLE', 'Contrôle'),
        ('REPRISE', 'Reprise'),
        ('AUTRE', 'Autre'),
    ]
    nom = models.CharField(max_length=150, unique=True,
                           error_messages={'unique': 'Une tâche porte déjà ce nom.'})
    type = models.CharField(max_length=12, choices=TYPES, default='AUTRE')
    # Le pointage peut viser plusieurs descriptions d'un même projet (temps partagé au prorata des quantités)
    plusieurs_descriptions = models.BooleanField('plusieurs descriptions', default=False)
    # Son temps s'ajoute au Temps du Projet / Commune (et donc de la prestation et de l'affaire),
    # sans jamais compter deux fois ce qui est déjà dans les temps des feuilles (voir marches/suivi.py)
    temps_projet = models.BooleanField('ajouter au temps du projet', default=False)
    # Pointage sans description : rattaché directement au projet / à la commune (indépendant de « temps du projet »)
    sans_description = models.BooleanField('sans description au pointage', default=False)

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Tâche'
        verbose_name_plural = 'Tâches'

    def __str__(self):
        return self.nom


class Statut(Ordonnable, Horodatage):
    """Statut proposé lors du pointage (ex. En cours, Terminé, Bloqué)."""
    nom = models.CharField(max_length=100, unique=True,
                           error_messages={'unique': 'Un statut porte déjà ce nom.'})
    couleur = models.CharField(
        'couleur de fond', max_length=7, default='#E8EEF6',
        validators=[RegexValidator(r'^#[0-9A-Fa-f]{6}$', 'Couleur attendue au format #RRGGBB.')],
    )
    # Un seul statut par défaut : il est donné aux nouvelles lignes des feuilles
    par_defaut = models.BooleanField('par défaut', default=False)
    # Un seul statut prioritaire : ses affaires sont proposées en premier au pointage
    prioritaire_pointage = models.BooleanField('prioritaire au pointage', default=False)
    # La Note de rendement n'apparaît que si toutes les descriptions du projet ont ce statut
    active_note_rendement = models.BooleanField('active la note de rendement', default=False)
    # Donné automatiquement à une ligne dont l'avancement atteint 100 %
    avancement_complet = models.BooleanField('avancement 100 %', default=False)
    # Planning Projet : les lignes de feuille à ce statut disent ce que la personne « est en train de faire »
    en_train_de_faire = models.BooleanField('en train de faire', default=False)
    # Contrôles de cohérence : les descriptions à ce statut ne sont pas signalées « sans quantité » (plusieurs statuts)
    ignorer_sans_quantite = models.BooleanField('ignorer la description sans quantité', default=False)

    # Chacun de ces rôles n'appartient qu'à un seul statut à la fois
    ROLES_UNIQUES = ('par_defaut', 'prioritaire_pointage', 'active_note_rendement', 'avancement_complet', 'en_train_de_faire')

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Statut'
        verbose_name_plural = 'Statuts'

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        for role in self.ROLES_UNIQUES:
            if getattr(self, role):
                Statut.objects.exclude(pk=self.pk).filter(**{role: True}).update(**{role: False})

    @classmethod
    def defaut(cls):
        return cls.objects.filter(par_defaut=True).first()

    @classmethod
    def prioritaire(cls):
        return cls.objects.filter(prioritaire_pointage=True).first()

    @classmethod
    def pour_note_rendement(cls):
        return cls.objects.filter(active_note_rendement=True).first()

    @classmethod
    def pour_avancement_complet(cls):
        return cls.objects.filter(avancement_complet=True).first()

    @classmethod
    def pour_en_train_de_faire(cls):
        return cls.objects.filter(en_train_de_faire=True).first()


# ------------------------------------------------------------------
# Chaîne Affaire > Prestations > Projets > Descriptions
# ------------------------------------------------------------------
class Affaire(Ordonnable, Horodatage):
    num_affaire = models.CharField("n° d'affaire", max_length=50, blank=True, default='')
    nom = models.CharField("nom de l'affaire", max_length=200)
    # Affaire suivie au pointage seulement (pas de feuille prévue) : les Contrôles de cohérence ne la signalent pas
    pointage_seul = models.BooleanField('pointage seulement (pas de feuille)', default=False)
    # Report DT : Quantité = Quantité linéaire × Surface ÷ Linéaire total (somme des quantités linéaires du projet)
    report_dt = models.BooleanField('report DT', default=False)
    # Agence (liste de Tableau Livraison > Données) : reprise dans les tableaux Livraison SharePoint
    agence = models.ForeignKey('DonneeTableauLivraison', on_delete=models.SET_NULL, null=True, blank=True, related_name='affaires',
                               limit_choices_to={'categorie': 'AGENCE'})
    responsables = models.ManyToManyField(Employe, related_name='affaires_responsable')
    membres = models.ManyToManyField(Employe, related_name='affaires_membre')
    # Parmi les membres : ceux en renfort (les autres sont permanents) ; changements historisés (HistoriqueMembre)
    membres_renfort = models.ManyToManyField(Employe, related_name='affaires_renfort', blank=True)
    prestations = models.ManyToManyField(Prestation, through='AffairePrestation', related_name='affaires')
    actif = models.BooleanField(default=True, help_text='Décoché : affaire archivée')

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Affaire'
        verbose_name_plural = 'Affaires'
        # Le n° d'affaire est facultatif et peut être partagé par plusieurs affaires

    def __str__(self):
        return f"{self.num_affaire} {self.nom}".strip()

    def raisons_non_supprimable(self):
        """Ce qui empêche la suppression définitive (vide = suppression possible)."""
        raisons = []
        nb_prestations = self.liens_prestations.count()
        nb_projets = self.projets.count()
        nb_descriptions = Description.objects.filter(projet__affaire=self).count()
        if nb_prestations:
            raisons.append(f"{nb_prestations} prestation(s) cochée(s)")
        if nb_projets:
            raisons.append(f"{nb_projets} projet(s) / commune(s)")
        if nb_descriptions:
            raisons.append(f"{nb_descriptions} description(s)")
        return raisons


class AffairePrestation(Ordonnable):
    """Une prestation cochée pour une affaire."""
    affaire = models.ForeignKey(Affaire, on_delete=models.CASCADE, related_name='liens_prestations')
    prestation = models.ForeignKey(Prestation, on_delete=models.PROTECT, related_name='liens_affaires')
    cree_le = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['ordre', 'id']
        constraints = [models.UniqueConstraint(fields=['affaire', 'prestation'], name='prestation_unique_par_affaire')]

    def portee_ordre(self):
        return AffairePrestation.objects.filter(affaire_id=self.affaire_id)


class Projet(Ordonnable, Horodatage):
    """Projet / Commune d'une affaire, pour une prestation cochée de cette affaire."""
    affaire = models.ForeignKey(Affaire, on_delete=models.CASCADE, related_name='projets')
    prestation = models.ForeignKey(Prestation, on_delete=models.PROTECT, related_name='projets')
    numero = models.PositiveIntegerField('ID', editable=False,
                                         help_text="Numéro dans l'affaire : 1, 2, 3… (jamais réutilisé)")
    nom = models.CharField('nom du projet / de la commune', max_length=200)
    # Somme des quantités de ses descriptions : calculée automatiquement (voir recalculer_quantite)
    quantite = models.DecimalField('quantité', max_digits=14, decimal_places=2, null=True, blank=True, editable=False)
    # Prestation « Normale » : rendement choisi ; « À intervalle » : vide, calculé d'après la quantité (rendement_objectif)
    rendement = models.ForeignKey(RendementObjectif, on_delete=models.PROTECT, related_name='projets', null=True, blank=True,
                                  verbose_name='rendement objectif par jour')
    # Date prévue au départ (sert partout : Planning, Durée estimatif, feuilles, Livrable…) ; peut rester vide
    date_livraison_initiale = models.DateField('date de livraison initiale', null=True, blank=True)
    # Date de livraison réelle / mise à jour (Tableau Livraison > Livraison SharePoint) ; peut rester vide
    date_livraison = models.DateField('date de livraison', null=True, blank=True)

    # Report DT : surface du projet (m²) ; le linéaire total est la somme des quantités linéaires de ses descriptions
    surface_m2 = models.DecimalField('surface (m²)', max_digits=14, decimal_places=2, null=True, blank=True)

    # Paramètres > Livrable : un projet entièrement livré est verrouillé ; débloqué ici par exception
    livrable_debloque = models.BooleanField('débloqué (livrable)', default=False)
    # Marchés > Ajouter un marché : bloqué à la main. Bloquer le projet bloque toutes ses descriptions (on peut ensuite
    # en débloquer certaines) ; le blocage du projet seul vaut pour les pointages sans description.
    bloque = models.BooleanField('bloqué', default=False)
    bloque_par = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')   # garde la main

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Projet / Commune'
        verbose_name_plural = 'Projets / Communes'
        constraints = [models.UniqueConstraint(fields=['affaire', 'numero'], name='numero_projet_unique_par_affaire')]

    def portee_ordre(self):
        return Projet.objects.filter(affaire_id=self.affaire_id, prestation_id=self.prestation_id)

    def __str__(self):
        return f"{self.affaire} – {self.numero}. {self.nom}"

    def clean(self):
        if self.affaire_id and self.prestation_id and not AffairePrestation.objects.filter(
                affaire_id=self.affaire_id, prestation_id=self.prestation_id).exists():
            raise ValidationError({'prestation': "Cette prestation n'est pas cochée pour cette affaire."})
        if self.rendement_id and self.prestation_id and self.rendement.prestation_id != self.prestation_id:
            raise ValidationError({'rendement': "Ce rendement objectif n'appartient pas à la prestation."})
        if self.prestation_id and not self.prestation.a_intervalle and not self.rendement_id:
            raise ValidationError({'rendement': 'Choisissez le rendement objectif (prestation « Normale »).'})

    def save(self, *args, **kwargs):
        if self._state.adding and not self.numero:
            dernier = Projet.objects.filter(affaire_id=self.affaire_id).aggregate(m=models.Max('numero'))['m']
            self.numero = (dernier or 0) + 1
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def rendement_objectif(self):
        """Rendement Objectif / jour du projet : la valeur choisie (prestation Normale) ou calculée d'après la Quantité
        (prestation À intervalle). C'est la seule valeur à utiliser partout (Temps Estimatif, Rendement, Notes…)."""
        if self.prestation_id and self.prestation.a_intervalle:
            return self.prestation.rendement_pour(self.quantite)
        return self.rendement.valeur if self.rendement_id else None

    @property
    def hors_intervalle(self):
        """Prestation À intervalle : la Quantité dépasse la Quantité max (calcul prolongé, signalé)."""
        p = self.prestation if self.prestation_id else None
        return bool(p and p.a_intervalle and self.quantite is not None and p.quantite_max is not None and self.quantite > p.quantite_max)

    def recalculer_quantite(self):
        """Quantité du projet = somme des quantités de ses descriptions (vide si aucune n'est renseignée)."""
        total = self.descriptions.aggregate(t=models.Sum('quantite'))['t']
        Projet.objects.filter(pk=self.pk).update(quantite=total)
        self.quantite = total
        if self.prestation_id and self.prestation.a_intervalle:
            # À intervalle : l'objectif dépend de la quantité -> rafraîchir la copie du Marché dans les lignes de feuille
            from gsheets.services import rafraichir_instantanes
            rafraichir_instantanes(projets=[self.pk])


class Description(Ordonnable, Horodatage):
    """Description d'un Projet / Commune, avec sa quantité (temps et statut viendront avec le Pointage)."""
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='descriptions')
    numero = models.PositiveIntegerField('ID', editable=False, help_text='Numéro dans le projet : 1, 2, 3… (jamais réutilisé)')
    nom = models.CharField('description', max_length=200)
    quantite = models.DecimalField('quantité', max_digits=14, decimal_places=2, null=True, blank=True)

    # Report DT : quantité linéaire (ML), saisie ; la Quantité en est calculée
    quantite_lineaire = models.DecimalField('quantité linéaire (ML)', max_digits=14, decimal_places=2, null=True, blank=True)
    # Difficulté (prestation « Ajuster selon la difficulté ») : 1 très facile … 5 très difficile ; le coefficient en vigueur
    # au moment où elle est fixée est MÉMORISÉ (changer l'écart plus tard ne touche pas les difficultés déjà fixées)
    difficulte = models.PositiveSmallIntegerField('difficulté', null=True, blank=True,
                                                  validators=[MinValueValidator(1), MaxValueValidator(5)])
    coefficient_difficulte = models.DecimalField('coefficient de difficulté', max_digits=4, decimal_places=2, null=True, blank=True)
    # Bloquée à la main (Marché ou feuille) : plus de pointage ni de saisie dans sa ligne de feuille, sauf pour la
    # personne qui a bloqué (bloque_par)
    bloque = models.BooleanField('bloquée', default=False)
    bloque_par = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['ordre', 'id']
        verbose_name = 'Description'
        verbose_name_plural = 'Descriptions'
        constraints = [
            models.UniqueConstraint(fields=['projet', 'numero'], name='numero_description_unique_par_projet'),
            models.UniqueConstraint(fields=['projet', 'nom'], name='description_unique_par_projet',
                                    violation_error_message='Ce projet a déjà une description de ce nom.'),
        ]

    def portee_ordre(self):
        return Description.objects.filter(projet_id=self.projet_id)

    def __str__(self):
        return f"{self.projet} – {self.nom}"

    @property
    def coefficient_effectif(self):
        """Coefficient appliqué à la quantité dans le Rendement total (1 si la prestation n'ajuste pas selon la difficulté)."""
        from decimal import Decimal
        if self.projet_id and self.projet.prestation.ajuster_difficulte and self.coefficient_difficulte is not None:
            return Decimal(self.coefficient_difficulte)
        return Decimal(1)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.numero:
            dernier = Description.objects.filter(projet_id=self.projet_id).aggregate(m=models.Max('numero'))['m']
            self.numero = (dernier or 0) + 1
        # Difficulté : 3 (normale) par défaut si la prestation ajuste selon la difficulté ; coefficient figé quand elle change
        if self.projet_id and self.difficulte is None and Projet.objects.filter(pk=self.projet_id, prestation__ajuster_difficulte=True).exists():
            self.difficulte = 3
        if self.difficulte is not None:
            avant = None if self._state.adding else Description.objects.filter(pk=self.pk).values_list('difficulte', flat=True).first()
            if self.coefficient_difficulte is None or avant != self.difficulte:
                from rendements.models import ParametresRendement
                self.coefficient_difficulte = ParametresRendement.actuels().coefficient_difficulte(self.difficulte)
        if self._state.adding and self.projet_id and not self.bloque:
            etat = Projet.objects.filter(pk=self.projet_id).values('bloque', 'bloque_par_id').first()   # état réel du projet
            if etat and etat['bloque']:
                self.bloque, self.bloque_par_id = True, etat['bloque_par_id']   # projet bloqué : la nouvelle description aussi
        self.full_clean()
        super().save(*args, **kwargs)
        self.projet.recalculer_quantite()

    def delete(self, *args, **kwargs):
        projet = self.projet
        with transaction.atomic():   # annulé proprement si une feuille refuse la suppression
            resultat = super().delete(*args, **kwargs)
        projet.recalculer_quantite()
        return resultat


class ConfigurationResponsables(models.Model):
    """
    Paramètres > Configurations Responsables : un groupe de personnes nommé, ajouté d'un coup dans le champ
    Responsables d'une affaire. Une seule peut être « par défaut » : elle remplit les Responsables d'une nouvelle affaire.
    """
    nom = models.CharField(max_length=100, unique=True, error_messages={'unique': 'Une configuration porte déjà ce nom.'})
    personnes = models.ManyToManyField(Employe, related_name='configurations_responsables', blank=True)
    par_defaut = models.BooleanField('par défaut', default=False)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Configuration de responsables'
        verbose_name_plural = 'Configurations de responsables'
        ordering = ['-par_defaut', 'nom']

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.par_defaut:   # une seule configuration par défaut
            ConfigurationResponsables.objects.exclude(pk=self.pk).filter(par_defaut=True).update(par_defaut=False)



class JournalLivrable(models.Model):
    """Paramètres > Livrable : qui a débloqué ou rebloqué un projet livré, et quand."""
    DEBLOQUER, REBLOQUER = 'DEBLOQUER', 'REBLOQUER'
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='journal_livrable')
    action = models.CharField(max_length=10, choices=[(DEBLOQUER, 'Débloqué'), (REBLOQUER, 'Rebloqué')])
    auteur = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date = models.DateTimeField(auto_now_add=True)
    motif = models.CharField(max_length=300, blank=True, default='')

    class Meta:
        verbose_name = 'Journal des livrables'
        verbose_name_plural = 'Journal des livrables'
        ordering = ['-date', '-id']


class DonneeTableauLivraison(models.Model):
    """Tableau Livraison > Données : les listes de choix (ex. les agences de Livraison SharePoint)."""
    AGENCE, DR = 'AGENCE', 'DR'
    CATEGORIES = [(AGENCE, 'Agence'), (DR, 'DR')]
    categorie = models.CharField(max_length=20, choices=CATEGORIES, default=AGENCE)
    valeur = models.CharField(max_length=150)
    ordre = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Donnée du Tableau Livraison'
        verbose_name_plural = 'Données du Tableau Livraison'
        ordering = ['categorie', 'ordre', 'valeur']
        constraints = [models.UniqueConstraint(fields=['categorie', 'valeur'], name='donnee_tableau_unique')]

    def __str__(self):
        return self.valeur


class LivraisonSharepoint(models.Model):
    """Tableau Livraison > Livraison SharePoint : ce qui est saisi pour un projet / une commune livré."""
    projet = models.OneToOneField(Projet, on_delete=models.CASCADE, related_name='livraison_sharepoint')
    # DR (liste de Tableau Livraison > Données), choisi ligne par ligne dans le tableau
    dr = models.ForeignKey(DonneeTableauLivraison, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
                           limit_choices_to={'categorie': 'DR'})
    responsable = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    factures = models.DateField('factures (mois)', null=True, blank=True)        # le 1er du mois choisi
    commentaires = models.TextField(blank=True, default='')
    semaine = models.PositiveSmallIntegerField(null=True, blank=True)             # 1 à 52
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Livraison SharePoint'
        verbose_name_plural = 'Livraisons SharePoint'



class ParametresTableauLivraison(models.Model):
    """Tableau Livraison > Données : couleurs de la Différence et des groupes « Factures » (une seule ligne, pk=1)."""
    couleur_positive = models.CharField(max_length=9, default='#FFC7CE')
    couleur_negative = models.CharField(max_length=9, default='#92D050')
    couleur_zero = models.CharField(max_length=9, default='#00B050')
    # Une couleur par mois de facturation, dans l'ordre (la liste recommence au début si elle est trop courte)
    couleurs_factures = models.JSONField(default=list, blank=True)
    # Livraison > « Livrables (contrôle) » selon le type de paiement : QUANTITE, TEMPS, FORFAIT (1) ou VIDE
    livrables = models.JSONField(default=dict, blank=True)

    LIVRABLES_DEFAUT = {'FIXE': 'QUANTITE', 'HORAIRE': 'TEMPS', 'QUANTITE': 'QUANTITE', 'AUCUN': 'VIDE'}
    SOURCES_LIVRABLES = {'QUANTITE': 'Quantité', 'TEMPS': 'Temps', 'FORFAIT': '1 (forfait)', 'VIDE': 'Vide'}
    COULEURS_FACTURES_DEFAUT = ['#DBEAFE', '#FEF3C7', '#DCFCE7', '#FCE7F3', '#E0E7FF', '#FFEDD5', '#CCFBF1', '#F3E8FF']

    @classmethod
    def actuels(cls):
        objet, cree = cls.objects.get_or_create(pk=1)
        if cree or not objet.couleurs_factures or not objet.livrables:
            objet.couleurs_factures = objet.couleurs_factures or list(cls.COULEURS_FACTURES_DEFAUT)
            objet.livrables = {**cls.LIVRABLES_DEFAUT, **(objet.livrables or {})}
            objet.save(update_fields=['couleurs_factures', 'livrables'])
        return objet



class HistoriqueSharepoint(models.Model):
    """Tableau Livraison > Livraison SharePoint : qui a changé quoi (comme l'historique des feuilles)."""
    tableau = models.CharField(max_length=5)                     # CARTO, DG, GC, RH
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='historique_sharepoint')
    champ = models.CharField(max_length=40)
    libelle = models.CharField(max_length=60)
    ancienne_valeur = models.TextField(blank=True, default='')
    nouvelle_valeur = models.TextField(blank=True, default='')
    auteur = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Historique Livraison SharePoint'
        verbose_name_plural = 'Historique Livraison SharePoint'
        ordering = ['-date', '-id']



class HistoriqueMembre(models.Model):
    """Membres d'une affaire : ajout, retrait, passage permanent <-> renfort (date, auteur)."""
    PERMANENT, RENFORT = 'PERMANENT', 'RENFORT'
    TYPES = [(PERMANENT, 'Permanent'), (RENFORT, 'Renfort')]
    AJOUT, RETRAIT, CHANGEMENT = 'AJOUT', 'RETRAIT', 'CHANGEMENT'
    affaire = models.ForeignKey(Affaire, on_delete=models.CASCADE, related_name='historique_membres')
    employe = models.ForeignKey(Employe, on_delete=models.CASCADE, related_name='historique_membres')
    action = models.CharField(max_length=10, choices=[(AJOUT, 'Ajouté'), (RETRAIT, 'Retiré'), (CHANGEMENT, 'Changé')])
    ancien_type = models.CharField(max_length=10, choices=TYPES, blank=True, default='')
    nouveau_type = models.CharField(max_length=10, choices=TYPES, blank=True, default='')
    auteur = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Historique des membres'
        verbose_name_plural = 'Historique des membres'
        ordering = ['-date', '-id']


class ParametresLivrable(models.Model):
    """Paramètres > Livrable : réglages (une seule ligne, pk=1)."""
    # Mon temps : projets livrés (verrouillés) affichés grisés, ou masqués
    afficher_dans_pointage = models.BooleanField('afficher les projets livrés dans le pointage (grisés)', default=True)
    # Mon temps : projets / descriptions bloqués à la main affichés grisés (« Bloqué »), ou masqués
    afficher_bloques_dans_pointage = models.BooleanField('afficher les éléments bloqués dans le pointage (grisés)', default=True)

    @classmethod
    def actuels(cls):
        return cls.objects.get_or_create(pk=1)[0]


class MessageLivraison(models.Model):
    """Paramètres > Messages de livraison : exemples de messages (un est tiré au hasard dans la catégorie)."""
    GENERAL, BON, MOYEN, FAIBLE = 'GENERAL', 'BON', 'MOYEN', 'FAIBLE'
    CATEGORIES = [(GENERAL, 'Pour tout le monde'), (BON, 'Bon rendement'), (MOYEN, 'Rendement moyen'), (FAIBLE, 'Rendement faible')]
    categorie = models.CharField(max_length=10, choices=CATEGORIES)
    texte = models.TextField()
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Message de livraison'
        verbose_name_plural = 'Messages de livraison'
        ordering = ['categorie', 'id']


class ParametresMessages(models.Model):
    """Seuils des catégories (Note de rendement moyenne de la personne sur le projet) ; une seule ligne, pk=1."""
    actif = models.BooleanField('félicitations activées', default=True)
    seuil_bon = models.DecimalField(max_digits=4, decimal_places=2, default=4)
    seuil_moyen = models.DecimalField(max_digits=4, decimal_places=2, default=2.5)

    @classmethod
    def actuels(cls):
        return cls.objects.get_or_create(pk=1)[0]


class Felicitation(models.Model):
    """Projet livré : le message (avec confettis) d'une personne qui a des données dessus, affiché à sa prochaine visite."""
    projet = models.ForeignKey(Projet, on_delete=models.CASCADE, related_name='felicitations')
    employe = models.ForeignKey(Employe, on_delete=models.CASCADE, related_name='felicitations')
    categorie = models.CharField(max_length=10, blank=True, default='')    # BON, MOYEN, FAIBLE ou vide (sans note)
    note = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    message_general = models.TextField(blank=True, default='')
    message_personnel = models.TextField(blank=True, default='')
    cree_le = models.DateTimeField(auto_now_add=True)
    vue_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Félicitation'
        verbose_name_plural = 'Félicitations'
        ordering = ['cree_le', 'id']
        constraints = [models.UniqueConstraint(fields=['projet', 'employe'], name='felicitation_unique')]


class HistoriqueMarche(models.Model):
    """Marchés > Ajouter un marché : qui a créé, modifié ou supprimé une affaire, une prestation, un projet, une description."""
    AFFAIRE, PRESTATION, PROJET, DESCRIPTION = 'AFFAIRE', 'PRESTATION', 'PROJET', 'DESCRIPTION'
    TYPES = [(AFFAIRE, 'Affaire'), (PRESTATION, 'Prestation'), (PROJET, 'Projet / Commune'), (DESCRIPTION, 'Description')]
    CREATION, MODIFICATION, SUPPRESSION = 'CREATION', 'MODIFICATION', 'SUPPRESSION'
    ACTIONS = [(CREATION, 'Créé(e)'), (MODIFICATION, 'Modifié(e)'), (SUPPRESSION, 'Supprimé(e)')]
    type_objet = models.CharField(max_length=12, choices=TYPES)
    objet_id = models.PositiveIntegerField()
    objet_nom = models.CharField(max_length=300, blank=True, default='')
    affaire_id_historique = models.PositiveIntegerField(null=True, blank=True, db_index=True)   # affaire concernée (projets, descriptions)
    action = models.CharField(max_length=12, choices=ACTIONS)
    changements = models.JSONField(default=list, blank=True)   # [{champ, libelle, ancien, nouveau}]
    auteur = models.ForeignKey(Employe, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    date = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Historique du Marché'
        verbose_name_plural = 'Historique du Marché'
        ordering = ['-date', '-id']
        indexes = [models.Index(fields=['type_objet', 'objet_id'])]
