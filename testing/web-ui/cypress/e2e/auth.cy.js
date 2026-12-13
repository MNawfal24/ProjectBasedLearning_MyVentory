// Web UI Testing: autentikasi dashboard (TC-WEB-AUTH-001..004).
// Locator mengikuti implementasi Vue: #email, #password, tombol "Masuk" dan "Keluar".

import { guard } from '../support/commands';

const expectUnauthenticatedApi = () => {
  cy.request({
    url: '/api/v1/auth/me',
    failOnStatusCode: false,
    log: false,
  }).its('status').should('eq', 401);
};

describe('Autentikasi Web', () => {
  beforeEach(function () {
    // Isolasi sesi browser agar hasil tes tidak bergantung pada tes sebelumnya.
    cy.clearCookies();
    cy.clearLocalStorage();
    return guard(this);
  });

  it('[TC-WEB-AUTH-001] login admin valid membuka dashboard dan membentuk sesi', () => {
    cy.env(['adminEmail', 'adminPassword']).then(
      ({ adminEmail, adminPassword }) => {
        cy.loginViaUi(adminEmail, adminPassword);
      }
    );

    cy.location('pathname').should('eq', '/dashboard');
    cy.get('aside nav[aria-label="Main"]').should('contain', 'Overview');

    cy.env(['adminEmail']).then(({ adminEmail }) => {
      cy.contains(adminEmail).should('be.visible');
    });

    cy.request('/api/v1/auth/me')
      .its('status')
      .should('eq', 200);
  });

  it('[TC-WEB-AUTH-002] kata sandi salah ditolak dengan pesan dan halaman terlindungi tetap tertutup', () => {
    cy.env(['adminEmail']).then(({ adminEmail }) => {
      cy.loginViaUi(adminEmail, `salah-${Date.now()}`);
    });

    // Form Vue menampilkan pesan validasi dari errors.email.
    cy.contains('Email atau password salah.').should('be.visible');
    cy.location('pathname').should('eq', '/login');
    expectUnauthenticatedApi();

    // Verifikasi UI route guard secara terpisah dari autentikasi API.
    cy.visit('/dashboard');
    cy.location('pathname').should('eq', '/login');
  });

  it('[TC-WEB-AUTH-003] logout mengakhiri sesi dan dashboard tidak bisa dibuka lagi', () => {
    cy.env(['adminEmail', 'adminPassword']).then(
      ({ adminEmail, adminPassword }) => {
        cy.loginViaUi(adminEmail, adminPassword);
      }
    );

    cy.location('pathname').should('eq', '/dashboard');
    cy.contains('button', 'Keluar').should('be.visible').click();

    cy.location('pathname').should('eq', '/login');
    expectUnauthenticatedApi();

    // Pengujian akses ulang tetap dipertahankan; tidak diubah menjadi API-only.
    cy.visit('/dashboard');
    cy.location('pathname').should('eq', '/login');
  });

  [
    '/dashboard',
    '/products',
    '/stock',
    '/transactions',
    '/users',
  ].forEach((path) => {
    it(`[TC-WEB-AUTH-004] ${path} tanpa login dialihkan ke login dan tidak menampilkan data privat`, () => {
      expectUnauthenticatedApi();

      cy.visit(path);
      cy.location('pathname').should('eq', '/login');
      cy.contains('Penjualan bersih').should('not.exist');
      cy.get('table').should('not.exist');
    });
  });

  it('[AUTO-WEB-AUTH-001] halaman login memuat field dan tautan yang dibutuhkan', () => {
    cy.visit('/login');

    cy.get('#email').should('have.attr', 'type', 'email');
    cy.get('#password').should('have.attr', 'type', 'password');
    cy.contains('label', 'Ingat saya')
      .find('input[type="checkbox"]')
      .should('exist');
    cy.contains('button', 'Masuk').should('be.enabled');
  });
});
