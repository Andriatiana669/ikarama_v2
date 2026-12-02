<!--
  Paramètres > Livrable (module « Paramètres > Livrable » ; règle : backend/marches/livrable.py).
    Un Projet / Commune entièrement livré (toutes ses lignes au statut qui « active la note de rendement ») est
    verrouillé : plus de pointage ni de saisie dans ses lignes de feuille. Cette page seule débloque ou rebloque.
-->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { livrablesApi } from '@/api'
import { sourceLocale } from '@/composables/sourceLocale'
import type { ChampFormulaire, Colonne } from '@/types'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'
import type { ProjetLivre } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import { formatDateHeure } from '@/utils/format'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import UiModale from '@/components/ui/UiModale.vue'

const toast = useToast()
const tableau = ref<{ recharger: () => void } | null>(null)
const journal = ref<Awaited<ReturnType<typeof livrablesApi.journal>>>([])
async function chargerJournal() {
  try {
    journal.value = await livrablesApi.journal()
  } catch (e) {
    toast.erreur(e)
  }
}
onMounted(chargerJournal)
function charger() {
  tableau.value?.recharger()
  chargerJournal()
}

// Le tableau des feuilles (pagination, filtres, colonnes, recherche, export) sur la liste des projets livrés
const lignes = async () => (await livrablesApi.lister({})).map((p) => ({ ...p, etat: p.verrouille ? 'Verrouillé' : 'Débloqué' }))
const source = sourceLocale(lignes, {
  recherche: ['projet', 'affaire', 'prestation'],
  filtres: { etat: (l, v) => (v === 'verrouille' ? l.verrouille : !l.verrouille) },
  exporter: (_p, colonnes, nom) => livrablesApi.exporter(colonnes, nom),
})
const colonnes: Colonne[] = [
  { cle: 'projet', libelle: 'Projet / Commune', triable: true },
  { cle: 'affaire', libelle: 'Affaire', triable: true },
  { cle: 'prestation', libelle: 'Prestation', triable: true },
  { cle: 'nb_descriptions', libelle: 'Descriptions', triable: true, alignement: 'droite' },
  { cle: 'date_livraison', libelle: 'Livraison initiale', triable: true },
  { cle: 'etat', libelle: 'État', triable: true },
  { cle: 'derniere_action', libelle: 'Dernière action', cleExport: false },
]
const filtres: ChampFormulaire[] = [
  { cle: 'etat', libelle: 'État', type: 'select', placeholder: 'Tous', options: [{ valeur: 'verrouille', libelle: 'Verrouillés' }, { valeur: 'debloque', libelle: 'Débloqués' }] },
]

// Débloquer : avec un motif (facultatif), inscrit au journal
const deblocage = ref<ProjetLivre | null>(null)
const motif = ref('')
const ouvert = ref(false)
function demanderDeblocage(p: ProjetLivre) {
  deblocage.value = p
  motif.value = ''
  ouvert.value = true
}
async function debloquer() {
  if (!deblocage.value) return
  try {
    await livrablesApi.debloquer(deblocage.value.id, motif.value)
    toast.succes(`« ${deblocage.value.projet} » débloqué : pointages et feuilles à nouveau modifiables`)
    ouvert.value = false
    await charger()
  } catch (e) {
    toast.erreur(e)
  }
}
async function rebloquer(p: ProjetLivre) {
  try {
    await livrablesApi.rebloquer(p.id)
    toast.succes(`« ${p.projet} » rebloqué`)
    await charger()
  } catch (e) {
    toast.erreur(e)
  }
}
const dateCourte = (d: string | null) => (d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : '—')
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Livrable"
      description="Un projet / une commune entièrement livré (toutes ses lignes au statut qui « active la note de rendement ») est verrouillé : plus de pointage, plus de saisie dans ses lignes de feuille. Seule cette page le débloque ou le rebloque." />

    <TableauDonnees ref="tableau" titre="Projets livrés" icone="box-seam" cle-stockage="parametres-livrable" :source="source"
      :colonnes="colonnes" :filtres="filtres" :taille-page="25" :cliquable="false" placeholder-recherche="Projet, affaire, prestation"
      vide-titre="Aucun projet livré" vide-texte="Un projet apparaît ici quand toutes ses lignes de feuille sont au statut qui active la note de rendement.">
      <template #cellule-projet="{ ligne }"><span class="gras">{{ ligne.projet }}</span></template>
      <template #cellule-date_livraison="{ ligne }">{{ dateCourte(ligne.date_livraison) }}</template>
      <template #cellule-etat="{ ligne }">
        <span v-if="ligne.verrouille" class="etat verrou"><i class="bi bi-lock-fill" aria-hidden="true" /> Verrouillé</span>
        <span v-else class="etat ouvert"><i class="bi bi-unlock-fill" aria-hidden="true" /> Débloqué</span>
      </template>
      <template #cellule-derniere_action="{ ligne }">
        <span v-if="ligne.derniere_action" class="texte-xs">{{ ligne.derniere_action.action }} par {{ ligne.derniere_action.auteur }},
          {{ formatDateHeure(ligne.derniere_action.date) }}<span v-if="ligne.derniere_action.motif" class="texte-doux"> « {{ ligne.derniere_action.motif }} »</span></span>
        <span v-else class="texte-leger">—</span>
      </template>
      <template #actions-ligne="{ ligne }">
        <template v-if="ligne.modifiable">
          <UiBouton v-if="ligne.verrouille" petit icone="unlock" @click.stop="demanderDeblocage(ligne)">Débloquer</UiBouton>
          <UiBouton v-else petit variante="primaire" icone="lock" @click.stop="rebloquer(ligne)">Rebloquer</UiBouton>
        </template>
      </template>
    </TableauDonnees>

    <section v-if="journal.length" class="carte carte-corps">
      <h2 class="titre-section"><i class="bi bi-clock-history" aria-hidden="true" /> Journal</h2>
      <ul class="journal">
        <li v-for="(j, i) in journal" :key="i">
          <span class="gras">{{ j.action }}</span> : {{ j.projet }} <span class="texte-doux">({{ j.affaire }})</span>
          par {{ j.auteur }}, {{ formatDateHeure(j.date) }}<span v-if="j.motif" class="texte-doux"> — « {{ j.motif }} »</span>
        </li>
      </ul>
    </section>

    <UiModale v-model="ouvert" :titre="deblocage ? `Débloquer « ${deblocage.projet} »` : 'Débloquer'" taille="petite">
      <form class="pile" @submit.prevent="debloquer">
        <p class="texte-petit">Les pointages et les lignes de feuille de ce projet redeviennent modifiables, jusqu’à ce qu’il soit rebloqué.</p>
        <label class="champ"><span class="champ-libelle">Motif (facultatif, inscrit au journal)</span>
          <input v-model="motif" class="saisie" maxlength="300" placeholder="ex. Correction demandée par le client" /></label>
        <div class="boutons"><UiBouton @click="ouvert = false">Annuler</UiBouton><UiBouton type="submit" variante="primaire" icone="unlock">Débloquer</UiBouton></div>
      </form>
    </UiModale>
  </div>
</template>

<style scoped>
.barre { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--e3); padding: var(--e3); }
.recherche { flex: 1; max-width: 480px; }
.bascule { display: inline-flex; height: 36px; border: 1px solid var(--bordure-forte); border-radius: var(--rayon); overflow: hidden; }
.bascule button { padding: 0 14px; border: none; border-left: 1px solid var(--bordure); background: var(--surface); font-weight: 600; color: var(--texte-doux); cursor: pointer; }
.bascule button:first-child { border-left: none; }
.bascule button.actif { background: var(--marine); color: #fff; }
.livrables { width: 100%; border-collapse: collapse; font-size: var(--taille-s); }
.livrables th { padding: 10px; background: var(--marine); color: #fff; text-align: left; font-weight: 600; }
.livrables td { padding: 8px 10px; border-bottom: 1px solid var(--bordure); vertical-align: middle; }
.livrables tr.debloque td { background: color-mix(in srgb, #f59e0b 6%, var(--surface)); }
.droite { text-align: right !important; }
.etat { display: inline-flex; align-items: center; gap: 4px; padding: 2px 10px; border-radius: 999px; font-size: var(--taille-xs); font-weight: 700; }
.etat.verrou { background: var(--marine-pale); color: var(--marine); }
.etat.ouvert { background: color-mix(in srgb, #f59e0b 18%, var(--surface)); color: #b45309; }
.actions { text-align: right; white-space: nowrap; }
.titre-section { display: flex; align-items: center; gap: var(--e2); font-size: var(--taille-m); color: var(--marine); margin-bottom: var(--e2); }
.journal { list-style: none; display: flex; flex-direction: column; gap: 6px; font-size: var(--taille-s); }
.boutons { display: flex; justify-content: flex-end; gap: var(--e2); }
</style>
