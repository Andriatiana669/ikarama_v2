<!--
  Tableau Livraison (backend/marches/tableau_livraison.py) : sous-onglets Type de paiement, Livraison et
  Livraison Sharepoint. Modules STRICTS de Paramètres > Autorisation : même le superadmin n'y a accès que par un rôle
  (onglet ET sous-onglet). Tableaux : le composant des feuilles (pagination, filtres, colonnes, recherche, export).
  Livraison SharePoint et Livraison : une ligne par projet / commune livré (même règle que Paramètres > Livrable) ;
  les colonnes dont le calcul n'est pas encore défini restent vides.
-->
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { tableauLivraisonApi } from '@/api'
import type { TableauLivraison } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import { sourceLocale } from '@/composables/sourceLocale'
import { useAuthStore } from '@/store/auth'
import type { ChampFormulaire, Colonne } from '@/types'
import { formatNombre } from '@/utils/format'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import TableauDonnees from '@/components/ui/TableauDonnees.vue'

const route = useRoute()
const auth = useAuthStore()
const toast = useToast()
const ONGLETS = [
  { cle: 'paiement', libelle: 'Type de paiement', icone: 'credit-card', route: '/tableau-livraison/type-de-paiement', module: 'tableau_livraison_paiement', tableau: 'types-paiement' as TableauLivraison },
  { cle: 'livraison', libelle: 'Livraison', icone: 'box-arrow-right', route: '/tableau-livraison/livraison', module: 'tableau_livraison_livraison', tableau: 'livraison' as TableauLivraison },
  { cle: 'sharepoint', libelle: 'Livraison Sharepoint', icone: 'cloud-upload', route: '/tableau-livraison/livraison-sharepoint', module: 'tableau_livraison_sharepoint', tableau: 'sharepoint' as TableauLivraison },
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
  { cle: 'factures', libelle: 'Factures' },
  { cle: 'commentaires', libelle: 'Commentaires' },
  { cle: 'semaine', libelle: 'Semaine', triable: true },
]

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
  const tableau = actif.value.tableau
  return sourceLocale(() => tableauLivraisonApi.lister<Record<string, unknown> & { id: number }>(tableau), {
    recherche: tableau === 'types-paiement' ? ['prestation', 'type_paiement_libelle']
      : ['prestation', 'num_affaire', 'nom_affaire', 'projet', 'commune_ou_semaine', 'responsable'],
    filtres: tableau === 'types-paiement' ? { type_paiement: (l, v) => (v === 'aucun' ? !l.type_paiement : l.type_paiement === v) } : {},
    exporter: auth.peut('exporter', actif.value.module) ? (_p, colonnes, nom) => tableauLivraisonApi.exporter(tableau, colonnes, nom) : undefined,
  })
})
const colonnes = computed(() => ({ 'types-paiement': colonnesPaiement, sharepoint: colonnesSharepoint, livraison: colonnesLivraison })[actif.value.tableau])
const filtres = computed(() => (actif.value.tableau === 'types-paiement' ? filtresPaiement : []))
const date = (d: unknown) => (typeof d === 'string' && d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}` : '')
const nombre = (v: unknown) => (typeof v === 'number' ? formatNombre(v) : '')
</script>

<template>
  <div class="page page-large pile">
    <EnTetePage titre="Tableau Livraison" :description="actif.cle === 'paiement' ? 'Le type de paiement de chaque prestation : Fixe, Horaire ou Quantité.'
      : 'Une ligne par projet / commune livré (toutes ses lignes au statut qui active la note de rendement).'" />
    <nav class="onglets" aria-label="Sous-onglets du Tableau Livraison">
      <RouterLink v-for="o in onglets" :key="o.cle" :to="o.route" class="onglet" :class="{ actif: o.cle === actif.cle }">
        <i :class="`bi bi-${o.icone}`" aria-hidden="true" /> {{ o.libelle }}
      </RouterLink>
    </nav>

    <TableauDonnees :key="actif.cle" :titre="actif.libelle" :icone="actif.icone" :cle-stockage="`tableau-livraison-${actif.cle}`"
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
    </TableauDonnees>
    <p v-if="actif.cle !== 'paiement'" class="texte-xs texte-doux">Les colonnes vides seront calculées quand leur fonctionnement sera défini.</p>
  </div>
</template>

<style scoped>
.page-large { max-width: none; }
.onglets { display: flex; gap: var(--e2); border-bottom: 1px solid var(--bordure); }
.onglet { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-bottom: 3px solid transparent; color: var(--texte-doux); font-weight: 600; text-decoration: none; }
.onglet.actif { border-bottom-color: var(--rouge); color: var(--marine); }
.choix-type { min-width: 170px; height: 32px; }
</style>
