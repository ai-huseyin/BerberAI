import 'package:barber_platform_mobile/core/auth/session_controller.dart';
import 'package:barber_platform_mobile/core/network/api_client.dart';
import 'package:barber_platform_mobile/core/theme/app_theme.dart';
import 'package:barber_platform_mobile/core/widgets/async_state_view.dart';
import 'package:barber_platform_mobile/features/auth/auth_models.dart';
import 'package:barber_platform_mobile/features/auth/auth_repository.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

enum _LoginRole { customer, barber }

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

  _LoginRole _selectedRole = _LoginRole.customer;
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

  void _handleSocialLogin(String provider) {
    final roleText = _selectedRole == _LoginRole.customer
        ? 'Müşteri'
        : 'Berber / Dükkan Sahibi';
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          '$provider ($roleText) OAuth akışı için sunucu bağlantısı gerekiyor. '
          'Hızlı inceleme için alttaki Demo butonlarını kullanabilirsiniz.',
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.lg,
              vertical: AppSpacing.md,
            ),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // Premium Brand Header & Logo
                    Center(
                      child: Container(
                        width: 76,
                        height: 76,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: const LinearGradient(
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                            colors: [
                              AppColors.darkSurfaceElevated,
                              AppColors.darkSurface,
                            ],
                          ),
                          border: Border.all(
                            color: colors.primary,
                            width: 2,
                          ),
                          boxShadow: [
                            BoxShadow(
                              color: colors.primary.withValues(alpha: 0.22),
                              blurRadius: 20,
                              spreadRadius: 2,
                            ),
                          ],
                        ),
                        child: Icon(
                          Icons.content_cut_rounded,
                          size: 34,
                          color: colors.primary,
                        ),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.md),
                    Text(
                      'BLADE & CROWN',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.headlineSmall?.copyWith(
                        fontWeight: FontWeight.w800,
                        letterSpacing: 1.6,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'Barber Platform',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.labelMedium?.copyWith(
                        color: colors.primary,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 0.8,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      _challenge == null
                          ? 'Modern berber deneyimi ve akıllı randevu'
                          : '${_challenge!.maskedPhone} numarasına gönderilen 6 haneli kodu girin.',
                      textAlign: TextAlign.center,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: AppColors.darkTextSecondary,
                      ),
                    ),
                    const SizedBox(height: AppSpacing.lg),

                    // Role Selector: Customer vs Barber / Shop Owner
                    SegmentedButton<_LoginRole>(
                      key: const Key('login-role-selector'),
                      segments: const [
                        ButtonSegment<_LoginRole>(
                          value: _LoginRole.customer,
                          icon: Icon(Icons.person_outline),
                          label: Text('Müşteri'),
                        ),
                        ButtonSegment<_LoginRole>(
                          value: _LoginRole.barber,
                          icon: Icon(Icons.storefront_outlined),
                          label: Text('Berber / Dükkan Sahibi'),
                        ),
                      ],
                      selected: {_selectedRole},
                      onSelectionChanged: (selection) {
                        setState(() => _selectedRole = selection.first);
                      },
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

                    // Main Auth Card
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (_challenge == null) ...[
                              TextFormField(
                                key: const Key('login-phone-field'),
                                controller: _phoneController,
                                keyboardType: TextInputType.phone,
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  labelText: 'Telefon Numarası (E.164)',
                                  hintText: '+905551112233',
                                  prefixIcon: Icon(Icons.phone_outlined),
                                ),
                                validator: (value) {
                                  final trimmed = value?.trim() ?? '';
                                  if (!RegExp(r'^\+[1-9]\d{7,14}$')
                                      .hasMatch(trimmed)) {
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
                                decoration: InputDecoration(
                                  labelText: _selectedRole == _LoginRole.barber
                                      ? 'Ad Soyad / Salon Adı (İsteğe bağlı)'
                                      : 'Ad Soyad (Yeni kayıt için isteğe bağlı)',
                                  prefixIcon: const Icon(Icons.badge_outlined),
                                ),
                              ),
                              const SizedBox(height: AppSpacing.md),
                              ElevatedButton.icon(
                                key: const Key('request-otp-button'),
                                onPressed: _isLoading ? null : _requestOtp,
                                icon: const Icon(Icons.sms_outlined),
                                label: Text(
                                  _isLoading
                                      ? 'Gönderiliyor...'
                                      : 'SMS Kodu Gönder',
                                ),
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
                                  prefixIcon: Icon(Icons.lock_outline),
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
                              ElevatedButton.icon(
                                key: const Key('verify-otp-button'),
                                onPressed: _isLoading ? null : _verifyOtp,
                                icon: const Icon(Icons.verified_user_outlined),
                                label: Text(
                                  _isLoading
                                      ? 'Doğrulanıyor...'
                                      : 'Doğrula ve Giriş Yap',
                                ),
                              ),
                              const SizedBox(height: AppSpacing.xs),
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

                    const SizedBox(height: AppSpacing.md),
                    Row(
                      children: [
                        Expanded(child: Divider(color: colors.outline)),
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: AppSpacing.sm,
                          ),
                          child: Text(
                            'veya hızlı devam et',
                            style: theme.textTheme.bodySmall?.copyWith(
                              color: AppColors.darkTextSecondary,
                            ),
                          ),
                        ),
                        Expanded(child: Divider(color: colors.outline)),
                      ],
                    ),
                    const SizedBox(height: AppSpacing.md),

                    // Social Login Buttons
                    Row(
                      children: [
                        Expanded(
                          child: OutlinedButton.icon(
                            key: const Key('google-login-button'),
                            onPressed: _isLoading
                                ? null
                                : () => _handleSocialLogin('Google'),
                            icon: const Icon(Icons.g_mobiledata_rounded, size: 26),
                            label: const Text('Google ile Giriş'),
                          ),
                        ),
                        const SizedBox(width: AppSpacing.sm),
                        Expanded(
                          child: OutlinedButton.icon(
                            key: const Key('apple-login-button'),
                            onPressed: _isLoading
                                ? null
                                : () => _handleSocialLogin('Apple'),
                            icon: const Icon(Icons.apple, size: 20),
                            label: const Text('Apple ile Giriş'),
                          ),
                        ),
                      ],
                    ),

                    // Debug-only Quick Demo Buttons
                    if (kDebugMode) ...[
                      const SizedBox(height: AppSpacing.lg),
                      Container(
                        padding: const EdgeInsets.all(AppSpacing.md),
                        decoration: BoxDecoration(
                          color: colors.primary.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(AppRadius.lg),
                          border: Border.all(
                            color: colors.primary.withValues(alpha: 0.35),
                          ),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Row(
                              children: [
                                Icon(
                                  Icons.developer_mode,
                                  size: 16,
                                  color: colors.primary,
                                ),
                                const SizedBox(width: AppSpacing.xs),
                                Text(
                                  'Geliştirici / Demo Modu',
                                  style: theme.textTheme.labelMedium?.copyWith(
                                    color: colors.primary,
                                    fontWeight: FontWeight.w700,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: AppSpacing.sm),
                            Row(
                              children: [
                                Expanded(
                                  child: OutlinedButton.icon(
                                    key: const Key('demo-customer-login-button'),
                                    onPressed:
                                        widget.sessionController.enterDemoCustomer,
                                    icon: const Icon(Icons.person_pin_outlined,
                                        size: 18),
                                    label: const Text('Demo Müşteri ile Gir'),
                                  ),
                                ),
                                const SizedBox(width: AppSpacing.sm),
                                Expanded(
                                  child: OutlinedButton.icon(
                                    key: const Key('demo-barber-login-button'),
                                    onPressed:
                                        widget.sessionController.enterDemoBarber,
                                    icon: const Icon(Icons.content_cut, size: 18),
                                    label: const Text('Demo Berber ile Gir'),
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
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
