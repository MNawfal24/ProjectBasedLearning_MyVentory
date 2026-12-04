import 'package:dio/dio.dart';

/// Prediksi ML melalui proxy Laravel. Mobile tidak pernah memanggil FastAPI
/// langsung: layanan ML tidak punya autentikasi.
///
/// Mobile memakai prediksi permintaan per produk (demand) dan sales forecast global.
class PredictionRemoteDataSource {
  final Dio dio;

  PredictionRemoteDataSource(this.dio);

  /// Prediksi permintaan harian satu produk. Model demand memprediksi total
  /// semua outlet, jadi tidak perlu mengirim outlet.
  Future<Map<String, dynamic>> demandForecast({
    required String productId,
    int horizonDays = 7,
  }) async {
    final response = await dio.get(
      '/predictions/demand-forecast',
      queryParameters: {'product_id': productId, 'horizon_days': horizonDays},
    );
    return response.data['data'] as Map<String, dynamic>;
  }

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
