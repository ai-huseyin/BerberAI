// ignore_for_file: avoid_web_libraries_in_flutter, deprecated_member_use

import 'dart:html' as html;
import 'dart:ui_web' as ui_web;

import 'package:flutter/widgets.dart';

/// Web webcam controller backed by `navigator.mediaDevices.getUserMedia`
/// and `HtmlElementView`.
class ArWebCameraController {
  static int _nextViewId = 0;

  html.MediaStream? _stream;
  html.VideoElement? _videoElement;
  String? _viewType;
  String? _lastError;

  bool get isActive => _stream != null && _viewType != null;

  String? get lastError => _lastError;

  /// Requests browser camera permission and starts the live webcam stream.
  Future<bool> start() async {
    stop();
    _lastError = null;

    final mediaDevices = html.window.navigator.mediaDevices;
    if (mediaDevices == null) {
      _lastError = 'Tarayıcı kamera API\'sini (getUserMedia) desteklemiyor.';
      return false;
    }

    try {
      final stream = await mediaDevices.getUserMedia({
        'video': {
          'facingMode': 'user',
          'width': {'ideal': 640},
          'height': {'ideal': 480},
        },
        'audio': false,
      });

      final video = html.VideoElement()
        ..autoplay = true
        ..muted = true
        ..srcObject = stream
        ..setAttribute('playsinline', 'true')
        ..style.width = '100%'
        ..style.height = '100%'
        ..style.objectFit = 'cover'
        ..style.borderRadius = '16px';

      try {
        await video.play();
      } catch (_) {
        // Autoplay with muted+playsinline is usually allowed; ignore if already playing.
      }

      final viewType = 'ar-webcam-view-${_nextViewId++}';
      ui_web.platformViewRegistry.registerViewFactory(
        viewType,
        (int _) => video,
      );

      _stream = stream;
      _videoElement = video;
      _viewType = viewType;
      return true;
    } catch (error) {
      _lastError = 'Kamera izni reddedildi veya kamera açılamadı: $error';
      stop();
      return false;
    }
  }

  /// Stops all active media tracks and releases the video element.
  void stop() {
    final stream = _stream;
    if (stream != null) {
      for (final track in stream.getTracks()) {
        track.stop();
      }
    }
    _videoElement?.srcObject = null;
    _stream = null;
    _videoElement = null;
    _viewType = null;
  }

  Widget buildPreview() {
    final viewType = _viewType;
    if (viewType == null) {
      return const SizedBox.shrink();
    }
    return HtmlElementView(
      key: ValueKey(viewType),
      viewType: viewType,
    );
  }
}
