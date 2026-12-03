import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Preferensi aplikasi yang dipakai bersama oleh seluruh layar.
///
/// Nilai disimpan di secure storage agar tetap ada setelah aplikasi ditutup.
/// Tidak ada data sensitif di sini; penyimpanan aman dipakai supaya tidak perlu
/// menambah dependensi baru.
class AppSettings extends ChangeNotifier {
  static const String _storageKey = 'myventory_app_settings';
  static final FlutterSecureStorage _storage = const FlutterSecureStorage();

  ThemeMode _themeMode = ThemeMode.light;
  bool _notificationsEnabled = true;
  String _storeName = 'MyVentory Store';
  String _storeDescription = 'Smart inventory untuk UMKM dan kafe.';
  String _storeAddress = 'Malang, Indonesia';
  String _storeOpeningHours = '';
  double _lowStockThreshold = 10;
  double _safeStockThreshold = 20;

  ThemeMode get themeMode => _themeMode;

  bool get isDarkMode => _themeMode == ThemeMode.dark;

  bool get notificationsEnabled => _notificationsEnabled;

  String get storeName => _storeName;

  String get storeDescription => _storeDescription;

  String get storeAddress => _storeAddress;

  String get storeOpeningHours => _storeOpeningHours;

  /// Stok di bawah atau sama dengan nilai ini dianggap perlu peringatan.
  double get lowStockThreshold => _lowStockThreshold;

  /// Stok di atas nilai ini dianggap aman.
  double get safeStockThreshold => _safeStockThreshold;

  /// Muat preferensi tersimpan. Aman dipanggil sekali saat aplikasi mulai.
  Future<void> load() async {
    try {
      final raw = await _storage.read(key: _storageKey);
      if (raw == null || raw.isEmpty) return;

      final map = jsonDecode(raw) as Map<String, dynamic>;
      _themeMode = map['theme_mode'] == 'dark' ? ThemeMode.dark : ThemeMode.light;
      _notificationsEnabled = map['notifications_enabled'] != false;

      final storedName = (map['store_name'] as String?)?.trim();
      if (storedName != null && storedName.isNotEmpty) {
        _storeName = storedName;
      }

      final storedDescription = map['store_description'] as String?;
      if (storedDescription != null && storedDescription.trim().isNotEmpty) {
        _storeDescription = storedDescription;
      }

      final storedAddress = map['store_address'] as String?;
      if (storedAddress != null && storedAddress.trim().isNotEmpty) {
        _storeAddress = storedAddress;
      }

      final storedHours = map['store_opening_hours'] as String?;
      if (storedHours != null) {
        _storeOpeningHours = storedHours;
      }

      _lowStockThreshold = _asDouble(map['low_stock_threshold'], _lowStockThreshold);
      _safeStockThreshold = _asDouble(map['safe_stock_threshold'], _safeStockThreshold);
    } catch (_) {
      // Jika penyimpanan tidak tersedia, nilai bawaan tetap dipakai.
    }
    notifyListeners();
  }

  Future<void> setDarkMode(bool value) async {
    _themeMode = value ? ThemeMode.dark : ThemeMode.light;
    notifyListeners();
    await _persist();
  }

  Future<void> setNotificationsEnabled(bool value) async {
    _notificationsEnabled = value;
    notifyListeners();
    await _persist();
  }

  Future<void> updateStoreProfile({
    required String name,
    String? description,
    String? address,
    String? openingHours,
  }) async {
    final trimmedName = name.trim();
    if (trimmedName.isNotEmpty) _storeName = trimmedName;
    if (description != null) _storeDescription = description.trim();
    if (address != null) _storeAddress = address.trim();
    if (openingHours != null) _storeOpeningHours = openingHours.trim();
    notifyListeners();
    await _persist();
  }

  Future<void> updateThresholds({
    required double low,
    required double safe,
  }) async {
    _lowStockThreshold = low;
    _safeStockThreshold = safe < low ? low : safe;
    notifyListeners();
    await _persist();
  }

  Future<void> _persist() async {
    try {
      final map = <String, dynamic>{
        'theme_mode': _themeMode == ThemeMode.dark ? 'dark' : 'light',
        'notifications_enabled': _notificationsEnabled,
        'store_name': _storeName,
        'store_description': _storeDescription,
        'store_address': _storeAddress,
        'store_opening_hours': _storeOpeningHours,
        'low_stock_threshold': _lowStockThreshold,
        'safe_stock_threshold': _safeStockThreshold,
      };
      await _storage.write(key: _storageKey, value: jsonEncode(map));
    } catch (_) {
      // Perubahan tetap berlaku di sesi ini walau penyimpanan gagal.
    }
  }

  double _asDouble(dynamic value, double fallback) {
    if (value is num) return value.toDouble();
    if (value is String) return double.tryParse(value) ?? fallback;
    return fallback;
  }
}
