<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { duration, plural } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import { current, playTracks, player } from '../player.js'

const route = useRoute()
const router = useRouter()
const a = ref(null)
const errore = ref('')

async function load () {
  try {
    a.value = await api.get(`/musica/album/${route.params.id}`)
  } catch (e) {
    errore.value = e.message
  }
}
watch(() => route.params.id, load, { immediate: true })

const multiDisc = computed(() => a.value && new Set(a.value.brani.map((t) => t.disco_num)).size > 1)
const playingId = computed(() => current()?.file_id)

function clock (s) {
  if (!s) return ''
  const m = Math.floor(s / 60)
  return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`
}
</script>

<template>
  <div class="page">
    <a href="#" class="back" @click.prevent="router.back()">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
      Indietro
    </a>
    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <div v-if="a" class="layout">
      <div class="cover"><CoverArt :titolo="a.titolo" :sottotitolo="a.artista" :locandina="a.copertina" quadrata grande /></div>
      <div class="info">
        <div class="head">
          <h1>{{ a.titolo }}</h1>
          <p class="artist">
            <RouterLink v-if="!a.raccolta" :to="`/musica/artista/${encodeURIComponent(a.artista_chiave)}`">{{ a.artista }}</RouterLink>
            <span v-else>{{ a.artista }}</span>
          </p>
          <p class="muted">{{ [a.anno, a.genere, plural(a.brani.length, 'brano', 'brani'), duration(a.durata)].filter(Boolean).join(' · ') }}</p>
          <p v-if="!a.collegato" class="warn">Disco «{{ a.dischi.join('», «') }}» non collegato</p>
        </div>
        <div class="actions">
          <button type="button" class="btn btn-primary big" @click="playTracks(a.brani, 0)">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
            Ascolta l'album
          </button>
          <button type="button" class="btn big" @click="playTracks(a.brani, 0, true)">In ordine casuale</button>
        </div>
        <p v-if="player.message && !current()" class="warn" role="status">{{ player.message }}</p>

        <ol class="tracks">
          <template v-for="(t, i) in a.brani" :key="t.file_id">
            <li v-if="multiDisc && (i === 0 || a.brani[i - 1].disco_num !== t.disco_num)" class="disc">Disco {{ t.disco_num }}</li>
            <li class="track" :class="{ now: playingId === t.file_id }">
              <span class="num">{{ t.traccia || '·' }}</span>
              <span class="t-text">
                <span class="t-title">{{ t.titolo }}</span>
                <span v-if="a.raccolta || (t.artista && t.artista !== a.artista)" class="muted small"> · {{ t.artista }}</span>
                <span v-if="playingId === t.file_id" class="playing small"> · in ascolto</span>
              </span>
              <span class="muted small dur">{{ clock(t.durata) }}</span>
              <button type="button" class="btn" @click="playTracks(a.brani, i)">{{ t.riproducibile ? 'Ascolta' : 'Apri con Windows' }}</button>
            </li>
          </template>
        </ol>
      </div>
    </div>
  </div>
</template>

<style scoped>
.back { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.4rem; font-weight: 700; text-decoration: none; }
.layout { display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: flex-start; }
.cover { flex: 0 1 18rem; min-width: 12rem; }
.info { flex: 999 1 26rem; min-width: 0; display: flex; flex-direction: column; gap: 1rem; }
.head { display: flex; flex-direction: column; gap: 0.3rem; }
.head h1 { font-size: 2.3rem; overflow-wrap: anywhere; }
.artist { font-size: 1.3rem; font-weight: 700; }
.artist a { text-decoration: none; }
.actions { display: flex; flex-wrap: wrap; gap: 0.6rem; }
.big { min-height: 3rem; font-size: 1.1rem; padding: 0 1.3rem; }
.tracks { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.4rem; }
.disc { font-weight: 700; color: var(--muted); margin-top: 0.6rem; }
.track { display: flex; align-items: center; gap: 0.8rem; padding: 0.5rem 0.8rem; border-radius: 0.6rem; background: var(--surface); flex-wrap: wrap; }
.track.now { outline: 2px solid var(--accent); }
.num { width: 2rem; text-align: right; color: var(--muted); font-weight: 700; flex: none; }
.t-text { flex: 1 1 14rem; min-width: 0; }
.t-title { font-weight: 700; }
.dur { flex: none; min-width: 3rem; text-align: right; }
.small { font-size: 0.88rem; }
.playing { color: var(--accent); font-weight: 700; }
.warn { color: var(--warn); }
.err { color: var(--warn); font-weight: 700; }
</style>
