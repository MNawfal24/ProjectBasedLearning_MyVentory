// Web UI Testing: halaman Stok (TC-WEB-STOCK-001, 002, 004, 005).
// Locator: #stock-outlet, #stock-status, #move-outlet/#move-type/#move-product/#move-qty. Halaman auto-refresh tiap 15 dtk.
import { guard, decimal } from '../support/commands';

const rows = () => cy.get('table tbody tr');

function openMovementForm() {
  cy.contains('button', 'Catat pergerakan').click();
}

describe('Stok', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
    cy.loginAsAdmin();
  });

  it('[TC-WEB-STOCK-001] saldo tampil per outlet-produk dan tidak tercampur antar outlet', () => {
    cy.outlets().then((outlets) => {
      cy.intercept('GET', '**/api/v1/stocks?*').as('stocks');
      cy.visit('/stock');
      cy.wait('@stocks');
      outlets.slice(0, 2).forEach((outlet) => {
        cy.get('#stock-outlet').select(outlet.code);
        cy.wait('@stocks').then(({ response }) => {
          const data = response.body.data;
          expect(data.length).to.be.greaterThan(0);
          expect(data.every((r) => r.outlet.code === outlet.code), 'hanya baris outlet terpilih').to.eq(true);
          rows().first().should('contain', data[0].product.name).and('contain', decimal(data[0].quantity));
        });
      });
    });
  });

  it('[TC-WEB-STOCK-002] stok masuk tersimpan dan saldo bertambah sesuai jumlah', () => {
    cy.outlets().then((outlets) => {
      cy.createProduct({ stock: 10, min_stock: 3 }).then((product) => {
        cy.visit(`/stock?outlet_id=${outlets[0].id}&search=${encodeURIComponent(product.name)}`);
        openMovementForm();
        cy.get('#move-outlet').select(outlets[0].code);
        cy.get('#move-type').select('Stok masuk');
        cy.get('#move-product').select(product.name);
        cy.get('#move-qty').clear().type('7');
        cy.get('form').contains('button', 'Simpan').click();
        rows().contains('tr', product.name).should('contain', decimal(17));
        cy.apiAdmin('GET', '/stocks', null, { outlet_id: outlets[0].id, search: product.name }).its('body.data.0.quantity').should('eq', 17);
      });
    });
  });

  [
    ['saldo di bawah minimum', 3, 5, 'Menipis', true],
    ['saldo sama dengan minimum', 5, 5, 'Menipis', true],
    ['saldo di atas minimum', 6, 5, null, false],
  ].forEach(([label, stock, minimum, badge, shown]) => {
    it(`[TC-WEB-STOCK-004] ${label} ${shown ? 'ditandai menipis' : 'tidak masuk daftar menipis'}`, () => {
      cy.outlets().then((outlets) => {
        cy.createProduct({ stock, min_stock: minimum }).then((product) => {
          cy.visit(`/stock?status=low&outlet_id=${outlets[0].id}&search=${encodeURIComponent(product.name)}`);
          if (shown) {
            rows().contains('tr', product.name).should('contain', badge);
          } else {
            cy.contains('Tidak ada baris stok untuk filter ini.').should('be.visible');
          }
        });
      });
    });
  });

  it('[TC-WEB-STOCK-005] jumlah tidak valid ditolak dan saldo tidak berubah', () => {
    cy.outlets().then((outlets) => {
      cy.createProduct({ stock: 10, min_stock: 3 }).then((product) => {
        cy.intercept('POST', '**/api/v1/stocks/movements').as('move');
        cy.visit(`/stock?outlet_id=${outlets[0].id}&search=${encodeURIComponent(product.name)}`);
        openMovementForm();
        cy.get('#move-outlet').select(outlets[0].code);
        cy.get('#move-product').select(product.name);
        // -1: ditolak oleh validasi browser (min=0), tidak ada request ke server
        cy.get('#move-qty').clear().type('-1');
        cy.get('form').contains('button', 'Simpan').click();
        cy.get('#move-qty').then(($el) => expect($el[0].validity.valid, '-1 tidak valid').to.eq(false));
        cy.get('@move.all').should('have.length', 0);
        // teks non-numerik tidak dapat diketik pada input angka; kosong ditolak server
        cy.get('#move-qty').clear().type('abc');
        cy.get('form').contains('button', 'Simpan').click();
        cy.wait('@move').its('response.statusCode').should('eq', 422);
        cy.contains('The quantity field is required.').should('be.visible');
        cy.apiAdmin('GET', '/stocks', null, { outlet_id: outlets[0].id, search: product.name }).its('body.data.0.quantity').should('eq', 10);
        cy.apiAdmin('GET', '/stocks/movements', null, { outlet_id: outlets[0].id, product_id: product.id })
          .its('body.data').then((moves) => expect(moves.every((m) => m.quantity > 0 && m.type === 'adjustment')).to.eq(true));
      });
    });
  });
});
