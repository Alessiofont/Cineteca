import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import '@fontsource/atkinson-hyperlegible/400.css'
import '@fontsource/atkinson-hyperlegible/700.css'
import './style.css'
import App from './App.vue'
import { initToken } from './api.js'
import FilmView from './views/FilmView.vue'
import SerieView from './views/SerieView.vue'
import SchedaFilmView from './views/SchedaFilmView.vue'
import SchedaSerieView from './views/SchedaSerieView.vue'
import MusicaView from './views/MusicaView.vue'
import AlbumView from './views/AlbumView.vue'
import ArtistaView from './views/ArtistaView.vue'
import DischiView from './views/DischiView.vue'
import DiscoFileView from './views/DiscoFileView.vue'
import ImpostazioniView from './views/ImpostazioniView.vue'
import AiutoView from './views/AiutoView.vue'

initToken()

const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior (to, from, saved) { return saved || { top: 0 } },
  routes: [
    { path: '/', redirect: '/film' },
    { path: '/film', component: FilmView, meta: { title: 'Film' } },
    { path: '/film/:id(\\d+)', component: SchedaFilmView, meta: { title: 'Film' } },
    { path: '/serie', component: SerieView, meta: { title: 'Serie TV' } },
    { path: '/serie/:id(\\d+)', component: SchedaSerieView, meta: { title: 'Serie TV' } },
    { path: '/musica', component: MusicaView, meta: { title: 'Musica' } },
    { path: '/musica/album/:id(\\d+)', component: AlbumView, meta: { title: 'Musica' } },
    { path: '/musica/artista/:chiave', component: ArtistaView, meta: { title: 'Musica' } },
    { path: '/dischi', component: DischiView, meta: { title: 'Dischi' } },
    { path: '/dischi/:id(\\d+)', component: DiscoFileView, meta: { title: 'File del disco' } },
    { path: '/impostazioni', component: ImpostazioniView, meta: { title: 'Impostazioni' } },
    { path: '/aiuto', component: AiutoView, meta: { title: 'Aiuto' } },
    { path: '/:pathMatch(.*)*', redirect: '/film' }
  ]
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} — Cineteca` : 'Cineteca'
})

createApp(App).use(router).mount('#app')
