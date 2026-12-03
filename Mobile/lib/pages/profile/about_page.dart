import 'package:flutter/material.dart';

import 'package:myventory/widgets/app_theme.dart';

/// Tentang aplikasi, model ML, dan catatan notulensi tim.
class AboutPage extends StatelessWidget {
  const AboutPage({super.key});

  @override
  Widget build(BuildContext context) {
    final textFamily =
        Theme.of(context).textTheme.bodyMedium?.fontFamily ?? 'Poppins';

    return Scaffold(
      appBar: AppBar(
        title: const Text('About MyVentory'),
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
              Center(
                child: Container(
                  width: 88,
                  height: 88,
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: context.appSurface,
                    borderRadius: BorderRadius.circular(24),
                    boxShadow: [
                      BoxShadow(
                        color: Colors.black.withValues(
                          alpha: context.isDarkMode ? 0.3 : 0.05,
                        ),
                        blurRadius: 16,
                        offset: const Offset(0, 6),
                      ),
                    ],
                  ),
                  child: Image.asset(
                    'assets/images/logo.png',
                    fit: BoxFit.contain,
                  ),
                ),
              ),
              const SizedBox(height: 14),
              Center(
                child: Text(
                  'MyVentory',
                  style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.bold,
                    color: context.appTextPrimary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              const SizedBox(height: 4),
              Center(
                child: Text(
                  'Versi 1.0.0 • Milestone 2',
                  style: TextStyle(
                    fontSize: 12,
                    color: context.appTextSecondary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
              const SizedBox(height: 20),
              _Section(
                title: 'Tentang Aplikasi',
                icon: Icons.info_outline,
                children: [
                  _Paragraph(
                    'MyVentory adalah aplikasi inventori pintar untuk kafe dan UMKM. '
                    'Aplikasi ini menyatukan catatan penjualan kasir, saldo stok per '
                    'outlet, dan prediksi permintaan dari model machine learning dalam '
                    'satu tempat. Admin mengelola data lewat dashboard web, sedangkan '
                    'staf memakai aplikasi mobile untuk memantau stok, produk, ringkasan '
                    'penjualan, dan prediksi permintaan.',
                    textFamily: textFamily,
                  ),
                  _Paragraph(
                    'Semua angka stok dan prediksi berasal dari API Laravel yang '
                    'terhubung ke PostgreSQL dan layanan ML FastAPI. Aplikasi mobile '
                    'tidak memakai data contoh.',
                    textFamily: textFamily,
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _Section(
                title: 'Model Machine Learning',
                icon: Icons.auto_awesome_outlined,
                children: [
                  _Paragraph(
                    'Sesuai keputusan tim, model ML disederhanakan menjadi 3 model '
                    '(2 model prediksi + 1 model segmentasi):',
                    textFamily: textFamily,
                  ),
                  const SizedBox(height: 10),
                  _Bullet(
                    'Sales forecast — prediksi NetSales harian per outlet '
                    '(Gradient Boosting Global).',
                    textFamily: textFamily,
                  ),
                  _Bullet(
                    'Demand forecast per produk — prediksi unit terjual harian '
                    '(ETS/SARIMA/Gradient Boosting, dipilih per produk).',
                    textFamily: textFamily,
                  ),
                  _Bullet(
                    'Segmentasi produk — K-Means 4 segmen: Best Seller, Regular '
                    'Seller, Seasonal Product, Slow Moving.',
                    textFamily: textFamily,
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _Section(
                title: 'Notulensi 12 Oktober 2026',
                icon: Icons.event_note_outlined,
                children: [
                  _NotulensiItem(
                    title: 'Stok kurang dari 10 memunculkan notifikasi',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title: 'ML menjadi 3 model (dipilih Radit) dengan variabelnya',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                  _Paragraph(
                    'Catatan: "2 anak 1 model" diterapkan sebagai 2 model prediksi '
                    '(sales dan demand) ditambah 1 model segmentasi produk.',
                    textFamily: textFamily,
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _Section(
                title: 'Notulensi 9 November 2026',
                icon: Icons.checklist_rtl_outlined,
                children: [
                  _NotulensiItem(
                    title:
                        'Menu setting produk untuk menentukan batas low dan safe',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title: 'Notifikasi saat sisa stok produk sedikit',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title:
                        'Info supplier di detail produk, di bawah harga (wa.me/62…)',
                    status: 'Rencana',
                    done: false,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title: 'Prediksi menunggu API web',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title: 'Landing page dari API web',
                    status: 'Rencana',
                    done: false,
                    textFamily: textFamily,
                  ),
                  _NotulensiItem(
                    title: 'Tambah edit profil CRUD dan penyesuaian',
                    status: 'Selesai',
                    done: true,
                    textFamily: textFamily,
                  ),
                ],
              ),
              const SizedBox(height: 14),
              _Section(
                title: 'Teknologi',
                icon: Icons.layers_outlined,
                children: [
                  _Bullet('Mobile: Flutter + Dart, Dio, secure storage.',
                      textFamily: textFamily),
                  _Bullet('Web/API: Laravel 13, Sanctum, Vue 3, Inertia.',
                      textFamily: textFamily),
                  _Bullet('ML: FastAPI, scikit-learn, statsmodels, pandas.',
                      textFamily: textFamily),
                  _Bullet('Database: PostgreSQL 16.', textFamily: textFamily),
                ],
              ),
              const SizedBox(height: 20),
              Center(
                child: Text(
                  'Dibuat oleh Kelompok 3 • TI-3G\nPoliteknik Negeri Malang',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontSize: 11,
                    color: context.appTextSecondary,
                    fontFamily: textFamily,
                    height: 1.5,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Section extends StatelessWidget {
  final String title;
  final IconData icon;
  final List<Widget> children;

  const _Section({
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
              Expanded(
                child: Text(
                  title,
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: context.appTextPrimary,
                    fontFamily: textFamily,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          ...children,
        ],
      ),
    );
  }
}

class _Paragraph extends StatelessWidget {
  final String text;
  final String textFamily;

  const _Paragraph(this.text, {required this.textFamily});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 13,
          height: 1.55,
          color: context.appTextSecondary,
          fontFamily: textFamily,
        ),
      ),
    );
  }
}

class _Bullet extends StatelessWidget {
  final String text;
  final String textFamily;

  const _Bullet(this.text, {required this.textFamily});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            margin: const EdgeInsets.only(top: 6),
            width: 6,
            height: 6,
            decoration: const BoxDecoration(
              color: AppTheme.primary,
              shape: BoxShape.circle,
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              text,
              style: TextStyle(
                fontSize: 13,
                height: 1.45,
                color: context.appTextSecondary,
                fontFamily: textFamily,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _NotulensiItem extends StatelessWidget {
  final String title;
  final String status;
  final bool done;
  final String textFamily;

  const _NotulensiItem({
    required this.title,
    required this.status,
    required this.done,
    required this.textFamily,
  });

  @override
  Widget build(BuildContext context) {
    final color = done ? Colors.green : AppTheme.warning;

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            done ? Icons.check_circle_outline : Icons.schedule_outlined,
            size: 18,
            color: color,
          ),
          const SizedBox(width: 9),
          Expanded(
            child: Text(
              title,
              style: TextStyle(
                fontSize: 13,
                height: 1.4,
                color: context.appTextPrimary,
                fontFamily: textFamily,
              ),
            ),
          ),
          const SizedBox(width: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Text(
              status,
              style: TextStyle(
                fontSize: 10,
                fontWeight: FontWeight.w700,
                color: color,
                fontFamily: textFamily,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
