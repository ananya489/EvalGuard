/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(__dirname, 'src') } },
  // Fixed IPv4 address and port: the backend allows http://localhost:5173 and
  // http://127.0.0.1:5173 (CORS), so never fall back silently to another port.
  server: { host: '127.0.0.1', port: 5173, strictPort: true },
  test: { environment: 'jsdom', globals: true, include: ['tests/**/*.test.{ts,tsx}'], setupFiles: ['tests/setup.ts'] },
})
