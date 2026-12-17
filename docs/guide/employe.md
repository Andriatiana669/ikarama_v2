# Guide de l'employé

Ce guide explique comment pointer son temps et suivre son travail dans Ikarama.

## Se connecter

Ouvrez l'adresse d'Ikarama : la connexion passe par votre compte habituel (Keycloak). Vous arrivez sur l'**Accueil**.

Si la page « Accès non autorisé » s'affiche, votre accès n'a pas encore été ouvert : adressez-vous à votre responsable ou à l'administrateur.

## L'accueil

L'accueil résume votre situation :

- **le bandeau** : votre photo, la date, le numéro de semaine, le bouton **Pointer** et des raccourcis (Mon temps, Mes feuilles, Planning…) ;
- **les chiffres clés** : heures d'aujourd'hui (sur 8 h) et de la semaine, avec une jauge, le nombre d'erreurs de pointage et de lignes à surveiller ;
- **Ma semaine** : une barre par jour (verte dès 8 h, avec le repère des 8 h) et vos erreurs de pointage ;
- **Mon planning** : ce qui est planifié pour vous les 7 prochains jours ;
- **Mes lignes à surveiller** : les lignes de feuille dont vous êtes l'Employé et qui approchent (orange) ou dépassent (rouge) leur Temps Estimatif.

## Pointer son temps

Un projet / une commune **livré** est verrouillé : il apparaît grisé (« Livré : verrouillé ») dans le formulaire, et
ses pointages affichent un cadenas « Livré » à la place des boutons. Dans les feuilles, ses lignes portent un cadenas
et ne se modifient plus. Pour une correction, demandez un déblocage (Paramètres > Livrable).

L'**export** (Mon temps comme Suivi) commence par la **Date** au format JJ/MM/AA ; les temps (H_Durée, HS) y sont en
**heures**, écrits en nombres.

Sur chaque ligne de pointage : le **crayon** (modifier), la **copie** (**Dupliquer** : un nouveau pointage prérempli,
même date et mêmes heures, à changer avant d'enregistrer) et la **poubelle** (supprimer). (Pointages > Mon temps)

### Ajouter un pointage

1. Cliquez sur **Ajouter**. Vous pouvez pointer aujourd'hui, un jour passé ou un jour à venir.
   Choisissez l'**affaire**, puis le **projet / la commune**, puis la **prestation** (remplie automatiquement quand
   la commune n'existe que sous une prestation), la tâche et la description. Sous la description, la **Quantité**
   est modifiable : elle est enregistrée avec le pointage et inscrite dans l'historique de la feuille. Pour une affaire
   **Report DT**, on saisit la **Quantité linéaire (ML)** et la Quantité calculée s'affiche à côté.
   Avec une tâche à plusieurs descriptions, **Tout cocher** / **Tout décocher** évitent de cocher une à une.
   Avec une tâche **« Sans description »**, il n'y a **pas de description** à choisir : le pointage est rattaché au
   projet / à la commune (son temps ne s'ajoute au projet que si la tâche a aussi « Temps du projet »).
2. La date et les heures sont proposées automatiquement : le premier créneau libre de la journée (07:30–16:30). Vous pouvez les changer, ou cliquer sur un créneau libre affiché sous les heures.
3. Cochez **Pause (−1 h)** sur un seul pointage par jour ouvrable (voir plus bas).
4. Choisissez l'**Affaire** : celles où vous êtes déjà placé dans une feuille apparaissent en premier.
5. La **Prestation** et le **Projet / Commune** se remplissent seuls s'il n'y a qu'un choix.
6. Choisissez la **Tâche**, puis la ou les **Descriptions**. Certaines tâches permettent de cocher plusieurs descriptions : le temps est alors partagé au prorata des quantités.
7. Ajoutez un **commentaire** si besoin, puis **Enregistrer**.

Sous les heures, l'aperçu affiche la **H_Durée** et les **HS** exactes du pointage.

### H_Durée, HS et pause

| Terme | Signification |
|---|---|
| **H_Durée** | Temps entre 07h30 et 16h30, du lundi au vendredi, moins 1 h si la pause est cochée |
| **HS** | Temps avant 07h30 ou après 16h30, et tout le temps du samedi et du dimanche |
| **Pause (−1 h)** | À cocher sur **un** pointage par jour ouvrable ; sinon le jour est en erreur « pause non cochée » |

Exemple, pause cochée : 08:00 → 16:30 donne 7,5 h ; 07:30 → 16:30 donne 8 h.

### Les erreurs de pointage

En bas de Mon temps, la carte **Erreurs de pointage** liste :

- les jours ouvrables avec **moins de 8 h** pointées ;
- les jours ouvrables pointés **sans pause**.

Chaque jour affiche aussi ses créneaux **non pointés** (par exemple « Non pointé : 12:00–13:00 ») : c'est une simple information.

### Le lien avec les feuilles

Quand vous pointez une description présente dans une feuille :

- vous êtes placé automatiquement dans la colonne de la tâche (**Employé** pour la production, **Contrôleur** pour le contrôle, **Employé reprise** pour la reprise), si elle était vide ;
- le temps est ajouté dans la colonne correspondante (Temps de prod, de contrôle, de reprise) ;
- votre commentaire est ajouté dans la colonne de commentaires de la tâche ;
- la case de la personne est **verrouillée** : elle ne peut plus être changée tant que du temps y est pointé.

Si quelqu'un d'autre occupe déjà la colonne de la tâche, le pointage est refusé et le formulaire l'indique.

Supprimer un pointage retire son temps et son commentaire de la feuille, et vous retire de la colonne si vous n'avez plus d'autre pointage de ce type sur la ligne.

### Importer des pointages

Le bouton **Importer** de Mon temps accepte un fichier Excel. Téléchargez d'abord le **modèle** : il contient les bonnes colonnes, un onglet « Aide », la liste de vos descriptions (avec leur **ID**) et des tâches. L'import montre un **aperçu** ligne par ligne avant d'enregistrer.

## Les feuilles (Google Sheet)

**Google Sheet > Mes feuilles** liste les feuilles de vos affaires, avec leurs statuts et leur nombre de lignes. L'icône **œil** affiche les responsables et membres de chaque affaire.

Dans une feuille :

- vous pouvez modifier les colonnes autorisées (Employé, Contrôleur, **Statut de contrôle**, Employé reprise, Statut, Avancement, Commentaires…) ; chaque modification est enregistrée aussitôt ;
- les modifications des autres apparaissent **en direct**, et une case en cours de modification par quelqu'un d'autre est encadrée avec son nom ;
- la colonne **Temps Estimatif** indique le temps prévu pour la quantité ; la ligne devient **orange** quand le Temps de prod en approche, **rouge** quand il l'atteint ou le dépasse ;
- le bouton **Historique** retrace qui a modifié quoi et quand ;
- les encarts **Affaires et prestations** et **Note de qualité**, au-dessus du tableau, sont repliés par défaut :
  cliquez sur leur titre pour les déplier (votre choix est mémorisé) ;
- l'en-tête du tableau reste visible quand on descend.

## Affichage Everwin

La grille de votre semaine, une ligne par affaire et par tâche (celle d'autres personnes seulement si un rôle vous le permet). Naviguez avec **Semaine précédente / suivante**. L'icône message d'une case affiche le détail des pointages. Un total de jour ouvrable est **rouge** quand sa H_Durée n'atteint pas 8 h.

## L'Accueil

En haut, **ma journée** (heures pointées sur 8 h, ce qui reste, les créneaux non pointés d'aujourd'hui) et la
**citation du jour**. Puis **Ma semaine · Mon temps** : les erreurs de la semaine (cliquez pour les corriger dans Mon
temps), les 7 jours en couleur (vert complet, rouge erreur, orange incomplet, gris week-end) et les chiffres de la
semaine. En dessous, selon votre rôle : mon planning, mes lignes à surveiller, mon équipe, mes affaires, les contrôles
de cohérence et l'activité récente des feuilles.

Dans les feuilles, les colonnes **ID** et **Employé** restent visibles quand on fait défiler le tableau vers la droite.

## Mettre à jour la ligne de feuille en pointant

Dans le formulaire de pointage (Mon temps), une fois la tâche et la description choisies, la section **Ligne de
feuille** permet de modifier directement la ligne : avec une tâche de **Production**, son **Statut** et son
**Avancement** ; avec une tâche de **Contrôle**, son **Statut de contrôle** (rien pour Reprise et Autre). Avec
plusieurs descriptions cochées, le changement s'applique à toutes. Les règles de la feuille s'appliquent (droits,
projet livré verrouillé, passage au statut « Livré ») et le changement figure dans l'historique de la feuille.

## Rendement > Notes : Employés et Contrôleurs

La bascule **Employés / Contrôleurs** en haut de Rendement > Notes affiche les notes des Contrôleurs (lignes où la
personne est « Contrôleur »). Ils n'ont qu'une **Note de rendement** (pas de note de qualité) :
- par ligne livrée : **note à l'objectif × (Temps Estimatif Contrôle ÷ Temps de contrôle)**, plafonnée à la note
  maximale (contrôler dans le temps estimé donne la note à l'objectif, deux fois plus vite le double) ;
- par affaire : la moyenne de ses lignes notées ;
- au total : **pondérée par le temps de contrôle passé sur chaque affaire**, comme pour les Employés (une affaire
  contrôlée sans note compte pour 0).
Le détail montre, ligne par ligne, le Temps Estimatif Contrôle, le Temps de contrôle et la note. Mêmes droits et
mêmes filtres que pour les Employés.

## Passer une ligne au statut « Livré »

Une ligne ne peut passer au statut « Livré » (celui qui active la note de rendement) que si son **Temps de prod** (0 est
accepté) et sa **Note de qualité** sont renseignés ; le Temps de contrôle et le Temps de reprise sont facultatifs. Le
message dit ce qui manque. Exception : une ligne dont le **Statut de contrôle** a la case « Ignorer la description sans quantité » n'est pas concernée.

## Mes notes (Rendement > Notes)

**Rendement > Notes** montre votre **note de rendement** et votre **note de qualité**, pondérées par le **temps passé**
sur chaque affaire (heures pointées en Production, Contrôle et Reprise) :

- la note d'une affaire est la moyenne de ses lignes de feuille notées où vous êtes « Employé » ;
- votre note = Σ (note de l'affaire × part de votre temps sur cette affaire) ; une affaire pointée **sans note
  compte pour 0** ;
- sans aucun temps pointé (anciennes données), c'est la moyenne simple de vos affaires.

Le tableau (comme celui des feuilles : filtres, colonnes, recherche, pagination, export) donne le nombre d'affaires et
de prestations ; l'**œil** affiche le calcul affaire par affaire (temps, part, note, contribution), puis chaque ligne. Les filtres **Date de début**
(Du… Au…) et **Mois Année** (plusieurs mois possibles) portent sur la Date de début des lignes ; le temps pointé suit la
même période.
Sans rôle particulier, vous ne voyez que vos propres notes.

## Planning Projet

Dans la liste des projets / communes, les pastilles **En retard**, **Bientôt**, **À venir**, **Sans date** et **Terminé**
(avec leur nombre) filtrent la liste ; plusieurs peuvent être choisies, « Tous » les retire. Le choix est mémorisé.

Votre propre planning : ce que vous avez pointé, et ce qui est planifié pour vous. La page se met à jour **en direct**
(pastille « En direct ») : une planification apparaît aussitôt, sans actualiser.

## Mon profil

**Profil** affiche vos informations (API RH), votre responsable, vos équipes et vos collaborateurs directs.
Vos notes moyennes sont dans **Rendement > Notes**.

## Les notifications

La **cloche** en haut de l'écran affiche le nombre de notifications non lues : rappels de pointage incomplet, ligne qui dépasse son Temps Estimatif, pointage modifié par un administrateur, ajout à une affaire… Cliquez sur une notification pour ouvrir la page concernée.

Chaque soir, un **e-mail récapitulatif** reprend vos notifications non lues (s'il y en a).

## Votre profil

