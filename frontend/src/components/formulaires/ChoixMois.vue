<!--
  Calendrier « Mois Année » : un bouton qui affiche le mois choisi (« Décembre 2026 »), et un calendrier qui s'ouvre
  par-dessus la page (pas coupé par un tableau qui défile) : l'année (‹ ›) et les 12 mois, plus « Effacer ».
  v-model = « AAAA-MM » ou '' (vide).
-->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

const modele = defineModel<string>({ default: '' })
const props = withDefaults(defineProps<{ libelle: string; placeholder?: string; desactive?: boolean }>(), { placeholder: '—' })
const emit = defineEmits<{ choisi: [valeur: string] }>()

const NOMS = ['Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin', 'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre']
const COURTS = ['Janv.', 'Févr.', 'Mars', 'Avr.', 'Mai', 'Juin', 'Juil.', 'Août', 'Sept.', 'Oct.', 'Nov.', 'Déc.']
const ouvert = ref(false)
const annee = ref(new Date().getFullYear())
const bouton = ref<HTMLElement | null>(null)
const panneau = ref<HTMLElement | null>(null)
const position = ref({ top: 0, left: 0 })
let ouvertLe = 0

const libelleChoisi = computed(() => (modele.value ? `${NOMS[Number(modele.value.slice(5, 7)) - 1]} ${modele.value.slice(0, 4)}` : ''))
const aujourdhui = `${new Date().getFullYear()}-${String(new Date().getMonth() + 1).padStart(2, '0')}`
const cle = (m: number) => `${annee.value}-${String(m).padStart(2, '0')}`

function placer() {
  const r = bouton.value?.getBoundingClientRect()
  if (!r) return
  const hauteur = 230
  const enBas = window.innerHeight - r.bottom > hauteur || r.top < hauteur
  position.value = { top: enBas ? r.bottom + 4 : r.top - hauteur - 4, left: Math.min(r.left, window.innerWidth - 270) }
}
async function ouvrir() {
  if (props.desactive) return
  annee.value = modele.value ? Number(modele.value.slice(0, 4)) : new Date().getFullYear()
  placer()
  ouvert.value = true
  ouvertLe = Date.now()
  await nextTick()
  panneau.value?.querySelector<HTMLElement>('.mois.choisi, .mois.courant, .mois')?.focus({ preventScroll: true })
  window.addEventListener('scroll', surDefilement, true)
  window.addEventListener('resize', fermer)
}
function surDefilement(e: Event) {
  if (Date.now() - ouvertLe < 400) return placer()
  if (panneau.value && e.target instanceof Node && panneau.value.contains(e.target)) return
  fermer()
}
function fermer() {
  ouvert.value = false
  window.removeEventListener('scroll', surDefilement, true)
  window.removeEventListener('resize', fermer)
}
function choisir(valeur: string) {
  fermer()
  bouton.value?.focus()
  if (valeur === modele.value) return
  modele.value = valeur
  emit('choisi', valeur)
}
onBeforeUnmount(fermer)
</script>

<template>
  <button ref="bouton" type="button" class="choix" :class="{ vide: !modele }" :disabled="desactive" :aria-label="libelle" aria-haspopup="dialog"
    :aria-expanded="ouvert" @click.stop="ouvert ? fermer() : ouvrir()">
    <i class="bi bi-calendar3" aria-hidden="true" />
    <span class="texte">{{ libelleChoisi || placeholder }}</span>
  </button>
  <Teleport to="body">
    <div v-if="ouvert" class="fond-mois" @mousedown="fermer" />
    <div v-if="ouvert" ref="panneau" class="calendrier" :style="{ top: `${position.top}px`, left: `${position.left}px` }" role="dialog" :aria-label="libelle"
      @mousedown.stop @keydown.escape="fermer(); bouton?.focus()">
      <div class="tete">
        <button type="button" class="nav" aria-label="Année précédente" @click="annee--"><i class="bi bi-chevron-left" aria-hidden="true" /></button>
        <strong>{{ annee }}</strong>
        <button type="button" class="nav" aria-label="Année suivante" @click="annee++"><i class="bi bi-chevron-right" aria-hidden="true" /></button>
      </div>
      <div class="grille-mois">
        <button v-for="m in 12" :key="m" type="button" class="mois" :class="{ choisi: cle(m) === modele, courant: cle(m) === aujourdhui }"
          :aria-pressed="cle(m) === modele" :aria-label="`${NOMS[m - 1]} ${annee}`" @click="choisir(cle(m))">{{ COURTS[m - 1] }}</button>
      </div>
      <div class="pied">
        <button type="button" class="lien" @click="choisir(aujourdhui)">Ce mois-ci</button>
        <button v-if="modele" type="button" class="lien rouge" @click="choisir('')">Effacer</button>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.choix { display: inline-flex; align-items: center; gap: 6px; width: 100%; min-width: 150px; height: 32px; padding: 0 8px; border: 1px solid var(--bordure-forte);
  border-radius: var(--rayon); background: var(--surface); color: var(--texte); font-size: var(--taille-s); text-align: left; cursor: pointer; }
.choix.vide .texte { color: var(--texte-leger); }
.choix i { color: var(--texte-doux); }
.choix:disabled { cursor: default; background: var(--surface-douce); }
.texte { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fond-mois { position: fixed; inset: 0; z-index: 1000; }
.calendrier { position: fixed; z-index: 1001; width: 260px; padding: 8px; border: 1px solid var(--bordure-forte); border-radius: var(--rayon);
  background: var(--surface); box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18); }
.tete { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; color: var(--marine); }
.nav { width: 30px; height: 30px; border: none; border-radius: 6px; background: none; color: var(--marine); cursor: pointer; }
.nav:hover { background: var(--surface-douce); }
.grille-mois { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; }
.mois { height: 34px; border: 1px solid var(--bordure); border-radius: 6px; background: var(--surface); font-size: var(--taille-s); cursor: pointer; }
.mois:hover, .mois:focus-visible { background: var(--marine-pale); outline: none; }
.mois.courant { border-color: var(--marine-clair); font-weight: 700; }
.mois.choisi { background: var(--marine); border-color: var(--marine); color: #fff; font-weight: 700; }
.pied { display: flex; justify-content: space-between; margin-top: 6px; }
.lien { border: none; background: none; color: var(--marine-clair); font-size: var(--taille-xs); font-weight: 700; cursor: pointer; }
.lien.rouge { color: var(--rouge); }
</style>
