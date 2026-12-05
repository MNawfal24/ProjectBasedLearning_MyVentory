import 'dart:async';

import 'package:dio/dio.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:myventory/core/network/api_client.dart';
import 'package:myventory/core/app_state.dart';

/// Mendaftarkan perangkat ke FCM dan meneruskan token ke backend.
///
/// Push hanya aktif kalau Firebase berhasil diinisialisasi dan pengguna sudah
/// masuk. Semua kegagalan dicatat, tidak pernah menghentikan aplikasi.
class PushNotificationService {
  PushNotificationService._();

  static final PushNotificationService instance = PushNotificationService._();

  static const String _tokenStorageKey = 'myventory_fcm_token';
  static const AndroidNotificationChannel _channel = AndroidNotificationChannel(
    'myventory_notifications',
    'Notifikasi MyVentory',
    description: 'Peringatan stok dan pesan dari admin.',
    importance: Importance.high,
  );

  final FlutterLocalNotificationsPlugin _localNotifications =
      FlutterLocalNotificationsPlugin();
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  StreamSubscription<String>? _tokenRefreshSubscription;
  StreamSubscription<RemoteMessage>? _messageSubscription;
  bool _initialized = false;
  String? _authToken;

  Future<void> sync({required bool enabled, String? authToken}) async {
    if (authToken != null && authToken.isNotEmpty) _authToken = authToken;
    if (!enabled) {
      await unregister();
      return;
    }
    if (Firebase.apps.isEmpty) return;

    try {
      await _initialize();
      final permission = await FirebaseMessaging.instance.requestPermission();
      if (permission.authorizationStatus == AuthorizationStatus.denied) {
        await unregister();
        return;
      }

      final stored = await _storage.read(key: _tokenStorageKey);
      if (stored != null && stored.isNotEmpty) await _register(stored);

      _tokenRefreshSubscription ??=
          FirebaseMessaging.instance.onRegistered.listen(_register);
      await FirebaseMessaging.instance.register();
    } catch (error) {
      debugPrint('Gagal mengaktifkan push notification: $error');
    }
  }

  Future<void> unregister() async {
    String? token;
    try {
      token = await _storage.read(key: _tokenStorageKey);
    } catch (error) {
      debugPrint('Gagal membaca token FCM tersimpan: $error');
    }

    if (token != null && token.isNotEmpty) {
      try {
        await _dio.delete(
          '/push-devices',
          data: {'token': token},
          options: _authOptions(),
        );
      } catch (error) {
        debugPrint('Gagal menghapus perangkat notifikasi dari server: $error');
      }
      await _storage.delete(key: _tokenStorageKey);
    }

    try {
      if (Firebase.apps.isNotEmpty) {
        await FirebaseMessaging.instance.unregister();
      }
    } catch (error) {
      debugPrint('Gagal menghapus token FCM perangkat: $error');
    }
  }

  Future<void> _register(String token) async {
    if (_authToken == null || _authToken!.isEmpty) return;

    try {
      final previous = await _storage.read(key: _tokenStorageKey);
      if (previous != null && previous.isNotEmpty && previous != token) {
        await _dio.delete(
          '/push-devices',
          data: {'token': previous},
          options: _authOptions(),
        );
      }
      await _dio.post(
        '/push-devices',
        data: {'token': token, 'platform': 'android'},
        options: _authOptions(),
      );
      await _storage.write(key: _tokenStorageKey, value: token);
    } catch (error) {
      debugPrint('Gagal mendaftarkan perangkat notifikasi: $error');
    }
  }

  Future<void> _initialize() async {
    if (_initialized) return;

    await _localNotifications.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
    );
    final android = _localNotifications.resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin>();
    await android?.createNotificationChannel(_channel);
    await android?.requestNotificationsPermission();

    _messageSubscription ??= FirebaseMessaging.onMessage.listen(
      _showForegroundNotification,
    );
    _initialized = true;
  }

  Future<void> _showForegroundNotification(RemoteMessage message) async {
    notificationCenter.refresh();
    final title = message.notification?.title ?? message.data['title'];
    final body = message.notification?.body ?? message.data['body'];
    if (title == null || body == null) return;

    await _localNotifications.show(
      id: message.messageId?.hashCode ??
          DateTime.now().millisecondsSinceEpoch.remainder(1 << 31),
      title: title,
      body: body,
      notificationDetails: const NotificationDetails(
        android: AndroidNotificationDetails(
          'myventory_notifications',
          'Notifikasi MyVentory',
          channelDescription: 'Peringatan stok dan pesan dari admin.',
          importance: Importance.high,
          priority: Priority.high,
        ),
      ),
    );
  }

  Dio get _dio => ApiClient().dio;

  Options? _authOptions() {
    final token = _authToken;
    if (token == null || token.isEmpty) return null;
    return Options(headers: {'Authorization': 'Bearer $token'});
  }
}
