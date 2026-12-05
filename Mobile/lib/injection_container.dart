import 'package:myventory/core/network/api_client.dart';
import 'features/prediction/data/prediction_remote_datasource.dart';
import 'features/notifications/data/notification_remote_datasource.dart';
import 'features/product/data/product_remote_datasource.dart';
import 'features/product/data/repositories/product_repository_impl.dart';
import 'features/product/domain/repositories/product_repository.dart';

class InjectionContainer {
  static final InjectionContainer _instance = InjectionContainer._internal();
  factory InjectionContainer() => _instance;
  InjectionContainer._internal();

  late final ProductRemoteDataSource productRemoteDataSource;
  late final ProductRepository productRepository;
  late final PredictionRemoteDataSource predictionRemoteDataSource;
  late final NotificationRemoteDataSource notificationRemoteDataSource;

  void init() {
    productRemoteDataSource = ProductRemoteDataSource(ApiClient().dio);
    productRepository = ProductRepositoryImpl(productRemoteDataSource);
    predictionRemoteDataSource = PredictionRemoteDataSource(ApiClient().dio);
    notificationRemoteDataSource =
        NotificationRemoteDataSource(ApiClient().dio);
  }
}

final sl = InjectionContainer();
