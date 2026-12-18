<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { num, plural } from '../format.js'
import AppIcon from '../components/AppIcon.vue'
import CoverArt from '../components/CoverArt.vue'
import EmptyState from '../components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const vista = computed(() => route.query.vista || 'album')
const genere = computed(() => route.query.genere || '')
const q = ref(route.query.q || '')
const albums = ref(null)
const artisti = ref(null)
const generi = ref(null)
const copertine = ref(null)
const errore = ref('')
const shown = ref(60)
const sentinel = ref(null)

const viste = [
  { key: 'album', label: 'Album' },
  { key: 'artisti', label: 'Artisti' },
  { key: 'generi', label: 'Generi' }
]

let timer = null
async function load () {
  errore.value = ''
  try {
    const query = q.value.trim()
    if (vista.value === 'artisti') {
      artisti.value = (await api.get(`/musica/artisti${query ? `?q=${encodeURIComponent(query)}` : ''}`)).artisti
    } else if (vista.value === 'generi' && !genere.value) {
      generi.value = (await api.get('/musica/generi')).generi
    } else {
      const params = new URLSearchParams()
      if (query) params.set('q', query)
      if (genere.value) params.set('genere', genere.value)
      const data = await api.get(`/musica/album?${params}`)
      albums.value = data.album
      copertine.value = data.copertine
    }
  } catch (e) {
    errore.value = e.message
  }
  clearTimeout(timer)
  timer = setTimeout(load, copertine.value && copertine.value.da_cercare ? 10000 : 30000)
}

function setVista (v) {
  shown.value = 60
  router.replace({ query: { vista: v === 'album' ? undefined : v, q: q.value || undefined } })
}
function setGenere (g) {
  router.push({ query: { vista: 'generi', genere: g } })
}

watch(() => [route.query.vista, route.query.genere], () => { shown.value = 60; load() })
let searchTimer = null
watch(q, () => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    router.replace({ query: { ...route.query, q: q.value || undefined } })
    load()
  }, 300)
})

const visibleAlbums = computed(() => (albums.value || []).slice(0, shown.value))
const visibleArtisti = computed(() => (artisti.value || []).slice(0, shown.value))
const total = computed(() => (showAlbums.value ? albums.value : vista.value === 'artisti' ? artisti.value : null)?.length || 0)
const showAlbums = computed(() => vista.value === 'album' || (vista.value === 'generi' && genere.value))

let observer = null
onMounted(() => {
  load()
  observer = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && shown.value < total.value) shown.value += 60
  }, { rootMargin: '800px' })
  watch(sentinel, (el) => { if (el) observer.observe(el) }, { immediate: true })
})
onBeforeUnmount(() => { clearTimeout(timer); observer?.disconnect() })
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Musica</h1>
      <p v-if="showAlbums && albums" class="muted">{{ plural(albums.length, 'album', 'album') }}<template v-if="genere"> · {{ genere }}</template></p>
      <p v-else-if="vista === 'artisti' && artisti" class="muted">{{ plural(artisti.length, 'artista', 'artisti') }}</p>
    </div>

    <div v-if="copertine && copertine.da_cercare && showAlbums" class="banner" role="status">
      <AppIcon name="refresh" :size="22" color="var(--accent)" />
      <span v-if="copertine.senza_rete">Senza internet: {{ num(copertine.da_cercare) }} copertine arriveranno quando torna la connessione.</span>
      <span v-else>Cerco le copertine: ne mancano {{ num(copertine.da_cercare) }}. Puoi ascoltare nel frattempo.</span>
    </div>

    <div class="tools">
      <div class="tabs" role="group" aria-label="Vista">
        <button v-for="v in viste" :key="v.key" type="button" class="btn" :class="{ 'btn-sel': vista === v.key }"
                :aria-pressed="vista === v.key" @click="setVista(v.key)">{{ v.label }}</button>
      </div>
      <div v-if="vista !== 'generi'" class="search">
        <label for="cerca-musica">Cerca</label>
        <input id="cerca-musica" v-model="q" type="search" class="field" placeholder="Album, artista o brano">
      </div>
      <button v-if="genere" type="button" class="btn" @click="router.push({ query: { vista: 'generi' } })">Tutti i generi</button>
    </div>

    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <!-- Album -->
    <template v-if="showAlbums">
      <EmptyState v-if="albums && !albums.length && !q && !genere" icon="music" title="Qui comparirà la musica">
        Brani e album trovati sui dischi, divisi per artista, album e genere, con le copertine.
        <template #actions><RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink></template>
      </EmptyState>
      <p v-else-if="albums && !albums.length" class="muted">Nessun album trovato.</p>
      <section v-if="visibleAlbums.length" class="grid">
        <RouterLink v-for="a in visibleAlbums" :key="a.id" :to="`/musica/album/${a.id}`" class="item">
          <CoverArt :titolo="a.titolo" :sottotitolo="a.artista" :locandina="a.copertina" quadrata :spenta="!a.collegato" />
          <div class="name">{{ a.titolo }}</div>
          <div class="muted small">{{ [a.artista, a.anno].filter(Boolean).join(' · ') }}</div>
        </RouterLink>
      </section>
    </template>

    <!-- Artisti -->
    <section v-else-if="vista === 'artisti' && artisti" class="grid">
      <RouterLink v-for="a in visibleArtisti" :key="a.chiave" :to="`/musica/artista/${encodeURIComponent(a.chiave)}`" class="item">
        <CoverArt :titolo="a.nome" :locandina="a.copertina" quadrata />
        <div class="name">{{ a.nome }}</div>
        <div class="muted small">{{ plural(a.n_album, 'album', 'album') }} · {{ plural(a.n_brani, 'brano', 'brani') }}</div>
      </RouterLink>
    </section>

    <!-- Generi -->
    <section v-else-if="vista === 'generi' && generi" class="genres">
      <p v-if="!generi.length" class="muted">Nessun genere nei tag dei brani.</p>
      <button v-for="g in generi" :key="g.genere" type="button" class="genre" @click="setGenere(g.genere)">
        <span class="genre-name">{{ g.genere }}</span>
        <span class="muted small">{{ plural(g.n_album, 'album', 'album') }} · {{ plural(g.n_brani, 'brano', 'brani') }}</span>
      </button>
    </section>
    <div ref="sentinel" class="sentinel" aria-hidden="true"></div>
  </div>
</template>

<style scoped>
.banner { display: flex; align-items: center; gap: 0.7rem; padding: 0.8rem 1rem; border-radius: var(--radius); background: #2A2418; border: 2px solid var(--accent); font-weight: 700; }
.tools { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.8rem 1.6rem; }
.tabs { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.search { display: flex; align-items: center; gap: 0.6rem; flex: 1 1 18rem; max-width: 28rem; }
.search label { font-weight: 700; }
.field { flex: 1; min-width: 0; min-height: 2.6rem; padding: 0 0.8rem; border-radius: var(--radius); border: 2px solid var(--field); background: var(--surface); color: var(--text); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr)); gap: 1.6rem 1.2rem; }
.item { display: flex; flex-direction: column; gap: 0.5rem; color: var(--text); text-decoration: none; }
.item:hover .name { color: var(--accent); }
.name { font-weight: 700; font-size: 1.05rem; line-height: 1.25; overflow-wrap: anywhere; }
.small { font-size: 0.88rem; }
.genres { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 16rem), 1fr)); gap: 0.8rem; }
.genre { display: flex; flex-direction: column; align-items: flex-start; gap: 0.3rem; min-height: 4rem; padding: 0.9rem 1.1rem; border-radius: 0.8rem; border: 2px solid var(--field); background: var(--surface); color: var(--text); cursor: pointer; text-align: left; }
.genre:hover { border-color: var(--accent); }
.genre-name { font-weight: 700; font-size: 1.15rem; }
.err { color: var(--warn); font-weight: 700; }
.sentinel { height: 1px; }
</style>
