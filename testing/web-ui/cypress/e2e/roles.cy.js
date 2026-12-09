// Web UI Testing: batas peran admin vs staf (TC-WEB-ROLE-002, TC-WEB-ROLE-004). Pemeriksaan server di api/backend-api.
import { guard } from '../support/commands';

describe('Peran dan hak akses', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
  });

  it('[TC-WEB-ROLE-002] registrasi publik tidak tersedia di UI maupun API', () => {
    cy.visit('/register', { failOnStatusCode: false });
    cy.get('input[name="name"]').should('not.exist');
    cy.get('input[name="password_confirmation"]').should('not.exist');
    ['/auth/register', '/register'].forEach((path) => {
      cy.apiWith(null, 'POST', path, { name: 'x', email: 'publik@myventory.test', password: 'Abcd1234' }).then((res) => {
        expect([401, 403, 404, 405], `POST ${path}`).to.include(res.status);
      });
    });
  });

  it('[TC-WEB-ROLE-004] staf tidak bisa membuka dashboard web dan server menolak fungsi admin via URL langsung', () => {
    cy.createStaff().then((staff) => {
      // 1) Dashboard web hanya untuk admin: login staf ditolak
      cy.loginViaUi(staff.email, staff.password);
      cy.contains('hanya untuk aplikasi mobile').should('be.visible');
      cy.location('pathname').should('eq', '/login');
      cy.visit('/users');
      cy.location('pathname').should('eq', '/login');
      // 2) Token mobile staf memanggil fungsi admin langsung: ditolak 403
      cy.apiToken(staff.email, staff.password, 'mobile').then((login) => {
        expect(login.status).to.eq(200);
        const token = login.body.token;
        cy.apiWith(token, 'GET', '/users').its('status').should('eq', 403);
        cy.apiWith(token, 'POST', '/users', { name: 'x', email: 'x@myventory.test', password: 'Abcd1234' }).its('status').should('eq', 403);
        cy.apiWith(token, 'POST', '/products', { name: 'x', unit: 'pcs', sell_price: 1 }).its('status').should('eq', 403);
        cy.apiWith(token, 'POST', '/transactions', { outlet_id: 1, payment_method: 'Cash', items: [{ product_id: 1, quantity: 1 }] })
          .its('status').should('eq', 403);
      });
    });
  });

  it('[AUTO-WEB-ROLE-001] halaman Notifikasi hanya untuk admin dan admin melihat menu Akun', () => {
    cy.loginAsAdmin();
    cy.visit('/dashboard');
    cy.get('aside nav[aria-label="Main"]').within(() => {
      cy.contains('Akun').should('be.visible');
      cy.contains('Notifikasi').should('be.visible');
    });
  });
});
