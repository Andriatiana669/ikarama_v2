<!--
  Tableau de suivi (module « Tableau de suivi » ; backend/marches/tableau_suivi.py) : une ligne par projet / commune
  des affaires en cours (sauf « Pointage seulement »). Statut = les statuts de ses lignes avec leur nombre. Description = nombre de descriptions ; Avancement = moyenne de l'avancement des lignes de
  feuille ; Créé par = l'auteur du projet ; Dernière modification = la plus récente de ses lignes (toutes au survol).
-->
<script setup lang="ts">
import { onMounted, reactive } from 'vue'
import { statutsApi, tableauSuiviApi } from '@/api'
import { sourceLocale } from '@/composables/sourceLocale'
import { useAuthStore } from '@/store/auth'
import type { ChampFormulaire, Colonne } from '@/types'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'

const auth = useAuthStore()
type Modif = { par: string; le: string }
const source = sourceLocale(tableauSuiviApi.lister, {
  recherche: ['num_affaire', 'nom_affaire', 'prestation', 'projet', 'statut_nom', 'cree_par'],
  filtres: {
    // Statut : projets ayant au moins une ligne à ce statut
    statut: (l, v) => {
      const liste = (l.statuts as { nom: string }[]) ?? []
      return v === 'aucun' ? !liste.length : liste.some((x) => x.nom === v)
    },
    avancement: (l, v) => {
      const a = typeof l.avancement === 'number' ? l.avancement : null
      return v === 'aucun' ? a === null : v === 'termine' ? a === 100 : v === 'en_cours' ? a !== null && a > 0 && a < 100 : a === 0
    },
  },
  exporter: auth.peut('exporter', 'tableau_suivi') ? (_p, colonnes, nom) => tableauSuiviApi.exporter(colonnes, nom) : undefined,
})
const colonnes: Colonne[] = [
  { cle: 'num_affaire', libelle: 'Num affaire', triable: true },
  { cle: 'nom_affaire', libelle: 'Nom affaire', triable: true },
  { cle: 'prestation', libelle: 'Prestation', triable: true },
  { cle: 'projet', libelle: 'Projet / Commune', triable: true },
  { cle: 'nb_descriptions', libelle: 'Description', triable: true, alignement: 'droite', nombre: true },
  { cle: 'statut_nom', libelle: 'Statut', triable: true },
  { cle: 'avancement', libelle: 'Avancement', triable: true, alignement: 'droite', nombre: true },
  { cle: 'date_livraison_initiale', libelle: 'Date de livraison initiale', triable: true, cleExport: 'date_livraison_initiale_texte' },
  { cle: 'date_livraison', libelle: 'Date de livraison', triable: true, cleExport: 'date_livraison_texte' },
  { cle: 'cree_par', libelle: 'Créé par', triable: true },
  { cle: 'derniere_modification_le', libelle: 'Dernière modification', triable: true, cleExport: 'derniere_modification_texte' },
]
// Filtre Statut : les statuts du Marché
const optionsStatut = reactive<{ valeur: string; libelle: string }[]>([])
onMounted(async () => {
  try {
    const page = await statutsApi.lister({ page_size: 200 })
    const noms = (page.results ?? page) as { nom: string }[]
    optionsStatut.splice(0, optionsStatut.length, ...noms.map((x) => ({ valeur: x.nom, libelle: x.nom })), { valeur: 'aucun', libelle: 'Sans ligne de feuille' })
  } catch {
    // pas de filtre de statut
  }
})
const filtres: ChampFormulaire[] = [
  { cle: 'statut', libelle: 'Statut', type: 'choix', placeholder: 'Tous', options: optionsStatut },
  { cle: 'avancement', libelle: 'Avancement', type: 'select', placeholder: 'Tous', options: [
    { valeur: 'zero', libelle: '0 %' }, { valeur: 'en_cours', libelle: 'En cours (1 à 99 %)' }, { valeur: 'termine', libelle: '100 %' },
    { valeur: 'aucun', libelle: 'Sans ligne de feuille' }] },
]
const jour = (d: unknown) => (typeof d === 'string' && d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : '—')
const date = (d: string) => new Date(d).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
const liste = (m: unknown) => (m as Modif[]) ?? []
</script>

<template>
  <div class="page page-large pile">
    <EnTetePage titre="Tableau de suivi" description="Le suivi par projet / commune des affaires en cours : statut, avancement, créateur et dernières modifications." />
    <TableauDonnees titre="Projets / Communes" icone="clipboard-data" cle-stockage="tableau-suivi" :source="source" :colonnes="colonnes" :filtres="filtres"
      :taille-page="25" :cliquable="false" placeholder-recherche="Affaire, prestation, projet, statut, créateur" vide-titre="Aucun projet / commune">
      <template #cellule-projet="{ ligne }"><span class="gras">{{ ligne.projet }}</span></template>
      <template #cellule-nb_descriptions="{ ligne }"><span class="compte">{{ ligne.nb_descriptions }}</span></template>
      <template #cellule-statut_nom="{ ligne }">
        <span v-if="(ligne.statuts as unknown[])?.length" class="statuts">
          <span v-for="x in (ligne.statuts as { nom: string; couleur: string; nombre: number }[])" :key="x.nom" class="statut"
            :style="{ background: x.couleur || undefined }">{{ x.nom }} <strong>{{ x.nombre }}</strong></span>
        </span>
        <span v-else class="texte-leger">—</span>
      </template>
      <template #cellule-date_livraison_initiale="{ ligne }">{{ jour(ligne.date_livraison_initiale) }}</template>
      <template #cellule-date_livraison="{ ligne }">{{ jour(ligne.date_livraison) }}</template>
      <template #cellule-avancement="{ ligne }">
        <span v-if="typeof ligne.avancement === 'number'" class="avancement">
          <span class="barre"><span :style="{ width: `${ligne.avancement}%` }" :class="{ fini: ligne.avancement === 100 }" /></span>
          {{ (ligne.avancement as number).toLocaleString('fr-FR') }} %
        </span>
        <span v-else class="texte-leger">—</span>
      </template>
      <template #cellule-derniere_modification_le="{ ligne }">
        <span v-if="liste(ligne.derniere_modification).length" class="modif"
          :title="liste(ligne.derniere_modification).map((m) => `${m.par || '—'} le ${date(m.le)}`).join('\n')">
          <span class="gras">{{ liste(ligne.derniere_modification)[0]!.par || '—' }}</span>
          <span class="texte-xs texte-doux">{{ date(liste(ligne.derniere_modification)[0]!.le) }}</span>
          <span v-if="liste(ligne.derniere_modification).length > 1" class="plus">+{{ liste(ligne.derniere_modification).length - 1 }}</span>
        </span>
        <span v-else class="texte-leger">—</span>
      </template>
    </TableauDonnees>
    <p class="texte-xs texte-doux">Dernière modification : la plus récente des lignes de feuille du projet ; survolez pour voir les autres.</p>
  </div>
</template>

<style scoped>
.page-large { max-width: none; }
.compte { display: inline-block; min-width: 28px; padding: 1px 8px; border-radius: 999px; background: var(--marine-pale); color: var(--marine); font-weight: 800; text-align: center; }
.statuts { display: inline-flex; flex-wrap: wrap; gap: 4px; }
.statut { display: inline-block; padding: 2px 10px; border-radius: 999px; background: var(--texte-doux); color: #fff; font-size: var(--taille-xs); font-weight: 700; white-space: nowrap; }
.avancement { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.barre { width: 70px; height: 7px; border-radius: 999px; background: var(--surface-douce); overflow: hidden; }
.barre span { display: block; height: 100%; background: var(--marine-clair); }
.barre span.fini { background: var(--succes); }
.modif { display: inline-flex; align-items: baseline; gap: 6px; cursor: help; }
.plus { padding: 0 6px; border-radius: 999px; background: var(--marine-pale); color: var(--marine); font-size: var(--taille-xs); font-weight: 700; }
</style>
