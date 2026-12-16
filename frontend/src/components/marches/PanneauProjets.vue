<!-- Projets / Communes d'une affaire, pour une prestation cochée. Un clic ouvre ses Descriptions. -->
<script setup lang="ts">
import HistoriqueMarche from '@/components/marches/HistoriqueMarche.vue'
import { useToast } from '@/composables/useToast'
import ChoixRecherche from '@/components/formulaires/ChoixRecherche.vue'
import UiModale from '@/components/ui/UiModale.vue'
import { useAuthStore } from '@/store/auth'
import { computed, ref, watch } from 'vue'
import { prestationsApi, projetsApi } from '@/api'
import { useEdition } from '@/composables/useEdition'
import type { Affaire, ChampFormulaire, Colonne, Identifiant, Prestation, Projet } from '@/types'
import { formatDate, formatNombre } from '@/utils/format'
import FormulaireModale from '@/components/formulaires/FormulaireModale.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'
import StatutSuivi from './StatutSuivi.vue'
import { LIGNES_PAR_PAGE_MARCHE } from './constantes'
import UiBouton from '@/components/ui/UiBouton.vue'

const selection = defineModel<Identifiant | null | undefined>('selection')
const props = defineProps<{
  affaire: Affaire | null
  /** Tâche dont le temps est affiché (menu « Temps de la tâche ») */
  tache?: { id: number; nom: string } | null
  prestation: Prestation | null
  /** Mes marchés : consultation seulement */
  lecture?: boolean
  /** Change quand une description est modifiée : la quantité affichée est rechargée */
  version?: number
}>()
const emit = defineEmits<{ ligne: [projet: Projet]; modifie: [] }>()

const tableau = ref<{ recharger: () => void } | null>(null)
const edition = useEdition(
  projetsApi,
  {
    nom: 'projet / commune',
    messageSuppression:
      'Ses descriptions seront supprimées, et leurs lignes retirées des feuilles si elles sont vides. Si des données y ont déjà été saisies, la suppression sera refusée.',
    valeursCreation: () => ({ affaire: props.affaire?.id, prestation: props.prestation?.id }),
  },
  () => {
    tableau.value?.recharger()
    emit('modifie')
  },
)

watch(() => props.version, () => tableau.value?.recharger())

const toast = useToast()
// Transférer vers une autre prestation de l'affaire : descriptions, lignes de feuille (avec leurs données), pointages suivent
const transfert = ref<Projet | null>(null)
const transfertOuvert = computed({ get: () => !!transfert.value, set: (v) => { if (!v) transfert.value = null } })
const prestationsTransfert = ref<{ id: number; nom: string; rendements: { id: number; valeur: string }[] }[]>([])
const destination = ref<number | null>(null)
const rendementDestination = ref<number | null>(null)
const transfertEnCours = ref(false)
async function ouvrirTransfert(projet: Projet) {
  transfert.value = projet
  destination.value = null
  rendementDestination.value = null
  try {
    const page = await prestationsApi.lister({ page_size: 500 })
    prestationsTransfert.value = (page.results as unknown as typeof prestationsTransfert.value).filter((p) => p.id !== projet.prestation)
  } catch (e) {
    toast.erreur(e)
  }
}
const rendementsDestination = computed(() => prestationsTransfert.value.find((p) => p.id === destination.value)?.rendements ?? [])
watch(destination, () => (rendementDestination.value = rendementsDestination.value[0]?.id ?? null))
async function transferer() {
  if (!transfert.value || !destination.value) return
  transfertEnCours.value = true
  try {
    await projetsApi.action(transfert.value.id, 'transferer', { prestation: destination.value, rendement: rendementDestination.value })
    toast.succes(`« ${transfert.value.nom} » transféré vers « ${prestationsTransfert.value.find((p) => p.id === destination.value)?.nom} »`)
    transfert.value = null
    tableau.value?.recharger()
    emit('modifie')
  } catch (e) {
    toast.erreur(e)
  } finally {
    transfertEnCours.value = false
  }
}

const inactif = computed(() =>
  !props.affaire
    ? { titre: 'Choisissez une affaire', texte: 'Cliquez sur une affaire, puis sur une de ses prestations cochées.' }
    : !props.prestation
      ? { titre: 'Choisissez une prestation', texte: 'Cliquez sur une prestation cochée pour cette affaire.' }
      : null,
)

const unite = computed(() => props.prestation?.unite ?? '')

const colonnes = computed<Colonne[]>(() => [
  { cle: 'numero', libelle: 'ID', triable: true, largeur: '52px' },
  { cle: 'nom', libelle: 'Nom projet / commune', triable: true },
  { cle: 'quantite', libelle: `Quantité${unite.value ? ` (${unite.value})` : ''}`, triable: true, alignement: 'droite' },
  { cle: 'rendement_valeur', libelle: 'Rendement objectif / j', alignement: 'droite' },
  { cle: 'date_livraison_initiale', libelle: 'Date de livraison initiale', triable: true },
  { cle: 'date_livraison', libelle: 'Date de livraison', triable: true },
  // Report DT : surface saisie et linéaire total calculé (somme des quantités linéaires)
  ...(props.affaire?.report_dt ? [
    { cle: 'surface_m2', libelle: 'Surface (m²)', alignement: 'droite' as const },
    { cle: 'lineaire_total', libelle: 'Linéaire total (ML)', alignement: 'droite' as const },
  ] : []),
  { cle: 'statut', libelle: 'Statut' },
  { cle: 'temps', libelle: 'Temps' },
  ...(props.tache ? [{ cle: 'temps_tache', libelle: `Temps « ${props.tache.nom} »` }] : []),
  { cle: 'nb_descriptions', libelle: 'Descriptions', alignement: 'droite', masqueeParDefaut: true },
])

const champs = computed<ChampFormulaire[]>(() => [
  { cle: 'nom', libelle: 'Nom du projet / de la commune', type: 'texte', requis: true, pleineLargeur: true,
    aide: 'La quantité se calcule toute seule : c’est la somme des quantités de ses descriptions.' },
  // Prestation « À intervalle » : pas de choix, le Rendement Objectif se calcule d'après la quantité du projet
  ...(props.prestation?.type_rendement === 'INTERVALLE' ? [] : [{
    cle: 'rendement', libelle: 'Rendement objectif par jour', type: 'select' as const, requis: true,
    options: (props.prestation?.rendements ?? []).map((r, i) => ({
      valeur: r.id,
      libelle: `Objectif ${i + 1} : ${formatNombre(r.valeur)} ${unite.value} / j`,
    })),
  }]),
  { cle: 'date_livraison_initiale', libelle: 'Date de livraison initiale', type: 'date',
    aide: 'Date prévue au départ (Planning, Durée estimatif, feuilles…). Peut rester vide.' },
  { cle: 'date_livraison', libelle: 'Date de livraison', type: 'date',
    aide: 'Date de livraison réelle ou mise à jour (Tableau Livraison > Livraison SharePoint). Peut rester vide.' },
  ...(props.affaire?.report_dt ? [{
    cle: 'surface_m2', libelle: 'Surface (m²)', type: 'nombre' as const,
    aide: 'Report DT : arrondie à 2 décimales, peut rester vide. Le linéaire total est la somme des quantités linéaires des descriptions ; la Quantité de chaque description en est calculée.',
  }] : []),
])

const titre = computed(() => (props.prestation ? `Projets / Communes – ${props.prestation.nom}` : 'Projets / Communes'))
// Paramètres > Autorisation : boutons affichés selon les droits
const auth = useAuthStore()
// Historique (création, modifications, suppression) de l'élément
const historique = ref<{ id: number; nom: string } | null>(null)
const historiqueOuvert = computed({ get: () => !!historique.value, set: (v) => { if (!v) historique.value = null } })
// Bloquer / débloquer à la main, sans motif (autorisation « Marchés > Blocage ») : comme « Livré »,
// plus de pointage ni de saisie dans les lignes de feuille
const toastBlocage = useToast()
async function basculerBlocage(element: { id: number; nom: string; bloque?: boolean }) {
  try {
    await projetsApi.action(element.id, 'bloquer', { bloque: !element.bloque })
    toastBlocage.succes(`« ${element.nom} » ${element.bloque ? 'débloqué, avec toutes ses descriptions' : 'bloqué, avec toutes ses descriptions'}`)
    emit('modifie')   // les descriptions affichées changent aussi
    tableau.value?.recharger()
  } catch (e) {
    toastBlocage.erreur(e)
  }
}
</script>

<template>
  <TableauDonnees
    ref="tableau"
    :taille-page="LIGNES_PAR_PAGE_MARCHE"
    v-model:selection="selection"
    :titre="titre"
    icone="geo-alt"
    cle-stockage="marches-projets"
    :source="projetsApi"
    :colonnes="colonnes"
    :parametres="{ affaire: affaire?.id ?? '', prestation: prestation?.id ?? '', tache: tache?.id ?? '' }"
    :inactif="inactif"
    :deplacable="!lecture"
    placeholder-recherche="Nom du projet"
    vide-titre="Aucun projet / commune"
    vide-texte="Ajoutez les projets ou communes de cette prestation."
    @ligne="(p: Projet) => emit('ligne', p)"
  >
    <template #actions>
      <UiBouton v-if="!inactif && !lecture && auth.peut('creer', 'marches_projets')" variante="secondaire" petit icone="plus-lg" @click="edition.ouvrir()">Nouveau projet</UiBouton>
    </template>
    <template #cellule-surface_m2="{ ligne }">{{ ligne.surface_m2 === null ? '—' : formatNombre(ligne.surface_m2) }}</template>
    <template #cellule-lineaire_total="{ ligne }">{{ ligne.lineaire_total === null ? '—' : formatNombre(ligne.lineaire_total) }}</template>
    <template #cellule-nom="{ ligne }"><span class="gras">{{ ligne.nom }}</span>
      <span v-if="(ligne as { bloque?: boolean }).bloque" class="etiquette-bloque"
        title="Bloqué à la main : plus de pointage ni de saisie dans ses lignes de feuille, sauf pour la personne qui a bloqué">
        <i class="bi bi-lock-fill" aria-hidden="true" /> Bloqué{{ (ligne as { bloque_par_nom?: string | null }).bloque_par_nom ? ` par ${(ligne as { bloque_par_nom?: string | null }).bloque_par_nom}` : '' }}</span></template>
    <template #cellule-quantite="{ ligne }">
      <span title="Somme des quantités des descriptions">{{ formatNombre(ligne.quantite) }}</span>
    </template>
    <template #cellule-rendement_valeur="{ ligne }">
      <span :class="{ 'hors-intervalle': (ligne as { hors_intervalle?: boolean }).hors_intervalle }"
        :title="(ligne as { hors_intervalle?: boolean }).hors_intervalle ? 'Quantité au-delà de la Quantité max : calcul prolongé (Contrôles de cohérence)'
          : props.prestation?.type_rendement === 'INTERVALLE' ? 'Calculé d’après la quantité du projet' : undefined">
        <i v-if="(ligne as { hors_intervalle?: boolean }).hors_intervalle" class="bi bi-exclamation-triangle-fill" aria-hidden="true" />
        {{ ligne.rendement_valeur === null || ligne.rendement_valeur === undefined ? '—' : formatNombre(ligne.rendement_valeur) }}
      </span>
    </template>
    <template #cellule-date_livraison_initiale="{ ligne }">{{ ligne.date_livraison_initiale ? formatDate(ligne.date_livraison_initiale) : '—' }}</template>
    <template #cellule-date_livraison="{ ligne }">{{ ligne.date_livraison ? formatDate(ligne.date_livraison) : '—' }}</template>
    <template #cellule-statut="{ ligne }"><StatutSuivi :statut="ligne.statut" /></template>
    <template #cellule-temps_tache="{ ligne }">
      <span class="temps-tache">{{ ligne.temps_tache && Number(ligne.temps_tache) ? `${formatNombre(ligne.temps_tache)} h` : '—' }}</span>
    </template>
    <template #cellule-temps="{ ligne }">
      <span :title="ligne.temps ? 'Temps de prod + contrôle + reprise (feuilles)' : undefined">{{ ligne.temps ? `${formatNombre(ligne.temps)} h` : '—' }}</span>
    </template>
    <template v-if="!lecture" #actions-ligne="{ ligne }">
      <UiBouton variante="fantome" icone="journal-text" petit icone-seule @click.stop="historique = { id: ligne.id, nom: ligne.nom }">Historique</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_blocage')" variante="fantome" petit icone-seule
        :icone="(ligne as { bloque?: boolean }).bloque ? 'lock-fill' : 'unlock'" :class="{ 'bouton-bloque': (ligne as { bloque?: boolean }).bloque }"
        @click.stop="basculerBlocage(ligne as { id: number; nom: string; bloque?: boolean })">{{ (ligne as { bloque?: boolean }).bloque ? 'Débloquer' : 'Bloquer' }}</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_projets')" variante="fantome" icone="pencil" petit icone-seule @click="edition.ouvrir(ligne)">Modifier</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_projets')" variante="fantome" icone="arrow-left-right" petit icone-seule
        @click.stop="ouvrirTransfert(ligne)">Transférer vers une autre prestation</UiBouton>
      <UiBouton v-if="auth.peut('supprimer', 'marches_projets')" variante="fantome" icone="trash" petit icone-seule @click="edition.supprimer(ligne, ligne.nom)">Supprimer</UiBouton>
    </template>
  </TableauDonnees>

  <FormulaireModale
    v-model="edition.ouvert.value"
    :titre="edition.titre.value"
    :champs="champs"
    :valeurs-initiales="edition.valeursInitiales.value"
    :enregistrer="edition.enregistrer"
  />
  <UiModale v-model="transfertOuvert" :titre="transfert ? `Transférer « ${transfert.nom} »` : 'Transférer'" taille="moyenne">
    <div v-if="transfert" class="pile">
      <p class="texte-petit">De la prestation <span class="gras">{{ transfert.prestation_nom }}</span> vers une autre prestation de l’affaire.
        <strong>Rien n’est supprimé</strong> : ses descriptions, ses pointages et ses lignes de feuille (avec toutes leurs données) le suivent ;
        les lignes vont dans la feuille de la nouvelle prestation, et chaque ligne garde une trace dans son historique.</p>
      <div class="champ"><span class="champ-libelle">Nouvelle prestation</span>
        <ChoixRecherche v-model="destination" :options="prestationsTransfert.map((p) => ({ valeur: p.id, libelle: p.nom }))" libelle="Nouvelle prestation"
          placeholder="Choisir" :vide="null" />
      </div>
      <label v-if="destination" class="champ"><span class="champ-libelle">Rendement objectif</span>
        <select v-model="rendementDestination" class="saisie">
          <option v-for="r in rendementsDestination" :key="r.id" :value="r.id">{{ r.valeur }} / j</option>
        </select>
        <span v-if="!rendementsDestination.length" class="champ-erreur">Cette prestation n’a pas de rendement objectif : ajoutez-en un d’abord.</span>
      </label>
      <div class="boutons-transfert">
        <UiBouton @click="transfert = null">Annuler</UiBouton>
        <UiBouton variante="primaire" icone="arrow-left-right" :chargement="transfertEnCours" :desactive="!destination || !rendementDestination"
          @click="transferer">Transférer</UiBouton>
      </div>
    </div>
  </UiModale>
  <HistoriqueMarche v-model="historiqueOuvert" type="projet" :id="historique?.id ?? null" :nom="historique?.nom ?? ''" />
</template>

<style scoped>
.hors-intervalle { color: #b45309; font-weight: 700; }
.etiquette-bloque { display: inline-flex; align-items: center; gap: 3px; margin-left: 6px; padding: 1px 8px; border-radius: 999px;
  background: color-mix(in srgb, var(--rouge) 12%, var(--surface)); color: var(--rouge); font-size: var(--taille-xs); font-weight: 700; }
.bouton-bloque { color: var(--rouge); }
.boutons-transfert { display: flex; justify-content: flex-end; gap: var(--e2); }
.temps-tache { color: var(--marine-clair); font-weight: 600; }
</style>
