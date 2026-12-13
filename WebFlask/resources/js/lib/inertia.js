import { defineComponent, h, onBeforeUnmount, reactive, ref, shallowRef, watch } from 'vue';

const PAGES = import.meta.glob('../Pages/**/*.vue', { eager: true });

const ROUTES = {
    '/': 'Landing/Index',
    '/login': 'Auth/Login',
    '/dashboard': 'Dashboard',
    '/transactions': 'Transactions/Index',
    '/stock': 'Stock/Index',
    '/products': 'Products/Index',
    '/users': 'Users/Index',
    '/notifications': 'Notifications/Index',
};

const PROTECTED = new Set(['/dashboard', '/transactions', '/stock', '/products', '/users', '/notifications']);
function paginator(payload, mapRow = (row) => row) {
    return {
        current_page: payload.meta.current_page,
        data: payload.data.map(mapRow),
        last_page: payload.meta.last_page,
        total: payload.meta.total,
    };
}

const LOADERS = {
    '/dashboard': (search) => getJson(`/api/v1/dashboard/summary${search}`),
    '/transactions': async (search) => {
        const [list, meta] = await Promise.all([
            getJson(`/api/v1/transactions${search}`),
            getJson('/api/v1/transactions/meta'),
        ]);
        const params = new URLSearchParams(search);
        return {
            transactions: paginator(list, (row) => ({
                ...row,
                outlet: row.outlet?.code ?? null,
                items: row.items.map((item) => ({
                    ...item,
                    name: item.product_name ?? 'Unknown',
                })),
            })),
            filters: {
                search: params.get('search') ?? '',
                outlet_id: params.get('outlet_id') ?? '',
                payment: params.get('payment') ?? '',
                from: params.get('from') ?? '',
                to: params.get('to') ?? '',
            },
            outlets: meta.data.outlets,
            payments: meta.data.payments,
            products: meta.data.products,
        };
    },
    '/stock': async (search) => {
        const params = new URLSearchParams(search);
        const stockQuery = new URLSearchParams(search);
        stockQuery.set('per_page', '25');
        const movementQuery = new URLSearchParams();
        movementQuery.set('per_page', '12');
        if (params.get('outlet_id')) movementQuery.set('outlet_id', params.get('outlet_id'));
        const [stocks, movements, summary, outlets, products] = await Promise.all([
            getJson(`/api/v1/stocks?${stockQuery}`),
            getJson(`/api/v1/stocks/movements?${movementQuery}`),
            getJson(`/api/v1/stocks/summary${search}`),
            getJson('/api/v1/outlets'),
            getJson('/api/v1/products?is_active=1&per_page=100'),
        ]);
        return {
            stocks: paginator(stocks, (row) => ({
                ...row,
                outlet: row.outlet?.code ?? null,
                product: row.product?.name ?? null,
                sku: row.product?.sku ?? null,
                unit: row.product?.unit ?? null,
            })),
            movements: movements.data.map((row) => ({
                ...row,
                outlet: row.outlet?.code ?? null,
                product: row.product?.name ?? null,
                unit: row.product?.unit ?? null,
            })),
            filters: {
                outlet_id: params.get('outlet_id') ?? '',
                status: params.get('status') ?? '',
            },
            outlets: outlets.data.map(({ id, code }) => ({ id, code })),
            products: products.data.map(({ id, name, sku, unit }) => ({ id, name, sku, unit })),
            summary: summary.data.summary,
            chart: { status: summary.data.status },
            as_of: movements.data[0]?.occurred_at ?? null,
        };
    },
    '/products': async (search) => {
        const params = new URLSearchParams(search);
        params.set('per_page', '100');
        const data = await getJson(`/api/v1/products?${params}`);
        return {
            products: data.data,
            filters: { search: params.get('search') ?? '' },
        };
    },
    '/users': async () => {
        const data = await getJson('/api/v1/users');
        return { users: data.data };
    },
    '/notifications': async (search) => {
        const [notifications, devices, users] = await Promise.all([
            getJson(`/api/v1/notifications${search}`),
            auth.user?.role === 'admin' ? getJson('/api/v1/push-devices') : Promise.resolve({ data: [] }),
            getJson('/api/v1/users'),
        ]);
        return {
            notifications: paginator(notifications),
            devices: devices.data,
            users: users.data.filter((user) => user.role !== 'admin'),
        };
    },
};

export const page = reactive({
    component: null,
    props: {},
    url: window.location.pathname + window.location.search,
});

export const auth = reactive({ user: null, csrf: '' });

let manifest = {};
let loading = false;
let pendingFlash = null;

function setProps(next) {
    Object.keys(page.props).forEach((key) => delete page.props[key]);
    Object.assign(page.props, next || {});
    if (pendingFlash) {
        page.props.flash = { success: pendingFlash };
        pendingFlash = null;
    }
}

function parse(url) {
    const parsed = new URL(url, window.location.origin);
    return { path: parsed.pathname.replace(/\/+$/, '') || '/', search: parsed.search };
}

function componentFor(path) {
    const name = ROUTES[path] ?? 'Errors/404';
    return PAGES[`../Pages/${name}.vue`]?.default ?? PAGES['../Pages/Landing/Index.vue']?.default ?? null;
}

function endpointFor(path) {
    return LOADERS[path] ?? null;
}

async function getJson(url) {
    const response = await request(url);
    if (response.status === 401) {
        const error = new Error('Unauthorized');
        error.status = 401;
        throw error;
    }
    if (!response.ok) throw new Error(`Gagal memuat data (${response.status}).`);
    return response.json();
}

async function request(url, options = {}) {
    const headers = { Accept: 'application/json', ...(options.headers || {}) };
    if (auth.csrf) headers['X-CSRF-Token'] = auth.csrf;
    if (options.body !== undefined && typeof options.body !== 'string') {
        headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(options.body);
    }
    return fetch(url, { credentials: 'same-origin', ...options, headers });
}

function applyFlash(payload) {
    if (payload?.flash) {
        page.props.flash = payload.flash;
    }
}

export async function refreshSession() {
    const response = await request('/api/v1/auth/session');
    if (!response.ok) return;
    const payload = await response.json();
    auth.user = payload.authUser ?? null;
    auth.csrf = payload.csrf_token ?? '';
    page.props.authUser = auth.user;
    page.props.csrf_token = auth.csrf;
    if (payload.flash) page.props.flash = payload.flash;
}

export async function loadPage(url, { push = true, replace = false } = {}) {
    if (loading) return;

    const { path, search } = parse(url);

    // Pemeriksaan akses dilakukan sebelum loading diaktifkan.
    // Dengan demikian, navigate() dapat memanggil loadPage()
    // kembali tanpa terhenti oleh flag loading.
    if (PROTECTED.has(path) && !auth.user) {
        return navigate('/login', { replace: true });
    }

    if (path === '/login' && auth.user) {
        return navigate('/dashboard', { replace: true });
    }

    if (path === '/notifications' && auth.user?.role !== 'admin') {
        return navigate('/dashboard', { replace: true });
    }

    loading = true;

    try {
        const nextComponent = componentFor(path);

        if (page.component !== nextComponent) {
            page.component = null;
        }

        const loader = endpointFor(path);
        let payload = {};

        if (loader) {
            payload = await loader(search);
        }

        setProps({
            ...payload,
            authUser: auth.user,
            csrf_token: auth.csrf,
        });

        page.url = path + search;
        page.component = nextComponent;

        if (push) {
            const method = replace ? 'replaceState' : 'pushState';

            window.history[method](
                { url: page.url },
                '',
                page.url
            );
        }

        window.scrollTo({ top: 0 });
    } catch (error) {
        if (error.status === 401) {
            auth.user = null;
            auth.csrf = '';

            page.props.authUser = null;
            page.props.csrf_token = '';

            // Lepaskan loading sebelum melakukan navigasi ulang.
            loading = false;

            return navigate('/login', { replace: true });
        }

        console.error(error);

        if (page.component === null) {
            page.component = componentFor(parse(url).path);
        }
    } finally {
        loading = false;
    }
}

export function navigate(url, options = {}) {
    return loadPage(url, options);
}

function withParams(url, params) {
    const current = new URL(url, window.location.origin);
    if (params && typeof params === 'object') {
        Object.entries(params).forEach(([key, value]) => {
            if (value === null || value === undefined || value === '') current.searchParams.delete(key);
            else current.searchParams.set(key, value);
        });
    }
    return current.pathname + current.search;
}

export function submitForm(url, method, data, options = {}) {
    const endpoint = mapAction(url);
    return request(endpoint, { method: method.toUpperCase(), body: data })
        .then(async (response) => {
            const payload = await response.json().catch(() => ({}));
            if (!response.ok) {
                const raw = payload.errors ?? {};
                const errors = {};
                Object.entries(raw).forEach(([key, value]) => {
                    errors[key] = Array.isArray(value) ? value[0] : String(value);
                });
                if (!Object.keys(errors).length) errors.server = payload.message || 'Terjadi kesalahan.';
                options.onError?.(errors);
                return { ok: false, errors, payload };
            }
            applyFlash(payload);
            if (payload.csrf_token) {
                auth.csrf = payload.csrf_token;
                page.props.csrf_token = payload.csrf_token;
            }
            if (payload.user) {
                auth.user = payload.user;
                page.props.authUser = payload.user;
            }
            if (payload.redirect === '/login') {
                auth.user = null;
                auth.csrf = '';
                page.props.authUser = null;
            }
            if (payload.message) pendingFlash = payload.message;
            options.onSuccess?.(payload);
            const target = payload.redirect || options.redirect || window.location.pathname + window.location.search;
            await loadPage(target, { push: true });
            return { ok: true, payload };
        })
        .catch((error) => {
            console.error(error);
            options.onError?.({ server: 'Tidak dapat menghubungi server.' });
            return { ok: false, errors: { server: 'Tidak dapat menghubungi server.' } };
        })
        .finally(() => options.onFinish?.());
}

function mapAction(url) {
    if (url === '/login') return '/api/v1/auth/login';
    if (url === '/logout') return '/api/v1/auth/logout';
    if (url === '/stock') return '/api/v1/stocks/movements';
    if (url.startsWith('/stock/')) return `/api/v1/stocks/${url.slice('/stock/'.length)}`;
    return `/api/v1${url}`;
}

export function usePage() {
    return page;
}

export function useForm(initial = {}) {
    const defaults = { ...initial };
    const form = reactive({
        ...initial,
        errors: {},
        processing: false,
        recentlySuccessful: false,
    });

    const reset = (...fields) => {
        const keys = fields.length ? fields : Object.keys(defaults);
        keys.forEach((key) => {
            form[key] = defaults[key];
        });
    };
    const clearErrors = (...fields) => {
        if (!fields.length) {
            form.errors = {};
            return;
        }
        fields.forEach((field) => delete form.errors[field]);
    };
    const submit = async (method, url, options = {}) => {
        form.processing = true;
        form.errors = {};
        form.recentlySuccessful = false;
        const data = {};
        Object.keys(defaults).forEach((key) => {
            data[key] = form[key];
        });
        const result = await submitForm(url, method, data, {
            ...options,
            onError: (errors) => {
                form.errors = errors;
                options.onError?.(errors);
            },
            onSuccess: (payload) => {
                form.recentlySuccessful = true;
                options.onSuccess?.(payload);
            },
        });
        form.processing = false;
        return result;
    };

    form.post = (url, options) => submit('post', url, options);
    form.patch = (url, options) => submit('patch', url, options);
    form.put = (url, options) => submit('put', url, options);
    form.delete = (url, options) => submit('delete', url, options);
    form.get = (url, options) => {
        navigate(withParams(url, options), { replace: false });
        return Promise.resolve();
    };
    form.reset = reset;
    form.clearErrors = clearErrors;
    form.transform = () => form;

    return form;
}

export const router = {
    visit: (url, options = {}) => loadPage(url, { push: !options.replace, replace: !!options.replace }),
    get: (url, params = {}, options = {}) => loadPage(withParams(url, params), { replace: !!options.replace }),
    post: (url, data = {}, options = {}) => submitForm(url, 'post', data, options),
    patch: (url, data = {}, options = {}) => submitForm(url, 'patch', data, options),
    delete: (url, options = {}) => submitForm(url, 'delete', {}, options),
    reload: (options = {}) =>
        loadPage(window.location.pathname + window.location.search, { push: false }).finally(() => options.onFinish?.()),
    remember: () => {},
};

export const Link = defineComponent({
    props: { href: { type: String, required: true } },
    setup(props, { slots }) {
        const onClick = (event) => {
            if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
            event.preventDefault();
            navigate(props.href);
        };
        return () => h('a', { href: props.href, onClick }, slots.default?.());
    },
});

export const Head = defineComponent({
    props: { title: { type: String, default: '' } },
    setup(props) {
        const apply = () => {
            document.title = props.title ? `${props.title} · MyVentory` : 'MyVentory';
        };
        watch(() => props.title, apply, { immediate: true });
        return () => null;
    },
});

export function createInertiaApp({ resolve, setup }) {
    const resolved = typeof resolve === 'function' ? resolve : () => null;
    const App = {
        name: 'App',
        setup() {
            return () => (page.component ? h(page.component, { ...page.props }) : null);
        },
    };
    setup({ el: document.getElementById('app'), App, props: {}, plugin: {} });
    return resolved;
}

export default { page, router, usePage, useForm, Link, Head };
