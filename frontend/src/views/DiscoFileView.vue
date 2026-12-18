<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api.js'
import { bytes, duration, num, resolution } from '../format.js'

const route = useRoute()
const id = computed(() => Number(route.params.id))
const disk = ref(null)
const tab = ref('film')
const q = ref('')
const items = ref([])
const total = ref(0)
const loading = ref(false)
const errore = ref('')
const PAGE = 100

const tabs = computed(() => {
  const d = disk.value || {}
  return [
    { key: 'film', label: 'Film', n: d.n_film },
    { key: 'episodio', label: 'Episodi', n: d.n_episodi },
    { key: 'brano', label: 'Brani', n: d.n_brani },
    { key: 'ignorato', label: 'Ignorati', n: d.n_ignorati }
  ]
})

async function loadDisk () {
  const data = await api.get('/dischi')
  disk.value = data.dischi.find((d) => d.id === id.value) || null
  if (disk.value && !disk.value.n_film) {
    const first = tabs.value.find((t) => t.n)
    if (first) tab.value = first.key
  }
}

async function loadFiles (append = false) {
  loading.value = true
  errore.value = ''
  try {
    const params = new URLSearchParams({ categoria: tab.value, offset: append ? items.value.length : 0, limit: PAGE })
    if (q.value.trim()) params.set('q', q.value.trim())
    const res = await api.get(`/dischi/${id.value}/file?${params}`)
    items.value = append ? items.value.concat(res.file) : res.file
    total.value = res.totale
  } catch (e) {
    errore.value = e.message
  } finally {
    loading.value = false
  }
}

let searchTimer = null
watch(q, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => loadFiles(), 300)
})
watch(tab, () => loadFiles())

onMounted(async () => {
  try {
    await loadDisk()
  } catch (e) {
    errore.value = e.message
  }
  await loadFiles()
})

function folderOf (p) {
  const i = p.lastIndexOf('/')
  return i > 0 ? p.slice(0, i) : ''
}

function ep (f) {
  const s = String(f.stagione ?? '?').padStart(2, '0')
  const e = String(f.episodio ?? '?').padStart(2, '0')
  return `Stagione ${f.stagione ?? '?'}, episodio ${f.episodio ?? '?'} (S${s}E${e})`
}

function info (f) {
  return [duration(f.durata), resolution(f.larghezza, f.altezza), bytes(f.dimensione)].filter(Boolean).join(' · ')
}
</script>

<template>
  <div class="page">
    <RouterLink to="/dischi" class="back">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
      Torna ai dischi
    </RouterLink>

    <div class="page-head">
      <h1>{{ disk ? disk.nome_visibile : 'File del disco' }}</h1>
      <p v-if="disk && disk.percorso" class="muted path">{{ disk.percorso }}</p>
    </div>

    <p class="muted">Questo è l'elenco grezzo dei file trovati. Le schede con titolo, trama e copertina arrivano con il prossimo aggiornamento.</p>

    <div class="tools">
      <div class="tabs" role="group" aria-label="Tipo di file">
        <button v-for="t in tabs" :key="t.key" type="button" class="btn" :class="{ 'btn-sel': tab === t.key }"
                :aria-pressed="tab === t.key" @click="tab = t.key">
          {{ t.label }} <span class="count">{{ num(t.n || 0) }}</span>
        </button>
      </div>
      <div class="search">
        <label for="cerca-file">Cerca</label>
        <input id="cerca-file" v-model="q" type="search" class="field" placeholder="Nome del file o titolo">
      </div>
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <ul class="list">
      <li v-for="f in items" :key="f.id" class="row">
        <template v-if="f.categoria === 'film'">
          <div class="main">{{ f.titolo || f.nome }}<span v-if="f.anno" class="muted"> ({{ f.anno }})</span><span v-if="f.parte" class="muted"> · parte {{ f.parte }}</span></div>
          <div class="muted small">{{ info(f) }}</div>
        </template>
        <template v-else-if="f.categoria === 'episodio'">
          <div class="main">{{ f.serie || 'Serie senza nome' }} · {{ ep(f) }}</div>
          <div v-if="f.titolo" class="soft">{{ f.titolo }}</div>
          <div class="muted small">{{ info(f) }}</div>
        </template>
        <template v-else-if="f.categoria === 'brano'">
          <div class="main">{{ f.titolo || f.nome }}</div>
          <div class="muted small">{{ bytes(f.dimensione) }}</div>
        </template>
        <template v-else>
          <div class="main">{{ f.nome }}</div>
          <div class="warn small">{{ f.motivo || 'ignorato' }}</div>
        </template>
        <div class="muted small path">{{ folderOf(f.percorso) || '(cartella principale)' }} / {{ f.nome }}</div>
      </li>
    </ul>

    <p v-if="!loading && !items.length" class="muted">Nessun file in questo elenco.</p>
    <div v-if="items.length < total" class="more">
      <button type="button" class="btn" :disabled="loading" @click="loadFiles(true)">Mostra altri ({{ num(total - items.length) }})</button>
    </div>
  </div>
</template>

<style scoped>
.back { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.4rem; font-weight: 700; text-decoration: none; }
.tools { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.8rem 1.6rem; }
.tabs { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.count { font-weight: 400; opacity: 0.85; }
.search { display: flex; align-items: center; gap: 0.6rem; flex: 1 1 18rem; max-width: 28rem; }
.search label { font-weight: 700; }
.field {
  flex: 1; min-width: 0; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius);
  border: 2px solid var(--field); background: var(--surface); color: var(--text);
}
.list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.row { padding: 0.8rem 1rem; border-radius: var(--radius); background: var(--surface); display: flex; flex-direction: column; gap: 0.2rem; }
.main { font-weight: 700; font-size: 1.05rem; overflow-wrap: anywhere; }
.soft { color: var(--soft); }
.small { font-size: 0.85rem; }
.path { overflow-wrap: anywhere; }
.warn { color: var(--warn); }
.err { color: var(--warn); font-weight: 700; }
.more { display: flex; justify-content: center; }
</style>
