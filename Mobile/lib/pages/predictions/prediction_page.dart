import 'package:flutter/material.dart';

import '../../data/mock_data.dart';
import '../../features/product/domain/entities/product.dart';
import '../../widgets/app_theme.dart';

/// Warna status "stok cukup" (AppTheme belum punya warna sukses).
const Color _okColor = Color(0xFF16A34A);

/// Halaman Prediction: (1) prediksi permintaan per produk lebih dulu, lalu
/// (2) prediksi penjualan dari model sales forecast global di bawahnya.
/// Segmentasi tidak dipakai di mobile.
class PredictionPage extends StatefulWidget {
  final InventoryStore store;

  const PredictionPage({
    super.key,
    required this.store,
  });

  @override
  State<PredictionPage> createState() => _PredictionPageState();
}

class _PredictionPageState extends State<PredictionPage> {
  /// null berarti agregat semua outlet (default, sama dengan Dashboard web).
  String? _scopeOutletId;

  /// Produk yang sedang dilihat prediksinya.
  String? _productId;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _loadAll();
    });
  }

  Future<void> _loadAll() async {
    await Future.wait([_loadProducts(), _load()]);
  }

  Future<void> _load() {
    return widget.store.fetchSalesForecast(outletId: _scopeOutletId);
  }

  /// Model demand memprediksi total semua outlet, jadi stok pembandingnya juga
  /// stok gabungan semua outlet.
  List<Product> _sortedProducts() {
    final items = List<Product>.of(widget.store.aggregateProducts)
      ..sort((a, b) => a.name.toLowerCase().compareTo(b.name.toLowerCase()));
    return items;
  }

  Product? _selectedProduct() {
    for (final product in widget.store.aggregateProducts) {
      if (product.id == _productId) return product;
    }
    return null;
  }

  Future<void> _loadProducts() async {
    await widget.store.loadAggregateProducts();
    if (!mounted) return;

    final products = _sortedProducts();
    if (products.isNotEmpty && !products.any((p) => p.id == _productId)) {
      setState(() => _productId = products.first.id);
    }
    final product = _selectedProduct();
    if (product != null) {
      await widget.store.fetchDemandForecast(product, force: true);
    }
  }

  void _selectProduct(String? id) {
    if (id == null || id == _productId) return;
    setState(() => _productId = id);
    final product = _selectedProduct();
    if (product != null) widget.store.fetchDemandForecast(product);
  }

  void _showAllProducts() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.white,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (sheetContext) => _AllProductsSheet(
        store: widget.store,
        products: _sortedProducts(),
        onSelect: (product) {
          Navigator.of(sheetContext).pop();
          _selectProduct(product.id);
        },
      ),
    );
  }

  void _selectScope(String? outletId) {
    if (outletId == _scopeOutletId) return;
    setState(() => _scopeOutletId = outletId);
    _load();
  }

  static double _num(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '') ?? 0.0;
  }

  static String _grouped(int value) {
    final digits = value.abs().toString();
    final buffer = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) buffer.write('.');
      buffer.write(digits[i]);
    }
    return value < 0 ? '-$buffer' : buffer.toString();
  }

  static String _rupiah(double value) => 'Rp ${_grouped(value.round())}';

  static String _compact(double value) {
    if (value >= 1000000) return '${(value / 1000000).toStringAsFixed(1)}jt';
    if (value >= 1000) return '${(value / 1000).toStringAsFixed(0)}rb';
    return value.toStringAsFixed(0);
  }

  static String _qtyText(double value) {
    return value == value.roundToDouble()
        ? value.round().toString()
        : value.toStringAsFixed(1);
  }

  static String _shortDate(String iso) {
    final parts = iso.split('-');
    return parts.length == 3 ? '${parts[2]}/${parts[1]}' : iso;
  }

  static List<_Bar> _bars(
    Map<String, dynamic> forecast, {
    required String historyKey,
    required String predictionKey,
  }) {
    final bars = <_Bar>[];
    final history = forecast['recent_history'];
    if (history is List) {
      for (final point in history.whereType<Map>()) {
        bars.add(_Bar(
          label: _shortDate((point['date'] ?? '').toString()),
          value: _num(point[historyKey]),
          predicted: false,
        ));
      }
    }
    final predictions = forecast['predictions'];
    if (predictions is List) {
      for (final point in predictions.whereType<Map>()) {
        bars.add(_Bar(
          label: _shortDate((point['date'] ?? '').toString()),
          value: _num(point[predictionKey]),
          predicted: true,
        ));
      }
    }
    return bars;
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, _) {
        final store = widget.store;
        final forecast = store.salesForecast;
        final error = store.salesForecastError;

        return Container(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Color(0xFFEAF2FF), Color(0xFFF5F7FB)],
            ),
          ),
          child: SafeArea(
            child: RefreshIndicator(
              onRefresh: _loadAll,
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 20, 20, 100),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Prediction',
                      style: TextStyle(
                        fontSize: 28,
                        fontWeight: FontWeight.bold,
                        color: AppTheme.textPrimary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      'Prediksi produk dan penjualan 7 hari ke depan',
                      style: TextStyle(
                        color: AppTheme.textSecondary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 20),
                    ..._buildProductSection(store, textFamily),
                    const SizedBox(height: 28),
                    _sectionTitle('Prediksi Penjualan', textFamily,
                        badge: 'Model global'),
                    const SizedBox(height: 12),
                    _buildScopeChips(store, textFamily),
                    const SizedBox(height: 18),
                    if (store.salesForecastLoading && forecast == null)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 60),
                        child: Center(
                          child: CircularProgressIndicator(
                            color: AppTheme.primary,
                          ),
                        ),
                      )
                    else if (error != null)
                      _buildError(error, textFamily)
                    else if (forecast != null)
                      ..._buildForecast(forecast, textFamily)
                    else
                      const SizedBox.shrink(),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _sectionTitle(String title, String textFamily, {String? badge}) {
    return Row(
      children: [
        Expanded(
          child: Text(
            title,
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w700,
              color: AppTheme.textPrimary,
              fontFamily: textFamily,
            ),
          ),
        ),
        if (badge != null)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(
              color: AppTheme.primary.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Text(
              badge,
              style: TextStyle(
                fontSize: 11,
                color: AppTheme.primary,
                fontWeight: FontWeight.w600,
                fontFamily: textFamily,
              ),
            ),
          ),
      ],
    );
  }

  List<Widget> _buildProductSection(InventoryStore store, String textFamily) {
    final products = _sortedProducts();
    final product = _selectedProduct();

    return [
      _sectionTitle('Prediksi Produk', textFamily, badge: 'Stok semua outlet'),
      const SizedBox(height: 12),
      if (products.isEmpty)
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(18),
          ),
          child: Text(
            'Belum ada data produk.',
            style: TextStyle(
              color: AppTheme.textSecondary,
              fontFamily: textFamily,
            ),
          ),
        )
      else ...[
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(16),
          ),
          child: DropdownButtonHideUnderline(
            child: DropdownButton<String>(
              value: product?.id,
              isExpanded: true,
              icon: const Icon(Icons.expand_more, color: AppTheme.primary),
              items: products
                  .map(
                    (item) => DropdownMenuItem<String>(
                      value: item.id,
                      child: Text(
                        item.name,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontFamily: textFamily),
                      ),
                    ),
                  )
                  .toList(),
              onChanged: _selectProduct,
            ),
          ),
        ),
        const SizedBox(height: 14),
        if (product != null) ..._buildDemand(store, product, textFamily),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: _showAllProducts,
            icon: const Icon(Icons.list_alt_outlined, size: 18),
            label: Text(
              'Lihat semua produk',
              style: TextStyle(
                color: AppTheme.primary,
                fontWeight: FontWeight.w600,
                fontFamily: textFamily,
              ),
            ),
          ),
        ),
      ],
    ];
  }

  List<Widget> _buildDemand(
    InventoryStore store,
    Product product,
    String textFamily,
  ) {
    final forecast = store.demandForecast(product.id);
    final error = store.demandError(product.id);

    if (store.demandLoading(product.id) && forecast == null) {
      return const [
        Padding(
          padding: EdgeInsets.symmetric(vertical: 40),
          child: Center(
            child: CircularProgressIndicator(color: AppTheme.primary),
          ),
        ),
      ];
    }

    if (error != null) {
      return [
        _buildErrorCard(
          message: error,
          title: 'Prediksi produk belum bisa dimuat',
          onRetry: () => store.fetchDemandForecast(product, force: true),
          textFamily: textFamily,
        ),
      ];
    }

    if (forecast == null) return const [SizedBox.shrink()];

    final summary = forecast['summary'] is Map
        ? Map<String, dynamic>.from(forecast['summary'] as Map)
        : <String, dynamic>{};
    final total = _num(summary['total_predicted_qty']);
    final average = _num(summary['average_daily_qty']);
    final suggested = _num(summary['suggested_reorder_qty']);
    // Saran pesan ulang dari server (rumus sama dengan halaman Prediksi web).
    final gap = suggested - product.stock;
    final needsRestock = gap > 0;
    final bars = _bars(
      forecast,
      historyKey: 'qty',
      predictionKey: 'predicted_qty',
    );
    final version = (forecast['model_version'] ?? '').toString();

    return [
      Row(
        children: [
          Expanded(
            child: _PredictionCard(
              title: 'Stok Total',
              value: '${product.stock} ${product.unit}',
              subtitle: 'semua outlet',
              icon: Icons.inventory_2_outlined,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: _PredictionCard(
              title: 'Prediksi 7 Hari',
              value: '${_qtyText(total)} ${product.unit}',
              subtitle: 'total permintaan',
              icon: Icons.trending_up,
            ),
          ),
        ],
      ),
      const SizedBox(height: 12),
      Row(
        children: [
          Expanded(
            child: _PredictionCard(
              title: 'Saran Pesan Ulang',
              value: '${_qtyText(suggested)} ${product.unit}',
              subtitle: 'kebutuhan 7 hari',
              icon: Icons.shopping_cart_outlined,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: _PredictionCard(
              title: 'Rata-rata Harian',
              value: '${_qtyText(average)} ${product.unit}',
              subtitle: 'per hari',
              icon: Icons.calendar_today_outlined,
            ),
          ),
        ],
      ),
      const SizedBox(height: 12),
      Container(
        width: double.infinity,
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: (needsRestock ? AppTheme.warning : _okColor)
              .withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(14),
        ),
        child: Row(
          children: [
            Icon(
              needsRestock
                  ? Icons.warning_amber_rounded
                  : Icons.check_circle_outline,
              color: needsRestock ? AppTheme.warning : _okColor,
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                needsRestock
                    ? 'Stok total kurang ${_qtyText(gap)} ${product.unit} dari kebutuhan 7 hari. Disarankan pesan ulang.'
                    : 'Stok total cukup untuk kebutuhan 7 hari.',
                style: TextStyle(
                  fontSize: 13,
                  color: AppTheme.textPrimary,
                  fontFamily: textFamily,
                ),
              ),
            ),
          ],
        ),
      ),
      const SizedBox(height: 14),
      Container(
        width: double.infinity,
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(20),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Permintaan Harian ${product.name}',
              style: TextStyle(
                fontWeight: FontWeight.bold,
                fontSize: 16,
                color: AppTheme.textPrimary,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              'Aktual dan prediksi (${product.unit})'
              '${version.isEmpty ? '' : ' · Model $version'}',
              style: TextStyle(
                color: AppTheme.textSecondary,
                fontSize: 12,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                _Legend(color: AppTheme.primary, label: 'Aktual'),
                const SizedBox(width: 16),
                _Legend(color: Colors.grey.shade500, label: 'Prediksi'),
              ],
            ),
            const SizedBox(height: 16),
            SizedBox(
              height: 200,
              child: _BarChart(bars: bars, format: _qtyText),
            ),
          ],
        ),
      ),
    ];
  }

  Widget _buildErrorCard({
    required String message,
    required String title,
    required VoidCallback onRetry,
    required String textFamily,
  }) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        children: [
          const Icon(Icons.cloud_off_outlined,
              size: 44, color: AppTheme.textSecondary),
          const SizedBox(height: 10),
          Text(
            title,
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.bold,
              color: AppTheme.textPrimary,
              fontFamily: textFamily,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            message,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 12,
              color: AppTheme.textSecondary,
              fontFamily: textFamily,
            ),
          ),
          const SizedBox(height: 14),
          FilledButton.icon(
            style: FilledButton.styleFrom(backgroundColor: AppTheme.primary),
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: const Text('Coba lagi'),
          ),
        ],
      ),
    );
  }

  Widget _buildScopeChips(InventoryStore store, String textFamily) {
    Widget chip(String label, String? outletId) {
      final selected = _scopeOutletId == outletId;
      return Padding(
        padding: const EdgeInsets.only(right: 8),
        child: ChoiceChip(
          label: Text(
            label,
            style: TextStyle(
              fontFamily: textFamily,
              color: selected ? Colors.white : AppTheme.textPrimary,
            ),
          ),
          selected: selected,
          selectedColor: AppTheme.primary,
          backgroundColor: Colors.white,
          showCheckmark: false,
          onSelected: (_) => _selectScope(outletId),
        ),
      );
    }

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          chip('Semua Outlet', null),
          for (final outlet in store.outlets) chip(outlet.code, outlet.id),
        ],
      ),
    );
  }

  Widget _buildError(String message, String textFamily) {
    return _buildErrorCard(
      message: message,
      title: 'Prediksi belum bisa dimuat',
      onRetry: _load,
      textFamily: textFamily,
    );
  }

  List<Widget> _buildForecast(Map<String, dynamic> forecast, String textFamily) {
    final summary = forecast['summary'] is Map
        ? Map<String, dynamic>.from(forecast['summary'] as Map)
        : <String, dynamic>{};
    final total = _num(summary['total_predicted_net_sales']);
    final average = _num(summary['average_daily_net_sales']);
    final lastActual = _num(summary['last_7_days_actual_net_sales']);
    final change = summary['change_vs_last_7_days_pct'];
    final changeValue = change is num ? change.toDouble() : null;
    final bars = _bars(
      forecast,
      historyKey: 'net_sales',
      predictionKey: 'predicted_net_sales',
    );
    final historyEnd = (forecast['history_end'] ?? '').toString();
    final version = (forecast['model_version'] ?? '').toString();

    return [
      Row(
        children: [
          Expanded(
            child: _PredictionCard(
              title: 'Total Prediksi',
              value: _rupiah(total),
              subtitle: '7 hari ke depan',
              icon: Icons.trending_up,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: _PredictionCard(
              title: 'Rata-rata Harian',
              value: _rupiah(average),
              subtitle: 'per hari',
              icon: Icons.calendar_today_outlined,
            ),
          ),
        ],
      ),
      const SizedBox(height: 12),
      Row(
        children: [
          Expanded(
            child: _PredictionCard(
              title: 'Aktual 7 Hari',
              value: _rupiah(lastActual),
              subtitle: 'terakhir',
              icon: Icons.history,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: _PredictionCard(
              title: 'Perubahan',
              value: changeValue == null
                  ? '-'
                  : '${changeValue >= 0 ? '+' : ''}${changeValue.toStringAsFixed(1)}%',
              subtitle: 'vs 7 hari aktual',
              icon: changeValue != null && changeValue < 0
                  ? Icons.trending_down
                  : Icons.trending_up,
            ),
          ),
        ],
      ),
      const SizedBox(height: 20),
      Container(
        width: double.infinity,
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(20),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Penjualan Harian',
              style: TextStyle(
                fontWeight: FontWeight.bold,
                fontSize: 17,
                color: AppTheme.textPrimary,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              historyEnd.isEmpty
                  ? 'Aktual dan prediksi (NetSales)'
                  : 'Aktual sampai ${_shortDate(historyEnd)} · prediksi sesudahnya'
                      '${version.isEmpty ? '' : ' · Model $version'}',
              style: TextStyle(
                color: AppTheme.textSecondary,
                fontSize: 12,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                _Legend(color: AppTheme.primary, label: 'Aktual'),
                const SizedBox(width: 16),
                _Legend(color: Colors.grey.shade500, label: 'Prediksi'),
              ],
            ),
            const SizedBox(height: 20),
            SizedBox(
              height: 220,
              child: _BarChart(bars: bars, format: _compact),
            ),
          ],
        ),
      ),
      const SizedBox(height: 20),
      Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: AppTheme.primary.withValues(alpha: 0.08),
          borderRadius: BorderRadius.circular(18),
        ),
        child: Row(
          children: [
            const Icon(Icons.auto_awesome, color: AppTheme.primary),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                'Prediksi dihitung satu model sales forecast global di server, '
                'angkanya sama dengan Dashboard web.',
                style: TextStyle(
                  fontSize: 13,
                  color: AppTheme.textPrimary,
                  fontFamily: textFamily,
                ),
              ),
            ),
          ],
        ),
      ),
    ];
  }
}

class _Bar {
  final String label;
  final double value;
  final bool predicted;

  const _Bar({
    required this.label,
    required this.value,
    required this.predicted,
  });
}

class _Legend extends StatelessWidget {
  final Color color;
  final String label;

  const _Legend({required this.color, required this.label});

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    return Row(
      children: [
        Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        const SizedBox(width: 6),
        Text(
          label,
          style: TextStyle(
            fontSize: 11,
            color: AppTheme.textSecondary,
            fontFamily: textFamily,
          ),
        ),
      ],
    );
  }
}

class _PredictionCard extends StatelessWidget {
  final String title;
  final String value;
  final String subtitle;
  final IconData icon;

  const _PredictionCard({
    required this.title,
    required this.value,
    required this.subtitle,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: AppTheme.primary),
          const SizedBox(height: 10),
          Text(
            title,
            style: TextStyle(
              fontSize: 12,
              color: AppTheme.textSecondary,
              fontFamily: textFamily,
            ),
          ),
          const SizedBox(height: 5),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              value,
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: AppTheme.textPrimary,
                fontFamily: textFamily,
              ),
            ),
          ),
          Text(
            subtitle,
            style: TextStyle(
              color: AppTheme.textSecondary,
              fontSize: 11,
              fontFamily: textFamily,
            ),
          ),
        ],
      ),
    );
  }
}

class _BarChart extends StatelessWidget {
  final List<_Bar> bars;
  final String Function(double value) format;

  const _BarChart({required this.bars, required this.format});

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    if (bars.isEmpty) {
      return Center(
        child: Text(
          'Data belum tersedia.',
          style: TextStyle(
            color: AppTheme.textSecondary,
            fontSize: 12,
            fontFamily: textFamily,
          ),
        ),
      );
    }

    final maxValue =
        bars.fold<double>(0, (max, bar) => bar.value > max ? bar.value : max);

    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: bars.map((bar) {
        final height = maxValue == 0 ? 0.0 : (bar.value / maxValue) * 150;
        final color = bar.predicted
            ? Colors.grey.shade500.withValues(alpha: 0.75)
            : AppTheme.primary.withValues(alpha: 0.85);

        return Expanded(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  format(bar.value),
                  style: TextStyle(
                    fontSize: 9,
                    color: AppTheme.textSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              const SizedBox(height: 4),
              Container(
                height: height,
                margin: const EdgeInsets.symmetric(horizontal: 2),
                decoration: BoxDecoration(
                  color: color,
                  borderRadius:
                      const BorderRadius.vertical(top: Radius.circular(5)),
                ),
              ),
              const SizedBox(height: 6),
              FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(
                  bar.label,
                  style: TextStyle(
                    fontSize: 8,
                    color: AppTheme.textSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
            ],
          ),
        );
      }).toList(),
    );
  }
}

/// Daftar semua produk dengan prediksi 7 hari. Prediksi diambil bertahap hanya
/// untuk baris yang tampil (ListView.builder), bukan semua produk sekaligus.
class _AllProductsSheet extends StatelessWidget {
  final InventoryStore store;
  final List<Product> products;
  final void Function(Product product) onSelect;

  const _AllProductsSheet({
    required this.store,
    required this.products,
    required this.onSelect,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    final height = MediaQuery.of(context).size.height * 0.8;

    return SizedBox(
      height: height,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 8),
            child: Text(
              'Prediksi Semua Produk',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: AppTheme.textPrimary,
                fontFamily: textFamily,
              ),
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Text(
              'Stok gabungan semua outlet vs prediksi permintaan 7 hari.',
              style: TextStyle(
                fontSize: 12,
                color: AppTheme.textSecondary,
                fontFamily: textFamily,
              ),
            ),
          ),
          const SizedBox(height: 8),
          Expanded(
            child: ListView.builder(
              itemCount: products.length,
              itemBuilder: (context, index) => _ProductPredictionTile(
                store: store,
                product: products[index],
                onTap: () => onSelect(products[index]),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _ProductPredictionTile extends StatefulWidget {
  final InventoryStore store;
  final Product product;
  final VoidCallback onTap;

  const _ProductPredictionTile({
    required this.store,
    required this.product,
    required this.onTap,
  });

  @override
  State<_ProductPredictionTile> createState() => _ProductPredictionTileState();
}

class _ProductPredictionTileState extends State<_ProductPredictionTile> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) widget.store.fetchDemandForecast(widget.product);
    });
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    final product = widget.product;

    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, _) {
        final forecast = widget.store.demandForecast(product.id);
        final error = widget.store.demandError(product.id);
        final summary = forecast?['summary'] is Map
            ? Map<String, dynamic>.from(forecast!['summary'] as Map)
            : <String, dynamic>{};
        final total = _PredictionPageState._num(summary['total_predicted_qty']);
        final suggested =
            _PredictionPageState._num(summary['suggested_reorder_qty']);
        final needsRestock = forecast != null && suggested > product.stock;

        Widget trailing;
        if (error != null) {
          trailing = const Icon(Icons.error_outline,
              color: AppTheme.textSecondary, size: 20);
        } else if (forecast == null) {
          trailing = const SizedBox(
            width: 18,
            height: 18,
            child: CircularProgressIndicator(strokeWidth: 2),
          );
        } else {
          trailing = Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                '${_PredictionPageState._qtyText(total)} ${product.unit}',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: AppTheme.textPrimary,
                  fontFamily: textFamily,
                ),
              ),
              Text(
                needsRestock ? 'Perlu restock' : 'Stok cukup',
                style: TextStyle(
                  fontSize: 11,
                  color: needsRestock ? AppTheme.warning : _okColor,
                  fontFamily: textFamily,
                ),
              ),
            ],
          );
        }

        return ListTile(
          onTap: widget.onTap,
          title: Text(
            product.name,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontWeight: FontWeight.w600,
              fontFamily: textFamily,
            ),
          ),
          subtitle: Text(
            'Stok total ${product.stock} ${product.unit}',
            style: TextStyle(
              fontSize: 12,
              color: AppTheme.textSecondary,
              fontFamily: textFamily,
            ),
          ),
          trailing: trailing,
        );
      },
    );
  }
}
