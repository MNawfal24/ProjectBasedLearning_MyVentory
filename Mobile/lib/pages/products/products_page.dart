import 'package:flutter/material.dart';

import 'package:myventory/data/mock_data.dart';
import 'package:myventory/widgets/app_theme.dart';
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
          if (selectedFilter == 'Low Stock') {
            matchesFilter = product.isLowStock;
          } else if (selectedFilter == 'Safe Stock') {
            // Sesuaikan kondisi safe stock jika ada propertinya, contoh: stock di atas batas minimum
            matchesFilter = !product.isLowStock && product.stock > 0;
          } else if (selectedFilter == 'Sold Stock') {
            // Sesuaikan kondisi sold/out of stock jika ada propertinya (misal stock == 0)
            matchesFilter = product.stock == 0;
          }

          return matchesSearch && matchesFilter;
        }).toList();

        return Container(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: context.appPageGradient,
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
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Products',
                              style: TextStyle(
                                fontSize: 28,
                                fontWeight: FontWeight.bold,
                                color: context.appTextPrimary,
                                fontFamily: textFamily,
                              ),
                            ),
                            const SizedBox(height: 5),
                            Text(
                              'Stok dan harga dari dashboard',
                              style: TextStyle(
                                color: context.appTextSecondary,
                                fontFamily: textFamily,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),
                    TextField(
                      controller: searchController,
                      onChanged: (__) => setState(() {}),
                      style: TextStyle(fontFamily: textFamily),
                      decoration: InputDecoration(
                        hintText: 'Search products...',
                        hintStyle: TextStyle(
                          color: context.appTextSecondary,
                          fontFamily: textFamily,
                        ),
                        prefixIcon: const Icon(
                          Icons.search,
                          color: AppTheme.primary,
                        ),
                        filled: true,
                        fillColor: context.appSurface,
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
                          _buildChoiceChip(context, 'All', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip(context, 'Low Stock', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip(context, 'Safe Stock', textFamily),
                          const SizedBox(width: 8),
                          _buildChoiceChip(context, 'Sold Stock', textFamily),
                        ],
                      ),
                    ),
                    const SizedBox(height: 15),
                    Expanded(
                      child: filteredProducts.isEmpty
                          ? Center(
                              child: Text(
                                'No products found.',
                                style: TextStyle(
                                  color: context.appTextSecondary,
                                  fontFamily: textFamily,
                                ),
                              ),
                            )
                          : Column(
                              children: [
                                Expanded(
                                  child: ListView.separated(
                                    padding: const EdgeInsets.only(bottom: 10),
                                    itemCount: filteredProducts.length,
                                    separatorBuilder: (a, b) =>
                                        const SizedBox(height: 10),
                                    itemBuilder: (context, index) {
                                      final product = filteredProducts[index];

                                      return ProductCard(
                                        product: product,
                                        onTap: () {
                                          Navigator.push(
                                            context,
                                            MaterialPageRoute(
                                              builder: (__) =>
                                                  ProductDetailPage(
                                                product: product,
                                                store: widget.store,
                                              ),
                                            ),
                                          );
                                        },
                                      );
                                    },
                                  ),
                                ),
                                _buildPaginationNavigator(context, textFamily),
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

  Widget _buildPaginationNavigator(BuildContext context, String textFamily) {
    final int currentPage = widget.store.currentPage;
    final int lastPage = widget.store.lastPage;

    if (lastPage <= 1) return const SizedBox.shrink();

    return Container(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          // Prev Button
          TextButton(
            onPressed:
                currentPage > 1 ? () => _load(page: currentPage - 1) : null,
            child: Text(
              '← Prev',
              style: TextStyle(
                color: currentPage > 1
                    ? AppTheme.primary
                    : context.appTextSecondary,
                fontFamily: textFamily,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          const SizedBox(width: 8),
          // Page Numbers
          ...List.generate(lastPage, (index) {
            final pageNum = index + 1;
            // Tampilkan halaman pertama, terakhir, dan sekitar halaman aktif agar tidak terlalu panjang
            if (pageNum == 1 ||
                pageNum == lastPage ||
                (pageNum >= currentPage - 1 && pageNum <= currentPage + 1)) {
              final isSelected = pageNum == currentPage;
              return GestureDetector(
                onTap: () => _load(page: pageNum),
                child: Container(
                  margin: const EdgeInsets.symmetric(horizontal: 4),
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: isSelected ? AppTheme.primary : context.appSurface,
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(
                      color: isSelected ? AppTheme.primary : context.appBorder,
                    ),
                  ),
                  child: Text(
                    '$pageNum',
                    style: TextStyle(
                      color: isSelected ? Colors.white : context.appTextPrimary,
                      fontWeight: FontWeight.bold,
                      fontFamily: textFamily,
                      fontSize: 12,
                    ),
                  ),
                ),
              );
            } else if (pageNum == currentPage - 2 ||
                pageNum == currentPage + 2) {
              return Text('...',
                  style: TextStyle(color: context.appTextSecondary));
            }
            return const SizedBox.shrink();
          }),
          const SizedBox(width: 8),
          // Next Button
          TextButton(
            onPressed: currentPage < lastPage
                ? () => _load(page: currentPage + 1)
                : null,
            child: Text(
              'Next →',
              style: TextStyle(
                color: currentPage < lastPage
                    ? AppTheme.primary
                    : context.appTextSecondary,
                fontFamily: textFamily,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildChoiceChip(
    BuildContext context,
    String label,
    String textFamily,
  ) {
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
        color: isSelected ? AppTheme.primary : context.appTextSecondary,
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
