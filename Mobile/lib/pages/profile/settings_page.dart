import 'package:material_ui/material_ui.dart';

import 'package:myventory/core/settings/app_settings.dart';
import 'package:myventory/data/inventory_store.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Pengaturan aplikasi: mode gelap/terang.
///
/// Ambang stok rendah tidak diatur di sini karena nilainya per produk dan
/// tersimpan di server (`Stock.min_quantity`), sama dengan dashboard web.
class SettingsPage extends StatefulWidget {
  final AppSettings settings;
  final InventoryStore store;

  const SettingsPage({
    super.key,
    required this.settings,
    required this.store,
  });

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return AnimatedBuilder(
      animation: widget.settings,
      builder: (context, _) {
        return Scaffold(
          appBar: AppBar(
            title: const Text('Settings'),
          ),
          body: Container(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topCenter,
                end: Alignment.bottomCenter,
                colors: context.appPageGradient,
              ),
            ),
            child: SafeArea(
              child: ListView(
                padding: const EdgeInsets.fromLTRB(20, 16, 20, 40),
                children: [
                  Text(
                    'Pengaturan Aplikasi',
                    style: TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                      color: context.appTextPrimary,
                      fontFamily: textFamily,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Sesuaikan tampilan sesuai kebutuhan Anda.',
                    style: TextStyle(
                      color: context.appTextSecondary,
                      fontFamily: textFamily,
                    ),
                  ),
                  const SizedBox(height: 20),
                  _SectionCard(
                    title: 'Tampilan',
                    icon: Icons.palette_outlined,
                    children: [
                      SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(
                          'Mode Gelap',
                          style: TextStyle(
                            fontWeight: FontWeight.w600,
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                        ),
                        subtitle: Text(
                          widget.settings.isDarkMode
                              ? 'Mode gelap aktif'
                              : 'Mode terang aktif',
                          style: TextStyle(
                            color: context.appTextSecondary,
                            fontFamily: textFamily,
                          ),
                        ),
                        value: widget.settings.isDarkMode,
                        activeThumbColor: AppTheme.primary,
                        onChanged: widget.settings.setDarkMode,
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SectionCard extends StatelessWidget {
  final String title;
  final IconData icon;
  final List<Widget> children;

  const _SectionCard({
    required this.title,
    required this.icon,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Container(
      padding: const EdgeInsets.fromLTRB(18, 16, 18, 18),
      decoration: BoxDecoration(
        color: context.appSurface,
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(
              alpha: context.isDarkMode ? 0.25 : 0.03,
            ),
            blurRadius: 10,
            offset: const Offset(0, 3),
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, color: AppTheme.primary, size: 20),
              const SizedBox(width: 8),
              Text(
                title,
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.bold,
                  color: context.appTextPrimary,
                  fontFamily: textFamily,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          ...children,
        ],
      ),
    );
  }
}
