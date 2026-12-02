import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(['/health', '/config', '/index', '/retrieve', '/ask', '/evaluation'].map(path => [`^${path}(?:/|$)`, process.env.RAGNAR_API_PROXY || 'http://127.0.0.1:8000'])) },
})
