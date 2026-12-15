import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'Field Survey',
        short_name: 'FieldSurvey',
        display: 'standalone',
        start_url: '/',
        theme_color: '#1f4e79',
        background_color: '#ffffff',
        icons: [],
      },
      workbox: { navigateFallback: '/index.html', globPatterns: ['**/*.{js,css,html,svg,png}'] },
    }),
  ],
  server: { proxy: { '/v1': 'http://localhost:8000', '/mcp': 'http://localhost:8000' } },
})
