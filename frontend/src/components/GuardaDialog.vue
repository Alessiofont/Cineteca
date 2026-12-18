<script setup>
// Avviso «Collega il disco»: aspetta che il disco arrivi e poi apre il file da solo.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { api } from '../api.js'
import AppIcon from './AppIcon.vue'

const props = defineProps({
  disco: { type: String, required: true },
  discoId: { type: Number, required: true },
  fileId: { type: Number, default: null },   // senza file: avvisa con «pronto» quando il disco arriva
  titolo: { type: String, default: '' }
})
const emit = defineEmits(['chiudi', 'aperto', 'pronto'])
const errore = ref('')
const closeBtn = ref(null)
let timer = null

async function check () {
  try {
    const data = await api.get('/dischi')
    const d = data.dischi.find((x) => x.id === props.discoId)
    if (d && d.collegato) {
      if (props.fileId == null) {
        emit('pronto')
        return
      }
      await api.post(`/file/${props.fileId}/apri`)
      emit('aperto')
      return
    }
  } catch (e) {
    if (e.status !== 409) errore.value = e.message
  }
  timer = setTimeout(check, 2000)
}

function onKey (e) { if (e.key === 'Escape') emit('chiudi') }

onMounted(() => {
  timer = setTimeout(check, 2000)
  closeBtn.value?.focus()
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  clearTimeout(timer)
  window.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div class="overlay" @click.self="emit('chiudi')">
    <div class="dialog" role="dialog" aria-modal="true" aria-labelledby="titolo-disco">
      <AppIcon name="disk" :size="72" color="var(--accent)" />
      <h2 id="titolo-disco">Collega il disco «{{ disco }}»</h2>
      <p class="soft"><template v-if="titolo">«{{ titolo }}» si trova su questo disco. </template>Appena lo colleghi, parte da solo.</p>
      <p class="muted" role="status">In attesa del disco…</p>
      <p v-if="errore" class="err">{{ errore }}</p>
      <button ref="closeBtn" type="button" class="btn" @click="emit('chiudi')">Annulla</button>
    </div>
  </div>
</template>

<style scoped>
.overlay {
  position: fixed; inset: 0; z-index: 50;
  background: rgba(10, 8, 7, 0.82);
  display: flex; align-items: center; justify-content: center; padding: 1rem;
}
.dialog {
  width: min(34rem, 100%);
  padding: 2rem; border-radius: 1rem;
  background: var(--surface); border: 2px solid var(--accent);
  display: flex; flex-direction: column; align-items: center; gap: 1rem; text-align: center;
}
.dialog h2 { font-size: 1.7rem; }
.soft { color: var(--soft); font-size: 1.1rem; }
.err { color: var(--warn); }
</style>
