<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'
import { clock, duration, openedMessage, plural } from '../format.js'
import CoverArt from '../components/CoverArt.vue'
import GuardaDialog from '../components/GuardaDialog.vue'
import AlternativePanel from '../components/AlternativePanel.vue'

const route = useRoute()
const router = useRouter()
const t = ref(null)
const errore = ref('')
const avviso = ref('')
const stagione = ref(null)
const showAlt = ref(false)
const waiting = ref(null)

async function load () {
  errore.value = ''
  try {
    t.value = await api.get(`/titoli/${route.params.id}`)
    if (!t.value.stagioni.some((s) => s.stagione === stagione.value)) stagione.value = t.value.stagioni[0]?.stagione ?? null
  } catch (e) {
    errore.value = e.message
  }
}
watch(() => route.params.id, () => { showAlt.value = false; load() }, { immediate: true })

const current = computed(() => t.value?.stagioni.find((s) => s.stagione === stagione.value) || null)
const nEpisodi = computed(() => (t.value?.stagioni || []).reduce((n, s) => n + s.episodi.length, 0))

async function guarda (ep) {
  avviso.value = ''
  try {
    const res = await api.post(`/file/${ep.file_id}/apri`, { riprendi: true })
    avviso.value = openedMessage(res, `Stagione ${stagione.value}, episodio ${ep.episodio}:`).replace(': si', ' si')
  } catch (e) {
    if (e.status === 409 && e.data) waiting.value = { disco: e.data.disco, discoId: e.data.disco_id, fileId: ep.file_id }
    else avviso.value = e.message
  }
}

function scelto (id) {
  showAlt.value = false
  if (String(id) !== String(route.params.id)) router.replace(`/serie/${id}`)
  else load()
}
</script>

<template>
  <div class="page">
    <RouterLink to="/serie" class="back">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><path d="M15 5l-7 7 7 7" /></svg>
      Torna alle serie
    </RouterLink>
    <p v-if="errore" class="err" role="alert">{{ errore }}</p>

    <div v-if="t" class="layout">
      <div class="poster"><CoverArt :titolo="t.titolo" :anno="t.anno" :locandina="t.locandina" grande /></div>
      <div class="info">
        <div class="head">
          <h1>{{ t.titolo }}</h1>
          <p class="meta">{{ [t.anno ? `dal ${t.anno}` : '', ...t.generi.slice(0, 2)].filter(Boolean).join(' · ') }}<template v-if="t.anno || t.generi.length"> · </template>{{ plural(t.stagioni.length, 'stagione', 'stagioni') }}, {{ plural(nEpisodi, 'episodio', 'episodi') }} sui tuoi dischi</p>
        </div>
        <p v-if="t.trama" class="plot">{{ t.trama }}</p>
        <div class="actions">
          <button type="button" class="btn" :aria-expanded="showAlt" @click="showAlt = !showAlt">Non è questa serie</button>
        </div>
        <AlternativePanel v-if="showAlt" :titolo-id="t.id" :titolo="t.titolo" tipo="serie" @scelto="scelto" @chiudi="showAlt = false" />
        <p v-if="avviso" class="note" role="status">{{ avviso }}</p>

        <div class="seasons" role="group" aria-label="Stagione">
          <button v-for="s in t.stagioni" :key="s.stagione" type="button" class="btn" :class="{ 'btn-sel': s.stagione === stagione }"
                  :aria-pressed="s.stagione === stagione" @click="stagione = s.stagione">
            {{ s.stagione ? `Stagione ${s.stagione}` : 'Senza stagione' }}
          </button>
        </div>

        <ul v-if="current" class="episodes">
          <li v-for="ep in current.episodi" :key="ep.episodio" class="episode">
            <div class="num">{{ ep.episodio }}</div>
            <div class="ep-text">
              <div class="ep-title">{{ ep.titolo || `Episodio ${ep.episodio}` }}</div>
              <div class="muted small">{{ [duration(ep.durata), ep.disco + (ep.collegato ? '' : ' (non collegato)'), ep.copie > 1 ? `${ep.copie} copie` : ''].filter(Boolean).join(' · ') }}</div>
            </div>
            <span v-if="ep.visto && !ep.posizione" class="seen small">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>
              Visto
            </span>
            <button type="button" class="btn" :class="{ 'btn-primary': ep.posizione > 0 }" @click="guarda(ep)">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
              {{ ep.posizione > 0 ? `Riprendi da ${clock(ep.posizione)}` : 'Guarda' }}
            </button>
          </li>
        </ul>
      </div>
    </div>

    <GuardaDialog v-if="waiting" :disco="waiting.disco" :disco-id="waiting.discoId" :file-id="waiting.fileId" :titolo="t?.titolo"
                  @chiudi="waiting = null" @aperto="waiting = null; avviso = 'L\'episodio si apre nel lettore di Cineteca…'" />
  </div>
</template>

<style scoped>
.back { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.5rem; min-height: 2.4rem; font-weight: 700; text-decoration: none; }
.layout { display: flex; flex-wrap: wrap; gap: 2.4rem; align-items: flex-start; }
.poster { flex: 0 1 15rem; min-width: 11rem; }
.info { flex: 999 1 28rem; min-width: 0; display: flex; flex-direction: column; gap: 1rem; }
.head { display: flex; flex-direction: column; gap: 0.4rem; }
.head h1 { font-size: 2.4rem; overflow-wrap: anywhere; }
.meta { color: var(--muted); font-size: 1.05rem; }
.plot { font-size: 1.1rem; max-width: 40rem; }
.actions, .seasons { display: flex; flex-wrap: wrap; gap: 0.5rem; }
.note { color: var(--ok); font-weight: 700; }
.episodes { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.6rem; }
.episode { display: flex; flex-wrap: wrap; align-items: center; gap: 0.8rem 1.2rem; padding: 0.9rem 1rem; border-radius: 0.8rem; background: var(--surface); }
.num { width: 2.8rem; height: 2.8rem; flex: none; border-radius: 0.6rem; background: #2E2925; display: flex; align-items: center; justify-content: center; font-size: 1.2rem; font-weight: 700; }
.ep-text { flex: 1 1 16rem; min-width: 0; }
.ep-title { font-weight: 700; font-size: 1.1rem; overflow-wrap: anywhere; }
.small { font-size: 0.85rem; }
.err { color: var(--warn); font-weight: 700; }
.seen { display: inline-flex; align-items: center; gap: 0.3rem; color: var(--ok); font-weight: 700; }
</style>
