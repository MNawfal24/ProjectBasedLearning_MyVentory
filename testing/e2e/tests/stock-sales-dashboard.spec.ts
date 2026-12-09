// E2E (Playwright): TC-WEB-DASH-004. Alur penuh admin: ringkasan awal -> simpan transaksi lewat UI -> refresh -> ringkasan baru.
// Hasil akhir diperiksa di UI dan di API/database (bukan sekadar halaman terbuka).
import { test, expect } from '@playwright/test';
import { Api, decimal, guard, kpiText, loginUi, rupiah } from './helpers';

type Kpis = Record<string, { value: number }>;
const summary = async (api: Api): Promise<Kpis> => (await (await api.get('/dashboard/summary')).json()).stats.kpis;

test('[TC-WEB-DASH-004] dashboard menampilkan perubahan sesuai transaksi baru tanpa duplikasi nilai', async ({ page }) => {
  guard(true);
  const api = await Api.admin();
  try {
    const outlets = await api.outlets();
    const day = await api.lastDataDate();           // transaksi uji memakai tanggal data terakhir agar jendela dashboard tidak bergeser
    const product = await api.createProduct({ sell_price: 10000, stock: 30 });

    await loginUi(page);
    const before = await summary(api);
    await expect(page.locator('article', { hasText: 'Penjualan bersih' }).first()).toContainText(rupiah(before.revenue.value));

    await page.goto(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
    await page.getByRole('button', { name: 'Catat penjualan' }).click();
    await page.locator('#form-outlet').selectOption({ label: outlets[0].code });
    await page.locator('#form-time').fill(`${day}T12:00`);
    await page.locator('#product-0').selectOption({ label: product.name });
    await page.locator('#qty-0').fill('3');
    await page.getByRole('button', { name: 'Simpan transaksi' }).click();
    await expect(page.locator('#qty-0')).toBeHidden();

    const sales = (await (await api.get('/transactions', { outlet_id: outlets[0].id, from: day, to: day, per_page: 100 })).json()).data
      .filter((t: { items: Array<{ product_name: string }> }) => t.items.some((i) => i.product_name === product.name));
    for (const t of sales) api.cleanups.push(() => api.send('delete', `/transactions/${t.id}`));
    expect(sales, 'tepat satu transaksi tersimpan (tanpa duplikasi)').toHaveLength(1);

    await page.goto('/dashboard');
    await page.reload();
    const after = await summary(api);
    expect(after.transactions.value - before.transactions.value).toBe(1);
    expect(after.items_sold.value - before.items_sold.value).toBe(3);
    expect(after.revenue.value - before.revenue.value).toBeCloseTo(30000, 1);
    await expect(page.locator('article', { hasText: 'Transaksi' }).first()).toContainText(decimal(after.transactions.value));
    await expect(page.locator('article', { hasText: 'Item terjual' }).first()).toContainText(decimal(after.items_sold.value));
    expect(await kpiText(page, 'Penjualan bersih')).toContain(rupiah(after.revenue.value));
  } finally {
    await api.cleanup();
  }
});
