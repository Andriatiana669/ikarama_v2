<!-- Mon profil : ma fiche, mon responsable, mes équipes, mes subordonnés directs. -->
<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { equipesApi, utilisateursApi } from '@/api'
import { useRequete } from '@/composables/useRequete'
import { useAuthStore } from '@/store/auth'
import type { EmployeResume, Equipe } from '@/types'
import { formatDateHeure, pluriel } from '@/utils/format'
import EnTetePage from '@/components/ui/EnTetePage.vue'
import UiAvatar from '@/components/ui/UiAvatar.vue'
import UiChargement from '@/components/ui/UiChargement.vue'
import UiEmploye from '@/components/ui/UiEmploye.vue'

const auth = useAuthStore()
const employe = computed(() => auth.employe)

const equipes = useRequete(() => equipesApi.mesEquipes(), [] as Equipe[])
const subordonnes = useRequete(
  async () => (employe.value ? utilisateursApi.subordonnes(employe.value.id) : []),
  [] as EmployeResume[],
)
onMounted(() => {
  equipes.executer()
  subordonnes.executer()
})

</script>

<template>
  <div class="page">
    <EnTetePage titre="Mon profil" description="Ces informations viennent de l'API RH. Pour les corriger, contactez le service RH." />

    <p class="alerte alerte-info texte-petit lien-notes">
      <i class="bi bi-award" aria-hidden="true" />
      Vos notes de rendement et de qualité moyennes sont dans <RouterLink to="/rendement/notes">Rendement > Notes</RouterLink>.
    </p>

    <div class="grille-2">
      <section class="carte">
        <div class="carte-corps pile">
          <div class="ligne identite">
            <UiAvatar :nom="auth.nomAffiche" :matricule="employe?.code_barre" grand />
            <div>
              <h2>{{ auth.nomAffiche }}</h2>
              <p class="code">{{ employe?.code_barre || auth.utilisateur?.username }}</p>
            </div>
          </div>
          <dl class="fiche">
            <dt>Nom complet</dt><dd>{{ employe ? `${employe.prenom} ${employe.nom}` : '—' }}</dd>
            <dt>E-mail</dt><dd>{{ employe?.email || auth.utilisateur?.email || '—' }}</dd>
            <template v-for="poste in employe?.postes ?? []" :key="poste.id">
              <dt>Poste</dt><dd>{{ poste.poste_nom || '—' }} <span v-if="poste.poste_statut" class="badge">{{ poste.poste_statut }}</span></dd>
              <dt>Pôle</dt><dd>{{ poste.pole || '—' }}</dd>
            </template>
            <dt>Responsable (N+1)</dt><dd><UiEmploye :employe="employe?.chef" /></dd>
            <dt>Profil</dt>
            <dd><span :class="auth.estAdministrateur ? 'badge badge-rouge' : 'badge'">{{ auth.estAdministrateur ? 'Administrateur' : 'Utilisateur' }}</span></dd>
            <dt>Dernière mise à jour RH</dt><dd>{{ formatDateHeure(employe?.derniere_synchro) }}</dd>
          </dl>
        </div>
      </section>

      <div class="pile">
        <section class="carte">
          <header class="carte-entete"><h2>Mes équipes</h2></header>
          <div class="carte-corps">
            <UiChargement v-if="equipes.chargement.value" />
            <p v-else-if="!equipes.donnees.value.length" class="texte-doux texte-petit">Vous n'êtes membre d'aucune équipe.</p>
            <ul v-else class="liste">
              <li v-for="equipe in equipes.donnees.value" :key="equipe.id" class="ligne-entre">
                <span>
                  <span class="gras">Équipe de {{ equipe.responsable.nom_affiche }}</span>
                  <span class="texte-doux texte-xs bloc">
                    {{ [equipe.pole, pluriel(equipe.nb_membres, 'collaborateur')].filter(Boolean).join(', ') }}
                  </span>
                </span>
                <span :class="['badge', equipe.mon_role === 'RESPONSABLE' ? 'badge-marine' : '']">
                  {{ equipe.mon_role === 'RESPONSABLE' ? 'Responsable' : 'Membre' }}
                </span>
              </li>
            </ul>
          </div>
        </section>

        <section class="carte">
          <header class="carte-entete">
            <h2>Mes collaborateurs directs</h2>
            <span class="badge">{{ subordonnes.donnees.value.length }}</span>
          </header>
          <div class="carte-corps">
            <p v-if="!subordonnes.donnees.value.length" class="texte-doux texte-petit">Personne ne vous est rattaché directement.</p>
            <ul v-else class="liste">
              <li v-for="s in subordonnes.donnees.value" :key="s.id"><UiEmploye :employe="s" /></li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.identite { gap: var(--e4); }
.liste { list-style: none; display: flex; flex-direction: column; gap: var(--e3); }
.bloc { display: block; }
.grille-2 { align-items: start; }
.lien-notes { display: flex; align-items: center; gap: var(--e2); margin-bottom: var(--e4); }
.indicateurs { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--e3); }
.indicateur { display: flex; flex-direction: column; gap: 2px; padding: var(--e3); border-radius: var(--rayon); background: var(--surface-douce); border-left: 4px solid var(--bordure-forte); }
.indicateur .libelle { font-size: var(--taille-s); color: var(--texte-doux); font-weight: 600; }
.indicateur strong { font-size: var(--taille-xxl); color: var(--marine); }
.indicateur.bonne { border-left-color: var(--succes); }
.indicateur.moyenne { border-left-color: var(--attention); }
.indicateur.faible { border-left-color: var(--rouge); }
.note { display: inline-block; min-width: 48px; padding: 1px 8px; border-radius: 999px; font-weight: 700; text-align: center; }
.note.bonne { background: color-mix(in srgb, var(--succes) 15%, transparent); color: var(--succes); }
.note.moyenne { background: color-mix(in srgb, var(--attention) 15%, transparent); color: var(--attention); }
.note.faible { background: color-mix(in srgb, var(--rouge) 12%, transparent); color: var(--rouge); }
.droite { text-align: right; }
.nowrap { white-space: nowrap; }
</style>
