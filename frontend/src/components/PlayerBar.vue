<script setup>
import { computed } from 'vue'
import { current, next, player, prev, seek, setVolume, stop, toggle } from '../player.js'

const t = computed(() => current())

function clock (s) {
  if (!Number.isFinite(s) || s < 0) return '0:00'
  const m = Math.floor(s / 60)
  return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`
}
</script>

<template>
  <div v-if="t" class="bar" role="region" aria-label="Lettore musicale">
    <div class="now">
      <img v-if="t.copertina" :src="t.copertina" alt="" class="thumb">
      <div v-else class="thumb gen" aria-hidden="true"></div>
      <div class="now-text">
        <div class="title">{{ t.titolo }}</div>
        <div class="muted small">{{ [t.artista, t.album].filter(Boolean).join(' · ') }}</div>
      </div>
    </div>

    <div class="center">
      <div class="buttons">
        <button type="button" class="btn" @click="prev">Precedente</button>
        <button type="button" class="btn btn-primary play" @click="toggle">{{ player.playing ? 'Pausa' : 'Riproduci' }}</button>
        <button type="button" class="btn" :disabled="player.index >= player.queue.length - 1" @click="next">Successivo</button>
      </div>
      <div class="progress">
        <span class="time">{{ clock(player.time) }}</span>
        <label class="sr" for="posizione">Posizione nel brano</label>
        <input id="posizione" type="range" min="0" :max="player.duration || 0" step="1" :value="player.time"
               @input="seek(Number($event.target.value))">
        <span class="time">{{ clock(player.duration) }}</span>
      </div>
      <div v-if="player.message" class="msg" role="status">{{ player.message }}</div>
    </div>

    <div class="right">
      <label for="volume">Volume</label>
      <input id="volume" type="range" min="0" max="1" step="0.05" :value="player.volume" @input="setVolume(Number($event.target.value))">
      <button type="button" class="btn" @click="stop">Chiudi</button>
    </div>
  </div>
</template>

<style scoped>
.bar {
  position: sticky; bottom: 0; z-index: 20;
  display: flex; flex-wrap: wrap; align-items: center; gap: 0.8rem 1.6rem;
  padding: 0.8rem 2rem;
  background: var(--surface); border-top: 2px solid var(--field);
}
.now { display: flex; align-items: center; gap: 0.8rem; flex: 1 1 16rem; min-width: 0; }
.thumb { width: 3.6rem; height: 3.6rem; border-radius: 0.5rem; object-fit: cover; flex: none; }
.thumb.gen { background: #2F5D5D; }
.now-text { min-width: 0; }
.title { font-weight: 700; font-size: 1.1rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.small { font-size: 0.85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.center { flex: 2 1 24rem; display: flex; flex-direction: column; gap: 0.4rem; }
.buttons { display: flex; flex-wrap: wrap; justify-content: center; gap: 0.5rem; }
.play { min-width: 8rem; }
.progress { display: flex; align-items: center; gap: 0.6rem; }
.progress input { flex: 1; accent-color: var(--accent); }
.time { font-size: 0.85rem; color: var(--muted); min-width: 2.6rem; text-align: center; }
.msg { color: var(--warn); font-size: 0.9rem; text-align: center; }
.right { flex: 1 1 14rem; display: flex; align-items: center; justify-content: flex-end; gap: 0.6rem; }
.right label { font-weight: 700; }
.right input { width: 8rem; accent-color: var(--accent); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
