import 'dart:math' as math;

import 'package:flutter/material.dart';

import 'app_theme.dart';

const _forecastColor = Color(0xFF7285D8);

class SalesForecastChart extends StatelessWidget {
  final Map<String, dynamic>? forecast;
  final bool loading;
  final String? error;
  final String scopeLabel;
  final VoidCallback onRetry;

  const SalesForecastChart({
    super.key,
    required this.forecast,
    required this.loading,
    required this.error,
    required this.scopeLabel,
    required this.onRetry,
  });

  static double _number(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '') ?? 0;
  }

  static String _currency(dynamic value) {
    final amount = _number(value).round().toString();
    final grouped = amount.replaceAllMapped(
      RegExp(r'\B(?=(\d{3})+(?!\d))'),
      (_) => '.',
    );
    return 'Rp $grouped';
  }

  static List<_ForecastPoint> _readPoints(dynamic data, String key) {
    if (data is! List) return const [];
    return data.whereType<Map>().map((row) {
      return _ForecastPoint(
        date: (row['date'] ?? '').toString(),
        value: _number(row[key]),
      );
    }).toList();
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    final summary = forecast?['summary'];
    final totalForecast =
        summary is Map ? summary['total_predicted_net_sales'] : null;
    final history = _readPoints(forecast?['recent_history'], 'net_sales');
    final predictions = _readPoints(
      forecast?['predictions'],
      'predicted_net_sales',
    );
    final requestedHorizon = _number(forecast?['horizon_days']).round();
    final horizon = requestedHorizon > 0
        ? requestedHorizon
        : (predictions.isEmpty ? 7 : predictions.length);
    final isGlobal = scopeLabel == 'Semua Outlet';

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.035),
            blurRadius: 14,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  color: AppTheme.primary.withValues(alpha: 0.09),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: const Icon(
                  Icons.show_chart_rounded,
                  color: AppTheme.primary,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      isGlobal
                          ? 'Global Sales Forecasting'
                          : 'Sales Forecasting',
                      style: TextStyle(
                        color: AppTheme.textPrimary,
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      'Penjualan aktual dan prediksi • $scopeLabel',
                      style: TextStyle(
                        color: AppTheme.textSecondary,
                        fontSize: 11,
                        fontFamily: textFamily,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 18),
          if (loading && forecast == null)
            const SizedBox(
              height: 220,
              child: Center(child: CircularProgressIndicator()),
            )
          else if (error != null && forecast == null)
            SizedBox(
              height: 220,
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      'Prediksi belum bisa dimuat',
                      style: TextStyle(
                        color: AppTheme.textPrimary,
                        fontWeight: FontWeight.w600,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      error!,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: AppTheme.textSecondary,
                        fontSize: 12,
                        fontFamily: textFamily,
                      ),
                    ),
                    TextButton(
                        onPressed: onRetry, child: const Text('Coba lagi')),
                  ],
                ),
              ),
            )
          else if (forecast == null)
            SizedBox(
              height: 220,
              child: Center(
                child: Text(
                  'Belum ada data prediksi penjualan.',
                  style: TextStyle(
                    color: AppTheme.textSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
            )
          else ...[
            if (totalForecast != null)
              Text(
                _currency(totalForecast),
                style: TextStyle(
                  color: AppTheme.textPrimary,
                  fontSize: 25,
                  fontWeight: FontWeight.w700,
                  fontFamily: textFamily,
                ),
              ),
            if (totalForecast != null) ...[
              const SizedBox(height: 3),
              Text(
                'Estimasi penjualan $horizon hari ke depan',
                style: TextStyle(
                  color: AppTheme.textSecondary,
                  fontSize: 11,
                  fontFamily: textFamily,
                ),
              ),
            ],
            const SizedBox(height: 14),
            if (history.isEmpty && predictions.isEmpty)
              SizedBox(
                height: 220,
                child: Center(
                  child: Text(
                    'Belum ada data untuk ditampilkan pada grafik.',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: AppTheme.textSecondary,
                      fontFamily: textFamily,
                    ),
                  ),
                ),
              )
            else
              _SalesForecastPlot(
                key: ValueKey<String>(
                  '$scopeLabel:${forecast?['history_end']}:${forecast?['model_version']}',
                ),
                history: history,
                predictions: predictions,
                height: 250,
                gridColor: AppTheme.textSecondary.withValues(alpha: 0.13),
                axisColor: AppTheme.textSecondary,
                actualColor: AppTheme.primary,
                forecastColor: _forecastColor,
                textFamily: textFamily,
              ),
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                _LegendDot(
                  color: AppTheme.primary,
                  label: 'Aktual',
                  textFamily: textFamily,
                ),
                const SizedBox(width: 20),
                _LegendDot(
                  color: _forecastColor,
                  label: 'Prediksi',
                  dashed: true,
                  textFamily: textFamily,
                ),
              ],
            ),
            if (error != null) ...[
              const SizedBox(height: 8),
              Text(
                'Pembaruan prediksi gagal: $error',
                style: TextStyle(
                  color: AppTheme.danger,
                  fontSize: 11,
                  fontFamily: textFamily,
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }
}

class _LegendDot extends StatelessWidget {
  final Color color;
  final String label;
  final String textFamily;
  final bool dashed;

  const _LegendDot({
    required this.color,
    required this.label,
    required this.textFamily,
    this.dashed = false,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        if (dashed)
          SizedBox(
            width: 16,
            child: CustomPaint(
              size: const Size(16, 2),
              painter: _DashedLinePainter(color: color),
            ),
          )
        else
          Container(width: 16, height: 2, color: color),
        const SizedBox(width: 6),
        Text(
          label,
          style: TextStyle(
            color: AppTheme.textSecondary,
            fontSize: 11,
            fontFamily: textFamily,
          ),
        ),
      ],
    );
  }
}

class _ForecastPoint {
  final String date;
  final double value;

  const _ForecastPoint({required this.date, required this.value});
}

class _SalesForecastPlot extends StatefulWidget {
  final List<_ForecastPoint> history;
  final List<_ForecastPoint> predictions;
  final double height;
  final Color gridColor;
  final Color axisColor;
  final Color actualColor;
  final Color forecastColor;
  final String textFamily;

  const _SalesForecastPlot({
    super.key,
    required this.history,
    required this.predictions,
    required this.height,
    required this.gridColor,
    required this.axisColor,
    required this.actualColor,
    required this.forecastColor,
    required this.textFamily,
  });

  @override
  State<_SalesForecastPlot> createState() => _SalesForecastPlotState();
}

class _SalesForecastPlotState extends State<_SalesForecastPlot> {
  int? _selectedIndex;

  bool _samePoints(List<_ForecastPoint> first, List<_ForecastPoint> second) {
    if (first.length != second.length) return false;
    for (var index = 0; index < first.length; index++) {
      if (first[index].date != second[index].date ||
          first[index].value != second[index].value) {
        return false;
      }
    }
    return true;
  }

  @override
  void didUpdateWidget(covariant _SalesForecastPlot oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!_samePoints(oldWidget.history, widget.history) ||
        !_samePoints(oldWidget.predictions, widget.predictions)) {
      _selectedIndex = null;
    }
  }

  List<_ForecastPoint> get _points => [
        ...widget.history,
        ...widget.predictions,
      ];

  void _selectPoint(double x, double width) {
    final points = _points;
    if (points.isEmpty) return;
    final chartWidth = math.max(
      1.0,
      width -
          _SalesForecastPainter.leftPadding -
          _SalesForecastPainter.rightPadding,
    );
    final fraction = ((x - _SalesForecastPainter.leftPadding) / chartWidth)
        .clamp(0.0, 1.0)
        .toDouble();
    final index = (fraction * (points.length - 1))
        .round()
        .clamp(0, points.length - 1)
        .toInt();
    setState(() => _selectedIndex = index);
  }

  @override
  Widget build(BuildContext context) {
    final points = _points;
    final selectedPoint = _selectedIndex != null &&
            _selectedIndex! >= 0 &&
            _selectedIndex! < points.length
        ? points[_selectedIndex!]
        : null;
    final selectedIsPrediction =
        selectedPoint != null && _selectedIndex! >= widget.history.length;
    final selectionColor = selectedPoint == null
        ? widget.axisColor
        : selectedIsPrediction
            ? widget.forecastColor
            : widget.actualColor;
    final selectionLabel = selectedPoint == null
        ? 'Ketuk grafik untuk melihat nilai'
        : '${_SalesForecastPainter.dateLabel(selectedPoint.date)}  •  '
            '${selectedIsPrediction ? 'Prediksi' : 'Aktual'}  •  '
            '${SalesForecastChart._currency(selectedPoint.value)}';

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          height: 26,
          child: Align(
            alignment: Alignment.centerRight,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
              decoration: BoxDecoration(
                color: selectedPoint == null
                    ? Colors.transparent
                    : selectionColor.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(9),
              ),
              child: Text(
                selectionLabel,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  color: selectionColor,
                  fontSize: 10,
                  fontWeight: FontWeight.w600,
                  fontFamily: widget.textFamily,
                ),
              ),
            ),
          ),
        ),
        SizedBox(
          height: widget.height,
          width: double.infinity,
          child: LayoutBuilder(
            builder: (context, constraints) {
              return GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTapDown: (details) => _selectPoint(
                  details.localPosition.dx,
                  constraints.maxWidth,
                ),
                onPanStart: (details) => _selectPoint(
                  details.localPosition.dx,
                  constraints.maxWidth,
                ),
                onPanUpdate: (details) => _selectPoint(
                  details.localPosition.dx,
                  constraints.maxWidth,
                ),
                key: const ValueKey('sales-forecast-plot'),
                child: CustomPaint(
                  size: Size(constraints.maxWidth, widget.height),
                  painter: _SalesForecastPainter(
                    history: widget.history,
                    predictions: widget.predictions,
                    gridColor: widget.gridColor,
                    axisColor: widget.axisColor,
                    actualColor: widget.actualColor,
                    forecastColor: widget.forecastColor,
                    selectedIndex: _selectedIndex,
                  ),
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}

class _SalesForecastPainter extends CustomPainter {
  static const double leftPadding = 48;
  static const double rightPadding = 8;

  final List<_ForecastPoint> history;
  final List<_ForecastPoint> predictions;
  final Color gridColor;
  final Color axisColor;
  final Color actualColor;
  final Color forecastColor;
  final int? selectedIndex;

  const _SalesForecastPainter({
    required this.history,
    required this.predictions,
    required this.gridColor,
    required this.axisColor,
    required this.actualColor,
    required this.forecastColor,
    required this.selectedIndex,
  });

  @override
  void paint(Canvas canvas, Size size) {
    const left = leftPadding;
    const right = rightPadding;
    const top = 12.0;
    const bottom = 36.0;
    final width = math.max(0.0, size.width - left - right);
    final height = math.max(0.0, size.height - top - bottom);
    final chart = Rect.fromLTWH(left, top, width, height);
    final values =
        [...history, ...predictions].map((point) => point.value).toList();
    if (values.isEmpty || width <= 0 || height <= 0) return;

    final maxValue = values.reduce((a, b) => a > b ? a : b);
    final minValue = values.reduce((a, b) => a < b ? a : b);
    final spread = math.max(maxValue - minValue, maxValue * 0.12);
    final low = math.max(0.0, minValue - spread * 0.18).toDouble();
    final high = math.max(low + 1, maxValue + spread * 0.18).toDouble();
    final gridPaint = Paint()
      ..color = gridColor
      ..strokeWidth = 1;
    for (var index = 0; index < 4; index++) {
      final fraction = index / 3;
      final y = chart.top + chart.height * fraction;
      canvas.drawLine(Offset(chart.left, y), Offset(chart.right, y), gridPaint);
      final amount = high - (high - low) * fraction;
      final painter = TextPainter(
        text: TextSpan(
          text: _compactAmount(amount),
          style: TextStyle(
            color: axisColor,
            fontSize: 9,
            fontWeight: FontWeight.w500,
          ),
        ),
        textDirection: TextDirection.ltr,
      )..layout(maxWidth: left - 8);
      painter.paint(
        canvas,
        Offset(left - painter.width - 8, y - painter.height / 2),
      );
    }

    final totalPoints = history.length + predictions.length;
    Offset pointAt(int index, double value) {
      final x = totalPoints == 1
          ? chart.left + chart.width / 2
          : chart.left + chart.width * index / (totalPoints - 1);
      final y = chart.bottom - ((value - low) / (high - low)) * chart.height;
      return Offset(x, y);
    }

    final actualPoints = [
      for (var i = 0; i < history.length; i++) pointAt(i, history[i].value),
    ];
    final futurePoints = [
      for (var i = 0; i < predictions.length; i++)
        pointAt(history.length + i, predictions[i].value),
    ];
    final allPoints = [...actualPoints, ...futurePoints];
    final actualPath = _smoothPath(
      allPoints,
      0,
      math.max(0, history.length - 1).toInt(),
    );
    final forecastPath = _smoothPath(
      allPoints,
      math.max(0, history.length - 1).toInt(),
      math.max(0, allPoints.length - 1).toInt(),
    );
    final forecastPoints = [
      if (history.isNotEmpty) actualPoints.last,
      ...futurePoints,
    ];
    _drawArea(canvas, actualPath, actualPoints, chart, actualColor, 0.17);
    _drawArea(canvas, forecastPath, forecastPoints, chart, forecastColor, 0.09);
    canvas.drawPath(
      actualPath,
      Paint()
        ..color = actualColor
        ..strokeWidth = 2.8
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );
    _drawDashedPath(
      canvas,
      forecastPath,
      Paint()
        ..color = forecastColor
        ..strokeWidth = 2.4
        ..style = PaintingStyle.stroke
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );

    if (actualPoints.isNotEmpty) {
      final boundaryX = futurePoints.isEmpty
          ? actualPoints.last.dx
          : (actualPoints.last.dx + futurePoints.first.dx) / 2;
      _drawDashedPath(
        canvas,
        Path()
          ..moveTo(boundaryX, chart.top)
          ..lineTo(boundaryX, chart.bottom),
        Paint()
          ..color = forecastColor.withValues(alpha: 0.5)
          ..strokeWidth = 1
          ..style = PaintingStyle.stroke,
      );
      for (final point in actualPoints) {
        canvas.drawCircle(
          point,
          2.8,
          Paint()..color = Colors.white,
        );
        canvas.drawCircle(point, 1.8, Paint()..color = actualColor);
      }
      canvas.drawCircle(
        actualPoints.last,
        4,
        Paint()
          ..color = Colors.white
          ..style = PaintingStyle.fill,
      );
      canvas.drawCircle(actualPoints.last, 2.2, Paint()..color = actualColor);
    }

    if (selectedIndex != null &&
        selectedIndex! >= 0 &&
        selectedIndex! < allPoints.length) {
      final selected = allPoints[selectedIndex!];
      final selectedColor =
          selectedIndex! < history.length ? actualColor : forecastColor;
      _drawDashedPath(
        canvas,
        Path()
          ..moveTo(selected.dx, chart.top)
          ..lineTo(selected.dx, chart.bottom),
        Paint()
          ..color = selectedColor.withValues(alpha: 0.6)
          ..strokeWidth = 1.2
          ..style = PaintingStyle.stroke,
      );
      canvas.drawCircle(selected, 7, Paint()..color = Colors.white);
      canvas.drawCircle(selected, 4, Paint()..color = selectedColor);
    }

    final labels = <String>[];
    final labelXs = <double>[];
    if (history.isNotEmpty) {
      labels.add(history.first.date);
      labelXs.add(chart.left);
      labels.add(history.last.date);
      labelXs.add(actualPoints.last.dx);
    }
    if (predictions.isNotEmpty) {
      labels.add(predictions.last.date);
      labelXs.add(pointAt(totalPoints - 1, predictions.last.value).dx);
    }
    for (var i = 0; i < labels.length; i++) {
      final painter = TextPainter(
        text: TextSpan(
          text: dateLabel(labels[i]),
          style: TextStyle(color: forecastColor, fontSize: 9),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      final x = (labelXs[i] - painter.width / 2)
          .clamp(chart.left, chart.right - painter.width)
          .toDouble();
      painter.paint(canvas, Offset(x, chart.bottom + 7));
    }
  }

  static Path _smoothPath(
    List<Offset> points,
    int startSegment,
    int endSegment,
  ) {
    final path = Path();
    if (points.isEmpty) return path;
    final start = startSegment.clamp(0, points.length - 1).toInt();
    final end = endSegment.clamp(start, points.length - 1).toInt();
    path.moveTo(points[start].dx, points[start].dy);

    for (var index = start; index < end; index++) {
      final previous = index == 0 ? points[index] : points[index - 1];
      final current = points[index];
      final next = points[index + 1];
      final following =
          index + 2 < points.length ? points[index + 2] : points[index + 1];
      final control1 = current + (next - previous) / 6;
      final control2 = next - (following - current) / 6;
      path.cubicTo(
        control1.dx,
        control1.dy,
        control2.dx,
        control2.dy,
        next.dx,
        next.dy,
      );
    }
    return path;
  }

  static void _drawArea(
    Canvas canvas,
    Path line,
    List<Offset> points,
    Rect chart,
    Color color,
    double opacity,
  ) {
    if (points.length < 2) return;
    final area = Path.from(line)
      ..lineTo(points.last.dx, chart.bottom)
      ..lineTo(points.first.dx, chart.bottom)
      ..close();
    canvas.drawPath(
      area,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            color.withValues(alpha: opacity),
            color.withValues(alpha: 0.01),
          ],
        ).createShader(chart),
    );
  }

  static void _drawDashedPath(Canvas canvas, Path path, Paint paint) {
    for (final metric in path.computeMetrics()) {
      var distance = 0.0;
      while (distance < metric.length) {
        final end = math.min(distance + 6, metric.length).toDouble();
        canvas.drawPath(metric.extractPath(distance, end), paint);
        distance += 10;
      }
    }
  }

  static String _compactAmount(double value) {
    if (value.abs() >= 1000000000) {
      return '${(value / 1000000000).toStringAsFixed(1)}m';
    }
    if (value.abs() >= 1000000) {
      return '${(value / 1000000).toStringAsFixed(value.abs() >= 10000000 ? 0 : 1)}jt';
    }
    if (value.abs() >= 1000) {
      return '${(value / 1000).toStringAsFixed(value.abs() >= 10000 ? 0 : 1)}rb';
    }
    return value.round().toString();
  }

  static String dateLabel(String date) {
    final parts = date.split('-');
    return parts.length == 3 ? '${parts[2]}/${parts[1]}' : date;
  }

  @override
  bool shouldRepaint(covariant _SalesForecastPainter oldDelegate) {
    return oldDelegate.history != history ||
        oldDelegate.predictions != predictions ||
        oldDelegate.gridColor != gridColor ||
        oldDelegate.axisColor != axisColor ||
        oldDelegate.actualColor != actualColor ||
        oldDelegate.forecastColor != forecastColor ||
        oldDelegate.selectedIndex != selectedIndex;
  }
}

class _DashedLinePainter extends CustomPainter {
  final Color color;

  const _DashedLinePainter({required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 2;
    for (double x = 0; x < size.width; x += 5) {
      canvas.drawLine(
          Offset(x, 1), Offset(math.min(x + 3, size.width), 1), paint);
    }
  }

  @override
  bool shouldRepaint(covariant _DashedLinePainter oldDelegate) =>
      oldDelegate.color != color;
}
