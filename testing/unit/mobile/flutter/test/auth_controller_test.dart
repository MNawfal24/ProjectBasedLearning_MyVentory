// Unit test: AuthController (Mobile/lib/core/controllers/auth_controller.dart) dengan repositori palsu.
import 'package:flutter_test/flutter_test.dart';
import 'package:myventory/core/controllers/auth_controller.dart';
import 'package:myventory/features/auth/domain/auth_repository.dart';

class FakeAuthRepository implements AuthRepository {
  bool meThrows;
  bool loginResult;
  int meCalls = 0;
  int logoutCalls = 0;
  bool? lastRememberMe;
  String? _token;

  FakeAuthRepository({this.meThrows = false, this.loginResult = true});

  @override
  Future<bool> login(String email, String password, {bool rememberMe = false}) async {
    lastRememberMe = rememberMe;
    if (loginResult) _token = 'token-palsu';
    return loginResult;
  }

  @override
  Future<void> logout() async {
    logoutCalls++;
    _token = null;
  }

  @override
  Future<Map<String, dynamic>?> me() async {
    meCalls++;
    if (meThrows) throw Exception('token kedaluwarsa');
    return null;
  }

  @override
  bool get isAuthenticated => (_token ?? '').isNotEmpty;
  @override
  String? get token => _token;
  @override
  Map<String, dynamic>? get user => null;
  @override
  bool get loading => false;
  @override
  String? get error => null;
}

void main() {
  test('[AUTO-UNIT-MOB-010] initialize memuat profil sekali dan menandai initialized', () async {
    final repo = FakeAuthRepository();
    final controller = AuthController(repo);
    var notified = 0;
    controller.addListener(() => notified++);
    expect(controller.initialized, isFalse);
    await controller.initialize();
    await controller.initialize();
    expect(controller.initialized, isTrue);
    expect(repo.meCalls, 1);
    expect(notified, 1);
  });

  test('[AUTO-UNIT-MOB-011] token tersimpan yang tidak valid dibuang lewat logout saat initialize', () async {
    final repo = FakeAuthRepository(meThrows: true);
    final controller = AuthController(repo);
    await controller.initialize();
    expect(repo.logoutCalls, 1);
    expect(controller.isAuthenticated, isFalse);
  });

  test('[AUTO-UNIT-MOB-012] login meneruskan rememberMe dan memberi tahu pendengar', () async {
    final repo = FakeAuthRepository();
    final controller = AuthController(repo);
    var notified = 0;
    controller.addListener(() => notified++);
    final ok = await controller.login('staf@myventory.test', 'rahasia', rememberMe: true);
    expect(ok, isTrue);
    expect(repo.lastRememberMe, isTrue);
    expect(controller.isAuthenticated, isTrue);
    expect(notified, 1);
  });

  test('[AUTO-UNIT-MOB-013] login gagal mengembalikan false dan tidak mengautentikasi', () async {
    final controller = AuthController(FakeAuthRepository(loginResult: false));
    expect(await controller.login('a@b.co', 'salah'), isFalse);
    expect(controller.isAuthenticated, isFalse);
  });

  test('[AUTO-UNIT-MOB-014] logout menghapus sesi dan memberi tahu pendengar', () async {
    final repo = FakeAuthRepository();
    final controller = AuthController(repo);
    await controller.login('a@b.co', 'x');
    var notified = 0;
    controller.addListener(() => notified++);
    await controller.logout();
    expect(controller.isAuthenticated, isFalse);
    expect(notified, 1);
  });
}
