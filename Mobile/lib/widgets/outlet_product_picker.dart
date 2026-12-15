import 'package:material_ui/material_ui.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Saat melihat Semua Outlet, stok produk adalah jumlah gabungan sehingga tidak
/// punya satu outlet. Pemilih ini menampilkan stok produk di tiap outlet dan
/// mengembalikan produk untuk outlet yang dipilih (atau null bila dibatalkan).
Future<Product?> showOutletProductPicker({
  required BuildContext context,
  required InventoryStore store,
  required Product product,
}) {
  return showModalBottomSheet<Product>(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.white,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (_) => _OutletProductPicker(store: store, product: product),
  );
}

class _OutletEntry {
  final OutletInfo outlet;
  final Product? product;

  const _OutletEntry(this.outlet, this.product);
}

class _OutletProductPicker extends StatefulWidget {
  final InventoryStore store;
  final Product product;

  const _OutletProductPicker({required this.store, required this.product});

  @override
  State<_OutletProductPicker> createState() => _OutletProductPickerState();
}

class _OutletProductPickerState extends State<_OutletProductPicker> {
  late Future<List<_OutletEntry>> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<List<_OutletEntry>> _load() {
    return Future.wait(
      widget.store.outlets.map(
        (outlet) async => _OutletEntry(
          outlet,
          await widget.store.fetchProduct(widget.product.id, outletId: outlet.id),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 20, 20, 16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Lihat detail dari outlet mana?',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: AppTheme.textPrimary,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              widget.product.name,
              style: TextStyle(
                fontSize: 13,
                color: AppTheme.textSecondary,
                fontFamily: textFamily,
              ),
            ),
            const SizedBox(height: 12),
            FutureBuilder<List<_OutletEntry>>(
              future: _future,
              builder: (context, snapshot) {
                if (snapshot.connectionState != ConnectionState.done) {
                  return const Padding(
                    padding: EdgeInsets.symmetric(vertical: 32),
                    child: Center(
                      child: CircularProgressIndicator(color: AppTheme.primary),
                    ),
                  );
                }

                final entries = snapshot.data ?? const <_OutletEntry>[];
                final anyFailed = entries.any((entry) => entry.product == null);

                return Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    for (final entry in entries) _buildRow(entry, textFamily),
                    if (anyFailed)
                      TextButton.icon(
                        onPressed: () => setState(() => _future = _load()),
                        icon: const Icon(Icons.refresh),
                        label: const Text('Coba lagi'),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRow(_OutletEntry entry, String textFamily) {
    final product = entry.product;

    final String trailing;
    final Color color;
    if (product == null) {
      trailing = 'Gagal memuat';
      color = AppTheme.textSecondary;
    } else if (product.stock <= 0) {
      trailing = 'Habis';
      color = AppTheme.danger;
    } else if (product.isLowStock) {
      trailing = '${product.stock} ${product.unit} · rendah';
      color = AppTheme.warning;
    } else {
      trailing = '${product.stock} ${product.unit}';
      color = AppTheme.textPrimary;
    }

    return ListTile(
      enabled: product != null,
      contentPadding: EdgeInsets.zero,
      leading: const Icon(Icons.storefront_outlined, color: AppTheme.primary),
      title: Text(
        entry.outlet.code,
        style: TextStyle(fontWeight: FontWeight.w600, fontFamily: textFamily),
      ),
      subtitle: Text(
        entry.outlet.name,
        style: TextStyle(
          fontSize: 12,
          color: AppTheme.textSecondary,
          fontFamily: textFamily,
        ),
      ),
      trailing: Text(
        trailing,
        style: TextStyle(
          fontWeight: FontWeight.bold,
          color: color,
          fontFamily: textFamily,
        ),
      ),
      onTap: product == null ? null : () => Navigator.of(context).pop(product),
    );
  }
}
