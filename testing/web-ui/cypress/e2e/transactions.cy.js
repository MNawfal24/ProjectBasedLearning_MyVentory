import {
  guard,
  rupiah,
  decimal,
  addCleanup,
} from '../support/commands';

// Menggunakan tanggal UTC hari ini agar tanggal transaksi dan created_at
// tidak berbeda seperti ketika menggunakan tanggal data historis.
function todayDate() {
  return new Date().toISOString().slice(0, 10);
}

// Mengambil transaksi tanpa filter tanggal dari API.
// Penyaringan tanggal bisnis dilakukan di sisi test.
function findSale(productName, outletId, day) {
  return cy.apiAdmin(
    'GET',
    '/transactions',
    null,
    {
      outlet_id: outletId,
      per_page: 100,
    }
  ).then((res) => {
    expect(res.status).to.eq(200);

    const transactions = res.body.data || [];

    return transactions.filter((transaction) =>
      transaction.business_date === day &&
      Number(transaction.outlet_id) === Number(outletId) &&
      (transaction.items || []).some(
        (item) => item.product_name === productName
      )
    );
  });
}

// Mengisi form transaksi.
function fillSale({ outletCode, day, productName, quantity }) {
  cy.contains('button', 'Catat penjualan').click();

  cy.get('#form-outlet').select(outletCode);

  cy.get('#form-time')
    .clear()
    .type(`${day}T12:00`);

  cy.get('#product-0').select(productName);

  cy.get('#qty-0').clear();

  if (quantity !== null) {
    cy.get('#qty-0').type(String(quantity));
  }
}

// Submit transaksi dan memastikan server memberikan HTTP 200/201.
function submitSale() {
  cy.intercept('POST', '**/api/v1/transactions').as('createSale');

  cy.get('form')
    .contains('button', 'Simpan transaksi')
    .click();

  return cy.wait('@createSale').then(({ response }) => {
    expect(response, 'respons penyimpanan transaksi').to.exist;
    expect([200, 201]).to.include(response.statusCode);

    expect(response.body.data, 'data transaksi tersimpan').to.exist;
    expect(response.body.data.id, 'ID transaksi').to.exist;

    cy.log(`POST status: ${response.statusCode}`);
    cy.log(`Transaction ID: ${response.body.data.id}`);
    cy.log(`Business date: ${response.body.data.business_date}`);
    cy.log(`Created at: ${response.body.data.created_at}`);

    return cy.wrap(response.body.data, { log: false });
  });
}

describe('Transaksi penjualan', () => {
  beforeEach(function () {
    guard(this, { destructive: true });
    cy.loginAsAdmin();
  });

  // TC-WEB-SALES-001
  it('[TC-WEB-SALES-001] penjualan valid tercatat dan muncul pada daftar transaksi', () => {
    cy.outlets().then((outlets) => {
      const day = todayDate();

      cy.createProduct({
        sell_price: 10000,
        stock: 30,
      }).then((product) => {
        cy.visit(
          `/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`
        );

        fillSale({
          outletCode: outlets[0].code,
          day,
          productName: product.name,
          quantity: 3,
        });

        submitSale().then((created) => {
          const transactionId = created.id;

          expect(created.business_date).to.eq(day);
          expect(Number(created.outlet_id)).to.eq(Number(outlets[0].id));

          // Pastikan transaksi dapat ditemukan melalui daftar API.
          findSale(
            product.name,
            outlets[0].id,
            day
          ).then((sales) => {
            expect(
              sales.some((transaction) => transaction.id === transactionId),
              'transaksi baru ditemukan pada daftar'
            ).to.eq(true);
          });

          // Pastikan detail transaksi tersimpan.
          cy.apiAdmin(
            'GET',
            `/transactions/${transactionId}`
          ).then((detail) => {
            expect(detail.status).to.eq(200);
            expect(detail.body.data.id).to.eq(transactionId);
            expect(detail.body.data.items[0].product_name)
              .to.eq(product.name);
            expect(detail.body.data.items[0].quantity).to.eq(3);
          });

          // Pastikan transaksi muncul pada halaman setelah reload.
          cy.reload();

          cy.contains(
            'table tbody tr',
            product.name
          ).should('be.visible');
        });
      });
    });
  });

  // TC-WEB-SALES-002
  it('[TC-WEB-SALES-002] penjualan mengurangi stok outlet terkait saja', () => {
    cy.outlets().then((outlets) => {
      const day = todayDate();

      cy.createProduct({
        stock: 30,
      }).then((product) => {
        cy.visit(
          `/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`
        );

        fillSale({
          outletCode: outlets[0].code,
          day,
          productName: product.name,
          quantity: 4,
        });

        submitSale().then((created) => {
          const transactionId = created.id;

          // Daftarkan cleanup berdasarkan ID langsung dari respons POST.
          addCleanup({
            method: 'DELETE',
            path: `/transactions/${transactionId}`,
          });

          expect(created.items[0].quantity).to.eq(4);
          expect(Number(created.outlet_id)).to.eq(Number(outlets[0].id));

          // Pastikan transaksi benar-benar tercatat.
          findSale(
            product.name,
            outlets[0].id,
            day
          ).then((sales) => {
            expect(
              sales.some((transaction) => transaction.id === transactionId)
            ).to.eq(true);
          });

          // Stok outlet pertama harus berkurang dari 30 menjadi 26.
          cy.visit(
            `/stock?outlet_id=${outlets[0].id}&search=${encodeURIComponent(product.name)}`
          );

          cy.contains(
            'table tbody tr',
            product.name
          ).should('contain', decimal(26));

          // Produk tidak boleh muncul pada stok outlet kedua.
          cy.visit(
            `/stock?outlet_id=${outlets[1].id}&search=${encodeURIComponent(product.name)}`
          );

          cy.contains(
            'Tidak ada baris stok untuk filter ini.'
          ).should('be.visible');
        });
      });
    });
  });

  // TC-WEB-SALES-003
  it('[TC-WEB-SALES-003] kuantitas tidak valid ditolak dan tidak ada transaksi parsial', () => {
    cy.outlets().then((outlets) => {
      const day = todayDate();

      cy.createProduct({
        stock: 10,
      }).then((product) => {
        cy.intercept(
          'POST',
          '**/api/v1/transactions'
        ).as('create');

        cy.visit(
          `/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`
        );

        // Kuantitas 0 harus ditolak oleh validasi browser.
        fillSale({
          outletCode: outlets[0].code,
          day,
          productName: product.name,
          quantity: 0,
        });

        cy.get('form')
          .contains('button', 'Simpan transaksi')
          .click();

        cy.get('#qty-0').then(($el) => {
          expect(
            $el[0].validity.valid,
            'kuantitas 0 tidak valid'
          ).to.eq(false);
        });

        cy.get('@create.all').should('have.length', 0);

        // Kuantitas kosong harus ditolak oleh server.
        cy.get('#qty-0').clear();

        cy.get('form')
          .contains('button', 'Simpan transaksi')
          .click();

        cy.wait('@create').then(({ response }) => {
          expect(response).to.exist;
          expect(response.statusCode).to.eq(422);
        });

        // Tidak boleh ada transaksi parsial.
        findSale(
          product.name,
          outlets[0].id,
          day
        ).then((sales) => {
          expect(sales).to.have.length(0);
        });

        // Stok harus tetap 10.
        cy.apiAdmin(
          'GET',
          '/stocks',
          null,
          {
            outlet_id: outlets[0].id,
            search: product.name,
          }
        ).then((res) => {
          expect(res.status).to.eq(200);
          expect(res.body.data[0].quantity).to.eq(10);
        });
      });
    });
  });

  // TC-WEB-SALES-004
  it('[TC-WEB-SALES-004] transaksi bertahan setelah reload dan tidak terduplikasi', () => {
    cy.outlets().then((outlets) => {
      const day = todayDate();

      cy.createProduct({
        sell_price: 15000,
        stock: 20,
      }).then((product) => {
        cy.visit(
          `/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`
        );

        fillSale({
          outletCode: outlets[0].code,
          day,
          productName: product.name,
          quantity: 2,
        });

        submitSale().then((created) => {
          const transactionId = created.id;

          addCleanup({
            method: 'DELETE',
            path: `/transactions/${transactionId}`,
          });

          // Pastikan transaksi tercatat satu kali.
          findSale(
            product.name,
            outlets[0].id,
            day
          ).then((first) => {
            expect(first).to.have.length(1);
            expect(first[0].id).to.eq(transactionId);

            // Reload halaman.
            cy.reload();

            // Transaksi harus tetap terlihat setelah reload.
            cy.contains(
              'table tbody tr',
              product.name
            ).should('be.visible');

            // Pastikan ID tetap sama dan tidak ada duplikasi.
            findSale(
              product.name,
              outlets[0].id,
              day
            ).then((again) => {
              expect(again).to.have.length(1);
              expect(again[0].id).to.eq(transactionId);
            });

            // Pastikan detail transaksi tetap dapat diakses.
            cy.apiAdmin(
              'GET',
              `/transactions/${transactionId}`
            ).then((detail) => {
              expect(detail.status).to.eq(200);
              expect(detail.body.data.id).to.eq(transactionId);
            });
          });
        });
      });
    });
  });
});
