<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { bytes, clock, duration, openedMessage, resolution } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import GuardaDialog from '../components/GuardaDialog.vue'
import AlternativePanel from '../components/AlternativePanel.vue'

const route = useRoute()
const router = useRouter()
const t = ref(null)
const errore = ref('')
const avviso = ref('')
const showAlt = ref(false)
const waiting = ref(null)   // { disco, discoId, fileId }

async function load () {
  errore.value = ''
  try {
    t.value = await api.get(`/titoli/${route.params.id}`)
  } catch (e) {
    errore.value = e.message
  }
}
watch(() => route.params.id, () => { showAlt.value = false; load() }, { immediate: true })

const best = computed(() => t.value?.copie?.[0] || null)
const meta = computed(() => {
  if (!t.value) return ''
  const durata = t.value.durata_min ? duration(t.value.durata_min * 60) : duration(best.value?.durata)
  return [t.value.anno, durata, ...t.value.generi.slice(0, 3)].filter(Boolean).join(' · ')
})
const fonte = computed(() => ({ wikipedia: 'Trama da Wikipedia', tmdb: 'Trama da TMDB' })[t.value?.trama_fonte] || '')

async function guarda (copia, riprendi = true) {
  avviso.value = ''
  try {
    const res = await api.post(`/file/${copia.file_id}/apri`, { riprendi })
    avviso.value = openedMessage(res)
  } catch (e) {
    if (e.status === 409 && e.data) waiting.value = { disco: e.data.disco, discoId: e.data.disco_id, fileId: copia.file_id }
    else avviso.value = e.message
  }
}

async function cartella (copia) {
  avviso.value = ''
  try {
    await api.post(`/file/${copia.file_id}/cartella`)
  } catch (e) {
    if (e.status === 409 && e.data) avviso.value = `Per aprire la cartella collega il disco «${e.data.disco}»`
    else avviso.value = e.message
  }
}

function scelto (id) {
  showAlt.value = false
  if (String(id) !== String(route.params.id)) router.replace(`/film/${id}`)
  else load()
}

function quality (c) {
  return [resolution(c.larghezza, c.altezza), duration(c.durata), bytes(c.dimensione), c.parte ? `parte ${c.parte}` : ''].filter(Boolean).join(' · ')
}
</script>

<template>
  <div class="page">
    <a href="#" class="back" @click.prevent="router.back()">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
      Torna ai film
    </a>
    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <div v-if="t" class="layout">
      <div class="poster"><CoverArt :titolo="t.titolo" :anno="t.anno" :locandina="t.locandina" grande /></div>

      <div class="info">
        <div class="head">
          <h1>{{ t.titolo }}</h1>
          <p v-if="t.titolo_originale" class="muted">Titolo originale: {{ t.titolo_originale }}</p>
          <p class="meta">{{ meta }}<template v-if="t.regia.length"> · Regia di {{ t.regia.join(', ') }}</template></p>
        </div>

        <div class="actions">
          <template v-if="t.riprendi">
            <button type="button" class="btn btn-primary big" @click="guarda({ file_id: t.riprendi.file_id }, true)">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
              Riprendi da {{ clock(t.riprendi.posizione) }}
            </button>
            <button type="button" class="btn big" @click="guarda({ file_id: t.riprendi.file_id }, false)">Ricomincia dall'inizio</button>
          </template>
          <button v-else-if="best" type="button" class="btn btn-primary big" @click="guarda(best)">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
            Guarda
          </button>
          <button v-if="best" type="button" class="btn big" @click="cartella(best)">Apri cartella</button>
        </div>
        <div v-if="t.riprendi && t.riprendi.durata" class="progress" :aria-label="`Visto fino a ${clock(t.riprendi.posizione)}`">
          <div :style="{ width: Math.min(100, Math.round(t.riprendi.posizione * 100 / t.riprendi.durata)) + '%' }"></div>
        </div>
        <p v-if="avviso" class="note" role="status">{{ avviso }}</p>

        <div v-if="t.trama" class="plot">
          <p>{{ t.trama }}</p>
          <p class="muted small">{{ fonte }}</p>
        </div>
        <p v-else-if="t.stato === 'da_cercare' || t.stato === 'errore'" class="muted">Sto ancora cercando la scheda online di questo film.</p>
        <p v-else-if="t.stato === 'non_trovato'" class="muted">Non ho trovato questo film online. Se il titolo è sbagliato, correggilo con «Non è questo film».</p>

        <div v-if="t.attori.length" class="group">
          <span class="label">Attori</span>
          <div class="chips">
            <RouterLink v-for="a in t.attori" :key="a" :to="{ path: '/film', query: { q: a } }" class="chip">{{ a }}</RouterLink>
          </div>
        </div>

        <div class="actions">
          <button type="button" class="btn" :aria-expanded="showAlt" @click="showAlt = !showAlt">Non è questo film</button>
        </div>
        <AlternativePanel v-if="showAlt" :titolo-id="t.id" :titolo="t.titolo" tipo="film" @scelto="scelto" @chiudi="showAlt = false" />

        <section class="card copies">
          <h2>Si trova su</h2>
          <ul>
            <li v-for="c in t.copie" :key="c.file_id" class="copy">
              <div class="copy-text">
                <div class="copy-disk">
                  <span class="dot" :class="{ on: c.collegato }"></span>
                  {{ c.disco }}<span class="muted"> · {{ c.collegato ? (c.lettera ? `collegato (${c.lettera})` : 'collegato') : 'non collegato' }}</span>
                </div>
                <div class="muted small">{{ quality(c) }}</div>
                <div class="muted small path">{{ c.percorso }}</div>
              </div>
              <button v-if="t.copie.length > 1" type="button" class="btn" @click="guarda(c)">Guarda questa copia</button>
            </li>
          </ul>
        </section>
      </div>
    </div>

    <GuardaDialog v-if="waiting" :disco="waiting.disco" :disco-id="waiting.discoId" :file-id="waiting.fileId" :titolo="t?.titolo"
                  @chiudi="waiting = null" @aperto="waiting = null; avviso = 'Il film si apre nel lettore di Cineteca…'" />
  </div>
</template>

<style scoped>
.back { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.4rem; font-weight: 700; text-decoration: none; }
.layout { display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: flex-start; }
.poster { flex: 0 1 17rem; min-width: 12rem; }
.info { flex: 999 1 28rem; min-width: 0; display: flex; flex-direction: column; gap: 1.1rem; }
.head { display: flex; flex-direction: column; gap: 0.4rem; }
.head h1 { font-size: 2.5rem; overflow-wrap: anywhere; }
.meta { color: var(--muted); font-size: 1.1rem; }
.actions { display: flex; flex-wrap: wrap; gap: 0.6rem; }
.big { min-height: 3rem; font-size: 1.15rem; padding: 0 1.4rem; }
.note { color: var(--ok); font-weight: 700; }
.progress { height: 0.5rem; max-width: 30rem; border-radius: 0.25rem; background: var(--field); overflow: hidden; }
.progress > div { height: 100%; background: var(--accent); }
.plot { display: flex; flex-direction: column; gap: 0.4rem; max-width: 40rem; }
.plot p:first-child { font-size: 1.1rem; }
.small { font-size: 0.85rem; }
.group { display: flex; flex-direction: column; gap: 0.5rem; }
.label { font-weight: 700; }
.chips { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.chip { padding: 0.5rem 0.9rem; border-radius: 1.2rem; background: var(--surface-2); color: var(--text); text-decoration: none; }
.chip:hover { color: var(--accent); }
.copies { display: flex; flex-direction: column; gap: 0.7rem; }
.copies h2 { font-size: 1.2rem; }
.copies ul { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.6rem; }
.copy { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 0.6rem 1rem; }
.copy-text { flex: 1 1 18rem; min-width: 0; }
.copy-disk { font-weight: 700; display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
.dot { width: 0.6rem; height: 0.6rem; border-radius: 50%; background: #8A8077; flex: none; }
.dot.on { background: #7BC67F; }
.path { overflow-wrap: anywhere; }
.err { color: var(--warn); font-weight: 700; }
</style>
