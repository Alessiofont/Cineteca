import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath } from 'node:url'

// La build finisce dentro il pacchetto Python (cineteca/web), servita dal server locale.
// In sviluppo: `python -m cineteca --solo-server` (porta 8600) e `npm run dev`.
export default defineConfig({
  plugins: [vue()],
  base: './',
  build: {
    outDir: fileURLToPath(new URL('../cineteca/web', import.meta.url)),
    emptyOutDir: true,
    assetsInlineLimit: 0
  },
  server: {
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:8600' }
  }
})
