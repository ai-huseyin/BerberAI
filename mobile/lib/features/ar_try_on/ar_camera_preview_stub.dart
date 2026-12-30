import 'package:flutter/widgets.dart';

/// Non-web stub for the live browser webcam controller.
class ArWebCameraController {
  bool get isActive => false;

  String? get lastError => null;

  Future<bool> start() async => false;

  void stop() {}

  Widget buildPreview() => const SizedBox.shrink();
}
