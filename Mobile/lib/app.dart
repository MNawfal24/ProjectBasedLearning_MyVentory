import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'package:myventory/core/app_state.dart';
import 'package:myventory/core/controllers/auth_controller.dart';
import 'package:myventory/core/notifications/push_notification_service.dart';
import 'data/inventory_store.dart';
import 'pages/auth/landing_page.dart';
import 'pages/dashboard/dashboard_page.dart';
import 'pages/products/products_page.dart';
import 'pages/profile/profile_page.dart';
import 'widgets/app_theme.dart';
import 'widgets/bottom_nav_bar.dart';

class MyventoryApp extends StatelessWidget {
  /// Opsional agar pengujian dapat memakai implementasi palsu tanpa jaringan.
  final AuthController? auth;
  final InventoryStore? store;

  const MyventoryApp({
    super.key,
    this.auth,
    this.store,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: appSettings,
      builder: (context, _) {
        return MaterialApp(
          title: 'Myventory',
          debugShowCheckedModeBanner: false,
          theme: AppTheme.lightTheme,
          darkTheme: AppTheme.darkTheme,
          themeMode: appSettings.themeMode,
          home: AuthGate(
            auth: auth ?? authController,
            store: store,
          ),
        );
      },
    );
  }
}

/// Gerbang autentikasi: halaman masuk ketika belum terautentikasi, dan
/// halaman utama aplikasi setelah masuk.
class AuthGate extends StatefulWidget {
  final AuthController auth;
  final InventoryStore? store;

  const AuthGate({
    super.key,
    required this.auth,
    this.store,
  });

  @override
  State<AuthGate> createState() => _AuthGateState();
}

class _AuthGateState extends State<AuthGate> {
  late final InventoryStore _store = widget.store ?? InventoryStore();

  @override
  void initState() {
    super.initState();
    widget.auth.initialize();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: widget.auth,
      builder: (context, _) {
        if (!widget.auth.initialized) {
          return const Scaffold(
            body: Center(child: CircularProgressIndicator()),
          );
        }

        if (!widget.auth.isAuthenticated) {
          return LandingPage(
            auth: widget.auth,
          );
        }

        return AppShell(
          store: _store,
          onLogout: () async {
            await widget.auth.logout();
          },
        );
      },
    );
  }
}

class AppShell extends StatefulWidget {
  final InventoryStore store;
  final Future<void> Function()? onLogout;

  const AppShell({
    super.key,
    required this.store,
    this.onLogout,
  });

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> with WidgetsBindingObserver {
  int currentIndex = 0;
  Timer? _unreadTimer;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    appSettings.addListener(_syncPushNotifications);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) {
        widget.store.load();
        _syncPushNotifications();
        notificationCenter.refresh();
      }
    });
    // Notifikasi dari admin bisa datang kapan saja, jadi badge disegarkan
    // berkala selama aplikasi terbuka.
    _unreadTimer = Timer.periodic(
      const Duration(seconds: 20),
      (_) => notificationCenter.refresh(),
    );
  }

  @override
  void dispose() {
    _unreadTimer?.cancel();
    WidgetsBinding.instance.removeObserver(this);
    appSettings.removeListener(_syncPushNotifications);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      notificationCenter.refresh();
    }
  }

  void _syncPushNotifications() {
    PushNotificationService.instance.sync(
      enabled: appSettings.notificationsEnabled,
      authToken: authController.token,
    );
  }

  Future<void> _handleLogout() async {
    await PushNotificationService.instance.unregister();
    if (widget.onLogout != null) {
      await widget.onLogout!();
    } else {
      await authController.logout();
    }
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      DashboardPage(
        store: widget.store,
        onOpenProducts: () {
          widget.store.selectFirstOutlet();
          setState(() {
            currentIndex = 1;
          });
        },
      ),
      ProductsPage(store: widget.store),
      ProfilePage(
        store: widget.store,
        auth: authController,
        onLogout: _handleLogout,
      ),
    ];

    return Scaffold(
      body: IndexedStack(index: currentIndex, children: pages),
      bottomNavigationBar: AppBottomNavBar(
        currentIndex: currentIndex,
        onChanged: (index) {
          setState(() {
            currentIndex = index;
          });
          if (index == 0) notificationCenter.refresh();
        },
      ),
    );
  }
}
