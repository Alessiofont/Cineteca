import { reactive } from 'vue'
import { api } from './api.js'

export const store = reactive({
  info: null,
  summary: null,
  settings: null,
  update: null,
  error: ''
})

export function applyTextSize (px) {
  document.documentElement.style.fontSize = `${px}px`
}

export async function loadAll () {
  try {
    const [info, settings, update] = await Promise.all([
      api.get('/info'),
      api.get('/impostazioni'),
      api.get('/aggiornamenti')
    ])
    store.info = info
    store.settings = settings
    store.update = update
    store.error = ''
    applyTextSize(settings.dimensione_testo)
  } catch (e) {
    store.error = e.message
  }
}

export async function saveSettings (patch) {
  store.settings = await api.put('/impostazioni', patch)
  applyTextSize(store.settings.dimensione_testo)
  return store.settings
}

export async function refreshUpdate () {
  try {
    store.update = await api.get('/aggiornamenti')
  } catch { /* il server si sta chiudendo per l'aggiornamento */ }
  return store.update
}

export async function loadSummary () {
  try {
    store.summary = await api.get('/riepilogo')
  } catch { /* lettura dei dischi non attiva */ }
  return store.summary
}
