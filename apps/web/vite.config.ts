/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';

import { PRIVACY_PAGE, TERMS_PAGE } from './src/features/legal/legalContent';
import { renderStaticLegalPage } from './src/features/legal/staticLegalPage';

// In Docker the api is `http://api:8080`; natively it is localhost.
const apiProxy = process.env.VITE_API_PROXY ?? 'http://localhost:8080';

/** Emit privacy.html and terms.html, which nginx serves at /privacy and /terms. */
function staticLegalPages(): Plugin {
  return {
    name: 'expenses-static-legal-pages',
    apply: 'build',
    generateBundle() {
      const pages = { 'privacy.html': PRIVACY_PAGE, 'terms.html': TERMS_PAGE };
      for (const [fileName, page] of Object.entries(pages)) {
        this.emitFile({ type: 'asset', fileName, source: renderStaticLegalPage(page) });
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), staticLegalPages()],
  server: {
    host: true,
    port: 5173,
    strictPort: true,
    proxy: { '/api': { target: apiProxy, changeOrigin: false, xfwd: true } },
    watch: { usePolling: process.env.VITE_USE_POLLING === 'true' },
  },
  build: { sourcemap: true },
  test: {
    environment: 'jsdom',
    setupFiles: ['./tests/setup.ts'],
    include: ['tests/**/*.test.{ts,tsx}'],
    exclude: ['tests/e2e/**', 'node_modules/**'],
    css: { modules: { classNameStrategy: 'non-scoped' } },
  },
});
