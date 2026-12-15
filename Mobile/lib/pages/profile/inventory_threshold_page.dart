import 'package:material_ui/material_ui.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Atur batas minimum stok **per outlet per produk**.
///
/// Angka diambil dari `GET /stocks` (satu baris = satu produk di satu outlet),
/// bukan stok gabungan, dan disimpan lewat `PATCH /stocks/{stock_id}` sehingga
/// nilainya sama persis dengan yang dipakai dashboard web.
class InventoryThresholdPage extends StatefulWidget {
  final InventoryStore store;

  const InventoryThresholdPage({super.key, required this.store});

  @override
  State<InventoryThresholdPage> createState() => _InventoryThresholdPageState();
}

class _InventoryThresholdPageState extends State<InventoryThresholdPage> {
  bool _loading = true;
  String? _selectedOutletCode;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _load();
    });
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    await widget.store.loadStockRows();
    if (mounted) {
      final outlets = _grouped().keys.toList();
      setState(() {
        _selectedOutletCode = outlets.contains(_selectedOutletCode)
            ? _selectedOutletCode
            : (outlets.isEmpty ? null : outlets.first);
        _loading = false;
      });
    }
  }

  double _num(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '') ?? 0;
  }

  String _outletCode(Map<String, dynamic> row) {
    final outlet = row['outlet'];
    if (outlet is Map) {
      return (outlet['code'] ?? outlet['name'] ?? '').toString();
    }
    return '';
  }

  String _productName(Map<String, dynamic> row) {
    final product = row['product'];
    if (product is Map) {
      return (product['name'] ?? '').toString();
    }
    return 'Produk';
  }

  String _unit(Map<String, dynamic> row) {
    final product = row['product'];
    if (product is Map) {
      return (product['unit'] ?? 'pcs').toString();
    }
    return 'pcs';
  }

  /// Kelompokkan baris stok per outlet, lalu urutkan nama produk di dalamnya.
  Map<String, List<Map<String, dynamic>>> _grouped() {
    final groups = <String, List<Map<String, dynamic>>>{};
    for (final row in widget.store.stockRows) {
      final code = _outletCode(row);
      if (code.isEmpty) continue;
      groups.putIfAbsent(code, () => []).add(row);
    }
    for (final rows in groups.values) {
      rows.sort(
        (a, b) => _productName(a).toLowerCase().compareTo(
              _productName(b).toLowerCase(),
            ),
      );
    }
    return Map.fromEntries(
      groups.entries.toList()..sort((a, b) => a.key.compareTo(b.key)),
    );
  }

  Future<void> _edit(Map<String, dynamic> row) async {
    final stockId = row['id']?.toString();
    if (stockId == null) return;

    final name = _productName(row);
    final unit = _unit(row);
    final messenger = ScaffoldMessenger.of(context);
    final controller = TextEditingController(
      text: _num(row['min_quantity']).toStringAsFixed(0),
    );
    final formKey = GlobalKey<FormState>();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(name),
        content: Form(
          key: formKey,
          child: TextFormField(
            controller: controller,
            autofocus: true,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Minimum stok ($unit)',
              helperText: '${_outletCode(row)} · berlaku juga di web.',
            ),
            validator: (value) {
              final parsed =
                  double.tryParse((value ?? '').trim().replaceAll(',', '.'));
              if (parsed == null || parsed < 0) {
                return 'Masukkan angka 0 atau lebih';
              }
              return null;
            },
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: const Text('Batal'),
          ),
          FilledButton(
            onPressed: () {
              if (formKey.currentState?.validate() ?? false) {
                Navigator.of(dialogContext).pop(true);
              }
            },
            child: const Text('Simpan'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;

    final minimum =
        double.tryParse(controller.text.trim().replaceAll(',', '.')) ?? -1;
    if (minimum < 0) return;

    await widget.store.setMinStock(stockId, minimum);
    await _load();

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(widget.store.error ?? 'Batas minimum stok diperbarui.'),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      appBar: AppBar(title: const Text('Inventory Threshold')),
      body: AnimatedBuilder(
        animation: widget.store,
        builder: (context, _) {
          if (_loading && widget.store.stockRows.isEmpty) {
            return const Center(child: CircularProgressIndicator());
          }

          final grouped = _grouped();
          if (grouped.isEmpty) {
            return Center(
              child: Text(
                'Belum ada data stok per outlet.',
                style: TextStyle(fontSize: 12, color: context.appTextSecondary),
              ),
            );
          }

          return RefreshIndicator(
            onRefresh: _load,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
              children: [
                Text(
                  'Batas minimum diatur per outlet. Perubahan di sini langsung '
                  'dipakai juga oleh dashboard web.',
                  style:
                      TextStyle(fontSize: 12, color: context.appTextSecondary),
                ),
                const SizedBox(height: 12),
                _buildOutletChips(context, grouped.keys.toList()),
                const SizedBox(height: 14),
                if (_selectedOutletCode == null)
                  const SizedBox.shrink()
                else if (grouped[_selectedOutletCode] == null)
                  _buildEmptyOutlet(context)
                else ...[
                  _buildOutletSection(
                    context,
                    _selectedOutletCode!,
                    grouped[_selectedOutletCode]!,
                  ),
                ],
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _buildOutletChips(BuildContext context, List<String> outlets) {
    return SizedBox(
      height: 36,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: outlets.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, index) {
          final code = outlets[index];
          final active = code == _selectedOutletCode;
          return GestureDetector(
            onTap: () => setState(() => _selectedOutletCode = code),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
              decoration: BoxDecoration(
                color: active ? context.appBlueTint : context.appSurface,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(
                  color: active
                      ? context.appBlueSoft
                      : context.appBorder.withValues(alpha: 0.6),
                ),
              ),
              child: Text(
                code,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: active ? AppTheme.primary : context.appTextSecondary,
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildEmptyOutlet(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 48),
      child: Center(
        child: Text(
          'Belum ada data stok untuk outlet ini.',
          style: TextStyle(fontSize: 12, color: context.appTextSecondary),
        ),
      ),
    );
  }

  Widget _buildOutletSection(
    BuildContext context,
    String code,
    List<Map<String, dynamic>> rows,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _OutletHeader(code: code, count: rows.length),
        const SizedBox(height: 8),
        Container(
          decoration: BoxDecoration(
            color: context.appSurface,
            borderRadius: BorderRadius.circular(AppTheme.radius),
            border: Border.all(
              color: context.appBorder.withValues(alpha: 0.4),
            ),
          ),
          child: Column(
            children: [
              for (var i = 0; i < rows.length; i++) ...[
                if (i > 0)
                  Divider(
                    height: 1,
                    color: context.appBorder.withValues(alpha: 0.3),
                  ),
                _ThresholdRow(
                  row: rows[i],
                  name: _productName(rows[i]),
                  unit: _unit(rows[i]),
                  stock: _num(rows[i]['quantity']),
                  minimum: _num(rows[i]['min_quantity']),
                  onTap: () => _edit(rows[i]),
                ),
              ],
            ],
          ),
        ),
      ],
    );
  }
}

class _OutletHeader extends StatelessWidget {
  final String code;
  final int count;

  const _OutletHeader({required this.code, required this.count});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(
          Icons.storefront_outlined,
          size: 16,
          color: context.appTextSecondary,
        ),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            code,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.2,
              color: context.appTextPrimary,
            ),
          ),
        ),
        Text(
          '$count produk',
          style: TextStyle(fontSize: 11, color: context.appTextSecondary),
        ),
      ],
    );
  }
}

class _ThresholdRow extends StatelessWidget {
  final Map<String, dynamic> row;
  final String name;
  final String unit;
  final double stock;
  final double minimum;
  final VoidCallback onTap;

  const _ThresholdRow({
    required this.row,
    required this.name,
    required this.unit,
    required this.stock,
    required this.minimum,
    required this.onTap,
  });

  String _fmt(num value) {
    final rounded = value.round();
    final digits = rounded.abs().toString();
    final buffer = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) buffer.write('.');
      buffer.write(digits[i]);
    }
    return '${rounded < 0 ? '-' : ''}$buffer';
  }

  @override
  Widget build(BuildContext context) {
    final low = stock <= minimum;
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: context.appTextPrimary,
                    ),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    'Stok ${_fmt(stock)} $unit',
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
            const SizedBox(width: 10),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  'Min ${_fmt(minimum)}',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    color: low ? AppTheme.warning : AppTheme.primary,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
                const SizedBox(height: 2),
                Icon(
                  Icons.edit_outlined,
                  size: 16,
                  color: context.appTextSecondary,
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
