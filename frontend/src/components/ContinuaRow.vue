<script setup>
// «Continua a guardare»: film ed episodi lasciati a metà, il più recente per primo.
import { onMounted, ref } from 'vue'
import { api } from '../api.js'
import { clock, openedMessage } from '../format.js'
import CoverArt from './CoverArt.vue'
import GuardaDialog from './GuardaDialog.vue'

const items = ref([])
const avviso = ref('')
const waiting = ref(null)

async function load () {
  try {
    items.value = (await api.get('/continua')).continua
  } catch { items.value = [] }
}

async function riprendi (it) {
  avviso.value = ''
  try {
    const res = await api.post(`/file/${it.file_id}/apri`, { riprendi: true })
    avviso.value = openedMessage(res, it.tipo === 'serie' ? 'L\'episodio' : 'Il film')
  } catch (e) {
    if (e.status === 409 && e.data) waiting.value = { disco: e.data.disco, discoId: e.data.disco_id, fileId: it.file_id, titolo: it.titolo }
    else avviso.value = e.message
  }
}

function pct (it) {
  return it.durata ? Math.min(100, Math.round((it.posizione / it.durata) * 100)) : 0
}

onMounted(load)
defineExpose({ load })
</script>

<template>
  <section v-if="items.length" class="continua" aria-labelledby="continua-titolo">
    <h2 id="continua-titolo">Continua a guardare</h2>
    <div class="row">
      <article v-for="it in items" :key="it.file_id" class="item">
        <RouterLink :to="it.tipo === 'serie' ? `/serie/${it.titolo_id}` : `/film/${it.titolo_id}`" class="thumb" :aria-label="it.titolo">
          <CoverArt :titolo="it.titolo" :anno="it.anno" :locandina="it.locandina" :spenta="!it.collegato" piccola />
        </RouterLink>
        <div class="text">
          <div class="name">{{ it.titolo }}</div>
          <div v-if="it.tipo === 'serie'" class="muted small">Stagione {{ it.stagione }}, episodio {{ it.episodio }}</div>
          <div class="bar"><div :style="{ width: pct(it) + '%' }"></div></div>
          <button type="button" class="btn btn-primary" @click="riprendi(it)">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4l13 8-13 8z" /></svg>
            Riprendi da {{ clock(it.posizione) }}
          </button>
          <div v-if="!it.collegato" class="off small">Disco «{{ it.disco }}» non collegato</div>
        </div>
      </article>
    </div>
    <p v-if="avviso" class="note" role="status">{{ avviso }}</p>
    <GuardaDialog v-if="waiting" :disco="waiting.disco" :disco-id="waiting.discoId" :file-id="waiting.fileId" :titolo="waiting.titolo"
                  @chiudi="waiting = null" @aperto="waiting = null; avviso = 'Si apre nel lettore di Cineteca…'" />
  </section>
</template>

<style scoped>
.continua { display: flex; flex-direction: column; gap: 0.8rem; }
.continua h2 { font-size: 1.4rem; }
.row { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 21rem), 1fr)); gap: 1rem; }
.item { display: flex; gap: 1rem; align-items: center; padding: 0.8rem; border-radius: 0.8rem; background: var(--surface); }
.thumb { width: 5.5rem; flex: none; }
.text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.5rem; align-items: flex-start; }
.name { font-weight: 700; font-size: 1.1rem; overflow-wrap: anywhere; }
.small { font-size: 0.88rem; }
.bar { width: 100%; height: 0.5rem; border-radius: 0.25rem; background: var(--field); overflow: hidden; }
.bar > div { height: 100%; background: var(--accent); }
.off { color: var(--warn); }
.note { color: var(--ok); font-weight: 700; }
</style>
