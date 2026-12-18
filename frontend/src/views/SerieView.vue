<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api } from '../api.js'
import { num, plural } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import EmptyState from '../components/EmptyState.vue'
import SearchBanner from '../components/SearchBanner.vue'

const serie = ref(null)
const ricerca = ref(null)
const errore = ref('')
const q = ref('')

let timer = null
async function load () {
  try {
    const params = q.value.trim() ? `?q=${encodeURIComponent(q.value.trim())}` : ''
    const data = await api.get(`/serie${params}`)
    serie.value = data.serie
    ricerca.value = data.ricerca
    errore.value = ''
  } catch (e) {
    errore.value = e.message
  }
  clearTimeout(timer)
  timer = setTimeout(load, ricerca.value && ricerca.value.da_cercare ? 8000 : 30000)
}

let searchTimer = null
watch(q, () => { clearTimeout(searchTimer); searchTimer = setTimeout(load, 300) })
onMounted(load)
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Serie TV</h1>
      <p v-if="serie" class="muted">{{ num(serie.length) }} serie</p>
    </div>

    <SearchBanner :ricerca="ricerca" />

    <div v-if="serie && (serie.length || q)" class="search">
      <label for="cerca-serie">Cerca</label>
      <input id="cerca-serie" v-model="q" type="search" class="field" placeholder="Nome della serie">
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <EmptyState v-if="serie && !serie.length && !q" icon="tv" title="Qui compariranno le serie TV">
      Gli episodi trovati sui dischi vengono raccolti per serie e per stagione.
      <template #actions><RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink></template>
    </EmptyState>

    <section v-if="serie && serie.length" class="grid">
      <RouterLink v-for="s in serie" :key="s.id" :to="`/serie/${s.id}`" class="card-serie">
        <CoverArt :titolo="s.titolo" :anno="s.anno" :locandina="s.locandina" :spenta="!s.collegato" />
        <div class="name">{{ s.titolo }}</div>
        <div class="muted small">{{ plural(s.n_stagioni, 'stagione', 'stagioni') }} · {{ plural(s.n_episodi, 'episodio', 'episodi') }}</div>
        <div v-if="!s.collegato" class="off small">Disco non collegato</div>
      </RouterLink>
    </section>
  </div>
</template>

<style scoped>
.search { display: flex; align-items: center; gap: 0.6rem; max-width: 30rem; }
.search label { font-weight: 700; }
.field { flex: 1; min-width: 0; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius); border: 2px solid var(--field); background: var(--surface); color: var(--text); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr)); gap: 1.6rem 1.2rem; }
.card-serie { display: flex; flex-direction: column; gap: 0.5rem; color: var(--text); text-decoration: none; }
.card-serie:hover .name { color: var(--accent); }
.name { font-weight: 700; font-size: 1.05rem; line-height: 1.25; overflow-wrap: anywhere; }
.small { font-size: 0.88rem; }
.off { color: var(--warn); }
.err { color: var(--warn); font-weight: 700; }
</style>
