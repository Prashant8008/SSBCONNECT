import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import basicSsl from '@vitejs/plugin-basic-ssl';

export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    ...(mode === 'mobile' ? [basicSsl()] : []),
  ],

  server: {
    host: true,
    allowedHosts: true,
    port: 5173,
    strictPort: false,
    ...(mode === 'mobile' ? { https: true as const } : {}),
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8001',
        changeOrigin: true,
      },
      '/ws': {
        target: 'http://127.0.0.1:8001',
        ws: true,
        changeOrigin: true,
      },
    },
  },

  optimizeDeps: {
    exclude: ['lucide-react'],
  },
}));
