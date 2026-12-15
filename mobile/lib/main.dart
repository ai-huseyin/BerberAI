import 'package:flutter/material.dart';

void main() {
  runApp(const BarberPlatformApp());
}

class BarberPlatformApp extends StatelessWidget {
  const BarberPlatformApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Barber Platform',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F2937)),
        useMaterial3: true,
      ),
      home: const Scaffold(
        body: Center(
          child: Text('Barber Platform Mobile — Phase 01 Foundation'),
        ),
      ),
    );
  }
}
