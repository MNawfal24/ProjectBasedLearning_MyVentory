import 'package:material_ui/material_ui.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/features/product/presentation/pages/product_detail_page.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'package:myventory/widgets/product_card.dart';

class ProductsPage extends StatefulWidget {
  final InventoryStore store;

  const ProductsPage({
    super.key,
    required this.store,
  });

  @override
  State<ProductsPage> createState() => _ProductsPageState();
}

class _ProductsPageState extends State<ProductsPage> {
  static const _pageSize = 20;

  final TextEditingController searchController = TextEditingController();

  String _status = 'all';
  int _page = 1;
  bool _loading = false;
  String? _outletSnapshot;

  @override
  void initState() {
    super.initState();
    _outletSnapshot = widget.store.selectedOutletId;
    widget.store.addListener(_onStoreChanged);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _loadAll();
    });
  }

  @override
  void dispose() {
    widget.store.removeListener(_onStoreChanged);
    searchController.dispose();
    super.dispose();
  }

  void _onStoreChanged() {
    final outletId = widget.store.selectedOutletId;
    if (outletId == _outletSnapshot) return;
    _outletSnapshot = outletId;
    if (mounted) setState(() => _page = 1);
  }

  Future<void> _loadAll() async {
    setState(() => _loading = true);
    // Daftar produk selalu untuk satu outlet: stok gabungan "Semua Outlet"
    // bukan angka satuan, jadi tidak dipakai di halaman ini.
    final stores = widget.store;
    if (stores.isAllOutlets && stores.outlets.isNotEmpty) {
      await stores.selectFirstOutlet();
    } else {
      await stores.loadAllProducts();
    }
    if (mounted) setState(() => _loading = false);
  }

  List<Product> _source() => widget.store.allProducts.isNotEmpty
      ? widget.store.allProducts
      : widget.store.products;

  List<Product> _filtered(List<Product> products) {
    final search = searchController.text.trim().toLowerCase();
    return products.where((product) {
      final matchesSearch = search.isEmpty ||
          product.name.toLowerCase().contains(search) ||
          (product.sku ?? '').toLowerCase().contains(search);
      final matchesStatus = switch (_status) {
        'in-stock' => product.stock > product.minStock,
        'low-stock' => product.isLowStock && product.stock > 0,
        'out-of-stock' => product.stock <= 0,
        _ => true,
      };
      return matchesSearch && matchesStatus;
    }).toList();
  }

  void _resetPage() {
    if (_page != 1) _page = 1;
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, __) {
        final source = _source();
        final filtered = _filtered(source);
        final totalPages =
            filtered.isEmpty ? 1 : (filtered.length / _pageSize).ceil();
        final currentPage = _page.clamp(1, totalPages);
        final start = (currentPage - 1) * _pageSize;
        final visible = filtered.skip(start).take(_pageSize).toList();

        return Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: context.appPageGradient,
            ),
          ),
          child: SafeArea(
            bottom: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 14, 16, 0),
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
                              'Products',
                              style: TextStyle(
                                fontSize: 24,
                                height: 1.2,
                                fontWeight: FontWeight.w800,
                                letterSpacing: -0.3,
                                color: context.appTextPrimary,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              '${widget.store.selectedOutletLabel} · '
                              '${visible.length} dari ${filtered.length} produk',
                              style: TextStyle(
                                fontSize: 12,
                                color: context.appTextSecondary,
                                fontFeatures: const [
                                  FontFeature.tabularFigures(),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (_loading)
                        const Padding(
                          padding: EdgeInsets.only(left: 8),
                          child: SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          ),
                        ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  _buildOutletChips(context),
                  const SizedBox(height: 12),
                  _buildSearch(context),
                  const SizedBox(height: 12),
                  _buildStatusChips(context),
                  const SizedBox(height: 12),
                  Expanded(
                    child: visible.isEmpty
                        ? _buildEmpty(context)
                        : ListView.separated(
                            padding: const EdgeInsets.only(bottom: 8),
                            itemCount: visible.length,
                            separatorBuilder: (_, __) =>
                                const SizedBox(height: 10),
                            itemBuilder: (context, index) {
                              final product = visible[index];
                              return ProductCard(
                                product: product,
                                onTap: () => _openDetail(product),
                              );
                            },
                          ),
                  ),
                  _buildPagination(context, currentPage, totalPages),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _buildOutletChips(BuildContext context) {
    final outlets = widget.store.outlets;
    if (outlets.isEmpty) return const SizedBox.shrink();
    final selected = widget.store.selectedOutletId;

    return SizedBox(
      height: 34,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: outlets.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, index) {
          final outlet = outlets[index];
          final active = outlet.id == selected;
          return GestureDetector(
            onTap: () => widget.store.selectOutlet(outlet.id),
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
                  Icon(
                    Icons.storefront_outlined,
                    size: 16,
                    color: active ? AppTheme.primary : context.appTextSecondary,
                  ),
                  const SizedBox(width: 6),
                  Text(
                    outlet.code,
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

  Widget _buildSearch(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        border: Border.all(color: context.appBorder.withValues(alpha: 0.6)),
        boxShadow: [
          BoxShadow(
            color: AppTheme.primary.withValues(alpha: 0.04),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: TextField(
        controller: searchController,
        onChanged: (_) => setState(_resetPage),
        textInputAction: TextInputAction.search,
        decoration: InputDecoration(
          hintText: 'Search product name or SKU...',
          hintStyle: TextStyle(
            fontSize: 13,
            color: context.appTextSecondary,
          ),
          prefixIcon: Icon(
            Icons.search,
            size: 20,
            color: context.appTextSecondary,
          ),
          border: InputBorder.none,
          enabledBorder: InputBorder.none,
          focusedBorder: InputBorder.none,
          filled: false,
          contentPadding: const EdgeInsets.symmetric(vertical: 12),
        ),
      ),
    );
  }

  Widget _buildStatusChips(BuildContext context) {
    const items = <(String, String)>[
      ('all', 'All'),
      ('in-stock', 'In Stock'),
      ('low-stock', 'Low Stock'),
      ('out-of-stock', 'Out of Stock'),
    ];
    return SizedBox(
      height: 34,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        itemCount: items.length,
        separatorBuilder: (_, __) => const SizedBox(width: 8),
        itemBuilder: (context, index) {
          final (value, label) = items[index];
          final active = value == _status;
          return GestureDetector(
            onTap: () => setState(() {
              _status = value;
              _page = 1;
            }),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 7),
              decoration: BoxDecoration(
                color: active ? AppTheme.primary : context.appSurface,
                borderRadius: BorderRadius.circular(999),
                border: Border.all(
                  color: active
                      ? AppTheme.primary
                      : context.appBorder.withValues(alpha: 0.6),
                ),
              ),
              child: Text(
                label,
                style: TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w600,
                  color: active ? Colors.white : context.appTextSecondary,
                ),
              ),
            ),
          );
        },
      ),
    );
  }

  Widget _buildEmpty(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 56,
            height: 56,
            decoration: BoxDecoration(
              color: context.appBlueTint,
              shape: BoxShape.circle,
            ),
            child: const Icon(
              Icons.inventory_2_outlined,
              color: AppTheme.brandBlue,
            ),
          ),
          const SizedBox(height: 12),
          Text(
            'No matching products',
            style: TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w700,
              color: context.appTextPrimary,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            'Coba ubah kata kunci atau filter.',
            style: TextStyle(fontSize: 12, color: context.appTextSecondary),
          ),
        ],
      ),
    );
  }

  Widget _buildPagination(
    BuildContext context,
    int currentPage,
    int totalPages,
  ) {
    if (totalPages <= 1) return const SizedBox(height: 8);

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          IconButton(
            tooltip: 'Halaman sebelumnya',
            visualDensity: VisualDensity.compact,
            onPressed: currentPage > 1
                ? () => setState(() => _page = currentPage - 1)
                : null,
            icon: const Icon(Icons.chevron_left_rounded),
          ),
          Text(
            '$currentPage / $totalPages',
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: context.appTextPrimary,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
          IconButton(
            tooltip: 'Halaman berikutnya',
            visualDensity: VisualDensity.compact,
            onPressed: currentPage < totalPages
                ? () => setState(() => _page = currentPage + 1)
                : null,
            icon: const Icon(Icons.chevron_right_rounded),
          ),
        ],
      ),
    );
  }

  /// Daftar sudah terikat ke satu outlet, jadi detail dibuka apa adanya.
  void _openDetail(Product product) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (__) => ProductDetailPage(
          product: product,
          store: widget.store,
        ),
      ),
    );
  }
}
