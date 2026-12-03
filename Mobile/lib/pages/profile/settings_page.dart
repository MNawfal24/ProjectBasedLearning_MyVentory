import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'package:myventory/core/settings/app_settings.dart';
import 'package:myventory/data/mock_data.dart';
import 'package:myventory/widgets/app_theme.dart';
import 'notifications_page.dart';

/// Pengaturan aplikasi: mode gelap/terang dan notifikasi.
///
/// Isi notifikasi dihitung dari data stok dan prediksi yang dikirim API
/// Laravel, bukan dari data contoh di aplikasi.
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
  late final TextEditingController _lowController;
  late final TextEditingController _safeController;
  bool _savingThresholds = false;

  @override
  void initState() {
    super.initState();
    _lowController = TextEditingController(
      text: widget.settings.lowStockThreshold.toStringAsFixed(0),
    );
    _safeController = TextEditingController(
      text: widget.settings.safeStockThreshold.toStringAsFixed(0),
    );
  }

  @override
  void dispose() {
    _lowController.dispose();
    _safeController.dispose();
    super.dispose();
  }

  Future<void> _saveThresholds() async {
    final low = double.tryParse(_lowController.text.trim());
    final safe = double.tryParse(_safeController.text.trim());

    if (low == null || safe == null || low < 0 || safe < 0) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Batas stok harus berupa angka positif.')),
      );
      return;
    }

    setState(() => _savingThresholds = true);
    await widget.settings.updateThresholds(low: low, safe: safe);
    if (!mounted) return;
    setState(() => _savingThresholds = false);

    _lowController.text = widget.settings.lowStockThreshold.toStringAsFixed(0);
    _safeController.text =
        widget.settings.safeStockThreshold.toStringAsFixed(0);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Batas stok berhasil disimpan.')),
    );
  }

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
                    'Sesuaikan tampilan dan notifikasi sesuai kebutuhan Anda.',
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
                  const SizedBox(height: 14),
                  _SectionCard(
                    title: 'Notifikasi',
                    icon: Icons.notifications_active_outlined,
                    children: [
                      SwitchListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(
                          'Aktifkan Notifikasi',
                          style: TextStyle(
                            fontWeight: FontWeight.w600,
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                        ),
                        subtitle: Text(
                          widget.settings.notificationsEnabled
                              ? 'Peringatan stok rendah dikirim ke perangkat'
                              : 'Semua notifikasi dimatikan',
                          style: TextStyle(
                            color: context.appTextSecondary,
                            fontFamily: textFamily,
                          ),
                        ),
                        value: widget.settings.notificationsEnabled,
                        activeThumbColor: AppTheme.primary,
                        onChanged: widget.settings.setNotificationsEnabled,
                      ),
                      const Divider(height: 24),
                      Text(
                        'Batas Stok',
                        style: TextStyle(
                          fontWeight: FontWeight.w700,
                          color: context.appTextPrimary,
                          fontFamily: textFamily,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Stok di bawah batas "Low" memunculkan notifikasi. '
                        'Stok di atas batas "Safe" dianggap aman.',
                        style: TextStyle(
                          fontSize: 12,
                          color: context.appTextSecondary,
                          fontFamily: textFamily,
                        ),
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: _ThresholdField(
                              controller: _lowController,
                              label: 'Low (notif)',
                              icon: Icons.warning_amber_outlined,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: _ThresholdField(
                              controller: _safeController,
                              label: 'Safe (aman)',
                              icon: Icons.verified_outlined,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      Row(
                        children: [
                          Expanded(
                            child: OutlinedButton.icon(
                              onPressed: widget.settings.notificationsEnabled
                                  ? () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) => NotificationsPage(
                                            store: widget.store,
                                            settings: widget.settings,
                                          ),
                                        ),
                                      );
                                    }
                                  : null,
                              style: OutlinedButton.styleFrom(
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(14),
                                ),
                              ),
                              icon:
                                  const Icon(Icons.list_alt_rounded, size: 18),
                              label: const Text('Lihat Notifikasi'),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: FilledButton.icon(
                              onPressed:
                                  _savingThresholds ? null : _saveThresholds,
                              style: FilledButton.styleFrom(
                                backgroundColor: AppTheme.primary,
                                foregroundColor: Colors.white,
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(14),
                                ),
                              ),
                              icon: _savingThresholds
                                  ? const SizedBox(
                                      width: 16,
                                      height: 16,
                                      child: CircularProgressIndicator(
                                        strokeWidth: 2,
                                        color: Colors.white,
                                      ),
                                    )
                                  : const Icon(Icons.save_outlined, size: 18),
                              label: const Text('Simpan'),
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: AppTheme.primary.withValues(alpha: 0.08),
                      borderRadius: BorderRadius.circular(16),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.cloud_sync_outlined,
                            color: AppTheme.primary),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            'Notifikasi diambil dari API Laravel: stok aktual dari '
                            'endpoint produk dan prediksi permintaan dari model ML. '
                            'Tidak ada angka yang dikarang di aplikasi.',
                            style: TextStyle(
                              fontSize: 12,
                              color: context.appTextPrimary,
                              fontFamily: textFamily,
                            ),
                          ),
                        ),
                      ],
                    ),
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

class _ThresholdField extends StatelessWidget {
  final TextEditingController controller;
  final String label;
  final IconData icon;

  const _ThresholdField({
    required this.controller,
    required this.label,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: controller,
      keyboardType: const TextInputType.numberWithOptions(decimal: false),
      inputFormatters: [FilteringTextInputFormatter.digitsOnly],
      decoration: InputDecoration(
        labelText: label,
        prefixIcon: Icon(icon, size: 18),
        isDense: true,
      ),
    );
  }
}
