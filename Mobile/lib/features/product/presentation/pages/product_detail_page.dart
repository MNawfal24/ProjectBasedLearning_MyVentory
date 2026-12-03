import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:myventory/data/mock_data.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/app_theme.dart';

class ProductDetailPage extends StatefulWidget {
  final Product product;
  final InventoryStore? store;

  const ProductDetailPage({
    super.key,
    required this.product,
    this.store,
  });

  @override
  State<ProductDetailPage> createState() => _ProductDetailPageState();
}

class _ProductDetailPageState extends State<ProductDetailPage> {
  late Product _product;

  @override
  void initState() {
    super.initState();
    _product = widget.product;
  }

  Product get currentProduct =>
      widget.store?.getProductById(_product.id) ?? _product;

  String currency(double value) {
    return 'Rp ${value.toStringAsFixed(0)}';
  }

  @override
  Widget build(BuildContext context) {
    if (widget.store != null) {
      return AnimatedBuilder(
        animation: widget.store!,
        builder: (context, _) => _buildScaffold(context, currentProduct),
      );
    }
    return _buildScaffold(context, currentProduct);
  }

  Widget _buildScaffold(BuildContext context, Product product) {
    final bool isOutOfStock = product.stock == 0;
    final bool isLowStock = !isOutOfStock && product.isLowStock;

    String stockLabel;
    Color stockColor;

    if (isOutOfStock) {
      stockLabel = 'Out of Stock (Kosong)';
      stockColor = context.appTextSecondary;
    } else if (isLowStock) {
      stockLabel = 'Low Stock';
      stockColor = AppTheme.danger;
    } else {
      stockLabel = 'Stock Available';
      stockColor = AppTheme.secondary;
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Product Detail'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            _buildHeader(product, stockLabel, stockColor, isOutOfStock),
            const SizedBox(height: 15),
            Row(
              children: [
                Expanded(
                  child: _InfoCard(
                    title: 'Current Stock',
                    value: '${product.stock} ${product.unit}',
                    icon: Icons.inventory_2_outlined,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _InfoCard(
                    title: 'Minimum Stock',
                    value: '${product.minStock} ${product.unit}',
                    icon: Icons.warning_amber_outlined,
                  ),
                ),
              ],
            ),
            if (widget.store != null && product.outletId != null) ...[
              const SizedBox(height: 15),
              Row(
                children: [
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: AppTheme.primary,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        onPressed: () =>
                            _promptStockMovement(context, product, 'in'),
                        icon: const Icon(Icons.add_box_outlined),
                        label: const Text('Tambah Stok'),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: SizedBox(
                      height: 48,
                      child: OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: AppTheme.danger,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(14),
                          ),
                        ),
                        onPressed: product.stock > 0
                            ? () =>
                                _promptStockMovement(context, product, 'out')
                            : null,
                        icon:
                            const Icon(Icons.indeterminate_check_box_outlined),
                        label: const Text('Kurangi Stok'),
                      ),
                    ),
                  ),
                ],
              ),
            ],
            const SizedBox(height: 15),
            _buildPriceCard(product),
            const SizedBox(height: 15),
            _buildSupplierCard(product),
            const SizedBox(height: 15),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: AppTheme.primary.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Row(
                children: [
                  const Icon(Icons.info_outline, color: AppTheme.primary),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Pergerakan stok bisa dicatat dari aplikasi ini dan akan tersinkron ke web. Perubahan harga dan batas minimum dilakukan dari dashboard web.',
                      style: TextStyle(
                        fontSize: 12,
                        color: context.appTextPrimary,
                        fontFamily: Theme.of(context)
                                .textTheme
                                .bodyMedium
                                ?.fontFamily ??
                            'Poppins',
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildHeader(
      Product product, String stockLabel, Color stockColor, bool isOutOfStock) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(25),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Column(
        children: [
          Container(
            width: 85,
            height: 85,
            decoration: BoxDecoration(
              color: stockColor.withValues(alpha: 0.08),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Icon(
              isOutOfStock
                  ? Icons.remove_shopping_cart_outlined
                  : Icons.inventory_2_outlined,
              size: 42,
              color: stockColor,
            ),
          ),
          const SizedBox(height: 16),
          Text(
            product.name,
            style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 6),
          Text(
            product.category,
            style: TextStyle(color: context.appTextSecondary),
          ),
          const SizedBox(height: 15),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
            decoration: BoxDecoration(
              color: stockColor.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(30),
            ),
            child: Text(
              stockLabel,
              style: TextStyle(color: stockColor, fontWeight: FontWeight.bold),
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _promptStockMovement(
    BuildContext context,
    Product product,
    String type,
  ) async {
    final store = widget.store;
    final outletId = product.outletId;
    if (store == null || outletId == null) return;

    final isIncoming = type == 'in';
    final controller = TextEditingController();
    final formKey = GlobalKey<FormState>();
    final messenger = ScaffoldMessenger.of(context);

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(
          '${isIncoming ? 'Tambah' : 'Kurangi'} Stok ${product.name}',
        ),
        content: Form(
          key: formKey,
          child: TextFormField(
            controller: controller,
            autofocus: true,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText:
                  'Jumlah ${isIncoming ? 'masuk' : 'keluar'} (${product.unit})',
              hintText: '0',
            ),
            validator: (value) {
              final parsed =
                  double.tryParse((value ?? '').trim().replaceAll(',', '.'));
              if (parsed == null || parsed <= 0) {
                return 'Masukkan jumlah lebih dari 0';
              }
              if (!isIncoming && parsed > product.stock) {
                return 'Jumlah melebihi stok tersedia (${product.stock})';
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

    final enteredQuantity = controller.text.trim().replaceAll(',', '.');
    controller.dispose();
    if (confirmed != true) return;

    final quantity = double.tryParse(enteredQuantity) ?? 0;
    if (quantity <= 0) return;

    await store.adjustStock(
      outletId: outletId,
      productId: product.id,
      type: type,
      quantity: quantity,
      note: isIncoming
          ? 'Stok masuk dari aplikasi mobile'
          : 'Stok keluar dari aplikasi mobile',
    );

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          store.error ??
              'Stok ${isIncoming ? '+' : '-'}${quantity.toStringAsFixed(0)} ${product.unit} tersimpan dan tersinkron ke web.',
        ),
      ),
    );
  }

  Future<void> _openWhatsapp(Product product) async {
    final number = product.supplierWhatsappNumber;
    final webUri = product.supplierWhatsappUri;
    final messenger = ScaffoldMessenger.of(context);
    if (number == null || webUri == null) return;

    final appUri = Uri.parse('whatsapp://send?phone=$number');
    if (await canLaunchUrl(appUri)) {
      final opened = await launchUrl(
        appUri,
        mode: LaunchMode.externalApplication,
      ).catchError((_) => false);
      if (opened) return;
    }

    final opened = await launchUrl(
      webUri,
      mode: LaunchMode.externalApplication,
    ).catchError((_) => false);
    if (!opened) {
      messenger.showSnackBar(
        const SnackBar(
          content: Text(
            'Tidak dapat membuka WhatsApp. Pastikan aplikasi WhatsApp terpasang.',
          ),
        ),
      );
    }
  }

  Future<void> _promptSupplier(Product product) async {
    final store = widget.store;
    if (store == null) return;

    final messenger = ScaffoldMessenger.of(context);
    final input = await showDialog<_SupplierInput>(
      context: context,
      builder: (_) => _SupplierFormDialog(product: product),
    );
    if (input == null) return;

    await store.updateSupplier(
      productId: product.id,
      supplierName: input.name.isEmpty ? null : input.name,
      supplierPhone: input.phone.isEmpty ? null : input.phone,
      outletId: product.outletId,
    );

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(store.error ?? 'Info supplier berhasil disimpan.'),
      ),
    );
  }

  Widget _buildSupplierCard(Product product) {
    final hasPhone = product.supplierWhatsappUri != null;
    final name = product.supplierName?.trim() ?? '';

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Expanded(
                child: Text(
                  'Supplier Information',
                  style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                ),
              ),
              if (widget.store != null)
                IconButton(
                  tooltip: 'Edit info supplier',
                  onPressed: () => _promptSupplier(product),
                  icon: const Icon(Icons.edit_outlined, size: 20),
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (!product.hasSupplier) ...[
            Text(
              'Belum ada data supplier untuk produk ini.',
              style: TextStyle(color: context.appTextSecondary),
            ),
            if (widget.store != null) ...[
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                height: 46,
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppTheme.primary,
                    side: const BorderSide(color: AppTheme.primary),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  onPressed: () => _promptSupplier(product),
                  icon: const Icon(Icons.add_business_outlined),
                  label: const Text('Tambah Info Supplier'),
                ),
              ),
            ],
          ] else ...[
            _PriceRow(
              label: 'Supplier',
              value: name.isEmpty ? '-' : name,
            ),
            const SizedBox(height: 12),
            _PriceRow(
              label: 'WhatsApp',
              value: hasPhone ? 'wa.me/${product.supplierWhatsappNumber}' : '-',
            ),
            if (hasPhone) ...[
              const SizedBox(height: 16),
              SizedBox(
                width: double.infinity,
                height: 46,
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppTheme.secondary,
                    side: const BorderSide(color: AppTheme.secondary),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                  onPressed: () => _openWhatsapp(product),
                  icon: const Icon(Icons.chat_outlined),
                  label: const Text('Chat via WhatsApp'),
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }

  Widget _buildPriceCard(Product product) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Price Information',
            style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 18),
          _PriceRow(label: 'Purchase Price', value: currency(product.buyPrice)),
          const SizedBox(height: 12),
          _PriceRow(label: 'Selling Price', value: currency(product.sellPrice)),
        ],
      ),
    );
  }
}

class _SupplierInput {
  final String name;
  final String phone;

  const _SupplierInput({required this.name, required this.phone});
}

class _SupplierFormDialog extends StatefulWidget {
  final Product product;

  const _SupplierFormDialog({required this.product});

  @override
  State<_SupplierFormDialog> createState() => _SupplierFormDialogState();
}

class _SupplierFormDialogState extends State<_SupplierFormDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameController;
  late final TextEditingController _phoneController;

  @override
  void initState() {
    super.initState();
    _nameController =
        TextEditingController(text: widget.product.supplierName ?? '');
    _phoneController =
        TextEditingController(text: widget.product.supplierPhone ?? '');
  }

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    super.dispose();
  }

  void _submit() {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    Navigator.of(context).pop(
      _SupplierInput(
        name: _nameController.text.trim(),
        phone: _phoneController.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Info Supplier'),
      content: Form(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextFormField(
              controller: _nameController,
              textInputAction: TextInputAction.next,
              decoration: const InputDecoration(
                labelText: 'Nama Supplier',
                hintText: 'Contoh: PT Sumber Air',
              ),
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(
                labelText: 'No. HP / WhatsApp',
                hintText: 'Contoh: 0812 3456 7890',
                helperText: 'Otomatis dibuka lewat wa.me/62...',
              ),
              validator: (value) {
                final digits = (value ?? '').replaceAll(RegExp(r'\D'), '');
                if (digits.isEmpty) return null;
                if (digits.length < 8 || digits.length > 15) {
                  return 'Nomor HP tidak valid.';
                }
                return null;
              },
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Batal'),
        ),
        FilledButton(
          onPressed: _submit,
          child: const Text('Simpan'),
        ),
      ],
    );
  }
}

class _InfoCard extends StatelessWidget {
  final String title;
  final String value;
  final IconData icon;

  const _InfoCard({
    required this.title,
    required this.value,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: AppTheme.primary),
          const SizedBox(height: 14),
          Text(
            title,
            style: TextStyle(
              color: context.appTextSecondary,
              fontSize: 12,
            ),
          ),
          const SizedBox(height: 5),
          Text(
            value,
            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}

class _PriceRow extends StatelessWidget {
  final String label;
  final String value;

  const _PriceRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: TextStyle(color: context.appTextSecondary)),
        Text(value, style: const TextStyle(fontWeight: FontWeight.bold)),
      ],
    );
  }
}
