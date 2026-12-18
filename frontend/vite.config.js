import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'
export default defineConfig(() => {
  if (process.env.RENDER === 'true' && !/^https:\/\/[^/]+\/?$/.test(process.env.VITE_API_BASE_URL || '')) {
    throw new Error('Set VITE_API_BASE_URL to the public HTTPS backend origin in Render.')
  }
  return {plugins: [tailwindcss()]}
})
