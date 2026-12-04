import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myventory/app.dart';
import 'package:myventory/data/mock_data.dart';
import 'package:myventory/features/product/domain/entities/product.dart';
import 'package:myventory/injection_container.dart';
import 'package:myventory/pages/predictions/prediction_page.dart';

class FakeInventoryStore extends InventoryStore {
  List<Product> _fakeProducts = [];
  bool _fakeLoading = false;

  @override
  List<Product> get products => _fakeProducts;

  @override
  List<Product> get allProducts => _fakeProducts;

  @override
  bool get loading => _fakeLoading;

  @override
  int get totalProducts => _fakeProducts.length;

  @override
  int get totalLowStock => _fakeProducts.where((p) => p.isLowStock).length;

  @override
  int get totalStock => _fakeProducts.fold(0, (sum, p) => sum + p.stock);

  @override
  List<Product> get lowStockProducts => _fakeProducts.where((p) => p.isLowStock).toList();

  void setProducts(List<Product> newProducts) {
    _fakeProducts = List.from(newProducts);
    notifyListeners();
  }

  void setLoading(bool isLoading) {
    _fakeLoading = isLoading;
    notifyListeners();
  }

  Map<String, dynamic>? _fakeForecast;
  String? _fakeForecastError;
  bool _fakeForecastLoading = false;
  String? lastForecastOutletId;

  @override
  Map<String, dynamic>? get salesForecast => _fakeForecast;

  @override
  String? get salesForecastError => _fakeForecastError;

  @override
  bool get salesForecastLoading => _fakeForecastLoading;

  void setForecast({
    Map<String, dynamic>? forecast,
    String? error,
    bool loading = false,
  }) {
    _fakeForecast = forecast;
    _fakeForecastError = error;
    _fakeForecastLoading = loading;
    notifyListeners();
  }

  @override
  Future<void> fetchSalesForecast({String? outletId, int horizonDays = 7}) async {
    lastForecastOutletId = outletId;
  }

  // ---- prediksi produk (demand) ----
  List<Product> _fakeAggregate = [];
  final Map<String, Map<String, dynamic>> _fakeDemand = {};
  final Map<String, String> _fakeDemandErrors = {};
  final List<String> demandRequests = [];

  @override
  List<Product> get aggregateProducts => _fakeAggregate;

  void setAggregate(List<Product> products) {
    _fakeAggregate = List.from(products);
    notifyListeners();
  }

  void setDemand(String productId, Map<String, dynamic> forecast) {
    _fakeDemand[productId] = forecast;
    notifyListeners();
  }

  void setDemandError(String productId, String message) {
    _fakeDemandErrors[productId] = message;
    notifyListeners();
  }

  @override
  Map<String, dynamic>? demandForecast(String productId) => _fakeDemand[productId];

  @override
  String? demandError(String productId) => _fakeDemandErrors[productId];

  @override
  bool demandLoading(String productId) => false;

  @override
  Future<void> loadAggregateProducts() async {}

  @override
  Future<void> fetchDemandForecast(Product product, {bool force = false}) async {
    demandRequests.add(product.id);
  }

  @override
  Future<void> load({int page = 1, String? outletId}) async {}

  @override
  Future<void> loadAllProducts({String? outletId}) async {}

  @override
  Future<Map<String, dynamic>> fetchDashboardSummary({
    int days = 30,
    String? outletId,
  }) async {
    return {
      'kpis': {
        'revenue': {'value': 1000000.0}
      },
      'low_stock': [],
    };
  }
}

void main() {
  setUpAll(() {
    sl.init();
  });

  const sampleForecast = <String, dynamic>{
    'history_end': '2025-09-30',
    'model_version': 'v1.0.0',
    'summary': {
      'total_predicted_net_sales': 7000000.0,
      'average_daily_net_sales': 1000000.0,
      'last_7_days_actual_net_sales': 6500000.0,
      'change_vs_last_7_days_pct': 7.7,
    },
    'recent_history': [
      {'date': '2025-09-29', 'net_sales': 900000.0},
      {'date': '2025-09-30', 'net_sales': 950000.0},
    ],
    'predictions': [
      {'date': '2025-10-01', 'predicted_net_sales': 1000000.0},
      {'date': '2025-10-02', 'predicted_net_sales': 1100000.0},
    ],
  };

  const sampleDemand = <String, dynamic>{
    'model_version': 'v1.0.0',
    'summary': {
      'total_predicted_qty': 15.87,
      'average_daily_qty': 2.27,
      'suggested_reorder_qty': 16.0,
      'last_7_days_actual_qty': 15.0,
    },
    'recent_history': [
      {'date': '2025-09-29', 'qty': 5},
      {'date': '2025-09-30', 'qty': 0},
    ],
    'predictions': [
      {'date': '2025-10-01', 'predicted_qty': 2.5},
      {'date': '2025-10-02', 'predicted_qty': 2.3},
    ],
  };

  Product chamomile({int stock = 10}) => Product(
        id: '1',
        name: 'Chamomile',
        category: 'Tea',
        stock: stock,
        minStock: 3,
        unit: 'Box',
        buyPrice: 0,
        sellPrice: 0,
      );

  group('PredictionPage (sales forecast global)', () {
    testWidgets('1. Saat prediksi dimuat tampilkan loading indicator', (tester) async {
      final store = FakeInventoryStore();
      store.setForecast(loading: true);

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      expect(find.text('Prediction'), findsOneWidget);
    });

    testWidgets('2. Error ditampilkan apa adanya, bukan diubah jadi angka 0', (tester) async {
      final store = FakeInventoryStore();
      store.setForecast(error: 'Layanan prediksi sedang tidak tersedia.');

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();

      expect(find.text('Prediksi belum bisa dimuat'), findsOneWidget);
      expect(find.text('Layanan prediksi sedang tidak tersedia.'), findsOneWidget);
      expect(find.text('Coba lagi'), findsOneWidget);
    });

    testWidgets('3. Data prediksi menampilkan ringkasan penjualan dari model', (tester) async {
      final store = FakeInventoryStore();
      store.setForecast(forecast: Map<String, dynamic>.from(sampleForecast));

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();

      expect(find.text('Semua Outlet'), findsOneWidget);
      expect(find.text('Rp 7.000.000'), findsOneWidget); // total prediksi
      expect(find.text('Rp 1.000.000'), findsOneWidget); // rata-rata harian
      expect(find.text('+7.7%'), findsOneWidget);
    });

    testWidgets('4. Halaman meminta agregat semua outlet saat dibuka', (tester) async {
      final store = FakeInventoryStore();
      store.setForecast(forecast: Map<String, dynamic>.from(sampleForecast));

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();

      expect(store.lastForecastOutletId, isNull);
    });

    testWidgets('5. Data berubah setelah dimuat: UI ikut diperbarui tanpa error', (tester) async {
      final store = FakeInventoryStore();
      store.setForecast(loading: true);

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      store.setForecast(forecast: Map<String, dynamic>.from(sampleForecast));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsNothing);
      expect(find.text('Rp 7.000.000'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('6a. Prediksi produk tampil lebih dulu, sales forecast global di bawahnya', (tester) async {
      final store = FakeInventoryStore();
      store.setAggregate([chamomile()]);
      store.setDemand('1', Map<String, dynamic>.from(sampleDemand));
      store.setForecast(forecast: Map<String, dynamic>.from(sampleForecast));

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();
      await tester.pump();

      final productTitle = tester.getTopLeft(find.text('Prediksi Produk')).dy;
      final salesTitle = tester.getTopLeft(find.text('Prediksi Penjualan')).dy;
      expect(productTitle, lessThan(salesTitle));
      expect(store.demandRequests, contains('1'));
    });

    testWidgets('6b. Stok total kurang dari saran pesan ulang menampilkan peringatan', (tester) async {
      final store = FakeInventoryStore();
      store.setAggregate([chamomile(stock: 10)]);
      store.setDemand('1', Map<String, dynamic>.from(sampleDemand));

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();
      await tester.pump();

      expect(find.text('10 Box'), findsOneWidget); // stok total
      expect(find.text('16 Box'), findsOneWidget); // saran pesan ulang dari server
      expect(
        find.text('Stok total kurang 6 Box dari kebutuhan 7 hari. Disarankan pesan ulang.'),
        findsOneWidget,
      );
    });

    testWidgets('6c. Stok cukup dan error prediksi produk ditampilkan apa adanya', (tester) async {
      final store = FakeInventoryStore();
      store.setAggregate([chamomile(stock: 20)]);
      store.setDemand('1', Map<String, dynamic>.from(sampleDemand));

      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: store))),
      );
      await tester.pump();
      await tester.pump();
      expect(find.text('Stok total cukup untuk kebutuhan 7 hari.'), findsOneWidget);

      final failing = FakeInventoryStore();
      failing.setAggregate([chamomile()]);
      failing.setDemandError('1', 'Model demand tidak tersedia.');
      await tester.pumpWidget(
        MaterialApp(home: Scaffold(body: PredictionPage(store: failing))),
      );
      await tester.pump();
      await tester.pump();
      expect(find.text('Prediksi produk belum bisa dimuat'), findsOneWidget);
      expect(find.text('Model demand tidak tersedia.'), findsOneWidget);
    });

    testWidgets('6. AppShell tidak crash saat pertama kali login dan masuk Dashboard', (tester) async {
      final store = FakeInventoryStore();
      store.setLoading(true);
      store.setProducts([]);

      // AppShell menggunakan IndexedStack yang menginisialisasi seluruh tab (Dashboard, Products, Prediction, Profile)
      await tester.pumpWidget(
        MaterialApp(
          home: AppShell(store: store),
        ),
      );
      await tester.pump();

      // Tidak boleh ada exception `Bad state: No element`
      expect(tester.takeException(), isNull);
      expect(find.byType(AppShell), findsOneWidget);
      expect(find.text('Dashboard'), findsOneWidget);
    });
  });
}
