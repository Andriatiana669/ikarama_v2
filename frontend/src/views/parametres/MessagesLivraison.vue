<!--
  Paramètres > Messages de livraison (module « Paramètres > Messages de livraison » ; backend/marches/felicitations.py).
  Quand un projet / une commune est livré, chaque personne qui a des données dessus reçoit (avec des confettis) un
  message « Pour tout le monde » tiré au hasard, puis un message personnel selon sa Note de rendement moyenne sur le
  projet : bon (≥ seuil bon), moyen (≥ seuil moyen) ou faible. Variables : {prenom} {nom} {projet} {affaire} {prestation} {note}.
-->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { felicitationsApi } from '@/api'
import type { MessageLivraison } from '@/api/marches'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/store/auth'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'

const toast = useToast()
const auth = useAuthStore()
const peutModifier = computed(() => auth.peut('modifier', 'parametres_messages'))
const messages = ref<MessageLivraison[]>([])
const parametres = ref({ actif: true, seuil_bon: 4, seuil_moyen: 2.5 })
const CATEGORIES: { cle: MessageLivraison['categorie']; titre: string; aide: string; icone: string }[] = [
  { cle: 'GENERAL', titre: 'Pour tout le monde', aide: 'Reçu par chaque personne qui a des données sur le projet.', icone: 'people-fill' },
  { cle: 'BON', titre: 'Bon rendement', aide: 'Félicitations : note de rendement moyenne ≥ seuil « bon ».', icone: 'trophy-fill' },
  { cle: 'MOYEN', titre: 'Rendement moyen', aide: 'Coup de pouce : note entre les deux seuils.', icone: 'graph-up-arrow' },
  { cle: 'FAIBLE', titre: 'Rendement faible', aide: 'Encouragement : note sous le seuil « moyen ».', icone: 'heart-fill' },
]
const VARIABLES = ['{prenom}', '{nom}', '{projet}', '{affaire}', '{prestation}', '{note}']
const nouveaux = ref<Record<string, string>>({ GENERAL: '', BON: '', MOYEN: '', FAIBLE: '' })
const enEdition = ref<{ id: number; texte: string } | null>(null)

async function charger() {
  try {
    ;[messages.value, parametres.value] = await Promise.all([felicitationsApi.messages(), felicitationsApi.parametres()])
  } catch (e) {
    toast.erreur(e)
  }
}
onMounted(charger)
const de = (categorie: string) => messages.value.filter((m) => m.categorie === categorie)
const apercu = (texte: string) => texte.replace(/\{prenom\}/g, 'Aina').replace(/\{nom\}/g, 'RAKOTO').replace(/\{projet\}/g, 'Commune 1')
  .replace(/\{affaire\}/g, 'Recensement').replace(/\{prestation\}/g, 'Saisie de fiches').replace(/\{note\}/g, '4,25')

async function ajouter(categorie: string) {
  const texte = nouveaux.value[categorie]!.trim()
  if (!texte) return
  try {
    messages.value.push(await felicitationsApi.ajouter(categorie, texte))
    nouveaux.value[categorie] = ''
  } catch (e) {
    toast.erreur(e)
  }
}
async function enregistrerEdition() {
  if (!enEdition.value) return
  try {
    const m = await felicitationsApi.modifier(enEdition.value.id, { texte: enEdition.value.texte })
    messages.value = messages.value.map((x) => (x.id === m.id ? m : x))
    enEdition.value = null
  } catch (e) {
    toast.erreur(e)
  }
}
async function basculer(m: MessageLivraison) {
  try {
    const r = await felicitationsApi.modifier(m.id, { actif: !m.actif })
    messages.value = messages.value.map((x) => (x.id === r.id ? r : x))
  } catch (e) {
    toast.erreur(e)
  }
}
async function supprimer(m: MessageLivraison) {
  if (!window.confirm('Supprimer ce message ?')) return
  try {
    await felicitationsApi.supprimer(m.id)
    messages.value = messages.value.filter((x) => x.id !== m.id)
  } catch (e) {
    toast.erreur(e)
  }
}
async function enregistrerParametres() {
  try {
    parametres.value = await felicitationsApi.enregistrerParametres(parametres.value)
    toast.succes('Réglages enregistrés')
  } catch (e) {
    toast.erreur(e)
  }
}
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Messages de livraison"
      description="Quand un projet / une commune est livré, chaque personne qui a des données dessus reçoit, avec des confettis, un message pour tout le monde puis un message personnel selon sa note de rendement moyenne. Un message est tiré au hasard dans sa catégorie." />

    <section class="carte carte-corps reglages">
      <label class="case"><input v-model="parametres.actif" type="checkbox" :disabled="!peutModifier" /> Félicitations activées</label>
      <label class="seuil">Bon à partir de <input v-model.number="parametres.seuil_bon" class="saisie" type="number" min="0" max="5" step="0.1" :disabled="!peutModifier" /></label>
      <label class="seuil">Moyen à partir de <input v-model.number="parametres.seuil_moyen" class="saisie" type="number" min="0" max="5" step="0.1" :disabled="!peutModifier" /></label>
      <span class="texte-xs texte-doux">Note de rendement moyenne de la personne sur le projet (sous « moyen » : faible ; sans note : message pour tout le monde seulement).</span>
      <UiBouton v-if="peutModifier" variante="primaire" icone="check-lg" @click="enregistrerParametres">Enregistrer</UiBouton>
    </section>

    <p class="texte-xs texte-doux">Variables possibles : <code v-for="v in VARIABLES" :key="v">{{ v }}</code></p>

    <section v-for="c in CATEGORIES" :key="c.cle" class="carte carte-corps categorie">
      <h2 class="titre-section"><i :class="`bi bi-${c.icone}`" aria-hidden="true" /> {{ c.titre }}
        <span class="texte-xs texte-doux">({{ de(c.cle).filter((m) => m.actif).length }} actif(s) · {{ c.aide }})</span></h2>
      <ul class="messages">
        <li v-for="m in de(c.cle)" :key="m.id" :class="{ inactif: !m.actif }">
          <form v-if="enEdition?.id === m.id" class="edition" @submit.prevent="enregistrerEdition">
            <textarea v-model="enEdition.texte" class="saisie" rows="2" maxlength="2000" aria-label="Texte du message" />
            <div class="boutons"><UiBouton petit @click="enEdition = null">Annuler</UiBouton><UiBouton type="submit" petit variante="primaire" icone="check-lg">Enregistrer</UiBouton></div>
          </form>
          <template v-else>
            <div class="texte">
              <p>{{ m.texte }}</p>
              <p class="texte-xs texte-doux">Aperçu : {{ apercu(m.texte) }}</p>
            </div>
            <span v-if="peutModifier" class="actions">
              <UiBouton variante="fantome" petit :icone="m.actif ? 'toggle-on' : 'toggle-off'" icone-seule @click="basculer(m)">{{ m.actif ? 'Désactiver' : 'Activer' }}</UiBouton>
              <UiBouton variante="fantome" petit icone="pencil" icone-seule @click="enEdition = { id: m.id, texte: m.texte }">Modifier</UiBouton>
              <UiBouton variante="fantome" petit icone="trash" icone-seule @click="supprimer(m)">Supprimer</UiBouton>
            </span>
          </template>
        </li>
        <li v-if="!de(c.cle).length" class="vide texte-petit texte-doux">Aucun message : {{ c.cle === 'GENERAL' ? 'pas de message général' : 'pas de message personnel pour cette catégorie' }}.</li>
      </ul>
      <form v-if="peutModifier" class="ajout" @submit.prevent="ajouter(c.cle)">
        <textarea v-model="nouveaux[c.cle]" class="saisie" rows="2" maxlength="2000" :placeholder="`Nouveau message « ${c.titre} »`" :aria-label="`Nouveau message ${c.titre}`" />
        <UiBouton type="submit" variante="primaire" icone="plus-lg" :desactive="!nouveaux[c.cle]?.trim()">Ajouter</UiBouton>
      </form>
    </section>
  </div>
</template>

<style scoped>
.reglages { display: flex; flex-wrap: wrap; align-items: center; gap: var(--e3); }
.case { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; }
.seuil { display: inline-flex; align-items: center; gap: 6px; font-size: var(--taille-s); }
.seuil .saisie { width: 80px; }
code { margin: 0 3px; padding: 1px 5px; border-radius: 4px; background: var(--surface-douce); }
.titre-section { display: flex; align-items: baseline; gap: var(--e2); font-size: var(--taille-m); color: var(--marine); margin-bottom: var(--e2); flex-wrap: wrap; }
.messages { list-style: none; display: flex; flex-direction: column; gap: 6px; }
.messages li { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--e3); padding: 8px 10px; border-radius: var(--rayon-s); background: var(--surface-douce); }
.messages li.inactif { opacity: 0.5; }
.messages li.vide { background: none; }
.texte { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.actions { display: inline-flex; flex: none; }
.edition, .ajout { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.ajout { margin-top: var(--e2); }
.boutons { display: flex; justify-content: flex-end; gap: var(--e2); }
</style>
