import 'package:flutter/material.dart';

import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'package:myventory/widgets/outlet_product_picker.dart';
import 'package:myventory/widgets/outlet_selector.dart';
import 'package:myventory/widgets/product_card.dart';
import 'package:myventory/features/product/presentation/pages/product_detail_page.dart';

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
  final TextEditingController searchController = TextEditingController();

  String selectedFilter = 'All';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        _load(page: 1);
      }
    });
  }

  Future<void> _load({int page = 1}) async {
    await widget.store.load(page: page);
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return AnimatedBuilder(
      animation: widget.store,
      builder: (context, __) {
        final search = searchController.text.toLowerCase();

        final filteredProducts = widget.store.products.where((product) {
          final matchesSearch = product.name.toLowerCase().contains(search);

          bool matchesFilter = true;
          // Sama dengan Dashboard: Low Stock = stok <= minimum (termasuk habis),
          // Sold Stock = habis, Safe Stock = di atas minimum.
          if (selectedFilter == 'Low Stock') {
            matchesFilter = product.isLowStock;
          } else if (selectedFilter == 'Safe Stock') {
            matchesFilter = !product.isLowStock;
          } else if (selectedFilter == 'Sold Stock') {
            matchesFilter = product.stock <= 0;
          }

          return matchesSearch && matchesFilter;
        }).toList();

        return Container(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [
                Color(0xFFEAF2FF),
                Color(0xFFF5F7FB),
              ],
            ),
          ),
          child: SafeArea(
            child: Scaffold(
              backgroundColor: Colors.transparent,
              body: Padding(
                padding: const EdgeInsets.fromLTRB(20, 20, 20, 5),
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
                                  fontSize: 28,
                                  fontWeight: FontWeight.bold,
                                  color: AppTheme.textPrimary,
                                  fontFamily: textFamily,
                                ),
                              ),
                              const SizedBox(height: 5),
                              Text(
                                widget.store.isAllOutlets
                                    ? 'Stok gabungan semua outlet'
                                    : 'Stok outlet ${widget.store.selectedOutletLabel}',
                                style: TextStyle(
                                  color: AppTheme.textSecondary,
                                  fontFamily: textFamily,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 14),
                        Container(
                          width: 46,
                          height: 46,
                          decoration: BoxDecoration(
                            color: AppTheme.primary.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(15),
                          ),
                          child: const Icon(
                            Icons.inventory_2_outlined,
                            color: AppTheme.primary,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    // Di bawah judul (bukan di samping) agar tidak overflow di layar sempit.
                    OutletSelector(store: widget.store),
                    const SizedBox(height: 16),
                    TextField(
                      controller: searchController,
                      onChanged: (__) => setState(() {}),
                      style: TextStyle(fontFamily: textFamily),
                      decoration: InputDecoration(
                        hintText: 'Search products...',
                        hintStyle: TextStyle(
                          color: AppTheme.textSecondary,
                          fontFamily: textFamily,
                        ),
                        prefixIcon: const Icon(
                          Icons.search,
                          color: AppTheme.primary,
                        ),
                        filled: true,
                        fillColor: Colors.white,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(16),
                          borderSide: BorderSide.none,
                        ),
                      ),
                    ),
                    const SizedBox(height: 15),
                    // Filter Chips (All, Low Stock, Safe Stock, Sold Stock)
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          _buildChoiceChip('All', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip('Low Stock', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip('Safe Stock', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip('Sold Stock', textFamily),
                        ],
                      ),
                    ),
                    const SizedBox(height: 15),
                    Expanded(
                      child: Column(
                        children: [
                          Expanded(
                            child: filteredProducts.isEmpty
                                ? Center(
                                    child: Text(
                                      'No products found.',
                                      style: TextStyle(
                                        color: AppTheme.textSecondary,
                                        fontFamily: textFamily,
                                      ),
                                    ),
                                  )
                                : ListView.separated(
                                    padding: const EdgeInsets.only(bottom: 10),
                                    itemCount: filteredProducts.length,
                                    separatorBuilder: (a, b) =>
                                        const SizedBox(height: 10),
                                    itemBuilder: (context, index) {
                                      final product = filteredProducts[index];
                                      return ProductCard(
                                        product: product,
                                        onTap: () => _openDetail(product),
                                      );
                                    },
                                  ),
                          ),
                          _buildPaginationNavigator(textFamily),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }

  /// Saat Semua Outlet aktif, pengguna memilih dulu outlet yang ingin dilihat
  /// detailnya (stok gabungan tidak punya satu outlet).
  Future<void> _openDetail(Product product) async {
    var target = product;
    if (widget.store.isAllOutlets && widget.store.outlets.isNotEmpty) {
      final picked = await showOutletProductPicker(
        context: context,
        store: widget.store,
        product: product,
      );
      if (picked == null || !mounted) return;
      target = picked;
    }
    if (!mounted) return;
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (__) => ProductDetailPage(
          product: target,
          store: widget.store,
        ),
      ),
    );
  }

  Widget _buildPaginationNavigator(String textFamily) {
    final int currentPage = widget.store.currentPage;
    final int lastPage = widget.store.lastPage;

    if (lastPage <= 1) return const SizedBox.shrink();
    final loading = widget.store.loading;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Center(
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 4),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: Colors.grey.shade200),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              IconButton(
                tooltip: 'Halaman sebelumnya',
                visualDensity: VisualDensity.compact,
                onPressed: !loading && currentPage > 1
                    ? () => _load(page: currentPage - 1)
                    : null,
                icon: const Icon(Icons.chevron_left_rounded),
              ),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 8),
                child: Text(
                  '$currentPage / $lastPage',
                  style: TextStyle(
                    color: AppTheme.textPrimary,
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Halaman berikutnya',
                visualDensity: VisualDensity.compact,
                onPressed: !loading && currentPage < lastPage
                    ? () => _load(page: currentPage + 1)
                    : null,
                icon: const Icon(Icons.chevron_right_rounded),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildChoiceChip(String label, String textFamily) {
    final isSelected = selectedFilter == label;
    return ChoiceChip(
      label: Text(
        label,
        style: TextStyle(fontFamily: textFamily),
      ),
      selected: isSelected,
      selectedColor: AppTheme.primary.withValues(alpha: 0.12),
      checkmarkColor: AppTheme.primary,
      labelStyle: TextStyle(
        color: isSelected ? AppTheme.primary : AppTheme.textSecondary,
        fontWeight: FontWeight.w600,
        fontFamily: textFamily,
      ),
      onSelected: (__) {
        setState(() {
          selectedFilter = label;
        });
      },
    );
  }
}