import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [
    // <model-viewer> is a web component (loaded on demand, Phase 9), not a Vue component.
    vue({ template: { compilerOptions: { isCustomElement: (tag) => tag === 'model-viewer' } } }),
    tailwindcss(),
  ],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    // 5180 so StackNova runs alongside GrantFlow (5177) and ArtizanE (5176).
    port: 5180,
    strictPort: true,
    // Docker bind mounts from Windows emit no file events; compose sets VITE_USE_POLLING=true.
    watch: process.env.VITE_USE_POLLING === 'true' ? { usePolling: true, interval: 300 } : undefined,
    // Same-origin API calls in development (the browser only ever talks to the Vite server).
    // The backend mounts its routes at /api/v1, so the path is forwarded unchanged.
    proxy: {
      '/api': {
        target: process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
      // Processed photos (served by FastAPI in development, by nginx in production).
      '/media': {
        target: process.env.VITE_API_PROXY_TARGET ?? 'http://127.0.0.1:8010',
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.spec.ts'],
  },
})
