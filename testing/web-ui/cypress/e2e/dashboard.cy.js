// Web UI Testing: dashboard (TC-WEB-DASH-001..003). Data diverifikasi terhadap respons /api/v1/dashboard/summary.
import { guard, rupiah, decimal } from '../support/commands';

const KPI = [
  ['Penjualan bersih', (s) => rupiah(s.kpis.revenue.value)],
  ['Transaksi', (s) => decimal(s.kpis.transactions.value)],
  ['Rata-rata per struk', (s) => rupiah(s.kpis.average_basket.value)],
  ['Item terjual', (s) => decimal(s.kpis.items_sold.value)],
];

describe('Dashboard', () => {
  beforeEach(function () {
    guard(this);
    cy.loginAsAdmin();
    cy.intercept('GET', '**/api/v1/dashboard/summary*').as('summary');
  });

  it('[TC-WEB-DASH-001] dashboard memuat ringkasan dari data tersimpan tanpa error', () => {
    cy.visit('/dashboard');
    cy.wait('@summary').then(({ response }) => {
      expect(response.statusCode).to.eq(200);
      const { stats } = response.body;
      KPI.forEach(([label, format]) => cy.contains('article', label).should('contain', format(stats)));
      ['Total penjualan', 'Stok perlu perhatian', 'Produk terlaris', 'Transaksi terakhir', 'Metode pembayaran', 'Jam tersibuk', 'Pola hari']
        .forEach((title) => cy.contains(title).should('exist'));
    });
  });

  it('[TC-WEB-DASH-002] filter outlet mengubah ringkasan dan tidak mencampur outlet lain', () => {
    cy.outlets().then((outlets) => {
      const [first, second] = outlets;
      cy.visit('/dashboard');
      cy.wait('@summary');
      const seen = {};
      [first, second].forEach((outlet) => {
        cy.get('#outlet-filter').select(outlet.code);
        cy.wait('@summary').then(({ request, response }) => {
          expect(request.url).to.contain(`outlet_id=${outlet.id}`);
          expect(response.body.filters.outlet_id).to.eq(outlet.id);
          expect(response.body.recent.every((r) => r.outlet === outlet.code), 'transaksi terbaru hanya outlet terpilih').to.eq(true);
          seen[outlet.code] = response.body.stats.kpis.revenue.value;
          cy.contains('article', 'Penjualan bersih').should('contain', rupiah(response.body.stats.kpis.revenue.value));
        });
      });
      cy.then(() => expect(seen[first.code], 'pendapatan dua outlet seharusnya berbeda').to.not.eq(seen[second.code]));
    });
  });

  it('[TC-WEB-DASH-003] filter periode mengikuti rentang terpilih dan tidak menampilkan data di luar rentang', () => {
    cy.visit('/dashboard');
    cy.wait('@summary');
    const revenue = {};
    [['7 hari', 7], ['90 hari', 90]].forEach(([label, days]) => {
      cy.contains('[aria-label="Periode"] button', label).click();
      cy.wait('@summary').then(({ response }) => {
        const { stats } = response.body;
        expect(stats.period.days).to.eq(days);
        const from = stats.period.from;
        const to = stats.period.to;
        expect(stats.daily.every((d) => d.date >= from && d.date <= to), 'data harian di dalam rentang').to.eq(true);
        revenue[days] = stats.kpis.revenue.value;
        cy.contains('article', 'Penjualan bersih').should('contain', rupiah(stats.kpis.revenue.value));
      });
      cy.contains('[aria-label="Periode"] button', label).should('have.attr', 'aria-pressed', 'true');
    });
    cy.then(() => expect(revenue[90]).to.be.at.least(revenue[7]));
  });
});
