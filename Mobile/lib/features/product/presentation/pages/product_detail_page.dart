import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'package:myventory/widgets/outlet_product_picker.dart';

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

  /// True bila halaman dibuka untuk satu outlet saat daftar sedang Semua Outlet.
  /// Produk di daftar berupa stok gabungan, jadi halaman ini menyimpan produk
  /// outlet-nya sendiri dan memuat ulang dari server setelah ada perubahan.
  bool _pinnedToOutlet = false;

  @override
  void initState() {
    super.initState();
    _product = widget.product;
    _pinnedToOutlet = (widget.store?.isAllOutlets ?? false) &&
        widget.product.outletId != null;
  }

  Product get currentProduct => _pinnedToOutlet
      ? _product
      : (widget.store?.getProductById(_product.id) ?? _product);

  Future<void> _refreshPinned() async {
    final store = widget.store;
    if (!_pinnedToOutlet || store == null) return;
    final fresh =
        await store.fetchProduct(_product.id, outletId: _product.outletId);
    if (fresh != null && mounted) setState(() => _product = fresh);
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

  String currency(double value) => 'Rp ${_grouped(value)}';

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
    final bool isOutOfStock = product.stock <= 0;
    final outletCode = product.outletId != null
        ? widget.store?.outletCode(product.outletId)
        : ((widget.store?.isAllOutlets ?? false) ? 'Semua Outlet' : null);
    final bool isLowStock = !isOutOfStock && product.isLowStock;

    final String stockLabel;
    final Color stockFg;
    final Color stockBg;
    if (isOutOfStock) {
      stockLabel = 'Out of Stock';
      stockFg = context.appTextSecondary;
      stockBg = context.appSurfaceAlt;
    } else if (isLowStock) {
      stockLabel = 'Low Stock';
      stockFg = AppTheme.warning;
      stockBg = const Color(0xFFFEF3C7);
    } else {
      stockLabel = 'In Stock';
      stockFg = AppTheme.onSuccessContainer;
      stockBg = AppTheme.successContainer;
    }

    return Scaffold(
      backgroundColor: Theme.of(context).scaffoldBackgroundColor,
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            _buildTopBar(context, product),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
                child: Column(
                  children: [
                    _buildHeader(
                      context,
                      product,
                      stockLabel,
                      stockFg,
                      stockBg,
                      isOutOfStock,
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: _InfoCard(
                            title: outletCode == null
                                ? 'Current Stock'
                                : 'Stock · $outletCode',
                            value: '${product.stock} ${product.unit}',
                            icon: Icons.inventory_2_outlined,
                            color: AppTheme.primary,
                          ),
                        ),
                        const SizedBox(width: 12),
                        Expanded(
                          child: _InfoCard(
                            title: 'Minimum Stock',
                            value: '${product.minStock} ${product.unit}',
                            icon: Icons.warning_amber_outlined,
                            color: AppTheme.warning,
                            onEdit:
                                widget.store != null && product.stockId != null
                                    ? () => _promptMinStock(product)
                                    : null,
                          ),
                        ),
                      ],
                    ),
                    if (widget.store != null && product.outletId != null) ...[
                      const SizedBox(height: 12),
                      SizedBox(
                        width: double.infinity,
                        height: 48,
                        child: FilledButton.icon(
                          style: FilledButton.styleFrom(
                            backgroundColor: AppTheme.primary,
                            shape: RoundedRectangleBorder(
                              borderRadius: BorderRadius.circular(
                                AppTheme.radiusSmall,
                              ),
                            ),
                          ),
                          onPressed: () => _promptAddStock(context, product),
                          icon: const Icon(Icons.add_box_outlined, size: 20),
                          label: const Text('Tambah Stok'),
                        ),
                      ),
                    ],
                    const SizedBox(height: 12),
                    _buildPriceCard(context, product),
                    const SizedBox(height: 12),
                    _buildSupplierCard(context, product),
                    const SizedBox(height: 12),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: context.appBlueTint,
                        borderRadius:
                            BorderRadius.circular(AppTheme.radiusSmall),
                      ),
                      child: Row(
                        children: [
                          const Icon(
                            Icons.info_outline,
                            color: AppTheme.primary,
                            size: 20,
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'Stok masuk bisa ditambahkan dari aplikasi ini. Perubahan harga dan batas minimum dilakukan dari dashboard web.',
                              style: TextStyle(
                                fontSize: 12,
                                height: 1.5,
                                color: context.appTextPrimary,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTopBar(BuildContext context, Product product) {
    return Container(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
      child: Row(
        children: [
          InkWell(
            onTap: () => Navigator.of(context).maybePop(),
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
              child: Icon(
                Icons.arrow_back,
                size: 20,
                color: context.appTextPrimary,
              ),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Product Detail',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: context.appTextPrimary,
              ),
            ),
          ),
          if (widget.store != null)
            InkWell(
              onTap: () => _promptSupplier(product),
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
                child: Icon(
                  Icons.edit_outlined,
                  size: 19,
                  color: context.appTextPrimary,
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildHeader(
    BuildContext context,
    Product product,
    String stockLabel,
    Color stockFg,
    Color stockBg,
    bool isOutOfStock,
  ) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
        boxShadow: [
          BoxShadow(
            color: AppTheme.primary.withValues(alpha: 0.06),
            blurRadius: 12,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Row(
        children: [
          Container(
            width: 72,
            height: 72,
            decoration: BoxDecoration(
              color: context.appBlueTint,
              borderRadius: BorderRadius.circular(AppTheme.radius),
            ),
            child: Icon(
              isOutOfStock
                  ? Icons.remove_shopping_cart_outlined
                  : Icons.inventory_2_outlined,
              size: 34,
              color: isOutOfStock ? context.appTextSecondary : AppTheme.primary,
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  product.name,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 18,
                    height: 1.3,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -0.2,
                    color: context.appTextPrimary,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  [
                    if ((product.sku ?? '').isNotEmpty) product.sku!,
                    if (product.category.isNotEmpty) product.category,
                  ].join(' · '),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    color: context.appTextSecondary,
                  ),
                ),
                const SizedBox(height: 8),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                  decoration: BoxDecoration(
                    color: stockBg,
                    borderRadius: BorderRadius.circular(999),
                  ),
                  child: Text(
                    stockLabel,
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: stockFg,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _promptMinStock(Product product) async {
    final store = widget.store;
    if (store == null) return;

    // Stok gabungan (Semua Outlet) tidak punya satu baris stok, jadi outlet
    // dipilih dulu agar batas minimum tersimpan pada stok outlet tersebut.
    var target = product;
    if (target.stockId == null) {
      if (store.outlets.isEmpty) return;
      final picked = await showOutletProductPicker(
        context: context,
        store: store,
        product: product,
      );
      if (picked == null || !mounted) return;
      target = picked;
    }
    final stockId = target.stockId;
    if (stockId == null) return;

    final messenger = ScaffoldMessenger.of(context);
    final controller = TextEditingController(
      text: target.minStock.toString(),
    );
    final formKey = GlobalKey<FormState>();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Batas Minimum Stok'),
        content: Form(
          key: formKey,
          child: TextFormField(
            controller: controller,
            autofocus: true,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Minimum (${target.unit})',
              helperText: 'Berlaku juga di dashboard web.',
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

    await store.setMinStock(stockId, minimum);
    await _refreshPinned();

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          store.error ?? 'Batas minimum stok diperbarui.',
        ),
      ),
    );
  }

  Future<void> _promptAddStock(BuildContext context, Product product) async {
    final store = widget.store;
    final outletId = product.outletId;
    if (store == null || outletId == null) return;

    final controller = TextEditingController();
    final formKey = GlobalKey<FormState>();
    final messenger = ScaffoldMessenger.of(context);

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('Tambah Stok ${product.name}'),
        content: Form(
          key: formKey,
          child: TextFormField(
            controller: controller,
            autofocus: true,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: 'Jumlah masuk (${product.unit})',
              hintText: '0',
            ),
            validator: (value) {
              final parsed =
                  double.tryParse((value ?? '').trim().replaceAll(',', '.'));
              if (parsed == null || parsed <= 0) {
                return 'Masukkan jumlah lebih dari 0';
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

    final quantity =
        double.tryParse(controller.text.trim().replaceAll(',', '.')) ?? 0;
    if (quantity <= 0) return;

    await store.adjustStock(
      outletId: outletId,
      productId: product.id,
      type: 'in',
      quantity: quantity,
      note: 'Stok masuk dari aplikasi mobile',
    );
    await _refreshPinned();

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(
          store.error ??
              'Stok +${quantity.toStringAsFixed(0)} ${product.unit} tersimpan dan tersinkron ke web.',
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
    await _refreshPinned();

    if (!mounted) return;
    messenger.showSnackBar(
      SnackBar(
        content: Text(store.error ?? 'Info supplier berhasil disimpan.'),
      ),
    );
  }

  Widget _buildSupplierCard(BuildContext context, Product product) {
    final hasPhone = product.supplierWhatsappUri != null;
    final name = product.supplierName?.trim() ?? '';

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  'Supplier Information',
                  style: TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: context.appTextPrimary,
                  ),
                ),
              ),
              if (widget.store != null)
                IconButton(
                  tooltip: 'Edit info supplier',
                  visualDensity: VisualDensity.compact,
                  onPressed: () => _promptSupplier(product),
                  icon: Icon(
                    Icons.edit_outlined,
                    size: 20,
                    color: context.appTextSecondary,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 8),
          if (!product.hasSupplier) ...[
            Text(
              'Belum ada data supplier untuk produk ini.',
              style: TextStyle(fontSize: 12, color: context.appTextSecondary),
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
                      borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
                    ),
                  ),
                  onPressed: () => _promptSupplier(product),
                  icon: const Icon(Icons.add_business_outlined, size: 20),
                  label: const Text('Tambah Info Supplier'),
                ),
              ),
            ],
          ] else ...[
            _PriceRow(
              label: 'Supplier',
              value: name.isEmpty ? '-' : name,
            ),
            const SizedBox(height: 10),
            _PriceRow(
              label: 'WhatsApp',
              value: hasPhone ? 'wa.me/${product.supplierWhatsappNumber}' : '-',
            ),
            if (hasPhone) ...[
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                height: 46,
                child: OutlinedButton.icon(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppTheme.success,
                    side: const BorderSide(color: AppTheme.success),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
                    ),
                  ),
                  onPressed: () => _openWhatsapp(product),
                  icon: const Icon(Icons.chat_outlined, size: 20),
                  label: const Text('Chat via WhatsApp'),
                ),
              ),
            ],
          ],
        ],
      ),
    );
  }

  Widget _buildPriceCard(BuildContext context, Product product) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Price Information',
            style: TextStyle(
              fontSize: 15,
              fontWeight: FontWeight.w700,
              color: context.appTextPrimary,
            ),
          ),
          const SizedBox(height: 14),
          _PriceRow(label: 'Purchase Price', value: currency(product.buyPrice)),
          const SizedBox(height: 10),
          _PriceRow(
            label: 'Selling Price',
            value: currency(product.sellPrice),
            highlight: true,
          ),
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
  final Color color;
  final VoidCallback? onEdit;

  const _InfoCard({
    required this.title,
    required this.value,
    required this.icon,
    this.color = AppTheme.primary,
    this.onEdit,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.4)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, color: color, size: 20),
              const Spacer(),
              if (onEdit != null)
                InkWell(
                  onTap: onEdit,
                  borderRadius: BorderRadius.circular(999),
                  child: Padding(
                    padding: const EdgeInsets.all(2),
                    child: Icon(
                      Icons.edit_outlined,
                      size: 16,
                      color: context.appTextSecondary,
                    ),
                  ),
                ),
            ],
          ),
          const SizedBox(height: 10),
          Text(
            title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 11,
              color: context.appTextSecondary,
            ),
          ),
          const SizedBox(height: 4),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: Alignment.centerLeft,
            child: Text(
              value,
              maxLines: 1,
              style: TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w800,
                color: context.appTextPrimary,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _PriceRow extends StatelessWidget {
  final String label;
  final String value;
  final bool highlight;

  const _PriceRow({
    required this.label,
    required this.value,
    this.highlight = false,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          label,
          style: TextStyle(fontSize: 12, color: context.appTextSecondary),
        ),
        const SizedBox(width: 12),
        Flexible(
          child: Text(
            value,
            textAlign: TextAlign.right,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: highlight ? AppTheme.primary : context.appTextPrimary,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ),
      ],
    );
  }
}
