<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { plural } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import { playTracks } from '../player.js'

const route = useRoute()
const router = useRouter()
const a = ref(null)
const errore = ref('')

async function load () {
  try {
    a.value = await api.get(`/musica/artisti/${encodeURIComponent(route.params.chiave)}`)
  } catch (e) {
    errore.value = e.message
  }
}
watch(() => route.params.chiave, load, { immediate: true })

async function playAll () {
  const data = await api.get(`/musica/artisti/${encodeURIComponent(route.params.chiave)}/brani`)
  await playTracks(data.brani, 0, true)
}
</script>

<template>
  <div class="page">
    <a href="#" class="back" @click.prevent="router.back()">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
      Indietro
    </a>
    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <template v-if="a">
      <div class="page-head">
        <h1>{{ a.nome }}</h1>
        <p class="muted">{{ plural(a.album.length, 'album', 'album') }}<template v-if="a.altri_brani.length"> · {{ plural(a.altri_brani.length, 'brano', 'brani') }} in altre raccolte</template></p>
      </div>
      <div class="actions">
        <button type="button" class="btn btn-primary big" @click="playAll">Ascolta tutto in ordine casuale</button>
      </div>

      <section v-if="a.album.length" class="grid">
        <RouterLink v-for="al in a.album" :key="al.id" :to="`/musica/album/${al.id}`" class="item">
          <CoverArt :titolo="al.titolo" :sottotitolo="al.artista" :locandina="al.copertina" quadrata :spenta="!al.collegato" />
          <div class="name">{{ al.titolo }}</div>
          <div class="muted small">{{ al.anno || '' }}</div>
        </RouterLink>
      </section>

      <section v-if="a.altri_brani.length" class="card others">
        <h2>Brani in altre raccolte</h2>
        <ul>
          <li v-for="(t, i) in a.altri_brani" :key="t.file_id" class="track">
            <span class="t-text"><strong>{{ t.titolo }}</strong> <span class="muted small">· {{ t.album }}</span></span>
            <button type="button" class="btn" @click="playTracks(a.altri_brani, i)">{{ t.riproducibile ? 'Ascolta' : 'Apri con Windows' }}</button>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.back { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.4rem; font-weight: 700; text-decoration: none; }
.actions { display: flex; flex-wrap: wrap; gap: 0.6rem; }
.big { min-height: 3rem; font-size: 1.1rem; padding: 0 1.3rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(10rem, 1fr)); gap: 1.6rem 1.2rem; }
.item { display: flex; flex-direction: column; gap: 0.5rem; color: var(--text); text-decoration: none; }
.item:hover .name { color: var(--accent); }
.name { font-weight: 700; font-size: 1.05rem; overflow-wrap: anywhere; }
.small { font-size: 0.88rem; }
.others { display: flex; flex-direction: column; gap: 0.6rem; }
.others h2 { font-size: 1.2rem; }
.others ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.4rem; }
.track { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.6rem; }
.t-text { min-width: 0; flex: 1 1 14rem; }
.err { color: var(--warn); font-weight: 700; }
</style>
