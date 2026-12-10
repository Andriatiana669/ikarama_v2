<!--
  Historique du Marché (backend/marches/historique.py) : qui a créé, modifié ou supprimé l'élément, quand, et quels
  champs ont changé (ancienne -> nouvelle valeur). Pour une affaire : aussi ses projets / communes et descriptions.
-->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { historiqueMarcheApi } from '@/api'
import type { EntreeHistoriqueMarche } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import UiModale from '@/components/ui/UiModale.vue'

const props = defineProps<{ type: 'affaire' | 'prestation' | 'projet' | 'description'; id: number | null; nom: string }>()
const ouvert = defineModel<boolean>({ default: false })
const toast = useToast()
const entrees = ref<EntreeHistoriqueMarche[] | null>(null)
const contenu = ref(false)
const TITRES = { affaire: 'l’affaire', prestation: 'la prestation', projet: 'du projet / de la commune', description: 'la description' }
const titre = computed(() => `Historique de ${props.type === 'projet' ? '' : ''}${TITRES[props.type]} « ${props.nom} »`.replace('de du', 'du'))

async function charger() {
  if (!props.id) return
  entrees.value = null
  try {
    entrees.value = await historiqueMarcheApi(props.type, props.id, contenu.value)
  } catch (e) {
    toast.erreur(e)
    entrees.value = []
  }
}
watch(ouvert, (v) => v && charger())
watch(contenu, charger)
const date = (d: string) => new Date(d).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
const ICONES: Record<string, string> = { CREATION: 'plus-circle-fill', MODIFICATION: 'pencil-fill', SUPPRESSION: 'trash-fill' }
</script>

<template>
  <UiModale v-model="ouvert" :titre="titre" taille="grande">
    <label v-if="type === 'affaire'" class="case-contenu"><input v-model="contenu" type="checkbox" /> Inclure ses projets / communes et leurs descriptions</label>
    <p v-if="!entrees" class="texte-doux">Chargement…</p>
    <p v-else-if="!entrees.length" class="texte-doux">Aucun changement enregistré (l’historique commence à la mise en place de cette fonction).</p>
    <ul v-else class="historique">
      <li v-for="(h, i) in entrees" :key="i" :class="h.code_action.toLowerCase()">
        <div class="tete">
          <i :class="`bi bi-${ICONES[h.code_action] ?? 'dot'}`" aria-hidden="true" />
          <span class="gras">{{ h.action }}</span>
          <span v-if="contenu" class="texte-xs objet">{{ h.type }} « {{ h.objet }} »</span>
          <span class="texte-xs texte-doux">{{ date(h.date) }} · par {{ h.auteur || '—' }}</span>
        </div>
        <table v-if="h.changements.length" class="changements">
          <tbody>
            <tr v-for="(c, j) in h.changements" :key="j">
              <td class="champ">{{ c.libelle }}</td>
              <td>
                <template v-if="h.code_action === 'CREATION' || c.champ.startsWith('+')">{{ c.nouveau || '—' }}</template>
                <template v-else><span class="ancien">{{ c.ancien || 'vide' }}</span> <i class="bi bi-arrow-right" aria-hidden="true" />
                  <span class="nouveau">{{ c.nouveau || 'vide' }}</span></template>
              </td>
            </tr>
          </tbody>
        </table>
      </li>
    </ul>
  </UiModale>
</template>

<style scoped>
.case-contenu { display: inline-flex; align-items: center; gap: 6px; margin-bottom: var(--e3); font-size: var(--taille-s); cursor: pointer; }
.historique { list-style: none; display: flex; flex-direction: column; gap: 8px; max-height: 62vh; overflow-y: auto; }
.historique li { padding: 8px 12px; border-left: 3px solid var(--marine-clair); border-radius: var(--rayon-s); background: var(--surface-douce); }
.historique li.creation { border-left-color: var(--succes); }
.historique li.suppression { border-left-color: var(--rouge); }
.tete { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px; font-size: var(--taille-s); }
.tete i { color: var(--marine-clair); }
li.creation .tete i { color: var(--succes); } li.suppression .tete i { color: var(--rouge); }
.objet { color: var(--marine); font-weight: 600; }
.changements { width: 100%; margin-top: 4px; border-collapse: collapse; table-layout: fixed; font-size: var(--taille-xs); }
.changements td { padding: 2px 6px; vertical-align: top; }
.changements .champ { width: 210px; color: var(--texte-doux); }
.ancien { text-decoration: line-through; color: var(--texte-doux); }
.nouveau { font-weight: 700; color: var(--marine); }
</style>
