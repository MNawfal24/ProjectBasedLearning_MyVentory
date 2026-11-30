<script setup>
import { graphic } from 'echarts/core';
import { computed } from 'vue';
import { VChart } from '../echarts';
import { formatCompact, formatDate, formatNumber, formatShortDate } from '../format';
import { useChartColors, useTheme } from '../ui';

const props = defineProps({
    forecast: { type: Object, required: true },
    height: { type: Number, default: 300 },
});

const colors = useChartColors();
const { isDark } = useTheme();

const history = computed(() => props.forecast?.recent_history ?? []);
const predicted = computed(() => props.forecast?.predictions ?? []);
const chartPoints = computed(() => [...history.value, ...predicted.value]);
const labelInterval = computed(() => Math.max(0, Math.ceil(chartPoints.value.length / 5) - 1));
const summary = computed(
    () => `Permintaan harian dengan ${history.value.length} hari aktual dan ${predicted.value.length} hari prediksi.`,
);

function withAlpha(hex, alpha) {
    const value = hex.replace('#', '');
    if (value.length !== 6) return hex;
    return `rgba(${parseInt(value.slice(0, 2), 16)}, ${parseInt(value.slice(2, 4), 16)}, ${parseInt(value.slice(4, 6), 16)}, ${alpha})`;
}

// Posisi (0..1) hari aktual terakhir di sepanjang sumbu X; boundaryGap=false jadi titik tersebar merata.
const joinRatio = computed(() => {
    const last = chartPoints.value.length - 1;
    return last > 0 && history.value.length ? (history.value.length - 1) / last : 1;
});

// Aktual (garis solid) dan prediksi (garis putus-putus) memakai DATA PENUH yang sama, sehingga
// kurvanya identik dan lengkungan di titik 0 tidak terputus. Yang membedakan hanya bagian mana
// yang terlihat: gradien horizontal dengan stop ganda di offset yang sama = pergantian tegas.
function splitGradient(beforeColor, afterColor) {
    const at = joinRatio.value;
    return new graphic.LinearGradient(0, 0, 1, 0, [
        { offset: 0, color: beforeColor },
        { offset: at, color: beforeColor },
        { offset: at, color: afterColor },
        { offset: 1, color: afterColor },
    ]);
}

const transparent = (hex) => withAlpha(hex, 0);

// Garis solid: biru sampai hari aktual terakhir, lalu hilang.
const actualLineColor = computed(() => splitGradient(colors.value.primary, transparent(colors.value.primary)));
// Garis putus-putus: hilang sampai hari aktual terakhir, lalu abu-abu.
const predictionLineColor = computed(() => splitGradient(transparent(colors.value.muted), colors.value.muted));
// Area di bawah kurva: biru muda untuk aktual, abu-abu muda untuk prediksi.
const areaColor = computed(() =>
    splitGradient(withAlpha(colors.value.primary, 0.14), withAlpha(colors.value.muted, 0.14)),
);

function tooltip(params) {
    // Aktual/prediksi ditentukan dari indeks hari, karena hanya ada satu garis menyambung.
    const index = params[0].dataIndex;
    const point = chartPoints.value[index];
    const isActual = index < history.value.length;
    const name = isActual ? 'Aktual' : 'Prediksi';
    const value = isActual ? point.qty : point.predicted_qty;
    const label = isDark.value ? '#9aa7c2' : '#a7b2c6';

    return `
        <p style="font-size:10px;letter-spacing:0.08em;text-transform:uppercase;color:${label}">${name}</p>
        <p style="margin-top:4px;font-size:17px;font-weight:600;color:#ffffff">${formatNumber(value)} unit</p>
        <p style="margin-top:2px;font-size:11px;color:${label}">${formatDate(point.date)}</p>
    `;
}

const option = computed(() => {
    const join = history.value.length - 1; // indeks hari aktual terakhir
    const fullData = [...history.value.map((point) => point.qty), ...predicted.value.map((point) => point.predicted_qty)];

    return {
        animationDuration: 400,
        grid: { left: 0, right: 8, top: 20, bottom: 0, containLabel: true },
        tooltip: {
            trigger: 'axis',
            backgroundColor: isDark.value ? '#20315f' : '#0f1b3d',
            borderWidth: 0,
            padding: [10, 14],
            textStyle: { color: '#ffffff', fontSize: 12 },
            extraCssText: 'border-radius:10px;box-shadow:0 12px 28px -18px rgba(15,27,61,0.7);',
            axisPointer: { type: 'line', lineStyle: { color: colors.value.primary, width: 1 }, label: { show: false } },
            formatter: tooltip,
        },
        xAxis: {
            type: 'category',
            boundaryGap: false,
            data: chartPoints.value.map((point) => point.date),
            axisLine: { show: false },
            axisTick: { show: false },
            axisLabel: {
                color: colors.value.muted,
                fontSize: 11,
                margin: 14,
                interval: labelInterval.value,
                formatter: (value) => formatShortDate(value).replace(/^0/, ''),
            },
            splitLine: { show: false },
        },
        yAxis: {
            type: 'value',
            min: 0,
            splitNumber: 4,
            axisLine: { show: false },
            axisTick: { show: false },
            axisLabel: { color: colors.value.muted, fontSize: 10, margin: 10, formatter: (value) => formatCompact(value) },
            splitLine: { lineStyle: { color: colors.value.line, type: [4, 4] } },
        },
        series: [
            {
                name: 'Aktual',
                type: 'line',
                smooth: 0.25,
                smoothMonotone: 'x', // lembah di 0 tetap membulat, tidak menembus di bawah 0
                showSymbol: false,
                data: fullData,
                lineStyle: { width: 2.5, color: actualLineColor.value },
                areaStyle: { color: areaColor.value },
                // Titik hover hanya muncul di bagian aktual.
                symbolSize: (_, params) => (params.dataIndex <= join ? 6 : 0),
                itemStyle: { color: colors.value.primary, borderColor: colors.value.surface, borderWidth: 2 },
                emphasis: { scale: 1.4 },
                z: 2,
            },
            {
                name: 'Prediksi',
                type: 'line',
                smooth: 0.25,
                smoothMonotone: 'x',
                showSymbol: false,
                data: fullData,
                lineStyle: { width: 1.5, type: [2, 4], color: predictionLineColor.value },
                // Titik hover hanya muncul di bagian prediksi.
                symbolSize: (_, params) => (params.dataIndex > join ? 6 : 0),
                itemStyle: { color: colors.value.muted, borderColor: colors.value.surface, borderWidth: 2 },
                emphasis: { scale: 1.4 },
                z: 1,
            },
        ],
    };
});
</script>

<template>
    <div>
        <div v-if="!chartPoints.length" class="flex items-center justify-center text-body text-muted" :style="{ height: `${height}px` }">
            Belum ada data permintaan.
        </div>
        <template v-else>
            <div v-if="history.length && predicted.length" class="mb-2 flex items-center gap-4 text-muted" style="font-size: 11px">
                <span class="inline-flex items-center gap-1.5">
                    <span class="inline-block w-4" :style="{ borderTop: `2.5px solid ${colors.primary}` }" />Aktual
                </span>
                <span class="inline-flex items-center gap-1.5">
                    <span class="inline-block w-4" :style="{ borderTop: `2px dotted ${colors.muted}` }" />Prediksi
                </span>
            </div>
            <VChart :option="option" autoresize :style="{ height: `${height}px` }" role="img" :aria-label="summary" />
        </template>
    </div>
</template>
