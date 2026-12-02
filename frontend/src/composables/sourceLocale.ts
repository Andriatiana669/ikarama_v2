// src/composables/sourceLocale.ts
// « Source » pour TableauDonnees (le tableau des feuilles) à partir d'une liste chargée en une fois :
// recherche, tri (?ordering=cle ou -cle), filtres (mêmes clés que les lignes) et pagination dans le navigateur.
import type { Page } from '@/types'

type Ligne = Record<string, unknown>
type Parametres = Record<string, unknown>

export function sourceLocale<T extends Ligne>(
  charger: () => Promise<T[]>,
  options: {
    /** Champs dans lesquels chercher le texte de la recherche */
    recherche: (keyof T & string)[]
    /** Export Excel (colonnes affichées) */
    exporter?: (p: Parametres, colonnes: { cle: string; libelle: string }[], nom: string) => Promise<void>
    /** Filtres particuliers : clé du filtre -> test sur la ligne */
    filtres?: Record<string, (ligne: T, valeur: string) => boolean>
    /** Regroupement toujours appliqué avant le tri choisi (valeurs vides en dernier) */
    grouper?: (ligne: T) => string
  },
) {
  const sansAccents = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  async function lister(p: Parametres = {}): Promise<Page<T>> {
    let lignes = await charger()
    const texte = sansAccents(String(p.search ?? '').trim())
    if (texte) lignes = lignes.filter((l) => options.recherche.some((c) => sansAccents(String(l[c] ?? '')).includes(texte)))
    for (const [cle, test] of Object.entries(options.filtres ?? {})) {
      const valeur = p[cle]
      if (valeur !== undefined && valeur !== null && valeur !== '') lignes = lignes.filter((l) => test(l, String(valeur)))
    }
    const tri = String(p.ordering ?? '')
    if (tri || options.grouper) {
      const cle = tri.replace(/^-/, '')
      const sens = tri.startsWith('-') ? -1 : 1
      lignes = [...lignes].sort((a, b) => {
        if (options.grouper) {
          const ga = options.grouper(a), gb = options.grouper(b)
          if (ga !== gb) return !ga ? 1 : !gb ? -1 : ga.localeCompare(gb)
        }
        if (!tri) return 0
        const x = a[cle], y = b[cle]
        if (x === y) return 0
        if (x === null || x === undefined || x === '') return 1
        if (y === null || y === undefined || y === '') return -1
        return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'fr', { numeric: true })) * sens
      })
    }
    const taille = Number(p.page_size ?? 25)
    const page = Number(p.page ?? 1)
    return { count: lignes.length, next: null, previous: null, results: lignes.slice((page - 1) * taille, page * taille) }
  }
  return { lister, exporter: options.exporter }
}
