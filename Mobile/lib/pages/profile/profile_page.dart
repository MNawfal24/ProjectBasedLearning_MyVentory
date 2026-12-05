import 'package:flutter/material.dart';

import 'package:myventory/core/app_state.dart';
import 'package:myventory/core/controllers/auth_controller.dart';
import 'package:myventory/core/settings/app_settings.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'about_page.dart';
import 'notifications_page.dart';
import 'settings_page.dart';
import 'store_management_page.dart';

class ProfilePage extends StatelessWidget {
  final InventoryStore store;
  final AuthController auth;
  final Future<void> Function()? onLogout;

  const ProfilePage({
    super.key,
    required this.store,
    required this.auth,
    required this.onLogout,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily = Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: context.appPageGradient,
        ),
      ),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 20, 20, 100),
          child: Column(
            children: [
              Align(
                alignment: Alignment.centerLeft,
                child: Text(
                  'Profile',
                  style: TextStyle(
                    fontSize: 28,
                    fontWeight: FontWeight.bold,
                    color: context.appTextPrimary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              const SizedBox(height: 22),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(24),
                decoration: BoxDecoration(
                  color: context.appSurface,
                  borderRadius: BorderRadius.circular(20),
                  boxShadow: [
                    BoxShadow(
                      color: Colors.black.withValues(
                        alpha: context.isDarkMode ? 0.25 : 0.02,
                      ),
                      blurRadius: 8,
                      offset: const Offset(0, 2),
                    ),
                  ],
                ),
                child: Column(
                  children: [
                    CircleAvatar(
                      radius: 42,
                      backgroundColor: AppTheme.primary.withValues(alpha: 0.12),
                      child: Icon(
                        Icons.store,
                        size: 38,
                        color: AppTheme.primary,
                      ),
                    ),
                    const SizedBox(height: 15),
                    Text(
                      auth.user?['name'] ?? 'Pengguna',
                      style: TextStyle(
                        fontSize: 21,
                        fontWeight: FontWeight.bold,
                        color: context.appTextPrimary,
                        fontFamily: textFamily,
                      ),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      auth.user?['email'] ?? '-',
                      style: TextStyle(
                        color: context.appTextSecondary,
                        fontFamily: textFamily,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 18),
              AnimatedBuilder(
                animation: appSettings,
                builder: (context, _) => _StoreInfoCard(
                  settings: appSettings,
                  textFamily: textFamily,
                ),
              ),
              const SizedBox(height: 18),
              _MenuItem(
                icon: Icons.storefront_outlined,
                title: 'Store Information',
                subtitle: 'Manage your store profile',
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => StoreManagementPage(settings: appSettings),
                    ),
                  );
                },
              ),
              _MenuItem(
                icon: Icons.notifications_none,
                title: 'Notifications',
                subtitle: 'Manage notification preferences',
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => NotificationsPage(
                        store: store,
                        settings: appSettings,
                      ),
                    ),
                  );
                },
              ),
              _MenuItem(
                icon: Icons.settings_outlined,
                title: 'Settings',
                subtitle: 'Application settings',
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => SettingsPage(
                        settings: appSettings,
                        store: store,
                      ),
                    ),
                  );
                },
              ),
              _MenuItem(
                icon: Icons.info_outline,
                title: 'About Myventory',
                subtitle: 'Smart Inventory for UMKM',
                onTap: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => const AboutPage(),
                    ),
                  );
                },
              ),
              const Divider(height: 1),
              _MenuItem(
                icon: Icons.logout,
                title: 'Logout',
                subtitle: 'Sign out of your account',
                onTap: () => _confirmLogout(context),
                textColor: AppTheme.danger,
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _confirmLogout(BuildContext context) async {
    final shouldLogout = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Logout'),
        content: const Text('Are you sure you want to logout?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            style: FilledButton.styleFrom(
              backgroundColor: AppTheme.danger,
            ),
            child: const Text('Logout'),
          ),
        ],
      ),
    );

    if (shouldLogout == true && context.mounted) {
      final logoutFn = onLogout;
      if (logoutFn != null) {
        await logoutFn();
      }
    }
  }

}

class _StoreInfoCard extends StatelessWidget {
  final AppSettings settings;
  final String textFamily;

  const _StoreInfoCard({
    required this.settings,
    required this.textFamily,
  });

  @override
  Widget build(BuildContext context) {
    final address = settings.storeAddress.trim();
    final hours = settings.storeOpeningHours.trim();

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(
              alpha: context.isDarkMode ? 0.25 : 0.02,
            ),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.storefront_outlined, color: AppTheme.primary),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  'Informasi Toko',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: context.appTextPrimary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              TextButton.icon(
                onPressed: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => StoreManagementPage(settings: settings),
                    ),
                  );
                },
                icon: const Icon(Icons.edit_outlined, size: 18),
                label: Text('Edit', style: TextStyle(fontFamily: textFamily)),
              ),
            ],
          ),
          const SizedBox(height: 6),
          Text(
            settings.storeName,
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: context.appTextPrimary,
              fontFamily: textFamily,
            ),
          ),
          if (address.isNotEmpty) ...[
            const SizedBox(height: 12),
            _InfoRow(
              icon: Icons.location_on_outlined,
              text: address,
              textFamily: textFamily,
            ),
          ],
          if (hours.isNotEmpty) ...[
            const SizedBox(height: 8),
            _InfoRow(
              icon: Icons.schedule_outlined,
              text: hours,
              textFamily: textFamily,
            ),
          ],
        ],
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final IconData icon;
  final String text;
  final String textFamily;

  const _InfoRow({
    required this.icon,
    required this.text,
    required this.textFamily,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 18, color: context.appTextSecondary),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            text,
            style: TextStyle(
              color: context.appTextSecondary,
              fontFamily: textFamily,
            ),
          ),
        ),
      ],
    );
  }
}

class _MenuItem extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final Color? textColor;

  const _MenuItem({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.textColor,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily = Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';
    final primary = AppTheme.primary;

    return Material(
      color: context.appSurface,
      borderRadius: BorderRadius.circular(16),
      child: ListTile(
        onTap: onTap,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        leading: Container(
          width: 44,
          height: 44,
          decoration: BoxDecoration(
            color: (textColor ?? primary).withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Icon(
            icon,
            color: textColor ?? primary,
          ),
        ),
        title: Text(
          title,
          style: TextStyle(
            fontWeight: FontWeight.w700,
            color: textColor ?? context.appTextPrimary,
            fontFamily: textFamily,
          ),
        ),
        subtitle: Text(
          subtitle,
          style: TextStyle(
            color: context.appTextSecondary,
            fontFamily: textFamily,
          ),
        ),
        trailing: Icon(
          Icons.chevron_right,
          color: context.appTextSecondary,
        ),
      ),
    );
  }
}
