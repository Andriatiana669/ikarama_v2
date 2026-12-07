<!--
  Félicitations de livraison : quand un projet / une commune est livré, chaque personne qui a des données dessus voit,
  à sa visite suivante (ou en direct à la notification), une fenêtre avec confettis : le message pour tout le monde,
  puis son message personnel (selon sa Note de rendement moyenne). Une félicitation après l'autre ; « Merci ! » la
  marque comme vue. Confettis dessinés dans un canvas (aucune bibliothèque) ; rien si l'utilisateur préfère moins
  d'animations.
-->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { felicitationsApi } from '@/api'
import type { Felicitation } from '@/api/marches'
import { useTempsReel } from '@/composables/useTempsReel'

const file = ref<Felicitation[]>([])
const courante = computed(() => file.value[0] ?? null)
const canvas = ref<HTMLCanvasElement | null>(null)
const TITRES: Record<string, string> = { BON: 'Félicitations !', MOYEN: 'Bien joué !', FAIBLE: 'Merci pour ton engagement !' }
const ICONES: Record<string, string> = { BON: 'trophy-fill', MOYEN: 'graph-up-arrow', FAIBLE: 'heart-fill' }

async function charger(projet?: string) {
  try {
    const nouvelles = await felicitationsApi.miennes(projet)
    const deja = new Set(file.value.map((f) => f.id))
    const ajout = nouvelles.filter((f) => !deja.has(f.id))
    if (!ajout.length) return
    const etaitVide = !file.value.length
    file.value = [...file.value, ...ajout]
    if (etaitVide) {
      await nextTick()
      confettis()
    }
  } catch {
    // pas de félicitations à afficher
  }
}
async function merci() {
  const f = courante.value
  if (!f) return
  file.value = file.value.slice(1)
  felicitationsApi.vue(f.id).catch(() => undefined)
  if (file.value.length) {
    await nextTick()
    confettis()
  }
}

// --- Confettis ------------------------------------------------------------------------------------
let animation = 0
function confettis() {
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return
  const c = canvas.value
  const ctx = c?.getContext('2d')
  if (!c || !ctx) return
  c.width = window.innerWidth
  c.height = window.innerHeight
  const couleurs = ['#E8590C', '#1E8A5A', '#2563EB', '#F59E0B', '#DB2777', '#7C3AED', '#14B8A6']
  const pieces = Array.from({ length: 180 }, () => {
    const angle = Math.random() * Math.PI - Math.PI   // vers le haut, en éventail
    const vitesse = 6 + Math.random() * 10
    return {
      x: c.width / 2 + (Math.random() - 0.5) * 120, y: c.height * 0.55,
      vx: Math.cos(angle) * vitesse, vy: Math.sin(angle) * vitesse - 4,
      taille: 6 + Math.random() * 7, rotation: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.3,
      couleur: couleurs[Math.floor(Math.random() * couleurs.length)]!, rond: Math.random() < 0.3,
    }
  })
  const debut = performance.now()
  cancelAnimationFrame(animation)
  const image = (t: number) => {
    const ecoule = t - debut
    ctx.clearRect(0, 0, c.width, c.height)
    for (const p of pieces) {
      p.vy += 0.25          // gravité
      p.vx *= 0.99
      p.x += p.vx
      p.y += p.vy
      p.rotation += p.vr
      ctx.save()
      ctx.globalAlpha = Math.max(0, 1 - ecoule / 4000)
      ctx.translate(p.x, p.y)
      ctx.rotate(p.rotation)
      ctx.fillStyle = p.couleur
      if (p.rond) {
        ctx.beginPath()
        ctx.arc(0, 0, p.taille / 2.5, 0, Math.PI * 2)
        ctx.fill()
      } else ctx.fillRect(-p.taille / 2, -p.taille / 4, p.taille, p.taille / 2)
      ctx.restore()
    }
    if (ecoule < 4000) animation = requestAnimationFrame(image)
    else ctx.clearRect(0, 0, c.width, c.height)
  }
  animation = requestAnimationFrame(image)
}

const tempsReel = useTempsReel()
const route = useRoute()
const router = useRouter()
let desabonner: (() => void) | null = null
let minuterie = 0
// Clic sur la notification « … est livré ! » (?felicitation=<projet>) : la fenêtre s'ouvre, même déjà vue
watch(() => route.query.felicitation, async (projet) => {
  if (typeof projet !== 'string' || !projet) return
  await charger(projet)
  const { felicitation: _, ...reste } = route.query
  router.replace({ query: reste }).catch(() => undefined)
}, { immediate: true })
function auRetour() {
  if (document.visibilityState === 'visible') charger()
}
onMounted(() => {
  charger()
  desabonner = tempsReel.ecouter('notification', () => charger())   // en direct : la notification de livraison arrive
  minuterie = window.setInterval(() => charger(), 60_000)           // rattrapage si le temps réel ne passe pas
  document.addEventListener('visibilitychange', auRetour)
})
onBeforeUnmount(() => {
  desabonner?.()
  window.clearInterval(minuterie)
  document.removeEventListener('visibilitychange', auRetour)
  cancelAnimationFrame(animation)
})
</script>

<template>
  <Teleport to="body">
    <canvas ref="canvas" class="confettis" aria-hidden="true" />
    <div v-if="courante" class="voile" role="dialog" aria-modal="true" :aria-label="`« ${courante.projet} » est livré`">
      <div class="carte-felicitation">
        <div class="tete">
          <span class="emoji" aria-hidden="true">🎉</span>
          <p class="sur-titre">{{ courante.affaire }} · {{ courante.prestation }}</p>
          <h2>« {{ courante.projet }} » est livré !</h2>
        </div>
        <p class="message">{{ courante.message_general }}</p>
        <div v-if="courante.message_personnel" class="personnel" :class="courante.categorie.toLowerCase()">
          <p class="titre-perso"><i :class="`bi bi-${ICONES[courante.categorie] ?? 'star-fill'}`" aria-hidden="true" /> {{ TITRES[courante.categorie] ?? 'Pour toi' }}</p>
          <p>{{ courante.message_personnel }}</p>
          <p v-if="courante.note !== null" class="note">Ta note de rendement moyenne sur ce projet : <strong>{{ courante.note.toLocaleString('fr-FR', { maximumFractionDigits: 2 }) }}</strong></p>
        </div>
        <div class="pied">
          <span v-if="file.length > 1" class="texte-xs texte-doux">{{ file.length - 1 }} autre(s) projet(s) livré(s) à suivre</span>
          <button type="button" class="bouton-merci" @click="merci">{{ file.length > 1 ? 'Merci ! Suivant' : 'Merci !' }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.confettis { position: fixed; inset: 0; z-index: 2002; pointer-events: none; }
.voile { position: fixed; inset: 0; z-index: 2001; display: grid; place-items: center; padding: var(--e4); background: rgba(15, 23, 42, 0.45); }
.carte-felicitation { width: min(520px, 100%); padding: var(--e4) var(--e5, 28px); border-radius: 16px; background: var(--surface); box-shadow: 0 24px 60px rgba(0, 0, 0, 0.25);
  text-align: center; animation: arrivee 0.35s ease-out; }
@keyframes arrivee { from { transform: scale(0.9) translateY(10px); opacity: 0; } to { transform: none; opacity: 1; } }
.emoji { font-size: 2.6rem; }
.sur-titre { margin-top: 4px; color: var(--texte-doux); font-size: var(--taille-xs); text-transform: uppercase; letter-spacing: 0.05em; }
h2 { margin: 4px 0 var(--e3); color: var(--marine); font-size: 1.35rem; }
.message { font-size: var(--taille-m, 1rem); line-height: 1.55; }
.personnel { margin-top: var(--e3); padding: var(--e3); border-radius: 12px; background: var(--marine-pale); text-align: left; line-height: 1.5; }
.personnel.bon { background: color-mix(in srgb, var(--succes) 12%, var(--surface)); }
.personnel.moyen { background: color-mix(in srgb, #2563eb 10%, var(--surface)); }
.personnel.faible { background: color-mix(in srgb, #db2777 9%, var(--surface)); }
.titre-perso { margin-bottom: 4px; font-weight: 800; color: var(--marine); }
.note { margin-top: 6px; font-size: var(--taille-xs); color: var(--texte-doux); }
.pied { display: flex; align-items: center; justify-content: space-between; gap: var(--e3); margin-top: var(--e4); }
.bouton-merci { margin-left: auto; padding: 10px 22px; border: none; border-radius: 999px; background: var(--marine); color: #fff; font-weight: 700; cursor: pointer; }
.bouton-merci:focus-visible { outline: 3px solid var(--marine-clair); outline-offset: 2px; }
</style>
