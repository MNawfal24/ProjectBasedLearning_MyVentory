export function buildForecastChart({ actual, predicted, name, colors, areaGradient }) {
    const join = actual.length - 1; // hari aktual terakhir
    const last = actual.length + predicted.length - 1;

    return {
        series: [
            {
                name,
                type: 'line',
                smooth: 0.25,

                smoothMonotone: 'x',
                connectNulls: true,
                showSymbol: false,
                data: [...actual, ...predicted],
                lineStyle: { width: 2.5, color: colors.primary },
                itemStyle: { color: colors.primary, borderColor: colors.surface, borderWidth: 2 },
                areaStyle: { color: areaGradient },
                emphasis: { scale: 1.4 },
                markArea:
                    actual.length && predicted.length
                        ? {
                              silent: true,
                              animation: false,
                              itemStyle: { color: colors.muted, opacity: 0.1 },
                              label: { show: true, position: 'insideTop', color: colors.muted, fontSize: 10, formatter: 'Prediksi' },
                              data: [[{ xAxis: join }, { xAxis: last }]],
                          }
                        : undefined,
            },
        ],
    };
}
