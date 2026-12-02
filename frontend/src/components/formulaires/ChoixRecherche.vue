<!--
  Liste déroulante avec barre de recherche : un bouton qui affiche le choix, et une liste qui s'ouvre par-dessus
  la page (pas coupée par un tableau qui défile), avec un champ de recherche, le clavier (↑ ↓ Entrée Échap) et
  l'option « vide ». v-model = la valeur choisie (ou null).
-->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'

type Valeur = string | number | null
const modele = defineModel<Valeur>({ default: null })
const props = withDefaults(defineProps<{
  options: { valeur: string | number; libelle: string; detail?: string }[]
  libelle: string
  placeholder?: string
  desactive?: boolean
  /** Libellé de l'option vide (null : pas d'option vide) */
  vide?: string | null
}>(), { placeholder: '—', vide: '— Vide —' })
const emit = defineEmits<{ choisi: [valeur: Valeur] }>()

const ouvert = ref(false)
const recherche = ref('')
const actif = ref(0)
const bouton = ref<HTMLElement | null>(null)
const champ = ref<HTMLInputElement | null>(null)
const position = ref({ top: 0, left: 0, largeur: 220 })
const liste = ref<HTMLElement | null>(null)
let ouvertLe = 0

const sansAccents = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const choisi = computed(() => props.options.find((o) => o.valeur === modele.value) ?? null)
const filtrees = computed(() => {
  const q = sansAccents(recherche.value.trim())
  const liste = props.options.filter((o) => !q || sansAccents(`${o.libelle} ${o.detail ?? ''}`).includes(q))
  return props.vide !== null && !q ? [{ valeur: null as Valeur, libelle: props.vide, detail: '' }, ...liste] : liste
})

function placer() {
  const r = bouton.value?.getBoundingClientRect()
  if (!r) return
  const hauteur = 320
  const enBas = window.innerHeight - r.bottom > hauteur || r.top < hauteur
  position.value = { top: enBas ? r.bottom + 4 : r.top - hauteur - 4, left: Math.min(r.left, window.innerWidth - 280), largeur: Math.max(r.width, 240) }
}
async function ouvrir() {
  if (props.desactive) return
  placer()
  recherche.value = ''
  actif.value = Math.max(0, filtrees.value.findIndex((o) => o.valeur === modele.value))
  ouvert.value = true
  ouvertLe = Date.now()
  await nextTick()
  champ.value?.focus({ preventScroll: true })
  window.addEventListener('scroll', surDefilement, true)
  window.addEventListener('resize', fermer)
}
/** La page défile : la liste (placée par-dessus) se ferme, sauf juste après l'ouverture ou dans la liste elle-même */
function surDefilement(e: Event) {
  if (Date.now() - ouvertLe < 400) return placer()
  if (liste.value && e.target instanceof Node && liste.value.contains(e.target)) return
  fermer()
}
function fermer() {
  ouvert.value = false
  window.removeEventListener('scroll', surDefilement, true)
  window.removeEventListener('resize', fermer)
}
function choisir(v: Valeur) {
  fermer()
  bouton.value?.focus()
  if (v === modele.value) return
  modele.value = v
  emit('choisi', v)
}
function clavier(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') { actif.value = Math.min(actif.value + 1, filtrees.value.length - 1); e.preventDefault() }
  else if (e.key === 'ArrowUp') { actif.value = Math.max(actif.value - 1, 0); e.preventDefault() }
  else if (e.key === 'Enter') { const o = filtrees.value[actif.value]; if (o) choisir(o.valeur); e.preventDefault() }
  else if (e.key === 'Escape') { fermer(); bouton.value?.focus() }
}
onBeforeUnmount(fermer)
</script>

<template>
  <button ref="bouton" type="button" class="choix" :class="{ vide: !choisi }" :disabled="desactive" :aria-label="libelle"
    aria-haspopup="listbox" :aria-expanded="ouvert" @click.stop="ouvert ? fermer() : ouvrir()">
    <span class="texte">{{ choisi?.libelle ?? placeholder }}</span>
    <i class="bi bi-chevron-down" aria-hidden="true" />
  </button>
  <Teleport to="body">
    <div v-if="ouvert" class="fond-choix" @mousedown="fermer" />
    <div v-if="ouvert" ref="liste" class="liste-choix" :style="{ top: `${position.top}px`, left: `${position.left}px`, width: `${position.largeur}px` }"
      role="dialog" :aria-label="libelle" @mousedown.stop>
      <div class="recherche"><i class="bi bi-search" aria-hidden="true" />
        <input ref="champ" v-model="recherche" class="saisie" placeholder="Rechercher…" :aria-label="`Rechercher : ${libelle}`" @input="actif = 0" @keydown="clavier" />
      </div>
      <ul role="listbox">
        <li v-for="(o, i) in filtrees" :key="String(o.valeur)" role="option" :aria-selected="o.valeur === modele"
          :class="{ actif: i === actif, choisi: o.valeur === modele, option_vide: o.valeur === null }" @mousedown.prevent="choisir(o.valeur)" @mouseenter="actif = i">
          <span>{{ o.libelle }}</span><span v-if="o.detail" class="detail">{{ o.detail }}</span>
        </li>
        <li v-if="!filtrees.length" class="aucun">Aucun résultat</li>
      </ul>
    </div>
  </Teleport>
</template>

<style scoped>
.choix { display: inline-flex; align-items: center; justify-content: space-between; gap: 6px; width: 100%; min-width: 120px; height: 32px; padding: 0 8px;
  border: 1px solid var(--bordure-forte); border-radius: var(--rayon); background: var(--surface); color: var(--texte); font-size: var(--taille-s); text-align: left; cursor: pointer; }
.choix.vide .texte { color: var(--texte-leger); }
.choix:disabled { cursor: default; background: var(--surface-douce); }
.choix:focus-visible { outline: 2px solid var(--marine-clair); outline-offset: 1px; }
.texte { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fond-choix { position: fixed; inset: 0; z-index: 1000; }
.liste-choix { position: fixed; z-index: 1001; display: flex; flex-direction: column; max-height: 320px; padding: 6px; border: 1px solid var(--bordure-forte);
  border-radius: var(--rayon); background: var(--surface); box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18); }
.recherche { display: flex; align-items: center; gap: 6px; padding: 0 4px 6px; color: var(--texte-doux); }
.recherche .saisie { flex: 1; height: 32px; }
ul { list-style: none; overflow-y: auto; }
li { display: flex; justify-content: space-between; gap: 8px; padding: 6px 8px; border-radius: 4px; font-size: var(--taille-s); cursor: pointer; }
li.actif { background: var(--surface-douce); }
li.choisi { font-weight: 700; color: var(--marine); }
li.option_vide { color: var(--texte-doux); font-style: italic; }
.detail { color: var(--texte-doux); font-size: var(--taille-xs); }
.aucun { color: var(--texte-doux); cursor: default; }
</style>
