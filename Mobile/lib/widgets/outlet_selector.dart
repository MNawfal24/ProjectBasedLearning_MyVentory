import 'package:material_ui/material_ui.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Pemilih outlet. Stok disimpan per outlet, jadi angka stok di Dashboard dan
/// Products selalu merujuk ke outlet yang dipilih di sini.
class OutletSelector extends StatelessWidget {
  final InventoryStore store;

  const OutletSelector({super.key, required this.store});

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: store,
      builder: (context, _) {
        final outlets = store.outlets;
        if (outlets.isEmpty) return const SizedBox.shrink();

        final selected = store.isAllOutlets
            ? InventoryStore.allOutletsId
            : (outlets.any((o) => o.id == store.selectedOutletId)
                ? store.selectedOutletId
                : InventoryStore.allOutletsId);

        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: AppTheme.primary.withValues(alpha: 0.25)),
          ),
          child: DropdownButtonHideUnderline(
            child: DropdownButton<String>(
              value: selected,
              isDense: true,
              icon: const Icon(Icons.expand_more, color: AppTheme.primary),
              items: [
                const DropdownMenuItem<String>(
                  value: InventoryStore.allOutletsId,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.store_mall_directory_outlined,
                          size: 18, color: AppTheme.primary),
                      SizedBox(width: 8),
                      Text('Semua Outlet'),
                    ],
                  ),
                ),
                ...outlets.map(
                    (outlet) => DropdownMenuItem<String>(
                      value: outlet.id,
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.storefront_outlined,
                              size: 18, color: AppTheme.primary),
                          const SizedBox(width: 8),
                          Text(outlet.code),
                        ],
                      ),
                    ),
                  ),
              ],
              onChanged: (id) {
                if (id != null) store.selectOutlet(id);
              },
            ),
          ),
        );
      },
    );
  }
}
