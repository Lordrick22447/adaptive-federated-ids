import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Not part of the website; watching these ~72,000 files made startup very slow.
    watch: { ignored: ['**/f1/**', '**/backend/**', '**/artifacts/**'] },
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
