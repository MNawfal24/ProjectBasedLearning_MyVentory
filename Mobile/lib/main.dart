import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';

import 'app.dart';
import 'core/app_state.dart';
import 'injection_container.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await Firebase.initializeApp();
  } catch (error) {
    debugPrint(
        'Firebase belum dikonfigurasi; push notification dinonaktifkan: $error');
  }
  sl.init();
  await appSettings.load();
  authController.initialize();
  runApp(const MyventoryApp());
}
