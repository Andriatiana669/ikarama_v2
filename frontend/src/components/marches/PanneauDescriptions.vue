<!--
  Descriptions d'un Projet / Commune (propres à ce projet).
  Il faut d'abord choisir une affaire, une prestation et un projet.
  La somme de leurs quantités devient automatiquement la quantité du projet.
  lecture (Mes marchés) : consultation seulement.
-->
<script setup lang="ts">
import { useToast } from '@/composables/useToast'
import HistoriqueMarche from '@/components/marches/HistoriqueMarche.vue'
import { useAuthStore } from '@/store/auth'
import { computed, ref } from 'vue'
import { descriptionsApi } from '@/api'
import { useEdition } from '@/composables/useEdition'
import type { Affaire, ChampFormulaire, Colonne, DescriptionProjet, Prestation, Projet } from '@/types'
import { formatNombre } from '@/utils/format'
import FormulaireModale from '@/components/formulaires/FormulaireModale.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'
import StatutSuivi from './StatutSuivi.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import { LIGNES_PAR_PAGE_MARCHE } from './constantes'

const props = defineProps<{
  affaire: Affaire | null
  prestation: Prestation | null
  projet: Projet | null
  lecture?: boolean
}>()
/** Une description a changé : la quantité du projet est à relire */
const emit = defineEmits<{ modifie: [] }>()

const tableau = ref<{ recharger: () => void } | null>(null)
const edition = useEdition(
  descriptionsApi,
  {
    nom: 'description',
    feminin: true,
    messageSuppression:
      'Sa ligne sera aussi retirée des feuilles si elle est vide. Si des données y ont déjà été saisies, la suppression sera refusée.',
    valeursCreation: () => ({ projet: props.projet?.id }),
    preparer: (d) => ({ quantite: d.quantite === null ? '' : Number(d.quantite) }),
  },
  () => {
    tableau.value?.recharger()
    emit('modifie')
  },
)

const inactif = computed(() =>
  !props.affaire
    ? { titre: 'Choisissez une affaire', texte: 'Puis une prestation et un projet / une commune.' }
    : !props.prestation
      ? { titre: 'Choisissez une prestation', texte: 'Puis un projet / une commune.' }
      : !props.projet
        ? { titre: 'Choisissez un projet / une commune', texte: 'Ses descriptions apparaîtront ici.' }
        : null,
)

const unite = computed(() => props.projet?.unite || props.prestation?.unite || '')

const colonnes = computed<Colonne[]>(() => [
  { cle: 'numero', libelle: 'ID', triable: true, largeur: '52px' },
  { cle: 'nom', libelle: 'Description', triable: true },
  ...(props.affaire?.report_dt ? [{ cle: 'quantite_lineaire', libelle: 'Quantité linéaire (ML)', alignement: 'droite' as const }] : []),
  { cle: 'quantite', libelle: `Quantité${unite.value ? ` (${unite.value})` : ''}`, triable: true, alignement: 'droite' },
  ...(props.prestation?.ajuster_difficulte ? [{ cle: 'difficulte', libelle: 'Difficulté', triable: true }] : []),
  { cle: 'temps', libelle: 'Temps' },
  { cle: 'statut', libelle: 'Statut' },
])

const NIVEAUX_DIFFICULTE = ['Très facile', 'Facile', 'Normale', 'Difficile', 'Très difficile']   // 1 … 5
const champs = computed<ChampFormulaire[]>(() => [
  { cle: 'nom', libelle: 'Description', type: 'texte', requis: true, pleineLargeur: true },
  // Prestation « Ajuster selon la difficulté » : 1 (très facile) … 5 (très difficile), 3 = normale par défaut
  ...(props.prestation?.ajuster_difficulte ? [{
    cle: 'difficulte', libelle: 'Difficulté', type: 'select' as const, defaut: 3,
    options: NIVEAUX_DIFFICULTE.map((l, i) => ({ valeur: i + 1, libelle: `${i + 1} : ${l}` })),
    aide: 'Le Rendement prod et le Rendement total comptent la quantité × le coefficient de cette difficulté (Paramètres > Rendement & Note).',
  }] : []),
  ...(props.affaire?.report_dt
    ? [{
        cle: 'quantite_lineaire', libelle: 'Quantité linéaire (ML)', type: 'nombre' as const,
        aide: `Report DT : arrondie à 2 décimales, peut rester vide. Quantité = Quantité linéaire × Surface (${props.projet?.surface_m2 ?? '—'} m²) ÷ Linéaire total, calculée automatiquement.`,
      }]
    : [{
        cle: 'quantite', libelle: `Quantité${unite.value ? ` (${unite.value})` : ''}`, type: 'nombre' as const,
        aide: 'Ajoutée automatiquement à la quantité du projet.',
      }]),
])

const titre = computed(() => (props.projet ? `Descriptions – ${props.projet.nom}` : 'Descriptions'))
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
    await descriptionsApi.action(element.id, 'bloquer', { bloque: !element.bloque })
    toastBlocage.succes(`« ${element.nom} » ${element.bloque ? 'débloqué(e)' : 'bloqué(e)'}`)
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
    :titre="titre"
    icone="card-checklist"
    cle-stockage="marches-descriptions-projet"
    :source="descriptionsApi"
    :colonnes="colonnes"
    :parametres="{ projet: projet?.id ?? '' }"
    :inactif="inactif"
    :deplacable="!lecture"
    :cliquable="false"
    placeholder-recherche="Rechercher une description"
    vide-titre="Aucune description pour ce projet"
    :vide-texte="lecture ? undefined : 'Ajoutez les descriptions et leurs quantités : leur somme devient la quantité du projet.'"
  >
    <template #actions>
      <span v-if="projet" class="total" title="Quantité du projet = somme des descriptions">
        Total : {{ formatNombre(projet.quantite) }} {{ unite }}
      </span>
      <UiBouton v-if="!lecture && !inactif && auth.peut('creer', 'marches_descriptions')" variante="secondaire" petit icone="plus-lg" @click="edition.ouvrir()">
        Nouvelle description
      </UiBouton>
    </template>
    <template #cellule-quantite_lineaire="{ ligne }">{{ ligne.quantite_lineaire === null ? '—' : formatNombre(ligne.quantite_lineaire) }}</template>
    <template #cellule-difficulte="{ ligne }">
      <span v-if="(ligne as { difficulte?: number | null }).difficulte" class="niveau-difficulte"
        :title="`Coefficient mémorisé : × ${Number((ligne as { coefficient_difficulte?: string }).coefficient_difficulte ?? 1).toLocaleString('fr-FR')}`">
        {{ (ligne as { difficulte?: number }).difficulte }} · {{ NIVEAUX_DIFFICULTE[((ligne as { difficulte?: number }).difficulte ?? 3) - 1] }}
        <span class="texte-xs texte-doux">(× {{ Number((ligne as { coefficient_difficulte?: string }).coefficient_difficulte ?? 1).toLocaleString('fr-FR') }})</span></span>
      <span v-else class="texte-leger">—</span>
    </template>
    <template #cellule-nom="{ ligne }"><span class="gras">{{ ligne.nom }}</span>
      <span v-if="(ligne as { bloque?: boolean }).bloque" class="etiquette-bloque"
        title="Bloqué à la main : plus de pointage ni de saisie dans ses lignes de feuille, sauf pour la personne qui a bloqué">
        <i class="bi bi-lock-fill" aria-hidden="true" /> Bloqué{{ (ligne as { bloque_par_nom?: string | null }).bloque_par_nom ? ` par ${(ligne as { bloque_par_nom?: string | null }).bloque_par_nom}` : '' }}</span></template>
    <template #cellule-quantite="{ ligne }">{{ formatNombre(ligne.quantite) }}</template>
    <template #cellule-temps="{ ligne }">
      <span :title="ligne.temps ? 'Temps de prod + contrôle + reprise (feuilles)' : undefined">{{ ligne.temps ? `${formatNombre(ligne.temps)} h` : '—' }}</span>
    </template>
    <template #cellule-statut="{ ligne }"><StatutSuivi :statut="ligne.statut" /></template>
    <template v-if="!lecture" #actions-ligne="{ ligne }">
      <UiBouton variante="fantome" icone="journal-text" petit icone-seule @click.stop="historique = { id: ligne.id, nom: ligne.nom }">Historique</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_blocage')" variante="fantome" petit icone-seule
        :icone="(ligne as { bloque?: boolean }).bloque ? 'lock-fill' : 'unlock'" :class="{ 'bouton-bloque': (ligne as { bloque?: boolean }).bloque }"
        @click.stop="basculerBlocage(ligne as { id: number; nom: string; bloque?: boolean })">{{ (ligne as { bloque?: boolean }).bloque ? 'Débloquer' : 'Bloquer' }}</UiBouton>
      <UiBouton v-if="auth.peut('modifier', 'marches_descriptions')" variante="fantome" icone="pencil" petit icone-seule @click="edition.ouvrir(ligne as DescriptionProjet)">Modifier</UiBouton>
      <UiBouton v-if="auth.peut('supprimer', 'marches_descriptions')" variante="fantome" icone="trash" petit icone-seule @click="edition.supprimer(ligne as DescriptionProjet, ligne.nom)">Supprimer</UiBouton>
    </template>
  </TableauDonnees>

  <FormulaireModale
    v-model="edition.ouvert.value"
    :titre="edition.titre.value"
    :champs="champs"
    :valeurs-initiales="edition.valeursInitiales.value"
    :enregistrer="edition.enregistrer"
  />
  <HistoriqueMarche v-model="historiqueOuvert" type="description" :id="historique?.id ?? null" :nom="historique?.nom ?? ''" />
</template>

<style scoped>
.etiquette-bloque { display: inline-flex; align-items: center; gap: 3px; margin-left: 6px; padding: 1px 8px; border-radius: 999px;
  background: color-mix(in srgb, var(--rouge) 12%, var(--surface)); color: var(--rouge); font-size: var(--taille-xs); font-weight: 700; }
.bouton-bloque { color: var(--rouge); }
.total {
  padding: 2px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
  font-size: var(--taille-s);
  font-weight: 600;
  white-space: nowrap;
}
</style>
