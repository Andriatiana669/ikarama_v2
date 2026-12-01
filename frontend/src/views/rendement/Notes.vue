<!--
  Rendement > Notes (calculs : backend/rendements/notes.py ; module « Rendement > Notes » de Paramètres > Autorisation).
    Moyennes des Notes de rendement et de qualité des lignes de feuille, par employé et par affaire (lignes où la
    personne est « Employé », lignes notées seulement). Par défaut chacun ne voit que lui-même ; un rôle élargit.
    Filtres (aucune case cochée = tout) : Affaires, Prestations, Projets / Communes, Liste des employés.
    L'œil affiche le détail : moyennes par prestation, puis chaque ligne de feuille.
-->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { watchDebounced } from '@vueuse/core'
import { notesApi } from '@/api/rendements'
import type { DetailNotes, DonneesNotes, LigneNotes } from '@/api/rendements'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/store/auth'
import ListeCases from '@/components/rendement/ListeCases.vue'
import UiAvatar from '@/components/ui/UiAvatar.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import UiChargement from '@/components/ui/UiChargement.vue'
import UiEtatVide from '@/components/ui/UiEtatVide.vue'
import UiModale from '@/components/ui/UiModale.vue'

const toast = useToast()
const auth = useAuthStore()
const choix = reactive({ affaires: [] as (number | string)[], prestations: [] as (number | string)[], projets: [] as (number | string)[],
  employes: [] as (number | string)[] })
const filtres = computed(() => Object.fromEntries(Object.entries(choix).map(([k, v]) => [k, v.join(',')])))
const donnees = ref<DonneesNotes | null>(null)
const chargement = ref(false)
async function charger() {
  chargement.value = true
  try {
    donnees.value = await notesApi.charger(filtres.value)
    // Retirer les choix qui ne sont plus proposés (ex. prestations d'une affaire décochée)
    const o = donnees.value.options
    const garder = (liste: (number | string)[], options: { id: number }[]) => liste.filter((id) => options.some((x) => x.id === id))
    if (choix.prestations.some((id) => !o.prestations.some((x) => x.id === id))) choix.prestations = garder(choix.prestations, o.prestations)
    if (choix.projets.some((id) => !o.projets.some((x) => x.id === id))) choix.projets = garder(choix.projets, o.projets)
  } catch (e) {
    toast.erreur(e)
  } finally {
    chargement.value = false
  }
}
onMounted(charger)
watchDebounced(filtres, charger, { debounce: 300, deep: true })

const note = (v: number | null) => (v === null ? '—' : v.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }))
const classeNote = (v: number | null) => (v === null ? '' : v >= 4 ? 'bonne' : v >= 2.5 ? 'moyenne' : 'faible')
const quantite = (v: number) => v.toLocaleString('fr-FR', { maximumFractionDigits: 2 })

// Tri du tableau
const tri = ref<{ cle: 'employe' | 'affaire' | 'note_rendement' | 'note_qualite'; sens: 1 | -1 }>({ cle: 'employe', sens: 1 })
function trier(cle: typeof tri.value.cle) {
  tri.value = { cle, sens: tri.value.cle === cle ? (tri.value.sens === 1 ? -1 : 1) : (cle.startsWith('note') ? -1 : 1) }
}
const lignes = computed(() => [...(donnees.value?.lignes ?? [])].sort((a, b) => {
  const v = (l: LigneNotes) => (tri.value.cle === 'employe' ? l.employe.identifiant : tri.value.cle === 'affaire' ? l.affaire.nom : l[tri.value.cle] ?? -1)
  const x = v(a), y = v(b)
  return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y))) * tri.value.sens
}))
const flecheTri = (cle: string) => (tri.value.cle !== cle ? 'bi-arrow-down-up' : tri.value.sens === 1 ? 'bi-sort-up' : 'bi-sort-down')

// Détail (œil)
const detailOuvert = ref(false)
const detailEnCours = ref<LigneNotes | null>(null)
const detail = ref<DetailNotes | null>(null)
async function ouvrirDetail(l: LigneNotes) {
  detailEnCours.value = l
  detail.value = null
  detailOuvert.value = true
  try {
    detail.value = await notesApi.detail({ employe: l.employe.id, affaire: l.affaire.id, prestations: filtres.value.prestations ?? '', projets: filtres.value.projets ?? '' })
  } catch (e) {
    toast.erreur(e)
  }
}
watch(detailOuvert, (v) => !v && (detail.value = null))

const exportEnCours = ref(false)
async function exporter() {
  exportEnCours.value = true
  try {
    await notesApi.exporter(filtres.value)
  } catch (e) {
    toast.erreur(e)
  } finally {
    exportEnCours.value = false
  }
}
</script>

<template>
  <div class="page page-large">
    <header class="ligne-titre">
      <div>
        <h1>Notes</h1>
        <p class="texte-doux texte-petit">Notes de rendement et de qualité moyennes, par employé et par affaire (lignes de feuille où la personne est « Employé », lignes notées seulement).</p>
      </div>
      <UiBouton v-if="auth.peut('exporter', 'rendement_notes')" icone="download" :chargement="exportEnCours" :desactive="!donnees?.lignes.length" @click="exporter">Exporter</UiBouton>
    </header>

    <div class="disposition">
      <aside class="filtres">
        <ListeCases v-model="choix.affaires" titre="Affaires" :options="donnees?.options.affaires ?? []" aide="Aucune cochée : toutes." />
        <ListeCases v-model="choix.prestations" titre="Prestations" :options="donnees?.options.prestations ?? []" aide="Aucune cochée : toutes." />
        <ListeCases v-model="choix.projets" titre="Projets / Communes" :options="donnees?.options.projets ?? []" aide="Aucun coché : tous." />
        <ListeCases v-model="choix.employes" titre="Liste des employés" :options="donnees?.options.employes ?? []" aide="Aucun coché : tous." />
      </aside>

      <div class="centre">
        <div v-if="donnees" class="indicateurs">
          <div class="indicateur" :class="classeNote(donnees.moyennes.note_rendement)">
            <span class="libelle">Note de rendement moyenne</span>
            <strong>{{ note(donnees.moyennes.note_rendement) }}</strong>
            <span class="texte-xs texte-doux">sur {{ donnees.moyennes.nb_notes_rendement }} ligne(s) notée(s)</span>
          </div>
          <div class="indicateur" :class="classeNote(donnees.moyennes.note_qualite)">
            <span class="libelle">Note de qualité moyenne</span>
            <strong>{{ note(donnees.moyennes.note_qualite) }}</strong>
            <span class="texte-xs texte-doux">sur {{ donnees.moyennes.nb_notes_qualite }} ligne(s) notée(s)</span>
          </div>
          <div class="indicateur">
            <span class="libelle">Lignes de feuille</span>
            <strong>{{ donnees.moyennes.nb_lignes }}</strong>
            <span class="texte-xs texte-doux">{{ lignes.length }} employé(s) × affaire(s)</span>
          </div>
        </div>

        <section class="carte tableau-notes">
          <UiChargement v-if="!donnees" />
          <UiEtatVide v-else-if="!lignes.length" icone="award" titre="Aucune note pour cette sélection"
            texte="Les notes viennent des lignes de feuille où la personne est « Employé »." />
          <div v-else class="tableau-conteneur">
            <table class="notes">
              <thead>
                <tr>
                  <th><button type="button" class="tri" @click="trier('employe')">Employé <i class="bi" :class="flecheTri('employe')" aria-hidden="true" /></button></th>
                  <th><button type="button" class="tri" @click="trier('affaire')">Affaire <i class="bi" :class="flecheTri('affaire')" aria-hidden="true" /></button></th>
                  <th class="droite"><button type="button" class="tri" @click="trier('note_rendement')">Note de rendement moyenne <i class="bi" :class="flecheTri('note_rendement')" aria-hidden="true" /></button></th>
                  <th class="droite"><button type="button" class="tri" @click="trier('note_qualite')">Note de qualité moyenne <i class="bi" :class="flecheTri('note_qualite')" aria-hidden="true" /></button></th>
                  <th class="centre-col"><span class="visuellement-cache">Détails</span></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="l in lignes" :key="`${l.employe.id}-${l.affaire.id}`">
                  <td><span class="personne"><UiAvatar :nom="l.employe.nom_affiche" :matricule="l.employe.code_barre" />{{ l.employe.identifiant }}</span></td>
                  <td>{{ l.affaire.nom }}</td>
                  <td class="droite"><span class="valeur-note" :class="classeNote(l.note_rendement)">{{ note(l.note_rendement) }}</span>
                    <span class="texte-xs texte-doux"> ({{ l.nb_notes_rendement }})</span></td>
                  <td class="droite"><span class="valeur-note" :class="classeNote(l.note_qualite)">{{ note(l.note_qualite) }}</span>
                    <span class="texte-xs texte-doux"> ({{ l.nb_notes_qualite }})</span></td>
                  <td class="centre-col">
                    <UiBouton variante="fantome" icone="eye" petit icone-seule @click="ouvrirDetail(l)">Détails de {{ l.employe.identifiant }} pour {{ l.affaire.nom }}</UiBouton>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="texte-xs texte-doux note-bas">Entre parenthèses : nombre de lignes notées. Moyennes des lignes notées seulement : la Note de rendement
            n'existe qu'une fois le projet au statut qui l'active, et une ligne sans temps n'a pas de note.</p>
        </section>
      </div>
    </div>

    <UiModale v-model="detailOuvert" :titre="detailEnCours ? `${detailEnCours.employe.identifiant} – ${detailEnCours.affaire.nom}` : 'Détails'" taille="grande">
      <UiChargement v-if="!detail" />
      <template v-else>
        <h3 class="titre-detail">Par prestation</h3>
        <div class="tableau-conteneur">
          <table class="notes compact">
            <thead><tr><th>Prestation</th><th class="droite">Lignes</th><th class="droite">Quantité</th>
              <th class="droite">Note de rendement</th><th class="droite">Note de qualité</th></tr></thead>
            <tbody>
              <tr v-for="g in detail.prestations" :key="g.prestation">
                <td class="gras">{{ g.prestation }}</td><td class="droite">{{ g.nb_lignes }}</td>
                <td class="droite">{{ quantite(g.quantite) }} {{ g.unite }}</td>
                <td class="droite"><span class="valeur-note" :class="classeNote(g.note_rendement)">{{ note(g.note_rendement) }}</span></td>
                <td class="droite"><span class="valeur-note" :class="classeNote(g.note_qualite)">{{ note(g.note_qualite) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
        <h3 class="titre-detail">Ligne par ligne</h3>
        <div class="tableau-conteneur defilant">
          <table class="notes compact">
            <thead><tr><th>Feuille</th><th>Projet / Commune</th><th>Description</th><th class="droite">Quantité</th><th>Statut</th>
              <th class="droite">Rendement</th><th class="droite">Qualité</th></tr></thead>
            <tbody>
              <tr v-for="l in detail.lignes" :key="`${l.feuille_id}-${l.numero}`">
                <td><RouterLink :to="`/google-sheet/feuilles/${l.feuille_id}`">{{ l.feuille }}</RouterLink><span class="texte-xs texte-doux">, ligne {{ l.numero }}</span></td>
                <td>{{ l.projet }}<span class="texte-xs texte-doux"> · {{ l.prestation }}</span></td>
                <td>{{ l.description }}</td>
                <td class="droite">{{ quantite(l.quantite) }} {{ l.unite }}</td>
                <td><span v-if="l.statut" class="statut" :style="{ background: l.statut_couleur ?? undefined }">{{ l.statut }}</span><span v-else class="texte-leger">—</span></td>
                <td class="droite"><span class="valeur-note" :class="classeNote(l.note_rendement)">{{ note(l.note_rendement) }}</span></td>
                <td class="droite"><span class="valeur-note" :class="classeNote(l.note_qualite)">{{ note(l.note_qualite) }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </UiModale>
  </div>
</template>

<style scoped>
.page-large { max-width: none; }
.ligne-titre { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--e3); margin-bottom: var(--e4); }
.disposition { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: var(--e4); align-items: start; }
.filtres { display: flex; flex-direction: column; gap: var(--e3); }
.centre { display: flex; flex-direction: column; gap: var(--e3); min-width: 0; }
.indicateurs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--e3); }
.indicateur { display: flex; flex-direction: column; gap: 2px; padding: var(--e3) var(--e4); border: 1px solid var(--bordure); border-left: 4px solid var(--bordure-forte);
  border-radius: var(--rayon); background: var(--surface); }
.indicateur .libelle { font-size: var(--taille-xs); font-weight: 700; color: var(--texte-doux); text-transform: uppercase; letter-spacing: 0.04em; }
.indicateur strong { font-size: 1.7rem; color: var(--marine); }
.indicateur.bonne { border-left-color: var(--succes); } .indicateur.bonne strong { color: var(--succes); }
.indicateur.moyenne { border-left-color: #f59e0b; } .indicateur.moyenne strong { color: #b45309; }
.indicateur.faible { border-left-color: var(--rouge); } .indicateur.faible strong { color: var(--rouge); }
.tableau-notes { padding: var(--e3); }
.notes { width: 100%; border-collapse: collapse; font-size: var(--taille-s); }
.notes th { padding: 10px; background: var(--marine); color: #fff; text-align: left; font-weight: 600; }
.notes th:first-child { border-top-left-radius: var(--rayon); } .notes th:last-child { border-top-right-radius: var(--rayon); }
.notes td { padding: 8px 10px; border-bottom: 1px solid var(--bordure); vertical-align: middle; }
.notes tbody tr:nth-child(even) td { background: #f7f7f7; }
.notes.compact th { padding: 6px 8px; font-size: var(--taille-xs); } .notes.compact td { padding: 5px 8px; font-size: var(--taille-xs); }
.droite { text-align: right !important; } .centre-col { text-align: center !important; width: 60px; }
.tri { display: inline-flex; align-items: center; gap: 6px; border: none; background: none; color: inherit; font: inherit; cursor: pointer; padding: 0; }
.personne { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; color: var(--marine); }
.valeur-note { font-weight: 800; }
.valeur-note.bonne { color: var(--succes); } .valeur-note.moyenne { color: #b45309; } .valeur-note.faible { color: var(--rouge); }
.note-bas { margin-top: var(--e2); }
.titre-detail { margin: var(--e3) 0 var(--e2); font-size: var(--taille-s); color: var(--marine); text-transform: uppercase; letter-spacing: 0.04em; }
.titre-detail:first-child { margin-top: 0; }
.defilant { max-height: 50vh; overflow-y: auto; }
.statut { padding: 1px 8px; border-radius: 999px; color: #fff; font-size: 0.68rem; font-weight: 700; background: var(--texte-doux); }
.visuellement-cache { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
@media (max-width: 1000px) { .disposition { grid-template-columns: 1fr; } .indicateurs { grid-template-columns: 1fr; } }
</style>
