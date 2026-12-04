import 'package:flutter/material.dart';

import 'package:myventory/core/app_state.dart';
import 'package:myventory/core/network/api_client.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'package:myventory/widgets/outlet_selector.dart';
import 'package:myventory/widgets/sales_forecast_chart.dart';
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
  Map<String, dynamic>? _summary;
  bool _loadingSummary = false;
  String? _loadError;

  /// Outlet yang terakhir diminta ke server; dipakai untuk memuat ulang ringkasan
  /// ketika outlet diganti lewat pemilih outlet.
  String? _requestedOutletId;
  String? _pendingOutletId;

  String currency(double value) {
    return 'Rp ${value.toStringAsFixed(0)}';
  }

  double _toDouble(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '') ?? 0.0;
  }

  /// Total penjualan periode 30 hari (kpis.revenue.value, sama dengan web).
  double _thirtyDaysSales() {
    final kpis = _summary?['kpis'];
    final revenue = kpis is Map ? kpis['revenue'] : null;
    return _toDouble(revenue is Map ? revenue['value'] : revenue);
  }

  Map<String, dynamic> get _lastSale {
    final value = _summary?['last_sale'];
    return value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{};
  }

  /// Penjualan pada hari terakhir yang punya transaksi. Ini BUKAN selalu hari
  /// ini (data bisa berhenti di tanggal lampau), jadi tanggalnya ditampilkan.
  double _lastSaleRevenue() => _toDouble(_lastSale['revenue']);

  String _lastSaleLabel() {
    final date = (_lastSale['date'] ?? '').toString();
    final parts = date.split('-');
    if (parts.length != 3) return 'Belum ada transaksi';
    const months = [
      'Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun',
      'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des',
    ];
    final month = int.tryParse(parts[1]);
    if (month == null || month < 1 || month > 12) return date;
    return '${int.parse(parts[2])} ${months[month - 1]} ${parts[0]}';
  }

  String _userName() {
    final name = authController.user?['name']?.toString().trim();
    return (name == null || name.isEmpty) ? 'Pengguna' : name;
  }

  @override
  void initState() {
    super.initState();
    widget.store.addListener(_onStoreChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _loadSummary();
      }
    });
  }

  @override
  void dispose() {
    widget.store.removeListener(_onStoreChanged);
    super.dispose();
  }

  /// Outlet diganti lewat pemilih: muat ulang ringkasan untuk outlet baru
  /// (daftar produk sudah dimuat ulang oleh store.selectOutlet).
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
        // Seluruh produk: Inventory Alert dan kartu angka memakai sumber yang sama
        // dengan tab Products (bukan daftar terpisah dari ringkasan server).
        await widget.store.loadAllProducts();
      }

      final outletId = widget.store.selectedOutletId;
      _requestedOutletId = outletId;
      final results = await Future.wait([
        widget.store.fetchDashboardSummary(days: 30, outletId: outletId),
        widget.store.fetchSalesForecast(
          outletId: widget.store.isAllOutlets ? null : outletId,
        ),
      ]);
      if (mounted) {
        setState(() => _summary = results.first as Map<String, dynamic>);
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

  Widget _noLowStockWidget() {
    final textFamily = Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Text(
        'All products have sufficient stock.',
        style: TextStyle(
          color: AppTheme.textSecondary,
          fontFamily: textFamily,
        ),
      ),
    );
  }

  Widget _lowStockItemWidget({
    required String name,
    required String details,
    bool out = false,
  }) {
    final textFamily = Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 13),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.02),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 20,
            backgroundColor: AppTheme.primary.withValues(alpha: 0.08),
            child: Icon(
              out ? Icons.remove_shopping_cart_outlined : Icons.warning_amber_rounded,
              color: out ? AppTheme.danger : AppTheme.warning,
              size: 21,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: AppTheme.textPrimary,
                    fontFamily: textFamily,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  details,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    color: AppTheme.textSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          const Icon(
            Icons.chevron_right,
            color: AppTheme.textSecondary,
          ),
        ],
      ),
    );
  }

  /// Inventory Alert dihitung dari daftar produk yang sama dengan tab Products,
  /// sehingga selalu cocok dengan stok yang tampil di sana (outlet/semua outlet).
  List<Widget> _buildLowStockWidgets() {
    final items = widget.store.lowStockProducts;
    if (items.isEmpty) {
      return [_noLowStockWidget()];
    }

    final scope = widget.store.selectedOutletLabel;
    final widgets = items.take(3).map((product) {
      final out = product.stock <= 0;
      return _lowStockItemWidget(
        name: product.name,
        details: out
            ? 'Habis • Min ${product.minStock} • $scope'
            : 'Sisa ${product.stock} ${product.unit} • Min ${product.minStock} • $scope',
        out: out,
      );
    }).toList();

    if (items.length > 3) {
      final textFamily =
          Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
      widgets.add(
        Padding(
          padding: const EdgeInsets.only(top: 4, left: 4),
          child: Text(
            '+${items.length - 3} produk lainnya perlu perhatian',
            style: TextStyle(
              fontSize: 12,
              color: AppTheme.textSecondary,
              fontFamily: textFamily,
            ),
          ),
        ),
      );
    }
    return widgets;
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    final headerChildren = <Widget>[
      Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Halo, ${_userName()}',
              style: TextStyle(
                color: AppTheme.textPrimary,
                fontSize: 28,
                fontWeight: FontWeight.w700,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              'Selamat mengelola inventaris Anda',
              style: TextStyle(
                color: AppTheme.textSecondary,
                fontFamily: textFamily,
              ),
            ),
          ],
        ),
      ),
      ...[_loadingSummary ? const Padding(
            padding: EdgeInsets.only(left: 12),
            child: SizedBox(
              width: 20,
              height: 20,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
          ) : const SizedBox.shrink()],
    ];

    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, _) {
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
              onRefresh: () => _loadSummary(),
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 18, 20, 110),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: headerChildren,
                    ),
                    const SizedBox(height: 12),
                    // Di bawah judul (bukan di samping) agar tidak overflow di layar sempit.
                    OutletSelector(store: widget.store),
                    if (_loadError != null) ...[
                      const SizedBox(height: 14),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: AppTheme.danger.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Text(
                          'Gagal memuat ringkasan: $_loadError\nTarik ke bawah untuk mencoba lagi.',
                          style: TextStyle(
                            fontSize: 12,
                            color: AppTheme.danger,
                            fontFamily: textFamily,
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 18),
                    SalesForecastChart(
                      forecast: widget.store.salesForecast,
                      loading: widget.store.salesForecastLoading,
                      error: widget.store.salesForecastError,
                      scopeLabel: widget.store.selectedOutletLabel,
                      onRetry: () => widget.store.fetchSalesForecast(
                        outletId: widget.store.isAllOutlets
                            ? null
                            : widget.store.selectedOutletId,
                      ),
                    ),
                    const SizedBox(height: 20),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.symmetric(
                        horizontal: 18,
                        vertical: 16,
                      ),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [AppTheme.primary, const Color(0xFF3D69D3)],
                          begin: Alignment.centerLeft,
                          end: Alignment.centerRight,
                        ),
                        borderRadius: BorderRadius.circular(22),
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.primary.withValues(alpha: 0.24),
                            blurRadius: 18,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: Row(
                        children: [
                          Container(
                            width: 44,
                            height: 44,
                            decoration: BoxDecoration(
                              color: Colors.white.withValues(alpha: 0.18),
                              borderRadius: BorderRadius.circular(14),
                            ),
                            child: const Icon(
                              Icons.trending_up_rounded,
                              color: Colors.white,
                            ),
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'Total Penjualan',
                                  style: TextStyle(
                                    color: Colors.white.withValues(alpha: 0.8),
                                    fontSize: 12,
                                    fontFamily: textFamily,
                                  ),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  currency(_thirtyDaysSales()),
                                  style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 24,
                                    fontWeight: FontWeight.w700,
                                    fontFamily: textFamily,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 10,
                              vertical: 6,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.white.withValues(alpha: 0.18),
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              _summary == null ? '--' : '30 Hari',
                              style: TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w700,
                                fontFamily: textFamily,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 22),
                    GridView.count(
                      crossAxisCount: 2,
                      crossAxisSpacing: 12,
                      mainAxisSpacing: 12,
                      childAspectRatio: 1.08,
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      children: [
                        StatCard(
                          title: 'Products',
                          value: '${widget.store.totalProducts}',
                          subtitle: widget.store.selectedOutletLabel,
                          icon: Icons.inventory_2_outlined,
                          color: AppTheme.primary,
                        ),
                        StatCard(
                          title: 'Low Stock',
                          value: '${widget.store.totalLowStock}',
                          subtitle: 'Stok rendah/habis',
                          icon: Icons.warning_amber_rounded,
                          color: AppTheme.warning,
                        ),
                        StatCard(
                          title: 'Stock',
                          value: '${widget.store.totalStock}',
                          subtitle: 'Total • ${widget.store.selectedOutletLabel}',
                          icon: Icons.layers_outlined,
                          color: AppTheme.secondary,
                        ),
                        StatCard(
                          title: 'Sales',
                          value: currency(_lastSaleRevenue()),
                          subtitle: _summary == null ? 'Hari terakhir' : _lastSaleLabel(),
                          icon: Icons.payments_outlined,
                          color: AppTheme.primary,
                        ),
                      ],
                    ),
                    const SizedBox(height: 24),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Inventory Alert',
                          style: TextStyle(
                            fontSize: 20,
                            fontWeight: FontWeight.w700,
                            color: AppTheme.textPrimary,
                            fontFamily: textFamily,
                          ),
                        ),
                        TextButton(
                          onPressed: widget.onOpenProducts,
                          child: Text(
                            'View all',
                            style: TextStyle(
                              color: AppTheme.primary,
                              fontWeight: FontWeight.w600,
                              fontFamily: textFamily,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    ..._buildLowStockWidgets(),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}
