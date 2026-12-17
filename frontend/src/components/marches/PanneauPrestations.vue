<!--
  Prestations : catalogue commun. Une affaire choisie : ses prestations cochées s'affichent d'abord
  (le glisser-déposer, qui change l'ordre du catalogue, n'est possible que sans affaire choisie). Quand une affaire est choisie, une case permet de cocher
  les prestations concernées ; un clic sur une prestation cochée ouvre ses Projets/Communes.
-->
<script setup lang="ts">
import HistoriqueMarche from '@/components/marches/HistoriqueMarche.vue'
import { useAuthStore } from '@/store/auth'
import { computed, ref } from 'vue'
import { affairesApi, prestationsApi } from '@/api'
import { useEdition } from '@/composables/useEdition'
import { useToast } from '@/composables/useToast'
import type { Affaire, ChampFormulaire, Colonne, Identifiant, Prestation } from '@/types'
import { formatNombre } from '@/utils/format'
import FormulaireModale from '@/components/formulaires/FormulaireModale.vue'
import ImportExcel from '@/components/ui/ImportExcel.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'
import StatutSuivi from './StatutSuivi.vue'
import { LIGNES_PAR_PAGE_MARCHE } from './constantes'
import UiBouton from '@/components/ui/UiBouton.vue'

const selection = defineModel<Identifiant | null | undefined>('selection')
const props = defineProps<{
  affaire: Affaire | null
  /** Tâche dont le temps est affiché (menu « Temps de la tâche ») */
  tache?: { id: number; nom: string } | null
  /** Mes marchés : seulement les prestations cochées de l'affaire, sans modification */
  lecture?: boolean
}>()
const emit = defineEmits<{ ligne: [prestation: Prestation]; modifie: [] }>()

const toast = useToast()
const tableau = ref<{ recharger: () => void } | null>(null)
const importOuvert = ref(false)
const recharger = () => {
  tableau.value?.recharger()
  emit('modifie')
}
const edition = useEdition(
  prestationsApi,
  {
    nom: 'prestation',
    feminin: true,
    // Les rendements s'éditent sous forme de liste de nombres
    preparer: (p) => ({ valeurs_rendement: p.rendements.map((r) => String(Number(r.valeur))), type_rendement: p.type_rendement ?? 'NORMALE' }),
  },
  recharger,
)

const colonnes = computed<Colonne[]>(() => [
  ...(props.affaire && !props.lecture ? [{ cle: 'cochee', libelle: 'Concernée', alignement: 'centre' as const, largeur: '80px' }] : []),
  { cle: 'id', libelle: 'ID', triable: true, largeur: '52px' },
  { cle: 'nom', libelle: 'Nom prestation', triable: true },
  { cle: 'rendements', libelle: 'Rendement objectif / j' },
  { cle: 'unite', libelle: 'Unité', triable: true },
  { cle: 'temps', libelle: 'Temps' },
  ...(props.tache ? [{ cle: 'temps_tache', libelle: `Temps « ${props.tache.nom} »` }] : []),
  ...(props.affaire ? [{ cle: 'statut', libelle: 'Statut' }] : []),
])

const filtres = computed<ChampFormulaire[]>(() =>
  props.affaire && !props.lecture
    ? [{ cle: 'cochees', libelle: 'Afficher', type: 'select', options: [{ valeur: '1', libelle: "Seulement celles de l'affaire" }], placeholder: 'Toutes les prestations' }]
    : [],
)

const champs: ChampFormulaire[] = [
  { cle: 'nom', libelle: 'Nom de la prestation', type: 'texte', requis: true },
  { cle: 'unite', libelle: 'Unité', type: 'texte', requis: true, placeholder: 'ex. fiches, pages, km' },
  { cle: 'tableau_sharepoint', libelle: 'Livraison SharePoint', type: 'choix', pleineLargeur: true,
    options: ['CARTO', 'DG', 'GC', 'RH'].map((c) => ({ valeur: c, libelle: `Livraison SharePoint ${c}` })),
    aide: 'Le tableau du Tableau Livraison où vont les projets livrés de cette prestation.' },
  { cle: 'type_rendement', libelle: 'Type de prestation', type: 'select', requis: true, pleineLargeur: true, defaut: 'NORMALE',
    options: [{ valeur: 'NORMALE', libelle: 'Normale : un Rendement Objectif choisi pour chaque projet' },
      { valeur: 'INTERVALLE', libelle: 'À intervalle : Rendement Objectif calculé d’après la quantité du projet' }] },
  {
    cle: 'valeurs_rendement', libelle: 'Rendements objectifs par jour', type: 'nombres', requis: true, pleineLargeur: true,
    placeholder: '/ jour', aide: 'Une ou plusieurs valeurs : elles seront proposées pour chaque projet.',
    visible: (v) => v.type_rendement !== 'INTERVALLE',
  },
  { cle: 'ajuster_difficulte', libelle: 'Ajuster selon la difficulté des descriptions (1 : très facile … 5 : très difficile ; 3 = normale par défaut)',
    type: 'case', pleineLargeur: true,
    aide: 'Le Rendement prod et le Rendement total de chaque ligne (donc la Note de rendement) comptent sa quantité × le coefficient de sa difficulté (Paramètres > Rendement & Note).' },
  { cle: 'quantite_min', libelle: 'Quantité min', type: 'nombre', requis: true, visible: (v) => v.type_rendement === 'INTERVALLE' },
  { cle: 'rendement_min', libelle: 'Rendement Objectif min (/ j)', type: 'nombre', requis: true, visible: (v) => v.type_rendement === 'INTERVALLE' },
  { cle: 'quantite_max', libelle: 'Quantité max', type: 'nombre', requis: true, visible: (v) => v.type_rendement === 'INTERVALLE' },
  { cle: 'rendement_max', libelle: 'Rendement Objectif max (/ j)', type: 'nombre', requis: true, visible: (v) => v.type_rendement === 'INTERVALLE',
    aide: 'Entre les deux, le Rendement Objectif suit la droite qui relie les deux points ; au-delà de la Quantité max, le calcul est prolongé et signalé dans les Contrôles de cohérence.' },
]

async function cocher(prestation: Prestation, coche: boolean) {
  if (!props.affaire) return
  try {
    await affairesApi.cocherPrestation(props.affaire.id, prestation.id, coche)
    if (!coche && selection.value === prestation.id) selection.value = null
  } catch (e) {
    toast.erreur(e)
  }
  recharger()
}

function peutChoisir(prestation: Prestation) {
  if (!props.affaire) {
    toast.info("Choisissez d'abord une affaire.")
    return false
  }
  if (!prestation.cochee) {
    toast.info(`Cochez « ${prestation.nom} » pour cette affaire pour gérer ses projets.`)
    return false
  }
  return true
}
// Paramètres > Autorisation : boutons affichés selon les droits
const auth = useAuthStore()
// Historique (création, modifications, suppression) de l'élément
const historique = ref<{ id: number; nom: string } | null>(null)
const historiqueOuvert = computed({ get: () => !!historique.value, set: (v) => { if (!v) historique.value = null } })
</script>

<template>
  <TableauDonnees
    ref="tableau"
    :taille-page="LIGNES_PAR_PAGE_MARCHE"
    v-model:selection="selection"
    titre="Prestations"
    icone="clipboard-check"
    cle-stockage="marches-prestations"
    :source="prestationsApi"
    :colonnes="colonnes"
    :filtres="filtres"
    :parametres="lecture ? { affaire: affaire?.id ?? '', cochees: 1, tache: tache?.id ?? '' } : { affaire: affaire?.id ?? '', tache: tache?.id ?? '' }"
    :inactif="lecture && !affaire ? { titre: 'Choisissez une affaire', texte: 'Ses prestations apparaîtront ici.' } : null"
    :selectionnable="peutChoisir"
    :deplacable="!lecture && !affaire"
    placeholder-recherche="Nom ou unité"
    vide-titre="Aucune prestation"
    vide-texte="Les prestations forment un catalogue commun à toutes les affaires."
    @ligne="(p: Prestation) => emit('ligne', p)"
  >
    <template v-if="!lecture" #actions>
      <UiBouton v-if="auth.peut('importer', 'marches_prestations')" variante="secondaire" petit icone="file-earmark-arrow-up" @click="importOuvert = true">Importer</UiBouton>
      <UiBouton v-if="auth.peut('creer', 'marches_prestations')" variante="secondaire" petit icone="plus-lg" @click="edition.ouvrir()">Nouvelle prestation</UiBouton>
    </template>
    <template #cellule-cochee="{ ligne }">
      <input
        type="checkbox"
        class="coche"
        :checked="ligne.cochee"
        :disabled="!auth.peut('modifier', 'marches_affaires')"
        :aria-label="`${ligne.nom} concernée par l'affaire`"
        @click.stop
        @change="cocher(ligne, ($event.target as HTMLInputElement).checked)"
      />
    </template>
    <template #cellule-nom="{ ligne }">
      <span class="gras">{{ ligne.nom }}</span>
      <span v-if="ligne.nb_projets" class="badge badge-marine projets">{{ ligne.nb_projets }} projet(s)</span>
    </template>
    <template #cellule-rendements="{ ligne }">
      <span v-if="ligne.type_rendement === 'INTERVALLE'" class="intervalle" title="À intervalle : calculé d’après la quantité du projet">
        <i class="bi bi-graph-up" aria-hidden="true" /> {{ formatNombre(ligne.rendement_min) }} → {{ formatNombre(ligne.rendement_max) }}
        <span class="texte-xs texte-doux">(qté {{ formatNombre(ligne.quantite_min) }} → {{ formatNombre(ligne.quantite_max) }})</span>
      </span>
      <span v-else class="valeurs">
        <span v-for="r in ligne.rendements" :key="r.id" class="badge">{{ formatNombre(r.valeur) }}</span>
      </span>
      <span v-if="ligne.ajuster_difficulte" class="badge badge-difficulte" title="Rendement total ajusté selon la difficulté des descriptions">
        <i class="bi bi-speedometer2" aria-hidden="true" /> Difficulté</span>
    </template>
    <template #cellule-statut="{ ligne }"><StatutSuivi :statut="ligne.statut" /></template>
    <template #cellule-temps_tache="{ ligne }">
      <span class="temps-tache">{{ ligne.temps_tache && Number(ligne.temps_tache) ? `${formatNombre(ligne.temps_tache)} h` : '—' }}</span>
    </template>
    <template #cellule-temps="{ ligne }">
      <span :title="ligne.temps ? 'Temps de prod + contrôle + reprise (feuilles)' : undefined">{{ ligne.temps ? `${formatNombre(ligne.temps)} h` : '—' }}</span>
    </template>
    <template v-if="!lecture" #actions-ligne="{ ligne }">
      <UiBouton variante="fantome" icone="journal-text" petit icone-seule @click.stop="historique = { id: ligne.id, nom: ligne.nom }">Historique</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_prestations')" variante="fantome" icone="pencil" petit icone-seule @click="edition.ouvrir(ligne)">Modifier</UiBouton>
      <UiBouton v-if="auth.peut('supprimer', 'marches_prestations')" variante="fantome" icone="trash" petit icone-seule @click="edition.supprimer(ligne, ligne.nom)">Supprimer</UiBouton>
    </template>
  </TableauDonnees>

  <ImportExcel
    v-if="!lecture"
    v-model="importOuvert"
    titre="Importer des prestations"
    nom-modele="Modele_import_prestations"
    :source="prestationsApi"
    @importe="tableau?.recharger(); emit('modifie')"
  />
  <FormulaireModale
    v-model="edition.ouvert.value"
    :titre="edition.titre.value"
    :champs="champs"
    :valeurs-initiales="edition.valeursInitiales.value"
    :enregistrer="edition.enregistrer"
  />
  <HistoriqueMarche v-model="historiqueOuvert" type="prestation" :id="historique?.id ?? null" :nom="historique?.nom ?? ''" />
</template>

<style scoped>
.badge-difficulte { margin-left: 4px; background: var(--marine-pale); color: var(--marine); }
.intervalle { display: inline-flex; flex-wrap: wrap; align-items: baseline; gap: 4px; font-weight: 600; color: var(--marine); }
.coche { width: 16px; height: 16px; accent-color: var(--marine); cursor: pointer; }
.valeurs { display: inline-flex; flex-wrap: wrap; gap: 4px; }
.projets { margin-left: var(--e2); }
.temps-tache { color: var(--marine-clair); font-weight: 600; }
</style>
