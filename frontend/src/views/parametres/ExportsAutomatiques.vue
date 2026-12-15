<!--
  Paramètres > Exports automatiques (module « Paramètres > Exports automatiques » ; backend/exports/).
  Chaque jour, à l'heure réglée : sauvegarde complète de la base et fichiers Excel (feuilles, pointages, Tableau de
  suivi), dans un dossier daté du dossier de destination (partage réseau monté sur le serveur : EXPORTS_DOSSIER).
-->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { exportsApi } from '@/api'
import type { ExecutionExport, ParametresExports } from '@/api/exports'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/store/auth'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiBouton from '@/components/ui/UiBouton.vue'
import UiChargement from '@/components/ui/UiChargement.vue'

const toast = useToast()
const auth = useAuthStore()
const peutModifier = computed(() => auth.peut('modifier', 'parametres_exports'))
const reglages = ref<ParametresExports | null>(null)
const journal = ref<ExecutionExport[]>([])
const enregistrement = ref(false)
let minuterie = 0

async function charger() {
  try {
    ;[reglages.value, journal.value] = await Promise.all([exportsApi.parametres(), exportsApi.journal()])
  } catch (e) {
    toast.erreur(e)
  }
}
async function rafraichirJournal() {
  try {
    journal.value = await exportsApi.journal()
  } catch {
    // on réessaiera
  }
}
onMounted(() => {
  charger()
  minuterie = window.setInterval(() => journal.value.some((e) => e.statut === 'EN_COURS') && rafraichirJournal(), 3000)
})
onBeforeUnmount(() => window.clearInterval(minuterie))

async function enregistrer() {
  if (!reglages.value) return
  enregistrement.value = true
  try {
    reglages.value = await exportsApi.enregistrer(reglages.value)
    toast.succes('Réglages enregistrés')
  } catch (e) {
    toast.erreur(e)
  } finally {
    enregistrement.value = false
  }
}
async function lancer() {
  try {
    await exportsApi.lancer()
    toast.succes('Export lancé : le résultat apparaîtra dans le journal')
    window.setTimeout(rafraichirJournal, 1000)
  } catch (e) {
    toast.erreur(e)
  }
}
const DESTINATIONS = [
  { cle: 'base' as const, titre: 'Sauvegardes de la base', variable: 'EXPORTS_DOSSIER_BASE',
    aide: 'Un dossier daté par jour (ikarama-base-HHMM.dump), supprimé après la durée de conservation.' },
  { cle: 'excel' as const, titre: 'Fichiers Excel', variable: 'EXPORTS_DOSSIER_EXCEL',
    aide: 'Noms fixes, remplacés chaque jour (ikarama-feuilles.xlsx, ikarama-pointages.xlsx, ikarama-tableau-suivi.xlsx) : Power BI lit toujours le même fichier.' },
]
const date = (d: string | null) => (d ? new Date(d).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' }) : '—')
const taille = (o: number) => (o < 1024 * 1024 ? `${Math.max(1, Math.round(o / 1024))} Ko` : `${(o / 1024 / 1024).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} Mo`)
</script>

<template>
  <div class="page pile">
    <EnTetePage titre="Exports automatiques"
      description="Chaque jour, à l’heure choisie : une sauvegarde complète de la base (dossier daté) et des fichiers Excel aux noms fixes, remplacés chaque jour (pour Power BI)." />
    <UiChargement v-if="!reglages" />
    <template v-else>
      <div class="destinations">
        <section v-for="d in DESTINATIONS" :key="d.cle" class="carte carte-corps destination" :class="{ ok: reglages.destinations[d.cle].ok }">
          <i :class="reglages.destinations[d.cle].ok ? 'bi bi-folder-check' : 'bi bi-folder-x'" aria-hidden="true" />
          <div>
            <p class="gras">{{ d.titre }} : <code>{{ reglages.destinations[d.cle].dossier || 'non configuré' }}</code></p>
            <p class="texte-xs texte-doux">{{ d.aide }}</p>
            <p class="texte-xs" :class="reglages.destinations[d.cle].ok ? 'texte-doux' : 'probleme'">
              {{ reglages.destinations[d.cle].ok ? `Accessible en écriture (${d.variable} dans le .env du serveur).` : reglages.destinations[d.cle].probleme }}</p>
          </div>
        </section>
      </div>

      <section class="carte carte-corps pile">
        <label class="interrupteur-ligne">
          <input v-model="reglages.actif" type="checkbox" role="switch" :disabled="!peutModifier" />
          <span class="interrupteur" aria-hidden="true" />
          <span class="gras">Exports automatiques {{ reglages.actif ? 'activés' : 'désactivés' }}</span>
        </label>
        <div class="ligne-reglages">
          <label class="champ"><span class="champ-libelle">Heure de l’export</span>
            <input v-model="reglages.heure" class="saisie" type="time" :disabled="!peutModifier" /></label>
          <label class="champ"><span class="champ-libelle">Conservation (jours)</span>
            <input v-model.number="reglages.conservation_jours" class="saisie" type="number" min="1" max="3650" :disabled="!peutModifier" /></label>
        </div>
        <p class="texte-xs texte-doux">Le serveur vérifie toutes les 15 minutes : l’export est fait une fois par jour, à partir de l’heure choisie. Les dossiers datés plus
          anciens que la conservation sont supprimés.</p>

        <fieldset class="exports">
          <legend class="champ-libelle">À exporter</legend>
          <label><input v-model="reglages.base" type="checkbox" :disabled="!peutModifier" />
            <span><span class="gras">Sauvegarde complète de la base</span><span class="texte-xs texte-doux">pour tout restaurer en cas de panne (fichier .dump, dossier daté)</span></span></label>
          <label><input v-model="reglages.feuilles" type="checkbox" :disabled="!peutModifier" />
            <span><span class="gras">Toutes les feuilles</span>
              <select v-model="reglages.feuilles_presentation" class="saisie petit" :disabled="!peutModifier || !reglages.feuilles">
                <option value="onglets">Un onglet par feuille</option><option value="tableau">Un seul tableau</option></select>
              <span class="texte-xs texte-doux">Power BI : préférez « Un seul tableau » (les onglets changent quand une feuille est ajoutée ou renommée)</span></span></label>
          <label><input v-model="reglages.pointages" type="checkbox" :disabled="!peutModifier" />
            <span><span class="gras">Pointages</span>
              <select v-model="reglages.pointages_periode" class="saisie petit" :disabled="!peutModifier || !reglages.pointages">
                <option value="tout">Tous les pointages</option><option value="veille">La veille</option><option value="semaine">Les 7 derniers jours</option><option value="mois">Les 31 derniers jours</option></select></span></label>
          <label><input v-model="reglages.tableau_suivi" type="checkbox" :disabled="!peutModifier" />
            <span><span class="gras">Tableau de suivi</span></span></label>
        </fieldset>
        <p class="texte-xs avertissement"><i class="bi bi-shield-lock" aria-hidden="true" /> Ces fichiers contiennent TOUTES les données (dont des données
          personnelles) : le dossier partagé doit être réservé aux personnes autorisées (RGPD, PSSI).</p>
        <div v-if="peutModifier" class="boutons">
          <UiBouton icone="play-fill" :desactive="!reglages.destinations.base.ok && !reglages.destinations.excel.ok" @click="lancer">Lancer maintenant</UiBouton>
          <UiBouton variante="primaire" icone="check-lg" :chargement="enregistrement" @click="enregistrer">Enregistrer</UiBouton>
        </div>
      </section>

      <section class="carte carte-corps">
        <h2 class="titre-section"><i class="bi bi-clock-history" aria-hidden="true" /> Journal des exports</h2>
        <p v-if="!journal.length" class="texte-petit texte-doux">Aucun export pour le moment.</p>
        <div v-else class="tableau-conteneur">
          <table class="journal">
            <thead><tr><th>Début</th><th>État</th><th>Fichiers</th><th>Message</th></tr></thead>
            <tbody>
              <tr v-for="e in journal" :key="e.id">
                <td class="nowrap">{{ date(e.debut) }}<span v-if="e.manuel" class="texte-xs texte-doux"> · manuel</span></td>
                <td><span class="etat" :class="e.statut.toLowerCase()">{{ e.statut_libelle }}</span></td>
                <td class="texte-xs"><div v-for="f in e.fichiers" :key="f.nom">{{ f.nom }} <span class="texte-doux">({{ taille(f.taille) }})</span></div></td>
                <td class="texte-xs">{{ e.message }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.destinations { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: var(--e3); }
.destination { display: flex; gap: var(--e3); align-items: flex-start; border-left: 4px solid var(--rouge); }
.destination.ok { border-left-color: var(--succes); }
.destination > i { font-size: 1.6rem; color: var(--rouge); }
.destination.ok > i { color: var(--succes); }
.probleme { color: var(--rouge); font-weight: 600; }
.interrupteur-ligne { display: flex; align-items: center; gap: var(--e3); cursor: pointer; }
.interrupteur-ligne input { position: absolute; opacity: 0; width: 1px; height: 1px; }
.interrupteur { position: relative; flex: none; width: 42px; height: 24px; border-radius: 999px; background: var(--bordure-forte); transition: background 0.2s; }
.interrupteur::after { content: ''; position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%; background: #fff; transition: transform 0.2s; }
.interrupteur-ligne input:checked + .interrupteur { background: var(--succes); }
.interrupteur-ligne input:checked + .interrupteur::after { transform: translateX(18px); }
.interrupteur-ligne input:focus-visible + .interrupteur { outline: 2px solid var(--marine-clair); outline-offset: 2px; }
.ligne-reglages { display: flex; flex-wrap: wrap; gap: var(--e4); }
.ligne-reglages .saisie { width: 160px; }
.exports { display: flex; flex-direction: column; gap: 10px; border: none; padding: 0; }
.exports label { display: flex; align-items: flex-start; gap: 8px; cursor: pointer; }
.exports label > span { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; }
.saisie.petit { height: 30px; width: auto; }
.avertissement { display: flex; gap: 6px; padding: 8px 10px; border-radius: var(--rayon-s); background: color-mix(in srgb, #f59e0b 12%, var(--surface)); color: #92400e; }
.boutons { display: flex; justify-content: flex-end; gap: var(--e2); }
.titre-section { display: flex; align-items: center; gap: var(--e2); font-size: var(--taille-m); color: var(--marine); margin-bottom: var(--e2); }
.journal { width: 100%; border-collapse: collapse; font-size: var(--taille-s); }
.journal th { padding: 8px 10px; background: var(--marine); color: #fff; text-align: left; font-weight: 600; }
.journal td { padding: 7px 10px; border-bottom: 1px solid var(--bordure); vertical-align: top; }
.etat { padding: 2px 10px; border-radius: 999px; font-size: var(--taille-xs); font-weight: 700; background: var(--marine-pale); color: var(--marine); }
.etat.reussi { background: color-mix(in srgb, var(--succes) 14%, var(--surface)); color: var(--succes); }
.etat.echec { background: color-mix(in srgb, var(--rouge) 12%, var(--surface)); color: var(--rouge); }
.nowrap { white-space: nowrap; }
</style>
