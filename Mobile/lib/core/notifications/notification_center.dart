import 'package:flutter/foundation.dart';

import 'package:myventory/injection_container.dart';

/// Menyimpan jumlah notifikasi yang belum dibaca agar lonceng di Dashboard
/// dan Profile menampilkan alert yang sama.
class NotificationCenter extends ChangeNotifier {
  int _unread = 0;
  int get unread => _unread;

  Future<void> refresh() async {
    try {
      final count = await sl.notificationRemoteDataSource.unreadCount();
      setUnread(count);
    } catch (_) {
      // Lonceng tetap menampilkan angka terakhir bila jaringan gagal.
    }
  }

  void setUnread(int value) {
    final next = value < 0 ? 0 : value;
    if (_unread == next) return;
    _unread = next;
    notifyListeners();
  }
}
