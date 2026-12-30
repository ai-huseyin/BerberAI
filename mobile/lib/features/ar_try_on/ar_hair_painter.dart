import 'package:flutter/material.dart';

enum ArHairSilhouetteStyle {
  taperFade,
  pompadour,
  texturedCrop,
  classicSidePart,
  buzzCut,
}

ArHairSilhouetteStyle resolveHairSilhouetteStyle(String styleCode) {
  final normalized = styleCode.toLowerCase();
  if (normalized.contains('pompadour')) {
    return ArHairSilhouetteStyle.pompadour;
  }
  if (normalized.contains('crop')) {
    return ArHairSilhouetteStyle.texturedCrop;
  }
  if (normalized.contains('side_part') || normalized.contains('part')) {
    return ArHairSilhouetteStyle.classicSidePart;
  }
  if (normalized.contains('buzz')) {
    return ArHairSilhouetteStyle.buzzCut;
  }
  return ArHairSilhouetteStyle.taperFade;
}

class ArHairOverlayPainter extends CustomPainter {
  ArHairOverlayPainter({
    required this.styleCode,
    required this.offsetX,
    required this.offsetY,
    required this.rotationRadians,
    required this.liveArActive,
    this.scale = 1.0,
    this.opacity = 0.88,
    this.showHeadSilhouette = true,
    this.hairColor = const Color(0xFF1F2233),
  });

  final String styleCode;
  final double offsetX;
  final double offsetY;
  final double rotationRadians;
  final bool liveArActive;
  final double scale;
  final double opacity;
  final bool showHeadSilhouette;
  final Color hairColor;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2 + 12);
    if (showHeadSilhouette) {
      _paintStudioModelPortrait(canvas, size, center);
    }

    final anchorY = showHeadSilhouette ? center.dy - 36 : size.height * 0.30;
    final baseScale = showHeadSilhouette ? 1.0 : 1.28;

    canvas.save();
    canvas.translate(center.dx + offsetX, anchorY + offsetY);
    canvas.rotate(rotationRadians);
    canvas.scale(scale * baseScale);

    // Soft natural contact shadow on forehead/temples for realistic blending
    final shadowPaint = Paint()
      ..color = Colors.black.withValues(alpha: (opacity * 0.28).clamp(0.0, 0.35))
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 6);
    canvas.save();
    canvas.translate(0, 4);
    _drawHairBaseShape(
      canvas: canvas,
      style: resolveHairSilhouetteStyle(styleCode),
      paint: shadowPaint,
    );
    canvas.restore();

    _paintHairSilhouette(
      canvas: canvas,
      style: resolveHairSilhouetteStyle(styleCode),
      opacity: opacity.clamp(0.0, 1.0),
      baseColor: hairColor,
    );
    canvas.restore();
  }

  /// Renders a realistic studio model portrait (no wireframe) for previewing styles without a user photo.
  void _paintStudioModelPortrait(Canvas canvas, Size size, Offset center) {
    // Studio dark backdrop with warm rim glow
    final bgRect = Offset.zero & size;
    final bgPaint = Paint()
      ..shader = const RadialGradient(
        center: Alignment(0, -0.2),
        radius: 0.85,
        colors: [Color(0xFF3A342E), Color(0xFF1A1816)],
      ).createShader(bgRect);
    canvas.drawRect(bgRect, bgPaint);

    // Shoulders & collar
    final shirtPaint = Paint()
      ..shader = const LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [Color(0xFF282D3A), Color(0xFF141720)],
      ).createShader(Rect.fromLTWH(0, center.dy + 56, size.width, 80));
    final shoulders = Path()
      ..moveTo(center.dx - 78, size.height)
      ..quadraticBezierTo(center.dx - 66, center.dy + 64, center.dx - 24, center.dy + 58)
      ..lineTo(center.dx + 24, center.dy + 58)
      ..quadraticBezierTo(center.dx + 66, center.dy + 64, center.dx + 78, size.height)
      ..close();
    canvas.drawPath(shoulders, shirtPaint);

    // Neck with chin shadow
    final neckRect = Rect.fromCenter(
      center: Offset(center.dx, center.dy + 54),
      width: 36,
      height: 44,
    );
    final neckPaint = Paint()
      ..shader = const LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [Color(0xFFB58161), Color(0xFFD5A180)],
      ).createShader(neckRect);
    canvas.drawRRect(
      RRect.fromRectAndRadius(neckRect, const Radius.circular(14)),
      neckPaint,
    );

    // Ears
    final earPaint = Paint()..color = const Color(0xFFCA9472);
    canvas.drawOval(
      Rect.fromCenter(center: Offset(center.dx - 46, center.dy + 4), width: 13, height: 26),
      earPaint,
    );
    canvas.drawOval(
      Rect.fromCenter(center: Offset(center.dx + 46, center.dy + 4), width: 13, height: 26),
      earPaint,
    );

    // Realistic skin-tone face with studio lighting gradient
    final faceRect = Rect.fromCenter(center: center, width: 92, height: 118);
    final facePaint = Paint()
      ..shader = const RadialGradient(
        center: Alignment(-0.15, -0.25),
        radius: 0.78,
        colors: [Color(0xFFE9BA9B), Color(0xFFD49E7C), Color(0xFFB87F5F)],
        stops: [0.0, 0.65, 1.0],
      ).createShader(faceRect);
    canvas.drawOval(faceRect, facePaint);

    // Subtle beard/stubble shadow around jawline
    final stubblePaint = Paint()
      ..color = const Color(0xFF3E2D24).withValues(alpha: 0.14)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 4);
    canvas.drawArc(
      Rect.fromCenter(center: Offset(center.dx, center.dy + 12), width: 84, height: 94),
      0.25,
      2.64,
      false,
      stubblePaint..style = PaintingStyle.stroke..strokeWidth = 10,
    );

    // Eyebrows
    final browPaint = Paint()
      ..color = const Color(0xFF2D2420)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.6
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(center.dx - 26, center.dy - 14), Offset(center.dx - 9, center.dy - 16), browPaint);
    canvas.drawLine(Offset(center.dx + 9, center.dy - 16), Offset(center.dx + 26, center.dy - 14), browPaint);

    // Eyes
    final eyePaint = Paint()..color = const Color(0xFF261E1B);
    canvas.drawOval(Rect.fromCenter(center: Offset(center.dx - 17, center.dy - 5), width: 9, height: 5), eyePaint);
    canvas.drawOval(Rect.fromCenter(center: Offset(center.dx + 17, center.dy - 5), width: 9, height: 5), eyePaint);

    // Subtle nose & mouth shading
    final featurePaint = Paint()
      ..color = const Color(0xFF9F6A4C).withValues(alpha: 0.65)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(center.dx, center.dy - 4), Offset(center.dx - 2, center.dy + 13), featurePaint);
    canvas.drawArc(
      Rect.fromCenter(center: Offset(center.dx, center.dy + 27), width: 22, height: 8),
      0.15,
      2.84,
      false,
      featurePaint,
    );
  }

  @override
  bool shouldRepaint(covariant ArHairOverlayPainter oldDelegate) {
    return oldDelegate.styleCode != styleCode ||
        oldDelegate.offsetX != offsetX ||
        oldDelegate.offsetY != offsetY ||
        oldDelegate.rotationRadians != rotationRadians ||
        oldDelegate.liveArActive != liveArActive ||
        oldDelegate.scale != scale ||
        oldDelegate.opacity != opacity ||
        oldDelegate.showHeadSilhouette != showHeadSilhouette ||
        oldDelegate.hairColor != hairColor;
  }
}

class ArHairThumbnailPainter extends CustomPainter {
  ArHairThumbnailPainter({
    required this.styleCode,
    this.hairColor = const Color(0xFF1F2233),
  });

  final String styleCode;
  final Color hairColor;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final bg = Paint()
      ..shader = const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [Color(0xFF2E2924), Color(0xFF191716)],
      ).createShader(rect);
    canvas.drawRRect(
      RRect.fromRectAndRadius(rect, const Radius.circular(10)),
      bg,
    );

    final headCenter = Offset(size.width / 2, size.height * 0.66);
    final skin = Paint()
      ..shader = const RadialGradient(
        colors: [Color(0xFFE7B898), Color(0xFFC58D6C)],
      ).createShader(Rect.fromCenter(center: headCenter, width: 34, height: 42));
    canvas.drawOval(
      Rect.fromCenter(center: headCenter, width: 32, height: 40),
      skin,
    );

    canvas.save();
    canvas.translate(size.width / 2, size.height * 0.44);
    final fitScale = (size.width / 128).clamp(0.28, 0.9);
    canvas.scale(fitScale);
    _paintHairSilhouette(
      canvas: canvas,
      style: resolveHairSilhouetteStyle(styleCode),
      opacity: 0.97,
      baseColor: hairColor,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant ArHairThumbnailPainter oldDelegate) {
    return oldDelegate.styleCode != styleCode || oldDelegate.hairColor != hairColor;
  }
}

void _drawHairBaseShape({
  required Canvas canvas,
  required ArHairSilhouetteStyle style,
  required Paint paint,
}) {
  final path = _buildHairPath(style);
  canvas.drawPath(path, paint);
}

Path _buildHairPath(ArHairSilhouetteStyle style) {
  switch (style) {
    case ArHairSilhouetteStyle.taperFade:
      return Path()
        ..moveTo(-48, 22)
        ..quadraticBezierTo(-51, 2, -46, -16)
        ..quadraticBezierTo(-42, -32, -28, -36)
        ..lineTo(-22, -44)
        ..quadraticBezierTo(-13, -38, -7, -48)
        ..quadraticBezierTo(2, -41, 10, -49)
        ..quadraticBezierTo(18, -40, 26, -44)
        ..quadraticBezierTo(34, -36, 44, -22)
        ..quadraticBezierTo(51, -2, 48, 22)
        ..quadraticBezierTo(44, 14, 41, 2)
        ..quadraticBezierTo(36, -12, 24, -15)
        ..quadraticBezierTo(0, -10, -24, -15)
        ..quadraticBezierTo(-36, -12, -41, 2)
        ..quadraticBezierTo(-44, 14, -48, 22)
        ..close();

    case ArHairSilhouetteStyle.pompadour:
      return Path()
        ..moveTo(-47, 20)
        ..quadraticBezierTo(-50, -4, -44, -24)
        ..cubicTo(-36, -54, -8, -62, 22, -52)
        ..cubicTo(42, -45, 50, -26, 48, 20)
        ..quadraticBezierTo(44, 10, 41, -4)
        ..quadraticBezierTo(36, -18, 20, -20)
        ..cubicTo(2, -14, -18, -18, -32, -12)
        ..quadraticBezierTo(-41, -6, -43, 8)
        ..close();

    case ArHairSilhouetteStyle.texturedCrop:
      return Path()
        ..moveTo(-47, 18)
        ..quadraticBezierTo(-50, -8, -44, -26)
        ..cubicTo(-34, -46, 34, -46, 44, -26)
        ..quadraticBezierTo(50, -8, 47, 18)
        ..quadraticBezierTo(43, 8, 40, -6)
        ..lineTo(30, -10)
        ..lineTo(24, -4)
        ..lineTo(15, -12)
        ..lineTo(7, -3)
        ..lineTo(-2, -11)
        ..lineTo(-11, -3)
        ..lineTo(-20, -11)
        ..lineTo(-29, -5)
        ..lineTo(-40, -6)
        ..quadraticBezierTo(-43, 8, -47, 18)
        ..close();

    case ArHairSilhouetteStyle.classicSidePart:
      return Path()
        ..moveTo(-47, 20)
        ..quadraticBezierTo(-49, -6, -42, -26)
        ..quadraticBezierTo(-34, -40, -18, -40)
        ..lineTo(-15, -30)
        ..lineTo(-11, -43)
        ..cubicTo(14, -48, 38, -38, 45, -18)
        ..quadraticBezierTo(50, 0, 47, 20)
        ..quadraticBezierTo(43, 8, 40, -4)
        ..quadraticBezierTo(30, -16, 12, -17)
        ..quadraticBezierTo(-8, -19, -24, -13)
        ..quadraticBezierTo(-38, -10, -42, 4)
        ..close();

    case ArHairSilhouetteStyle.buzzCut:
      return Path()
        ..moveTo(-44, 14)
        ..quadraticBezierTo(-46, -12, -38, -28)
        ..cubicTo(-24, -40, 24, -40, 38, -28)
        ..quadraticBezierTo(46, -12, 44, 14)
        ..lineTo(40, 4)
        ..lineTo(36, -15)
        ..lineTo(-36, -15)
        ..lineTo(-40, 4)
        ..close();
  }
}

void _paintHairSilhouette({
  required Canvas canvas,
  required ArHairSilhouetteStyle style,
  required double opacity,
  required Color baseColor,
}) {
  final darkTone = Color.lerp(baseColor, Colors.black, 0.38)!.withValues(alpha: opacity);
  final midTone = baseColor.withValues(alpha: opacity);
  final lightTone = Color.lerp(baseColor, const Color(0xFF7B82A4), 0.36)!.withValues(alpha: opacity);
  final fadeEdgeTone = baseColor.withValues(alpha: opacity * 0.24);

  final highlightPaint = Paint()
    ..color = Colors.white.withValues(alpha: opacity * 0.20)
    ..style = PaintingStyle.stroke
    ..strokeWidth = 1.7
    ..strokeCap = StrokeCap.round;

  final path = _buildHairPath(style);

  switch (style) {
    case ArHairSilhouetteStyle.taperFade:
      final paint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [lightTone, midTone, fadeEdgeTone],
          stops: const [0.0, 0.62, 1.0],
        ).createShader(const Rect.fromLTRB(-52, -50, 52, 24));
      canvas.drawPath(path, paint);

      final strands = Path()
        ..moveTo(-22, -24)
        ..quadraticBezierTo(-10, -34, 2, -28)
        ..moveTo(-4, -32)
        ..quadraticBezierTo(10, -38, 22, -26)
        ..moveTo(-28, -18)
        ..quadraticBezierTo(-14, -24, -2, -19);
      canvas.drawPath(strands, highlightPaint);
      break;

    case ArHairSilhouetteStyle.pompadour:
      final paint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [lightTone, midTone, darkTone],
          stops: const [0.05, 0.55, 1.0],
        ).createShader(const Rect.fromLTRB(-50, -62, 50, 22));
      canvas.drawPath(path, paint);

      final wave = Path()
        ..moveTo(-30, -26)
        ..cubicTo(-12, -48, 16, -50, 34, -34)
        ..moveTo(-22, -18)
        ..cubicTo(-4, -36, 18, -38, 32, -24);
      canvas.drawPath(wave, highlightPaint);
      break;

    case ArHairSilhouetteStyle.texturedCrop:
      final paint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [lightTone, midTone, fadeEdgeTone],
          stops: const [0.0, 0.68, 1.0],
        ).createShader(const Rect.fromLTRB(-50, -46, 50, 20));
      canvas.drawPath(path, paint);

      final cropTexture = Path()
        ..moveTo(-26, -24)
        ..lineTo(-16, -16)
        ..moveTo(-6, -28)
        ..lineTo(2, -16)
        ..moveTo(14, -26)
        ..lineTo(22, -16);
      canvas.drawPath(cropTexture, highlightPaint);
      break;

    case ArHairSilhouetteStyle.classicSidePart:
      final paint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [lightTone, midTone, darkTone],
          stops: const [0.0, 0.6, 1.0],
        ).createShader(const Rect.fromLTRB(-50, -48, 50, 22));
      canvas.drawPath(path, paint);

      final partLine = Path()
        ..moveTo(-15, -30)
        ..quadraticBezierTo(-8, -36, 16, -34)
        ..moveTo(-2, -25)
        ..quadraticBezierTo(16, -28, 30, -20);
      canvas.drawPath(partLine, highlightPaint);
      break;

    case ArHairSilhouetteStyle.buzzCut:
      final paint = Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [midTone, darkTone, fadeEdgeTone],
          stops: const [0.0, 0.65, 1.0],
        ).createShader(const Rect.fromLTRB(-46, -40, 46, 16));
      canvas.drawPath(path, paint);

      final lineUpEdge = Paint()
        ..color = Colors.white.withValues(alpha: opacity * 0.16)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.2;
      canvas.drawLine(const Offset(-36, -15), const Offset(36, -15), lineUpEdge);
      break;
  }
}
