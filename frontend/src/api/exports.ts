// Paramètres > Exports automatiques
import apiClient from './client'

export interface ParametresExports {
  actif: boolean
  heure: string
  base: boolean
  feuilles: boolean
  feuilles_presentation: 'onglets' | 'tableau'
  pointages: boolean
  pointages_periode: 'tout' | 'veille' | 'semaine' | 'mois'
  tableau_suivi: boolean
  conservation_jours: number
  /** Emplacements (réglés sur le serveur, non modifiables ici) : sauvegardes de la base et fichiers Excel */
  destinations: Record<'base' | 'excel', { dossier: string; ok: boolean; probleme: string }>
}
export interface ExecutionExport {
  id: number
  debut: string
  fin: string | null
  statut: 'EN_COURS' | 'REUSSI' | 'ECHEC'
  statut_libelle: string
  manuel: boolean
  fichiers: { nom: string; taille: number }[]
  message: string
}
export const exportsApi = {
  parametres: async (): Promise<ParametresExports> => (await apiClient.get('/exports/parametres/')).data,
  enregistrer: async (d: Partial<ParametresExports>): Promise<ParametresExports> => (await apiClient.put('/exports/parametres/', d)).data,
  journal: async (): Promise<ExecutionExport[]> => (await apiClient.get('/exports/journal/')).data,
  lancer: async () => (await apiClient.post('/exports/lancer/')).data,
}
