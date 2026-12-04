import 'package:flutter/foundation.dart';

import 'package:myventory/core/network/api_client.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/injection_container.dart';

/// Outlet untuk pemilih outlet. Stok disimpan per outlet, jadi seluruh angka stok
/// di aplikasi harus merujuk ke satu outlet yang jelas.
class OutletInfo {
  final String id;
  final String code;
  final String name;

  const OutletInfo({required this.id, required this.code, required this.name});
}

/// Sumber kebenaran tunggal untuk data produk yang disimpan di PostgreSQL
/// melalui Laravel REST API (tidak lagi data tiruan).
class InventoryStore extends ChangeNotifier {
  final List<Product> _products = [];
  final List<Product> _allProducts = [];
  /// Nilai khusus untuk melihat stok gabungan seluruh outlet.
  static const String allOutletsId = 'all';

  final List<OutletInfo> _outlets = [];
  String? _selectedOutletId;

  // Daftar produk dengan stok gabungan semua outlet (untuk prediksi produk,
  // karena model demand memprediksi total semua outlet).
  final List<Product> _aggregateProducts = [];

  // Prediksi permintaan per produk. Error disimpan sebagai pesan, bukan angka 0.
  final Map<String, Map<String, dynamic>> _demandForecasts = {};
  final Map<String, String> _demandErrors = {};
  final Set<String> _demandLoading = {};

  Map<String, dynamic>? _salesForecast;
  bool _salesForecastLoading = false;
  String? _salesForecastError;
  String? _salesForecastOutletId;
  bool _salesForecastScopeInitialized = false;
  int _salesForecastRequestVersion = 0;

  List<OutletInfo> get outlets => List.unmodifiable(_outlets);

  /// Outlet aktif untuk Dashboard dan Products (id dari server).
  String? get selectedOutletId => _selectedOutletId;

  OutletInfo? get selectedOutlet {
    for (final outlet in _outlets) {
      if (outlet.id == _selectedOutletId) return outlet;
    }
    return null;
  }

  bool get isAllOutlets =>
      _selectedOutletId == null || _selectedOutletId == allOutletsId;

  /// Label cakupan aktif: "Semua Outlet" atau kode outlet (mis. SHOP001).
  String get selectedOutletLabel =>
      isAllOutlets ? 'Semua Outlet' : (selectedOutlet?.code ?? 'Outlet');

  /// Kode outlet (mis. SHOP001) dari id, atau null bila tidak dikenal.
  String? outletCode(String? id) {
    if (id == null) return null;
    for (final outlet in _outlets) {
      if (outlet.id == id) return outlet.code;
    }
    return null;
  }

  Map<String, dynamic>? get salesForecast => _salesForecast;
  bool get salesForecastLoading => _salesForecastLoading;
  String? get salesForecastError => _salesForecastError;

  List<Product> get products => _products;

  /// Daftar lengkap untuk hitungan ringkasan Dashboard, terpisah dari daftar
  /// berpaginasi agar halaman Products tetap ringan.
  List<Product> get allProducts => _allProducts;

  /// Produk untuk cakupan aktif. Memakai daftar lengkap bila sudah dimuat supaya
  /// Dashboard dan Products selalu membaca sumber data yang sama.
  List<Product> get _scopeProducts =>
      _allProducts.isNotEmpty ? _allProducts : _products;

  /// Produk stok rendah atau habis (stok <= minimum), yang paling kritis di atas.
  List<Product> get lowStockProducts {
    final items = _scopeProducts.where((product) => product.isLowStock).toList()
      ..sort((a, b) => a.stock.compareTo(b.stock));
    return items;
  }

  int get totalProducts => _scopeProducts.length;
  int get totalLowStock => lowStockProducts.length;
  int get totalStock =>
      _scopeProducts.fold(0, (sum, product) => sum + product.stock);

  /// Produk dengan stok gabungan semua outlet.
  List<Product> get aggregateProducts =>
      isAllOutlets && _allProducts.isNotEmpty ? _allProducts : _aggregateProducts;

  Map<String, dynamic>? demandForecast(String productId) =>
      _demandForecasts[productId];
  String? demandError(String productId) => _demandErrors[productId];
  bool demandLoading(String productId) => _demandLoading.contains(productId);

  bool _loading = false;
  bool get loading => _loading;

  String? _error;
  String? get error => _error;

  String? _message;
  String? get message => _message;

  // Pagination state
  int _currentPage = 1;
  int _lastPage = 1;
  int get currentPage => _currentPage;
  int get lastPage => _lastPage;

  /// Muat produk dan saldo stok terbaru dari API dengan paginasi.
  Future<void> load({int page = 1, String? outletId}) async {
    _loading = true;
    _error = null;
    _message = null;
    notifyListeners();

    try {
      await _ensureOutlets();
      // Selalu kirim outlet eksplisit supaya angka stok sama di semua layar.
      final requestedPage = page < 1 ? 1 : page;
      var response = await sl.productRemoteDataSource.getProductsPaged(
        page: requestedPage,
        outletId: outletId ?? _selectedOutletId,
      );
      var lastPage =
          (response['last_page'] as int? ?? 1).clamp(1, 0x7fffffff).toInt();
      if (requestedPage > lastPage) {
        response = await sl.productRemoteDataSource.getProductsPaged(
          page: lastPage,
          outletId: outletId ?? _selectedOutletId,
        );
        lastPage = (response['last_page'] as int? ?? lastPage)
            .clamp(1, 0x7fffffff)
            .toInt();
      }

      _products
        ..clear()
        ..addAll(response['data']);
      _currentPage = (response['current_page'] as int? ?? requestedPage)
          .clamp(1, lastPage)
          .toInt();
      _lastPage = lastPage;
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Muat daftar outlet sekali. Default cakupan adalah Semua Outlet, sama dengan
  /// Dashboard web; outlet tertentu dipilih lewat pemilih outlet.
  Future<void> _ensureOutlets() async {
    _selectedOutletId ??= allOutletsId;
    if (_outlets.isNotEmpty) return;
    try {
      final raw = await sl.productRemoteDataSource.getOutlets();
      final list = raw
          .map((outlet) => OutletInfo(
                id: outlet['id'].toString(),
                code: (outlet['code'] ?? '').toString(),
                name: (outlet['name'] ?? outlet['code'] ?? '').toString(),
              ))
          .toList()
        ..sort((a, b) => a.code.compareTo(b.code));
      _outlets
        ..clear()
        ..addAll(list);
      if (_selectedOutletId != allOutletsId &&
          !_outlets.any((outlet) => outlet.id == _selectedOutletId)) {
        _selectedOutletId = allOutletsId;
      }
    } catch (_) {
      // Daftar produk tetap dimuat; server memakai outlet default.
    }
  }

  /// Ganti outlet aktif dan muat ulang produk untuk outlet tersebut.
  Future<void> selectOutlet(String id) async {
    if (id == _selectedOutletId) return;
    _selectedOutletId = id;
    _allProducts.clear();
    notifyListeners();
    await load(page: 1);
    await loadAllProducts();
  }

  /// Muat seluruh produk dengan stok gabungan semua outlet.
  Future<void> loadAggregateProducts() async {
    try {
      final all = <Product>[];
      var page = 1;
      var lastPage = 1;

      do {
        final response = await sl.productRemoteDataSource.getProductsPaged(
          page: page,
          perPage: 100,
          outletId: allOutletsId,
        );
        all.addAll(response['data'] as List<Product>);
        lastPage = response['last_page'] as int? ?? 1;
        page++;
      } while (page <= lastPage);

      _aggregateProducts
        ..clear()
        ..addAll(all);
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    }
    notifyListeners();
  }

  /// Muat seluruh produk tanpa mengubah `products` atau paginasi halaman Products.
  Future<void> loadAllProducts({String? outletId}) async {
    try {
      await _ensureOutlets();
      final all = <Product>[];
      var page = 1;
      var lastPage = 1;

      do {
        final response = await sl.productRemoteDataSource.getProductsPaged(
          page: page,
          perPage: 100,
          outletId: outletId ?? _selectedOutletId,
        );
        all.addAll(response['data'] as List<Product>);
        lastPage = response['last_page'] as int? ?? 1;
        page++;
      } while (page <= lastPage);

      _allProducts
        ..clear()
        ..addAll(all);
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    }
    notifyListeners();
  }

  Product? getProductById(String id) {
    for (final product in _products) {
      if (product.id == id) return product;
    }
    for (final product in sl.productRepository.products) {
      if (product.id == id) return product;
    }
    return null;
  }

  /// Tambah produk baru (dan saldo stok awal jika diisi).
  Future<void> addProduct(Product product) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      await sl.addProduct(product);
      await load();
      await loadAllProducts();
      _message = 'Produk ditambahkan.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Perbarui produk (informasi master produk tanpa menimpa saldo stok).
  Future<void> updateProduct(Product updatedProduct) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      await sl.updateProduct(updatedProduct);
      await load();
      await loadAllProducts();
      _message = 'Produk diperbarui.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Perbarui kontak supplier produk tanpa mengubah harga atau saldo stok.
  Future<void> updateSupplier({
    required String productId,
    String? supplierName,
    String? supplierPhone,
    String? outletId,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      final updated = await sl.productRemoteDataSource.updateSupplier(
        productId: productId,
        supplierName: supplierName,
        supplierPhone: supplierPhone,
        outletId: outletId,
      );
      _applySupplier(updated);
      _message = 'Info supplier diperbarui.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Terapkan hanya info supplier ke daftar yang sudah ada. Respons server berisi
  /// stok untuk SATU outlet, jadi tidak boleh menimpa item daftar (yang bisa
  /// berupa stok gabungan semua outlet).
  void _applySupplier(Product updated) {
    Product merge(Product base) => Product(
          id: base.id,
          name: base.name,
          category: base.category,
          stock: base.stock,
          minStock: base.minStock,
          unit: base.unit,
          buyPrice: base.buyPrice,
          sellPrice: base.sellPrice,
          sku: base.sku,
          isActive: base.isActive,
          stockId: base.stockId,
          outletId: base.outletId,
          supplierName: updated.supplierName,
          supplierPhone: updated.supplierPhone,
        );

    for (final list in [_products, _allProducts, _aggregateProducts]) {
      final index = list.indexWhere((product) => product.id == updated.id);
      if (index != -1) list[index] = merge(list[index]);
    }
  }

  /// Hapus produk (soft delete di server).
  Future<void> deleteProduct(String id) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      await sl.deleteProduct(id);
      _products.removeWhere((product) => product.id == id);
      _allProducts.removeWhere((product) => product.id == id);
      _message = 'Produk dihapus.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Catat pergerakan stok (masuk/keluar/penyesuaian) via StockLedger di server.
  Future<void> adjustStock({
    required String outletId,
    required String productId,
    required String type,
    required double quantity,
    String? note,
  }) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      await sl.productRepository.adjustStock(
        outletId: outletId,
        productId: productId,
        type: type,
        quantity: quantity,
        note: note,
      );
      // Muat ulang sesuai cakupan aktif (outlet terpilih atau Semua Outlet),
      // bukan outlet produk ini, supaya daftar tidak tiba-tiba berganti outlet.
      await load(page: _currentPage);
      await loadAllProducts();
      if (_aggregateProducts.isNotEmpty) await loadAggregateProducts();
      _message = 'Pergerakan stok tercatat.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Perbarui jumlah minimum stok.
  Future<void> setMinStock(String stockId, double minQuantity) async {
    _loading = true;
    _error = null;
    notifyListeners();
    try {
      await sl.productRepository.setMinStock(stockId, minQuantity);
      await load(page: _currentPage);
      await loadAllProducts();
      _message = 'Batas minimum stok diperbarui.';
    } catch (e) {
      _error = ApiClient.errorFrom(e).message;
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  /// Ringkasan dashboard dari server.
  Future<Map<String, dynamic>> fetchDashboardSummary({
    int days = 30,
    String? outletId,
  }) async {
    await _ensureOutlets();
    return await sl.productRemoteDataSource.getDashboardSummary(
      days: days,
      outletId: outletId ?? _selectedOutletId,
    );
  }

  /// Ambil satu produk dengan stok untuk outlet tertentu. Mengembalikan null
  /// bila gagal (dipakai pemilih outlet agar satu kegagalan tidak membatalkan semuanya).
  Future<Product?> fetchProduct(String id, {String? outletId}) async {
    try {
      return await sl.productRemoteDataSource.getProductById(id, outletId: outletId);
    } catch (_) {
      return null;
    }
  }

  /// Daftar outlet (untuk pemilihan outlet default).
  Future<List<Map<String, dynamic>>> fetchOutlets() async {
    return await sl.productRemoteDataSource.getOutlets();
  }

  /// Prediksi permintaan 7 hari untuk satu produk. Hasil di-cache per produk;
  /// kegagalan disimpan sebagai pesan error (bukan angka 0) dan baru dicoba
  /// ulang bila [force] true.
  Future<void> fetchDemandForecast(Product product, {bool force = false}) async {
    final id = product.id;
    if (_demandLoading.contains(id)) return;
    if (!force && (_demandForecasts.containsKey(id) || _demandErrors.containsKey(id))) {
      return;
    }

    _demandLoading.add(id);
    _demandErrors.remove(id);
    notifyListeners();

    try {
      _demandForecasts[id] =
          await sl.predictionRemoteDataSource.demandForecast(productId: id);
    } catch (e) {
      _demandForecasts.remove(id);
      _demandErrors[id] = ApiClient.errorFrom(e).message;
    } finally {
      _demandLoading.remove(id);
      notifyListeners();
    }
  }

  /// Prediksi penjualan dari model global lewat Laravel. [outletId] kosong =
  /// agregat semua outlet (sama dengan Dashboard web). Kegagalan ditampilkan
  /// sebagai error, bukan disimpan sebagai angka 0.
  Future<void> fetchSalesForecast({String? outletId, int horizonDays = 7}) async {
    final requestVersion = ++_salesForecastRequestVersion;
    final scopeChanged =
        !_salesForecastScopeInitialized || _salesForecastOutletId != outletId;
    _salesForecastOutletId = outletId;
    _salesForecastScopeInitialized = true;
    if (scopeChanged) _salesForecast = null;
    _salesForecastLoading = true;
    _salesForecastError = null;
    notifyListeners();

    try {
      final forecast = await sl.predictionRemoteDataSource.salesForecast(
        outletId: outletId,
        horizonDays: horizonDays,
      );
      if (requestVersion == _salesForecastRequestVersion) {
        _salesForecast = forecast;
      }
    } catch (e) {
      if (requestVersion == _salesForecastRequestVersion) {
        _salesForecastError = ApiClient.errorFrom(e).message;
      }
    } finally {
      if (requestVersion == _salesForecastRequestVersion) {
        _salesForecastLoading = false;
      }
      notifyListeners();
    }
  }
}
