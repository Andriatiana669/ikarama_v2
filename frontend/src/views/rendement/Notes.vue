<!--
  Rendement > Notes (calculs : backend/rendements/notes.py ; module « Rendement > Notes » de Paramètres > Autorisation).
    Une ligne par employé : nombre d'affaires et de prestations, Notes de rendement et de qualité PONDÉRÉES PAR LE TEMPS
    passé sur chaque affaire (Production + Contrôle + Reprise) : Σ (note de l'affaire × part du temps) ; une affaire
    pointée sans note compte pour 0. Par défaut chacun ne voit que lui-même ; un rôle élargit.
    Filtres à gauche (aucune case cochée = tout) ; tableau comme celui des feuilles (pagination, filtres, colonnes,
    recherche, export) ; l'œil affiche le détail par affaire puis ligne par ligne.
-->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { watchDebounced } from '@vueuse/core'
import { notesApi } from '@/api/rendements'
import type { DetailNotes, LigneNotes, ResumeNotes } from '@/api/rendements'
import { useToast } from '@/composables/useToast'
import type { ChampFormulaire, Colonne } from '@/types'
import ListeCases from '@/components/rendement/ListeCases.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'
import UiAvatar from '@/components/ui/UiAvatar.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import UiChargement from '@/components/ui/UiChargement.vue'
import UiModale from '@/components/ui/UiModale.vue'

const toast = useToast()
const choix = reactive({ affaires: [] as (number | string)[], prestations: [] as (number | string)[], projets: [] as (number | string)[],
  employes: [] as (number | string)[], mois: [] as (number | string)[] })
// Période : Du… Au… (Date de début des lignes) ; le temps pointé suit la même période
const periode = reactive({ debut: '', fin: '' })
// Bascule Employés / Contrôleurs : les Contrôleurs n'ont qu'une note de rendement (Temps Estimatif Contrôle ÷ Temps de contrôle)
const role = ref<'employe' | 'controleur'>('employe')
const controleurs = computed(() => role.value === 'controleur')
const filtres = computed<Record<string, string>>(() => ({
  ...Object.fromEntries(Object.entries(choix).map(([k, v]) => [k, v.join(',')])),
  debut: periode.debut, fin: periode.fin,
  ...(controleurs.value ? { role: 'controleur' } : {}),
}))
const NOMS_MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']
const optionsMois = computed(() => (resume.value?.options.mois ?? []).map((m) => ({ id: m, nom: `${NOMS_MOIS[Number(m.slice(5)) - 1]} ${m.slice(0, 4)}` })))
const resume = ref<ResumeNotes | null>(null)
const tableau = ref<{ recharger: () => void } | null>(null)

async function chargerResume() {
  try {
    resume.value = await notesApi.resume(filtres.value)
    const o = resume.value.options
    const garder = (liste: (number | string)[], options: { id: number }[]) => liste.filter((id) => options.some((x) => x.id === id))
    if (choix.prestations.some((id) => !o.prestations.some((x) => x.id === id))) choix.prestations = garder(choix.prestations, o.prestations)
    if (choix.projets.some((id) => !o.projets.some((x) => x.id === id))) choix.projets = garder(choix.projets, o.projets)
    if (choix.mois.some((m) => !o.mois.includes(String(m)))) choix.mois = choix.mois.filter((m) => o.mois.includes(String(m)))
  } catch (e) {
    toast.erreur(e)
  }
}
onMounted(chargerResume)
watchDebounced(filtres, chargerResume, { debounce: 300, deep: true })

// Le tableau (même composant que les feuilles) : la source reçoit les filtres de gauche
const source = {
  lister: (p?: Record<string, unknown>) => notesApi.lister({ ...(p ?? {}), ...filtres.value }),
  exporter: (p: Record<string, unknown>) => notesApi.exporter({ ...p, ...filtres.value }),
}
const colonnes = computed<Colonne[]>(() => [
  { cle: 'employe', libelle: controleurs.value ? 'Contrôleur' : 'Employé', triable: true },
  { cle: 'nb_affaires', libelle: 'Affaire', triable: true, alignement: 'droite' },
  { cle: 'nb_prestations', libelle: 'Prestation', triable: true, alignement: 'droite' },
  { cle: 'heures', libelle: controleurs.value ? 'Temps de contrôle (h)' : 'Temps (h)', triable: true, alignement: 'droite', masqueeParDefaut: true },
  { cle: 'note_rendement', libelle: 'Note de rendement moyenne', triable: true, alignement: 'droite' },
  ...(controleurs.value ? [] : [{ cle: 'note_qualite', libelle: 'Note de qualité moyenne', triable: true, alignement: 'droite' as const }]),
])
const CLASSES = [
  { valeur: 'bonne', libelle: 'Bonne (4 et plus)' }, { valeur: 'moyenne', libelle: 'Moyenne (2,5 à 4)' },
  { valeur: 'faible', libelle: 'Faible (moins de 2,5)' }, { valeur: 'aucune', libelle: 'Sans note' },
]
const filtresTableau = computed<ChampFormulaire[]>(() => [
  { cle: 'note_rendement', libelle: 'Note de rendement', type: 'select', placeholder: 'Toutes', options: CLASSES },
  ...(controleurs.value ? [] : [{ cle: 'note_qualite', libelle: 'Note de qualité', type: 'select' as const, placeholder: 'Toutes', options: CLASSES }]),
])
// Les filtres de gauche changent : le tableau se recharge
watch(filtres, () => tableau.value?.recharger(), { deep: true })

const note = (v: number | null) => (v === null ? '—' : v.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }))
const classeNote = (v: number | null) => (v === null ? '' : v >= 4 ? 'bonne' : v >= 2.5 ? 'moyenne' : 'faible')
const nombre = (v: number, d = 2) => v.toLocaleString('fr-FR', { maximumFractionDigits: d })

// Détail (œil)
const detailOuvert = ref(false)
const detailEnCours = ref<LigneNotes | null>(null)
const detail = ref<DetailNotes | null>(null)
async function ouvrirDetail(l: LigneNotes) {
  detailEnCours.value = l
  detail.value = null
  detailOuvert.value = true
  try {
    detail.value = await notesApi.detail({ employe: l.employe.id, affaires: filtres.value.affaires ?? '',
      prestations: filtres.value.prestations ?? '', projets: filtres.value.projets ?? '',
      mois: filtres.value.mois ?? '', debut: periode.debut, fin: periode.fin, ...(controleurs.value ? { role: 'controleur' } : {}) })
  } catch (e) {
    toast.erreur(e)
  }
}
watch(detailOuvert, (v) => !v && (detail.value = null))
</script>

<template>
  <div class="page page-large">
    <header class="ligne-titre">
      <div>
        <h1>Notes</h1>
        <p v-if="!controleurs" class="texte-doux texte-petit">Notes de rendement et de qualité de chaque employé, pondérées par le temps passé sur chaque affaire
          (Production, Contrôle, Reprise) : Σ (note de l’affaire × part du temps) ; une affaire pointée sans note compte pour 0.</p>
        <p v-else class="texte-doux texte-petit">Note de rendement de chaque contrôleur : par ligne, note à l’objectif × (Temps Estimatif Contrôle ÷ Temps de
          contrôle), plafonnée ; pondérée par le temps de contrôle passé sur chaque affaire ; une affaire contrôlée sans note compte pour 0.</p>
      </div>
      <div class="bascule-role" role="radiogroup" aria-label="Notes des employés ou des contrôleurs">
        <button type="button" role="radio" :aria-checked="!controleurs" :class="{ actif: !controleurs }" @click="role = 'employe'">
          <i class="bi bi-person-workspace" aria-hidden="true" /> Employés</button>
        <button type="button" role="radio" :aria-checked="controleurs" :class="{ actif: controleurs }" @click="role = 'controleur'">
          <i class="bi bi-clipboard-check" aria-hidden="true" /> Contrôleurs</button>
      </div>
    </header>

    <div class="disposition">
      <aside class="filtres">
        <section class="carte periode" aria-label="Date de début">
          <p class="titre-periode">Date de début</p>
          <label class="mini"><span>Du</span><input v-model="periode.debut" class="saisie" type="date" /></label>
          <label class="mini"><span>Au</span><input v-model="periode.fin" class="saisie" type="date" /></label>
          <button v-if="periode.debut || periode.fin" type="button" class="lien" @click="periode.debut = periode.fin = ''">Effacer la période</button>
        </section>
        <ListeCases v-model="choix.mois" titre="Mois Année" :options="optionsMois" aide="Mois de la Date de début ; aucun coché : tous." />
        <ListeCases v-model="choix.affaires" titre="Affaires" :options="resume?.options.affaires ?? []" aide="Aucune cochée : toutes." />
        <ListeCases v-model="choix.prestations" titre="Prestations" :options="resume?.options.prestations ?? []" aide="Aucune cochée : toutes." />
        <ListeCases v-model="choix.projets" titre="Projets / Communes" :options="resume?.options.projets ?? []" aide="Aucun coché : tous." />
        <ListeCases v-model="choix.employes" :titre="controleurs ? 'Liste des contrôleurs' : 'Liste des employés'" :options="resume?.options.employes ?? []" aide="Aucun coché : tous." />
      </aside>

      <div class="centre">
        <div v-if="resume" class="indicateurs">
          <div class="indicateur" :class="classeNote(resume.moyennes.note_rendement)">
            <span class="libelle">Note de rendement moyenne</span>
            <strong>{{ note(resume.moyennes.note_rendement) }}</strong>
            <span class="texte-xs texte-doux">moyenne des {{ resume.moyennes.nb_employes }} {{ controleurs ? 'contrôleur(s)' : 'employé(s)' }}</span>
          </div>
          <div v-if="!controleurs" class="indicateur" :class="classeNote(resume.moyennes.note_qualite)">
            <span class="libelle">Note de qualité moyenne</span>
            <strong>{{ note(resume.moyennes.note_qualite) }}</strong>
            <span class="texte-xs texte-doux">moyenne des {{ resume.moyennes.nb_employes }} employé(s)</span>
          </div>
          <div class="indicateur">
            <span class="libelle">Temps pris en compte</span>
            <strong>{{ nombre(resume.moyennes.heures, 1) }} h</strong>
            <span class="texte-xs texte-doux">{{ controleurs ? 'Temps de contrôle' : 'Production, Contrôle, Reprise' }}</span>
          </div>
        </div>

        <TableauDonnees :key="role" ref="tableau" :titre="controleurs ? 'Notes par contrôleur' : 'Notes par employé'" icone="award"
          :cle-stockage="controleurs ? 'rendement-notes-controleurs' : 'rendement-notes'" :source="source"
          :colonnes="colonnes" :filtres="filtresTableau" :taille-page="25" :cliquable="false"
          placeholder-recherche="Rechercher un employé" vide-titre="Aucune note pour cette sélection"
          :vide-texte="controleurs ? 'Les notes viennent des lignes de feuille livrées où la personne est « Contrôleur ».' : 'Les notes viennent des lignes de feuille où la personne est « Employé ».'">
          <template #cellule-employe="{ ligne }">
            <span class="personne"><UiAvatar :nom="ligne.employe.nom_affiche" :matricule="ligne.employe.code_barre" />{{ ligne.employe.identifiant }}</span>
          </template>
          <template #cellule-nb_affaires="{ ligne }"><span class="compte">{{ ligne.nb_affaires }}</span></template>
          <template #cellule-nb_prestations="{ ligne }"><span class="compte">{{ ligne.nb_prestations }}</span></template>
          <template #cellule-heures="{ ligne }">{{ nombre(ligne.heures, 1) }}</template>
          <template #cellule-note_rendement="{ ligne }">
            <span class="valeur-note" :class="classeNote(ligne.note_rendement)">{{ note(ligne.note_rendement) }}</span>
            <i v-if="ligne.sans_temps && ligne.note_rendement !== null" class="bi bi-info-circle sans-temps" title="Sans temps pointé : moyenne simple des affaires" />
          </template>
          <template #cellule-note_qualite="{ ligne }">
            <span class="valeur-note" :class="classeNote(ligne.note_qualite)">{{ note(ligne.note_qualite) }}</span>
            <i v-if="ligne.sans_temps && ligne.note_qualite !== null" class="bi bi-info-circle sans-temps" title="Sans temps pointé : moyenne simple des affaires" />
          </template>
          <template #actions-ligne="{ ligne }">
            <UiBouton variante="fantome" icone="eye" petit icone-seule @click.stop="ouvrirDetail(ligne)">Détails de {{ ligne.employe.identifiant }}</UiBouton>
          </template>
        </TableauDonnees>
        <p class="texte-xs texte-doux">Une note sans temps pointé (anciennes données) est la moyenne simple des affaires
          <i class="bi bi-info-circle" aria-hidden="true" />.</p>
      </div>
    </div>

    <UiModale v-model="detailOuvert" :titre="detailEnCours ? `Notes de ${detailEnCours.employe.identifiant}` : 'Détails'" taille="grande">
      <UiChargement v-if="!detail" />
      <template v-else>
        <div class="resume-detail">
          <span>Note de rendement : <strong class="valeur-note" :class="classeNote(detail.note_rendement)">{{ note(detail.note_rendement) }}</strong></span>
          <span v-if="!controleurs">Note de qualité : <strong class="valeur-note" :class="classeNote(detail.note_qualite)">{{ note(detail.note_qualite) }}</strong></span>
          <span class="texte-doux">{{ nombre(detail.heures, 1) }} h ({{ controleurs ? 'temps de contrôle' : 'Production, Contrôle, Reprise' }})</span>
        </div>
        <h3 class="titre-detail">Par affaire (pondération par le temps)</h3>
        <div class="tableau-conteneur">
          <table class="notes compact">
            <thead><tr><th>Affaire</th><th class="droite">Temps</th><th class="droite">Part</th>
              <th class="droite">Note de rendement</th><th class="droite">× part</th>
              <template v-if="!controleurs"><th class="droite">Note de qualité</th><th class="droite">× part</th></template></tr></thead>
            <tbody>
              <tr v-for="a in detail.affaires" :key="a.affaire.id">
                <td class="gras">{{ a.affaire.nom }}</td>
                <td class="droite">{{ nombre(a.heures, 1) }} h</td>
                <td class="droite">{{ nombre(a.part, 1) }} %</td>
                <td class="droite"><span class="valeur-note" :class="classeNote(a.note_rendement)">{{ note(a.note_rendement) }}</span></td>
                <td class="droite texte-doux">{{ nombre(a.contribution_rendement, 3) }}</td>
                <template v-if="!controleurs">
                  <td class="droite"><span class="valeur-note" :class="classeNote(a.note_qualite)">{{ note(a.note_qualite) }}</span></td>
                  <td class="droite texte-doux">{{ nombre(a.contribution_qualite, 3) }}</td>
                </template>
              </tr>
            </tbody>
            <tfoot><tr><td class="gras">Note finale (somme)</td><td /><td class="droite">100 %</td><td /><td class="droite gras">{{ note(detail.note_rendement) }}</td>
              <template v-if="!controleurs"><td /><td class="droite gras">{{ note(detail.note_qualite) }}</td></template></tr></tfoot>
          </table>
        </div>
        <p class="texte-xs texte-doux">Une affaire pointée sans note compte pour 0 ; une affaire notée mais jamais pointée (temps 0) n’entre pas dans la note.</p>
        <h3 class="titre-detail">Ligne par ligne</h3>
        <div class="tableau-conteneur defilant">
          <table class="notes compact">
            <thead><tr><th>Feuille</th><th>Affaire</th><th>Projet / Commune</th><th>Description</th><th class="droite">Quantité</th><th>Statut</th>
              <template v-if="controleurs"><th class="droite">Temps Estimatif Contrôle</th><th class="droite">Temps de contrôle</th><th class="droite">Note</th></template>
              <template v-else><th class="droite">Rendement</th><th class="droite">Qualité</th></template></tr></thead>
            <tbody>
              <tr v-for="l in detail.lignes" :key="`${l.feuille_id}-${l.numero}`">
                <td><RouterLink :to="`/google-sheet/feuilles/${l.feuille_id}`">{{ l.feuille }}</RouterLink><span class="texte-xs texte-doux">, ligne {{ l.numero }}</span></td>
                <td>{{ l.affaire }}</td>
                <td>{{ l.projet }}<span class="texte-xs texte-doux"> · {{ l.prestation }}</span></td>
                <td>{{ l.description }}</td>
                <td class="droite">{{ nombre(l.quantite) }} {{ l.unite }}</td>
                <td><span v-if="l.statut" class="statut" :style="{ background: l.statut_couleur ?? undefined }">{{ l.statut }}</span><span v-else class="texte-leger">—</span></td>
                <template v-if="controleurs">
                  <td class="droite">{{ l.temps_estimatif_controle == null ? '—' : `${nombre(l.temps_estimatif_controle, 2)} h` }}</td>
                  <td class="droite">{{ l.temps_controle == null ? '—' : `${nombre(l.temps_controle, 2)} h` }}</td>
                </template>
                <td class="droite"><span class="valeur-note" :class="classeNote(l.note_rendement)">{{ note(l.note_rendement) }}</span></td>
                <td v-if="!controleurs" class="droite"><span class="valeur-note" :class="classeNote(l.note_qualite)">{{ note(l.note_qualite) }}</span></td>
              </tr>
              <tr v-if="!detail.lignes.length"><td colspan="8" class="texte-doux">Aucune ligne de feuille notée.</td></tr>
            </tbody>
          </table>
        </div>
      </template>
    </UiModale>
  </div>
</template>

<style scoped>
.bascule-role { display: inline-flex; height: 38px; border: 1px solid var(--bordure-forte); border-radius: var(--rayon); overflow: hidden; flex: none; }
.bascule-role button { display: inline-flex; align-items: center; gap: 6px; padding: 0 14px; border: none; background: var(--surface); color: var(--texte-doux); font-weight: 600; cursor: pointer; }
.bascule-role button + button { border-left: 1px solid var(--bordure); }
.bascule-role button.actif { background: var(--marine); color: #fff; }
.page-large { max-width: none; }
.ligne-titre { margin-bottom: var(--e4); }
.disposition { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: var(--e4); align-items: start; }
.filtres { display: flex; flex-direction: column; gap: var(--e3); }
.periode { display: flex; flex-direction: column; gap: var(--e2); padding: var(--e3); }
.titre-periode { padding: 8px; border-radius: var(--rayon); background: var(--marine); color: #fff; text-align: center; font-size: var(--taille-s); font-weight: 600; }
.mini { display: grid; grid-template-columns: 30px 1fr; align-items: center; gap: var(--e2); font-size: var(--taille-s); color: var(--texte-doux); }
.lien { align-self: flex-start; border: none; background: none; color: var(--rouge); font-size: var(--taille-xs); font-weight: 700; cursor: pointer; }
.centre { display: flex; flex-direction: column; gap: var(--e3); min-width: 0; }
.indicateurs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--e3); }
.indicateur { display: flex; flex-direction: column; gap: 2px; padding: var(--e3) var(--e4); border: 1px solid var(--bordure); border-left: 4px solid var(--bordure-forte);
  border-radius: var(--rayon); background: var(--surface); }
.indicateur .libelle { font-size: var(--taille-xs); font-weight: 700; color: var(--texte-doux); text-transform: uppercase; letter-spacing: 0.04em; }
.indicateur strong { font-size: 1.7rem; color: var(--marine); }
.indicateur.bonne { border-left-color: var(--succes); } .indicateur.bonne strong { color: var(--succes); }
.indicateur.moyenne { border-left-color: #f59e0b; } .indicateur.moyenne strong { color: #b45309; }
.indicateur.faible { border-left-color: var(--rouge); } .indicateur.faible strong { color: var(--rouge); }
.personne { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; color: var(--marine); }
.compte { display: inline-block; min-width: 28px; padding: 1px 8px; border-radius: 999px; background: var(--marine-pale); color: var(--marine); font-weight: 800; text-align: center; }
.valeur-note { font-weight: 800; }
.valeur-note.bonne { color: var(--succes); } .valeur-note.moyenne { color: #b45309; } .valeur-note.faible { color: var(--rouge); }
.sans-temps { margin-left: 4px; color: var(--texte-doux); font-size: 0.75rem; }
.resume-detail { display: flex; flex-wrap: wrap; gap: var(--e4); align-items: baseline; padding: var(--e2) var(--e3); border-radius: var(--rayon); background: var(--surface-douce); }
.titre-detail { margin: var(--e3) 0 var(--e2); font-size: var(--taille-s); color: var(--marine); text-transform: uppercase; letter-spacing: 0.04em; }
.notes { width: 100%; border-collapse: collapse; }
.notes th { padding: 6px 8px; background: var(--marine); color: #fff; text-align: left; font-weight: 600; font-size: var(--taille-xs); }
.notes td { padding: 5px 8px; border-bottom: 1px solid var(--bordure); font-size: var(--taille-xs); }
.notes tfoot td { border-top: 2px solid var(--marine); background: var(--surface-douce); }
.droite { text-align: right !important; }
.defilant { max-height: 45vh; overflow-y: auto; }
.statut { padding: 1px 8px; border-radius: 999px; color: #fff; font-size: 0.68rem; font-weight: 700; background: var(--texte-doux); }
@media (max-width: 1000px) { .disposition { grid-template-columns: 1fr; } .indicateurs { grid-template-columns: 1fr; } }
</style>
