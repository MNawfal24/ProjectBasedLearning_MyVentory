import 'package:dio/dio.dart';

/// Prediksi ML melalui proxy backend. Mobile tidak pernah memanggil FastAPI
/// langsung: layanan ML tidak punya autentikasi.
///
/// Akses satu-satunya model prediksi yang dipakai Mobile: sales forecast.
class PredictionRemoteDataSource {
  final Dio dio;

  PredictionRemoteDataSource(this.dio);

  /// Prediksi penjualan harian. [outletId] kosong berarti agregat semua outlet.
  Future<Map<String, dynamic>> salesForecast({
    String? outletId,
    int horizonDays = 7,
  }) async {
    final query = <String, dynamic>{'horizon_days': horizonDays};
    if (outletId != null && outletId.isNotEmpty) {
      query['outlet_id'] = outletId;
    }
    final response = await dio.get(
      '/predictions/sales-forecast',
      queryParameters: query,
    );
    return response.data['data'] as Map<String, dynamic>;
  }
}
