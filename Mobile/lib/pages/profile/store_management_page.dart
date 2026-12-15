import 'package:material_ui/material_ui.dart';

import 'package:myventory/core/settings/app_settings.dart';
import 'package:myventory/widgets/app_theme.dart';

/// Mengubah informasi toko yang tampil di halaman Profile.
///
/// Data disimpan sebagai preferensi aplikasi sehingga tetap ada setelah
/// aplikasi ditutup.
class StoreManagementPage extends StatefulWidget {
  final AppSettings settings;

  const StoreManagementPage({
    super.key,
    required this.settings,
  });

  @override
  State<StoreManagementPage> createState() => _StoreManagementPageState();
}

class _StoreManagementPageState extends State<StoreManagementPage> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameController;
  late final TextEditingController _addressController;
  late final TextEditingController _hoursController;
  late final TextEditingController _descriptionController;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _nameController = TextEditingController(text: widget.settings.storeName);
    _addressController =
        TextEditingController(text: widget.settings.storeAddress);
    _hoursController =
        TextEditingController(text: widget.settings.storeOpeningHours);
    _descriptionController =
        TextEditingController(text: widget.settings.storeDescription);
  }

  @override
  void dispose() {
    _nameController.dispose();
    _addressController.dispose();
    _hoursController.dispose();
    _descriptionController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _saving = true);
    await widget.settings.updateStoreProfile(
      name: _nameController.text,
      address: _addressController.text,
      openingHours: _hoursController.text,
      description: _descriptionController.text,
    );
    if (!mounted) return;
    setState(() => _saving = false);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Informasi toko berhasil disimpan.')),
    );
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Store Information'),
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
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 40),
            child: Form(
              key: _formKey,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Informasi Toko',
                    style: TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.bold,
                      color: context.appTextPrimary,
                      fontFamily: textFamily,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Kelola nama, alamat, dan jam buka toko Anda.',
                    style: TextStyle(
                      color: context.appTextSecondary,
                      fontFamily: textFamily,
                    ),
                  ),
                  const SizedBox(height: 20),
                  Container(
                    padding: const EdgeInsets.all(20),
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
                        TextFormField(
                          controller: _nameController,
                          textInputAction: TextInputAction.next,
                          style: TextStyle(
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Nama Cafe / Toko',
                            hintText: 'Contoh: Kopi Senja Cafe',
                            prefixIcon: Icon(Icons.storefront_outlined),
                          ),
                          validator: (value) {
                            if (value == null || value.trim().isEmpty) {
                              return 'Nama toko wajib diisi.';
                            }
                            if (value.trim().length < 3) {
                              return 'Nama toko minimal 3 karakter.';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _addressController,
                          textInputAction: TextInputAction.next,
                          style: TextStyle(
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Alamat',
                            hintText: 'Contoh: Jl. Soekarno Hatta No. 1, Malang',
                            prefixIcon: Icon(Icons.location_on_outlined),
                          ),
                          validator: (value) {
                            if (value == null || value.trim().isEmpty) {
                              return 'Alamat wajib diisi.';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _hoursController,
                          textInputAction: TextInputAction.next,
                          style: TextStyle(
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Jam Buka',
                            hintText: 'Contoh: 08.00 - 22.00 (Senin - Minggu)',
                            prefixIcon: Icon(Icons.schedule_outlined),
                          ),
                        ),
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _descriptionController,
                          maxLines: 3,
                          style: TextStyle(
                            color: context.appTextPrimary,
                            fontFamily: textFamily,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Deskripsi',
                            hintText:
                                'Ceritakan singkat tentang cafe atau toko Anda.',
                            alignLabelWithHint: true,
                            prefixIcon: Icon(Icons.description_outlined),
                          ),
                        ),
                        const SizedBox(height: 22),
                        SizedBox(
                          width: double.infinity,
                          height: 52,
                          child: FilledButton.icon(
                            onPressed: _saving ? null : _save,
                            style: FilledButton.styleFrom(
                              backgroundColor: AppTheme.primary,
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(16),
                              ),
                            ),
                            icon: _saving
                                ? const SizedBox(
                                    width: 18,
                                    height: 18,
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                      color: Colors.white,
                                    ),
                                  )
                                : const Icon(Icons.save_outlined),
                            label: Text(
                              _saving ? 'Menyimpan...' : 'Simpan Perubahan',
                              style: TextStyle(fontFamily: textFamily),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 18),
                  Container(
                    padding: const EdgeInsets.all(16),
                    decoration: BoxDecoration(
                      color: AppTheme.primary.withValues(alpha: 0.08),
                      borderRadius: BorderRadius.circular(16),
                    ),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.info_outline, color: AppTheme.primary),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Text(
                            'Informasi toko bersifat lokal di perangkat ini. '
                            'Data produk, stok, dan prediksi tetap diambil dari API backend.',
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
        ),
      ),
    );
  }
}
