// Konfigurasi Playwright MyVentory. Kredensial berasal dari testing/.env.e2e.
import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from '@playwright/test';
import dotenv from 'dotenv';

dotenv.config({ path: path.resolve(__dirname, '../.env.e2e') });

const reports = path.resolve(__dirname, '../reports');
const rawDir = path.join(reports, 'raw');
fs.mkdirSync(rawDir, { recursive: true });

export default defineConfig({
  testDir: './tests',
  outputDir: path.join(reports, 'evidence', 'playwright'),
  timeout: 90_000,
  expect: { timeout: 10_000 },
  workers: 1,
  fullyParallel: false,
  forbidOnly: true,
  retries: 0,
  reporter: [
    ['list'],
    ['json', { outputFile: path.join(rawDir, 'playwright-results.json') }],
    ['html', { outputFolder: path.join(__dirname, 'playwright-report'), open: 'never' }],
  ],
  use: {
    baseURL: process.env.WEB_URL || 'http://localhost:18080',
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { browserName: 'chromium' } }],
});
