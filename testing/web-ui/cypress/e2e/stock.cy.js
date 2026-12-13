// Web UI Testing: halaman Stok
// TC-WEB-STOCK-001, 002, 004, 005.
// Locator: #stock-outlet, #stock-status,
// #move-outlet, #move-type, #move-product, #move-qty.
// Halaman auto-refresh tiap 15 detik.

import { guard, decimal, RUN_ID } from '../support/commands';

const rows = () => cy.get('table tbody tr');

function openMovementForm() {
  cy.contains('button', 'Catat pergerakan').click();
}

function selectTestProduct(product) {
  const productId = String(product.id);

  cy.get('#move-product option').then(($options) => {
    const availableIds = [...$options].map((option) => option.value);

    expect(
      availableIds,
      `produk ${product.name} (ID ${productId}) tersedia di dropdown`
    ).to.include(productId);
  });

  cy.get('#move-product').select(productId);
}

// Nama produk dibuat berawalan angka agar lebih mungkin
// muncul dalam daftar produk yang dibatasi 100 pilihan.
function movementProductName() {
  return `000-AQA-${RUN_ID}-stock-${Date.now()}`;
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
        cy.get('#stock-outlet').select(String(outlet.id));

        cy.wait('@stocks').then(({ response }) => {
          expect(response.statusCode).to.eq(200);

          const data = response.body.data;

          expect(data.length).to.be.greaterThan(0);

          expect(
            data.every((r) => r.outlet.code === outlet.code),
            'hanya baris outlet terpilih'
          ).to.eq(true);

          rows()
            .first()
            .should('contain', data[0].product.name)
            .and('contain', decimal(data[0].quantity));
        });
      });
    });
  });

  it('[TC-WEB-STOCK-002] stok masuk tersimpan dan saldo bertambah sesuai jumlah', () => {
    cy.outlets().then((outlets) => {
      const outlet = outlets[0];

      cy.createProduct({
        testName: movementProductName(),
        stock: 10,
        min_stock: 3,
      }).then((product) => {
        cy.visit(
          `/stock?outlet_id=${outlet.id}&search=${encodeURIComponent(product.name)}`
        );

        openMovementForm();

        cy.get('#move-outlet').select(String(outlet.id));
        cy.get('#move-type').select('in');
        selectTestProduct(product);

        cy.get('#move-qty').clear().type('7');

        cy.intercept('POST', '**/api/v1/stocks/movements').as('move');

        cy.get('form').contains('button', 'Simpan').click();

        cy.wait('@move').then(({ response }) => {
          expect(response.statusCode).to.be.oneOf([200, 201, 302]);
        });

        cy.apiAdmin('GET', '/stocks', null, {
          outlet_id: outlet.id,
          search: product.name,
        }).then((res) => {
          expect(res.status).to.eq(200);
          expect(res.body.data).to.have.length.greaterThan(0);
          expect(Number(res.body.data[0].quantity)).to.eq(17);
        });

        cy.contains('table tbody tr', product.name)
          .should('contain', decimal(17));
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
        const outlet = outlets[0];

        cy.createProduct({
          stock,
          min_stock: minimum,
        }).then((product) => {
          cy.visit(
            `/stock?status=low&outlet_id=${outlet.id}&search=${encodeURIComponent(product.name)}`
          );

          if (shown) {
            cy.contains('table tbody tr', product.name)
              .should('contain', badge);
          } else {
            cy.contains('Tidak ada baris stok untuk filter ini.')
              .should('be.visible');
          }
        });
      });
    });
  });

  it('[TC-WEB-STOCK-005] jumlah tidak valid ditolak dan saldo tidak berubah', () => {
    cy.outlets().then((outlets) => {
      const outlet = outlets[0];

      cy.createProduct({
        testName: movementProductName(),
        stock: 10,
        min_stock: 3,
      }).then((product) => {
        cy.visit(
          `/stock?outlet_id=${outlet.id}&search=${encodeURIComponent(product.name)}`
        );

        openMovementForm();

        cy.get('#move-outlet').select(String(outlet.id));
        cy.get('#move-type').select('in');
        selectTestProduct(product);

        cy.intercept('POST', '**/api/v1/stocks/movements').as('move');

        // Jumlah negatif harus ditolak oleh validasi browser.
        cy.get('#move-qty').clear().type('-1');

        cy.get('form').contains('button', 'Simpan').click();

        cy.get('#move-qty').then(($el) => {
          expect($el[0].validity.valid, '-1 tidak valid').to.eq(false);
        });

        // Tidak boleh ada request ketika validasi browser gagal.
        cy.get('@move.all').should('have.length', 0);

        // Jumlah kosong harus ditolak server.
        cy.get('#move-qty').clear();

        cy.get('form').contains('button', 'Simpan').click();

        cy.wait('@move').then(({ response }) => {
          expect(response.statusCode).to.eq(422);
        });

        cy.contains('The quantity field is required.')
          .should('be.visible');

        // Saldo produk harus tetap sama.
        cy.apiAdmin('GET', '/stocks', null, {
          outlet_id: outlet.id,
          search: product.name,
        }).then((res) => {
          expect(res.status).to.eq(200);
          expect(res.body.data).to.have.length.greaterThan(0);
          expect(Number(res.body.data[0].quantity)).to.eq(10);
        });

        // Tidak boleh ada pergerakan stok masuk/keluar yang tidak valid.
        cy.apiAdmin('GET', '/stocks/movements', null, {
          outlet_id: outlet.id,
          product_id: product.id,
        }).then((res) => {
          expect(res.status).to.eq(200);

          const movements = res.body.data;

          expect(
            movements.every(
              (movement) =>
                Number(movement.quantity) > 0 &&
                movement.type === 'adjustment'
            )
          ).to.eq(true);
        });
      });
    });
  });
});
