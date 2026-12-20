import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:flutter/material.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({
    super.key,
    required this.authRepository,
    required this.sessionController,
    this.deviceId = 'mobile-device-1',
  });

  final AuthRepository authRepository;
  final SessionController sessionController;
  final String deviceId;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _phoneController = TextEditingController();
  final _nameController = TextEditingController();
  final _otpController = TextEditingController();

  OtpChallenge? _challenge;
  bool _isLoading = false;
  String? _errorMessage;
  bool _isOffline = false;

  @override
  void dispose() {
    _phoneController.dispose();
    _nameController.dispose();
    _otpController.dispose();
    super.dispose();
  }

  Future<void> _requestOtp() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isOffline = false;
    });
    try {
      final challenge = await widget.authRepository.requestOtp(
        phone: _phoneController.text.trim(),
        deviceId: widget.deviceId,
      );
      if (!mounted) return;
      setState(() {
        _challenge = challenge;
        _isLoading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _isOffline = e.kind == ApiErrorKind.offline;
        _errorMessage = e.message;
      });
    }
  }

  Future<void> _verifyOtp() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    final challenge = _challenge;
    if (challenge == null) return;

    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isOffline = false;
    });
    try {
      final tokens = await widget.authRepository.verifyOtp(
        challengeId: challenge.challengeId,
        code: _otpController.text.trim(),
        deviceId: widget.deviceId,
        displayName: _nameController.text.trim().isEmpty
            ? null
            : _nameController.text.trim(),
      );
      await widget.sessionController.completeLogin(tokens);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
        _isOffline = e.kind == ApiErrorKind.offline;
        _errorMessage = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Giriş Yap / Kayıt Ol')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Barber Platform',
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      _challenge == null
                          ? 'Telefon numaranızla SMS doğrulama kodu alın.'
                          : '${_challenge!.maskedPhone} numarasına gönderilen 6 haneli kodu girin.',
                    ),
                    const SizedBox(height: AppSpacing.lg),
                    if (_errorMessage != null) ...[
                      AsyncStateView(
                        state: _isOffline
                            ? AsyncViewState.offline
                            : AsyncViewState.error,
                        message: _errorMessage,
                        onRetry: _challenge == null ? _requestOtp : _verifyOtp,
                        child: const SizedBox.shrink(),
                      ),
                      const SizedBox(height: AppSpacing.md),
                    ],
                    if (_challenge == null) ...[
                      TextFormField(
                        key: const Key('login-phone-field'),
                        controller: _phoneController,
                        keyboardType: TextInputType.phone,
                        textInputAction: TextInputAction.next,
                        decoration: const InputDecoration(
                          labelText: 'Telefon Numarası (E.164)',
                          hintText: '+905551112233',
                        ),
                        validator: (value) {
                          final trimmed = value?.trim() ?? '';
                          if (!RegExp(r'^\+[1-9]\d{7,14}$').hasMatch(trimmed)) {
                            return 'Geçerli bir E.164 telefon numarası girin (ör. +905551112233).';
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: AppSpacing.md),
                      TextFormField(
                        key: const Key('login-name-field'),
                        controller: _nameController,
                        textInputAction: TextInputAction.done,
                        decoration: const InputDecoration(
                          labelText: 'Ad Soyad (Yeni kayıt için isteğe bağlı)',
                        ),
                      ),
                      const SizedBox(height: AppSpacing.lg),
                      ElevatedButton(
                        key: const Key('request-otp-button'),
                        onPressed: _isLoading ? null : _requestOtp,
                        child: Text(_isLoading ? 'Gönderiliyor...' : 'SMS Kodu Gönder'),
                      ),
                    ] else ...[
                      TextFormField(
                        key: const Key('login-otp-field'),
                        controller: _otpController,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        textInputAction: TextInputAction.done,
                        decoration: const InputDecoration(
                          labelText: '6 Haneli Doğrulama Kodu',
                          hintText: '123456',
                        ),
                        validator: (value) {
                          final trimmed = value?.trim() ?? '';
                          if (!RegExp(r'^\d{6}$').hasMatch(trimmed)) {
                            return '6 haneli sayısal doğrulama kodunu girin.';
                          }
                          return null;
                        },
                      ),
                      const SizedBox(height: AppSpacing.md),
                      ElevatedButton(
                        key: const Key('verify-otp-button'),
                        onPressed: _isLoading ? null : _verifyOtp,
                        child: Text(_isLoading ? 'Doğrulanıyor...' : 'Doğrula ve Giriş Yap'),
                      ),
                      const SizedBox(height: AppSpacing.sm),
                      TextButton(
                        onPressed: _isLoading
                            ? null
                            : () => setState(() {
                                  _challenge = null;
                                  _otpController.clear();
                                  _errorMessage = null;
                                }),
                        child: const Text('Numarayı Değiştir'),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
