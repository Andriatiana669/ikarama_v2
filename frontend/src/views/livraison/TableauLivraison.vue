<!--
  Tableau Livraison : sous-onglets Type de paiement, Livraison et Livraison Sharepoint (fonctionnalités à venir).
  Modules stricts de Paramètres > Autorisation : Tableau Livraison et un module par sous-onglet.
  Même le superadmin n'y a accès que par un rôle.
-->
<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiEtatVide from '@/components/ui/UiEtatVide.vue'

const route = useRoute()
const auth = useAuthStore()
const ONGLETS = [
  { cle: 'paiement', libelle: 'Type de paiement', icone: 'credit-card', route: '/tableau-livraison/type-de-paiement', module: 'tableau_livraison_paiement' },
  { cle: 'livraison', libelle: 'Livraison', icone: 'box-arrow-right', route: '/tableau-livraison/livraison', module: 'tableau_livraison_livraison' },
  { cle: 'sharepoint', libelle: 'Livraison Sharepoint', icone: 'cloud-upload', route: '/tableau-livraison/livraison-sharepoint', module: 'tableau_livraison_sharepoint' },
]
const onglets = computed(() => ONGLETS.filter((o) => auth.peut('voir', o.module)))
const actif = computed(() => ONGLETS.find((o) => o.cle === route.meta.onglet) ?? ONGLETS[0]!)
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Tableau Livraison" :description="`Sous-onglet ${actif.libelle}.`" />
    <nav class="onglets" aria-label="Sous-onglets du Tableau Livraison">
      <RouterLink v-for="o in onglets" :key="o.cle" :to="o.route" class="onglet" :class="{ actif: o.cle === actif.cle }">
        <i :class="`bi bi-${o.icone}`" aria-hidden="true" /> {{ o.libelle }}
      </RouterLink>
    </nav>
    <UiEtatVide class="carte" :icone="actif.icone" :titre="`${actif.libelle} : fonctionnalité à venir`"
      texte="Cet onglet est prêt et protégé par son autorisation. Son contenu sera ajouté prochainement." />
  </div>
</template>

<style scoped>
.onglets { display: flex; gap: var(--e2); border-bottom: 1px solid var(--bordure); }
.onglet { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; border-bottom: 3px solid transparent; color: var(--texte-doux); font-weight: 600; text-decoration: none; }
.onglet.actif { border-bottom-color: var(--rouge); color: var(--marine); }
</style>
