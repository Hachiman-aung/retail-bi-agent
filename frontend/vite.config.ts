import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Inside Docker the API is reachable at http://backend:8000 (set via VITE_PROXY_TARGET).
const target = process.env.VITE_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': target, '/health': target },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.ts',
    css: false,
  },
})
