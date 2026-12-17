# Guide du responsable

Ce guide s'adresse aux **responsables d'affaire** et aux **responsables N+1**. Il complète le guide de l'employé.

## L'accueil

En plus de vos propres blocs, l'accueil affiche :

- **Mon équipe : pointages incomplets** (si un rôle vous donne la Vérification) : combien de personnes de votre périmètre n'ont pas tout pointé cette semaine, et pour chacune ses heures manquantes (les 8 plus gros manques, « Voir les … » pour tous) ;
- **Mes affaires** : les lignes qui approchent ou dépassent leur Temps Estimatif, et l'avancement de vos feuilles.

## Le Marché (Marchés)

### Ajouter un marché

La page **Marchés > Ajouter un marché** se lit de gauche à droite :

Un projet / une commune a deux dates, toutes deux facultatives : la **Date de livraison initiale** (prévue au départ,
utilisée par le Planning, la Durée estimatif et les feuilles) et la **Date de livraison** (réelle ou mise à jour,
utilisée par le Tableau Livraison).

1. **Affaires** : choisissez ou créez l'affaire (Num affaire, nom, responsables, membres). Dans Responsables et Membres,
   **« Ajouter l'équipe de… »** ajoute d'un coup tous les subordonnés d'une personne (sous-équipes comprises), sans elle.
   Dans Responsables, **« Ajouter une configuration… »** ajoute un groupe préparé dans Paramètres > Configurations
   Responsables, et la configuration par défaut est déjà remplie pour une nouvelle affaire.
   Les membres sont de deux types : **Membres permanents** et **Membres renfort**. Chaque ajout, retrait ou passage
   permanent <-> renfort est inscrit dans l'**historique des membres** (icône d'horloge sur la ligne de l'affaire), avec
   la date et l'auteur. Le Rendement compte le type **à la date du travail** : ce qui a été fait en renfort reste en
   renfort, même après un passage en permanent.
   Choisissez l'**Agence** de l'affaire (liste avec recherche, gérée dans Tableau Livraison > Données) : elle est
   reprise dans les tableaux Livraison SharePoint. Dans le formulaire d'une **prestation**, le champ **Livraison
   SharePoint** (CARTO, DG, GC ou RH) indique le tableau où vont ses projets livrés.
   Cochez **« Pointage seulement (pas de feuille) »** pour une affaire suivie au pointage sans feuille : les Contrôles de
   cohérence ne la signalent plus (on peut quand même lui créer une feuille).
2. **Prestations** : cochez les prestations de l'affaire.
3. **Projets / Communes** : créez les projets de la prestation choisie (rendement objectif, date de livraison).
4. **Descriptions** : créez les descriptions du projet avec leur quantité. La quantité du projet est la somme de ses descriptions.

Les colonnes **Temps** et **Statut** sont calculées en direct depuis les feuilles. Le menu **Temps de la tâche** ajoute une colonne avec le temps d'une tâche précise.

Les catalogues se gèrent en bas de page :

- **Tâches** : deux cases indépendantes : **Temps du projet** (le temps s'ajoute au temps du projet / de la commune) et
  **Sans description au pointage** (pas de description à choisir ; le pointage est rattaché au projet / à la commune).
  Autres réglages : leur type (Production, Contrôle, Reprise, Autre) décide de la colonne de la feuille qui reçoit le temps ; « Plusieurs descriptions » et « Ajouter au temps du projet » se règlent ici.
- **Statuts** : couleur et rôles (par défaut, prioritaire au pointage, active la note de rendement, avancement 100 %, en train de faire),
  et l'option **Ignorer la description sans quantité** (plusieurs statuts possibles) : les descriptions à ces statuts ne
  sont pas signalées dans les Contrôles de cohérence.

### Durée estimatif

**Marchés > Durée estimatif** (module « Marchés > Durée estimatif » de Paramètres > Autorisation : Voir, Exporter) donne, pour chaque Projet / Commune,
le temps nécessaire pour le traiter :

- **temps estimatif** = quantité de ses descriptions ÷ rendement objectif par jour × heures par jour
  (Paramètres > Rendement & Note) ;
- **ressources disponibles** : le nombre de personnes qui le traiteront (− / +, ou « Ressources pour tous ») ;
  c'est une simulation, rien n'est enregistré ;
- **durée totale** et **durée restante** (d'après l'Avancement des lignes de feuille) = temps ÷ ressources,
  en **jours** ou en **heures** ; « soit … pour 1 personne » rappelle le temps d'une seule personne.

Filtres : **Statut** (seules les descriptions dont la ligne a ce statut), **Descriptions**, **Affaires**,
**Prestations**, **Choix des Rendements Objectifs** (seulement les projets qui les ont). L'export Excel reprend les
ressources saisies.

### Mes marchés et Archives

**Mes marchés** liste les affaires dont vous êtes responsable ou membre ; un responsable y gère les membres. **Archives** permet de désarchiver ou de supprimer définitivement une affaire vide.

## Les feuilles

### Créer une feuille

(Il faut le droit « Créer » de Google Sheet > Mes feuilles, donné par un rôle.)
**Google Sheet > Créer une nouvelle feuille** se fait en trois étapes, avec un **récapitulatif** à droite
(nombre d'affaires, de prestations, de **lignes créées** et de critères) :

1. **le nom** de la feuille ;
2. **les affaires et prestations** : chaque prestation indique son nombre de projets et de lignes ; une prestation déjà
   dans une autre feuille est verrouillée (« déjà dans … ») ; « Tout cocher » prend toutes les prestations libres ;
3. **les critères de contrôle** (interrupteur « Utiliser les critères ») : choisissez leur nombre avec − / +, puis
   décrivez chacun (notes de 1 à 5).

La feuille se tient à jour toute seule : une ligne par description, ajoutée ou retirée avec le Marché.

### Importer

- **Importer des feuilles** (Mes feuilles) : créer ou mettre à jour des feuilles depuis Excel.
- **Importer les données** (dans une feuille) : le modèle est prérempli avec les lignes actuelles ; modifiez puis réimportez.
- **Import ancienne donnée** (dans une feuille) : pour vos anciens fichiers, avec leurs propres colonnes. Les projets / communes et descriptions manquants sont créés ; l'affaire et la prestation doivent exister.

### Notes

- **Note de rendement** : selon le rendement total par rapport au rendement objectif. Elle n'apparaît que lorsque toutes les descriptions du projet ont le statut qui l'active.
- **Note de qualité** : moyenne des critères, ou selon le temps de reprise par rapport au temps de prod.

## Le Planning Projet

**Planning Projet** se met à jour **en direct** (pastille « En direct ») : une planification, un pointage ou un
changement de statut apparaît aussitôt chez tous ceux qui ont la page ouverte. Il montre une ligne par personne de votre périmètre (photo et identifiant) (module « Planning Projet » de Paramètres >
Autorisation ; sans rôle, vous ne voyez que vous-même). Les semaines **défilent de gauche à droite** (la colonne
Employé et les en-têtes restent figés) ; les semaines précédentes et suivantes se chargent en arrivant au bord,
et **Aujourd'hui** ramène au jour courant.

- **passé et aujourd'hui** : les projets / communes **pointés**, avec les heures ;
- **aujourd'hui et à venir** : les projets **planifiés** (cadre en pointillés) ;
- sous l'identifiant : ce que la personne **est en train de faire** (lignes de feuille au statut qui a le rôle
  « En train de faire » dans Marchés > Statuts).

**Échéances** : une rangée « Échéances » sous les jours montre un drapeau le jour de livraison de chaque projet
(rouge : en retard, orange : livraison dans 7 jours ou moins, vert : terminé). Dans la liste des Projets / Communes,
chaque projet indique sa livraison (« En retard de 2 jour(s) », « Livraison dans 3 jour(s) ») et son avancement.

**Filtres** : une personne, **Équipe de** (afficher seulement une équipe, sous-équipes comprises),
**Masquer l'équipe de**, pôle, poste, affaires, contenu (pointé, planifié, en train de faire), seulement les
personnes disponibles, masquer les lignes vides.

**Planifier** (droit « Créer ») : le panneau de droite reste visible quand on descend. **Glissez** un projet sur une
case, ou **cliquez** le projet puis la case. Un projet planifié se déplace en le glissant (« Modifier ») et se retire
avec la croix (« Supprimer »). La personne planifiée est prévenue. La liste « Employés et leurs disponibilités »
montre les jours ouvrables des 14 prochains jours sans rien de pointé ni de planifié.

## Les notes de l'équipe

**Rendement > Notes** : une ligne par employé (nombre d'affaires et de prestations), avec des notes de rendement et
de qualité **pondérées par le temps passé** sur chaque affaire (Production, Contrôle, Reprise ; une affaire pointée
sans note compte pour 0). Filtres Affaires, Prestations, Projets / Communes et Liste des employés à gauche ; tableau
comme celui des feuilles (filtres par classe de note, colonnes, recherche, pagination, export) ; l'œil détaille le calcul. Par défaut,
chacun ne voit que lui-même : voir l'équipe demande un rôle (module « Rendement > Notes »).

## Prestations « Normale » et « À intervalle »

Dans le formulaire d'une prestation, le **Type de prestation** décide du Rendement Objectif de ses projets :
- **Normale** : une ou plusieurs valeurs, et chaque projet en choisit une (comme avant) ;
- **À intervalle** : **Quantité min → Rendement Objectif min** et **Quantité max → Rendement Objectif max**. Le
  Rendement Objectif de chaque projet se **calcule d'après sa quantité** (somme de ses descriptions), sur la droite qui
  relie les deux points : R = R min + (Q − Q min) × (R max − R min) ÷ (Q max − Q min). Exemple : 0 → 1,37 et
  1 000 → 1 320 donnent 660,69 pour 500. Il se met à jour tout seul quand la quantité change. Au-delà de la Quantité
  max, le calcul est prolongé (⚠ dans la liste des projets) et le projet est signalé dans les **Contrôles de
  cohérence**.

Ce Rendement Objectif sert partout : Temps Estimatif, feuilles, Rendement, Notes, Durée estimatif.

## Ajuster selon la difficulté

Option d'une prestation (cumulable avec Normale ou À intervalle) : **« Ajuster selon la difficulté »**. Chaque
description a alors une **difficulté** de **1 (très facile) à 5 (très difficile)**, **3 = normale par défaut**, réglée
dans le Marché (formulaire de la description). Dans les feuilles, la colonne « Difficulté » est masquée par défaut et
en lecture seule.

Chaque niveau a son **coefficient**, réglable dans Paramètres > Rendement & Note. Le bon coefficient d'un niveau est
**le rendement d'une description normale ÷ le rendement constaté à ce niveau** : une personne qui travaille à son rythme
habituel obtient alors un rendement ajusté proche de l'objectif, quelle que soit la difficulté. Par défaut, échelle
géométrique (chaque niveau 1,4 fois plus difficile que le précédent) : 1 → × 0,51 ; 2 → × 0,71 ; 3 → × 1 ;
4 → × 1,4 ; 5 → × 1,96. Le **Rendement prod** et le **Rendement total** comptent la quantité × ce coefficient (donc
la Note de rendement aussi), ainsi que les graphiques du Rendement (les quantités affichées restent brutes).
Chaque description **garde le coefficient en vigueur au moment où sa difficulté est fixée** : modifier un coefficient
plus tard ne change pas les difficultés déjà fixées.

## Bloquer un projet / une commune ou une description

Le cadenas (autorisation « Marchés > Blocage ») **bloque** ou **débloque**, sans motif :
- dans Marchés > Ajouter un marché, un **projet / une commune** (toutes ses descriptions, y compris celles ajoutées
  ensuite) ou une **description** ; on peut débloquer certaines descriptions d'un projet bloqué ;
- dans une **feuille**, la description d'une ligne (cadenas à droite de la ligne), sans passer par le Marché.

Comme pour un projet livré : plus de pointage (ni ajout, ni modification, ni suppression) et les lignes de feuille
passent en lecture seule, **sauf pour la personne qui a bloqué**, qui garde la main (« Bloqué par … »). Dans Mon temps,
les éléments bloqués sont grisés (« Bloqué ») ou masqués, selon le réglage de Paramètres > Livrable. Chaque blocage
est inscrit dans l'historique du Marché.

## Historique du Marché

Dans Marchés > Ajouter un marché, l'icône 📄 (« Historique ») d'une affaire, d'une prestation, d'un projet / commune ou
d'une description montre qui l'a **créé**, **modifié** ou **supprimé**, quand, et quels champs ont changé (ancienne →
nouvelle valeur), y compris les responsables, membres et rendements objectifs. Pour une affaire, la case « Inclure ses
projets / communes et leurs descriptions » donne l'historique complet. Tous les changements sont enregistrés, quelle que
soit leur source (formulaire, import, transfert, quantité changée depuis un pointage, recalcul Report DT).

## Transférer un projet / une commune vers une autre prestation

Dans Marchés > Ajouter un marché, l'icône ⇄ d'un projet le transfère vers une autre prestation de l'affaire, **sans
rien supprimer** : descriptions, pointages et lignes de feuille (avec toutes leurs données) le suivent. Choisissez la
nouvelle prestation et son rendement objectif ; la prestation est cochée pour l'affaire si besoin ; les lignes vont dans
la feuille de la nouvelle prestation (ou restent dans leur feuille, qui couvre alors aussi la nouvelle prestation) et
gardent une trace dans leur historique. Un projet livré verrouillé ne peut pas être transféré.

## Temps Estimatif Contrôle

Colonne des feuilles (entre « Statut de contrôle » et « Temps de contrôle ») : **Temps de prod × 20 %** (pourcentage
réglable dans Paramètres > Temps Estimatif). La cellule devient orange quand le Temps de contrôle s'en approche (même
marge que le Temps Estimatif) et rouge quand il le dépasse ; l'Employé, le Contrôleur et les responsables de l'affaire
sont alors notifiés, et la ligne apparaît dans « lignes à surveiller » de l'Accueil (étiquette « Contrôle »).

## Exports

L'export d'une feuille porte le **nom de la feuille** (fichier et onglet). Dans **Mes feuilles**, **Exporter tout**
exporte en un fichier les feuilles choisies : un onglet par feuille, ou un seul tableau avec une colonne « Feuille ».
Les exports Excel écrivent les colonnes numériques en **nombres** (feuilles : Quantité, Temps Estimatif, Temps de prod,
Rendement objectif / j, Rendement prod, Temps de contrôle, Note de qualité ; pointages : temps en heures).

## Type de membre et Tableau de suivi

- **Marchés > Type de membre** (droit « Marchés > Type de membre ») : choisissez une affaire pour voir ses membres
  actuels (permanents, renforts) et tout l'historique (ajouts, retraits, passages), avec la date et l'auteur ; export Excel.
- Dans les **feuilles**, la colonne **Type de membre** (décochée par défaut dans « Colonnes ») donne le type de
  l'Employé sur l'affaire à la date de début de la ligne ; dans **Mon temps** et le **Suivi**, celui de la personne à
  la date du pointage.
- **Tableau de suivi** (droit « Tableau de suivi ») : une ligne par projet / commune des affaires en cours (sauf
  « Pointage seulement ») — Num et Nom affaire, Prestation, Projet / Commune, nombre de **Descriptions**, **Statut**
  (les statuts de ses lignes avec leur nombre, filtre par statut), **Avancement** (moyenne de ses lignes de feuille),
  **Date de livraison initiale**, **Date de livraison**, **Créé par** et **Dernière modification**.

## Évolution : comprendre l'écart entre les deux courbes

Chaque description est placée à la **Date de début** de sa ligne de feuille, avec tout son temps de la courbe. Pour
les mêmes descriptions, une courbe qui ajoute du temps (ex. production + contrôle) reste donc en dessous de l'autre ;
elle ne passe au-dessus que si elle compte des descriptions **sans temps de l'autre courbe** (par exemple contrôlées
sans production pointée). Ces dates sont signalées (flèche orange) dans le panneau « Écart entre les courbes » ;
**cliquez une date** pour voir l'explication, la quantité et les heures de chaque courbe, et le détail par projet.

## Félicitations de livraison

Quand un projet / une commune devient **livré**, chaque personne qui a des données dessus (Employé, Contrôleur,
Employé reprise de ses lignes, et toute personne qui a pointé dessus) reçoit une notification et, à sa visite suivante,
une fenêtre avec **confettis** : un message pour tout le monde, puis un message personnel selon sa **note de rendement
moyenne** sur le projet (bon, moyen, faible). Les messages et les seuils se règlent dans **Paramètres > Messages de
livraison** ; un message est tiré au hasard dans la catégorie. Un clic sur la notification « 🎉 … est livré ! » rouvre
la fenêtre à tout moment.

## Rendement > Commune

Le rendement de chaque **projet / commune** comparé à **son** Rendement Objectif (choisi, ou calculé d'après la
quantité pour une prestation « À intervalle ») : **somme des quantités de ses descriptions travaillées ÷ somme de leur
temps × heures par jour** (rapport global : les grosses descriptions pèsent plus ; difficulté prise en compte). Le
graphique montre une barre par commune avec son objectif en pointillé ; le tableau détaille quantité, temps,
rendement, objectif et **rentabilité** (rendement ÷ objectif ; vert à 100 % et plus, orange de 80 à 100 %, rouge en
dessous), triable par rentabilité ou par nom. Mêmes filtres réactifs et mêmes tableaux que Globale ; export Excel.
Seules les descriptions qui ont du temps comptent dans le rendement.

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

## Le Rendement : filtres réactifs

Les listes de filtres se mettent à jour entre elles : cocher une personne ne laisse, dans Affaires, Prestations, Projets,
Descriptions, Mois et Commentaires, que les valeurs où elle a des données ; cocher une affaire ne laisse que ses
employés, etc. Dans une même liste, on peut toujours cocher plusieurs valeurs, et une valeur cochée reste affichée.

## Le Rendement : filtre Descriptions

Dans les cinq onglets du Rendement, la liste **Descriptions** (avec le projet entre parenthèses) filtre les données sur
les descriptions cochées (aucune = toutes). Chaque liste de filtres a **Tout cocher** et **Tout décocher** ; avec une
recherche en cours, ils ne concernent que les éléments trouvés.

## Le Rendement : permanents et renforts

Dans Globale, Évolution, Analyse, Réel vs Objectif et Évaluation Employé, la liste **Type de membre** (Permanent,
Renfort ; aucun coché = tous) filtre les données selon le type de chaque personne à la date du travail. Dans les
graphiques, le nom de chaque employé porte la couleur de son type (réglable dans Paramètres > Graphiques).
Une personne qui n'est pas membre en renfort de l'affaire (responsable, non-membre) compte comme permanente.

## Le Rendement

Les sous-onglets partagent les mêmes filtres (affaires, prestations, tâches, employés, statut, période sur la Date de début).
**Aucune affaire cochée = toutes** les affaires que vous pouvez voir : cocher seulement une prestation suffit pour un graphique.
Sous **Rentabilités**, les listes à cocher **Commentaires** et **Commentaires contrôle** proposent chaque commentaire
tel qu'écrit dans les feuilles, plus « Sans commentaire » : seules les lignes cochées comptent (aucune cochée : toutes). Si l'administrateur a activé la **Synchronisation des données** (Paramètres > Graphiques), les mêmes affaires et
prestations restent cochées d'un onglet à l'autre.

| Onglet | Ce qu'il montre |
|---|---|
| **Globale** | Rendement moyen par employé, quantités par employé, temps par tâche, rentabilités |
| **Evolution** | Deux courbes de rendement par date pointée (groupes de tâches), avec l'écart en % et sa tolérance |
| **Analyse** | Par employé et par mois : part du temps et rentabilité par affaire / prestation, zones (À garder, À revoir, Potentiel, Ponctuel) et signaux (Aide, En adaptation, Baisse soudaine) |
| **Réel vs Objectif** | Par employé, le réel face à son rendement objectif, et deux jauges |
| **Evaluation Employé** | Rendement moyen des employés mois par mois |

- La **rentabilité** vaut rendement ÷ objectif : 1,00 = objectif atteint, 2,00 = le double.
- Le tableau **Rendement objectif** se modifie pour un **aperçu** : rien n'est enregistré.
- Le choix **Source** (si l'administrateur l'a autorisé) : **Pointages + Feuilles** (normal), **Feuilles** (anciennes
  données sans pointage) ou **Pointages** (toutes les descriptions pointées, même sans feuille : la quantité revient à la
  personne qui a pointé le plus de Production, et seul son temps compte ; la période porte sur le premier jour pointé).
  Avec cette source, les histogrammes de Globale, Réel vs Objectif et Evaluation Employé montrent les **heures
  pointées** (H_Durée + HS) au lieu du rendement.

Les signaux de l'Analyse aident à poser une question ; ils ne remplacent pas un échange avec la personne.
