// Web UI Testing: transaksi penjualan (TC-WEB-SALES-001..004).
// Locator: #form-outlet, #form-time, #form-payment, #product-0, #qty-0, tombol 'Catat penjualan' dan 'Simpan transaksi'.
// Waktu transaksi diisi pada tanggal data terakhir agar jendela dashboard tidak bergeser.
import { guard, rupiah, decimal, addCleanup } from '../support/commands';

function findSale(productName, outletId, day) {
  return cy
    .apiAdmin('GET', '/transactions', null, { outlet_id: outletId, from: day, to: day, per_page: 100 })
    .then((res) => res.body.data.filter((t) => t.items.some((i) => i.product_name === productName)));
}

function fillSale({ outletCode, day, productName, quantity }) {
  cy.contains('button', 'Catat penjualan').click();
  cy.get('#form-outlet').select(outletCode);
  cy.get('#form-time').clear().type(`${day}T12:00`);
  cy.get('#product-0').select(productName);
  cy.get('#qty-0').clear();
  if (quantity !== null) cy.get('#qty-0').type(String(quantity));
}

describe('Transaksi penjualan', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
    cy.loginAsAdmin();
  });

  it('[TC-WEB-SALES-001] penjualan valid tercatat dan muncul pada daftar transaksi', () => {
    cy.outlets().then((outlets) => cy.lastDataDate().then((day) => {
      cy.createProduct({ sell_price: 10000, stock: 30 }).then((product) => {
        cy.visit(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
        fillSale({ outletCode: outlets[0].code, day, productName: product.name, quantity: 3 });
        cy.get('form').contains('button', 'Simpan transaksi').click();
        findSale(product.name, outlets[0].id, day).then((sales) => {
          sales.forEach((t) => addCleanup({ method: 'DELETE', path: `/transactions/${t.id}` }));
          expect(sales).to.have.length(1);
          expect(sales[0].net_sales).to.eq(30000);
          expect(sales[0].total_items).to.eq(3);
          cy.contains('table tbody tr', rupiah(sales[0].total_amount)).should('exist');
        });
      });
    }));
  });

  it('[TC-WEB-SALES-002] penjualan mengurangi stok outlet terkait saja', () => {
    cy.outlets().then((outlets) => cy.lastDataDate().then((day) => {
      cy.createProduct({ stock: 30 }).then((product) => {
        cy.visit(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
        fillSale({ outletCode: outlets[0].code, day, productName: product.name, quantity: 4 });
        cy.get('form').contains('button', 'Simpan transaksi').click();
        findSale(product.name, outlets[0].id, day).then((sales) => {
          sales.forEach((t) => addCleanup({ method: 'DELETE', path: `/transactions/${t.id}` }));
          expect(sales).to.have.length(1);
        });
        cy.visit(`/stock?outlet_id=${outlets[0].id}&search=${encodeURIComponent(product.name)}`);
        cy.contains('table tbody tr', product.name).should('contain', decimal(26));
        cy.visit(`/stock?outlet_id=${outlets[1].id}&search=${encodeURIComponent(product.name)}`);
        cy.contains('Tidak ada baris stok untuk filter ini.').should('be.visible');
      });
    }));
  });

  it('[TC-WEB-SALES-003] kuantitas tidak valid ditolak dan tidak ada transaksi parsial', () => {
    cy.outlets().then((outlets) => cy.lastDataDate().then((day) => {
      cy.createProduct({ stock: 10 }).then((product) => {
        cy.intercept('POST', '**/api/v1/transactions').as('create');
        cy.visit(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
        // kuantitas 0: ditolak validasi browser (min=1), tidak ada request
        fillSale({ outletCode: outlets[0].code, day, productName: product.name, quantity: 0 });
        cy.get('form').contains('button', 'Simpan transaksi').click();
        cy.get('#qty-0').then(($el) => expect($el[0].validity.valid, 'qty 0 tidak valid').to.eq(false));
        cy.get('@create.all').should('have.length', 0);
        // kuantitas kosong: ditolak server dengan pesan validasi
        cy.get('#qty-0').clear();
        cy.get('form').contains('button', 'Simpan transaksi').click();
        cy.wait('@create').its('response.statusCode').should('eq', 422);
        findSale(product.name, outlets[0].id, day).then((sales) => {
          sales.forEach((t) => addCleanup({ method: 'DELETE', path: `/transactions/${t.id}` }));
          expect(sales, 'tidak boleh ada transaksi parsial').to.have.length(0);
        });
        cy.apiAdmin('GET', '/stocks', null, { outlet_id: outlets[0].id, search: product.name }).its('body.data.0.quantity').should('eq', 10);
      });
    }));
  });

  it('[TC-WEB-SALES-004] transaksi bertahan setelah reload dan tidak terduplikasi', () => {
    cy.outlets().then((outlets) => cy.lastDataDate().then((day) => {
      cy.createProduct({ sell_price: 15000, stock: 20 }).then((product) => {
        cy.visit(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
        fillSale({ outletCode: outlets[0].code, day, productName: product.name, quantity: 2 });
        cy.get('form').contains('button', 'Simpan transaksi').click();
        findSale(product.name, outlets[0].id, day).then((first) => {
          first.forEach((t) => addCleanup({ method: 'DELETE', path: `/transactions/${t.id}` }));
          expect(first).to.have.length(1);
          cy.reload();
          cy.contains('table tbody tr', rupiah(first[0].total_amount)).should('exist');
          findSale(product.name, outlets[0].id, day).then((again) => {
            expect(again).to.have.length(1);
            expect(again[0].id).to.eq(first[0].id);
          });
        });
      });
    }));
  });
});
