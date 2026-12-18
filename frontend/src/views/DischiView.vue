<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../api.js'
import { bytes, diskCounts, num, when } from '../format.js'
import AppIcon from '../components/AppIcon.vue'
import EmptyState from '../components/EmptyState.vue'

const data = ref(null)
const errore = ref('')
const editing = ref(null)
const newName = ref('')
const manualPath = ref('')
const showManual = ref(false)
const folderMsg = ref('')
const busyFolder = ref(false)

const disks = computed(() => (data.value?.dischi || []).filter((d) => d.tipo !== 'cartella'))
const folders = computed(() => (data.value?.dischi || []).filter((d) => d.tipo === 'cartella'))
const reading = computed(() => data.value?.lettura?.in_corso || null)
const queue = computed(() => data.value?.lettura?.in_coda || [])
const connected = computed(() => disks.value.filter((d) => d.collegato).length)

let timer = null
async function load () {
  try {
    data.value = await api.get('/dischi')
    errore.value = ''
  } catch (e) {
    errore.value = e.message
  }
  clearTimeout(timer)
  timer = setTimeout(load, reading.value || queue.value.length ? 1500 : 4000)
}
onMounted(load)
onBeforeUnmount(() => clearTimeout(timer))

function startRename (d) {
  editing.value = d.id
  newName.value = d.nome || d.nome_visibile
}
async function saveRename (d) {
  try {
    await api.patch(`/dischi/${d.id}`, { nome: newName.value })
    editing.value = null
    await load()
  } catch (e) {
    errore.value = e.message
  }
}

async function chooseFolder () {
  folderMsg.value = ''
  busyFolder.value = true
  try {
    const r = await api.post('/cartelle/scegli')
    if (!r.annullato) await load()
  } catch (e) {
    if (e.status === 409) showManual.value = true
    else folderMsg.value = e.message
  } finally {
    busyFolder.value = false
  }
}

async function addManual () {
  folderMsg.value = ''
  try {
    await api.post('/cartelle', { percorso: manualPath.value })
    manualPath.value = ''
    showManual.value = false
    await load()
  } catch (e) {
    folderMsg.value = e.message
  }
}

async function removeFolder (f) {
  if (!window.confirm(`Togliere la cartella «${f.nome_visibile}» da Cineteca?\nI file nella cartella non vengono toccati.`)) return
  try {
    await api.del(`/cartelle/${f.id}`)
    await load()
  } catch (e) {
    folderMsg.value = e.message
  }
}

function status (d) {
  if (d.tipo === 'cartella') return d.collegato ? 'Raggiungibile' : 'Non trovata'
  if (!d.collegato) return 'Non collegato'
  const letter = (d.radice || '').replace(/[\\/]+$/, '')
  return letter && letter.length <= 3 ? `Collegato (${letter})` : 'Collegato'
}

function usedPct (d) {
  if (!d.spazio_totale) return 0
  return Math.min(100, Math.round((d.spazio_usato / d.spazio_totale) * 100))
}

function readingText (r) {
  if (r.fase === 'dettagli') {
    return `Leggo durata e qualità dei video: ${num(r.dettagli_fatti)} di ${num(r.dettagli_totali)}`
  }
  const nuovi = r.nuovi ? ` (${num(r.nuovi)} nuovi)` : ''
  return `Trovati finora ${num(r.visti)} file di film e musica${nuovi}`
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Dischi</h1>
      <p v-if="data" class="muted">
        {{ num(disks.length) }} {{ disks.length === 1 ? 'disco' : 'dischi' }} · {{ num(connected) }} {{ connected === 1 ? 'collegato' : 'collegati' }} adesso
      </p>
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <section v-if="reading" class="reading" role="status">
      <AppIcon name="refresh" :size="32" color="var(--accent)" />
      <div class="reading-text">
        <div class="reading-title">Sto leggendo «{{ reading.nome }}»</div>
        <div class="soft">{{ readingText(reading) }} · puoi usare Cineteca nel frattempo</div>
        <div v-if="reading.fase === 'dettagli' && reading.dettagli_totali" class="bar">
          <div :style="{ width: Math.round(reading.dettagli_fatti * 100 / reading.dettagli_totali) + '%' }"></div>
        </div>
        <div v-if="queue.length" class="muted small">Poi: {{ queue.map((q) => q.nome).join(', ') }}</div>
      </div>
    </section>

    <EmptyState v-if="data && !disks.length" icon="disk" title="Collega un disco">
      Appena colleghi un disco esterno o una chiavetta, Cineteca lo legge da sola e lo mostra qui.
      Legge soltanto: non cambia e non cancella niente.
    </EmptyState>

    <section v-if="disks.length" class="grid">
      <article v-for="d in disks" :key="d.id" class="card disk" :class="{ off: !d.collegato }">
        <div class="disk-head">
          <form v-if="editing === d.id" class="rename" @submit.prevent="saveRename(d)">
            <label :for="'nome-' + d.id" class="small">Nome del disco</label>
            <input :id="'nome-' + d.id" v-model="newName" maxlength="60" class="field" autofocus>
            <div class="actions">
              <button type="submit" class="btn btn-primary">Salva</button>
              <button type="button" class="btn" @click="editing = null">Annulla</button>
            </div>
          </form>
          <h2 v-else>{{ d.nome_visibile }}</h2>
          <span class="badge" :class="d.collegato ? 'on' : 'offb'"><span class="dot"></span>{{ status(d) }}</span>
        </div>
        <div class="muted">
          <template v-if="d.in_lettura">Lettura in corso…</template>
          <template v-else-if="diskCounts(d)">{{ diskCounts(d) }}</template>
          <template v-else-if="d.ultima_scansione">Niente film né musica</template>
          <template v-else>In attesa di lettura</template>
        </div>
        <div v-if="d.spazio_totale">
          <div class="bar"><div :style="{ width: usedPct(d) + '%' }" class="bar-space"></div></div>
          <div class="muted small">{{ bytes(d.spazio_usato) }} usati su {{ bytes(d.spazio_totale) }}</div>
        </div>
        <div class="muted small">
          Ultima lettura: {{ when(d.ultima_scansione) }}<template v-if="d.esito_scansione === 'interrotta'"> (interrotta: riprende al prossimo collegamento)</template>
        </div>
        <div v-if="editing !== d.id" class="actions">
          <RouterLink :to="`/dischi/${d.id}`" class="btn">Vedi i file</RouterLink>
          <button type="button" class="btn" @click="startRename(d)">Rinomina</button>
        </div>
      </article>
    </section>

    <section class="card folders">
      <div class="folders-head">
        <div>
          <h2>Cartelle del computer</h2>
          <p class="muted">Cartelle del PC con film o musica, da leggere come se fossero un disco.</p>
        </div>
        <button type="button" class="btn btn-primary" :disabled="busyFolder" @click="chooseFolder">Aggiungi una cartella</button>
      </div>

      <form v-if="showManual" class="manual" @submit.prevent="addManual">
        <label for="percorso">Percorso della cartella</label>
        <input id="percorso" v-model="manualPath" class="field" placeholder="es. C:\Users\Nonno\Video">
        <button type="submit" class="btn btn-primary">Aggiungi</button>
      </form>
      <p v-if="folderMsg" class="err" role="alert">{{ folderMsg }}</p>

      <ul v-if="folders.length" class="folder-list">
        <li v-for="f in folders" :key="f.id" class="folder">
          <div class="folder-text">
            <div class="folder-name">{{ f.nome_visibile }}<span v-if="!f.collegato" class="warn"> · non trovata</span></div>
            <div class="muted small path">{{ f.percorso }}</div>
            <div class="muted small">{{ f.in_lettura ? 'Lettura in corso…' : (diskCounts(f) || (f.ultima_scansione ? 'Niente film né musica' : 'In attesa di lettura')) }}</div>
          </div>
          <div class="actions">
            <RouterLink :to="`/dischi/${f.id}`" class="btn">Vedi i file</RouterLink>
            <button type="button" class="btn" @click="removeFolder(f)">Togli</button>
          </div>
        </li>
      </ul>
      <p v-else class="muted">Nessuna cartella aggiunta.</p>
    </section>
  </div>
</template>

<style scoped>
.reading {
  display: flex; gap: 1rem; align-items: flex-start;
  padding: 1rem 1.2rem; border-radius: var(--radius);
  background: #2A2418; border: 2px solid var(--accent);
}
.reading-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.4rem; }
.reading-title { font-weight: 700; font-size: 1.1rem; }
.soft { color: var(--soft); }
.small { font-size: 0.85rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 20rem), 1fr)); gap: 1rem; }
.disk { display: flex; flex-direction: column; gap: 0.7rem; }
.disk.off { opacity: 0.88; }
.disk-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 0.6rem; flex-wrap: wrap; }
.disk-head h2 { font-size: 1.3rem; overflow-wrap: anywhere; }
.badge { flex: none; display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.3rem 0.7rem; border-radius: 1rem; font-size: 0.85rem; font-weight: 700; }
.badge.on { background: #1E3320; color: var(--ok); }
.badge.offb { background: var(--surface-2); color: #C9BFB4; }
.dot { width: 0.5rem; height: 0.5rem; border-radius: 50%; background: currentColor; }
.bar { height: 0.5rem; border-radius: 0.25rem; background: var(--field); overflow: hidden; }
.bar > div { height: 100%; background: var(--accent); }
.bar > .bar-space { background: #8FA9C9; }
.actions { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.rename { display: flex; flex-direction: column; gap: 0.4rem; flex: 1 1 14rem; }
.field {
  min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius);
  border: 2px solid var(--field); background: var(--bg); color: var(--text);
}
.folders { display: flex; flex-direction: column; gap: 1rem; }
.folders-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 1rem; }
.folders-head h2 { margin-bottom: 0.2rem; }
.manual { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; }
.manual .field { flex: 1 1 18rem; }
.folder-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.6rem; }
.folder { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.6rem 1rem; padding: 0.8rem 1rem; border-radius: var(--radius); background: var(--bg); }
.folder-text { flex: 1 1 18rem; min-width: 0; }
.folder-name { font-weight: 700; }
.path { overflow-wrap: anywhere; }
.warn { color: var(--warn); }
.err { color: var(--warn); font-weight: 700; }
</style>
