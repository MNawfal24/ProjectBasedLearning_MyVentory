// Konfigurasi Cypress MyVentory. Kredensial dibaca dari environment (testing/.env.e2e), tidak ada di source code.
const fs = require('fs');
const path = require('path');
require('dotenv').config({ path: path.resolve(__dirname, '../../.env.e2e') });

const { defineConfig } = require('cypress');

const reports = path.resolve(__dirname, '../../reports');
const rawDir = path.join(reports, 'raw');
const evidence = path.join(reports, 'evidence', 'cypress');

module.exports = defineConfig({
  e2e: {
    baseUrl: process.env.WEB_URL || 'http://localhost:18080',
    specPattern: 'e2e/**/*.cy.js',
    supportFile: 'support/e2e.js',
    fixturesFolder: 'fixtures',
    // Layout dashboard memakai breakpoint lg: sidebar dan search baru tampil pada lebar >= 1024.
    viewportWidth: 1440,
    viewportHeight: 900,
    defaultCommandTimeout: 10000,
    video: true,
    videosFolder: path.join(evidence, 'videos'),
    screenshotsFolder: path.join(evidence, 'screenshots'),
    trashAssetsBeforeRuns: true,
    retries: { runMode: 0, openMode: 0 }, // tidak ada retry: kegagalan tidak boleh tersembunyi
    reporter: 'junit',
    reporterOptions: {
      mochaFile: path.join(rawDir, 'cypress-[hash].xml'),
      toConsole: false,
    },
    env: {
      adminEmail: process.env.E2E_ADMIN_EMAIL || '',
      adminPassword: process.env.E2E_ADMIN_PASSWORD || '',
      staffEmail: process.env.E2E_STAFF_EMAIL || '',
      staffPassword: process.env.E2E_STAFF_PASSWORD || '',
      backendUrl: process.env.BACKEND_URL || 'http://localhost:18080/api/v1',
      allowDestructive: process.env.E2E_ALLOW_DESTRUCTIVE || '0',
      allowedHosts: process.env.E2E_ALLOWED_HOSTS || 'localhost,127.0.0.1',
    },
    setupNodeEvents(on) {
      on('task', {
        // Mencatat tes yang BLOCKED (bukan PASS/FAIL) agar penggabung laporan dapat membedakannya dari SKIPPED.
        logBlocked({ tags, reason }) {
          fs.mkdirSync(rawDir, { recursive: true });
          const file = path.join(rawDir, 'cypress-blocked.json');
          const current = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : [];
          current.push({ tags, reason });
          fs.writeFileSync(file, JSON.stringify(current, null, 2));
          return null;
        },
      });
    },
  },
});
