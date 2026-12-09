// Web UI Testing: halaman Akun (TC-WEB-ROLE-001). Locator: #user-name, #user-email, #user-password, #reset-password.
import { guard, qaName, qaEmail, randomPassword, addCleanup } from '../support/commands';

function registerCleanupByEmail(email) {
  cy.apiAdmin('GET', '/users').then((res) => {
    res.body.data.filter((u) => u.email === email).forEach((u) => addCleanup({ method: 'DELETE', path: `/users/${u.id}` }));
  });
}

describe('Akun staf', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
    cy.loginAsAdmin();
  });

  it('[TC-WEB-ROLE-001] admin membuat akun staf yang tersimpan dan dapat dipakai login Mobile', () => {
    const user = { name: qaName('staf'), email: qaEmail(), password: randomPassword() };
    cy.visit('/users');
    cy.contains('button', 'Tambah akun mobile').click();
    cy.get('#user-name').type(user.name);
    cy.get('#user-email').type(user.email);
    cy.get('#user-password').type(user.password, { log: false, parseSpecialCharSequences: false });
    cy.get('form').contains('button', 'Simpan').click();
    cy.contains('table tbody tr', user.email).should('contain', user.name);
    registerCleanupByEmail(user.email);
    cy.apiToken(user.email, user.password, 'mobile').then((res) => {
      expect(res.status).to.eq(200);
      expect(res.body.user.role).to.eq('user');
    });
  });

  it('[AUTO-WEB-USERS-001] validasi: kata sandi 7 karakter dan email ganda ditolak', () => {
    cy.createStaff().then((existing) => {
      cy.intercept('POST', '**/api/v1/users').as('create');
      cy.visit('/users');
      cy.contains('button', 'Tambah akun mobile').click();
      cy.get('#user-name').type(qaName('staf'));
      cy.get('#user-email').type(qaEmail());
      cy.get('#user-password').type('1234567', { log: false });
      cy.get('form').contains('button', 'Simpan').click();
      cy.wait('@create').its('response.statusCode').should('eq', 422);
      cy.contains('The password field must be at least 8 characters.').should('be.visible');
      cy.get('#user-email').clear().type(existing.email);
      cy.get('#user-password').clear().type(randomPassword(), { log: false, parseSpecialCharSequences: false });
      cy.get('form').contains('button', 'Simpan').click();
      cy.wait('@create').its('response.statusCode').should('eq', 422);
      cy.contains('The email has already been taken.').should('be.visible');
    });
  });

  it('[AUTO-WEB-USERS-002] reset kata sandi: sandi lama gagal dan sandi baru berhasil di Mobile', () => {
    cy.createStaff().then((staff) => {
      const next = randomPassword();
      cy.visit('/users');
      cy.contains('table tbody tr', staff.email).within(() => cy.contains('button', 'Ubah sandi').click());
      cy.get('#reset-password').type(next, { log: false, parseSpecialCharSequences: false });
      cy.get('form').contains('button', 'Simpan').click();
      cy.get('#reset-password').should('not.exist');
      cy.apiToken(staff.email, staff.password, 'mobile').its('status').should('eq', 422);
      cy.apiToken(staff.email, next, 'mobile').its('status').should('eq', 200);
    });
  });
});
