// Web UI Testing: halaman Produk (TC-WEB-PROD-001..005). Locator: #product-search, #product-name/sku/category/unit/price.
import { guard, rupiah, qaName, addCleanup } from '../support/commands';

const rows = () => cy.get('table tbody tr');

function cleanupByName(name) {
  cy.apiAdmin('GET', '/products', null, { search: name, per_page: 100 }).then((res) => {
    res.body.data.forEach((p) => addCleanup({ method: 'DELETE', path: `/products/${p.id}` }));
  });
}

describe('Produk', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
    cy.loginAsAdmin();
  });

  it('[TC-WEB-PROD-001] daftar produk tampil dan sesuai data backend', () => {
    cy.intercept('GET', '**/api/v1/products*').as('products');
    cy.visit('/products');
    cy.wait('@products').then(({ response }) => {
      expect(response.statusCode).to.eq(200);
      const first = response.body.data[0];
      rows().should('have.length.greaterThan', 0);
      rows().first().should('contain', first.name).and('contain', rupiah(first.sell_price));
    });
  });

  it('[TC-WEB-PROD-002] pencarian menemukan produk dan menampilkan empty state bila tidak cocok', () => {
    cy.createProduct({ name: qaName('cari') }).then((product) => {
      cy.visit('/products');
      cy.get('#product-search').type(product.name);
      rows().should('have.length', 1).first().should('contain', product.name);
      cy.get('#product-search').clear().type('zzzx-tidak-ada-qqqqqq');
      cy.contains('Tidak ada produk yang cocok. Ubah kata kunci atau tambah produk baru.').should('be.visible');
      cy.contains('button', 'Hapus pencarian').click();
      rows().should('have.length.greaterThan', 0);
    });
  });

  it('[TC-WEB-PROD-003] tambah produk valid tersimpan dan muncul di katalog', () => {
    const name = qaName('baru');
    cy.visit('/products');
    cy.contains('button', 'Tambah produk').click();
    cy.get('#product-name').type(name);
    cy.get('#product-sku').type(name.slice(-20));
    cy.get('#product-category').type('QA');
    cy.get('#product-unit').clear().type('cup');
    cy.get('#product-price').clear().type('18000');
    cy.get('form').contains('button', 'Tambah produk').click();
    cy.get('#product-search').type(name);
    rows().should('have.length', 1).first().should('contain', name).and('contain', 'cup').and('contain', rupiah(18000));
    cleanupByName(name);
  });

  it('[TC-WEB-PROD-004] ubah produk tersimpan dan tetap tampil setelah reload', () => {
    cy.createProduct({ name: qaName('ubah'), sell_price: 10000 }).then((product) => {
      cy.visit(`/products?search=${encodeURIComponent(product.name)}`);
      rows().contains('tr', product.name).within(() => cy.contains('button', 'Ubah').click());
      cy.get('#product-price').clear().type('25500');
      cy.get('form').contains('button', 'Simpan perubahan').click();
      cy.reload();
      rows().contains('tr', product.name).should('contain', rupiah(25500));
    });
  });

  it('[TC-WEB-PROD-005] produk dapat dihapus dari UI atau ditolak dengan pesan yang jelas', () => {
    // CR-06: halaman Produk hanya menyediakan 'Tambah produk' dan 'Ubah'. Tidak ada kontrol hapus di UI,
    // meskipun API DELETE /products/{id} ada (diuji di api/backend-api/test_products_api.py).
    cy.createProduct({ name: qaName('hapus') }).then((product) => {
      cy.visit(`/products?search=${encodeURIComponent(product.name)}`);
      rows().contains('tr', product.name).within(() => {
        cy.contains('button, a', /hapus|delete/i, { timeout: 2000 }).should('exist');
      });
    });
  });

  it('[AUTO-WEB-PROD-001] validasi form: nama kosong ditolak server dan harga negatif ditolak browser', () => {
    cy.intercept('POST', '**/api/v1/products').as('create');
    cy.visit('/products');
    cy.contains('button', 'Tambah produk').click();
    cy.get('#product-price').clear().type('1000');
    cy.get('form').contains('button', 'Tambah produk').click();
    cy.wait('@create').its('response.statusCode').should('eq', 422);
    cy.contains('The name field is required.').should('be.visible');
    cy.get('#product-name').type(qaName('valid'));
    cy.get('#product-price').clear().type('-1');
    cy.get('form').contains('button', 'Tambah produk').click();
    cy.get('#product-price').then(($el) => expect($el[0].validity.valid, 'harga -1 tidak valid').to.eq(false));
  });
});
