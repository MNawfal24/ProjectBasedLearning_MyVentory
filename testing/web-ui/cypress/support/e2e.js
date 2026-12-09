import './commands';
import { takeCleanups, api } from './commands';

// Membersihkan data uji setelah setiap tes (urutan terbalik). Kegagalan hapus tidak menyembunyikan hasil tes.
afterEach(() => {
  const items = takeCleanups();
  if (!items.length) return;
  cy.adminToken().then((token) => {
    items.forEach((item) => {
      cy.request({
        method: item.method,
        url: `${api()}${item.path}`,
        headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' },
        failOnStatusCode: false,
        log: false,
      });
    });
  });
});
