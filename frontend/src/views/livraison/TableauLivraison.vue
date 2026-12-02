<!--
  Tableau Livraison (backend/marches/tableau_livraison.py) : sous-onglets Type de paiement, Livraison et
  Livraison Sharepoint. Modules STRICTS de Paramètres > Autorisation : même le superadmin n'y a accès que par un rôle
  (onglet ET sous-onglet). Tableaux : le composant des feuilles (pagination, filtres, colonnes, recherche, export).
  Livraison SharePoint et Livraison : une ligne par projet / commune livré (même règle que Paramètres > Livrable) ;
  les colonnes dont le calcul n'est pas encore défini restent vides.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { tableauLivraisonApi } from '@/api'
import type { TableauLivraison } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import { sourceLocale } from '@/composables/sourceLocale'
import { useAuthStore } from '@/store/auth'
import type { ChampFormulaire, Colonne } from '@/types'
import { formatNombre } from '@/utils/format'
import ChoixMois from '@/components/formulaires/ChoixMois.vue'
import ChoixRecherche from '@/components/formulaires/ChoixRecherche.vue'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import type { DonneeTableau, ParametresTableauLivraison } from '@/api/marches'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'

const route = useRoute()
const auth = useAuthStore()
const toast = useToast()
const ONGLETS = [
  { cle: 'paiement', libelle: 'Type de paiement', icone: 'credit-card', route: '/tableau-livraison/type-de-paiement', module: 'tableau_livraison_paiement', tableau: 'types-paiement' as TableauLivraison },
  { cle: 'livraison', libelle: 'Livraison', icone: 'box-arrow-right', route: '/tableau-livraison/livraison', module: 'tableau_livraison_livraison', tableau: 'livraison' as TableauLivraison },
  { cle: 'sharepoint', libelle: 'Livraison Sharepoint', icone: 'cloud-upload', route: '/tableau-livraison/livraison-sharepoint', module: 'tableau_livraison_sharepoint', tableau: 'sharepoint' as TableauLivraison },
  { cle: 'donnees', libelle: 'Données', icone: 'list-ul', route: '/tableau-livraison/donnees', module: 'tableau_livraison_donnees', tableau: null },
]
const onglets = computed(() => ONGLETS.filter((o) => auth.peut('voir', o.module)))
const actif = computed(() => ONGLETS.find((o) => o.cle === route.meta.onglet) ?? ONGLETS[0]!)

// --- Type de paiement ------------------------------------------------------------------------------
const TYPES = [{ valeur: 'FIXE', libelle: 'Fixe' }, { valeur: 'HORAIRE', libelle: 'Horaire' }, { valeur: 'QUANTITE', libelle: 'Quantité' }]
const colonnesPaiement: Colonne[] = [
  { cle: 'prestation', libelle: 'Prestation', triable: true },
  { cle: 'type_paiement', libelle: 'Type de paiement', triable: true, cleExport: 'type_paiement_libelle' },
]
const filtresPaiement: ChampFormulaire[] = [
  { cle: 'type_paiement', libelle: 'Type de paiement', type: 'select', placeholder: 'Tous', options: [...TYPES, { valeur: 'aucun', libelle: 'Non renseigné' }] },
]
const peutModifierPaiement = computed(() => auth.peut('modifier', 'tableau_livraison_paiement'))
async function changerType(ligne: Record<string, unknown>, valeur: string) {
  try {
    const r = await tableauLivraisonApi.modifierTypePaiement(ligne.id as number, valeur)
    ligne.type_paiement = r.type_paiement
    ligne.type_paiement_libelle = r.type_paiement_libelle
    toast.succes(`« ${ligne.prestation} » : ${r.type_paiement_libelle || 'type de paiement retiré'}`)
  } catch (e) {
    toast.erreur(e)
  }
}

// --- Livraison SharePoint ----------------------------------------------------------------------------
const colonnesSharepoint: Colonne[] = [
  { cle: 'agence', libelle: 'Agence', triable: true },
  { cle: 'responsable', libelle: 'Responsable', triable: true },
  { cle: 'num_affaire', libelle: 'Num Affaire', triable: true },
  { cle: 'nom_affaire', libelle: 'Nom Affaire', triable: true },
  { cle: 'projet', libelle: 'Projets / Communes', triable: true },
  { cle: 'prestation', libelle: 'Prestation', triable: true },
  { cle: 'quantite', libelle: 'Quantités', triable: true, alignement: 'droite' },
  { cle: 'unite', libelle: 'U' },
  { cle: 'temps', libelle: 'Temps', triable: true, alignement: 'droite' },
  { cle: 'rendement', libelle: 'Rendement', triable: true, alignement: 'droite' },
  { cle: 'date_livraison', libelle: 'Date de livraison', triable: true },
  { cle: 'date_livraison_initiale', libelle: 'Date de livraison initiale', triable: true },
  { cle: 'difference', libelle: 'Différence', triable: true, alignement: 'droite' },
  { cle: 'factures', libelle: 'Factures', triable: true, cleExport: 'factures_libelle' },
  { cle: 'commentaires', libelle: 'Commentaires' },
  { cle: 'semaine', libelle: 'Semaine', triable: true, cleExport: 'semaine_libelle' },
]

// Saisies (droit Modifier) : listes déroulantes avec recherche ; la ligne revient recalculée (rendement, différence)
const peutModifierSharepoint = computed(() => auth.peut('modifier', 'tableau_livraison_sharepoint'))
const agences = ref<DonneeTableau[]>([])
async function chargerAgences() {
  if (!auth.peut('voir', 'tableau_livraison_sharepoint') && !auth.peut('voir', 'tableau_livraison_donnees')) return
  try {
    agences.value = await tableauLivraisonApi.donnees('AGENCE')
  } catch {
    agences.value = []
  }
}
onMounted(chargerAgences)
const optionsAgences = computed(() => agences.value.map((a) => ({ valeur: a.id, libelle: a.valeur })))
const optionsSemaines = Array.from({ length: 52 }, (_, i) => ({ valeur: i + 1, libelle: `S${i + 1}` }))
// Couleurs réglables dans Données : la Différence (positive, négative, 0) et une couleur par mois de facturation
const parametres = ref<ParametresTableauLivraison>({ couleur_positive: '#FFC7CE', couleur_negative: '#92D050', couleur_zero: '#00B050',
  couleurs_factures: ['#DBEAFE', '#FEF3C7', '#DCFCE7', '#FCE7F3'] })
async function chargerParametres() {
  try {
    parametres.value = await tableauLivraisonApi.parametres()
  } catch {
    // sans accès : couleurs par défaut
  }
}
onMounted(chargerParametres)
// Mois de facturation présents (dans l'ordre) : chaque mois a sa couleur, et deux mois qui se suivent n'ont pas la même
const moisFactures = ref<string[]>([])
function styleLigne(ligne: Record<string, unknown>) {
  if (actif.value.cle !== 'sharepoint' || !ligne.factures) return undefined
  const couleurs = parametres.value.couleurs_factures.length ? parametres.value.couleurs_factures : ['#DBEAFE']
  return { background: couleurs[moisFactures.value.indexOf(String(ligne.factures)) % couleurs.length]! }
}
const tableauSharepoint = ref<{ recharger: () => void } | null>(null)
async function enregistrerSharepoint(ligne: Record<string, unknown>, champ: string, valeur: unknown) {
  try {
    Object.assign(ligne, await tableauLivraisonApi.modifierSharepoint(ligne.id as number, { [champ]: valeur }))
    if (champ === 'factures') tableauSharepoint.value?.recharger()   // regroupement par mois : la ligne change de place
  } catch (e) {
    toast.erreur(e)
  }
}
/** Différence (jours) : couleurs positive / négative / 0 réglables dans Données */
const couleurDifference = (d: unknown) => (typeof d !== 'number' ? undefined
  : d > 0 ? parametres.value.couleur_positive : d < 0 ? parametres.value.couleur_negative : parametres.value.couleur_zero)

// Données > Couleurs (droit Modifier)
const brouillon = ref<ParametresTableauLivraison | null>(null)
function modifierCouleurs() {
  brouillon.value = JSON.parse(JSON.stringify(parametres.value))
}
async function enregistrerCouleurs() {
  if (!brouillon.value) return
  try {
    parametres.value = await tableauLivraisonApi.enregistrerParametres(brouillon.value)
    brouillon.value = null
    toast.succes('Couleurs enregistrées')
  } catch (e) {
    toast.erreur(e)
  }
}
function melangerCouleurs() {
  if (!brouillon.value) return
  const liste = [...brouillon.value.couleurs_factures]
  for (let i = liste.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[liste[i], liste[j]] = [liste[j]!, liste[i]!]
  }
  brouillon.value.couleurs_factures = liste
}
function ajouterCouleur() {
  if (!brouillon.value) return
  const h = Math.floor(Math.random() * 360)
  const hsl = (l: number) => {   // couleur pastel aléatoire, lisible sous le texte
    const a = 0.7 * Math.min(l, 1 - l)
    const f = (n: number) => { const k = (n + h / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))) }
    return `#${[f(0), f(8), f(4)].map((x) => x.toString(16).padStart(2, '0')).join('')}`.toUpperCase()
  }
  brouillon.value.couleurs_factures.push(hsl(0.88))
}

// --- Données (listes de choix) ------------------------------------------------------------------------------
const peutModifierDonnees = computed(() => auth.peut('modifier', 'tableau_livraison_donnees'))
const nouvelleAgence = ref('')
const enEdition = ref<{ id: number; valeur: string } | null>(null)
async function ajouterAgence() {
  const valeur = nouvelleAgence.value.trim()
  if (!valeur) return
  try {
    await tableauLivraisonApi.ajouterDonnee(valeur)
    nouvelleAgence.value = ''
    await chargerAgences()
  } catch (e) {
    toast.erreur(e)
  }
}
async function renommerAgence() {
  if (!enEdition.value) return
  try {
    await tableauLivraisonApi.modifierDonnee(enEdition.value.id, enEdition.value.valeur)
    enEdition.value = null
    await chargerAgences()
  } catch (e) {
    toast.erreur(e)
  }
}
async function supprimerAgence(a: DonneeTableau) {
  if (!window.confirm(`Supprimer l’agence « ${a.valeur} » ? Les lignes qui l’utilisent repasseront à vide.`)) return
  try {
    await tableauLivraisonApi.supprimerDonnee(a.id)
    await chargerAgences()
  } catch (e) {
    toast.erreur(e)
  }
}
watch(() => actif.value.cle, (c) => {
  if (c === 'donnees' || c === 'sharepoint') {
    chargerAgences()
    chargerParametres()
  }
})

// --- Livraison -------------------------------------------------------------------------------------------
const colonnesLivraison: Colonne[] = [
  { cle: 'prestation', libelle: 'Prestation', triable: true },
  { cle: 'num_affaire', libelle: 'N°d’affaire', triable: true },
  { cle: 'nom_affaire', libelle: 'Nom d’affaire', triable: true },
  { cle: 'commune_ou_semaine', libelle: 'Commune ou semaine', triable: true },
  { cle: 'unite', libelle: 'Unité' },
  { cle: 'pu', libelle: 'PU', triable: true, alignement: 'droite' },
  { cle: 'etat', libelle: 'Etat', triable: true },
  { cle: 'date_livraison', libelle: 'Date de livraison', triable: true },
  { cle: 'livrables_controle', libelle: 'Livrables (contrôle)', alignement: 'droite' },
  { cle: 'echantillonage', libelle: 'Echantillonage', alignement: 'droite' },
  { cle: 'total_encours', libelle: 'Total encours', alignement: 'droite' },
  { cle: 'facturable', libelle: 'Facturable', alignement: 'droite' },
]

// --- Source du tableau actif (rechargée à chaque changement d'onglet grâce à :key) -------------------------
const source = computed(() => {
  const tableau = actif.value.tableau ?? 'types-paiement'
  const charger = async () => {
    const lignes = await tableauLivraisonApi.lister<Record<string, unknown> & { id: number }>(tableau)
    if (tableau === 'sharepoint') moisFactures.value = [...new Set(lignes.map((l) => String(l.factures || '')).filter(Boolean))].sort()
    return lignes
  }
  return sourceLocale(charger, {
    grouper: tableau === 'sharepoint' ? (l) => String(l.factures || '') : undefined,
    recherche: tableau === 'types-paiement' ? ['prestation', 'type_paiement_libelle']
      : ['prestation', 'num_affaire', 'nom_affaire', 'projet', 'commune_ou_semaine', 'responsable'],
    filtres: tableau === 'types-paiement' ? { type_paiement: (l, v) => (v === 'aucun' ? !l.type_paiement : l.type_paiement === v) } : {},
    exporter: auth.peut('exporter', actif.value.module) ? (_p, colonnes, nom) => tableauLivraisonApi.exporter(tableau, colonnes, nom) : undefined,
  })
})
const colonnes = computed(() => ({ 'types-paiement': colonnesPaiement, sharepoint: colonnesSharepoint, livraison: colonnesLivraison })[actif.value.tableau ?? 'types-paiement'])
const filtres = computed(() => (actif.value.tableau === 'types-paiement' ? filtresPaiement : []))
const date = (d: unknown) => (typeof d === 'string' && d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : '')
const nombre = (v: unknown) => (typeof v === 'number' ? formatNombre(v) : '')
</script>

<template>
  <div class="page page-large pile">
    <EnTetePage titre="Tableau Livraison" :description="actif.cle === 'paiement' ? 'Le type de paiement de chaque prestation : Fixe, Horaire ou Quantité.'
      : actif.cle === 'donnees' ? 'Les listes de choix du Tableau Livraison.'
        : 'Une ligne par projet / commune livré (toutes ses lignes au statut qui active la note de rendement).'" />
    <nav class="onglets" aria-label="Sous-onglets du Tableau Livraison">
      <RouterLink v-for="o in onglets" :key="o.cle" :to="o.route" class="onglet" :class="{ actif: o.cle === actif.cle }">
        <i :class="`bi bi-${o.icone}`" aria-hidden="true" /> {{ o.libelle }}
      </RouterLink>
    </nav>

    <!-- Données : listes de choix (agences) -->
    <section v-if="actif.cle === 'donnees'" class="carte carte-corps donnees">
      <h2 class="titre-section"><i class="bi bi-building" aria-hidden="true" /> Agences <span class="texte-xs texte-doux">(liste « Agence » de Livraison SharePoint)</span></h2>
      <form v-if="peutModifierDonnees" class="ajout" @submit.prevent="ajouterAgence">
        <input v-model="nouvelleAgence" class="saisie" maxlength="150" placeholder="Nouvelle agence" aria-label="Nouvelle agence" />
        <UiBouton type="submit" variante="primaire" icone="plus-lg" :desactive="!nouvelleAgence.trim()">Ajouter</UiBouton>
      </form>
      <p v-if="!agences.length" class="texte-petit texte-doux">Aucune agence pour le moment.</p>
      <ul v-else class="liste-donnees">
        <li v-for="a in agences" :key="a.id">
          <form v-if="enEdition?.id === a.id" class="ajout" @submit.prevent="renommerAgence">
            <input v-model="enEdition.valeur" class="saisie" maxlength="150" aria-label="Nom de l’agence" />
            <UiBouton type="submit" petit variante="primaire" icone="check-lg">Enregistrer</UiBouton>
            <UiBouton petit @click="enEdition = null">Annuler</UiBouton>
          </form>
          <template v-else>
            <span class="gras">{{ a.valeur }}</span>
            <span v-if="peutModifierDonnees" class="actions-donnee">
              <UiBouton variante="fantome" petit icone="pencil" icone-seule @click="enEdition = { id: a.id, valeur: a.valeur }">Renommer {{ a.valeur }}</UiBouton>
              <UiBouton variante="fantome" petit icone="trash" icone-seule @click="supprimerAgence(a)">Supprimer {{ a.valeur }}</UiBouton>
            </span>
          </template>
        </li>
      </ul>
    </section>

    <section v-if="actif.cle === 'donnees'" class="carte carte-corps donnees">
      <h2 class="titre-section"><i class="bi bi-palette" aria-hidden="true" /> Couleurs <span class="texte-xs texte-doux">(Livraison SharePoint)</span></h2>
      <template v-if="!brouillon">
        <div class="apercu-couleurs">
          <span class="texte-petit">Différence :</span>
          <span class="difference" :style="{ background: parametres.couleur_positive }">positive</span>
          <span class="difference" :style="{ background: parametres.couleur_negative }">négative</span>
          <span class="difference" :style="{ background: parametres.couleur_zero }">0</span>
        </div>
        <div class="apercu-couleurs">
          <span class="texte-petit">Mois de facturation :</span>
          <span v-for="(c, i) in parametres.couleurs_factures" :key="i" class="pastille-couleur" :style="{ background: c }" :title="c" />
        </div>
        <UiBouton v-if="peutModifierDonnees" icone="pencil" @click="modifierCouleurs">Modifier les couleurs</UiBouton>
      </template>
      <form v-else class="pile" @submit.prevent="enregistrerCouleurs">
        <div class="couleurs-difference">
          <label v-for="c in [{ cle: 'couleur_positive', l: 'Différence positive' }, { cle: 'couleur_negative', l: 'Différence négative' }, { cle: 'couleur_zero', l: 'Différence 0' }]"
            :key="c.cle" class="couleur">
            <input v-model="(brouillon as any)[c.cle]" type="color" :aria-label="c.l" />
            <span>{{ c.l }}</span><code>{{ (brouillon as any)[c.cle] }}</code>
          </label>
        </div>
        <div>
          <p class="texte-petit">Mois de facturation (une couleur par mois, dans l’ordre ; la liste recommence si elle est trop courte) :</p>
          <div class="palette">
            <span v-for="(_, i) in brouillon.couleurs_factures" :key="i" class="couleur-palette">
              <input v-model="brouillon.couleurs_factures[i]" type="color" :aria-label="`Couleur ${i + 1}`" />
              <button v-if="brouillon.couleurs_factures.length > 1" type="button" class="retirer" :aria-label="`Retirer la couleur ${i + 1}`"
                @click="brouillon.couleurs_factures.splice(i, 1)"><i class="bi bi-x" aria-hidden="true" /></button>
            </span>
            <UiBouton petit icone="plus-lg" @click="ajouterCouleur">Couleur aléatoire</UiBouton>
            <UiBouton petit icone="shuffle" @click="melangerCouleurs">Mélanger</UiBouton>
          </div>
        </div>
        <div class="boutons"><UiBouton @click="brouillon = null">Annuler</UiBouton><UiBouton type="submit" variante="primaire" icone="check-lg">Enregistrer</UiBouton></div>
      </form>
    </section>

    <TableauDonnees v-else :key="actif.cle" :ref="(e) => (tableauSharepoint = actif.cle === 'sharepoint' ? (e as typeof tableauSharepoint) : null)"
      :style-ligne="styleLigne" :titre="actif.libelle" :icone="actif.icone" :cle-stockage="`tableau-livraison-${actif.cle}`"
      :source="source" :colonnes="colonnes" :filtres="filtres" :taille-page="25" :cliquable="false"
      :vide-titre="actif.cle === 'paiement' ? 'Aucune prestation' : 'Aucun projet / commune livré'"
      :vide-texte="actif.cle === 'paiement' ? 'Les prestations se créent dans Marchés > Ajouter un marché.' : 'Un projet apparaît ici quand toutes ses lignes de feuille sont au statut qui active la note de rendement.'">
      <!-- Type de paiement : choix dans le tableau (droit Modifier) -->
      <template #cellule-type_paiement="{ ligne }">
        <select v-if="peutModifierPaiement" class="saisie choix-type" :value="ligne.type_paiement" :aria-label="`Type de paiement de ${ligne.prestation}`"
          @click.stop @change="changerType(ligne, ($event.target as HTMLSelectElement).value)">
          <option value="">— Non renseigné —</option>
          <option v-for="t in TYPES" :key="t.valeur" :value="t.valeur">{{ t.libelle }}</option>
        </select>
        <span v-else-if="ligne.type_paiement_libelle" class="badge">{{ ligne.type_paiement_libelle }}</span>
        <span v-else class="texte-leger">Non renseigné</span>
      </template>
      <template #cellule-prestation="{ ligne }"><span class="gras">{{ ligne.prestation }}</span></template>
      <template #cellule-quantite="{ ligne }">{{ nombre(ligne.quantite) }}</template>
      <template #cellule-temps="{ ligne }">{{ typeof ligne.temps === 'number' ? `${nombre(ligne.temps)} h` : '' }}</template>
      <template #cellule-date_livraison="{ ligne }">{{ date(ligne.date_livraison) }}</template>
      <!-- Livraison SharePoint : saisies -->
      <template v-if="actif.cle === 'sharepoint'" #cellule-agence="{ ligne }">
        <ChoixRecherche v-if="peutModifierSharepoint" :model-value="(ligne.agence_id as number | null)" :options="optionsAgences" :libelle="`Agence de ${ligne.projet}`"
          placeholder="Choisir" @choisi="(v) => enregistrerSharepoint(ligne, 'agence', v)" />
        <span v-else>{{ ligne.agence }}</span>
      </template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-responsable="{ ligne }">
        <ChoixRecherche v-if="peutModifierSharepoint" :model-value="(ligne.responsable_id as number | null)" :libelle="`Responsable de ${ligne.projet}`"
          :options="(ligne.responsables as { id: number; identifiant: string; nom_affiche: string }[]).map((r) => ({ valeur: r.id, libelle: r.identifiant, detail: r.nom_affiche }))"
          placeholder="Choisir" @choisi="(v) => enregistrerSharepoint(ligne, 'responsable', v)" />
        <span v-else>{{ ligne.responsable }}</span>
      </template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-rendement="{ ligne }">{{ nombre(ligne.rendement) }}</template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-date_livraison_initiale="{ ligne }">{{ date(ligne.date_livraison_initiale) }}</template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-difference="{ ligne }">
        <span v-if="typeof ligne.difference === 'number'" class="difference" :style="{ background: couleurDifference(ligne.difference) }">{{ ligne.difference }}</span>
      </template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-factures="{ ligne }">
        <ChoixMois v-if="peutModifierSharepoint" :model-value="(ligne.factures as string) || ''" :libelle="`Factures de ${ligne.projet}`"
          @choisi="(v) => enregistrerSharepoint(ligne, 'factures', v)" />
        <span v-else>{{ ligne.factures_libelle }}</span>
      </template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-commentaires="{ ligne }">
        <input v-if="peutModifierSharepoint" class="saisie commentaire" :value="ligne.commentaires" maxlength="5000" :aria-label="`Commentaires de ${ligne.projet}`"
          @click.stop @change="enregistrerSharepoint(ligne, 'commentaires', ($event.target as HTMLInputElement).value)" @keydown.enter="($event.target as HTMLInputElement).blur()" />
        <span v-else>{{ ligne.commentaires }}</span>
      </template>
      <template v-if="actif.cle === 'sharepoint'" #cellule-semaine="{ ligne }">
        <ChoixRecherche v-if="peutModifierSharepoint" :model-value="(ligne.semaine as number | null)" :options="optionsSemaines" :libelle="`Semaine de ${ligne.projet}`"
          placeholder="—" @choisi="(v) => enregistrerSharepoint(ligne, 'semaine', v)" />
        <span v-else>{{ ligne.semaine_libelle }}</span>
      </template>
    </TableauDonnees>
    <p v-if="actif.cle === 'livraison'" class="texte-xs texte-doux">Les colonnes vides seront calculées quand leur fonctionnement sera défini.</p>
    <p v-if="actif.cle === 'sharepoint'" class="texte-xs texte-doux">Lignes regroupées par mois de facturation (une couleur par mois). Les deux dates viennent du
      projet (Marchés). Rendement = Quantités ÷ Temps × heures par jour ; Différence = Date de livraison initiale − Date de livraison (jours) :
      <span class="difference" :style="{ background: parametres.couleur_positive }">positive</span>
      <span class="difference" :style="{ background: parametres.couleur_negative }">négative</span>
      <span class="difference" :style="{ background: parametres.couleur_zero }">0</span> (couleurs réglables dans Données).</p>
  </div>
</template>

<style scoped>
.page-large { max-width: none; }
.onglets { display: flex; gap: var(--e2); border-bottom: 1px solid var(--bordure); }
.onglet { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-bottom: 3px solid transparent; color: var(--texte-doux); font-weight: 600; text-decoration: none; }
.onglet.actif { border-bottom-color: var(--rouge); color: var(--marine); }
.choix-type { min-width: 170px; height: 32px; }
.date-initiale { width: 150px; height: 32px; }
.commentaire { min-width: 200px; height: 32px; }
.difference { display: inline-block; min-width: 34px; padding: 2px 8px; border-radius: 4px; color: #1f2937; font-weight: 800; text-align: center; }
.apercu-couleurs { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.pastille-couleur { width: 26px; height: 26px; border-radius: 6px; border: 1px solid var(--bordure-forte); }
.couleurs-difference { display: flex; flex-wrap: wrap; gap: var(--e3); }
.couleur { display: inline-flex; align-items: center; gap: 6px; font-size: var(--taille-s); }
.couleur input, .couleur-palette input { width: 40px; height: 32px; padding: 0; border: 1px solid var(--bordure-forte); border-radius: 6px; cursor: pointer; }
.palette { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 6px; }
.couleur-palette { position: relative; display: inline-flex; }
.couleur-palette .retirer { position: absolute; top: -8px; right: -8px; width: 18px; height: 18px; border: none; border-radius: 50%; background: var(--rouge);
  color: #fff; font-size: 0.7rem; line-height: 18px; padding: 0; cursor: pointer; }
.boutons { display: flex; justify-content: flex-end; gap: var(--e2); }
.donnees { display: flex; flex-direction: column; gap: var(--e3); max-width: 720px; }
.titre-section { display: flex; align-items: baseline; gap: var(--e2); font-size: var(--taille-m); color: var(--marine); }
.ajout { display: flex; gap: var(--e2); align-items: center; }
.ajout .saisie { flex: 1; }
.liste-donnees { list-style: none; display: flex; flex-direction: column; gap: 4px; }
.liste-donnees li { display: flex; align-items: center; justify-content: space-between; gap: var(--e2); padding: 6px 10px; border-radius: var(--rayon-s); background: var(--surface-douce); }
.liste-donnees li form { flex: 1; }
</style>
