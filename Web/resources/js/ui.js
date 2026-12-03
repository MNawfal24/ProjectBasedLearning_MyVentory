import { router } from '@inertiajs/vue3';
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';

const STORAGE_KEY = 'myventory-theme';

const isDark = ref(document.documentElement.classList.contains('dark'));

export function useTheme() {
    function toggle() {
        isDark.value = !isDark.value;
        document.documentElement.classList.toggle('dark', isDark.value);
        localStorage.setItem(STORAGE_KEY, isDark.value ? 'dark' : 'light');
    }

    return { isDark, toggle };
}

/**
 * Canvas colours for the charts. ECharts cannot read CSS variables, so the
 * palette is resolved from the stylesheet and recomputed when the theme flips.
 */
export function useChartColors() {
    const { isDark } = useTheme();

    return computed(() => {
        isDark.value;

        const style = getComputedStyle(document.documentElement);
        const read = (name, fallback) => style.getPropertyValue(name).trim() || fallback;

        return {
            ink: read('--color-ink', '#111827'),
            muted: read('--color-muted', '#5b6474'),
            line: read('--color-line', '#e2e8f2'),
            surface: read('--color-surface', '#ffffff'),
            primary: read('--color-primary', '#1e5aef'),
            accent: read('--color-accent', '#a14a08'),
            danger: read('--color-danger', '#b91c1c'),
        };
    });
}

/**
 * Re-fetch the given Inertia props on an interval so data changed by another
 * client (e.g. stock intake on the mobile app) shows up without a manual
 * refresh. Pauses while the tab is hidden and never overlaps a request.
 */
export function useAutoRefresh(only, intervalMs = 15000) {
    let timer = null;
    let busy = false;

    const tick = () => {
        if (busy || document.visibilityState !== 'visible') {
            return;
        }

        busy = true;
        router.reload({
            only,
            preserveScroll: true,
            preserveState: true,
            onFinish: () => {
                busy = false;
            },
        });
    };

    const onVisibilityChange = () => {
        if (document.visibilityState === 'visible') {
            tick();
        }
    };

    onMounted(() => {
        timer = window.setInterval(tick, intervalMs);
        document.addEventListener('visibilitychange', onVisibilityChange);
    });

    onBeforeUnmount(() => {
        if (timer !== null) {
            window.clearInterval(timer);
        }
        document.removeEventListener('visibilitychange', onVisibilityChange);
    });
}

/**
 * Inertia visit helper that keeps the current query string for keys not in `changes`.
 */
export function visitWith(params) {
    const query = { ...Object.fromEntries(new URLSearchParams(window.location.search)), ...params };
    Object.keys(query).forEach((key) => {
        if (query[key] === null || query[key] === '' || query[key] === undefined) {
            delete query[key];
        }
    });

    router.get(window.location.pathname, query, { preserveState: true, preserveScroll: true, replace: true });
}
