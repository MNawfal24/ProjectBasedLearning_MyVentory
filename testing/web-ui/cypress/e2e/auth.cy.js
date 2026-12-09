// Web UI Testing: autentikasi dashboard (TC-WEB-AUTH-001..004). Locator: #email, #password, tombol 'Masuk', 'Keluar'.
import { guard } from '../support/commands';

describe('Autentikasi Web', () => {
  beforeEach(function () {
    guard(this);
  });

  it('[TC-WEB-AUTH-001] login admin valid membuka dashboard dan membentuk sesi', () => {
    cy.loginViaUi(Cypress.env('adminEmail'), Cypress.env('adminPassword'));
    cy.location('pathname').should('eq', '/dashboard');
    cy.get('aside nav[aria-label="Main"]').should('contain', 'Overview');
    cy.contains(Cypress.env('adminEmail')).should('be.visible');
    cy.request('/api/v1/auth/me').its('status').should('eq', 200);
  });

  it('[TC-WEB-AUTH-002] kata sandi salah ditolak dengan pesan dan halaman terlindungi tetap tertutup', () => {
    cy.loginViaUi(Cypress.env('adminEmail'), `salah-${Date.now()}`);
    cy.contains('Email atau password salah.').should('be.visible');
    cy.location('pathname').should('eq', '/login');
    cy.visit('/dashboard');
    cy.location('pathname').should('eq', '/login');
    cy.request({ url: '/api/v1/auth/me', failOnStatusCode: false }).its('status').should('eq', 401);
  });

  it('[TC-WEB-AUTH-003] logout mengakhiri sesi dan dashboard tidak bisa dibuka lagi', () => {
    cy.loginViaUi(Cypress.env('adminEmail'), Cypress.env('adminPassword'));
    cy.location('pathname').should('eq', '/dashboard');
    cy.contains('button', 'Keluar').click();
    cy.location('pathname').should('eq', '/login');
    cy.visit('/dashboard');
    cy.location('pathname').should('eq', '/login');
    cy.request({ url: '/api/v1/auth/me', failOnStatusCode: false }).its('status').should('eq', 401);
  });

  ['/dashboard', '/products', '/stock', '/transactions', '/users'].forEach((path) => {
    it(`[TC-WEB-AUTH-004] ${path} tanpa login dialihkan ke login dan tidak menampilkan data privat`, () => {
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
    cy.contains('label', 'Ingat saya').find('input[type="checkbox"]').should('exist');
    cy.contains('button', 'Masuk').should('be.enabled');
  });
});
