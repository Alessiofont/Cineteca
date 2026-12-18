<script setup>
import { onMounted } from 'vue'
import EmptyState from '../components/EmptyState.vue'
import { store, loadSummary } from '../store.js'
import { num } from '../format.js'

onMounted(loadSummary)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Musica</h1>
    </div>
    <EmptyState icon="music" title="Qui comparirà la musica">
      <template v-if="store.summary && store.summary.brani">Ho già trovato {{ num(store.summary.brani) }} brani sui tuoi dischi. Artisti, album e copertine arrivano con un prossimo aggiornamento.</template>
      <template v-else>Brani e album trovati sui dischi, divisi per artista, album e genere, con le copertine.</template>
      <template #actions>
        <RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink>
      </template>
    </EmptyState>
  </div>
</template>
