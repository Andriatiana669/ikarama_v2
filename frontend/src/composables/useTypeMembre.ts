// src/composables/useTypeMembre.ts
// Type de membre (Permanent / Renfort) dans le Rendement : options du filtre et couleurs réglables
// (Paramètres > Graphiques), lues une fois et partagées par les onglets.
import { ref } from 'vue'
import { parametresGraphiquesApi } from '@/api/rendements'

export const OPTIONS_TYPE_MEMBRE = [{ id: 'PERMANENT', nom: 'Permanent' }, { id: 'RENFORT', nom: 'Renfort' }]
const couleurs = ref({ PERMANENT: '#1E8A5A', RENFORT: '#E8590C' })
let charge = false

export function useTypeMembre() {
  if (!charge) {
    charge = true
    parametresGraphiquesApi.lire().then((p) => {
      couleurs.value = { PERMANENT: p.couleur_permanent ?? couleurs.value.PERMANENT, RENFORT: p.couleur_renfort ?? couleurs.value.RENFORT }
    }).catch(() => { charge = false })
  }
  /** Couleur du type de membre d'un employé (Permanent par défaut) */
  const couleur = (type?: string | null) => (type === 'RENFORT' ? couleurs.value.RENFORT : couleurs.value.PERMANENT)
  return { couleurs, couleur, options: OPTIONS_TYPE_MEMBRE }
}
