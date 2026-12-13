// Helper bersama E2E: konfigurasi, guard BLOCKED, klien API (APIRequestContext), dan pembersihan data.
import { request as pwRequest, test, expect } from '@playwright/test';
import type { APIRequestContext, Page } from '@playwright/test';

export const env = {
  adminEmail: process.env.E2E_ADMIN_EMAIL || '',
  adminPassword: process.env.E2E_ADMIN_PASSWORD || '',
  backendUrl: (process.env.BACKEND_URL || 'http://localhost:18080/api/v1').replace(/\/$/, ''),
  allowDestructive: process.env.E2E_ALLOW_DESTRUCTIVE === '1',
  allowedHosts: (process.env.E2E_ALLOWED_HOSTS || 'localhost,127.0.0.1').split(',').map((h) => h.trim()),
};

const runId = Math.random().toString(16).slice(2, 8);
let counter = 0;
export const qaName = (prefix: string) => `QA-${runId}-${prefix}-${++counter}`;
export const randomPassword = () => `Qa1-${Math.random().toString(36).slice(2, 12)}${Date.now().toString(36)}`;
export const normalizeUiText = (value: string) =>
  value.normalize('NFKC').replace(/[\u00A0\u2007\u202F]/g, ' ').replace(/\s+/g, ' ').trim();

export const rupiah = (v: number) =>
  normalizeUiText(
    new Intl.NumberFormat('id-ID', {
      style: 'currency',
      currency: 'IDR',
      maximumFractionDigits: 0,
    }).format(v),
  );
export const decimal = (v: number) => new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 }).format(v);

/** Alasan tes tidak boleh jalan, atau null. Dipetakan penggabung laporan menjadi BLOCKED. */
export function blockedReason(destructive = true): string | null {
  if (!env.adminEmail || !env.adminPassword) return 'BLOCKED: E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD belum diisi di testing/.env.e2e.';
  if (destructive) {
    if (!env.allowDestructive) return 'BLOCKED: E2E_ALLOW_DESTRUCTIVE belum bernilai 1.';
    const host = new URL(env.backendUrl).hostname;
    if (!env.allowedHosts.includes(host)) return `BLOCKED: host '${host}' tidak ada di E2E_ALLOWED_HOSTS.`;
  }
  return null;
}

export function guard(destructive = true) {
  const reason = blockedReason(destructive);
  test.skip(reason !== null, reason ?? '');
}

export class Api {
  ctx!: APIRequestContext;
  token = '';
  cleanups: Array<() => Promise<unknown>> = [];

  static async admin(): Promise<Api> {
    const api = new Api();
    api.ctx = await pwRequest.newContext({ baseURL: `${env.backendUrl}/`, extraHTTPHeaders: { Accept: 'application/json' } });
    const login = await api.ctx.post('auth/login', { data: { email: env.adminEmail, password: env.adminPassword, device_name: 'playwright' } });
    expect(login.status(), 'login admin API').toBe(200);
    api.token = (await login.json()).token;
    return api;
  }

  headers(token = this.token) {
    return { Authorization: `Bearer ${token}` };
  }

  async get(path: string, params: Record<string, string | number> = {}, token = this.token) {
    return this.ctx.get(path.replace(/^\//, ''), { params, headers: this.headers(token) });
  }

  async send(method: 'post' | 'patch' | 'delete', path: string, data?: unknown, token = this.token) {
    return this.ctx[method](path.replace(/^\//, ''), { data, headers: this.headers(token) });
  }

  async outlets(): Promise<Array<{ id: number; code: string }>> {
    return (await (await this.get('/outlets')).json()).data;
  }

  async lastDataDate(): Promise<string> {
    return (await (await this.get('/dashboard/summary')).json()).stats.data_range.to;
  }

  async createProduct(overrides: Record<string, unknown> = {}) {
    const outlets = await this.outlets();
    const response = await this.send('post', '/products', {
      name: qaName('produk'), unit: 'pcs', sell_price: 10000, buy_price: 7000, category: 'QA',
      outlet_id: outlets[0].id, stock: 20, min_stock: 5, ...overrides,
    });
    expect(response.status(), 'buat produk uji').toBe(201);
    const product = (await response.json()).data;
    this.cleanups.push(() => this.send('delete', `/products/${product.id}`));
    return product as { id: number; name: string };
  }

  async cleanup() {
    for (const action of this.cleanups.splice(0).reverse()) {
      try { await action(); } catch { /* kegagalan hapus tidak boleh menutupi hasil tes */ }
    }
    await this.ctx.dispose();
  }
}

export async function loginUi(page: Page) {
  await page.goto('/login');
  await page.locator('#email').fill(env.adminEmail);
  await page.locator('#password').fill(env.adminPassword);
  await page.getByRole('button', { name: 'Masuk' }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

export async function kpiText(page: Page, label: string): Promise<string> {
  const text = await page.locator('article', { hasText: label }).first().innerText();
  return normalizeUiText(text);
}
