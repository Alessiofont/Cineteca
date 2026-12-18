<script setup>
// Locandina vera se c'è, altrimenti una copertina generata con titolo e anno su un colore fisso per titolo.
import { computed, ref } from 'vue'

const props = defineProps({
  titolo: { type: String, required: true },
  anno: { type: [Number, String], default: null },
  locandina: { type: String, default: null },
  grande: { type: Boolean, default: false },
  spenta: { type: Boolean, default: false },
  quadrata: { type: Boolean, default: false },
  piccola: { type: Boolean, default: false },
  sottotitolo: { type: String, default: null }
})

const COLORS = ['#7A3B22', '#3B4A5C', '#4A5235', '#7A2E3E', '#8A5A24', '#2E5D5D', '#4A3566', '#6B3A2A', '#2F3B52', '#5C4A2E', '#3D5A3A', '#7A4B2E', '#2F4E6B', '#5C3D2E']

const color = computed(() => {
  let h = 0
  for (const ch of props.titolo) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return COLORS[h % COLORS.length]
})
const broken = ref(false)
</script>

<template>
  <div class="cover" :class="{ grande, spenta, quadrata, piccola }" :style="{ background: color }">
    <img v-if="locandina && !broken" :src="locandina" :alt="`Locandina di ${titolo}`" loading="lazy" @error="broken = true">
    <div v-else class="generated" aria-hidden="true">
      <div v-if="sottotitolo" class="year">{{ sottotitolo }}</div>
      <div class="title">{{ titolo }}</div>
      <div v-if="anno" class="year">{{ anno }}</div>
    </div>
    <div class="badges"><slot /></div>
  </div>
</template>

<style scoped>
.cover {
  position: relative;
  aspect-ratio: 2 / 3;
  border-radius: 0.7rem;
  overflow: hidden;
  color: #fff;
  width: 100%;
}
.cover.quadrata { aspect-ratio: 1 / 1; }
.cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.cover.spenta img, .cover.spenta .generated { filter: grayscale(0.7) brightness(0.6); }
.generated {
  position: absolute; inset: 0;
  padding: 0.9rem;
  display: flex; flex-direction: column; justify-content: flex-end; gap: 0.3rem;
}
.generated::before {
  content: ''; position: absolute; top: 0.8rem; left: 0.8rem; right: 0.8rem;
  border-top: 2px solid rgba(255, 255, 255, 0.35);
}
.title { font-size: 1.2rem; font-weight: 700; line-height: 1.15; overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 6; -webkit-box-orient: vertical; overflow: hidden; }
.year { font-size: 0.9rem; color: rgba(255, 255, 255, 0.85); }
.grande .title { font-size: 1.9rem; }
.piccola .generated { padding: 0.45rem; }
.piccola .generated::before { display: none; }
.piccola .title { font-size: 0.72rem; overflow-wrap: normal; word-break: normal; hyphens: auto; }
.piccola .year { font-size: 0.65rem; }
.grande .year { font-size: 1.2rem; }
.grande .generated { padding: 1.6rem; }
.badges { position: absolute; top: 0.6rem; left: 0.6rem; right: 0.6rem; display: flex; flex-wrap: wrap; gap: 0.3rem; }
.badges:empty { display: none; }
</style>
