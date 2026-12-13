// Perintah dan helper bersama Cypress MyVentory.
const cleanups = [];
let cachedAdminToken = null;
let cachedOutlets = null;
let counter = 0;
export const RUN_ID = Math.random().toString(16).slice(2, 8);

export const api = () =>
  String(Cypress.expose('backendUrl') || '').replace(/\/$/, '');
export const qaName = (prefix = 'item') => `QA-${RUN_ID}-${prefix}-${++counter}`;
export const qaEmail = (prefix = 'staf') => `qa-${RUN_ID}-${prefix}-${++counter}@myventory.test`;
export const randomPassword = () => `Qa1-${Math.random().toString(36).slice(2, 12)}${Date.now().toString(36)}`;
export const rupiah = (value) =>
  new Intl.NumberFormat('id-ID', { style: 'currency', currency: 'IDR', maximumFractionDigits: 0 }).format(Number(value) || 0);
export const decimal = (value) => new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 }).format(Number(value) || 0);

export function addCleanup(item) {
  cleanups.push(item);
}
export function takeCleanups() {
  return cleanups.splice(0).reverse();
}


export function guard(ctx, opts = {}) {
  return cy.env(
    opts.staff
      ? ['adminEmail', 'adminPassword', 'staffEmail', 'staffPassword']
      : ['adminEmail', 'adminPassword']
  ).then((credentials) => {
    let reason = null;

    if (!credentials.adminEmail || !credentials.adminPassword) {
      reason = 'E2E_ADMIN_EMAIL / E2E_ADMIN_PASSWORD belum diisi di testing/.env.e2e.';
    } else if (
      opts.staff &&
      (!credentials.staffEmail || !credentials.staffPassword)
    ) {
      reason = 'E2E_STAFF_EMAIL / E2E_STAFF_PASSWORD belum diisi di testing/.env.e2e.';
    } else if (opts.destructive) {
      if (String(Cypress.expose('allowDestructive')) !== '1') {
        reason = 'E2E_ALLOW_DESTRUCTIVE belum bernilai 1.';
      } else {
        const host = new URL(api()).hostname;
        const allowed = String(Cypress.expose('allowedHosts'))
          .split(',')
          .map((h) => h.trim());

        if (!allowed.includes(host)) {
          reason = `Host '${host}' tidak ada di E2E_ALLOWED_HOSTS (${allowed.join(', ')}).`;
        }
      }
    }

    if (!reason) return;

    const title = ctx.currentTest ? ctx.currentTest.title : '';
    const tags = (title.match(/\[((?:TC|AUTO)-[A-Z0-9-]+)\]/g) || [])
      .map((t) => t.slice(1, -1));

    return cy.task(
      'logBlocked',
      { tags, reason: `BLOCKED: ${reason}` },
      { log: false }
    ).then(() => ctx.skip());
  });
}


// ------------------------------------------------------------------ API helpers
Cypress.Commands.add('apiToken', (email, password, client) =>
  cy.request({
    method: 'POST',
    url: `${api()}/auth/login`,
    body: { email, password, device_name: 'cypress', ...(client ? { client } : {}) },
    failOnStatusCode: false,
    log: false,
  }),
);

Cypress.Commands.add('adminToken', () => {
  if (cachedAdminToken) {
    return cy.wrap(cachedAdminToken, { log: false });
  }

  return cy.env(['adminEmail', 'adminPassword']).then(
    ({ adminEmail, adminPassword }) => {
      return cy.apiToken(adminEmail, adminPassword).then((res) => {
        expect(res.status, 'login admin API').to.eq(200);
        cachedAdminToken = res.body.token;
        return cachedAdminToken;
      });
    }
  );
});

Cypress.Commands.add('apiWith', (token, method, path, body, qs) =>
  cy.request({
    method,
    url: `${api()}${path}`,
    body,
    qs,
    headers: token ? { Authorization: `Bearer ${token}`, Accept: 'application/json' } : { Accept: 'application/json' },
    failOnStatusCode: false,
    log: false,
  }),
);

Cypress.Commands.add('apiAdmin', (method, path, body, qs) =>
  cy.adminToken().then((token) => cy.apiWith(token, method, path, body, qs)),
);

Cypress.Commands.add('outlets', () => {
  if (cachedOutlets) return cy.wrap(cachedOutlets, { log: false });
  return cy.apiAdmin('GET', '/outlets').then((res) => {
    expect(res.status).to.eq(200);
    cachedOutlets = res.body.data;
    return cachedOutlets;
  });
});

Cypress.Commands.add('lastDataDate', () =>
  cy.apiAdmin('GET', '/dashboard/summary').then((res) => res.body.stats.data_range.to),
);

// Produk uji berawalan QA-<run>; di-soft-delete otomatis setelah tes.
Cypress.Commands.add('createProduct', (overrides = {}) =>
  cy.outlets().then((outlets) => {
    // testName hanya digunakan untuk menentukan nama produk,
    // tidak ikut dikirim sebagai properti tambahan ke API.
    const { testName, ...productOverrides } = overrides;

    return cy.apiAdmin('POST', '/products', {
      name: testName || qaName('produk'),
      unit: 'pcs',
      sell_price: 10000,
      buy_price: 7000,
      category: 'QA',
      outlet_id: outlets[0].id,
      stock: 20,
      min_stock: 5,
      ...productOverrides,
    }).then((res) => {
      expect(res.status, 'buat produk uji').to.eq(201);

      addCleanup({
        method: 'DELETE',
        path: `/products/${res.body.data.id}`,
      });

      return res.body.data;
    });
  }),
);

Cypress.Commands.add('createStaff', () => {
  const user = { name: qaName('staf'), email: qaEmail(), password: randomPassword() };
  return cy.apiAdmin('POST', '/users', user).then((res) => {
    expect(res.status, 'buat staf uji').to.eq(201);
    addCleanup({ method: 'DELETE', path: `/users/${res.body.data.id}` });
    return { ...user, id: res.body.data.id };
  });
});

// ------------------------------------------------------------------ UI helpers
Cypress.Commands.add('loginViaUi', (email, password) => {
  cy.visit('/login');
  cy.get('#email').type(email, {
    log: false,
    parseSpecialCharSequences: false,
  });
  cy.get('#password').type(password, {
    log: false,
    parseSpecialCharSequences: false,
  });
  cy.contains('button', 'Masuk').click();
});

Cypress.Commands.add('loginAsAdmin', () => {
  cy.session(
    'admin',
    () => {
      cy.env(['adminEmail', 'adminPassword']).then(
        ({ adminEmail, adminPassword }) => {
          cy.loginViaUi(adminEmail, adminPassword);
        }
      );
      cy.location('pathname').should('eq', '/dashboard');
    },
    {
      validate() {
        cy.request({
          url: '/api/v1/auth/me',
          failOnStatusCode: false,
          log: false,
        }).its('status').should('eq', 200);
      },
    }
  );
});
