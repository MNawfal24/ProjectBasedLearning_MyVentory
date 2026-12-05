import 'package:dio/dio.dart';
import 'package:myventory/features/product/domain/entities/product.dart';

/// Akses data mentah ke endpoint produk, stok, dan ringkasan API backend.
class ProductRemoteDataSource {
  final Dio dio;

  ProductRemoteDataSource(this.dio);

  /// Daftar produk beserta saldo stok di outlet tertentu.
  Future<List<Product>> getProducts({String? outletId}) async {
    final query = <String, dynamic>{};
    if (outletId != null && outletId.isNotEmpty) {
      query['outlet_id'] = outletId;
    }
    final response = await dio.get('/products', queryParameters: query);
    final data = response.data as Map<String, dynamic>;
    final list = (data['data'] as List? ?? <dynamic>[]);
    return list
        .map((e) => _productFromJson(e as Map<String, dynamic>))
        .toList();
  }

  /// Daftar produk beserta saldo stok di outlet tertentu dengan paginasi.
  Future<Map<String, dynamic>> getProductsPaged(
      {int page = 1, int perPage = 20, String? outletId}) async {
    final query = <String, dynamic>{
      'page': page,
      'per_page': perPage,
    };
    if (outletId != null && outletId.isNotEmpty) {
      query['outlet_id'] = outletId;
    }
    final response = await dio.get('/products', queryParameters: query);
    final data = response.data as Map<String, dynamic>;

    final list = (data['data'] as List? ?? <dynamic>[]);
    final meta = data['meta'] ?? data;
    final int currentPage =
        meta['current_page'] ?? data['current_page'] ?? page;
    final int lastPage = meta['last_page'] ?? data['last_page'] ?? 1;

    return {
      'data':
          list.map((e) => _productFromJson(e as Map<String, dynamic>)).toList(),
      'current_page': currentPage,
      'last_page': lastPage,
      'total': meta['total'] ?? data['total'] ?? list.length,
    };
  }

  /// Detail satu produk.
  Future<Product> getProductById(String id, {String? outletId}) async {
    final query = <String, dynamic>{};
    if (outletId != null && outletId.isNotEmpty) {
      query['outlet_id'] = outletId;
    }
    final response = await dio.get('/products/$id', queryParameters: query);
    return _productFromJson(response.data['data'] as Map<String, dynamic>);
  }

  /// Tambah produk (termasuk saldo stok awal jika disediakan).
  Future<Product> addProduct(Product product) async {
    final response =
        await dio.post('/products', data: _productToRequest(product));
    return _productFromJson(response.data['data'] as Map<String, dynamic>);
  }

  /// Perbarui produk (informasi produk tanpa mengubah saldo stok yang tercatat di ledger).
  Future<Product> updateProduct(Product product) async {
    final response = await dio.patch('/products/${product.id}',
        data: _updateProductToRequest(product));
    return _productFromJson(response.data['data'] as Map<String, dynamic>);
  }

  /// Perbarui kontak supplier tanpa mengubah harga atau saldo stok.
  Future<Product> updateSupplier({
    required String productId,
    String? supplierName,
    String? supplierPhone,
    String? outletId,
  }) async {
    final data = <String, dynamic>{
      'supplier_name': supplierName,
      'supplier_phone': supplierPhone,
    };
    if (outletId != null && outletId.isNotEmpty) {
      data['outlet_id'] = outletId;
    }
    final response =
        await dio.patch('/products/$productId/supplier', data: data);
    return _productFromJson(response.data['data'] as Map<String, dynamic>);
  }

  /// Hapus produk (soft delete di server).
  Future<void> deleteProduct(String id) async {
    await dio.delete('/products/$id');
  }

  /// Catat pergerakan stok melalui StockLedger di server.
  Future<void> recordStockMovement({
    required String outletId,
    required String productId,
    required String type,
    required double quantity,
    String? note,
  }) async {
    await dio.post('/stocks/movements', data: {
      'outlet_id': outletId,
      'product_id': productId,
      'type': type,
      'quantity': quantity,
      'note': note,
    });
  }

  /// Perbarui jumlah minimum stok.
  Future<void> setMinStock(String stockId, double minQuantity) async {
    await dio.patch('/stocks/$stockId', data: {'min_quantity': minQuantity});
  }

  /// Baris stok per outlet per produk dari `/stocks`. Ini sumber angka stok
  /// satuan (bukan gabungan semua outlet), termasuk `min_quantity` tiap outlet.
  Future<Map<String, dynamic>> getStocksPaged({
    int page = 1,
    int perPage = 100,
    String? outletId,
  }) async {
    final query = <String, dynamic>{
      'page': page,
      'per_page': perPage,
    };
    if (outletId != null && outletId.isNotEmpty && outletId != 'all') {
      query['outlet_id'] = outletId;
    }
    final response = await dio.get('/stocks', queryParameters: query);
    final data = response.data as Map<String, dynamic>;
    final list = (data['data'] as List? ?? <dynamic>[]);
    final meta = data['meta'] ?? data;
    return {
      'data': list
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList(),
      'last_page': meta['last_page'] ?? data['last_page'] ?? 1,
      'current_page': meta['current_page'] ?? data['current_page'] ?? page,
    };
  }

  /// Daftar outlet.
  Future<List<Map<String, dynamic>>> getOutlets() async {
    final response = await dio.get('/outlets');
    return (response.data['data'] as List).cast<Map<String, dynamic>>();
  }

  /// Ringkasan dashboard lengkap: stats, recent transactions, outlets, forecast.
  Future<Map<String, dynamic>> getDashboardSummary(
      {int days = 30, String? outletId}) async {
    final query = <String, dynamic>{'days': days};
    if (outletId != null && outletId.isNotEmpty) {
      query['outlet_id'] = outletId;
    }
    final response =
        await dio.get('/dashboard/summary', queryParameters: query);
    return (response.data as Map).cast<String, dynamic>();
  }

  Product _productFromJson(Map<String, dynamic> json) {
    return Product(
      id: json['id'].toString(),
      name: json['name'] ?? '',
      category: json['category'] ?? '',
      unit: (json['unit'] ?? 'pcs').toString(),
      buyPrice: _toDouble(json['buy_price']),
      sellPrice: _toDouble(json['sell_price']),
      stock: _toInt(json['stock']),
      minStock: _toInt(json['min_stock']),
      sku: json['sku'],
      isActive: json['is_active'] == true,
      stockId: json['stock_id']?.toString(),
      outletId: json['outlet_id']?.toString(),
      supplierName: json['supplier_name']?.toString(),
      supplierPhone: json['supplier_phone']?.toString(),
    );
  }

  Map<String, dynamic> _productToRequest(Product product) {
    return {
      'name': product.name,
      'sku': product.sku,
      'category': product.category,
      'unit': product.unit,
      'sell_price': product.sellPrice,
      'buy_price': product.buyPrice,
      'supplier_name': product.supplierName,
      'supplier_phone': product.supplierPhone,
      'is_active': product.isActive,
      'outlet_id': product.outletId,
      'stock': product.stock,
      'min_stock': product.minStock,
    };
  }

  Map<String, dynamic> _updateProductToRequest(Product product) {
    return {
      'name': product.name,
      'sku': product.sku,
      'category': product.category,
      'unit': product.unit,
      'sell_price': product.sellPrice,
      'buy_price': product.buyPrice,
      'supplier_name': product.supplierName,
      'supplier_phone': product.supplierPhone,
      'is_active': product.isActive,
      'outlet_id': product.outletId,
      'min_stock': product.minStock,
    };
  }

  double _toDouble(dynamic v) {
    if (v == null) return 0.0;
    if (v is num) return v.toDouble();
    return double.tryParse(v.toString()) ?? 0.0;
  }

  int _toInt(dynamic v) {
    if (v == null) return 0;
    if (v is num) return v.round();
    return int.tryParse(v.toString()) ?? 0;
  }
}
