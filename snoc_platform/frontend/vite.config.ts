// Vite build configuration for the React dashboard: React fast-refresh
// plugin plus the Tailwind CSS v4 plugin (CSS-first configuration).
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
})