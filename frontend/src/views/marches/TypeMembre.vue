<!--
  Marchés > Type de membre (module « Marchés > Type de membre » ; backend/marches/suivi_membres.py) : pour l'affaire
  choisie, les membres actuels (permanents, renforts) et tout l'historique (ajouts, retraits, passages
  permanent <-> renfort), avec la date et l'auteur.
-->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { typeMembreApi } from '@/api'
import type { HistoriqueTypeMembre } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import { useTypeMembre } from '@/composables/useTypeMembre'
import { useAuthStore } from '@/store/auth'
import ChoixRecherche from '@/components/formulaires/ChoixRecherche.vue'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import UiChargement from '@/components/ui/UiChargement.vue'
import UiEtatVide from '@/components/ui/UiEtatVide.vue'
import UiPersonnes from '@/components/ui/UiPersonnes.vue'

const toast = useToast()
const auth = useAuthStore()
const typeMembre = useTypeMembre()
const affaires = ref<{ id: number; nom: string; actif: boolean }[]>([])
const affaire = ref<number | null>(null)
const donnees = ref<Awaited<ReturnType<typeof typeMembreApi.lire>> | null>(null)
const chargement = ref(false)
const filtre = ref<'' | 'CHANGEMENT' | 'AJOUT' | 'RETRAIT'>('')

onMounted(async () => {
  try {
    affaires.value = await typeMembreApi.affaires()
  } catch (e) {
    toast.erreur(e)
  }
})
watch(affaire, async (id) => {
  donnees.value = null
  if (!id) return
  chargement.value = true
  try {
    donnees.value = await typeMembreApi.lire(id)
  } catch (e) {
    toast.erreur(e)
  } finally {
    chargement.value = false
  }
})
const options = computed(() => affaires.value.map((a) => ({ valeur: a.id, libelle: a.nom, detail: a.actif ? '' : 'archivée' })))
const historique = computed<HistoriqueTypeMembre[]>(() => (donnees.value?.historique ?? []).filter((h) => !filtre.value || h.code_action === filtre.value))
const couleur = (type: string) => typeMembre.couleur(type === 'Renfort' ? 'RENFORT' : 'PERMANENT')
const date = (d: string) => new Date(d).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
async function exporter() {
  if (!donnees.value) return
  try {
    await typeMembreApi.exporter(donnees.value.affaire.id, donnees.value.affaire.nom)
  } catch (e) {
    toast.erreur(e)
  }
}
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Type de membre" description="L’historique des membres d’une affaire : ajouts, retraits et passages permanent / renfort, avec la date et l’auteur." />
    <section class="carte carte-corps choix-affaire">
      <span class="champ-libelle">Affaire</span>
      <ChoixRecherche v-model="affaire" :options="options" libelle="Affaire" placeholder="Choisir une affaire" :vide="null" />
      <UiBouton v-if="donnees && auth.peut('exporter', 'marches_type_membre')" icone="download" @click="exporter">Exporter</UiBouton>
    </section>

    <UiChargement v-if="chargement" />
    <UiEtatVide v-else-if="!donnees" class="carte" icone="people" titre="Choisissez une affaire" texte="Ses membres actuels et tout l’historique des changements s’afficheront ici." />
    <template v-else>
      <div class="membres">
        <section class="carte carte-corps">
          <h2 class="titre-section"><span class="pastille" :style="{ background: typeMembre.couleur('PERMANENT') }" /> Permanents ({{ donnees.permanents.length }})</h2>
          <UiPersonnes v-if="donnees.permanents.length" :personnes="donnees.permanents" />
          <p v-else class="texte-petit texte-doux">Aucun.</p>
        </section>
        <section class="carte carte-corps">
          <h2 class="titre-section"><span class="pastille" :style="{ background: typeMembre.couleur('RENFORT') }" /> Renforts ({{ donnees.renforts.length }})</h2>
          <UiPersonnes v-if="donnees.renforts.length" :personnes="donnees.renforts" />
          <p v-else class="texte-petit texte-doux">Aucun.</p>
        </section>
      </div>

      <section class="carte carte-corps">
        <header class="tete">
          <h2 class="titre-section"><i class="bi bi-clock-history" aria-hidden="true" /> Historique ({{ historique.length }})</h2>
          <div class="bascule" role="radiogroup" aria-label="Filtrer l’historique">
            <button v-for="o in [{ v: '', l: 'Tout' }, { v: 'CHANGEMENT', l: 'Passages' }, { v: 'AJOUT', l: 'Ajouts' }, { v: 'RETRAIT', l: 'Retraits' }]" :key="o.v"
              type="button" role="radio" :aria-checked="filtre === o.v" :class="{ actif: filtre === o.v }" @click="filtre = o.v as typeof filtre">{{ o.l }}</button>
          </div>
        </header>
        <p v-if="!historique.length" class="texte-petit texte-doux">Aucun changement enregistré.</p>
        <div v-else class="tableau-conteneur">
          <table class="historique">
            <thead><tr><th>Date</th><th>Employé</th><th>Changement</th><th>Par</th></tr></thead>
            <tbody>
              <tr v-for="(h, i) in historique" :key="i">
                <td class="nowrap">{{ date(h.date) }}</td>
                <td><span class="gras">{{ h.employe }}</span> <span class="texte-xs texte-doux">{{ h.nom_affiche }}</span></td>
                <td>
                  <template v-if="h.code_action === 'AJOUT'">Ajouté(e) : <span class="type" :style="{ color: couleur(h.nouveau_type), borderColor: couleur(h.nouveau_type) }">{{ h.nouveau_type }}</span></template>
                  <template v-else-if="h.code_action === 'RETRAIT'">Retiré(e) (était <span class="type" :style="{ color: couleur(h.ancien_type), borderColor: couleur(h.ancien_type) }">{{ h.ancien_type }}</span>)</template>
                  <template v-else>
                    <span class="type" :style="{ color: couleur(h.ancien_type), borderColor: couleur(h.ancien_type) }">{{ h.ancien_type }}</span>
                    <i class="bi bi-arrow-right" aria-hidden="true" />
                    <span class="type" :style="{ color: couleur(h.nouveau_type), borderColor: couleur(h.nouveau_type) }">{{ h.nouveau_type }}</span>
                  </template>
                </td>
                <td>{{ h.auteur || '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.choix-affaire { display: flex; align-items: center; gap: var(--e3); }
.choix-affaire > :nth-child(2) { flex: 1; max-width: 520px; }
.membres { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--e3); }
.titre-section { display: flex; align-items: center; gap: var(--e2); font-size: var(--taille-m); color: var(--marine); margin-bottom: var(--e2); }
.pastille { display: inline-block; width: 12px; height: 12px; border-radius: 50%; }
.tete { display: flex; align-items: center; justify-content: space-between; gap: var(--e3); }
.bascule { display: inline-flex; height: 32px; border: 1px solid var(--bordure-forte); border-radius: var(--rayon); overflow: hidden; }
.bascule button { padding: 0 12px; border: none; border-left: 1px solid var(--bordure); background: var(--surface); font-weight: 600; color: var(--texte-doux); cursor: pointer; }
.bascule button:first-child { border-left: none; }
.bascule button.actif { background: var(--marine); color: #fff; }
.historique { width: 100%; border-collapse: collapse; font-size: var(--taille-s); }
.historique th { padding: 8px 10px; background: var(--marine); color: #fff; text-align: left; font-weight: 600; }
.historique td { padding: 7px 10px; border-bottom: 1px solid var(--bordure); }
.type { display: inline-block; padding: 1px 8px; border: 1px solid; border-radius: 999px; font-size: var(--taille-xs); font-weight: 700; }
.nowrap { white-space: nowrap; }
@media (max-width: 900px) { .membres { grid-template-columns: 1fr; } }
</style>
