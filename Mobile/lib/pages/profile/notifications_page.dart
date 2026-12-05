import 'package:flutter/material.dart';

import 'package:myventory/core/settings/app_settings.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Daftar notifikasi stok yang dihitung dari API backend.
///
/// Notifikasi memakai stok aktual outlet terpilih dari endpoint produk (sama
/// dengan Dashboard, Products, dan halaman Stock di web).
class NotificationsPage extends StatefulWidget {
  final InventoryStore store;
  final AppSettings settings;

  const NotificationsPage({
    super.key,
    required this.store,
    required this.settings,
  });

  @override
  State<NotificationsPage> createState() => _NotificationsPageState();
}

class _NotificationsPageState extends State<NotificationsPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _bootstrap();
    });
  }

  Future<void> _bootstrap() async {
    if (widget.store.products.isEmpty) {
      await widget.store.load();
    }
    // Seluruh produk (bukan hanya halaman pertama) agar tidak ada stok kritis terlewat.
    await widget.store.loadAllProducts();
  }

  Future<void> _refresh() async {
    await widget.store.load(page: widget.store.currentPage);
    await widget.store.loadAllProducts();
  }

  List<Product> get _lowStockProducts {
    final threshold = widget.settings.lowStockThreshold;
    final source = widget.store.allProducts.isNotEmpty
        ? widget.store.allProducts
        : widget.store.products;
    final items = source
        .where((product) =>
            product.stock <= threshold || product.isLowStock)
        .toList();
    items.sort((a, b) => a.stock.compareTo(b.stock));
    return items;
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
      ),
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: context.appPageGradient,
          ),
        ),
        child: SafeArea(
          child: AnimatedBuilder(
            animation: Listenable.merge([widget.store, widget.settings]),
            builder: (context, _) {
              if (!widget.settings.notificationsEnabled) {
                return _DisabledState(
                  textFamily: textFamily,
                  onEnable: () =>
                      widget.settings.setNotificationsEnabled(true),
                );
              }

              if (widget.store.loading && widget.store.products.isEmpty) {
                return const Center(
                  child: CircularProgressIndicator(color: AppTheme.primary),
                );
              }

              final items = _lowStockProducts;

              return RefreshIndicator(
                onRefresh: _refresh,
                child: ListView(
                  physics: const AlwaysScrollableScrollPhysics(),
                  padding: const EdgeInsets.fromLTRB(20, 16, 20, 40),
                  children: [
                    Text(
                      'Peringatan Stok',
                      style: TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: context.appTextPrimary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Stok di bawah ${widget.settings.lowStockThreshold.toStringAsFixed(0)} '
                      'atau sudah melewati batas minimum produk akan muncul di sini.',
                      style: TextStyle(
                        color: context.appTextSecondary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 18),
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: AppTheme.primary.withValues(alpha: 0.08),
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Row(
                        children: [
                          const Icon(Icons.cloud_done_outlined,
                              color: AppTheme.primary),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'Sumber data: stok ${widget.store.selectedOutletLabel} dari API backend, sama dengan dashboard web.',
                              style: TextStyle(
                                fontSize: 12,
                                color: context.appTextPrimary,
                                fontFamily: textFamily,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),
                    if (items.isEmpty)
                      _EmptyState(textFamily: textFamily)
                    else ...[
                      Text(
                        '${items.length} produk perlu perhatian',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w600,
                          color: context.appTextSecondary,
                          fontFamily: textFamily,
                        ),
                      ),
                      const SizedBox(height: 10),
                      ...items.map(
                        (product) => _NotificationCard(
                          product: product,
                          settings: widget.settings,
                          store: widget.store,
                        ),
                      ),
                    ],
                  ],
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}

class _NotificationCard extends StatelessWidget {
  final Product product;
  final AppSettings settings;
  final InventoryStore store;

  const _NotificationCard({
    required this.product,
    required this.settings,
    required this.store,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    final isOut = product.stock <= 0;
    // Kekurangan terhadap batas minimum produk (data stok asli, bukan estimasi).
    final shortage = product.minStock - product.stock;
    final severityColor = isOut ? AppTheme.danger : AppTheme.warning;
    final severityLabel = isOut ? 'Stok habis' : 'Stok rendah';

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(
          color: severityColor.withValues(alpha: 0.25),
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(
              alpha: context.isDarkMode ? 0.25 : 0.03,
            ),
            blurRadius: 10,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: severityColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(
                  isOut
                      ? Icons.remove_shopping_cart_outlined
                      : Icons.warning_amber_rounded,
                  color: severityColor,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      product.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontWeight: FontWeight.bold,
                        fontSize: 15,
                        color: context.appTextPrimary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      'Sisa ${product.stock} ${product.unit} • '
                      'batas ${settings.lowStockThreshold.toStringAsFixed(0)}',
                      style: TextStyle(
                        fontSize: 12,
                        color: context.appTextSecondary,
                        fontFamily: textFamily,
                      ),
                    ),
                  ],
                ),
              ),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: severityColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  severityLabel,
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: severityColor,
                    fontFamily: textFamily,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: context.appSurfaceAlt,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Row(
              children: [
                Expanded(
                  child: _Metric(
                    label: 'Batas minimum',
                    value: '${product.minStock} ${product.unit}',
                    textFamily: textFamily,
                  ),
                ),
                Container(
                  width: 1,
                  height: 28,
                  color: context.appBorder,
                ),
                Expanded(
                  child: _Metric(
                    label: 'Kekurangan',
                    value: shortage > 0 ? '$shortage ${product.unit}' : '-',
                    textFamily: textFamily,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Metric extends StatelessWidget {
  final String label;
  final String value;
  final String textFamily;

  const _Metric({
    required this.label,
    required this.value,
    required this.textFamily,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: TextStyle(
            fontSize: 10,
            color: context.appTextSecondary,
            fontFamily: textFamily,
          ),
        ),
        const SizedBox(height: 3),
        Text(
          value,
          style: TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.bold,
            color: context.appTextPrimary,
            fontFamily: textFamily,
          ),
        ),
      ],
    );
  }
}

class _EmptyState extends StatelessWidget {
  final String textFamily;

  const _EmptyState({required this.textFamily});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 40),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        children: [
          Icon(
            Icons.check_circle_outline,
            size: 56,
            color: Colors.green.shade400,
          ),
          const SizedBox(height: 14),
          Text(
            'Semua stok aman',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.bold,
              color: context.appTextPrimary,
              fontFamily: textFamily,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'Tidak ada produk yang berada di bawah batas stok.',
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 13,
              color: context.appTextSecondary,
              fontFamily: textFamily,
            ),
          ),
        ],
      ),
    );
  }
}

class _DisabledState extends StatelessWidget {
  final String textFamily;
  final VoidCallback onEnable;

  const _DisabledState({
    required this.textFamily,
    required this.onEnable,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(28),
        child: Container(
          padding: const EdgeInsets.all(24),
          decoration: BoxDecoration(
            color: context.appSurface,
            borderRadius: BorderRadius.circular(22),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.notifications_off_outlined,
                size: 56,
                color: context.appTextSecondary,
              ),
              const SizedBox(height: 14),
              Text(
                'Notifikasi dimatikan',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                  color: context.appTextPrimary,
                  fontFamily: textFamily,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                'Aktifkan notifikasi untuk melihat peringatan stok dari API backend.',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 13,
                  color: context.appTextSecondary,
                  fontFamily: textFamily,
                ),
              ),
              const SizedBox(height: 18),
              FilledButton.icon(
                onPressed: onEnable,
                style: FilledButton.styleFrom(
                  backgroundColor: AppTheme.primary,
                  foregroundColor: Colors.white,
                ),
                icon: const Icon(Icons.notifications_active_outlined),
                label: const Text('Aktifkan Notifikasi'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
