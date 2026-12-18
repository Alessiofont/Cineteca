<script setup>
// Stato della ricerca delle schede online (sopra le griglie di Film e Serie TV).
import { num } from '../format.js'
import AppIcon from './AppIcon.vue'

defineProps({ ricerca: { type: Object, default: null } })
</script>

<template>
  <div v-if="ricerca && ricerca.senza_rete && ricerca.da_cercare" class="banner warn" role="status">
    <AppIcon name="refresh" :size="24" />
    <span>Senza internet non posso completare le schede: ne mancano {{ num(ricerca.da_cercare) }}. Riprovo da solo appena torna la connessione.</span>
  </div>
  <div v-else-if="ricerca && ricerca.da_cercare" class="banner" role="status">
    <AppIcon name="refresh" :size="24" color="var(--accent)" />
    <span>Cerco le schede online: ne mancano {{ num(ricerca.da_cercare) }}<template v-if="ricerca.in_corso"> (ora «{{ ricerca.in_corso }}»)</template>. Puoi usare Cineteca nel frattempo.</span>
  </div>
</template>

<style scoped>
.banner {
  display: flex; align-items: center; gap: 0.7rem;
  padding: 0.8rem 1rem; border-radius: var(--radius);
  background: #2A2418; border: 2px solid var(--accent); font-weight: 700;
}
.banner.warn { border-color: var(--warn); background: #2A1C18; color: var(--soft); }
</style>
