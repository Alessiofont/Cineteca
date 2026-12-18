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
      <h1>Film</h1>
    </div>
    <EmptyState icon="film" title="Qui compariranno i tuoi film">
      <template v-if="store.summary && store.summary.film">Ho già trovato {{ num(store.summary.film) }} film sui tuoi dischi. Le schede con titolo, anno e copertina arrivano con il prossimo aggiornamento.</template>
      <template v-else>Quando colleghi un disco, Cineteca lo legge da sola e mette qui i film con titolo, anno e copertina.</template>
      <template #actions>
        <RouterLink to="/dischi" class="btn">Vai ai dischi</RouterLink>
      </template>
    </EmptyState>
  </div>
</template>
