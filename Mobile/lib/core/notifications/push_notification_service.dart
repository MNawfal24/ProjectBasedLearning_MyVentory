import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:myventory/core/network/api_client.dart';
import 'package:myventory/core/settings/app_settings.dart';

class PushNotificationService {
  PushNotificationService._();

  static final PushNotificationService instance = PushNotificationService._();

  static const AndroidNotificationChannel _channel = AndroidNotificationChannel(
    'stock_alerts',
    'Peringatan stok',
    description: 'Pemberitahuan saat stok produk mencapai batas minimum.',
    importance: Importance.high,
  );

  final FlutterLocalNotificationsPlugin _localNotifications =
      FlutterLocalNotificationsPlugin();
  final FlutterSecureStorage _storage = const FlutterSecureStorage();
  StreamSubscription<String>? _registrationSubscription;
  StreamSubscription<RemoteMessage>? _messageSubscription;
  String? _registeredToken;
  bool _initialized = false;

  static const String _tokenStorageKey = 'myventory_fcm_token';

  Future<void> sync(AppSettings settings) async {
    if (Firebase.apps.isEmpty) {
      debugPrint(
        'Push notification belum aktif: konfigurasi Firebase belum tersedia.',
      );
      return;
    }

    try {
      if (!settings.notificationsEnabled) {
        await unregister();
        return;
      }

      await _initialize();

      final permission = await FirebaseMessaging.instance.requestPermission();
      if (permission.authorizationStatus == AuthorizationStatus.denied) {
        debugPrint(
          'Izin notifikasi ditolak; perangkat tidak didaftarkan ke FCM.',
        );
        await unregister();
        return;
      }

      final existingToken =
          _registeredToken ?? await _storage.read(key: _tokenStorageKey);
      if (existingToken != null) {
        await _register(existingToken, settings.lowStockThreshold);
      }

      _registrationSubscription ??=
          FirebaseMessaging.instance.onRegistered.listen((token) {
        _register(token, settings.lowStockThreshold);
      });
      await FirebaseMessaging.instance.register();
    } catch (error) {
      debugPrint('Gagal mengaktifkan push notification: $error');
    }
  }

  Future<void> unregister() async {
    if (Firebase.apps.isEmpty && _registeredToken == null) return;

    String? token = _registeredToken;
    try {
      token ??= await _storage.read(key: _tokenStorageKey);
    } catch (error) {
      debugPrint('Gagal membaca perangkat notifikasi tersimpan: $error');
    }

    if (token != null) {
      try {
        await ApiClient().dio.delete(
          '/push-devices',
          data: {'token': token},
        );
        await _storage.delete(key: _tokenStorageKey);
        _registeredToken = null;
      } catch (error) {
        debugPrint('Gagal menghapus perangkat notifikasi dari server: $error');
      }
    }

    try {
      if (Firebase.apps.isNotEmpty) {
        await FirebaseMessaging.instance.unregister();
      }
    } catch (error) {
      debugPrint('Gagal menonaktifkan pendaftaran FCM di perangkat: $error');
    }
  }

  Future<void> _initialize() async {
    if (_initialized) return;

    await _localNotifications.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
    );
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(_channel);
    await _localNotifications
        .resolvePlatformSpecificImplementation<
            AndroidFlutterLocalNotificationsPlugin>()
        ?.requestNotificationsPermission();

    _messageSubscription ??= FirebaseMessaging.onMessage.listen(
      _showForegroundNotification,
    );
    _initialized = true;
  }

  Future<void> _register(String token, double threshold) async {
    try {
      final previousToken =
          _registeredToken ?? await _storage.read(key: _tokenStorageKey);
      if (previousToken != null && previousToken != token) {
        await ApiClient().dio.delete(
          '/push-devices',
          data: {'token': previousToken},
        );
      }
      await ApiClient().dio.post(
        '/push-devices',
        data: {
          'token': token,
          'low_stock_threshold': threshold,
        },
      );
      _registeredToken = token;
      await _storage.write(key: _tokenStorageKey, value: token);
    } catch (error) {
      debugPrint('Gagal mendaftarkan perangkat notifikasi ke server: $error');
    }
  }

  Future<void> _showForegroundNotification(RemoteMessage message) async {
    final notification = message.notification;
    final title = notification?.title ?? message.data['title'] as String?;
    final body = notification?.body ?? message.data['body'] as String?;
    if (title == null || body == null) return;

    await _localNotifications.show(
      id: message.data['product_id']?.hashCode ?? message.hashCode,
      title: title,
      body: body,
      notificationDetails: const NotificationDetails(
        android: AndroidNotificationDetails(
          'stock_alerts',
          'Peringatan stok',
          channelDescription:
              'Pemberitahuan saat stok produk mencapai batas minimum.',
          importance: Importance.high,
          priority: Priority.high,
        ),
      ),
    );
  }
}
