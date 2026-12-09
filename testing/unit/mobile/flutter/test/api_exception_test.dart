// Unit test: ApiException.fromDio (Mobile/lib/core/models/api_exception.dart). Tanpa jaringan.
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:myventory/core/models/api_exception.dart';

DioException _error(int? status, [Object? data]) {
  final options = RequestOptions(path: '/x');
  return DioException(
    requestOptions: options,
    response: status == null ? null : Response(requestOptions: options, statusCode: status, data: data),
  );
}

void main() {
  group('ApiException.fromDio', () {
    test('[AUTO-UNIT-MOB-001] 401 memakai pesan sesi habis, apa pun isi respons', () {
      final e = ApiException.fromDio(_error(401, {'message': 'Unauthenticated.'}));
      expect(e.statusCode, 401);
      expect(e.message, 'Sesi habis atau tidak valid. Silakan masuk lagi.');
    });

    test('[AUTO-UNIT-MOB-002] 403 memakai pesan server bila ada, selain itu pesan bawaan', () {
      expect(ApiException.fromDio(_error(403, {'message': 'Akun admin hanya dapat masuk melalui dashboard web.'})).message,
          'Akun admin hanya dapat masuk melalui dashboard web.');
      expect(ApiException.fromDio(_error(403, 'bukan map')).message, 'Anda tidak diizinkan mengakses sumber daya ini.');
    });

    test('[AUTO-UNIT-MOB-003] 422 membawa pesan dan peta error per field', () {
      final e = ApiException.fromDio(_error(422, {
        'message': 'Email atau password salah.',
        'errors': {'email': ['Email atau password salah.']},
      }));
      expect(e.statusCode, 422);
      expect(e.message, 'Email atau password salah.');
      expect(e.errors!['email'], ['Email atau password salah.']);
    });

    test('[AUTO-UNIT-MOB-004] tanpa respons (jaringan mati) menampilkan pesan koneksi', () {
      final e = ApiException.fromDio(_error(null));
      expect(e.statusCode, isNull);
      expect(e.message, 'Tidak dapat terhubung ke server. Periksa koneksi dan base URL.');
    });

    test('[AUTO-UNIT-MOB-005] error non-Dio dibungkus tanpa status code', () {
      final e = ApiException.fromDio(StateError('rusak'));
      expect(e.statusCode, isNull);
      expect(e.message, contains('rusak'));
    });
  });
}
