// Paramètres > Citations : la liste dans laquelle la citation du jour de l'Accueil est tirée au hasard
import apiClient from './client'

/** Durée pendant laquelle chacun garde la même citation */
export interface ParametresCitations { duree: number; unite: 'ouverture' | 'minutes' | 'heures' | 'jours' }
export interface Citation { id: number; texte: string; auteur: string; actif: boolean }
export const citationsApi = {
  lister: async (): Promise<{ citations: Citation[]; du_jour: Omit<Citation, 'actif'> | null; parametres: ParametresCitations }> =>
    (await apiClient.get('/citations/')).data,
  enregistrerParametres: async (d: ParametresCitations): Promise<ParametresCitations> => (await apiClient.put('/citations/parametres/', d)).data,
  ajouter: async (texte: string, auteur: string): Promise<Citation> => (await apiClient.post('/citations/', { texte, auteur })).data,
  modifier: async (id: number, d: Partial<Citation>): Promise<Citation> => (await apiClient.patch(`/citations/${id}/`, d)).data,
  supprimer: async (id: number) => {
    await apiClient.delete(`/citations/${id}/`)
  },
}
