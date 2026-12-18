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
      <h1>Serie TV</h1>
    </div>
    <EmptyState icon="tv" title="Qui compariranno le serie TV">
      <template v-if="store.summary && store.summary.episodi">Ho già trovato {{ num(store.summary.episodi) }} episodi di {{ num(store.summary.serie) }} serie sui tuoi dischi. Le schede per serie e stagione arrivano con un prossimo aggiornamento.</template>
      <template v-else>Gli episodi trovati sui dischi verranno raccolti per serie e per stagione, con il segno sugli episodi già visti.</template>
      <template #actions>
        <RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink>
      </template>
    </EmptyState>
  </div>
</template>
