// Flutter integration_test: gerbang autentikasi pada aplikasi sungguhan (tanpa jaringan, repositori palsu).
// Letakkan di Mobile/integration_test/ (lihat unit/mobile/README.md).
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:myventory/app.dart';
import 'package:myventory/core/controllers/auth_controller.dart';
import 'package:myventory/features/auth/domain/auth_repository.dart';

class _LoggedOutRepository implements AuthRepository {
  @override
  Future<bool> login(String email, String password, {bool rememberMe = false}) async => false;
  @override
  Future<void> logout() async {}
  @override
  Future<Map<String, dynamic>?> me() async => null;
  @override
  bool get isAuthenticated => false;
  @override
  String? get token => null;
  @override
  Map<String, dynamic>? get user => null;
  @override
  bool get loading => false;
  @override
  String? get error => null;
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('[AUTO-UNIT-MOB-015] pengguna belum login melihat landing, lalu halaman login dengan opsi Ingat saya', (tester) async {
    await tester.pumpWidget(MyventoryApp(auth: AuthController(_LoggedOutRepository())));
    await tester.pump(const Duration(seconds: 1));

    expect(find.text('Masuk'), findsWidgets);
    expect(find.text('Dashboard'), findsNothing, reason: 'halaman privat tidak boleh tampil sebelum login');

    await tester.tap(find.text('Masuk').first);
    await tester.pump(const Duration(seconds: 1));
    expect(find.byType(TextFormField), findsAtLeastNWidgets(2));
    expect(find.text('Ingat saya'), findsOneWidget);
  });
}
