import apiClient from './client'
// src/api/marches.ts
import { creerRessource, telecharger } from './ressource'
import type { Affaire, DescriptionProjet, ElementCatalogue, Identifiant, Prestation, Projet } from '@/types'

const affaires = creerRessource<Affaire>('/marches/affaires/')
export const affairesApi = {
  ...affaires,
  /** Coche / décoche une prestation pour l'affaire */
  cocherPrestation: (affaire: Identifiant, prestation: Identifiant, coche: boolean) =>
    affaires.action<{ coche: boolean }>(affaire, 'prestations', { prestation, coche }),
  /** Réservé aux responsables de l'affaire (et aux administrateurs) */
  modifierMembres: (affaire: Identifiant, permanents: Identifiant[], renforts: Identifiant[]) =>
    affaires.action<Affaire>(affaire, 'membres', { membres_permanents: permanents, membres_renfort: renforts }),
  /** Ajouts, retraits et passages permanent <-> renfort des membres */
  historiqueMembres: async (affaire: Identifiant): Promise<{ date: string; employe: string; employe_id: number; action: string
    ancien_type: string; nouveau_type: string; auteur: string }[]> => (await apiClient.get(`/marches/affaires/${affaire}/historique-membres/`)).data,
  desarchiver: (affaire: Identifiant) => affaires.action<Affaire>(affaire, 'desarchiver'),
  /** Suppression définitive (refusée s'il reste des prestations cochées, projets ou descriptions) */
  supprimerDefinitivement: (affaire: Identifiant) => affaires.action<void>(affaire, 'supprimer'),
}

export const prestationsApi = creerRessource<Prestation>('/marches/prestations/')

/** La quantité d'un projet est calculée : somme des quantités de ses descriptions */
export const projetsApi = creerRessource<Projet>('/marches/projets/')

export const tachesApi = creerRessource<ElementCatalogue>('/marches/taches/')
export const statutsApi = creerRessource<ElementCatalogue>('/marches/statuts/')

/** Descriptions d'un projet : toujours lister avec { projet: id } */
export const descriptionsApi = creerRessource<DescriptionProjet>('/marches/descriptions/')

// ------------------------------------------------------------------
// Marchés > Durée estimatif (temps par Projet / Commune, réparti sur les ressources disponibles)
// ------------------------------------------------------------------
export interface ProjetDuree {
  id: Identifiant
  nom: string
  affaire: string
  num_affaire: string
  prestation: string
  unite: string
  rendement_objectif: number | null
  nb_descriptions: number
  quantite: number
  quantite_restante: number
  /** Temps estimatif d'une personne seule (heures) : quantité ÷ objectif × heures par jour */
  temps_heures: number | null
  temps_restant_heures: number | null
  date_livraison: string | null
}
type Option = { id: Identifiant; nom: string; detail?: string }
export interface DureeEstimative {
  heures_par_jour: number
  projets: ProjetDuree[]
  options: { affaires: Option[]; prestations: Option[]; rendements: Option[]; descriptions: Option[]; statuts: Option[] }
}
export const dureeEstimativeApi = {
  charger: async (filtres: Record<string, string>): Promise<DureeEstimative> =>
    (await apiClient.get('/marches/duree-estimative/', { params: filtres })).data,
  exporter: async (filtres: Record<string, string>, ressources: Record<string, number>, unite: 'jours' | 'heures') => {
    const { data } = await apiClient.get('/marches/duree-estimative/exporter/', {
      params: { ...filtres, ressources: JSON.stringify(ressources), unite }, responseType: 'blob' })
    telecharger(data, 'Duree_estimatif.xlsx')
  },
}

// Paramètres > Configurations Responsables : groupes de personnes ajoutés d'un coup dans le champ Responsables
export interface ConfigurationResponsables {
  id: Identifiant
  nom: string
  personnes: Identifiant[]
  personnes_details: import('@/types').EmployeResume[]
  par_defaut: boolean
  modifie_le?: string
}
export const configurationsResponsablesApi = creerRessource<ConfigurationResponsables>('/marches/configurations-responsables/')

// Paramètres > Livrable : projets entièrement livrés (verrouillés), débloquer / rebloquer
export interface ProjetLivre {
  id: Identifiant
  projet: string
  affaire: string
  prestation: string
  nb_descriptions: number
  date_livraison: string | null
  verrouille: boolean
  modifiable: boolean
  derniere_action: { action: string; auteur: string; date: string; motif: string } | null
}
export const livrablesApi = {
  lister: async (params: { recherche?: string; etat?: string }): Promise<ProjetLivre[]> => (await apiClient.get('/marches/livrables/', { params })).data,
  debloquer: async (id: Identifiant, motif: string) => (await apiClient.post(`/marches/livrables/${id}/debloquer/`, { motif })).data,
  rebloquer: async (id: Identifiant) => (await apiClient.post(`/marches/livrables/${id}/rebloquer/`)).data,
  /** Projets livrés : affichés (grisés) dans le pointage, ou masqués */
  parametres: async (): Promise<{ afficher_dans_pointage: boolean; afficher_bloques_dans_pointage: boolean }> =>
    (await apiClient.get('/marches/livrables/parametres/')).data,
  enregistrerParametres: async (d: { afficher_dans_pointage?: boolean; afficher_bloques_dans_pointage?: boolean }) =>
    (await apiClient.put('/marches/livrables/parametres/', d)).data,
  exporter: async (colonnes: { cle: string; libelle: string }[], nom: string) => {
    const { data } = await apiClient.get('/marches/livrables/exporter/', { params: { colonnes: JSON.stringify(colonnes) }, responseType: 'blob' })
    telecharger(data, `${nom}.xlsx`)
  },
  journal: async (): Promise<{ date: string; action: string; projet: string; affaire: string; auteur: string; motif: string }[]> =>
    (await apiClient.get('/marches/livrables/journal/')).data,
}

// Tableau Livraison (modules stricts) : Type de paiement, Livraison SharePoint, Livraison
/** Les quatre tableaux Livraison SharePoint */
export type CodeSharepoint = 'carto' | 'dg' | 'gc' | 'rh'
export type TableauLivraison = 'types-paiement' | 'livraison' | `sharepoint-${CodeSharepoint}`
export interface HistoriqueSharepoint { date: string; projet: string; projet_id: number; affaire: string; libelle: string
  ancienne_valeur: string; nouvelle_valeur: string; auteur: string }
export interface DonneeTableau { id: number; categorie: string; valeur: string; ordre: number }
export interface ParametresTableauLivraison { couleur_positive: string; couleur_negative: string; couleur_zero: string; couleurs_factures: string[]
  /** Livrables (contrôle) : type de paiement (FIXE, HORAIRE, QUANTITE, AUCUN) -> QUANTITE, TEMPS, FORFAIT ou VIDE */
  livrables?: Record<string, string>
  sources_livrables?: Record<string, string> }
export const tableauLivraisonApi = {
  lister: async <T = Record<string, unknown>>(tableau: TableauLivraison): Promise<T[]> =>
    (await apiClient.get(`/marches/tableau-livraison/${tableau}/`)).data,
  exporter: async (tableau: TableauLivraison, colonnes: { cle: string; libelle: string }[], nom: string) => {
    const { data } = await apiClient.get(`/marches/tableau-livraison/${tableau}/exporter/`,
      { params: { colonnes: JSON.stringify(colonnes) }, responseType: 'blob' })
    telecharger(data, `${nom}.xlsx`)
  },
  modifierTypePaiement: async (prestation: Identifiant, type_paiement: string) =>
    (await apiClient.patch(`/marches/tableau-livraison/types-paiement/${prestation}/`, { type_paiement })).data,
  /** Livraison SharePoint : saisie d'une ligne (renvoie la ligne recalculée) */
  modifierSharepoint: async (tableau: TableauLivraison, projet: Identifiant, donnees: Record<string, unknown>): Promise<Record<string, unknown>> =>
    (await apiClient.patch(`/marches/tableau-livraison/${tableau}/${projet}/`, donnees)).data,
  /** Historique d'un tableau Livraison SharePoint (une ligne si projet est donné) */
  historique: async (tableau: TableauLivraison, projet?: Identifiant): Promise<HistoriqueSharepoint[]> =>
    (await apiClient.get(`/marches/tableau-livraison/${tableau}/historique/`, { params: { projet } })).data,
  /** Type de paiement : type et / ou tableau SharePoint d'une prestation */
  modifierPrestation: async (prestation: Identifiant, donnees: { type_paiement?: string; tableau_sharepoint?: string }) =>
    (await apiClient.patch(`/marches/tableau-livraison/types-paiement/${prestation}/`, donnees)).data,
  /** Couleurs de la Différence et des groupes « Factures » (Tableau Livraison > Données) */
  parametres: async (): Promise<ParametresTableauLivraison> => (await apiClient.get('/marches/tableau-livraison/parametres/')).data,
  enregistrerParametres: async (d: Partial<ParametresTableauLivraison>): Promise<ParametresTableauLivraison> =>
    (await apiClient.put('/marches/tableau-livraison/parametres/', d)).data,
  /** Tableau Livraison > Données : listes de choix (agences) */
  donnees: async (categorie = 'AGENCE'): Promise<DonneeTableau[]> => (await apiClient.get('/marches/tableau-livraison/donnees/', { params: { categorie } })).data,
  ajouterDonnee: async (valeur: string, categorie = 'AGENCE'): Promise<DonneeTableau> =>
    (await apiClient.post('/marches/tableau-livraison/donnees/', { valeur, categorie })).data,
  modifierDonnee: async (id: number, valeur: string): Promise<DonneeTableau> => (await apiClient.patch(`/marches/tableau-livraison/donnees/${id}/`, { valeur })).data,
  supprimerDonnee: async (id: number) => {
    await apiClient.delete(`/marches/tableau-livraison/donnees/${id}/`)
  },
}

/** Les agences (Tableau Livraison > Données) pour le formulaire d'affaire : lisible par tous */
export const agencesApi = async (): Promise<{ id: number; valeur: string }[]> => (await apiClient.get('/marches/agences/')).data

// Marchés > Type de membre : historique des membres d'une affaire
export interface HistoriqueTypeMembre { date: string; employe: string; employe_id: number; nom_affiche: string; action: string; code_action: string
  ancien_type: string; nouveau_type: string; auteur: string }
export const typeMembreApi = {
  affaires: async (): Promise<{ id: number; nom: string; actif: boolean }[]> => (await apiClient.get('/marches/type-membre/affaires/')).data,
  lire: async (affaire: Identifiant): Promise<{ affaire: { id: number; nom: string; actif: boolean }; permanents: import('@/types').EmployeResume[]
    renforts: import('@/types').EmployeResume[]; historique: HistoriqueTypeMembre[] }> =>
    (await apiClient.get('/marches/type-membre/', { params: { affaire } })).data,
  exporter: async (affaire: Identifiant, nom: string) => {
    const { data } = await apiClient.get('/marches/type-membre/exporter/', { params: { affaire }, responseType: 'blob' })
    telecharger(data, `Type de membre - ${nom}.xlsx`)
  },
}

// Tableau de suivi : une ligne par projet / commune
export const tableauSuiviApi = {
  lister: async (): Promise<(Record<string, unknown> & { id: number })[]> => (await apiClient.get('/marches/tableau-suivi/')).data,
  exporter: async (colonnes: { cle: string; libelle: string }[], nom: string) => {
    const { data } = await apiClient.get('/marches/tableau-suivi/exporter/', { params: { colonnes: JSON.stringify(colonnes) }, responseType: 'blob' })
    telecharger(data, `${nom}.xlsx`)
  },
}

// Félicitations de livraison (message + confettis) et Paramètres > Messages de livraison
export interface Felicitation { id: number; projet: string; affaire: string; prestation: string; categorie: string; note: number | null
  message_general: string; message_personnel: string; date: string }
export interface MessageLivraison { id: number; categorie: 'GENERAL' | 'BON' | 'MOYEN' | 'FAIBLE'; texte: string; actif: boolean }
export const felicitationsApi = {
  miennes: async (projet?: number | string): Promise<Felicitation[]> =>
    (await apiClient.get('/marches/felicitations/', { params: projet ? { projet } : {} })).data,
  vue: async (id: number) => {
    await apiClient.post(`/marches/felicitations/${id}/vue/`)
  },
  messages: async (): Promise<MessageLivraison[]> => (await apiClient.get('/marches/messages-livraison/')).data,
  ajouter: async (categorie: string, texte: string): Promise<MessageLivraison> => (await apiClient.post('/marches/messages-livraison/', { categorie, texte })).data,
  modifier: async (id: number, d: Partial<MessageLivraison>): Promise<MessageLivraison> => (await apiClient.patch(`/marches/messages-livraison/${id}/`, d)).data,
  supprimer: async (id: number) => {
    await apiClient.delete(`/marches/messages-livraison/${id}/`)
  },
  parametres: async (): Promise<{ actif: boolean; seuil_bon: number; seuil_moyen: number }> => (await apiClient.get('/marches/messages-livraison/parametres/')).data,
  enregistrerParametres: async (d: { actif?: boolean; seuil_bon?: number; seuil_moyen?: number }) =>
    (await apiClient.put('/marches/messages-livraison/parametres/', d)).data,
}

// Historique du Marché : qui a créé, modifié ou supprimé une affaire, une prestation, un projet, une description
export interface EntreeHistoriqueMarche { date: string; type: string; objet: string; action: string; code_action: string; auteur: string
  changements: { champ: string; libelle: string; ancien: string; nouveau: string }[] }
export const historiqueMarcheApi = async (type: 'affaire' | 'prestation' | 'projet' | 'description', id: Identifiant, contenu = false)
  : Promise<EntreeHistoriqueMarche[]> =>
  (await apiClient.get('/marches/historique/', { params: { type, id, ...(contenu ? { contenu: 1 } : {}) } })).data
