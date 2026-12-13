// E2E (Playwright): alur bisnis admin dari login sampai logout, termasuk validasi hak akses setelah logout.
// Tes suplemen (bukan Test Case sumber): AUTO-E2E-001.
import { test, expect } from '@playwright/test';
import { Api, decimal, guard, loginUi, qaName, rupiah } from './helpers';

test('[AUTO-E2E-001] login -> produk -> stok masuk -> penjualan -> stok & dashboard -> forecast -> logout', async ({ page }) => {
  guard(true);
  const api = await Api.admin();
  try {
    const outlets = await api.outlets();
    const day = await api.lastDataDate();
    const name = qaName('alur');

    // 1) login
    await loginUi(page);
    expect((await page.request.get('/api/v1/auth/me')).status(), 'sesi browser aktif setelah login').toBe(200);

    // 2) tambah produk lewat UI
    await page.goto('/products');
    await page.getByRole('button', { name: 'Tambah produk' }).click();
    await page.locator('#product-name').fill(name);
    await page.locator('#product-category').fill('QA');
    await page.locator('#product-unit').fill('pcs');
    await page.locator('#product-price').fill('12000');
    await page.locator('form').getByRole('button', { name: 'Tambah produk' }).click();
    await page.locator('#product-search').fill(name);
    await expect(page.locator('table tbody tr').filter({ hasText: name })).toContainText(rupiah(12000));
    const found = (await (await api.get('/products', { search: name })).json()).data;
    expect(found).toHaveLength(1);
    api.cleanups.push(() => api.send('delete', `/products/${found[0].id}`));

    // 3) stok masuk 10 lewat UI
    await page.goto(`/stock?outlet_id=${outlets[0].id}`);
    await page.getByRole('button', { name: 'Catat pergerakan' }).click();
    await page.locator('#move-outlet').selectOption({ label: outlets[0].code });
    await page.locator('#move-type').selectOption({ label: 'Stok masuk' });
    await page.locator('#move-product').selectOption({ label: name });
    await page.locator('#move-qty').fill('10');
    await page.locator('form').getByRole('button', { name: 'Simpan' }).click();
    await expect(page.locator('#move-qty')).toBeHidden();

    // 4) penjualan 4 unit lewat UI (pada tanggal data terakhir)
    await page.goto(`/transactions?outlet_id=${outlets[0].id}&from=${day}&to=${day}`);
    await page.getByRole('button', { name: 'Catat penjualan' }).click();
    await page.locator('#form-outlet').selectOption({ label: outlets[0].code });
    await page.locator('#form-time').fill(`${day}T12:00`);
    await page.locator('#product-0').selectOption({ label: name });
    await page.locator('#qty-0').fill('4');
    await page.locator('form').getByRole('button', { name: 'Simpan transaksi' }).click();
    await expect(page.locator('#qty-0')).toBeHidden();
    const sales = (await (await api.get('/transactions', { outlet_id: outlets[0].id, from: day, to: day, per_page: 100 })).json()).data
      .filter((t: { items: Array<{ product_name: string }> }) => t.items.some((i) => i.product_name === name));
    for (const t of sales) api.cleanups.push(() => api.send('delete', `/transactions/${t.id}`));
    expect(sales).toHaveLength(1);
    expect(sales[0].net_sales).toBe(48000);

    // 5) hasil akhir: saldo stok 10 - 4 = 6 di UI dan API
    await page.goto(`/stock?outlet_id=${outlets[0].id}&search=${encodeURIComponent(name)}`);
    await expect(page.locator('table tbody tr').filter({ hasText: name })).toContainText(decimal(6));
    const stock = (await (await api.get('/stocks', { outlet_id: outlets[0].id, search: name })).json()).data;
    expect(stock[0].quantity).toBe(6);

    // 6) dashboard menampilkan angka yang sama dengan API
    const kpis = (await (await api.get('/dashboard/summary')).json()).stats.kpis;
    await page.goto('/dashboard');
    await expect(page.locator('article', { hasText: 'Penjualan bersih' }).first()).toContainText(rupiah(kpis.revenue.value));

    // 7) forecast: sukses (7 hari) atau gagal terkontrol 503; tidak boleh error lain
    const forecast = await api.get('/predictions/sales-forecast', { outlet_id: outlets[0].id });
    expect([200, 503]).toContain(forecast.status());
    if (forecast.status() === 200) expect((await forecast.json()).data.predictions).toHaveLength(7);

    // 8) logout, lalu halaman privat tertutup
    await page.getByRole('button', { name: 'Keluar' }).click();
    await expect(page).toHaveURL(/\/login/);
    expect((await page.request.get('/api/v1/auth/me')).status(), 'sesi browser berakhir setelah logout').toBe(401);
    for (const path of ['/dashboard', '/products', '/stock', '/transactions', '/users']) {
      await page.goto(path);
      await expect(page).toHaveURL(/\/login/);
    }
  } finally {
    await api.cleanup();
  }
});
