import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development, Vite forwards API calls to FastAPI.
const API_URL = 'http://localhost:8000'

const apiProxy = {
  '/search': API_URL,
  '/health': API_URL,
  '/documents': API_URL,
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    // Reads the "@/..." alias declared in tsconfig.app.json.
    tsconfigPaths: true,
  },
  server: {
    proxy: {
      ...apiProxy,
      // HTML error responses from FastAPI reference the built frontend assets.
      '/assets/': API_URL,
    },
  },
  // The preview server inherits `server.proxy` by default. It serves the built assets from
  // dist/ itself, so it must not forward /assets/ to FastAPI.
  preview: {
    proxy: apiProxy,
  },
})
