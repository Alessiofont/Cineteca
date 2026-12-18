<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { num } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import EmptyState from '../components/EmptyState.vue'
import SearchBanner from '../components/SearchBanner.vue'
import ContinuaRow from '../components/ContinuaRow.vue'

const route = useRoute()
const router = useRouter()
const films = ref(null)
const ricerca = ref(null)
const errore = ref('')
const q = ref(route.query.q || '')
const ordine = ref(route.query.ordine || 'titolo')
const shown = ref(60)
const sentinel = ref(null)

const ordini = [
  { key: 'titolo', label: 'Alfabetico' },
  { key: 'recenti', label: 'Aggiunti di recente' },
  { key: 'anno', label: 'Per anno' }
]

const visible = computed(() => (films.value || []).slice(0, shown.value))

let timer = null
async function load () {
  try {
    const params = new URLSearchParams({ ordine: ordine.value })
    if (q.value.trim()) params.set('q', q.value.trim())
    const data = await api.get(`/film?${params}`)
    films.value = data.film
    ricerca.value = data.ricerca
    errore.value = ''
  } catch (e) {
    errore.value = e.message
  }
  clearTimeout(timer)
  timer = setTimeout(load, ricerca.value && ricerca.value.da_cercare ? 8000 : 30000)
}

let searchTimer = null
watch(q, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    shown.value = 60
    router.replace({ query: { ...route.query, q: q.value || undefined } })
    load()
  }, 300)
})
watch(ordine, () => {
  shown.value = 60
  router.replace({ query: { ...route.query, ordine: ordine.value === 'titolo' ? undefined : ordine.value } })
  load()
})

let observer = null
onMounted(() => {
  load()
  observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && films.value && shown.value < films.value.length) shown.value += 60
  }, { rootMargin: '800px' })
  watch(sentinel, (el) => { if (el) observer.observe(el) }, { immediate: true })
})
onBeforeUnmount(() => {
  clearTimeout(timer)
  observer?.disconnect()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Film</h1>
      <p v-if="films" class="muted">{{ num(films.length) }} film<template v-if="q"> trovati</template></p>
    </div>

    <SearchBanner :ricerca="ricerca" />

    <ContinuaRow v-if="!q" />

    <div class="tools">
      <div class="search">
        <label for="cerca-film">Cerca</label>
        <input id="cerca-film" v-model="q" type="search" class="field" placeholder="Titolo, attore o regista">
      </div>
      <div class="order" role="group" aria-label="Ordine">
        <button v-for="o in ordini" :key="o.key" type="button" class="btn" :class="{ 'btn-sel': ordine === o.key }"
                :aria-pressed="ordine === o.key" @click="ordine = o.key">{{ o.label }}</button>
      </div>
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <EmptyState v-if="films && !films.length && !q" icon="film" title="Qui compariranno i tuoi film">
      Quando colleghi un disco, Cineteca lo legge da sola e mette qui i film con titolo, anno e copertina.
      <template #actions><RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink></template>
    </EmptyState>
    <p v-else-if="films && !films.length" class="muted">Nessun film per «{{ q }}».</p>

    <section v-if="visible.length" class="grid">
      <RouterLink v-for="f in visible" :key="f.id" :to="`/film/${f.id}`" class="card-film">
        <CoverArt :titolo="f.titolo" :anno="f.anno" :locandina="f.locandina" :spenta="!f.collegato" />
        <div class="name">{{ f.titolo }}</div>
        <div v-if="f.collegato" class="muted small">{{ [f.anno, ...f.generi].filter(Boolean).join(' · ') }}</div>
        <div v-else class="off small">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2" /><path d="M7 14h.01" /></svg>
          <span>{{ f.n_dischi > 1 ? 'Dischi non collegati' : `Disco «${f.dischi[0]}» non collegato` }}</span>
        </div>
      </RouterLink>
    </section>
    <div ref="sentinel" class="sentinel" aria-hidden="true"></div>
  </div>
</template>

<style scoped>
.tools { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.8rem 1.6rem; }
.search { display: flex; align-items: center; gap: 0.6rem; flex: 1 1 20rem; max-width: 30rem; }
.search label { font-weight: 700; }
.field { flex: 1; min-width: 0; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius); border: 2px solid var(--field); background: var(--surface); color: var(--text); }
.order { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr)); gap: 1.6rem 1.2rem; }
.card-film { display: flex; flex-direction: column; gap: 0.5rem; color: var(--text); text-decoration: none; border-radius: 0.8rem; }
.card-film:hover .name { color: var(--accent); }
.name { font-weight: 700; font-size: 1.05rem; line-height: 1.25; overflow-wrap: anywhere; }
.small { font-size: 0.88rem; }
.off { display: flex; align-items: flex-start; gap: 0.4rem; color: var(--warn); }
.off svg { flex: none; margin-top: 0.1rem; }
.err { color: var(--warn); font-weight: 700; }
.sentinel { height: 1px; }
</style>
