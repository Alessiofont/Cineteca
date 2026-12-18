// Lettore della musica: un solo elemento <audio> per tutta l'app, con la coda dei brani.
// I brani arrivano dal server locale (/media/brani/<id>?t=<gettone>), che permette di saltare avanti e indietro.
import { reactive } from 'vue'
import { api, getToken } from './api.js'

const audio = new Audio()
audio.preload = 'auto'

function loadVolume () {
  try {
    const v = Number(localStorage.getItem('cineteca-volume'))
    return Number.isFinite(v) && v > 0 && v <= 1 ? v : 0.8
  } catch {
    return 0.8
  }
}

export const player = reactive({
  queue: [],
  index: -1,
  playing: false,
  time: 0,
  duration: 0,
  volume: loadVolume(),
  message: '',
  waitingDisk: null      // { disco, discoId, tracks, start } quando nessun brano è su un disco collegato
})
audio.volume = player.volume

export function current () {
  return player.index >= 0 ? player.queue[player.index] : null
}

function shuffle (list) {
  const a = list.slice()
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]]
  }
  return a
}

function src (t) {
  return `/media/brani/${t.file_id}?t=${encodeURIComponent(getToken())}`
}

function updateSession (t) {
  if (!('mediaSession' in navigator) || !t) return
  try {
    navigator.mediaSession.metadata = new window.MediaMetadata({
      title: t.titolo || '', artist: t.artista || '', album: t.album || '',
      artwork: t.copertina ? [{ src: t.copertina, sizes: '500x500', type: 'image/jpeg' }] : []
    })
  } catch { /* non supportato */ }
}

function startAt (i) {
  player.index = i
  const t = player.queue[i]
  if (!t) { stop(); return }
  player.message = ''
  audio.src = src(t)
  audio.play().catch(() => { /* gestito da «error» */ })
  updateSession(t)
}

/**
 * Ascolta una lista di brani. Si tengono solo quelli riproducibili e su dischi collegati.
 * Un brano singolo in un formato che la finestra non legge si apre con il lettore di Windows.
 */
export async function playTracks (tracks, startIndex = 0, random = false) {
  player.waitingDisk = null
  const chosen = tracks[startIndex]
  if (tracks.length === 1 && chosen && !chosen.riproducibile) {
    try {
      await api.post(`/file/${chosen.file_id}/apri`)
      player.message = `«${chosen.titolo}» si apre con il lettore di Windows`
    } catch (e) {
      if (e.status === 409 && e.data) player.waitingDisk = { disco: e.data.disco, discoId: e.data.disco_id, tracks, start: startIndex, random }
      else player.message = e.message
    }
    return
  }
  let list = tracks.filter((t) => t.riproducibile && t.collegato)
  if (!list.length) {
    const off = tracks.find((t) => t.riproducibile && !t.collegato)
    if (off) player.waitingDisk = { disco: off.disco, discoId: off.disco_id, tracks, start: startIndex, random }
    else player.message = 'Questi brani sono in un formato che Cineteca non legge: aprili con il lettore di Windows'
    return
  }
  let start = chosen ? Math.max(0, list.indexOf(chosen)) : 0
  if (random) {
    list = shuffle(list)
    start = 0
  }
  player.queue = list
  startAt(start)
}

/** Il disco atteso è arrivato: si ricarica la lista con lo stato aggiornato e si parte. */
export async function diskReady (reload) {
  const w = player.waitingDisk
  player.waitingDisk = null
  if (!w) return
  const fresh = reload ? await reload() : w.tracks.map((t) => ({ ...t, collegato: t.disco_id === w.discoId ? true : t.collegato }))
  await playTracks(fresh, w.start, w.random)
}

export function toggle () {
  if (!current()) return
  if (audio.paused) audio.play().catch(() => {})
  else audio.pause()
}

export function next () {
  if (player.index < player.queue.length - 1) startAt(player.index + 1)
  else { audio.pause(); audio.currentTime = 0 }
}

export function prev () {
  if (audio.currentTime > 4 || player.index === 0) audio.currentTime = 0
  else startAt(player.index - 1)
}

export function seek (seconds) {
  if (Number.isFinite(seconds)) audio.currentTime = seconds
}

export function setVolume (v) {
  player.volume = v
  audio.volume = v
  try { localStorage.setItem('cineteca-volume', String(v)) } catch { /* niente */ }
}

export function stop () {
  audio.pause()
  audio.removeAttribute('src')
  audio.load()
  player.queue = []
  player.index = -1
  player.playing = false
  player.time = 0
  player.duration = 0
}

audio.addEventListener('play', () => { player.playing = true })
audio.addEventListener('pause', () => { player.playing = false })
audio.addEventListener('timeupdate', () => { player.time = audio.currentTime })
audio.addEventListener('durationchange', () => { player.duration = Number.isFinite(audio.duration) ? audio.duration : 0 })
audio.addEventListener('ended', next)
audio.addEventListener('error', () => {
  const t = current()
  if (!t) return
  player.message = `Non riesco a leggere «${t.titolo}»: passo al successivo`
  if (player.index < player.queue.length - 1) setTimeout(() => startAt(player.index + 1), 800)
  else player.playing = false
})

if ('mediaSession' in navigator) {
  try {
    navigator.mediaSession.setActionHandler('play', toggle)
    navigator.mediaSession.setActionHandler('pause', toggle)
    navigator.mediaSession.setActionHandler('nexttrack', next)
    navigator.mediaSession.setActionHandler('previoustrack', prev)
  } catch { /* non supportato */ }
}
