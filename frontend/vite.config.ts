import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { defineConfig } from 'vitest/config'

// The browser then refuses scripts in saved text, and requests to any other server.
const policy =
  "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; " +
  "connect-src 'self'; base-uri 'none'; form-action 'none'"

// Only in the built website, because Vite's own page for development needs inline scripts.
const contentPolicy: Plugin = {
  name: 'content-policy',
  apply: 'build',
  transformIndexHtml: () => [
    {
      tag: 'meta',
      attrs: { 'http-equiv': 'Content-Security-Policy', content: policy },
      injectTo: 'head-prepend',
    },
  ],
}

export default defineConfig({
  // Relative addresses work in the folder that GitHub Pages uses.
  base: './',
  plugins: [react(), tailwindcss(), contentPolicy],
  test: { environment: 'jsdom', include: ['tests/**/*.test.{ts,tsx}'] },
})
