import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: false,
    setupFiles: './src/test/setup.ts',
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json-summary'],
      include: [
        'src/components/RecommendationsView.tsx',
        'src/components/ExplainabilityPanel.tsx',
        'src/components/VerifyClaimView.tsx',
      ],
    },
  },
});
