<script setup>
import { store } from '../store.js'

defineEmits(['benvenuto'])

const keys = [
  ['Spazio', 'Pausa e riprendi'],
  ['Freccia a destra / a sinistra', 'Avanti o indietro di 10 secondi'],
  ['Freccia su / giù', 'Volume più alto o più basso'],
  ['Invio, oppure doppio clic sul film', 'Schermo intero, e di nuovo per tornare alla finestra'],
  ['Esc', 'Da schermo intero torna alla finestra; nella finestra chiude il film'],
  ['Clic destro sul film', 'Pausa e riprendi']
]
</script>

<template>
  <div class="page help">
    <div class="page-head">
      <h1>Aiuto</h1>
    </div>

    <section class="card">
      <h2>Come funziona</h2>
      <p>Cineteca guarda da sola i dischi che colleghi al computer: dischi esterni, chiavette e i dischi interni in più.
        Trova i film, le serie e la musica, li riconosce e li mette in ordine con titolo, anno e copertina.</p>
      <p>Legge soltanto: <strong>non cambia, non sposta e non cancella mai niente</strong> sui dischi.</p>
      <p>Un disco nuovo si legge appena lo colleghi. La prima volta ci vuole qualche minuto (per i dischi molto grandi anche
        mezz'ora), poi basta qualche secondo. Le schede online (trama, attori, locandine) arrivano piano piano in sottofondo.</p>
      <p>Se un film è su un disco <strong>non collegato</strong> resta comunque nell'elenco, in grigio. Quando premi «Guarda»
        Cineteca ti dice quale disco collegare, e appena lo colleghi il film parte da solo.</p>
    </section>

    <section class="card">
      <h2>Guardare un film</h2>
      <p>Apri la scheda del film e premi <strong>«Guarda»</strong>. Il film si apre in una finestra grande.
        Muovi il mouse per far comparire i tasti in basso:</p>
      <ul class="buttons">
        <li><strong>Pausa</strong> / <strong>Riprendi</strong></li>
        <li><strong>− 10 s</strong> e <strong>+ 10 s</strong>: indietro e avanti di 10 secondi</li>
        <li><strong>Volume −</strong> e <strong>Volume +</strong></li>
        <li><strong>Schermo intero</strong> / <strong>Finestra</strong></li>
        <li><strong>Esci</strong>: chiude il film e torna a Cineteca</li>
      </ul>
      <p>Sopra i tasti c'è la barra del film: fai clic in un punto per saltare lì.</p>
      <p>Se chiudi un film a metà, la volta dopo trovi <strong>«Riprendi da …»</strong> nella scheda e in cima alla pagina Film.</p>
      <table class="keys">
        <caption>Tasti della tastiera mentre guardi un film</caption>
        <tbody>
          <tr v-for="k in keys" :key="k[0]"><th scope="row">{{ k[0] }}</th><td>{{ k[1] }}</td></tr>
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2>Le serie TV</h2>
      <p>Nella scheda «Serie TV» scegli la serie, poi la stagione e l'episodio. Quando un episodio finisce compare
        «Prossimo episodio fra 10 secondi»: lascia andare, premi «Guarda subito» oppure «Fermati».</p>
    </section>

    <section class="card">
      <h2>La musica</h2>
      <p>Nella scheda «Musica» trovi gli album (con le copertine), gli artisti e i generi. Premi <strong>«Ascolta l'album»</strong>
        o «In ordine casuale». In fondo alla finestra compare la barra con Precedente, Pausa, Successivo e Volume;
        resta lì anche se cambi scheda. «Chiudi» ferma la musica.</p>
    </section>

    <section class="card">
      <h2>Se un titolo è sbagliato</h2>
      <p>Può capitare che Cineteca riconosca il film sbagliato (per esempio un altro film con lo stesso titolo).
        Nella scheda premi <strong>«Non è questo film»</strong>: scegli quello giusto fra le proposte, cercalo con un altro titolo
        oppure scrivi tu il titolo. Da quel momento Cineteca non lo cambia più.</p>
    </section>

    <section class="card">
      <h2>Se qualcosa non va</h2>
      <ul>
        <li>Cineteca si aggiorna da sola. In «Impostazioni» vedi la versione e puoi premere «Controlla aggiornamenti».</li>
        <li>Se chiudi la finestra Cineteca resta accesa vicino all'orologio: fai clic sull'icona per riaprirla.
          Per chiuderla davvero: clic destro sull'icona e «Esci».</li>
        <li>Ogni giorno Cineteca fa una copia di sicurezza dei suoi dati (ultima: {{ store.info?.ultima_copia || 'non ancora' }}).</li>
        <li>I dati di Cineteca sono in <span class="path">{{ store.info?.cartella_dati }}</span>.</li>
      </ul>
    </section>

    <div class="actions">
      <button type="button" class="btn" @click="$emit('benvenuto')">Rivedi il benvenuto</button>
    </div>
  </div>
</template>

<style scoped>
.help .card { display: flex; flex-direction: column; gap: 0.7rem; }
.help h2 { font-size: 1.45rem; }
.help p, .help li { font-size: 1.08rem; color: var(--soft); max-width: 50rem; }
.help strong { color: var(--text); }
.help ul { margin: 0; padding-left: 1.3rem; display: flex; flex-direction: column; gap: 0.35rem; }
.keys { border-collapse: collapse; max-width: 46rem; margin-top: 0.4rem; }
.keys caption { text-align: left; font-weight: 700; padding-bottom: 0.4rem; }
.keys th, .keys td { text-align: left; padding: 0.55rem 0.8rem; border-top: 1px solid var(--line); font-size: 1.02rem; }
.keys th { color: var(--text); white-space: nowrap; }
.keys td { color: var(--soft); }
.path { overflow-wrap: anywhere; color: var(--text); }
.actions { display: flex; gap: 0.6rem; }
@media (max-width: 700px) { .keys th { white-space: normal; } }
</style>
