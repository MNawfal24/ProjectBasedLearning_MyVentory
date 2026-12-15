import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'package:myventory/core/app_state.dart';
import 'package:myventory/core/network/api_client.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/injection_container.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'package:myventory/widgets/stat_card.dart';

class DashboardPage extends StatefulWidget {
  final InventoryStore store;
  final VoidCallback onOpenProducts;

  const DashboardPage({
    super.key,
    required this.store,
    required this.onOpenProducts,
  });

  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  static const _periods = [7, 30, 90];

  Map<String, dynamic>? _summary;
  bool _loadingSummary = false;
  String? _loadError;

  int _days = 30;
  bool _barChart = false;
  int _activePoint = 0;

  /// Outlet yang terakhir diminta ke server; dipakai untuk memuat ulang ringkasan
  /// ketika outlet diganti lewat pemilih outlet.
  String? _requestedOutletId;
  String? _pendingOutletId;
  String? _forecastScope;

  @override
  void initState() {
    super.initState();
    widget.store.addListener(_onStoreChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        notificationCenter.refresh();
        _loadSummary();
      }
    });
  }

  @override
  void dispose() {
    widget.store.removeListener(_onStoreChanged);
    super.dispose();
  }

  void _onStoreChanged() {
    final outletId = widget.store.selectedOutletId;
    if (!mounted || outletId == null || _requestedOutletId == null) return;
    if (outletId == _requestedOutletId) {
      _pendingOutletId = null;
      return;
    }
    if (_loadingSummary) {
      _pendingOutletId = outletId;
    } else {
      _loadSummary(reloadProducts: false);
    }
  }

  Future<void> _loadSummary({bool reloadProducts = true}) async {
    setState(() {
      _loadingSummary = true;
      _loadError = null;
    });
    try {
      if (reloadProducts) {
        await widget.store.load(page: 1);
        await widget.store.loadAllProducts();
      }

      final outletId = widget.store.selectedOutletId;
      _requestedOutletId = outletId;
      final summary = await widget.store.fetchDashboardSummary(
        days: _days,
        outletId: outletId,
      );
      // Forecast hanya bergantung pada outlet, bukan periode. Muat ulang saat
      // scope berganti, belum ada data, atau percobaan sebelumnya gagal.
      final scope = outletId ?? InventoryStore.allOutletsId;
      if (_forecastScope != scope ||
          widget.store.salesForecast == null ||
          widget.store.salesForecastError != null) {
        _forecastScope = scope;
        await widget.store.fetchSalesForecast(outletId: outletId);
      }
      if (mounted) {
        setState(() {
          _summary = summary;
          _activePoint = math.max(0, _dailyPoints.length - 1);
        });
      }
    } catch (e) {
      if (mounted) setState(() => _loadError = ApiClient.errorFrom(e).message);
    } finally {
      if (mounted) {
        setState(() => _loadingSummary = false);
        final pendingOutletId = _pendingOutletId;
        _pendingOutletId = null;
        if (pendingOutletId != null && pendingOutletId != _requestedOutletId) {
          _loadSummary(reloadProducts: false);
        }
      }
    }
  }

  // ---------- data helpers ----------

  double _toDouble(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '') ?? 0;
  }

  int _toInt(dynamic value) {
    if (value is num) return value.round();
    return int.tryParse(value?.toString() ?? '') ?? 0;
  }

  Map<String, dynamic>? _map(dynamic value) =>
      value is Map ? Map<String, dynamic>.from(value) : null;

  double _kpiValue(String key) {
    final kpis = _map(_summary?['kpis']);
    final entry = _map(kpis?[key]);
    return _toDouble(entry?['value']);
  }

  double? _kpiChange(String key) {
    final kpis = _map(_summary?['kpis']);
    final entry = _map(kpis?[key]);
    final change = entry?['change_pct'];
    if (change == null) return null;
    return _toDouble(change);
  }

  int get _productCount {
    final inventory = _map(_summary?['inventory']);
    final count = _toInt(inventory?['products']);
    return count > 0 ? count : widget.store.totalProducts;
  }

  int get _lowStockCount {
    final inventory = _map(_summary?['inventory']);
    final count = _toInt(inventory?['low_stock_count']);
    return count > 0 ? count : widget.store.totalLowStock;
  }

  List<Map<String, dynamic>> get _dailyPoints {
    final daily = _summary?['daily'];
    if (daily is! List) return const [];
    return daily.whereType<Map>().map((row) {
      return {
        'label': (row['date'] ?? '').toString(),
        'value': _toDouble(row['revenue']),
        'transactions': _toInt(row['transactions']),
      };
    }).toList();
  }

  String _grouped(num value) {
    final digits = value.round().abs().toString();
    final buffer = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) buffer.write('.');
      buffer.write(digits[i]);
    }
    return '${value < 0 ? '-' : ''}$buffer';
  }

  String _currency(dynamic value) => 'Rp ${_grouped(_toDouble(value))}';

  List<Map<String, dynamic>> get _forecastPoints {
    final predictions = widget.store.salesForecast?['predictions'];
    if (predictions is! List) return const [];
    return predictions.whereType<Map>().map((row) {
      return {
        'label': (row['date'] ?? '').toString(),
        'value': _toDouble(row['predicted_net_sales']),
      };
    }).toList();
  }

  /// Satu garis waktu: aktual lalu prediksi. Prediksi yang tanggalnya sudah
  /// tercakup data aktual dibuang agar tidak menimpa hari bertransaksi.
  List<Map<String, dynamic>> get _combinedPoints {
    final actual = _dailyPoints;
    final lastActual = actual.isEmpty ? null : '${actual.last['label']}';
    final forecast = _forecastPoints
        .where((point) =>
            lastActual == null ||
            '${point['label']}'.compareTo(lastActual) > 0)
        .map((point) => {...point, 'forecast': true, 'transactions': null});
    return [
      ...actual.map((point) => {...point, 'forecast': false}),
      ...forecast,
    ];
  }

  static const _months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'Mei',
    'Jun',
    'Jul',
    'Agu',
    'Sep',
    'Okt',
    'Nov',
    'Des',
  ];

  String _shortDate(String raw) {
    final parts = raw.split('-');
    if (parts.length != 3) return raw;
    final month = int.tryParse(parts[1]);
    final day = int.tryParse(parts[2]);
    if (month == null || day == null || month < 1 || month > 12) return raw;
    return '$day ${_months[month - 1]}';
  }

  String _timeOf(String raw) {
    final parsed = DateTime.tryParse(raw)?.toLocal();
    if (parsed == null) return '';
    final hh = parsed.hour.toString().padLeft(2, '0');
    final mm = parsed.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }

  String _userName() {
    final name = authController.user?['name']?.toString().trim();
    return (name == null || name.isEmpty) ? 'Pengguna' : name;
  }

  // ---------- UI ----------

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: Listenable.merge([widget.store, notificationCenter]),
      builder: (context, _) {
        return Container(
          decoration: BoxDecoration(
              gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: context.appPageGradient,
          )),
          child: SafeArea(
            bottom: false,
            child: RefreshIndicator(
              onRefresh: () => _loadSummary(),
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 120),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    _buildHeader(context),
                    if (_loadError != null) ...[
                      const SizedBox(height: 12),
                      _buildErrorBanner(context),
                    ],
                    const SizedBox(height: 18),
                    _buildOverviewHeader(context),
                    const SizedBox(height: 10),
                    _buildOutletChips(context),
                    const SizedBox(height: 16),
                    _buildKpiGrid(context),
                    const SizedBox(height: 18),
                    _buildAnalyticsCard(context),
                    const SizedBox(height: 22),
                    _buildRecentTransactions(context),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _buildHeader(BuildContext context) {
    final alerts = notificationCenter.unread;
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Welcome back',
                style: TextStyle(
                  fontSize: 12,
                  height: 1.3,
                  color: context.appTextSecondary,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                _userName(),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: 16,
                  height: 1.3,
                  fontWeight: FontWeight.w700,
                  color: context.appTextPrimary,
                ),
              ),
            ],
          ),
        ),
        if (_loadingSummary)
          const Padding(
            padding: EdgeInsets.only(right: 10),
            child: SizedBox(
              width: 18,
              height: 18,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
          ),
        Semantics(
          label: 'Notifikasi stok',
          button: true,
          child: InkWell(
            onTap: () => _openAlerts(context),
            borderRadius: BorderRadius.circular(999),
            child: Container(
              width: 40,
              height: 40,
              decoration: BoxDecoration(
                color: context.appSurface,
                shape: BoxShape.circle,
                border: Border.all(
                  color: context.appBorder.withValues(alpha: 0.4),
                ),
              ),
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Center(
                    child: Icon(
                      Icons.notifications_none_rounded,
                      size: 20,
                      color: context.appTextPrimary,
                    ),
                  ),
                  if (alerts > 0)
                    Positioned(
                      top: 2,
                      right: 2,
                      child: Container(
                        constraints: const BoxConstraints(minWidth: 16),
                        height: 16,
                        padding: const EdgeInsets.symmetric(horizontal: 4),
                        decoration: const BoxDecoration(
                          color: AppTheme.danger,
                          shape: BoxShape.circle,
                        ),
                        alignment: Alignment.center,
                        child: Text(
                          alerts > 9 ? '9+' : '$alerts',
                          style: const TextStyle(
                            fontSize: 9,
                            height: 1,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildErrorBanner(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppTheme.danger.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
      ),
      child: Text(
        'Gagal memuat ringkasan: $_loadError\nTarik ke bawah untuk mencoba lagi.',
        style: const TextStyle(fontSize: 12, color: AppTheme.danger),
      ),
    );
  }

  Widget _buildOverviewHeader(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Text(
            'Overview',
            style: TextStyle(
              fontSize: 22,
              height: 1.2,
              fontWeight: FontWeight.w800,
              letterSpacing: -0.3,
              color: context.appTextPrimary,
            ),
          ),
        ),
        Container(
          padding: const EdgeInsets.all(3),
          decoration: BoxDecoration(
            color: context.appSurface,
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: context.appBorder.withValues(alpha: 0.5)),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: _periods.map((days) {
              final active = days == _days;
              return GestureDetector(
                onTap: () {
                  if (_days == days) return;
                  setState(() {
                    _days = days;
                    _activePoint = 0;
                  });
                  _loadSummary(reloadProducts: false);
                },
                child: Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: active ? AppTheme.primary : Colors.transparent,
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    '$days H',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: active ? Colors.white : context.appTextSecondary,
                    ),
                  ),
                ),
              );
            }).toList(),
          ),
        ),
      ],
    );
  }

  Widget _buildOutletChips(BuildContext context) {
    final outlets = widget.store.outlets;
    if (outlets.isEmpty) return const SizedBox.shrink();
    final selected = widget.store.isAllOutlets
        ? InventoryStore.allOutletsId
        : widget.store.selectedOutletId;
    return SizedBox(
      height: 34,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: outlets.length + 1,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, index) {
          final isAll = index == 0;
          final outlet = isAll ? null : outlets[index - 1];
          final id = isAll ? InventoryStore.allOutletsId : outlet!.id;
          final active = id == selected;
          return GestureDetector(
            onTap: () => widget.store.selectOutlet(id),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: active ? context.appBlueTint : context.appSurface,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(
                  color: active
                      ? context.appBlueSoft
                      : context.appBorder.withValues(alpha: 0.6),
                ),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  if (isAll) ...[
                    Icon(
                      Icons.storefront_outlined,
                      size: 16,
                      color:
                          active ? AppTheme.primary : context.appTextSecondary,
                    ),
                    const SizedBox(width: 6),
                  ],
                  Text(
                    isAll ? 'All Outlets' : outlet!.code,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color:
                          active ? AppTheme.primary : context.appTextSecondary,
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  String? _deltaText(String key, {required bool perPeriod}) {
    final change = _kpiChange(key);
    if (change == null) return null;
    final sign = change >= 0 ? '+' : '';
    return '$sign${change.toStringAsFixed(1)}% vs ${perPeriod ? 'periode lalu' : 'sebelumnya'}';
  }

  Widget _buildKpiGrid(BuildContext context) {
    final itemsSold = _kpiValue('items_sold');
    final revenue = _kpiValue('revenue');
    return GridView.count(
      crossAxisCount: 2,
      crossAxisSpacing: 12,
      mainAxisSpacing: 12,
      childAspectRatio: 1.32,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      children: [
        StatCard(
          title: 'Total Sales',
          value: '${_grouped(itemsSold)} pcs',
          subtitle: 'Item terjual',
          icon: Icons.shopping_bag_outlined,
          color: AppTheme.brandBlue,
          filled: true,
          delta: _deltaText('items_sold', perPeriod: true),
          deltaPositive: (_kpiChange('items_sold') ?? 0) >= 0,
        ),
        StatCard(
          title: 'Revenue',
          value: _currency(revenue),
          subtitle: 'Pendapatan',
          icon: Icons.payments_outlined,
          color: AppTheme.primary,
          delta: _deltaText('revenue', perPeriod: true),
          deltaPositive: (_kpiChange('revenue') ?? 0) >= 0,
        ),
        StatCard(
          title: 'Total Products',
          value: '$_productCount SKUs',
          subtitle: widget.store.selectedOutletLabel,
          icon: Icons.inventory_2_outlined,
          color: AppTheme.primary,
        ),
        StatCard(
          title: 'Low Stock',
          value: '$_lowStockCount items',
          subtitle: 'Perlu restock',
          icon: Icons.warning_amber_rounded,
          color: AppTheme.warning,
          filled: true,
        ),
      ],
    );
  }

  Widget _buildAnalyticsCard(BuildContext context) {
    final points = _combinedPoints;
    final splitIndex = _dailyPoints.length;
    final active = points.isEmpty
        ? null
        : points[_activePoint.clamp(0, points.length - 1)];
    final activeLabel =
        active == null ? '--' : _shortDate('${active['label']}');
    final activeValue = active == null
        ? '--'
        : active['forecast'] == true
            ? '${_currency(active['value'])} (prediksi)'
            : '${_currency(active['value'])} (${active['transactions']} trx)';

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 10,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Sales Analytics',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w700,
                        color: context.appTextPrimary,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      splitIndex > 0 && splitIndex < points.length
                          ? 'Pendapatan $_days hari + 7 hari prediksi (IDR)'
                          : 'Pendapatan $_days hari (IDR)',
                      style: TextStyle(
                        fontSize: 12,
                        color: context.appTextSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.all(3),
                decoration: BoxDecoration(
                  color: context.appSurfaceAlt,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                    color: context.appBorder.withValues(alpha: 0.4),
                  ),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    _chartToggle(
                      context,
                      icon: Icons.show_chart,
                      active: !_barChart,
                      onTap: () => setState(() => _barChart = false),
                    ),
                    _chartToggle(
                      context,
                      icon: Icons.bar_chart,
                      active: _barChart,
                      onTap: () => setState(() => _barChart = true),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(
              color: context.appBlueTint,
              borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    activeLabel,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.primary,
                    ),
                  ),
                ),
                Flexible(
                  child: Text(
                    activeValue,
                    textAlign: TextAlign.right,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: context.appTextPrimary,
                      fontFeatures: const [FontFeature.tabularFigures()],
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          if (points.isEmpty)
            SizedBox(
              height: 160,
              child: Center(
                child: Text(
                  'Belum ada data penjualan pada periode ini.',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 12,
                    color: context.appTextSecondary,
                  ),
                ),
              ),
            )
          else ...[
            _SalesChart(
              points: points.map((p) => _toDouble(p['value'])).toList(),
              splitIndex: splitIndex,
              activeIndex: _activePoint,
              bar: _barChart,
              forecastColor: context.appTextSecondary,
              onSelect: (index) => setState(() => _activePoint = index),
            ),
            const SizedBox(height: 6),
            _buildChartLabels(context, points),
            if (splitIndex > 0 && splitIndex < points.length) ...[
              const SizedBox(height: 8),
              Row(
                children: [
                  _legendDot(context, AppTheme.brandBlue, 'Aktual'),
                  const SizedBox(width: 14),
                  _legendDot(context, context.appTextSecondary, 'Prediksi'),
                ],
              ),
            ],
          ],
        ],
      ),
    );
  }

  Widget _legendDot(BuildContext context, Color color, String label) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 8,
          height: 8,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 5),
        Text(
          label,
          style: TextStyle(fontSize: 10, color: context.appTextSecondary),
        ),
      ],
    );
  }

  Widget _chartToggle(
    BuildContext context, {
    required IconData icon,
    required bool active,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(
          color: active ? context.appSurface : Colors.transparent,
          borderRadius: BorderRadius.circular(6),
          boxShadow: active
              ? [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.06),
                    blurRadius: 4,
                    offset: const Offset(0, 1),
                  ),
                ]
              : null,
        ),
        child: Icon(
          icon,
          size: 18,
          color: active ? AppTheme.primary : context.appTextSecondary,
        ),
      ),
    );
  }

  Widget _buildChartLabels(
    BuildContext context,
    List<Map<String, dynamic>> points,
  ) {
    final maxLabels = 6;
    final step = math.max(1, (points.length / maxLabels).ceil());
    final indices = <int>{0};
    for (var i = step; i < points.length - 1; i += step) {
      indices.add(i);
    }
    if (points.length > 1) indices.add(points.length - 1);
    final ordered = indices.toList()..sort();

    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: ordered.map((index) {
        final active = index == _activePoint;
        return GestureDetector(
          onTap: () => setState(() => _activePoint = index),
          child: Text(
            _shortDate('${points[index]['label']}'),
            style: TextStyle(
              fontSize: 10,
              fontWeight: active ? FontWeight.w700 : FontWeight.w500,
              color: active ? AppTheme.primary : context.appTextSecondary,
            ),
          ),
        );
      }).toList(),
    );
  }

  Widget _buildRecentTransactions(BuildContext context) {
    final rows = widget.store.recentTransactions;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                'Recent Transactions',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: context.appTextPrimary,
                ),
              ),
            ),
            TextButton(
              onPressed: widget.onOpenProducts,
              style: TextButton.styleFrom(
                padding: const EdgeInsets.symmetric(horizontal: 6),
                minimumSize: Size.zero,
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              child: const Text(
                'View Products',
                style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        Container(
          decoration: BoxDecoration(
            color: context.appSurface,
            borderRadius: BorderRadius.circular(AppTheme.radius),
            border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.06),
                blurRadius: 10,
                offset: const Offset(0, 2),
              ),
            ],
          ),
          child: rows.isEmpty
              ? Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    'Belum ada transaksi pada periode ini.',
                    style: TextStyle(
                      fontSize: 12,
                      color: context.appTextSecondary,
                    ),
                  ),
                )
              : Column(
                  children: List.generate(rows.length, (index) {
                    final row = rows[index];
                    return Column(
                      children: [
                        if (index > 0)
                          Divider(
                            height: 1,
                            color: context.appBorder.withValues(alpha: 0.3),
                          ),
                        _buildTransactionTile(context, row),
                      ],
                    );
                  }),
                ),
        ),
      ],
    );
  }

  Widget _buildTransactionTile(
    BuildContext context,
    Map<String, dynamic> row,
  ) {
    final items = row['items'];
    final itemRows = items is List ? items.whereType<Map>().toList() : const [];
    final totalQty = itemRows.fold<int>(
      0,
      (sum, item) => sum + _toInt(item['quantity']),
    );
    final firstName = itemRows.isEmpty
        ? 'Transaksi'
        : (itemRows.first['name'] ?? 'Transaksi').toString();
    final extra = itemRows.length > 1 ? ' +${itemRows.length - 1} lainnya' : '';
    final occurred = (row['occurred_at'] ?? '').toString();
    final outlet = _map(row['outlet'])?['code']?.toString() ??
        row['outlet']?.toString() ??
        '';

    return Padding(
      padding: const EdgeInsets.all(12),
      child: Row(
        children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              color: context.appBlueTint,
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(
              Icons.receipt_long_outlined,
              size: 20,
              color: AppTheme.brandBlue,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '$firstName$extra',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: context.appTextPrimary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  [
                    (row['receipt_number'] ?? '').toString(),
                    if (totalQty > 0) '$totalQty pcs',
                    if (occurred.isNotEmpty)
                      '${_shortDate(occurred.split('T').first)} ${_timeOf(occurred)}',
                    if (outlet.isNotEmpty) outlet,
                  ].where((part) => part.isNotEmpty).join(' · '),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 11,
                    color: context.appTextSecondary,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Text(
            _currency(row['total_amount']),
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: context.appTextPrimary,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ],
      ),
    );
  }

  void _openAlerts(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (sheetContext) => _NotificationsSheet(
        store: widget.store,
        onOpenProducts: widget.onOpenProducts,
      ),
    ).then((_) => notificationCenter.refresh());
  }
}

/// Grafik penjualan sederhana: garis/area atau batang. Satu garis waktu berisi
/// data aktual lalu prediksi (segmen prediksi berwarna abu solid).
class _SalesChart extends StatelessWidget {
  final List<double> points;
  final int splitIndex;
  final int activeIndex;
  final bool bar;
  final ValueChanged<int>? onSelect;
  final Color forecastColor;

  const _SalesChart({
    required this.points,
    required this.splitIndex,
    required this.activeIndex,
    required this.bar,
    required this.forecastColor,
    this.onSelect,
  });

  @override
  Widget build(BuildContext context) {
    final height = 140.0;
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final chart = SizedBox(
          height: height,
          width: width,
          child: CustomPaint(
            painter: _SalesChartPainter(
              points: points,
              splitIndex: splitIndex,
              activeIndex: activeIndex,
              bar: bar,
              lineColor: AppTheme.brandBlue,
              activeColor: AppTheme.primary,
              forecastColor: forecastColor,
              gridColor: context.appBorder.withValues(alpha: 0.5),
              labelColor: context.appTextSecondary,
              compactLabel: (value) => _compact(value),
            ),
          ),
        );

        final select = onSelect;
        if (select == null) return chart;

        void handleTap(TapDownDetails details) {
          if (points.length < 2) return;
          final step = (width - 16) / (points.length - 1);
          final index = ((details.localPosition.dx - 8) / step).round();
          select(index.clamp(0, points.length - 1));
        }

        return GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTapDown: handleTap,
          child: chart,
        );
      },
    );
  }

  String _compact(double value) {
    if (value >= 1000000) return '${(value / 1000000).toStringAsFixed(1)}jt';
    if (value >= 1000) return '${(value / 1000).toStringAsFixed(0)}rb';
    return value.toStringAsFixed(0);
  }
}

class _SalesChartPainter extends CustomPainter {
  final List<double> points;
  final int splitIndex;
  final int activeIndex;
  final bool bar;
  final Color lineColor;
  final Color activeColor;
  final Color forecastColor;
  final Color gridColor;
  final Color labelColor;
  final String Function(double) compactLabel;

  _SalesChartPainter({
    required this.points,
    required this.splitIndex,
    required this.activeIndex,
    required this.bar,
    required this.lineColor,
    required this.activeColor,
    required this.forecastColor,
    required this.gridColor,
    required this.labelColor,
    required this.compactLabel,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (points.isEmpty) return;
    const padLeft = 34.0;
    const padRight = 8.0;
    const padTop = 8.0;
    const padBottom = 6.0;

    final maxValue = points.reduce(math.max);
    final safeMax = maxValue <= 0 ? 1.0 : maxValue;
    final chartWidth = size.width - padLeft - padRight;
    final chartHeight = size.height - padTop - padBottom;
    // Indeks titik prediksi pertama; sama dengan panjang data aktual.
    final forecastStart = splitIndex.clamp(0, points.length);

    final gridPaint = Paint()
      ..color = gridColor
      ..strokeWidth = 1;

    final labelStyle = TextStyle(fontSize: 9, color: labelColor);
    for (var i = 0; i <= 2; i++) {
      final y = padTop + chartHeight * i / 2;
      canvas.drawLine(
        Offset(padLeft, y),
        Offset(size.width - padRight, y),
        gridPaint,
      );
      final value = safeMax * (1 - i / 2);
      final tp = TextPainter(
        text: TextSpan(text: compactLabel(value), style: labelStyle),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset(0, y - tp.height / 2));
    }

    Offset coordAt(int index) {
      final x = padLeft +
          (points.length == 1
              ? chartWidth / 2
              : chartWidth * index / (points.length - 1));
      final y = padTop + chartHeight * (1 - points[index] / safeMax);
      return Offset(x, y);
    }

    if (bar) {
      final gap = points.length > 20 ? 1.0 : 4.0;
      final barWidth = math.max(
        2.0,
        (chartWidth - gap * (points.length - 1)) / points.length,
      );
      for (var i = 0; i < points.length; i++) {
        final ratio = points[i] / safeMax;
        final h = math.max(2.0, chartHeight * ratio);
        final left = padLeft + i * (barWidth + gap);
        final rect = RRect.fromRectAndRadius(
          Rect.fromLTWH(left, padTop + chartHeight - h, barWidth, h),
          const Radius.circular(3),
        );
        final isForecast = i >= forecastStart;
        final base = isForecast ? forecastColor : lineColor;
        final active = isForecast ? forecastColor : activeColor;
        canvas.drawRRect(
          rect,
          Paint()
            ..color = i == activeIndex
                ? active
                : base.withValues(alpha: isForecast ? 0.35 : 0.45),
        );
      }
      return;
    }

    void strokeSegment(
      int from,
      int to,
      Color color, {
      bool area = false,
      double areaStrength = 0.24,
    }) {
      if (to < from) return;
      if (from == to) {
        canvas.drawCircle(coordAt(from), 2.4, Paint()..color = color);
        return;
      }
      final path = Path()..moveTo(coordAt(from).dx, coordAt(from).dy);
      for (var i = from + 1; i <= to; i++) {
        path.lineTo(coordAt(i).dx, coordAt(i).dy);
      }
      if (area) {
        final filled = Path.from(path)
          ..lineTo(coordAt(to).dx, padTop + chartHeight)
          ..lineTo(coordAt(from).dx, padTop + chartHeight)
          ..close();
        canvas.drawPath(
          filled,
          Paint()
            ..shader = LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                color.withValues(alpha: areaStrength),
                color.withValues(alpha: 0.02),
              ],
            ).createShader(
              Rect.fromLTWH(padLeft, padTop, chartWidth, chartHeight),
            ),
        );
      }
      canvas.drawPath(
        path,
        Paint()
          ..color = color
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.4
          ..strokeCap = StrokeCap.round
          ..strokeJoin = StrokeJoin.round,
      );
    }

    if (forecastStart > 0) {
      strokeSegment(0, forecastStart - 1, lineColor, area: true);
    }
    if (forecastStart < points.length) {
      // Mulai dari titik aktual terakhir agar garis prediksi menyambung.
      strokeSegment(
        math.max(0, forecastStart - 1),
        points.length - 1,
        forecastColor,
        area: true,
        areaStrength: 0.18,
      );
    }

    if (forecastStart > 0 && forecastStart < points.length) {
      final boundary = coordAt(forecastStart - 1);
      canvas.drawLine(
        Offset(boundary.dx, padTop),
        Offset(boundary.dx, padTop + chartHeight),
        Paint()
          ..color = forecastColor.withValues(alpha: 0.35)
          ..strokeWidth = 1,
      );
    }

    final active = coordAt(activeIndex.clamp(0, points.length - 1));
    final activeTone =
        activeIndex >= forecastStart ? forecastColor : activeColor;
    canvas.drawCircle(
      active,
      7,
      Paint()..color = activeTone.withValues(alpha: 0.2),
    );
    canvas.drawCircle(active, 4, Paint()..color = Colors.white);
    canvas.drawCircle(
      active,
      4,
      Paint()
        ..color = activeTone
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2,
    );
  }

  @override
  bool shouldRepaint(covariant _SalesChartPainter old) =>
      old.points != points ||
      old.splitIndex != splitIndex ||
      old.activeIndex != activeIndex ||
      old.bar != bar ||
      old.forecastColor != forecastColor;
}

/// Sheet lonceng Dashboard: pesan dari sistem (backend) di atas, peringatan
/// stok yang dihitung dari data produk di bawahnya.
class _NotificationsSheet extends StatefulWidget {
  final InventoryStore store;
  final VoidCallback onOpenProducts;

  const _NotificationsSheet({
    required this.store,
    required this.onOpenProducts,
  });

  @override
  State<_NotificationsSheet> createState() => _NotificationsSheetState();
}

class _NotificationsSheetState extends State<_NotificationsSheet> {
  List<Map<String, dynamic>> _system = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final page = await sl.notificationRemoteDataSource.fetchPage(perPage: 20);
      if (!mounted) return;
      setState(() {
        _system = page['data'] as List<Map<String, dynamic>>;
        _loading = false;
      });
      final unread = page['unread'] as int;
      if (unread > 0) {
        try {
          final remaining = await sl.notificationRemoteDataSource.markAllRead();
          notificationCenter.setUnread(remaining);
          if (mounted) {
            setState(() {
              _system = _system
                  .map((row) => {...row, 'is_read': true})
                  .toList();
            });
          }
        } catch (_) {
          // Badge tetap tampil sampai server mengonfirmasi.
        }
      }
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _error = 'Notifikasi sistem belum dapat dimuat.';
        _loading = false;
      });
    }
  }

  String _when(dynamic raw) {
    final value = raw?.toString();
    if (value == null || value.isEmpty) return '';
    final date = value.split('T').first;
    final time = value.length > 11 ? value.substring(11, 16) : '';
    return time.isEmpty ? date : '$date $time';
  }

  @override
  Widget build(BuildContext context) {
    final items = widget.store.lowStockProducts;
    final total = _system.length + items.length;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: const BorderRadius.vertical(
          top: Radius.circular(AppTheme.radius),
        ),
      ),
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Notifikasi ($total)',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                      color: context.appTextPrimary,
                    ),
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  icon: const Icon(Icons.close),
                  tooltip: 'Tutup',
                ),
              ],
            ),
            const SizedBox(height: 4),
            ConstrainedBox(
              constraints: const BoxConstraints(maxHeight: 420),
              child: ListView(
                shrinkWrap: true,
                children: [
                  _sectionLabel(context, 'Notifikasi Sistem'),
                  const SizedBox(height: 8),
                  if (_loading)
                    const Padding(
                      padding: EdgeInsets.only(bottom: 12),
                      child: LinearProgressIndicator(color: AppTheme.primary),
                    )
                  else if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        _error!,
                        style: TextStyle(
                          fontSize: 12,
                          color: context.appTextSecondary,
                        ),
                      ),
                    )
                  else if (_system.isEmpty)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Text(
                        'Belum ada notifikasi dari sistem.',
                        style: TextStyle(
                          fontSize: 12,
                          color: context.appTextSecondary,
                        ),
                      ),
                    )
                  else
                    ..._system.map(
                      (row) => _systemRow(context, row),
                    ),
                  const SizedBox(height: 14),
                  _sectionLabel(context, 'Stock Alerts (${items.length})'),
                  const SizedBox(height: 8),
                  if (items.isEmpty)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 8),
                      child: Text(
                        'Semua produk memiliki stok yang cukup.',
                        style: TextStyle(
                          fontSize: 12,
                          color: context.appTextSecondary,
                        ),
                      ),
                    )
                  else
                    ...items.map((product) => _stockRow(context, product)),
                ],
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () {
                  Navigator.of(context).pop();
                  widget.onOpenProducts();
                },
                child: const Text('Lihat produk'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _sectionLabel(BuildContext context, String text) {
    return Text(
      text,
      style: TextStyle(
        fontSize: 12,
        fontWeight: FontWeight.w600,
        color: context.appTextSecondary,
      ),
    );
  }

  Widget _systemRow(BuildContext context, Map<String, dynamic> row) {
    final type = row['type']?.toString() ?? 'custom';
    final isOut = type == 'out_of_stock';
    final isStock = isOut || type == 'low_stock';
    final accent = isStock
        ? (isOut ? AppTheme.danger : AppTheme.warning)
        : AppTheme.primary;
    final icon = isStock
        ? (isOut
            ? Icons.remove_shopping_cart_outlined
            : Icons.warning_amber_rounded)
        : Icons.campaign_outlined;
    final isRead = row['is_read'] == true;
    final when = _when(row['created_at']);

    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: isRead
            ? context.appSurfaceAlt
            : accent.withValues(alpha: 0.07),
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        border: Border.all(color: accent.withValues(alpha: isRead ? 0.2 : 0.4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 18, color: accent),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  row['title']?.toString() ?? 'Notifikasi',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: context.appTextPrimary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  row['body']?.toString() ?? '',
                  style: TextStyle(
                    fontSize: 11,
                    color: context.appTextSecondary,
                  ),
                ),
                if (when.isNotEmpty) ...[
                  const SizedBox(height: 3),
                  Text(
                    when,
                    style: TextStyle(
                      fontSize: 10,
                      color: context.appTextSecondary,
                    ),
                  ),
                ],
              ],
            ),
          ),
          if (!isRead)
            Container(
              width: 8,
              height: 8,
              margin: const EdgeInsets.only(left: 6, top: 4),
              decoration: const BoxDecoration(
                color: AppTheme.primary,
                shape: BoxShape.circle,
              ),
            ),
        ],
      ),
    );
  }

  Widget _stockRow(BuildContext context, Product product) {
    final out = product.stock <= 0;
    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: out ? context.appBlueTint : context.appSurfaceAlt,
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  product.name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: context.appTextPrimary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  out
                      ? 'Habis · perlu restock'
                      : 'Sisa ${product.stock} ${product.unit} (min ${product.minStock})',
                  style: TextStyle(
                    fontSize: 11,
                    color: context.appTextSecondary,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Icon(
            out ? Icons.remove_shopping_cart_outlined : Icons.warning_amber_rounded,
            size: 18,
            color: out ? AppTheme.danger : AppTheme.warning,
          ),
        ],
      ),
    );
  }
}
