// E2E (Playwright): batas peran. Tes suplemen: AUTO-E2E-002 (acuan ketentuan peran: Docs/README.md; lihat CR-01).
import { test, expect } from '@playwright/test';
import { Api, guard, loginUi, qaName, randomPassword } from './helpers';

test('[AUTO-E2E-002] staf tidak dapat memakai dashboard web dan token staf ditolak pada fungsi admin', async ({ page }) => {
  guard(true);
  const api = await Api.admin();
  try {
    const staff = { name: qaName('staf'), email: `${qaName('staf').toLowerCase()}@myventory.test`, password: randomPassword() };
    const created = await api.send('post', '/users', staff);
    expect(created.status()).toBe(201);
    const id = (await created.json()).data.id;
    api.cleanups.push(() => api.send('delete', `/users/${id}`));

    // login web staf ditolak
    await page.goto('/login');
    await page.locator('#email').fill(staff.email);
    await page.locator('#password').fill(staff.password);
    await page.getByRole('button', { name: 'Masuk' }).click();
    await expect(page.getByText('hanya untuk aplikasi mobile')).toBeVisible();
    await expect(page).toHaveURL(/\/login/);

    // token mobile staf: fungsi admin 403
    const login = await api.ctx.post('auth/login', { data: { email: staff.email, password: staff.password, client: 'mobile' } });
    expect(login.status()).toBe(200);
    const token = (await login.json()).token;
    for (const [method, path, data] of [
      ['get', '/users', undefined],
      ['post', '/users', { name: 'x', email: 'x@myventory.test', password: 'Abcd1234' }],
      ['post', '/products', { name: 'x', unit: 'pcs', sell_price: 1 }],
    ] as const) {
      const response = method === 'get' ? await api.get(path, {}, token) : await api.send(method, path, data, token);
      expect(response.status(), `${method.toUpperCase()} ${path}`).toBe(403);
    }

    // admin tetap melihat menu Akun
    const adminPage = await page.context().newPage();
    await loginUi(adminPage);
    await expect(adminPage.locator('aside nav[aria-label="Main"]')).toContainText('Akun');
  } finally {
    await api.cleanup();
  }
});
