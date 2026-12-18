<script setup>
// Benvenuto alla prima apertura: tre passi in parole semplici.
import { onMounted, ref } from 'vue'
import AppIcon from './AppIcon.vue'

const emit = defineEmits(['chiuso'])
const button = ref(null)

function done (toHelp = false) {
  emit('chiuso', toHelp)   // il salvataggio lo fa App, dopo la chiusura
}

onMounted(() => button.value?.focus())
</script>

<template>
  <div class="overlay">
    <div class="welcome" role="dialog" aria-modal="true" aria-labelledby="benvenuto-titolo">
      <div class="head">
        <AppIcon name="film" :size="56" color="var(--accent)" />
        <h1 id="benvenuto-titolo">Benvenuto in Cineteca</h1>
        <p class="soft">Tutti i film, le serie e la musica dei tuoi dischi, in un posto solo.</p>
      </div>

      <ol class="steps">
        <li>
          <AppIcon name="disk" :size="44" color="var(--accent)" />
          <div>
            <h2>Collega un disco</h2>
            <p>Cineteca lo legge da sola: dopo qualche minuto film, serie e musica compaiono con titolo e copertina.
              Non cambia e non cancella niente sul disco.</p>
          </div>
        </li>
        <li>
          <AppIcon name="tv" :size="44" color="var(--accent)" />
          <div>
            <h2>Scegli un film e premi «Guarda»</h2>
            <p>Il film si apre in una finestra grande, con i tasti scritti in basso. Se lo interrompi,
              la volta dopo trovi «Riprendi da» dove eri rimasto.</p>
          </div>
        </li>
        <li>
          <AppIcon name="music" :size="44" color="var(--accent)" />
          <div>
            <h2>Ascolta la musica</h2>
            <p>Nella scheda «Musica» scegli un album e premi «Ascolta l'album». La barra del lettore resta in fondo alla finestra.</p>
          </div>
        </li>
      </ol>

      <p class="muted">Cineteca parte da sola quando accendi il computer e resta vicino all'orologio.</p>

      <div class="actions">
        <button ref="button" type="button" class="btn btn-primary big" @click="done(false)">Ho capito, cominciamo</button>
        <button type="button" class="btn big" @click="done(true)">Leggi l'Aiuto</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.overlay {
  position: fixed; inset: 0; z-index: 60;
  background: var(--bg);
  overflow-y: auto;
  display: flex; justify-content: center; padding: 2rem 1rem;
}
.welcome { width: min(46rem, 100%); display: flex; flex-direction: column; gap: 1.6rem; margin: auto 0; }
.head { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 0.6rem; }
.head h1 { font-size: 2.4rem; }
.soft { color: var(--soft); font-size: 1.2rem; }
.steps { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 1rem; }
.steps li { display: flex; gap: 1.2rem; align-items: flex-start; padding: 1.2rem 1.4rem; border-radius: 1rem; background: var(--surface); }
.steps li > svg { flex: none; margin-top: 0.2rem; }
.steps h2 { font-size: 1.35rem; margin-bottom: 0.3rem; }
.steps p { color: var(--soft); font-size: 1.05rem; }
.actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 0.8rem; }
.big { min-height: 3.2rem; font-size: 1.2rem; padding: 0 1.6rem; }
.muted { text-align: center; }
</style>
