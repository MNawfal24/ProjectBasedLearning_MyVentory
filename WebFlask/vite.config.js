import { fileURLToPath, URL } from 'node:url';
import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
    plugins: [
        vue({
            template: {
                transformAssetUrls: { base: null, includeAbsolute: false },
            },
        }),
        tailwindcss(),
    ],
    resolve: {
        alias: {
            '@': fileURLToPath(new URL('./resources/js', import.meta.url)),
            '@inertiajs/vue3': fileURLToPath(new URL('./resources/js/lib/inertia.js', import.meta.url)),
        },
    },
    build: {
        outDir: 'static/dist',
        emptyOutDir: true,
        manifest: true,
        rollupOptions: {
            input: 'resources/js/app.js',
        },
    },
    server: {
        port: 5173,
        proxy: {
            '/api/v1': 'http://127.0.0.1:5000',
            '/web-api': 'http://127.0.0.1:5000',
        },
    },
});
