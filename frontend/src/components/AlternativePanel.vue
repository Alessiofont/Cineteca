<script setup>
// «Non è questo film»: proposte da Wikidata, ricerca libera o titolo scritto a mano.
import { onMounted, ref } from 'vue'
import { api } from '../api.js'

const props = defineProps({
  titoloId: { type: Number, required: true },
  titolo: { type: String, required: true },
  tipo: { type: String, default: 'film' }
})
const emit = defineEmits(['scelto', 'chiudi'])

const alts = ref([])
const loading = ref(false)
const errore = ref('')
const q = ref('')
const manual = ref(false)
const manTitle = ref(props.titolo)
const manYear = ref('')

async function search (text) {
  loading.value = true
  errore.value = ''
  try {
    const params = text ? `?q=${encodeURIComponent(text)}` : ''
    alts.value = (await api.get(`/titoli/${props.titoloId}/alternative${params}`)).alternative
  } catch (e) {
    errore.value = e.message
    alts.value = []
  } finally {
    loading.value = false
  }
}

async function choose (a) {
  errore.value = ''
  try {
    const r = await api.post(`/titoli/${props.titoloId}/scegli`, { wikidata_id: a.wikidata_id })
    emit('scelto', r.id)
  } catch (e) {
    errore.value = e.message
  }
}

async function saveManual () {
  errore.value = ''
  try {
    const anno = manYear.value ? Number(manYear.value) : null
    await api.post(`/titoli/${props.titoloId}/nome`, { titolo: manTitle.value, anno })
    emit('scelto', props.titoloId)
  } catch (e) {
    errore.value = e.message
  }
}

onMounted(() => search(''))
</script>

<template>
  <section class="panel">
    <h2>{{ tipo === 'serie' ? 'Qual è la serie giusta?' : 'Qual è il film giusto?' }}</h2>
    <p v-if="loading" class="muted" role="status">Cerco…</p>
    <p v-if="errore" class="err" role="alert">{{ errore }}</p>
    <ul v-if="alts.length" class="alts">
      <li v-for="a in alts" :key="a.wikidata_id">
        <button type="button" class="alt" @click="choose(a)">
          <span class="alt-text">
            <strong>{{ a.titolo }}</strong><span v-if="a.anno"> · {{ a.anno }}</span>
            <span v-if="a.regia && a.regia.length" class="muted"> · {{ a.regia.join(', ') }}</span>
            <span v-if="a.descrizione" class="muted small block">{{ a.descrizione }}</span>
          </span>
          <span class="pick">Scegli</span>
        </button>
      </li>
    </ul>
    <p v-else-if="!loading && !errore" class="muted">Nessuna proposta: prova a cercare con un altro titolo.</p>

    <form class="row" @submit.prevent="search(q)">
      <label for="altro-titolo">Cerca un altro titolo</label>
      <input id="altro-titolo" v-model="q" class="field" placeholder="Scrivi il titolo…">
      <button type="submit" class="btn" :disabled="!q.trim() || loading">Cerca</button>
    </form>

    <div v-if="!manual" class="row">
      <button type="button" class="btn" @click="manual = true">Nessuno di questi: scrivo io il titolo</button>
      <button type="button" class="btn" @click="emit('chiudi')">Chiudi</button>
    </div>
    <form v-else class="row" @submit.prevent="saveManual">
      <label for="man-titolo">Titolo</label>
      <input id="man-titolo" v-model="manTitle" class="field" required maxlength="200">
      <label for="man-anno">Anno</label>
      <input id="man-anno" v-model="manYear" class="field year" inputmode="numeric" maxlength="4" placeholder="es. 1962">
      <button type="submit" class="btn btn-primary">Salva</button>
      <button type="button" class="btn" @click="manual = false">Annulla</button>
    </form>
  </section>
</template>

<style scoped>
.panel { padding: 1.2rem; border-radius: 0.8rem; background: var(--surface); border: 2px solid var(--accent); display: flex; flex-direction: column; gap: 0.8rem; }
.panel h2 { font-size: 1.3rem; }
.alts { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; }
.alt {
  width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 1rem;
  min-height: 2.8rem; padding: 0.6rem 0.9rem; border-radius: var(--radius);
  border: 2px solid var(--field); background: var(--bg); color: var(--text); text-align: left; cursor: pointer;
}
.alt:hover { border-color: var(--accent); }
.alt-text { min-width: 0; }
.pick { color: var(--accent); font-weight: 700; flex: none; }
.block { display: block; }
.small { font-size: 0.85rem; }
.row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.6rem; }
.row label { font-weight: 700; }
.field { flex: 1 1 14rem; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius); border: 2px solid var(--field); background: var(--bg); color: var(--text); }
.field.year { flex: 0 1 7rem; }
.err { color: var(--warn); font-weight: 700; }
</style>
