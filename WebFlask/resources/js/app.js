import '../css/app.css';
import { createApp, h } from 'vue';
import { auth, loadPage, page, refreshSession } from './lib/inertia';

const app = createApp({
    setup() {
        return () => (page.component ? h(page.component, { ...page.props }) : null);
    },
});

refreshSession()
    .catch((error) => console.error(error))
    .finally(() => loadPage(window.location.pathname + window.location.search, { push: false }));

window.addEventListener('popstate', () => {
    loadPage(window.location.pathname + window.location.search, { push: false });
});

app.mount('#app');

export { auth };
