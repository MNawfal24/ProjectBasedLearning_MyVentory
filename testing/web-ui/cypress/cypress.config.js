// Konfigurasi Cypress MyVentory.
const fs = require('fs');
const path = require('path');

require('dotenv').config({
  path: path.resolve(__dirname, '../../.env.e2e'),
});

const { defineConfig } = require('cypress');

const reports = path.resolve(__dirname, '../../reports');
const rawDir = path.join(reports, 'raw');
const evidence = path.join(reports, 'evidence', 'cypress');
fs.mkdirSync(rawDir, { recursive: true });

module.exports = defineConfig({
  // Environment rahasia: dibaca melalui cy.env().
  env: {
    adminEmail: process.env.E2E_ADMIN_EMAIL || '',
    adminPassword: process.env.E2E_ADMIN_PASSWORD || '',
    staffEmail: process.env.E2E_STAFF_EMAIL || '',
    staffPassword: process.env.E2E_STAFF_PASSWORD || '',
  },

  // Konfigurasi publik: dibaca melalui Cypress.expose().
  expose: {
    backendUrl: process.env.BACKEND_URL || 'http://localhost:18080/api/v1',
    allowDestructive: process.env.E2E_ALLOW_DESTRUCTIVE || '0',
    allowedHosts: process.env.E2E_ALLOWED_HOSTS || 'localhost,127.0.0.1',
  },

  e2e: {
    baseUrl: process.env.WEB_URL || 'http://localhost:18080',
    specPattern: 'e2e/**/*.cy.js',
    supportFile: 'support/e2e.js',
    fixturesFolder: 'fixtures',
    viewportWidth: 1440,
    viewportHeight: 900,
    defaultCommandTimeout: 10000,
    video: true,
    videosFolder: path.join(evidence, 'videos'),
    screenshotsFolder: path.join(evidence, 'screenshots'),
    trashAssetsBeforeRuns: true,
    retries: { runMode: 0, openMode: 0 },

    reporter: 'junit',
    reporterOptions: {
      mochaFile: path.join(rawDir, 'cypress-[hash].xml'),
      toConsole: false,
    },

    setupNodeEvents(on) {
      on('task', {
        logBlocked({ tags, reason }) {
          fs.mkdirSync(rawDir, { recursive: true });
          const file = path.join(rawDir, 'cypress-blocked.json');
          const current = fs.existsSync(file)
            ? JSON.parse(fs.readFileSync(file, 'utf8'))
            : [];

          current.push({ tags, reason });
          fs.writeFileSync(file, JSON.stringify(current, null, 2));
          return null;
        },
      });
    },
  },
});
