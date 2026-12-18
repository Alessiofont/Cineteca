<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { store, loadAll, refreshUpdate, saveSettings } from './store.js'
import AppIcon from './components/AppIcon.vue'
import PlayerBar from './components/PlayerBar.vue'
import WelcomeScreen from './components/WelcomeScreen.vue'
import GuardaDialog from './components/GuardaDialog.vue'
import { player, diskReady } from './player.js'

const tabs = [
  { to: '/film', label: 'Film' },
  { to: '/serie', label: 'Serie TV' },
  { to: '/musica', label: 'Musica' },
  { to: '/dischi', label: 'Dischi' },
  { to: '/impostazioni', label: 'Impostazioni' },
  { to: '/aiuto', label: 'Aiuto' }
]

const route = useRoute()
const router = useRouter()
const welcomeAgain = ref(false)
const showWelcome = computed(() => welcomeAgain.value || (store.settings && !store.settings.benvenuto_visto))
function welcomeClosed (toHelp) {
  welcomeAgain.value = false
  if (store.settings) store.settings.benvenuto_visto = true
  if (toHelp) router.push('/aiuto')
  saveSettings({ benvenuto_visto: true }).catch(() => { /* si riproverà alla prossima apertura */ })
}
const isOn = (to) => route.path === to || route.path.startsWith(to + '/')

const busy = computed(() => store.update && ['scaricamento', 'installazione'].includes(store.update.stato))

let timer = null
onMounted(async () => {
  await loadAll()
  timer = setInterval(refreshUpdate, 10000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <div class="shell">
    <header class="top">
      <div class="brand"><AppIcon name="film" :size="34" color="var(--accent)" />Cineteca</div>
      <nav class="tabs" aria-label="Sezioni">
        <RouterLink v-for="t in tabs" :key="t.to" :to="t.to" class="tab" :class="{ 'tab-on': isOn(t.to) }"
                    :aria-current="isOn(t.to) ? 'page' : undefined">{{ t.label }}</RouterLink>
      </nav>
    </header>

    <div v-if="busy" class="banner" role="status">
      <AppIcon name="refresh" :size="26" color="var(--accent)" />
      <span>{{ store.update.messaggio }}<template v-if="store.update.stato === 'scaricamento'"> ({{ store.update.avanzamento }}%)</template></span>
    </div>
    <div v-else-if="store.error" class="banner banner-err" role="alert">
      <span>Non riesco a parlare con Cineteca: {{ store.error }}</span>
      <button class="btn" type="button" @click="loadAll">Riprova</button>
    </div>

    <main>
      <RouterView @benvenuto="welcomeAgain = true" />
    </main>

    <PlayerBar />
    <WelcomeScreen v-if="showWelcome" @chiuso="welcomeClosed" />
    <GuardaDialog v-if="player.waitingDisk" :disco="player.waitingDisk.disco" :disco-id="player.waitingDisk.discoId"
                  @chiudi="player.waitingDisk = null" @pronto="diskReady()" />
  </div>
</template>

<style scoped>
.shell { min-height: 100vh; display: flex; flex-direction: column; }
.top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 1rem 1.6rem;
  padding: 1rem 2rem;
  border-bottom: 1px solid var(--line);
}
.brand { display: flex; align-items: center; gap: 0.6rem; font-size: 1.5rem; font-weight: 700; }
.tabs { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.tab {
  padding: 0.6rem 1.1rem;
  border-radius: var(--radius);
  background: var(--surface-2);
  color: var(--text);
  font-size: 1.1rem;
  font-weight: 700;
  text-decoration: none;
}
.tab:hover { color: var(--text); background: #2E2925; }
.tab-on, .tab-on:hover { background: var(--accent); color: var(--on-accent); }
.banner {
  display: flex;
  align-items: center;
  gap: 0.8rem;
  margin: 1rem 2rem 0;
  padding: 0.9rem 1.1rem;
  border-radius: var(--radius);
  background: #2A2418;
  border: 2px solid var(--accent);
  font-weight: 700;
}
.banner-err { border-color: var(--warn); background: #2A1C18; justify-content: space-between; }
main { flex: 1; }
</style>
