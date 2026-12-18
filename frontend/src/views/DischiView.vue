<script setup>
import EmptyState from '../components/EmptyState.vue'
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>Dischi</h1>
    </div>
    <EmptyState icon="disk" title="Qui compariranno i tuoi dischi">
      Ogni disco collegato verrà riconosciuto anche se cambia lettera, con lo spazio usato e quanti film e brani contiene.
      Cineteca legge soltanto: non cambia e non cancella niente sui dischi.
    </EmptyState>
  </div>
</template>
