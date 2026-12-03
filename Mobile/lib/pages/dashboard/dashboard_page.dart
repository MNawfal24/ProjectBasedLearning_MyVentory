import 'package:flutter/material.dart';

import 'package:myventory/data/mock_data.dart';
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
  Map<String, dynamic>? _summary;
  bool _loadingSummary = false;

  String currency(double value) {
    return 'Rp ${value.toStringAsFixed(0)}';
  }

  double _thirtyDaysSales() {
    if (_summary == null) return 0.0;
    // Mengambil total 30 hari / keseluruhan dari summary web
    final possibleKeys = [
      'revenue',
      'total_sales',
      'net_revenue',
      'net_sales',
      'penjualan_bersih',
      'total_penjualan',
      'sales'
    ];

    dynamic revenue;
    for (final key in possibleKeys) {
      if (_summary!.containsKey(key) && _summary![key] != null) {
        revenue = _summary![key];
        break;
      }
    }

    if (revenue == null && _summary!.containsKey('kpis')) {
      final kpis = _summary!['kpis'];
      if (kpis is Map) {
        for (final key in possibleKeys) {
          if (kpis.containsKey(key) && kpis[key] != null) {
            revenue = kpis[key];
            break;
          }
        }
      }
    }

    if (revenue == null) return 0.0;
    if (revenue is Map) {
      final val = revenue['value'] ?? revenue['total'] ?? revenue['amount'];
      if (val != null)
        return (val is num)
            ? val.toDouble()
            : (double.tryParse(val.toString()) ?? 0.0);
    }
    if (revenue is num) return revenue.toDouble();
    return double.tryParse(revenue.toString()) ?? 0.0;
  }

  double _todaySales() {
    if (_summary == null) return 0.0;

    // 1. Cek key khusus hari ini jika dikirim API
    final possibleKeys = [
      'today_sales',
      'today_revenue',
      'daily_sales',
      'penjualan_hari_ini',
      'hari_ini'
    ];

    for (final key in possibleKeys) {
      if (_summary!.containsKey(key) && _summary![key] != null) {
        final val = _summary![key];
        if (val is Map) {
          final amt = val['value'] ?? val['total'] ?? val['amount'];
          return (amt is num)
              ? amt.toDouble()
              : (double.tryParse(amt.toString()) ?? 0.0);
        }
        return (val is num)
            ? val.toDouble()
            : (double.tryParse(val.toString()) ?? 0.0);
      }
    }

    // 2. Cek last_sale yang dikirim oleh backend Laravel
    if (_summary!.containsKey('last_sale')) {
      final lastSale = _summary!['last_sale'];
      if (lastSale is Map && lastSale['revenue'] != null) {
        final val = lastSale['revenue'];
        return (val is num)
            ? val.toDouble()
            : (double.tryParse(val.toString()) ?? 0.0);
      }
    }

    // Tanpa fallback ke _thirtyDaysSales() agar kartu 30 hari dan Today terpisah
    return 0.0;
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _loadSummary();
      }
    });
  }

  Future<void> _loadSummary() async {
    setState(() {
      _loadingSummary = true;
    });
    try {
      // Panggil load tanpa parameter karena method store.load() hanya menerima page
      await widget.store.load(page: 1);

      final summary = await widget.store.fetchDashboardSummary(days: 30);
      if (mounted) setState(() => _summary = summary);
    } catch (_) {
      // ignore
    } finally {
      if (mounted) setState(() => _loadingSummary = false);
    }
  }

  String _getSummaryCount(String section, String key, dynamic fallback) {
    if (_summary != null && _summary![section] != null) {
      final val = _summary![section][key];
      if (val != null) {
        return (val is num) ? val.round().toString() : val.toString();
      }
    }
    return fallback.toString();
  }

  Widget _noLowStockWidget() {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Text(
        'All products have sufficient stock.',
        style: TextStyle(
          color: context.appTextSecondary,
          fontFamily: textFamily,
        ),
      ),
    );
  }

  Widget _lowStockItemWidget({required String name, required String details}) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.symmetric(horizontal: 15, vertical: 13),
      decoration: BoxDecoration(
        color: context.appSurface,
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
            child: const Icon(
              Icons.warning_amber_rounded,
              color: AppTheme.warning,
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
                    color: context.appTextPrimary,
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
                    color: context.appTextSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 8),
          Icon(
            Icons.chevron_right,
            color: context.appTextSecondary,
          ),
        ],
      ),
    );
  }

  List<Widget> _buildLowStockWidgets() {
    // Prioritaskan data low_stock langsung dari API summary (sinkron dengan web)
    if (_summary != null && _summary!['low_stock'] != null) {
      final List lowStockList =
          _summary!['low_stock'] is List ? _summary!['low_stock'] : [];
      if (lowStockList.isEmpty) {
        return [_noLowStockWidget()];
      }
      return lowStockList.take(3).map((item) {
        final Map<String, dynamic> data =
            Map<String, dynamic>.from(item as Map);
        return _lowStockItemWidget(
          name: data['product'] ?? 'Unknown',
          details:
              'Stock ${data['quantity']} ${data['unit']} • Min ${data['min_quantity']}',
        );
      }).toList();
    }

    // Fallback ke store produk lokal
    if (widget.store.lowStockProducts.isEmpty) {
      return [_noLowStockWidget()];
    }
    return widget.store.lowStockProducts.take(3).map((product) {
      return _lowStockItemWidget(
        name: product.name,
        details:
            'Stock ${product.stock} ${product.unit} • Min ${product.minStock}',
      );
    }).toList();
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
              'Halo, Pengguna',
              style: TextStyle(
                color: context.appTextPrimary,
                fontSize: 28,
                fontWeight: FontWeight.w700,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              'Selamat mengelola inventaris Anda',
              style: TextStyle(
                color: context.appTextSecondary,
                fontFamily: textFamily,
              ),
            ),
          ],
        ),
      ),
      ...[
        _loadingSummary
            ? const Padding(
                padding: EdgeInsets.only(left: 12),
                child: SizedBox(
                  width: 20,
                  height: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                ),
              )
            : const SizedBox.shrink()
      ],
    ];

    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, _) {
        return Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: context.appPageGradient,
            ),
          ),
          child: SafeArea(
            child: RefreshIndicator(
              onRefresh: _loadSummary,
              child: SingleChildScrollView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 18, 20, 110),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: headerChildren,
                    ),
                    const SizedBox(height: 18),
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
                          value: _getSummaryCount('inventory', 'products',
                              widget.store.totalProducts),
                          subtitle: 'Total products',
                          icon: Icons.inventory_2_outlined,
                          color: AppTheme.primary,
                        ),
                        StatCard(
                          title: 'Low Stock',
                          value: _getSummaryCount('inventory',
                              'low_stock_count', widget.store.totalLowStock),
                          subtitle: 'Need attention',
                          icon: Icons.warning_amber_rounded,
                          color: AppTheme.warning,
                        ),
                        StatCard(
                          title: 'Stock',
                          value: _getSummaryCount('inventory', 'units_on_hand',
                              widget.store.totalStock),
                          subtitle: 'Total quantity',
                          icon: Icons.layers_outlined,
                          color: AppTheme.secondary,
                        ),
                        StatCard(
                          title: 'Sales',
                          value: currency(_todaySales()),
                          subtitle: 'Today',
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
                            color: context.appTextPrimary,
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
