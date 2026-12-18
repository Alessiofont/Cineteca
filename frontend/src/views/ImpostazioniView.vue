<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { api } from '../api.js'
import { store, saveSettings, refreshUpdate } from '../store.js'
import AppIcon from '../components/AppIcon.vue'

const saving = ref('')
const tmdbKey = ref('')
const tmdbMsg = ref('')

async function saveTmdb (value) {
  tmdbMsg.value = ''
  saving.value = 'chiave_tmdb'
  try {
    await saveSettings({ chiave_tmdb: value })
    tmdbKey.value = ''
    tmdbMsg.value = value ? 'Chiave salvata: completo le schede con locandine e trame di TMDB.' : 'Chiave tolta.'
  } catch (e) {
    tmdbMsg.value = e.message
  } finally {
    saving.value = ''
  }
}
const errore = ref('')
const s = computed(() => store.settings)
const u = computed(() => store.update)

async function change (key, value) {
  saving.value = key
  errore.value = ''
  try {
    await saveSettings({ [key]: value })
  } catch (e) {
    errore.value = e.message
  } finally {
    saving.value = ''
  }
}

const working = computed(() => u.value && ['controllo', 'scaricamento', 'installazione'].includes(u.value.stato))

let poll = null
function startPolling () {
  clearInterval(poll)
  poll = setInterval(async () => {
    const st = await refreshUpdate()
    if (!st || !['controllo', 'scaricamento', 'installazione'].includes(st.stato)) clearInterval(poll)
  }, 1000)
}

async function checkUpdates () {
  store.update = await api.post('/aggiornamenti/controlla')
  startPolling()
}

async function installUpdate () {
  store.update = await api.post('/aggiornamenti/installa')
  startPolling()
}

watch(working, (w) => { if (w) startPolling() }, { immediate: true })
onBeforeUnmount(() => clearInterval(poll))

const sizeLabels = { 18: 'Piccolo', 20: 'Normale', 22: 'Grande', 24: 'Più grande', 28: 'Molto grande' }

function when (iso) {
  if (!iso) return 'mai'
  return new Date(iso).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Impostazioni</h1>
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <template v-if="s">
      <section class="card group">
        <h2>Avvio</h2>

        <div class="row">
          <div class="row-text">
            <div class="row-title">Avvia Cineteca con Windows</div>
            <div class="muted">Cineteca parte da sola quando accendi il computer e resta vicino all'orologio.</div>
            <div v-if="!s.avvio_disponibile" class="muted small">Si può cambiare solo nella versione installata.</div>
          </div>
          <button type="button" class="switch" role="switch" :aria-checked="s.avvio_con_windows"
                  :disabled="!s.avvio_disponibile || saving === 'avvio_con_windows'"
                  @click="change('avvio_con_windows', !s.avvio_con_windows)">
            <span class="knob" :class="{ on: s.avvio_con_windows }"></span>
            {{ s.avvio_con_windows ? 'Sì' : 'No' }}
          </button>
        </div>

        <div class="row">
          <div class="row-text">
            <div class="row-title">Apri la finestra all'accensione</div>
            <div class="muted">Se lo spegni, all'accensione Cineteca resta solo vicino all'orologio.</div>
          </div>
          <button type="button" class="switch" role="switch" :aria-checked="s.apri_finestra_all_avvio"
                  :disabled="saving === 'apri_finestra_all_avvio'"
                  @click="change('apri_finestra_all_avvio', !s.apri_finestra_all_avvio)">
            <span class="knob" :class="{ on: s.apri_finestra_all_avvio }"></span>
            {{ s.apri_finestra_all_avvio ? 'Sì' : 'No' }}
          </button>
        </div>
      </section>

      <section class="card group">
        <h2>Dimensione del testo</h2>
        <div class="sizes" role="group" aria-label="Dimensione del testo">
          <button v-for="px in s.dimensioni_testo" :key="px" type="button" class="btn"
                  :class="{ 'btn-sel': px === s.dimensione_testo }" :aria-pressed="px === s.dimensione_testo"
                  @click="change('dimensione_testo', px)">
            <span :style="{ fontSize: px + 'px' }">{{ sizeLabels[px] || px }}</span>
          </button>
        </div>
      </section>

      <section class="card group">
        <h2>Schede dei film</h2>
        <p class="muted">
          Le schede arrivano da Wikidata e Wikipedia, senza bisogno di niente. Per avere le locandine e le trame in italiano
          di quasi tutti i film si può aggiungere una chiave gratuita di TMDB (si crea con un account su themoviedb.org,
          alla voce Impostazioni › API). La chiave resta solo su questo computer, cifrata.
        </p>
        <div class="row">
          <div class="row-text">
            <div class="row-title">Chiave TMDB: {{ s.tmdb_configurata ? 'inserita' : 'non inserita' }}</div>
          </div>
          <button v-if="s.tmdb_configurata" type="button" class="btn" :disabled="saving === 'chiave_tmdb'" @click="saveTmdb('')">Togli la chiave</button>
        </div>
        <form class="tmdb" @submit.prevent="saveTmdb(tmdbKey)">
          <label for="tmdb">{{ s.tmdb_configurata ? 'Sostituisci la chiave' : 'Chiave API o token di lettura' }}</label>
          <input id="tmdb" v-model="tmdbKey" type="password" autocomplete="off" class="field" placeholder="Incolla qui la chiave">
          <button type="submit" class="btn btn-primary" :disabled="!tmdbKey.trim() || saving === 'chiave_tmdb'">Salva la chiave</button>
        </form>
        <p v-if="tmdbMsg" class="status" role="status">{{ tmdbMsg }}</p>
      </section>

      <section class="card group">
        <h2>Aggiornamenti</h2>
        <div class="row">
          <div class="row-text">
            <div class="row-title">Versione in uso: {{ store.info?.versione_completa }}</div>
            <div class="muted">Ultimo controllo: {{ when(u?.ultimo_controllo) }}</div>
          </div>
        </div>

        <div v-if="u && u.messaggio" class="status" :class="'st-' + u.stato" role="status">
          <AppIcon :name="u.stato === 'aggiornato' ? 'check' : 'refresh'" :size="24" />
          <span>{{ u.messaggio }}<template v-if="u.stato === 'scaricamento'"> ({{ u.avanzamento }}%)</template></span>
        </div>
        <div v-if="u && u.stato === 'scaricamento'" class="bar"><div :style="{ width: u.avanzamento + '%' }"></div></div>

        <div class="actions">
          <button type="button" class="btn" :disabled="working" @click="checkUpdates">Controlla aggiornamenti</button>
          <button v-if="u && u.stato === 'disponibile'" type="button" class="btn btn-primary" :disabled="working" @click="installUpdate">
            Installa ora
          </button>
        </div>

        <div class="row">
          <div class="row-text">
            <div class="row-title">Aggiornamenti automatici</div>
            <div class="muted">Cineteca controlla da sola all'avvio e ogni 6 ore, e si aggiorna senza chiedere niente.</div>
          </div>
          <button type="button" class="switch" role="switch" :aria-checked="s.aggiornamenti_automatici"
                  :disabled="saving === 'aggiornamenti_automatici'"
                  @click="change('aggiornamenti_automatici', !s.aggiornamenti_automatici)">
            <span class="knob" :class="{ on: s.aggiornamenti_automatici }"></span>
            {{ s.aggiornamenti_automatici ? 'Sì' : 'No' }}
          </button>
        </div>
      </section>

      <section class="card group">
        <h2>Informazioni</h2>
        <div class="muted">Dati di Cineteca: {{ store.info?.cartella_dati }}</div>
      </section>
    </template>
    <p v-else-if="!store.error" class="muted">Carico le impostazioni…</p>
  </div>
</template>

<style scoped>
.group { display: flex; flex-direction: column; gap: 1.1rem; }
.row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.8rem 1.6rem; }
.row-text { flex: 1 1 22rem; display: flex; flex-direction: column; gap: 0.2rem; }
.row-title { font-weight: 700; font-size: 1.1rem; }
.small { font-size: 0.85rem; }
.switch {
  display: inline-flex;
  align-items: center;
  gap: 0.7rem;
  min-height: 2.6rem;
  min-width: 6rem;
  padding: 0 1rem 0 0.4rem;
  border-radius: 2rem;
  border: 2px solid var(--line-strong);
  background: var(--bg);
  color: var(--text);
  font-weight: 700;
  cursor: pointer;
}
.switch[aria-checked='true'] { border-color: var(--accent); }
.switch:disabled { opacity: 0.5; cursor: default; }
.knob { width: 2.6rem; height: 1.6rem; border-radius: 1rem; background: var(--field); position: relative; }
.knob::after {
  content: '';
  position: absolute;
  top: 0.2rem; left: 0.2rem;
  width: 1.2rem; height: 1.2rem;
  border-radius: 50%;
  background: var(--muted);
  transition: left 0.15s;
}
.knob.on { background: var(--accent); }
.knob.on::after { left: 1.2rem; background: var(--on-accent); }
.sizes { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.status { display: flex; align-items: center; gap: 0.6rem; font-weight: 700; }
.st-aggiornato { color: var(--ok); }
.st-errore { color: var(--warn); }
.st-disponibile, .st-scaricamento, .st-installazione { color: var(--accent); }
.bar { height: 0.5rem; border-radius: 0.25rem; background: var(--field); overflow: hidden; }
.bar > div { height: 100%; background: var(--accent); }
.actions { display: flex; flex-wrap: wrap; gap: 0.6rem; }
.err { color: var(--warn); font-weight: 700; }
.tmdb { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; }
.tmdb label { font-weight: 700; }
.field { flex: 1 1 18rem; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius); border: 2px solid var(--field); background: var(--bg); color: var(--text); }
</style>
