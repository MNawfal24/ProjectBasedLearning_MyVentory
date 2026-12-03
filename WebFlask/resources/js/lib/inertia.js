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
};

const PROTECTED = new Set(['/dashboard', '/transactions', '/stock', '/products', '/users']);
const DATA_ENDPOINTS = {
    '/dashboard': '/web-api/dashboard',
    '/transactions': '/web-api/transactions',
    '/stock': '/web-api/stock',
    '/products': '/web-api/products',
    '/users': '/web-api/users',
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

function endpointFor(path, search) {
    const base = DATA_ENDPOINTS[path];
    return base ? base + search : null;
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
    const response = await request('/web-api/session');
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
    loading = true;
    try {
        const { path, search } = parse(url);
        if (PROTECTED.has(path) && !auth.user) {
            return navigate('/login', { replace: true });
        }
        if (path === '/login' && auth.user) {
            return navigate('/dashboard', { replace: true });
        }

        const nextComponent = componentFor(path);
        if (page.component !== nextComponent) page.component = null;
        const endpoint = endpointFor(path, search);
        let payload = {};
        if (endpoint) {
            const response = await request(endpoint);
            if (response.status === 401) {
                auth.user = null;
                return navigate('/login', { replace: true });
            }
            if (!response.ok) throw new Error(`Gagal memuat data (${response.status}).`);
            payload = await response.json();
        }

        setProps({ ...payload, authUser: auth.user, csrf_token: auth.csrf });
        page.url = path + search;
        page.component = nextComponent;

        if (push) {
            const method = replace ? 'replaceState' : 'pushState';
            window.history[method]({ url: page.url }, '', page.url);
        }
        window.scrollTo({ top: 0 });
    } catch (error) {
        console.error(error);
        if (page.component === null) page.component = componentFor(parse(url).path);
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
    if (url.startsWith('/web-api')) return url;
    return `/web-api${url}`;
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
    reload: () => loadPage(window.location.pathname + window.location.search, { push: false }),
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
