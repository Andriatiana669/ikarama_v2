# Guide de l'administrateur

Ce guide s'adresse aux **superadmins**. Il complète les guides de l'employé et du responsable.

## L'accueil

L'accueil ajoute le nombre de problèmes des **Contrôles de cohérence** et l'**activité récente** des feuilles.

## Suivre les pointages de tout le monde

- **Pointages > Suivi** : les pointages de toutes les personnes ayant accès au site, avec des filtres (période, employé, pôle, tâche). Vous pouvez modifier ou supprimer une ligne : les règles de la personne pointée s'appliquent (ses affaires, ses horaires), et elle est prévenue par une notification.
- **Pointages > Vérification** : une ligne par personne et par jour pointé, avec les **heures pointées** (H_Durée) et le **manque** par rapport à 8 h. Le filtre « Seulement les manques » isole les jours incomplets.
- **Import pour d'autres** : dans Mon temps, la colonne **Matricule** du modèle d'import permet de pointer à la place d'une personne.

## Paramètres

| Page | Rôle |
|---|---|
| **Accès au site** | Qui peut entrer : règles Autoriser / Refuser par pôle, poste, matricule ou responsable N+1. Un refus l'emporte toujours |
| **Rendement & Note** | Heures par jour, note objectif, note maximale, tranches de la note de qualité |
| **Graphiques** | Sources autorisées du Rendement (Feuilles, Pointages), Synchronisation des données (mêmes affaires et prestations dans les onglets, pour tout le monde), camembert du temps, courbes d'Evolution, barres de Réel vs Objectif, seuils de l'Analyse |
| **Temps Estimatif** | Unité par défaut, marge avant le rouge, couleurs des lignes |
| **Citations** | La liste des citations ; l'Accueil affiche à chaque personne une citation tirée au hasard, qu'elle garde pendant la durée réglée (minutes, heures, jours, ou à chaque ouverture). Module « Paramètres > Citations » (Voir, Modifier) |
| **Messages de livraison** | Les messages reçus avec des confettis quand un projet est livré (pour tout le monde, bon, moyen, faible rendement), les seuils de note et l'activation. Module « Paramètres > Messages de livraison » (Voir, Modifier) |
| **Livrable** | Les projets / communes **entièrement livrés** (toutes leurs lignes au statut qui active la note de rendement) sont **verrouillés** : plus de pointage (ajout, modification, suppression, import) ni de saisie dans leurs lignes de feuille. Un interrupteur règle leur affichage dans Mon temps (grisés, ou masqués) ; un second fait de même pour les projets et
descriptions **bloqués à la main** dans le Marché (autorisation « Marchés > Blocage »). Cette page seule les **débloque** (avec un motif) ou les **rebloque** ; un journal garde qui a fait quoi. Accès : module « Paramètres > Livrable » (Voir ; Modifier = débloquer / rebloquer) |
| **Vérification des droits** | Pourquoi une personne a (ou n'a pas) un droit : sa **fiche** (postes, accès au site, rôles appliqués et comment, grille complète avec les raisons), la **comparaison de deux personnes** (seulement les différences, expliquées), et les **anomalies** (attributions qui ne correspondent à personne, intitulés écrits de plusieurs façons, rôles sans effet, refus qui annulent un droit, personnes sans rôle) |
| **Configurations Responsables** | Des groupes de personnes nommés, ajoutés d'un coup dans le champ Responsables d'une affaire ; la configuration « par défaut » préremplit les Responsables d'une nouvelle affaire |
| **Contrôles de cohérence** | Les données incomplètes ou incohérentes, avec un lien pour corriger chacune (aussi visible par un rôle : module « Paramètres > Contrôles de cohérence ») |
| **Autorisation** | Le moindre privilège : droits de base, rôles qui autorisent ou refusent une action, « Tester un accès », journal |

### Autorisation

**Les trois couches** : l'**Accès au site** décide qui entre ; les **droits de base** décident ce que chacun peut faire
sans rôle ; les **rôles** ajoutent ou retirent des droits. Le superadmin a tous les droits.

**Pages du menu** : tout le monde voit les pages, sauf

- **Paramètres**, **Utilisateurs**, **Équipes** : superadmin seulement ;
- **Marchés > Ajouter un marché** et **Marchés > Archives** : **seulement par un rôle**. Dans Ajouter un marché, chaque
  panneau a son module : **Affaires**, **Prestations**, **Projets / Communes**, **Descriptions**, **Tâches**, **Statuts**
  (Tâches et Statuts : réservés au superadmin, même pour voir, sauf rôle) ;
- **Marchés > Mes marchés** reste en consultation pour les responsables et membres de leurs affaires (le responsable y gère les membres) ;
- **Pointages > Suivi**, **Pointages > Vérification** : **seulement par un rôle** (un responsable n'y a pas accès sans rôle) ;
- **Créer une nouvelle feuille** : droit « Créer » de Google Sheet > Mes feuilles, **seulement par un rôle**.

**Google Sheet > Mes feuilles** : chacun voit les feuilles de ses affaires (responsable ou membre). Voir d'autres affaires,
créer, modifier, supprimer une feuille, importer des feuilles, exporter la liste : seulement par un rôle.
Ces droits portent sur **la feuille**, pas sur **ses données** : les membres et responsables saisissent toujours dans les
lignes, et le créateur ou un responsable importe les données de la feuille.

**Tableau Livraison** : modules **stricts** (badge « Strict ») : **même le
superadmin** n'y a accès que par un rôle. Il faut le droit sur « Tableau Livraison » et sur chaque sous-onglet voulu :

- **Type de paiement** : une ligne par prestation, avec son type de paiement (**Fixe**, **Horaire** ou **Quantité**) et
  son tableau **Livraison SharePoint** (CARTO, DG, GC ou RH), choisis directement dans le tableau (droit Modifier) ;
- **Livraison** : une ligne par projet / commune **livré** (même règle que Paramètres > Livrable) ; État et Total
  encours : « Livré » ; PU et Facturable : vides ; **Livrables (contrôle)** selon le type de paiement de la prestation
  (par défaut : Fixe et Quantité -> la quantité, Horaire -> le temps, non renseigné -> vide ; réglable dans Données) ;
- **Livraison SharePoint CARTO, DG, GC et RH** : quatre tableaux, chacun avec son propre module strict ; chacun montre
  les projets livrés des prestations qui lui sont attribuées dans Type de paiement, avec son **historique** (bouton
  « Historique » pour tout le tableau, icône d'horloge pour une ligne). L'**Agence** vient de l'affaire (choisie dans
  Marchés > Ajouter un marché). Dans chacun (droit Modifier pour saisir) : **DR** (liste de Données, choisi ligne par
  ligne ; il n'apparaît pas dans le Marché), **Responsable** (un des responsables de l'affaire), **Factures** (calendrier « Mois Année »), **Commentaires** et
  **Semaine** (S1 à S52) se saisissent dans le tableau. **Date de livraison** et **Date de livraison initiale** viennent
  du projet (Marchés > Projets / Communes) et se mettent à jour toutes seules. **Rendement** = Quantités ÷ Temps ×
  heures par jour ; **Différence** = Date de livraison initiale − Date de livraison, en jours, avec une couleur selon
  qu'elle est positive, négative ou nulle. Les lignes sont **regroupées par mois de facturation**, une couleur par mois.
  Toutes les listes déroulantes ont une barre de recherche ;
- **Données** : les listes de choix (**Agences** et **DR**, chaque valeur avec son **ID** : la renommer la renomme
  partout), la règle des **Livrables (contrôle)** par type de paiement, et les **couleurs** (Différence positive / négative / 0, et la suite
  de couleurs des mois de facturation, avec « Couleur aléatoire » et « Mélanger »), modifiables avec le droit Modifier.

Tous ces tableaux, comme celui de Paramètres > Livrable, utilisent le composant des feuilles (pagination, filtres,
colonnes, recherche, export).

**Rendement total** (Paramètres > Rendement & Note) : Quantité ÷ (Temps de prod + temps cochés) × heures par jour ; par
défaut le Temps de reprise est compté et le Temps de contrôle ne l'est pas. La Note de rendement en dépend.

**Marchés > Type de membre** et **Tableau de suivi** : aucun droit de base ; à donner par un rôle (Voir, Exporter,
périmètre d'affaires). Le superadmin y a accès.

**Rendement > Notes** : chacun voit et exporte ses propres notes ; celles des autres seulement par un rôle (module
« Rendement > Notes », périmètre de personnes).

**Planning Projet** : chacun voit et exporte son propre planning ; voir l'équipe et planifier (Créer, Modifier, Supprimer)
passent par un rôle (module « Planning Projet »). Le statut qui signifie « en train de faire » se coche dans
Marchés > Statuts (rôle « En train de faire »).

**Affichage Everwin** : chacun voit et exporte son propre affichage ; celui des autres seulement par un rôle (module
« Affichage Everwin », périmètre de personnes). Le choix de la personne n'apparaît qu'avec ce droit.

**Accueil > Mon équipe** affiche les pointages incomplets de la **semaine en cours** (du lundi au dimanche, jours
ouvrables jusqu'à aujourd'hui) pour les personnes du périmètre « Voir » de **Pointages > Vérification**.

Le module **Pointages > Quantité des descriptions** (Modifier) permet de changer la quantité d'une description depuis
le formulaire de pointage ; droit de base : tout le monde, sur les affaires dont il est responsable ou membre.
Chaque changement est inscrit dans l'historique de la feuille (pour une affaire Report DT : la Quantité linéaire).
L'**Import ancienne donnée** accepte les colonnes Surface (m²) et Quantité linéaire (ML). Dans le Suivi, **Dupliquer** suit le droit Modifier.

Les postes et pôles sont comparés **sans tenir compte des majuscules, des accents ni des espaces en trop** :
un rôle attribué au poste « Chef de projet » s'applique aussi à une fiche RH qui dit « Chef de Projet ».
Quand un rôle, un droit ou une attribution change, les pages ouvertes **relisent leurs droits aussitôt** (sans F5).

Si deux personnes « avec le même droit » ne voient pas le même bouton, comparez-les dans **Vérification des droits**.
S'il n'y a aucune différence de droits, la cause est dans la page : par exemple « Nouveau projet » n'apparaît qu'une
fois une affaire en cours **et** une prestation choisies dans Ajouter un marché.

**Un rôle**, c'est une grille : pour chaque module et chaque action (Voir, Créer, Modifier, Supprimer, Importer,
Exporter, Archiver, Désarchiver), une liste **Autoriser sur…** et une liste **Refuser sur…**, avec **autant de
périmètres que nécessaire** :

| Le module porte sur | Périmètres |
|---|---|
| des personnes (Suivi, Vérification) | Tout le monde, un pôle (le sien par défaut), un poste, une personne, ma hiérarchie, mes N-1, **équipe de… (une personne et toute sa hiérarchie)**, les membres de mes affaires, moi |
| des affaires (feuilles, affaires, projets, descriptions, archives) | Toutes les affaires, mes affaires (responsable), mes affaires (responsable ou membre), une affaire précise, **affaires de l'équipe de…** (un responsable ou un membre en fait partie) |
| un catalogue (prestations, tâches, statuts) | Tout |

Les postes et pôles se choisissent dans une liste avec recherche (ceux connus par l'API RH), comme les personnes.

- **Un refus l'emporte toujours**, sur la base comme sur les autres rôles. Refuser sur « Tout » retire complètement le droit.
- Un rôle s'attribue à **une personne**, à **un poste** ou à **un pôle** (automatique, selon l'API RH).
- **Tester un accès** répond « Oui / Non » pour une personne, un module, une action (et une cible), avec les raisons.
- Le **Journal** garde qui a changé quels rôles, droits et attributions.

Les règles métier restent vraies même avec un rôle : par exemple, une case pointée reste verrouillée et une description qui a des données ne se supprime pas.

### Contrôles de cohérence

Le contrôle « Réglages manquants » signale aussi une vérification des certificats HTTPS désactivée (`CA_BUNDLE=desactive`
dans le fichier .env du serveur). Les descriptions dont la ligne est à un statut « Ignorer la description sans quantité » ne sont pas signalées « sans quantité ».
Les affaires cochées « Pointage seulement » ne sont pas signalées comme « pointées hors feuille ». Chaque contrôle indique son nombre de problèmes, sa gravité (À corriger, À vérifier, Information) et la liste des éléments avec un lien **Corriger** : descriptions pointées hors feuille, lignes avec du temps sans Employé ou sans Date de début, personnes hors de l'équipe de l'affaire, projets sans description, descriptions sans quantité, prestations sans rendement objectif, affaires sans responsable, jours pointés sans pause, réglages manquants.

Relancez les contrôles après vos corrections.

## Notifications et e-mails

Les rappels de pointage et l'e-mail récapitulatif partent par des **tâches planifiées** sur le serveur (voir le guide de déploiement). Chaque commande accepte `--simulation` pour vérifier ce qu'elle ferait.

## En cas de blocage

Si plus personne ne peut entrer (règle d'accès trop stricte) :

- `/admin/` avec un compte créé par `createsuperuser`, puis **Règles d'accès au site** ;
- ou, sur le serveur : `python manage.py acces_site --verifier MATRICULE`, `--autoriser MATRICULE` ou `--tout-desactiver`.
