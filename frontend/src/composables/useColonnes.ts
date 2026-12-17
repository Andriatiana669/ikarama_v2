// src/composables/useColonnes.ts
// Colonnes affichées d'un tableau, mémorisées dans le navigateur (bouton « Colonnes »).
// Les colonnes déjà connues sont mémorisées aussi : une NOUVELLE colonne « masquée par défaut » arrive décochée,
// même chez quelqu'un qui avait déjà réglé ses colonnes.
import { computed, ref, watch } from 'vue'
import type { Colonne } from '@/types'

/** Colonnes ajoutées avant la mémorisation des « colonnes connues » : masquées une fois chez ceux qui avaient un réglage */
const NOUVELLES_COLONNES = ['type_membre', 'difficulte']
/** Colonnes devenues « masquées par défaut » après avoir été visibles : masquées UNE fois chez tout le monde */
const A_MASQUER_UNE_FOIS = ['difficulte']

export function useColonnes(cleStockage: string, colonnes: () => Colonne[]) {
  const cle = `ika_colonnes_${cleStockage}`
  const cleConnues = `${cle}_connues`
  const lire = (c: string): string[] | null => {
    try {
      return JSON.parse(localStorage.getItem(c) || 'null')
    } catch {
      return null
    }
  }
  const parDefaut = () => colonnes().filter((c) => c.masqueeParDefaut).map((c) => c.cle)
  const memorisees = lire(cle)
  let depart = memorisees ?? parDefaut()
  if (memorisees) {
    // Réglage déjà mémorisé : les colonnes apparues depuis prennent leur réglage par défaut
    const connues = lire(cleConnues)
    const nouvelles = connues ? parDefaut().filter((c) => !connues.includes(c)) : parDefaut().filter((c) => NOUVELLES_COLONNES.includes(c))
    depart = [...depart, ...nouvelles.filter((c) => !depart.includes(c))]
  }
  // Masquer une fois (puis chacun reste libre de la réafficher)
  const cleUneFois = `${cle}_masquees_une_fois`
  const dejaMasquees = lire(cleUneFois) ?? []
  const aMasquer = parDefaut().filter((c) => A_MASQUER_UNE_FOIS.includes(c) && !dejaMasquees.includes(c))
  if (aMasquer.length) {
    depart = [...depart, ...aMasquer.filter((c) => !depart.includes(c))]
    localStorage.setItem(cleUneFois, JSON.stringify([...dejaMasquees, ...aMasquer]))
  }
  const masquees = ref<string[]>(depart)
  const memoriser = () => {
    localStorage.setItem(cle, JSON.stringify(masquees.value))
    localStorage.setItem(cleConnues, JSON.stringify(colonnes().map((c) => c.cle)))
  }
  watch(masquees, memoriser, { deep: true })
  if (memorisees) memoriser()

  const visibles = computed(() => colonnes().filter((c) => !masquees.value.includes(c.cle)))

  function basculer(cleColonne: string) {
    if (masquees.value.includes(cleColonne)) masquees.value = masquees.value.filter((c) => c !== cleColonne)
    else if (visibles.value.length > 1) masquees.value = [...masquees.value, cleColonne] // au moins une colonne
  }

  const reinitialiser = () => (masquees.value = parDefaut())

  return { masquees, visibles, basculer, reinitialiser }
}
