<script setup>
import AppIcon from './AppIcon.vue'

defineProps({
  icon: { type: String, required: true },
  title: { type: String, required: true }
})
</script>

<template>
  <section class="empty">
    <AppIcon :name="icon" :size="72" color="var(--accent)" />
    <h2>{{ title }}</h2>
    <p class="text"><slot /></p>
    <div class="actions"><slot name="actions" /></div>
  </section>
</template>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 1rem;
  padding: 3.2rem 2rem;
  border-radius: 1rem;
  background: var(--surface);
}
h2 { font-size: 1.7rem; }
.text { max-width: 34rem; color: var(--soft); font-size: 1.1rem; }
.actions:empty { display: none; }
</style>
