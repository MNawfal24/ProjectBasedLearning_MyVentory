import 'package:dio/dio.dart';

/// Notifikasi yang tersimpan di backend, termasuk pesan custom dari admin.
class NotificationRemoteDataSource {
  final Dio dio;

  NotificationRemoteDataSource(this.dio);

  Future<Map<String, dynamic>> fetchPage({
    String? type,
    int page = 1,
    int perPage = 25,
  }) async {
    final query = <String, dynamic>{'page': page, 'per_page': perPage};
    if (type != null && type.isNotEmpty) query['type'] = type;
    final response = await dio.get('/notifications', queryParameters: query);
    final body = response.data as Map<String, dynamic>;
    final rows = (body['data'] as List? ?? <dynamic>[])
        .whereType<Map<String, dynamic>>()
        .toList();
    final meta = body['meta'] as Map<String, dynamic>? ?? <String, dynamic>{};
    return {
      'data': rows,
      'unread': (meta['unread'] as num? ?? 0).toInt(),
      'last_page': (meta['last_page'] as num? ?? 1).toInt(),
    };
  }

  Future<List<Map<String, dynamic>>> fetch({String? type, int perPage = 25}) async {
    final page = await fetchPage(type: type, perPage: perPage);
    return page['data'] as List<Map<String, dynamic>>;
  }

  Future<int> unreadCount() async {
    final page = await fetchPage(perPage: 1);
    return page['unread'] as int;
  }

  /// Tandai semua notifikasi terlihat sudah dibaca. Mengembalikan sisa unread.
  Future<int> markAllRead() async {
    final response = await dio.post('/notifications/read', data: {'all': true});
    final body = response.data as Map<String, dynamic>;
    return (body['unread'] as num? ?? 0).toInt();
  }
}
