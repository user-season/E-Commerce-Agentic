import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const proxyTarget = (name, fallback) => process.env[name] ?? fallback
const agentTarget = proxyTarget('VITE_AGENT_TARGET', 'http://localhost:8010')
const commerceTarget = proxyTarget('VITE_COMMERCE_TARGET', 'http://localhost:4000')
const createProxy = (target) => ({
  target,
  changeOrigin: true,
})

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': createProxy(commerceTarget),
      '/agent': createProxy(agentTarget),
      '/dashboard': createProxy(agentTarget),
      '/demo': createProxy(agentTarget),
      '/reports': createProxy(agentTarget),
      '/operations': createProxy(agentTarget),
      '/quality': createProxy(agentTarget),
      '/snapshot': createProxy(agentTarget),
      '/analyze': createProxy(agentTarget),
      '/alerts': createProxy(agentTarget),
    },
  },
})
