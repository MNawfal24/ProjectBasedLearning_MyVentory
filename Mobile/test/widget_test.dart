import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:myventory/app.dart';
import 'package:myventory/core/controllers/auth_controller.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/features/auth/domain/auth_repository.dart';
import 'package:myventory/features/product/domain/entities/product.dart';

/// Repositori autentikasi palsu agar alur login/logout dapat diuji tanpa
/// bergantung pada server Laravel yang sedang berjalan.
class FakeAuthRepository implements AuthRepository {
  bool _authenticated = false;
  Map<String, dynamic>? _user;
  String? _token;
  bool _loading = false;
  String? _error;

  @override
  bool get isAuthenticated => _authenticated;

  @override
  String? get token => _token;

  @override
  Map<String, dynamic>? get user => _user;

  @override
  bool get loading => _loading;

  @override
  String? get error => _error;

  @override
  Future<bool> login(String email, String password) async {
    _loading = true;
    _authenticated = true;
    _token = 'fake-token';
    _user = {'name': 'Staff MyVentory', 'email': email};
    _loading = false;
    return true;
  }

  @override
  Future<void> logout() async {
    _authenticated = false;
    _token = null;
    _user = null;
  }

  @override
  Future<Map<String, dynamic>?> me() async => _user;
}

/// Toko palsu yang tidak memanggil API supaya test tetap mandiri.
class FakeInventoryStore extends InventoryStore {
  List<Product> _fakeProducts = [];

  void setProducts(List<Product> products) {
    _fakeProducts = List.from(products);
    notifyListeners();
  }

  @override
  List<Product> get products => _fakeProducts;

  @override
  List<Product> get allProducts => _fakeProducts;

  @override
  List<Product> get lowStockProducts =>
      _fakeProducts.where((product) => product.isLowStock).toList();

  @override
  int get totalProducts => _fakeProducts.length;

  @override
  int get totalLowStock => lowStockProducts.length;

  @override
  int get totalStock => _fakeProducts.fold(0, (sum, p) => sum + p.stock);

  @override
  Future<void> load({int page = 1, String? outletId}) async {}

  @override
  Future<void> loadAllProducts({String? outletId}) async {}

  @override
  Future<void> loadAggregateProducts() async {}

  @override
  Future<void> fetchDemandForecast(Product product,
      {bool force = false}) async {}

  @override
  Future<void> fetchSalesForecast(
      {String? outletId, int horizonDays = 7}) async {}

  @override
  Future<Map<String, dynamic>> fetchDashboardSummary({
    int days = 30,
    String? outletId,
  }) async {
    return {
      'kpis': {
        'revenue': {'value': 0.0},
      },
      'low_stock': [],
    };
  }
}

void main() {
  testWidgets('login is required and profile logout returns to login', (
    WidgetTester tester,
  ) async {
    final auth = AuthController(FakeAuthRepository());
    final store = FakeInventoryStore();

    await tester.pumpWidget(MyventoryApp(auth: auth, store: store));
    await tester.pumpAndSettle();

    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);
    expect(find.text('Dashboard'), findsNothing);

    // Buka halaman Login dari LandingPage
    await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
    await tester.pumpAndSettle();

    await tester.enterText(
      find.byType(TextFormField).at(0),
      'staff@myventory.com',
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'staff123');
    await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
    await tester.pumpAndSettle();

    expect(find.text('Dashboard'), findsOneWidget);
    expect(find.text('Prediction'), findsNothing);

    await tester.tap(find.text('Profile').last);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Logout'), 300);
    await tester.tap(find.text('Logout').first);
    await tester.pumpAndSettle();

    expect(find.text('Are you sure you want to logout?'), findsOneWidget);
    await tester.tap(find.text('Logout').last);
    await tester.pumpAndSettle();

    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);
    expect(find.text('Dashboard'), findsNothing);
  });
}
