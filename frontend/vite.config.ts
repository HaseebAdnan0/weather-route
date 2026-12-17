import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  worker: { format: 'es' },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  // MapLibre alone is about 1 MB before compression.
  build: { chunkSizeWarningLimit: 1500 },
})
