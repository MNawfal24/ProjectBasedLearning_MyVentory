import 'package:flutter/material.dart';

import 'app.dart';
import 'core/app_state.dart';
import 'injection_container.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  sl.init();
  await appSettings.load();
  authController.initialize();
  runApp(const MyventoryApp());
}
