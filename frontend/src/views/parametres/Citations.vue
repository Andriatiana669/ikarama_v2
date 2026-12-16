<!--
  Paramètres > Citations (module « Paramètres > Citations » ; backend/citations/). L'Accueil affiche chaque jour une
  citation tirée au hasard parmi les citations actives (la même pour tout le monde toute la journée).
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { citationsApi } from '@/api'
import type { Citation, ParametresCitations } from '@/api/citations'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/store/auth'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'

const toast = useToast()
const auth = useAuthStore()
const peutModifier = computed(() => auth.peut('modifier', 'parametres_citations'))
const citations = ref<Citation[]>([])
const duJour = ref<Omit<Citation, 'actif'> | null>(null)
const nouvelle = ref({ texte: '', auteur: '' })
const enEdition = ref<Citation | null>(null)
const recherche = ref('')
const reglage = ref<ParametresCitations>({ duree: 1, unite: 'jours' })
async function enregistrerReglage() {
  try {
    reglage.value = await citationsApi.enregistrerParametres(reglage.value)
    toast.succes('Réglage enregistré')
  } catch (e) {
    toast.erreur(e)
  }
}

async function charger() {
  try {
    const r = await citationsApi.lister()
    citations.value = r.citations
    duJour.value = r.du_jour
    reglage.value = r.parametres
  } catch (e) {
    toast.erreur(e)
  }
}
onMounted(charger)
const visibles = computed(() => {
  const t = recherche.value.trim().toLowerCase()
  return t ? citations.value.filter((c) => `${c.texte} ${c.auteur}`.toLowerCase().includes(t)) : citations.value
})
const actives = computed(() => citations.value.filter((c) => c.actif).length)

async function ajouter() {
  if (!nouvelle.value.texte.trim()) return
  try {
    citations.value.push(await citationsApi.ajouter(nouvelle.value.texte, nouvelle.value.auteur))
    nouvelle.value = { texte: '', auteur: '' }
  } catch (e) {
    toast.erreur(e)
  }
}
async function enregistrer() {
  if (!enEdition.value) return
  try {
    const c = await citationsApi.modifier(enEdition.value.id, { texte: enEdition.value.texte, auteur: enEdition.value.auteur })
    citations.value = citations.value.map((x) => (x.id === c.id ? c : x))
    enEdition.value = null
  } catch (e) {
    toast.erreur(e)
  }
}
async function basculer(c: Citation) {
  try {
    const r = await citationsApi.modifier(c.id, { actif: !c.actif })
    citations.value = citations.value.map((x) => (x.id === r.id ? r : x))
  } catch (e) {
    toast.erreur(e)
  }
}
async function supprimer(c: Citation) {
  if (!window.confirm('Supprimer cette citation ?')) return
  try {
    await citationsApi.supprimer(c.id)
    citations.value = citations.value.filter((x) => x.id !== c.id)
  } catch (e) {
    toast.erreur(e)
  }
}
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Citations" description="L’Accueil affiche à chaque personne une citation tirée au hasard parmi les citations actives ; chacun la garde pendant la durée choisie ci-dessous." />

    <section class="carte carte-corps reglage">
      <span class="champ-libelle">Changer de citation</span>
      <select v-model="reglage.unite" class="saisie" aria-label="Fréquence de changement" :disabled="!peutModifier">
        <option value="ouverture">À chaque ouverture de l’Accueil</option>
        <option value="minutes">Toutes les … minutes</option>
        <option value="heures">Toutes les … heures</option>
        <option value="jours">Tous les … jours</option>
      </select>
      <input v-if="reglage.unite !== 'ouverture'" v-model.number="reglage.duree" class="saisie duree" type="number" min="1" max="1000"
        :aria-label="`Nombre de ${reglage.unite}`" :disabled="!peutModifier" />
      <span v-if="reglage.unite !== 'ouverture'" class="texte-petit">{{ reglage.unite }}</span>
      <UiBouton v-if="peutModifier" variante="primaire" icone="check-lg" @click="enregistrerReglage">Enregistrer</UiBouton>
      <span class="texte-xs texte-doux">Chaque personne a sa propre citation ; elle change à la fin de chaque période (les jours commencent à minuit).</span>
    </section>

    <section v-if="duJour" class="carte carte-corps du-jour">
      <span class="texte-xs gras">Exemple de citation en ce moment</span>
      <blockquote>« {{ duJour.texte }} »</blockquote>
      <span v-if="duJour.auteur" class="texte-petit texte-doux">{{ duJour.auteur }}</span>
    </section>

    <section v-if="peutModifier" class="carte carte-corps">
      <form class="ajout" @submit.prevent="ajouter">
        <label class="champ texte"><span class="champ-libelle">Nouvelle citation</span>
          <textarea v-model="nouvelle.texte" class="saisie" rows="2" maxlength="1000" placeholder="La citation" /></label>
        <label class="champ"><span class="champ-libelle">Auteur (facultatif)</span>
          <input v-model="nouvelle.auteur" class="saisie" maxlength="200" placeholder="Auteur, source" /></label>
        <UiBouton type="submit" variante="primaire" icone="plus-lg" :desactive="!nouvelle.texte.trim()">Ajouter</UiBouton>
      </form>
    </section>

    <section class="carte carte-corps">
      <header class="tete">
        <h2 class="titre-section">{{ citations.length }} citation(s), dont {{ actives }} active(s)</h2>
        <input v-model="recherche" class="saisie recherche" type="search" placeholder="Rechercher" aria-label="Rechercher une citation" />
      </header>
      <p v-if="!citations.length" class="texte-petit texte-doux">Aucune citation : l’Accueil n’en affichera pas.</p>
      <ul class="liste">
        <li v-for="c in visibles" :key="c.id" :class="{ inactive: !c.actif }">
          <form v-if="enEdition?.id === c.id" class="edition" @submit.prevent="enregistrer">
            <textarea v-model="enEdition.texte" class="saisie" rows="2" maxlength="1000" aria-label="Texte de la citation" />
            <input v-model="enEdition.auteur" class="saisie" maxlength="200" aria-label="Auteur" placeholder="Auteur (facultatif)" />
            <div class="boutons"><UiBouton petit @click="enEdition = null">Annuler</UiBouton><UiBouton type="submit" petit variante="primaire" icone="check-lg">Enregistrer</UiBouton></div>
          </form>
          <template v-else>
            <div class="texte-citation">
              <p>« {{ c.texte }} »</p>
              <p v-if="c.auteur" class="texte-xs texte-doux">{{ c.auteur }}</p>
            </div>
            <span v-if="peutModifier" class="actions">
              <UiBouton variante="fantome" petit :icone="c.actif ? 'toggle-on' : 'toggle-off'" icone-seule @click="basculer(c)">{{ c.actif ? 'Désactiver' : 'Activer' }}</UiBouton>
              <UiBouton variante="fantome" petit icone="pencil" icone-seule @click="enEdition = { ...c }">Modifier</UiBouton>
              <UiBouton variante="fantome" petit icone="trash" icone-seule @click="supprimer(c)">Supprimer</UiBouton>
            </span>
          </template>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.reglage { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e2) var(--e3); }
.reglage select { width: auto; }
.reglage .duree { width: 90px; }
.reglage .texte-xs { flex-basis: 100%; }
.du-jour { display: flex; flex-direction: column; gap: 6px; text-align: center; }
.du-jour blockquote { margin: 0; font-size: 1.15rem; font-style: italic; color: var(--marine); }
.ajout { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr) auto; gap: var(--e3); align-items: end; }
.tete { display: flex; justify-content: space-between; align-items: center; gap: var(--e3); margin-bottom: var(--e2); }
.titre-section { font-size: var(--taille-m); color: var(--marine); margin: 0; }
.recherche { max-width: 260px; }
.liste { list-style: none; display: flex; flex-direction: column; gap: 6px; }
.liste li { display: flex; justify-content: space-between; align-items: flex-start; gap: var(--e3); padding: 10px 12px; border-radius: var(--rayon-s); background: var(--surface-douce); }
.liste li.inactive { opacity: 0.55; }
.texte-citation { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.texte-citation p { margin: 0; }
.actions { display: inline-flex; flex: none; }
.edition { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.boutons { display: flex; justify-content: flex-end; gap: var(--e2); }
@media (max-width: 760px) { .ajout { grid-template-columns: 1fr; } }
</style>
