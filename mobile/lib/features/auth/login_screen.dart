import 'package:barber_platform_mobile/core/auth/pkce_helper.dart';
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
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _phoneController = TextEditingController();
  final _nameController = TextEditingController();
  final _otpController = TextEditingController();

  _LoginRole _selectedRole = _LoginRole.customer;
  bool _useSmsAuth = false;
  bool _isRegisterMode = false;
  bool _obscurePassword = true;
  OtpChallenge? _challenge;
  bool _isLoading = false;
  String? _errorMessage;
  bool _isOffline = false;

  @override
  void dispose() {
    _emailController.dispose();
    _passwordController.dispose();
    _phoneController.dispose();
    _nameController.dispose();
    _otpController.dispose();
    super.dispose();
  }

  Future<void> _submitEmailAuth() async {
    if (!(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isOffline = false;
    });
    try {
      final tokens = _isRegisterMode
          ? await widget.authRepository.registerWithEmail(
              email: _emailController.text.trim(),
              password: _passwordController.text,
              displayName: _nameController.text.trim(),
              role: _selectedRole == _LoginRole.barber ? 'barber' : 'customer',
              deviceId: widget.deviceId,
            )
          : await widget.authRepository.loginWithEmail(
              email: _emailController.text.trim(),
              password: _passwordController.text,
              deviceId: widget.deviceId,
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
      if (challenge.devOtpCode != null && challenge.devOtpCode!.isNotEmpty) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            duration: const Duration(seconds: 10),
            content: Text(
              'Geliştirme Modu Doğrulama Kodu: ${challenge.devOtpCode}',
            ),
            action: SnackBarAction(
              label: 'Kodu Doldur',
              onPressed: () {
                _otpController.text = challenge.devOtpCode!;
              },
            ),
          ),
        );
      }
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

  Future<void> _handleSocialLogin(String provider) async {
    final providerKey = provider.toLowerCase();
    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _isOffline = false;
    });
    try {
      final pkce = generatePkcePair();
      final start = await widget.authRepository.startOidc(
        provider: providerKey,
        redirectUri: 'http://127.0.0.1:8080/auth/callback',
        codeChallenge: pkce.codeChallenge,
      );
      if (!mounted) return;
      setState(() => _isLoading = false);

      final isDevOidc = start.authorizationUrl.contains('barber-platform-google-dev') ||
          start.authorizationUrl.contains('com.barberplatform.app') ||
          kDebugMode;

      if (!isDevOidc) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('$provider OAuth yönlendirmesi hazır: ${start.authorizationUrl}'),
          ),
        );
        return;
      }

      final selection = await _showDevOAuthDialog(provider);
      if (selection == null || !mounted) return;

      setState(() => _isLoading = true);
      final devCode =
          'dev_oidc:${start.nonce}:${selection.role}:${selection.email}:${selection.displayName}';
      final tokens = await widget.authRepository.completeOidc(
        provider: providerKey,
        state: start.state,
        authorizationCode: devCode,
        codeVerifier: pkce.codeVerifier,
        deviceId: widget.deviceId,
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

  Future<({String role, String email, String displayName})?> _showDevOAuthDialog(
    String provider,
  ) {
    var dialogRole = _selectedRole;
    final nameCtrl = TextEditingController(
      text: dialogRole == _LoginRole.barber ? 'Kemal Usta' : 'Emre Yılmaz',
    );
    final emailCtrl = TextEditingController(
      text: dialogRole == _LoginRole.barber
          ? 'kemal.usta@barber.dev'
          : 'emre.yilmaz@barber.dev',
    );

    return showDialog<({String role, String email, String displayName})>(
      context: context,
      builder: (ctx) {
        return StatefulBuilder(
          builder: (ctx, setDialogState) {
            return AlertDialog(
              title: Text('$provider Geliştirici OAuth Girişi'),
              content: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(
                      'Yerel geliştirme ortamında gerçek $provider istemci gizli anahtarı yerine güvenli OIDC geliştirici akışı ile gerçek JWT oturumu oluşturulur.',
                      style: Theme.of(ctx).textTheme.bodySmall,
                    ),
                    const SizedBox(height: AppSpacing.md),
                    SegmentedButton<_LoginRole>(
                      segments: const [
                        ButtonSegment(
                          value: _LoginRole.customer,
                          label: Text('Müşteri'),
                        ),
                        ButtonSegment(
                          value: _LoginRole.barber,
                          label: Text('Berber / Sahip'),
                        ),
                      ],
                      selected: {dialogRole},
                      onSelectionChanged: (sel) {
                        setDialogState(() {
                          dialogRole = sel.first;
                          if (dialogRole == _LoginRole.barber) {
                            nameCtrl.text = 'Kemal Usta';
                            emailCtrl.text = 'kemal.usta@barber.dev';
                          } else {
                            nameCtrl.text = 'Emre Yılmaz';
                            emailCtrl.text = 'emre.yilmaz@barber.dev';
                          }
                        });
                      },
                    ),
                    const SizedBox(height: AppSpacing.md),
                    TextField(
                      controller: nameCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Hesap Adı',
                        prefixIcon: Icon(Icons.person_outline),
                      ),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    TextField(
                      controller: emailCtrl,
                      decoration: const InputDecoration(
                        labelText: 'E-posta',
                        prefixIcon: Icon(Icons.email_outlined),
                      ),
                    ),
                  ],
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.of(ctx).pop(),
                  child: const Text('Vazgeç'),
                ),
                ElevatedButton(
                  onPressed: () {
                    Navigator.of(ctx).pop((
                      role: dialogRole == _LoginRole.barber ? 'barber' : 'customer',
                      email: emailCtrl.text.trim(),
                      displayName: nameCtrl.text.trim(),
                    ));
                  },
                  child: const Text('Hesabı Onayla ve Giriş Yap'),
                ),
              ],
            );
          },
        );
      },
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
                        onRetry: !_useSmsAuth
                            ? _submitEmailAuth
                            : (_challenge == null ? _requestOtp : _verifyOtp),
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
                            if (!_useSmsAuth) ...[
                              SegmentedButton<bool>(
                                key: const Key('email-auth-mode-selector'),
                                segments: const [
                                  ButtonSegment<bool>(
                                    value: false,
                                    icon: Icon(Icons.login_outlined),
                                    label: Text('Giriş Yap'),
                                  ),
                                  ButtonSegment<bool>(
                                    value: true,
                                    icon: Icon(Icons.person_add_outlined),
                                    label: Text('Kayıt Ol'),
                                  ),
                                ],
                                selected: {_isRegisterMode},
                                onSelectionChanged: (selection) {
                                  setState(() {
                                    _isRegisterMode = selection.first;
                                    _errorMessage = null;
                                  });
                                },
                              ),
                              const SizedBox(height: AppSpacing.md),
                              if (_isRegisterMode) ...[
                                TextFormField(
                                  key: const Key('login-name-field'),
                                  controller: _nameController,
                                  textInputAction: TextInputAction.next,
                                  decoration: InputDecoration(
                                    labelText: _selectedRole == _LoginRole.barber
                                        ? 'Ad Soyad / Salon Adı'
                                        : 'Ad Soyad',
                                    prefixIcon: const Icon(Icons.badge_outlined),
                                  ),
                                  validator: (value) {
                                    if (!_isRegisterMode) return null;
                                    if ((value?.trim() ?? '').isEmpty) {
                                      return 'Lütfen adınızı girin.';
                                    }
                                    return null;
                                  },
                                ),
                                const SizedBox(height: AppSpacing.md),
                              ],
                              TextFormField(
                                key: const Key('login-email-field'),
                                controller: _emailController,
                                keyboardType: TextInputType.emailAddress,
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  labelText: 'E-posta Adresi',
                                  hintText: 'ornek@barber.com',
                                  prefixIcon: Icon(Icons.email_outlined),
                                ),
                                validator: (value) {
                                  final trimmed = value?.trim() ?? '';
                                  if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
                                      .hasMatch(trimmed)) {
                                    return 'Geçerli bir e-posta adresi girin.';
                                  }
                                  return null;
                                },
                              ),
                              const SizedBox(height: AppSpacing.md),
                              TextFormField(
                                key: const Key('login-password-field'),
                                controller: _passwordController,
                                obscureText: _obscurePassword,
                                textInputAction: TextInputAction.done,
                                onFieldSubmitted: (_) {
                                  if (!_isLoading) _submitEmailAuth();
                                },
                                decoration: InputDecoration(
                                  labelText: 'Şifre',
                                  prefixIcon: const Icon(Icons.lock_outline),
                                  suffixIcon: IconButton(
                                    onPressed: () {
                                      setState(() {
                                        _obscurePassword = !_obscurePassword;
                                      });
                                    },
                                    icon: Icon(
                                      _obscurePassword
                                          ? Icons.visibility_outlined
                                          : Icons.visibility_off_outlined,
                                    ),
                                  ),
                                ),
                                validator: (value) {
                                  final pw = value ?? '';
                                  if (_isRegisterMode && pw.length < 8) {
                                    return 'Şifre en az 8 karakter olmalıdır.';
                                  }
                                  if (pw.isEmpty) {
                                    return 'Lütfen şifrenizi girin.';
                                  }
                                  return null;
                                },
                              ),
                              const SizedBox(height: AppSpacing.md),
                              ElevatedButton.icon(
                                key: const Key('email-submit-button'),
                                onPressed: _isLoading ? null : _submitEmailAuth,
                                icon: Icon(
                                  _isRegisterMode
                                      ? Icons.person_add_alt_1
                                      : Icons.login,
                                ),
                                label: Text(
                                  _isLoading
                                      ? 'İşleniyor...'
                                      : (_isRegisterMode
                                          ? 'Kayıt Ol'
                                          : 'Giriş Yap'),
                                ),
                              ),
                              const SizedBox(height: AppSpacing.xs),
                              TextButton.icon(
                                key: const Key('switch-to-sms-button'),
                                onPressed: _isLoading
                                    ? null
                                    : () => setState(() {
                                          _useSmsAuth = true;
                                          _errorMessage = null;
                                        }),
                                icon: const Icon(Icons.sms_outlined, size: 18),
                                label: const Text('SMS ile Giriş Yap'),
                              ),
                            ] else if (_challenge == null) ...[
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
                              const SizedBox(height: AppSpacing.xs),
                              TextButton.icon(
                                key: const Key('switch-to-email-button'),
                                onPressed: _isLoading
                                    ? null
                                    : () => setState(() {
                                          _useSmsAuth = false;
                                          _errorMessage = null;
                                        }),
                                icon:
                                    const Icon(Icons.email_outlined, size: 18),
                                label: const Text('E-posta ile Giriş Yap'),
                              ),
                            ] else ...[
                              if (_challenge!.devOtpCode != null) ...[
                                Container(
                                  padding: const EdgeInsets.all(AppSpacing.sm),
                                  margin: const EdgeInsets.only(bottom: AppSpacing.sm),
                                  decoration: BoxDecoration(
                                    color: colors.primary.withValues(alpha: 0.12),
                                    borderRadius: BorderRadius.circular(AppRadius.md),
                                    border: Border.all(
                                      color: colors.primary.withValues(alpha: 0.4),
                                    ),
                                  ),
                                  child: Row(
                                    children: [
                                      Icon(Icons.info_outline, size: 18, color: colors.primary),
                                      const SizedBox(width: AppSpacing.xs),
                                      Expanded(
                                        child: Text(
                                          'Geliştirme OTP Kodu: ${_challenge!.devOtpCode}',
                                          style: theme.textTheme.bodySmall?.copyWith(
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ),
                                      TextButton(
                                        onPressed: () {
                                          _otpController.text = _challenge!.devOtpCode!;
                                        },
                                        child: const Text('Doldur'),
                                      ),
                                    ],
                                  ),
                                ),
                              ],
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
